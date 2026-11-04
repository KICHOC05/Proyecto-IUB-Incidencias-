"""CRUD administrativo de edificios. Todas las rutas exigen ADMINISTRADOR."""
from uuid import UUID
from fastapi import APIRouter, Depends
from app.api.dependencies import require_admin_permission
from app.api.catalogo_errors import catalog_errors
from app.models.edificio import EdificioCreate, EdificioUpdate, EdificioResponse, EdificioListResponse
from app.models.catalogo import CatalogListQuery
from app.repositories.edificio_repo import EdificioRepository

router = APIRouter(prefix="/edificios", tags=["Edificios"], responses={
    401: {"description": "Autenticacion requerida"},
    403: {"description": "Se requiere ADMINISTRADOR y permiso UBICACIONES_QR"},
    404: {"description": "Registro inexistente"},
    409: {"description": "Codigo duplicado o conflicto de referencias"},
    503: {"description": "PostgreSQL no disponible"},
})
_REPOSITORY = EdificioRepository()


@router.get("", response_model=EdificioListResponse)
def list_records(params: CatalogListQuery = Depends(), current_user: dict = Depends(require_admin_permission("leer"))):
    """Lista paginada; incluye filtro de estado y busqueda."""
    with catalog_errors():
        return _REPOSITORY.list(**params.model_dump())


@router.get("/{public_id}", response_model=EdificioResponse)
def get_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("leer"))):
    with catalog_errors():
        return _REPOSITORY.get(public_id)


@router.post("", response_model=EdificioResponse, status_code=201)
def create_record(data: EdificioCreate, current_user: dict = Depends(require_admin_permission("crear"))):
    with catalog_errors():
        return _REPOSITORY.create(data.model_dump())


@router.patch("/{public_id}", response_model=EdificioResponse)
def update_record(public_id: UUID, data: EdificioUpdate, current_user: dict = Depends(require_admin_permission("editar"))):
    with catalog_errors():
        return _REPOSITORY.update(public_id, data.model_dump(exclude_unset=True))


@router.delete("/{public_id}", response_model=EdificioResponse)
def deactivate_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("eliminar"))):
    """Baja logica idempotente; no borra registros ni referencias."""
    with catalog_errors():
        return _REPOSITORY.deactivate(public_id)
