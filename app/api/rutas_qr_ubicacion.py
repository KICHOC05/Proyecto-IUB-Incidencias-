"""CRUD administrativo de qr-ubicacion. Todas las rutas exigen ADMINISTRADOR."""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from app.api.dependencies import require_admin_permission
from app.api.catalogo_errors import catalog_errors
from app.models.qr_ubicacion import QrUbicacionCreate, QrUbicacionUpdate, QrUbicacionResponse, QrUbicacionListResponse, QrUbicacionListQuery
from app.repositories.qr_ubicacion_repo import QrUbicacionRepository, QrUnavailableError
from app.models.qr_ubicacion import QrScanContext

router = APIRouter(prefix="/qr-ubicacion", tags=["QR de ubicacion"], responses={
    401: {"description": "Autenticacion requerida"},
    403: {"description": "Se requiere ADMINISTRADOR y permiso UBICACIONES_QR"},
    404: {"description": "Registro inexistente"},
    409: {"description": "Codigo duplicado o conflicto de referencias"},
    503: {"description": "PostgreSQL no disponible"},
})
_REPOSITORY = QrUbicacionRepository()
scan_router = APIRouter(prefix='/qr', tags=['Lectura de QR'])


@scan_router.get('/{public_id}/contexto', response_model=QrScanContext, responses={404: {'description': 'QR inexistente'}, 410: {'description': 'QR vencido o inactivo'}, 503: {'description': 'PostgreSQL no disponible'}})
def scan_context(public_id: UUID):
    """Consulta publica limitada a ubicacion; no permite administrar el QR."""
    with catalog_errors():
        try:
            return _REPOSITORY.scan_context(public_id)
        except QrUnavailableError as exc:
            raise HTTPException(status_code=410, detail='El QR esta vencido o su ubicacion no esta disponible') from exc


@router.get("", response_model=QrUbicacionListResponse)
def list_records(params: QrUbicacionListQuery = Depends(), current_user: dict = Depends(require_admin_permission("leer"))):
    """Lista paginada; incluye filtro de estado y busqueda."""
    with catalog_errors():
        return _REPOSITORY.list(**params.model_dump())


@router.get("/{public_id}", response_model=QrUbicacionResponse)
def get_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("leer"))):
    with catalog_errors():
        return _REPOSITORY.get(public_id)


@router.post("", response_model=QrUbicacionResponse, status_code=201)
def create_record(data: QrUbicacionCreate, current_user: dict = Depends(require_admin_permission("crear"))):
    with catalog_errors():
        return _REPOSITORY.create(data.model_dump(), actor_id=current_user["usuario_id"])


@router.patch("/{public_id}", response_model=QrUbicacionResponse)
def update_record(public_id: UUID, data: QrUbicacionUpdate, current_user: dict = Depends(require_admin_permission("editar"))):
    with catalog_errors():
        return _REPOSITORY.update(public_id, data.model_dump(exclude_unset=True))


@router.delete("/{public_id}", response_model=QrUbicacionResponse)
def deactivate_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("eliminar"))):
    """Baja logica idempotente; no borra registros ni referencias."""
    with catalog_errors():
        return _REPOSITORY.deactivate(public_id)
