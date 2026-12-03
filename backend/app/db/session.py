"""Sesión SQLAlchemy.

La URL de conexión sale de la configuración central (POSTGRES_* / DATABASE_URL).
"""

from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.base import Base

settings = get_settings()

# Postgres: la sesión siempre en UTC. ``now()``, los ``timestamp`` sin zona y
# los casteos a ``timestamptz`` no dependen de la zona del servidor (regla de
# fechas en app.db.tipos).
_connect_args: dict = {"options": "-c timezone=UTC"}
_engine_kwargs: dict = {"pool_pre_ping": True}
if settings.database_url.startswith("sqlite"):
    # Necesario para FastAPI + SQLite en el mismo hilo de request.
    _connect_args = {"check_same_thread": False}
    _engine_kwargs = {}

engine = create_engine(
    settings.database_url,
    connect_args=_connect_args,
    **_engine_kwargs,
)

if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "checkout")
    def _sqlite_foreign_keys(conexion_dbapi, _registro, _proxy) -> None:
        # SQLite no valida las FK salvo que se pida en cada conexión: sin esto
        # se aceptaban filas que en Postgres fallan. Se fija en cada checkout
        # (no solo al conectar) para que una conexión que volvió al pool con
        # las FK apagadas (ver abajo) no quede así.
        conexion_dbapi.execute("PRAGMA foreign_keys=ON")

    # talleres y usuarios se referencian en ciclo: create_all/drop_all no
    # tienen un orden válido con las FK activas (el taller principal se inserta
    # antes de que exista usuarios). Durante el DDL se apagan en esa conexión
    # (pysqlite no abre transacción antes del primer DDL, así que el PRAGMA
    # tiene efecto) y el próximo checkout las vuelve a prender.
    @event.listens_for(Base.metadata, "before_create")
    @event.listens_for(Base.metadata, "before_drop")
    def _sqlite_sin_fk_durante_ddl(_metadata, conexion, **_kw) -> None:
        if conexion.dialect.name == "sqlite":
            conexion.exec_driver_sql("PRAGMA foreign_keys=OFF")

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    class_=Session,
)


# --- Aislamiento entre talleres -------------------------------------------------
# session.info["taller_id"] marca el taller de la request:
#   - clave ausente: contexto de sistema (scripts, tests, login, webhook): sin filtro.
#   - int: taller del usuario; cada SELECT de los modelos con datos de taller se
#     filtra por ese taller y las filas nuevas lo heredan.
#   - None: plataforma (superadmin): no ve ninguna fila con datos de un taller; sí
#     ve usuarios, auditoría, accesos de soporte y datos de los talleres.
# Contrato y razones en docs/Plataforma.md.
CLAVE_TALLER = "taller_id"
SIN_FILTRO_TALLER = "sin_filtro_taller"


def fijar_taller(session: Session, taller_id: int | None) -> None:
    """Fija el taller de la sesión (None = plataforma). Ver bloque de arriba."""
    session.info[CLAVE_TALLER] = taller_id


def _criterios(taller_id: int | None):
    from sqlalchemy.orm import with_loader_criteria

    from app.models.auditoria import Auditoria
    from app.models.configuracion_taller import ConfiguracionTaller
    from app.models.taller import AccesoSoporte, TallerMixin
    from app.models.usuario import Usuario

    if taller_id is None:
        # Plataforma: ninguna fila de datos de taller.
        return [with_loader_criteria(TallerMixin, lambda cls: cls.taller_id.is_(None), include_aliases=True)]
    return [
        with_loader_criteria(TallerMixin, lambda cls: cls.taller_id == taller_id, include_aliases=True),
        *(
            with_loader_criteria(modelo, modelo.taller_id == taller_id, include_aliases=True)
            for modelo in (Usuario, Auditoria, ConfiguracionTaller, AccesoSoporte)
        ),
    ]


@event.listens_for(Session, "do_orm_execute")
def _filtrar_por_taller(estado) -> None:
    if (
        not estado.is_select
        or estado.is_column_load
        or CLAVE_TALLER not in estado.session.info
        or estado.execution_options.get(SIN_FILTRO_TALLER, False)
    ):
        return
    estado.statement = estado.statement.options(*_criterios(estado.session.info[CLAVE_TALLER]))


class TallerAjenoError(RuntimeError):
    """Se intentó guardar una fila de otro taller (o de un taller desde la plataforma)."""


def _taller_del_cliente(session: Session, cliente_id: int) -> int | None:
    from app.models.cliente import Cliente

    stmt = select(Cliente.taller_id).where(Cliente.id == cliente_id)
    with session.no_autoflush:
        return session.scalar(stmt.execution_options(**{SIN_FILTRO_TALLER: True}))


@event.listens_for(Session, "before_flush")
def _completar_y_verificar_taller(session: Session, _ctx, _instancias) -> None:
    from app.models.taller import TALLER_PRINCIPAL_ID, TallerMixin
    from app.models.usuario import RolUsuario, Usuario

    hay_contexto = CLAVE_TALLER in session.info
    actual = session.info.get(CLAVE_TALLER)

    for obj in session.new:
        if isinstance(obj, Usuario) and obj.cliente_id is not None and obj.taller_id is None:
            # La cuenta de un cliente es del taller del cliente, no del principal:
            # la activación y el login corren sin contexto de taller.
            obj.taller_id = _taller_del_cliente(session, obj.cliente_id)
        if isinstance(obj, TallerMixin) or (
            isinstance(obj, Usuario) and obj.rol != RolUsuario.superadmin
        ):
            if obj.taller_id is None:
                if hay_contexto and actual is None:
                    raise TallerAjenoError("La plataforma no puede crear datos de un taller")
                # Sin contexto (scripts y tests): el taller principal.
                obj.taller_id = actual if hay_contexto else TALLER_PRINCIPAL_ID
            elif hay_contexto and obj.taller_id != actual:
                raise TallerAjenoError("La fila pertenece a otro taller")

    for obj in (*session.new, *session.dirty):
        if (
            isinstance(obj, Usuario)
            and obj.cliente_id is not None
            and (obj in session.new or inspect(obj).attrs.cliente_id.history.has_changes())
            and obj.taller_id != _taller_del_cliente(session, obj.cliente_id)
        ):
            raise TallerAjenoError("El cliente de la cuenta es de otro taller")

    if hay_contexto:
        for obj in session.dirty:
            if isinstance(obj, TallerMixin) and obj.taller_id != actual:
                raise TallerAjenoError("La fila pertenece a otro taller")
