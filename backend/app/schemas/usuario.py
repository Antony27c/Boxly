from datetime import datetime
from typing import Annotated, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models.usuario import RolUsuario


class UsuarioBase(BaseModel):
    nombre: str = Field(min_length=2, max_length=80)
    apellido: str = Field(min_length=2, max_length=80)
    email: EmailStr
    rol: RolUsuario = RolUsuario.recepcion


class UsuarioCreate(UsuarioBase):
    password: str = Field(min_length=8, max_length=72)
    cliente_id: Optional[int] = Field(default=None, gt=0)

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        if value.isdigit() or value.isalpha():
            raise ValueError("La contraseña debe combinar letras y números")
        return value


class UsuarioUpdate(BaseModel):
    nombre: Optional[str] = Field(default=None, min_length=2, max_length=80)
    apellido: Optional[str] = Field(default=None, min_length=2, max_length=80)
    email: Optional[EmailStr] = None
    rol: Optional[RolUsuario] = None
    activo: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=72)
    cliente_id: Optional[int] = Field(default=None, gt=0)

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if value.isdigit() or value.isalpha():
            raise ValueError("La contraseña debe combinar letras y números")
        return value


class UsuarioResponse(UsuarioBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    activo: bool
    cliente_id: Optional[int] = None
    creado_en: datetime
    actualizado_en: datetime | None = None
    # True: entró con una contraseña temporal y tiene que elegir la suya antes de seguir.
    debe_cambiar_password: bool = False


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class CambioPasswordRequest(BaseModel):
    """Cambio de la clave propia: la actual y la nueva (misma política que el alta)."""

    password_actual: str = Field(min_length=1, max_length=72)
    password_nueva: str = Field(min_length=8, max_length=72)

    @field_validator("password_nueva")
    @classmethod
    def password_strength(cls, value: str) -> str:
        if value.isdigit() or value.isalpha():
            raise ValueError("La contraseña debe combinar letras y números")
        return value


# Columnas String(80): sin espacios de los costados y de 1 a 80 caracteres.
_NombrePropio = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class PerfilUpdate(BaseModel):
    """Datos que cada persona edita de su propio perfil. Cualquier otro campo
    (correo, rol, activo...) se rechaza: el correo tiene su propio flujo con confirmación."""

    model_config = ConfigDict(extra="forbid")

    nombre: Optional[_NombrePropio] = None
    apellido: Optional[_NombrePropio] = None

    @model_validator(mode="after")
    def alguno_presente(self) -> "PerfilUpdate":
        if self.nombre is None and self.apellido is None:
            raise ValueError("Enviá el nombre, el apellido o ambos")
        return self


class CambioEmailSolicitud(BaseModel):
    """Paso 1 del cambio de correo: el correo nuevo y la contraseña actual."""

    email_nuevo: EmailStr = Field(max_length=120)
    password_actual: str = Field(min_length=1, max_length=72)


class CambioEmailConfirmacion(BaseModel):
    """Paso 2: el token del enlace que llegó al correo nuevo."""

    token: str = Field(min_length=10, max_length=2048)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioResponse


class MessageResponse(BaseModel):
    detail: str

class MecanicoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre:str
    apellido:str


class ActivacionInfo(BaseModel):
    """Datos que ve el cliente para confirmarlos antes de crear su contraseña."""

    nombre: str
    apellido: str
    email: str
    dni: str


class ActivacionRequest(BaseModel):
    token: str = Field(min_length=10)
    password: str = Field(min_length=8, max_length=72)
    confirmo_datos: bool

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        if value.isdigit() or value.isalpha():
            raise ValueError("La contraseña debe combinar letras y números")
        return value
