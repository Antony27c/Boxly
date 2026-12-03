import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'
import process from 'node:process'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  CODIGOS_ERROR,
  alErrorDeAcceso,
  api,
  setSoportePerdidoHandler,
  setTallerSoporte,
  setUnauthorizedHandler,
  tieneCodigo,
} from '@/lib/api'
import { auditoriaService } from '@/services/auditoria'
import { sistemaService } from '@/services/sistema'

const fetchMock = vi.fn()

function respuesta(datos, status) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: new Headers({ 'content-type': 'application/json' }),
    text: async () => (datos === undefined ? '' : JSON.stringify(datos)),
  }
}

async function errorDe(promesa) {
  try {
    await promesa
  } catch (error) {
    return error
  }
  throw new Error('Se esperaba un error')
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  setSoportePerdidoHandler(null)
  vi.unstubAllGlobals()
})

describe('errores con código estable', () => {
  it('el error expone el codigo del JSON y el detail como mensaje', async () => {
    fetchMock.mockResolvedValue(
      respuesta({ detail: 'Tu plan permite hasta 3 usuarios', codigo: 'limite_personal' }, 409),
    )
    const error = await errorDe(api.post('/api/v1/users', {}, 'tok'))
    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(409)
    expect(error.codigo).toBe(CODIGOS_ERROR.limitePersonal)
    expect(error.message).toBe('Tu plan permite hasta 3 usuarios')
    expect(tieneCodigo(error, 'limite_personal')).toBe(true)
  })

  it('sin codigo queda en null', async () => {
    fetchMock.mockResolvedValue(respuesta({ detail: 'No encontrado' }, 404))
    const error = await errorDe(api.get('/api/v1/ordenes/1', 'tok'))
    expect(error.codigo).toBeNull()
    expect(tieneCodigo(error, 'limite_personal')).toBe(false)
  })
})

describe('alErrorDeAcceso', () => {
  it('avisa los 403 con la ruta y el método, y se puede desuscribir', async () => {
    const oyente = vi.fn()
    const desuscribir = alErrorDeAcceso(oyente)
    fetchMock.mockResolvedValue(
      respuesta({ detail: 'Otro texto', codigo: 'suscripcion_suspendida' }, 403),
    )

    await errorDe(api.put('/api/v1/ordenes/3', {}, 'tok'))
    expect(oyente).toHaveBeenCalledTimes(1)
    const [error, contexto] = oyente.mock.calls[0]
    expect(error.codigo).toBe('suscripcion_suspendida')
    expect(contexto).toEqual({ ruta: '/api/v1/ordenes/3', metodo: 'PUT' })

    desuscribir()
    await errorDe(api.put('/api/v1/ordenes/3', {}, 'tok'))
    expect(oyente).toHaveBeenCalledTimes(1)
  })

  it('no avisa otros estados', async () => {
    const oyente = vi.fn()
    const desuscribir = alErrorDeAcceso(oyente)
    fetchMock.mockResolvedValue(respuesta({ detail: 'x', codigo: 'limite_personal' }, 409))
    await errorDe(api.post('/api/v1/users', {}, 'tok'))
    expect(oyente).not.toHaveBeenCalled()
    desuscribir()
  })

  it('un oyente que falla no tapa el error del request', async () => {
    const desuscribir = alErrorDeAcceso(() => {
      throw new Error('roto')
    })
    fetchMock.mockResolvedValue(respuesta({ detail: 'Sin permiso' }, 403))
    const error = await errorDe(api.get('/api/v1/ordenes', 'tok'))
    expect(error).toBeInstanceOf(ApiError)
    expect(error.message).toBe('Sin permiso')
    desuscribir()
  })

  it('no reescribe los métodos del cliente api', () => {
    const antes = { ...api }
    const desuscribir = alErrorDeAcceso(() => {})
    desuscribir()
    expect({ ...api }).toEqual(antes)
  })
})

describe('modo soporte perdido', () => {
  it('sale del modo soporte con el código soporte_sin_acceso', async () => {
    const perdido = vi.fn()
    setSoportePerdidoHandler(perdido)
    fetchMock.mockResolvedValue(
      respuesta({ detail: 'El taller no te dio acceso de soporte', codigo: 'soporte_sin_acceso' }, 403),
    )
    await errorDe(api.get('/api/v1/ordenes', 'tok'))
    expect(perdido).toHaveBeenCalledWith('El taller no te dio acceso de soporte')
  })

  it('el texto solo, sin el código, ya no alcanza', async () => {
    const perdido = vi.fn()
    setSoportePerdidoHandler(perdido)
    fetchMock.mockResolvedValue(respuesta({ detail: 'El taller no te dio acceso de soporte' }, 403))
    await errorDe(api.get('/api/v1/ordenes', 'tok'))
    expect(perdido).not.toHaveBeenCalled()
  })
})

