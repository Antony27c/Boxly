# Bot de WhatsApp

## Qué hay

El bot **de Boxly**: atiende un solo número, el propio, y le muestra a un taller interesado cómo
serían los mensajes que recibirían sus clientes. Los ejemplos son inventados y lo dicen. También
pasa los precios (salen de los planes activos), contesta preguntas comunes y enlaza cada tema con su
página de la web. Esos textos repiten lo que dice la landing: si cambia allá, hay que cambiarlos en
`app/api/v1/whatsapp/demo.py`.

No guarda teléfonos ni conversaciones. Contesta solo a quien le escribe.

## Qué no hay todavía

- El bot de cada taller con su propio número. El dueño del taller tiene que conectarlo desde su
  cuenta de Meta; para ofrecerlo, Boxly tiene que verificarse ahí como proveedor de tecnología.
- Los avisos automáticos por WhatsApp (`whatsapp_automatico`), que necesitan plantillas aprobadas.

`app/core/whatsapp.py` recibe el número en cada envío y el webhook mira a cuál le escribieron, así
que sumar el de un taller no cambia lo que ya está.

## Verlo sin Meta

Desde `backend/`: `python -m scripts.whatsapp_bot probar`. No manda nada; solo lee los precios publicados.

## Conectarlo

| Variable | De dónde sale |
| --- | --- |
| `WHATSAPP_TOKEN` | Token de un usuario del sistema del portfolio (el de la pantalla de prueba es temporal) |
| `WHATSAPP_NUMERO_ID` | "Phone Number ID" en la configuración de la API; no es el teléfono |
| `WHATSAPP_APP_SECRET` | Clave secreta de la app, en Configuración de la app → Básica |
| `WHATSAPP_VERIFICACION` | Una palabra larga inventada; se repite en Meta en el paso siguiente |

1. Cargar las cuatro y levantar la API. Si falta una, el webhook rechaza todo.
2. En Meta, webhook de WhatsApp: `https://DOMINIO/api/v1/whatsapp/webhook`, con la misma palabra, y
   suscribirse al campo `messages`.
3. `python -m scripts.whatsapp_bot estado` comprueba la conexión.

## Límites

- 30 respuestas cada 15 minutos por persona, y los reintentos de Meta no se contestan dos veces. Los
  dos usan el rate limit: con varios workers hace falta `REDIS_URL` para que se cumplan del todo.
- Los mensajes con más de 10 minutos no se contestan.
- Meta cobra las respuestas después de las primeras 1.000 por mes de cada número.
