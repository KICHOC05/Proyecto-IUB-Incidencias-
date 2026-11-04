"""CRUD administrativo de modulos, protegido por el modulo USUARIOS."""
from uuid import UUID
from fastapi import APIRouter, Depends
from app.api.dependencies import require_admin_permission
from app.api.catalogo_errors import catalog_errors
from app.models.modulo import ModuloCreate, ModuloUpdate, ModuloResponse, ModuloListResponse
from app.models.catalogo import CatalogListQuery
from app.repositories.modulo_repo import ModuloRepository

router = APIRouter(prefix="/modulos", tags=["Modulos"], responses={
    401: {"description": "Autenticacion requerida"},
    403: {"description": "Se requiere ADMINISTRADOR y permiso USUARIOS"},
    404: {"description": "Registro inexistente"},
    409: {"description": "Codigo o relacion duplicados; conflicto de referencias"},
    422: {"description": "Datos invalidos o referencia inexistente/inactiva"},
    503: {"description": "PostgreSQL no disponible"},
})
_REPOSITORY = ModuloRepository()


@router.get("", response_model=ModuloListResponse)
def list_records(params: CatalogListQuery = Depends(), current_user: dict = Depends(require_admin_permission("leer", "USUARIOS"))):
    """Lista paginada con busqueda, estado y filtros por UUID de las relaciones."""
    with catalog_errors():
        return _REPOSITORY.list(**params.model_dump())


@router.get("/{public_id}", response_model=ModuloResponse)
def get_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("leer", "USUARIOS"))):
    with catalog_errors():
        return _REPOSITORY.get(public_id)


@router.post("", response_model=ModuloResponse, status_code=201)
def create_record(data: ModuloCreate, current_user: dict = Depends(require_admin_permission("crear", "USUARIOS"))):
    with catalog_errors():
        return _REPOSITORY.create(data.model_dump())


@router.patch("/{public_id}", response_model=ModuloResponse)
def update_record(public_id: UUID, data: ModuloUpdate, current_user: dict = Depends(require_admin_permission("editar", "USUARIOS"))):
    """Edita solo los campos enviados; estado=true permite reactivar."""
    with catalog_errors():
        return _REPOSITORY.update(public_id, data.model_dump(exclude_unset=True))


@router.delete("/{public_id}", response_model=ModuloResponse)
def deactivate_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("eliminar", "USUARIOS"))):
    """Baja logica idempotente; conserva registros y relaciones."""
    with catalog_errors():
        return _REPOSITORY.deactivate(public_id)
