"""Dependencias compartidas para autenticacion y autorizacion."""
from typing import Literal
from uuid import UUID

import jwt
import psycopg2
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.core.security import decode_access_token
from app.repositories.usuarios import UserRepository

Permission = Literal["leer", "crear", "actualizar", "eliminar"]

# OAuth2PasswordBearer documenta el flujo Bearer y permite que Swagger UI
# configure automaticamente el encabezado Authorization.
_OAUTH2_SCHEME = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    auto_error=False,
)
_USER_REPOSITORY = UserRepository()


def _unauthorized() -> None:
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No fue posible validar las credenciales",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    token: str | None = Depends(_OAUTH2_SCHEME),
) -> dict:
    """Valida el Bearer token y devuelve el usuario activo desde PostgreSQL."""
    if not token:
        _unauthorized()

    try:
        payload = decode_access_token(token)
        user_public_id = UUID(str(payload["sub"]))
    except (jwt.InvalidTokenError, ValueError, TypeError):
        _unauthorized()

    try:
        user = _USER_REPOSITORY.get_authenticated_context(user_public_id)
    except psycopg2.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No fue posible validar el usuario en PostgreSQL",
        ) from exc

    if user is None:
        _unauthorized()

    return dict(user)


def require_permission(module_code: str, permission: Permission):
    """Crea una dependencia que exige un permiso activo para un modulo."""
    def permission_dependency(current_user: dict = Depends(get_current_user)) -> dict:
        try:
            permission_exists = _USER_REPOSITORY.has_permission(
                role_id=current_user["rol_id"],
                module_code=module_code,
                permission=permission,
            )
        except psycopg2.Error as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No fue posible validar los permisos en PostgreSQL",
            ) from exc

        if not permission_exists:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="El usuario no tiene permisos para esta operacion",
            )

        return current_user

    return permission_dependency
