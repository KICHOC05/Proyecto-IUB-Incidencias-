"""Catalogo categorias-incidencia del script 02; escrituras exclusivas del administrador."""
from uuid import UUID
from fastapi import APIRouter, Depends
from app.api.dependencies import require_admin_permission
from app.api.catalogo_errors import catalog_errors
from app.models.catalogo import CatalogListQuery
from app.models.categoria_incidencia import CategoriaIncidenciaCreate, CategoriaIncidenciaUpdate, CategoriaIncidenciaResponse, CategoriaIncidenciaListResponse
from app.repositories.categoria_incidencia_repo import CategoriaIncidenciaRepository

router = APIRouter(prefix="/categorias-incidencia", tags=["Categorias de incidencia"], responses={
    401: {"description": "Autenticacion requerida"},
    403: {"description": "Rol o permiso INCIDENCIAS insuficiente"},
    404: {"description": "Registro inexistente o no disponible"},
    409: {"description": "Codigo duplicado o conflicto de referencias"},
    422: {"description": "Datos invalidos"},
    503: {"description": "PostgreSQL no disponible"},
})
_REPOSITORY = CategoriaIncidenciaRepository()


@router.get("", response_model=CategoriaIncidenciaListResponse)
def list_records(params: CatalogListQuery = Depends(), current_user: dict = Depends(require_admin_permission("leer", "INCIDENCIAS"))):
    """Lista paginada."""
    with catalog_errors():
        return _REPOSITORY.list(**params.model_dump())


@router.get("/{public_id}", response_model=CategoriaIncidenciaResponse)
def get_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("leer", "INCIDENCIAS"))):
    with catalog_errors():
        return _REPOSITORY.get(public_id)


@router.post("", response_model=CategoriaIncidenciaResponse, status_code=201)
def create_record(data: CategoriaIncidenciaCreate, current_user: dict = Depends(require_admin_permission("crear", "INCIDENCIAS"))):
    with catalog_errors():
        return _REPOSITORY.create(data.model_dump())


@router.patch("/{public_id}", response_model=CategoriaIncidenciaResponse)
def update_record(public_id: UUID, data: CategoriaIncidenciaUpdate, current_user: dict = Depends(require_admin_permission("editar", "INCIDENCIAS"))):
    """Edita solo los campos enviados. estado=true permite reactivar."""
    with catalog_errors():
        return _REPOSITORY.update(public_id, data.model_dump(exclude_unset=True))


@router.delete("/{public_id}", response_model=CategoriaIncidenciaResponse)
def deactivate_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("eliminar", "INCIDENCIAS"))):
    """Baja logica sin eliminar incidencias ni referencias."""
    with catalog_errors():
        return _REPOSITORY.deactivate(public_id)
