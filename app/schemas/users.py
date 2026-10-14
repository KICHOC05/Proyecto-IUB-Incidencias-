"""Contratos publicos para cuentas de usuario."""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _normalize_email(value: EmailStr) -> str:
    """Mantiene una representacion consistente para busquedas y unicidad."""
    return str(value).strip().lower()


def _normalize_text(value: str) -> str:
    """Evita guardar nombres compuestos solo por espacios."""
    normalized = value.strip()
    if not normalized:
        raise ValueError("El valor no puede estar vacio")
    return normalized


class RoleSummary(BaseModel):
    """Informacion minima del rol visible para el cliente."""

    codigo: str
    nombre: str


class UserCreate(BaseModel):
    """Datos necesarios para crear una cuenta desde una ruta autorizada."""

    correo: EmailStr
    nombre: str = Field(min_length=1, max_length=100)
    apellido: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=128)
    rol_codigo: str = Field(min_length=1, max_length=40)

    _normalize_email_value = field_validator("correo")(_normalize_email)
    _normalize_name_values = field_validator("nombre", "apellido")(_normalize_text)

    @field_validator("rol_codigo")
    @classmethod
    def normalize_role_code(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("El codigo de rol no puede estar vacio")
        return normalized


class UserResponse(BaseModel):
    """Representacion segura de un usuario, sin password_hash ni id interno."""

    model_config = ConfigDict(from_attributes=True)

    public_id: UUID
    correo: EmailStr
    nombre: str
    apellido: str
    rol: RoleSummary
    estado: bool
    creado: datetime
    actualizado: datetime


class UserListQuery(BaseModel):
    """Parametros validados para consultar usuarios de forma paginada."""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    search: str | None = Field(default=None, max_length=100)
    estado: bool | None = None

    @field_validator("search")
    @classmethod
    def normalize_search(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class UserListResponse(BaseModel):
    """Respuesta paginada para la lista de usuarios."""

    items: list[UserResponse]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
