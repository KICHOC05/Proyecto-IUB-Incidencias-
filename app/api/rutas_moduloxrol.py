"""CRUD administrativo de moduloxrol, protegido por el modulo USUARIOS."""
from uuid import UUID
from fastapi import APIRouter, Depends
from app.api.dependencies import require_admin_permission
from app.api.catalogo_errors import catalog_errors
from app.models.moduloxrol import ModuloXRolCreate, ModuloXRolUpdate, ModuloXRolResponse, ModuloXRolListResponse, ModuloXRolListQuery
from app.repositories.moduloxrol_repo import ModuloXRolRepository

router = APIRouter(prefix="/moduloxrol", tags=["Permisos por rol"], responses={
    401: {"description": "Autenticacion requerida"},
    403: {"description": "Se requiere ADMINISTRADOR y permiso USUARIOS"},
    404: {"description": "Registro inexistente"},
    409: {"description": "Codigo o relacion duplicados; conflicto de referencias"},
    422: {"description": "Datos invalidos o referencia inexistente/inactiva"},
    503: {"description": "PostgreSQL no disponible"},
})
_REPOSITORY = ModuloXRolRepository()


@router.get("", response_model=ModuloXRolListResponse)
def list_records(params: ModuloXRolListQuery = Depends(), current_user: dict = Depends(require_admin_permission("leer", "USUARIOS"))):
    """Lista paginada con busqueda, estado y filtros por UUID de las relaciones."""
    with catalog_errors():
        return _REPOSITORY.list(**params.model_dump())


@router.get("/{public_id}", response_model=ModuloXRolResponse)
def get_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("leer", "USUARIOS"))):
    with catalog_errors():
        return _REPOSITORY.get(public_id)


@router.post("", response_model=ModuloXRolResponse, status_code=201)
def create_record(data: ModuloXRolCreate, current_user: dict = Depends(require_admin_permission("crear", "USUARIOS"))):
    with catalog_errors():
        return _REPOSITORY.create(data.model_dump())


@router.patch("/{public_id}", response_model=ModuloXRolResponse)
def update_record(public_id: UUID, data: ModuloXRolUpdate, current_user: dict = Depends(require_admin_permission("editar", "USUARIOS"))):
    """Edita solo los campos enviados; estado=true permite reactivar."""
    with catalog_errors():
        return _REPOSITORY.update(public_id, data.model_dump(exclude_unset=True))


@router.delete("/{public_id}", response_model=ModuloXRolResponse)
def deactivate_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("eliminar", "USUARIOS"))):
    """Baja logica idempotente; conserva registros y relaciones."""
    with catalog_errors():
        return _REPOSITORY.deactivate(public_id)
