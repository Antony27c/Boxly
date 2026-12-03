/* Único lugar que convierte un Blob en una descarga del navegador. Lo usan
   las descargas del servidor (api.descargar) y los archivos que arma el
   propio front (utils/exportarCsv). */

/* El nombre sale de Content-Disposition, por ejemplo
   attachment; filename="boxly-respaldo-20261123-1430.zip"
   (con filename*=UTF-8''... si el nombre trae tildes). */
export function nombreDeDescarga(headers, respaldo = 'descarga') {
  const disposicion = headers?.get?.('content-disposition') ?? ''
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(disposicion)
  if (utf8) {
    try {
      return decodeURIComponent(utf8[1].trim())
    } catch {
      // Si no se puede decodificar, se prueba con filename=.
    }
  }
  const simple = /filename="?([^";]+)"?/i.exec(disposicion)
  return simple ? simple[1].trim() : respaldo
}

/* Dispara la descarga con un enlace temporal. La URL del blob se revoca en
   el próximo tick: revocarla en el mismo tick que el click puede cortar la
   descarga en algunos navegadores. Sin URL.createObjectURL (jsdom) no hace
   nada. */
export function descargarBlob(blob, nombre) {
  if (typeof document === 'undefined' || typeof URL?.createObjectURL !== 'function') return
  const url = URL.createObjectURL(blob)
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = nombre
  document.body.appendChild(enlace)
  enlace.click()
  enlace.remove()
  setTimeout(() => URL.revokeObjectURL(url), 0)
}
