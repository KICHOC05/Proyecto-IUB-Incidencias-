"""Rutas administrativas de consulta, creacion, edicion y baja logica."""
import psycopg2
from uuid import UUID
from collections.abc import Callable
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import require_permission
from app.core.security import hash_password
from app.repositories.usuario_repo import (
    RoleNotFoundError,
    UserEmailAlreadyExistsError,
    UserRepository,
    UserNotFoundError,
)
from app.models.usuario import (
    UserCreate,
    UserListQuery,
    UserListResponse,
    UserResponse,
    UserUpdate,
)

router = APIRouter(
    prefix="/users", tags=["Usuarios"],
    responses={
        401: {"description": "Token ausente, invalido o usuario inactivo"},
        403: {"description": "El usuario no tiene el permiso requerido"},
        503: {"description": "PostgreSQL no esta disponible para validar o completar la operacion"},
    },
)
_USER_REPOSITORY = UserRepository()


def _mutation_response(operation: Callable[[], dict]) -> UserResponse:
    try:
        return UserResponse.model_validate(operation())
    except UserNotFoundError as exc:
        raise HTTPException(status_code=404, detail="El usuario no existe") from exc
    except UserEmailAlreadyExistsError as exc:
        raise HTTPException(status_code=409, detail="El correo ya esta registrado") from exc
    except RoleNotFoundError as exc:
        raise HTTPException(status_code=422, detail="Uno o mas roles solicitados no existen o estan inactivos") from exc
    except psycopg2.Error as exc:
        raise HTTPException(status_code=503, detail="No fue posible modificar el usuario en PostgreSQL") from exc


@router.patch("/{public_id}", response_model=UserResponse, responses={404: {"description": "Usuario inexistente"}, 409: {"description": "Correo duplicado"}})
def update_user(
    public_id: UUID,
    data: UserUpdate,
    _current_user: dict = Depends(require_permission("USUARIOS", "editar")),
) -> UserResponse:
    """Edita solo los campos enviados. Los roles enviados reemplazan los anteriores."""
    changes = data.model_dump(exclude_unset=True)
    if "password" in changes:
        changes["password_hash"] = hash_password(changes.pop("password"))
    if "rol_codigo" in changes:
        changes["rol_codigos"] = [changes.pop("rol_codigo")]
    return _mutation_response(lambda: _USER_REPOSITORY.update_user(public_id, changes=changes))


@router.delete("/{public_id}", response_model=UserResponse, responses={404: {"description": "Usuario inexistente"}})
def deactivate_user(
    public_id: UUID,
    _current_user: dict = Depends(require_permission("USUARIOS", "eliminar")),
) -> UserResponse:
    """Da de baja cambiando estado a false, sin borrar datos fisicamente."""
    return _mutation_response(lambda: _USER_REPOSITORY.deactivate_user(public_id))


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
            rol_codigos=data.role_codes,
        )
    except UserEmailAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El correo ya esta registrado",
        ) from exc
    except RoleNotFoundError as exc:
        raise HTTPException(
            status_code=422,
            detail="Uno o mas roles solicitados no existen o estan inactivos",
        ) from exc
    except psycopg2.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No fue posible crear el usuario en PostgreSQL",
        ) from exc

    return UserResponse.model_validate(created_user)
