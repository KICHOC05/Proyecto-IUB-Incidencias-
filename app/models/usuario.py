"""Modelos Pydantic de entrada y salida para las cuentas de usuario."""
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    AliasChoices, BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator,
)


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
    nombre: str = Field(
        min_length=1, max_length=100, validation_alias=AliasChoices("nombre", "nombres")
    )
    apellido: str = Field(
        min_length=1, max_length=100, validation_alias=AliasChoices("apellido", "apellidos")
    )
    password: str = Field(min_length=8, max_length=128)
    rol_codigo: str | None = Field(default=None, min_length=1, max_length=40)
    rol_codigos: list[Annotated[str, Field(min_length=1, max_length=40)]] | None = Field(
        default=None, min_length=1, max_length=100,
        description="Roles que se vincularan en usuario_rol; alternativa a rol_codigo.",
    )

    _normalize_email_value = field_validator("correo")(_normalize_email)
    _normalize_name_values = field_validator("nombre", "apellido")(_normalize_text)

    @field_validator("rol_codigo")
    @classmethod
    def normalize_role_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("El codigo de rol no puede estar vacio")
        return normalized

    @field_validator("rol_codigos")
    @classmethod
    def normalize_role_codes(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        normalized = [code.strip().upper() for code in value]
        if any(not code for code in normalized):
            raise ValueError("El codigo de rol no puede estar vacio")
        return sorted(set(normalized))

    @model_validator(mode="after")
    def validate_role_selection(self):
        if (self.rol_codigo is None) == (self.rol_codigos is None):
            raise ValueError("Indica rol_codigo o rol_codigos, solo uno de los dos")
        return self

    @property
    def role_codes(self) -> list[str]:
        """Unifica solicitudes antiguas y solicitudes de multiples roles."""
        if self.rol_codigos is not None:
            return self.rol_codigos
        assert self.rol_codigo is not None  # Garantizado por validate_role_selection.
        return [self.rol_codigo]


class UserUpdate(BaseModel):
    """Edicion parcial. Omitir campos los conserva; la baja usa DELETE."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={
        "example": {"nombre": "Marisol", "apellido": "Gonzalez", "rol_codigos": ["ESTUDIANTE", "DOCENTE"]}
    })
    correo: EmailStr | None = None
    nombre: str | None = Field(default=None, min_length=1, max_length=100, validation_alias=AliasChoices("nombre", "nombres"))
    apellido: str | None = Field(default=None, min_length=1, max_length=100, validation_alias=AliasChoices("apellido", "apellidos"))
    password: str | None = Field(default=None, min_length=8, max_length=128)
    rol_codigo: str | None = Field(default=None, min_length=1, max_length=40)
    rol_codigos: list[Annotated[str, Field(min_length=1, max_length=40)]] | None = Field(default=None, min_length=1, max_length=100)

    @field_validator("correo")
    @classmethod
    def normalize_email(cls, value):
        return _normalize_email(value) if value is not None else None

    @field_validator("nombre", "apellido")
    @classmethod
    def normalize_names(cls, value):
        return _normalize_text(value) if value is not None else None

    @field_validator("rol_codigo")
    @classmethod
    def normalize_role(cls, value):
        return UserCreate.normalize_role_code(value)

    @field_validator("rol_codigos")
    @classmethod
    def normalize_roles(cls, value):
        return UserCreate.normalize_role_codes(value)

    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set:
            raise ValueError("Indica al menos un campo para editar")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Los campos enviados no pueden ser null")
        if self.rol_codigo is not None and self.rol_codigos is not None:
            raise ValueError("Indica rol_codigo o rol_codigos, solo uno de los dos")
        return self


class UserResponse(BaseModel):
    """Perfil publico sin contrasena_hash ni identificadores bigint internos."""

    model_config = ConfigDict(from_attributes=True)

    public_id: UUID
    correo: EmailStr
    nombre: str
    apellido: str
    rol: RoleSummary | None
    roles: list[RoleSummary]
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
