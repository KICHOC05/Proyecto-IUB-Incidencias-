"""Rutas administrativas para consultar y crear usuarios."""
import psycopg2
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import require_permission
from app.core.security import hash_password
from app.repositories.usuarios import (
    RoleNotFoundError,
    UserEmailAlreadyExistsError,
    UserRepository,
)
from app.schemas.users import (
    UserCreate,
    UserListQuery,
    UserListResponse,
    UserResponse,
)

router = APIRouter(prefix="/users", tags=["Usuarios"])
_USER_REPOSITORY = UserRepository()


@router.get("", response_model=UserListResponse)
def list_users(
    params: UserListQuery = Depends(),
    _current_user: dict = Depends(require_permission("USUARIOS", "leer")),
) -> UserListResponse:
    """Lista usuarios con paginacion, busqueda y filtro de estado."""
    try:
        items, total = _USER_REPOSITORY.list_users(
            page=params.page,
            page_size=params.page_size,
            search=params.search,
            estado=params.estado,
        )
    except psycopg2.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No fue posible consultar los usuarios en PostgreSQL",
        ) from exc

    return UserListResponse(
        items=items,
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    data: UserCreate,
    _current_user: dict = Depends(require_permission("USUARIOS", "crear")),
) -> UserResponse:
    """Crea una cuenta usando un hash Argon2id, nunca la contrasena original."""
    try:
        created_user = _USER_REPOSITORY.create_user(
            correo=str(data.correo),
            nombre=data.nombre,
            apellido=data.apellido,
            password_hash=hash_password(data.password),
            rol_codigo=data.rol_codigo,
        )
    except UserEmailAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El correo ya esta registrado",
        ) from exc
    except RoleNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El rol solicitado no existe o esta inactivo",
        ) from exc
    except psycopg2.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No fue posible crear el usuario en PostgreSQL",
        ) from exc

    return UserResponse.model_validate(created_user)