// Nadie reconoce un error del servidor comparando su texto: para eso está el
// `codigo`. Busca en src (sin los tests) regex, match, includes o search
// aplicados al mensaje o al detail de un error.
describe('sin regex sobre textos del servidor', () => {
  // vitest corre desde frontend/.
  const RAIZ = join(process.cwd(), 'src')
  const SOSPECHOSOS = [
    // /texto/.test(error.message), PATRON.test(String(detalle ?? ''))
    /\.(test|match|search)\(\s*(String\()?\s*[\w.?]*\b(message|detail|detalle|mensaje)\b/,
    // error.message.match(...), detalle?.includes(...), String(detail ?? '').search(...)
    /\b(message|detail|detalle|mensaje)\b(\s*\?\?\s*'')?\)?\??\.(match|includes|search|startsWith|endsWith)\(/,
  ]

  function archivos(dir) {
    return readdirSync(dir).flatMap((nombre) => {
      const ruta = join(dir, nombre)
      if (statSync(ruta).isDirectory()) return nombre === 'test' ? [] : archivos(ruta)
      return /\.(jsx?|tsx?)$/.test(nombre) && !/\.test\./.test(nombre) ? [ruta] : []
    })
  }

  it('ningún archivo de src compara el texto de un error', () => {
    const hallazgos = []
    for (const ruta of archivos(RAIZ)) {
      readFileSync(ruta, 'utf8')
        .split('\n')
        .forEach((linea, i) => {
          if (SOSPECHOSOS.some((patron) => patron.test(linea))) {
            hallazgos.push(`${relative(RAIZ, ruta)}:${i + 1}: ${linea.trim()}`)
          }
        })
    }
    expect(hallazgos).toEqual([])
  })

  it('el chequeo detecta el patrón viejo', () => {
    const viejas = [
      "PATRON_BLOQUEO.test(error.message) &&",
      "/acceso de soporte/i.test(String(detalle ?? ''))",
      "return /plan permite hasta/i.test(problema?.message ?? '')",
      "if (error.message.includes('vencida')) {",
    ]
    for (const linea of viejas) {
      expect(SOSPECHOSOS.some((patron) => patron.test(linea))).toBe(true)
    }
  })
})

// Las descargas (respaldo ZIP, CSV de auditoría) pasan por la misma salida de
// red que el resto: token, header de soporte y manejo de 401/403.
describe('descargas', () => {
  function archivo(nombre) {
    return {
      ok: true,
      status: 200,
      headers: new Headers({ 'content-disposition': `attachment; filename="${nombre}"` }),
      blob: async () => new Blob(['datos']),
    }
  }

  let click
  beforeEach(() => {
    URL.createObjectURL = vi.fn(() => 'blob:x')
    URL.revokeObjectURL = vi.fn()
    click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
  })

  afterEach(() => {
    click.mockRestore()
    setTallerSoporte(null)
    setUnauthorizedHandler(null)
  })

  it('el respaldo y el CSV de auditoría salen con el header de soporte', async () => {
    setTallerSoporte(5)
    fetchMock.mockResolvedValueOnce(archivo('respaldo.zip'))
    fetchMock.mockResolvedValueOnce(archivo('auditoria.csv'))

    await sistemaService.descargarRespaldo('tok')
    await auditoriaService.exportar('taller', { entidad: 'orden' }, 'tok')

    const [[urlRespaldo, respaldo], [urlCsv, csv]] = fetchMock.mock.calls
    expect(urlRespaldo).toMatch(/\/api\/v1\/taller\/respaldo$/)
    expect(urlCsv).toMatch(/\/api\/v1\/taller\/auditoria\/exportar\?entidad=orden$/)
    for (const { headers } of [respaldo, csv]) {
      expect(headers).toMatchObject({ Authorization: 'Bearer tok', 'X-Taller-Soporte': '5' })
    }
    expect(click.mock.contexts.map((enlace) => enlace.download)).toEqual([
      'respaldo.zip',
      'auditoria.csv',
    ])
  })

  it('un 401 en una descarga cierra la sesión como cualquier request', async () => {
    const onNoAutorizado = vi.fn()
    setUnauthorizedHandler(onNoAutorizado)
    fetchMock.mockResolvedValueOnce(respuesta({ detail: 'Token vencido' }, 401))

    const error = await errorDe(sistemaService.descargarRespaldo('tok'))

    expect(error).toMatchObject({ name: 'ApiError', status: 401, message: 'Token vencido' })
    expect(onNoAutorizado).toHaveBeenCalledOnce()
    expect(click).not.toHaveBeenCalled()
  })

  it('un 403 de soporte en una descarga saca del modo soporte', async () => {
    const perdido = vi.fn()
    setSoportePerdidoHandler(perdido)
    fetchMock.mockResolvedValueOnce(
      respuesta({ detail: 'Sin acceso', codigo: CODIGOS_ERROR.soporteSinAcceso }, 403),
    )

    await errorDe(auditoriaService.exportar('plataforma', {}, 'tok'))

    expect(perdido).toHaveBeenCalledWith('Sin acceso')
  })
})
