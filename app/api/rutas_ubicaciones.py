"""CRUD administrativo de ubicaciones. Todas las rutas exigen ADMINISTRADOR."""
from uuid import UUID
from fastapi import APIRouter, Depends
from app.api.dependencies import require_admin_permission
from app.api.catalogo_errors import catalog_errors
from app.models.ubicacion import UbicacionCreate, UbicacionUpdate, UbicacionResponse, UbicacionListResponse, UbicacionListQuery
from app.repositories.ubicacion_repo import UbicacionRepository

router = APIRouter(prefix="/ubicaciones", tags=["Ubicaciones"], responses={
    401: {"description": "Autenticacion requerida"},
    403: {"description": "Se requiere ADMINISTRADOR y permiso UBICACIONES_QR"},
    404: {"description": "Registro inexistente"},
    409: {"description": "Codigo duplicado o conflicto de referencias"},
    503: {"description": "PostgreSQL no disponible"},
})
_REPOSITORY = UbicacionRepository()


@router.get("", response_model=UbicacionListResponse)
def list_records(params: UbicacionListQuery = Depends(), current_user: dict = Depends(require_admin_permission("leer"))):
    """Lista paginada; incluye filtro de estado y busqueda."""
    with catalog_errors():
        return _REPOSITORY.list(**params.model_dump())


@router.get("/{public_id}", response_model=UbicacionResponse)
def get_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("leer"))):
    with catalog_errors():
        return _REPOSITORY.get(public_id)


@router.post("", response_model=UbicacionResponse, status_code=201)
def create_record(data: UbicacionCreate, current_user: dict = Depends(require_admin_permission("crear"))):
    with catalog_errors():
        return _REPOSITORY.create(data.model_dump())


@router.patch("/{public_id}", response_model=UbicacionResponse)
def update_record(public_id: UUID, data: UbicacionUpdate, current_user: dict = Depends(require_admin_permission("editar"))):
    with catalog_errors():
        return _REPOSITORY.update(public_id, data.model_dump(exclude_unset=True))


@router.delete("/{public_id}", response_model=UbicacionResponse)
def deactivate_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("eliminar"))):
    """Baja logica idempotente; no borra registros ni referencias."""
    with catalog_errors():
        return _REPOSITORY.deactivate(public_id)
