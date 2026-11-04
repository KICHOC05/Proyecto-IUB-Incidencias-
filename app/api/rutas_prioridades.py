"""Catalogo prioridades del script 02; escrituras exclusivas del administrador."""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from app.api.dependencies import require_admin_permission, get_current_user, require_permission
from app.api.catalogo_errors import catalog_errors
from app.models.catalogo import CatalogListQuery
from app.models.prioridad import PrioridadCreate, PrioridadUpdate, PrioridadResponse, PrioridadListResponse
from app.repositories.prioridad_repo import PrioridadRepository

router = APIRouter(prefix="/prioridades", tags=["Prioridades"], responses={
    401: {"description": "Autenticacion requerida"},
    403: {"description": "Rol o permiso INCIDENCIAS insuficiente"},
    404: {"description": "Registro inexistente o no disponible"},
    409: {"description": "Codigo o nivel duplicado o conflicto de referencias"},
    422: {"description": "Datos invalidos"},
    503: {"description": "PostgreSQL no disponible"},
})
_REPOSITORY = PrioridadRepository()

_READ_PERMISSION = require_permission("INCIDENCIAS", "leer")


def _is_admin(user):
    return any(role.get('codigo') == 'ADMINISTRADOR' for role in user.get('roles', []))


def priority_reader(current_user: dict = Depends(get_current_user)):
    """Estudiantes y docentes consultan opciones; solo ADMINISTRADOR administra."""
    roles = {role.get('codigo') for role in current_user.get('roles', [])}
    if not roles.intersection({'ADMINISTRADOR', 'ESTUDIANTE', 'DOCENTE'}):
        raise HTTPException(status_code=403, detail='Solo administradores, estudiantes y docentes pueden consultar prioridades')
    return _READ_PERMISSION(current_user)


@router.get("", response_model=PrioridadListResponse)
def list_records(params: CatalogListQuery = Depends(), current_user: dict = Depends(priority_reader)):
    """Lista paginada; estudiantes y docentes solo reciben prioridades activas."""
    with catalog_errors():
        filters = params.model_dump()
        if not _is_admin(current_user):
            filters['estado'] = True
        return _REPOSITORY.list(**filters)


@router.get("/{public_id}", response_model=PrioridadResponse)
def get_record(public_id: UUID, current_user: dict = Depends(priority_reader)):
    with catalog_errors():
        record = _REPOSITORY.get(public_id)
        if not _is_admin(current_user) and not record['estado']:
            raise HTTPException(status_code=404, detail='La prioridad no esta disponible')
        return record


@router.post("", response_model=PrioridadResponse, status_code=201)
def create_record(data: PrioridadCreate, current_user: dict = Depends(require_admin_permission("crear", "INCIDENCIAS"))):
    with catalog_errors():
        return _REPOSITORY.create(data.model_dump())


@router.patch("/{public_id}", response_model=PrioridadResponse)
def update_record(public_id: UUID, data: PrioridadUpdate, current_user: dict = Depends(require_admin_permission("editar", "INCIDENCIAS"))):
    """Edita solo los campos enviados. estado=true permite reactivar."""
    with catalog_errors():
        return _REPOSITORY.update(public_id, data.model_dump(exclude_unset=True))


@router.delete("/{public_id}", response_model=PrioridadResponse)
def deactivate_record(public_id: UUID, current_user: dict = Depends(require_admin_permission("eliminar", "INCIDENCIAS"))):
    """Baja logica sin eliminar incidencias ni referencias."""
    with catalog_errors():
        return _REPOSITORY.deactivate(public_id)
