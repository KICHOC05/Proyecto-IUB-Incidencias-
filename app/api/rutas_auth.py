"""Rutas de inicio de sesion y consulta del usuario autenticado."""
import psycopg2
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.dependencies import get_current_user
from app.core.security import (
    JWT_EXPIRE_MINUTES,
    create_access_token,
    verify_password,
)
from app.repositories.usuario_repo import UserRepository
from app.models.autenticacion import TokenResponse
from app.models.usuario import UserResponse

router = APIRouter(prefix="/auth", tags=["Autenticacion"])
_USER_REPOSITORY = UserRepository()


def _invalid_credentials() -> None:
    """Devuelve siempre el mismo error para no revelar si el correo existe."""
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Correo o contrasena incorrectos",
        headers={"WWW-Authenticate": "Bearer"},
    )


@router.post("/login", response_model=TokenResponse)
def login(form_data: OAuth2PasswordRequestForm = Depends()) -> TokenResponse:
    """Valida credenciales activas y emite un token JWT de acceso.

    OAuth2 usa el campo `username` por convencion; en esta API ese valor
    representa el correo del usuario.
    """
    try:
        # El esquema de autenticacion normaliza el correo dentro del repositorio.
        user = _USER_REPOSITORY.get_for_authentication(form_data.username)
    except psycopg2.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No fue posible validar las credenciales en PostgreSQL",
        ) from exc

    if user is None or not verify_password(form_data.password, user["contrasena_hash"]):
        _invalid_credentials()

    return TokenResponse(
        access_token=create_access_token(user["public_id"]),
        expires_in=JWT_EXPIRE_MINUTES * 60,
    )


@router.get("/me", response_model=UserResponse)
def get_me(current_user: dict = Depends(get_current_user)) -> UserResponse:
    """Devuelve el perfil actual, consultado contra el estado real de la DB."""
    # response_model filtra cualquier campo interno, incluido usuario_id.
    return UserResponse.model_validate(current_user)
