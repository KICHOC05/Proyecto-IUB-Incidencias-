"""Modelos Pydantic de entrada y salida para autenticacion."""
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


class LoginRequest(BaseModel):
    """Credenciales necesarias para iniciar sesion."""

    correo: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("correo")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Usa el mismo formato canonico que el repositorio de usuarios."""
        return str(value).strip().lower()


class TokenResponse(BaseModel):
    """Token que el cliente usara en el encabezado Authorization."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(gt=0)
