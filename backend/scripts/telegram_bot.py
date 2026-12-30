"""
Puesta en marcha del bot de Telegram (TELEGRAM_BOT_TOKEN y TELEGRAM_BOT_USERNAME en .env).

Desde backend/, con el venv activo:

    python -m scripts.telegram_bot estado     # comprueba la clave y muestra el webhook
    python -m scripts.telegram_bot escuchar   # en local: atiende el bot sin publicar la API
    python -m scripts.telegram_bot webhook    # en el servidor: Telegram le avisa a la API
    python -m scripts.telegram_bot perfil     # carga la descripción y el menú del bot

``escuchar`` no funciona con un webhook activo: para probar en local usá otro bot.
"""
import sys

from app.api.v1.telegram.service import contestar, procesar_mensaje
from app.core import telegram
from app.core.config import get_settings
from app.db.session import SessionLocal

RUTA_WEBHOOK = "/api/v1/telegram/webhook"


def _pedir(metodo: str, datos: dict | None = None, espera: float = 10):
    _, cuerpo = telegram.llamar(metodo, datos, espera)
    if not cuerpo.get("ok"):
        sys.exit(f"Telegram rechazó {metodo}: {cuerpo.get('description')}")
    return cuerpo["result"]


def estado() -> None:
    bot = _pedir("getMe")
    print(f"Bot: @{bot['username']}")
    if bot["username"].lower() != get_settings().telegram_bot_username.lstrip("@").lower():
        print("OJO: TELEGRAM_BOT_USERNAME no coincide; los enlaces del portal abrirían otro bot.")
    info = _pedir("getWebhookInfo")
    print(f"Webhook: {info.get('url') or '(ninguno)'}")
    if info.get("last_error_message"):
        print(f"Último error: {info['last_error_message']}")


def webhook() -> None:
    base = (get_settings().backend_public_url or "").rstrip("/")
    if not base.startswith("https://"):
        sys.exit("BACKEND_PUBLIC_URL tiene que ser una dirección https:// pública.")
    _pedir("setWebhook", {
        "url": base + RUTA_WEBHOOK,
        "secret_token": telegram.secreto_webhook(),
        "allowed_updates": ["message"],
    })
    print(f"Listo: {base}{RUTA_WEBHOOK}")


def perfil() -> None:
    """Lo que se ve al abrir el bot. La foto se carga a mano en @BotFather (/setuserpic)."""
    _pedir("setMyDescription", {"description": (
        "🔧 Te aviso por acá cómo va tu auto en el taller: cambios de estado, turnos y pagos.\n\n"
        "Activá los avisos desde tu portal de Boxly. Si tenés un taller, acá podés ver ejemplos.\n\n"
        "Este chat lo atiende un bot."
    )})
    _pedir("setMyShortDescription", {
        "short_description": "Avisos de tu taller mecánico: cómo va tu auto, turnos y pagos.",
    })
    _pedir("setMyCommands", {"commands": [
        {"command": "ayuda", "description": "Cómo funcionan los avisos"},
        {"command": "baja", "description": "No recibir más avisos"},
    ]})
    print("Listo: descripción y menú cargados.")


def escuchar() -> None:
    print("Escuchando al bot. Ctrl+C para cortar.", flush=True)
    siguiente = 0
    while True:
        try:
            updates = _pedir(
                "getUpdates",
                {"offset": siguiente, "timeout": 25, "allowed_updates": ["message"]},
                espera=35,
            )
        except ConnectionError as problema:
            print(problema, flush=True)
            continue
        for update in updates:
            siguiente = update["update_id"] + 1
            with SessionLocal() as db:
                respuesta = procesar_mensaje(db, update)
            if respuesta is not None:
                envio = contestar(*respuesta)
                print(f"Mensaje atendido ({envio.resultado}).", flush=True)


if __name__ == "__main__":
    acciones = {"estado": estado, "webhook": webhook, "perfil": perfil, "escuchar": escuchar}
    if len(sys.argv) != 2 or sys.argv[1] not in acciones:
        sys.exit(__doc__)
    if not telegram.configurado():
        sys.exit("Faltan TELEGRAM_BOT_TOKEN y TELEGRAM_BOT_USERNAME en backend/.env")
    try:
        acciones[sys.argv[1]]()
    except ConnectionError as problema:
        sys.exit(str(problema))
    except KeyboardInterrupt:
        pass
