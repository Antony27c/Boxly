from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import SIN_FILTRO_TALLER
from app.models.cliente import Cliente
from app.models.usuario import RolUsuario, Usuario
from app.schemas.paginacion import ParametrosPagina, aplicar, contar


def get_by_id(db: Session, user_id: int) -> Usuario | None:
    return db.get(Usuario, user_id)


def get_by_email(db: Session, email: str) -> Usuario | None:
    stmt = select(Usuario).where(Usuario.email == email.lower())
    return db.scalar(stmt)


def clientes_por_email(db: Session, email: str) -> list[Cliente]:
    """Todos los clientes con ese correo, de cualquier taller: el mismo correo
    puede estar cargado en más de un taller (el DNI es único por taller)."""
    stmt = select(Cliente).where(func.lower(Cliente.email) == email.lower().strip())
    return list(db.scalars(stmt).all())


def get_by_cliente_id(db: Session, cliente_id: int) -> Usuario | None:
    stmt = select(Usuario).where(Usuario.cliente_id == cliente_id)
    return db.scalar(stmt)


def _stmt_filtrado(*, solo_activos: bool | None, rol: RolUsuario | None):
    stmt = select(Usuario)
    if solo_activos is True:
        stmt = stmt.where(Usuario.activo.is_(True))
    elif solo_activos is False:
        stmt = stmt.where(Usuario.activo.is_(False))
    if rol is not None:
        stmt = stmt.where(Usuario.rol == rol)
    return stmt


def list_usuarios(
    db: Session,
    *,
    solo_activos: bool | None = None,
    rol: RolUsuario | None = None,
    pagina: ParametrosPagina | None = None,
) -> list[Usuario]:
    stmt = _stmt_filtrado(solo_activos=solo_activos, rol=rol).order_by(Usuario.id)
    if pagina is not None:
        stmt = aplicar(stmt, pagina)
    return list(db.scalars(stmt).all())


def contar_usuarios(
    db: Session, *, solo_activos: bool | None = None, rol: RolUsuario | None = None
) -> int:
    return contar(db, _stmt_filtrado(solo_activos=solo_activos, rol=rol))


def contar_administradores_activos(db: Session) -> int:
    """Administradores activos del taller en contexto (el filtro ya lo limita).
    Tiene que quedar al menos uno (docs/Plataforma.md, P1)."""
    stmt = select(Usuario).where(
        Usuario.rol == RolUsuario.administrador,
        Usuario.activo.is_(True),
    )
    return contar(db, stmt)


def email_existe(db: Session, email: str, *, excluir_id: int | None = None) -> bool:
    """El email es único en toda la plataforma: la búsqueda saltea el filtro
    de taller para no chocar con la constraint ni filtrar datos de otro taller."""
    stmt = select(func.count(Usuario.id)).where(Usuario.email == email.lower().strip())
    if excluir_id is not None:
        stmt = stmt.where(Usuario.id != excluir_id)
    stmt = stmt.execution_options(**{SIN_FILTRO_TALLER: True})
    return (db.scalar(stmt) or 0) > 0


def create(
    db: Session,
    *,
    nombre: str,
    apellido: str,
    email: str,
    password_hash: str,
    rol: RolUsuario,
    cliente_id: int | None = None,
    taller_id: int | None = None,
) -> Usuario:
    """``taller_id`` None: el del contexto de la sesión (ver app.db.session)."""
    user = Usuario(
        nombre=nombre.strip(),
        apellido=apellido.strip(),
        email=email.lower().strip(),
        password_hash=password_hash,
        rol=rol,
        cliente_id=cliente_id,
        taller_id=taller_id,
        activo=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update(db: Session, user: Usuario, data: dict) -> Usuario:
    for key, value in data.items():
        setattr(user, key, value)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def soft_delete(db: Session, user: Usuario) -> Usuario:
    user.activo = False
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
