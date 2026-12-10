"""Asignacion, toma, cambio de estado y consultas del Modulo 6."""
from contextlib import contextmanager
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.catalogo_errors import catalog_errors
from app.api.dependencies import (
    get_current_user,
    require_admin_permission,
    require_permission,
)
from app.models.asignacion import (
    AreaResponsableResponse,
    AsignacionCreate,
    AsignacionListQuery,
    AsignacionListResponse,
    AsignacionResponse,
    CambioEstadoCreate,
    EstadoActualResponse,
    HistorialListResponse,
    IncidenciaGestionListResponse,
)
from app.models.incidencia import IncidenciaListQuery
from app.repositories.asignacion_repo import (
    IncidentAlreadyAssignedError,
    IncidentNotFoundError,
    IncidentNotAvailableError,
    OperationForbiddenError,
    PermissionRevokedError,
    ResponsableInactiveError,
    ResponsableNotAllowedError,
    ResponsableNotFoundError,
    AreaResolutionError,
    StateNotFoundError,
    StateTransitionError,
    AssignmentRepository,
)

router = APIRouter(prefix='/incidencias', tags=['Asignaciones'], responses={
    401: {'description': 'Autenticacion requerida'},
    403: {'description': 'Rol o permiso insuficiente'},
    404: {'description': 'Incidencia o responsable inexistente'},
    409: {'description': 'Incidencia no disponible o transicion no permitida'},
    422: {'description': 'Datos, estado o area invalidos'},
    503: {'description': 'PostgreSQL no disponible'},
})

_REPOSITORY = AssignmentRepository()
_ASSIGN_CREATE = require_permission('ASIGNACIONES', 'crear')
_ASSIGN_READ = require_permission('ASIGNACIONES', 'leer')
_TAKE_PERMISSION = require_permission('ASIGNACIONES', 'editar')
_STATE_PERMISSION = require_permission('INCIDENCIAS', 'editar')
_ADMIN_HISTORY = require_admin_permission('leer', 'ASIGNACIONES')

_RESPONSIBLE_ROLES = {'RESPONSABLE', 'ADMINISTRADOR'}


def require_taker(current_user: dict = Depends(get_current_user)):
    """Solo responsables (o administradores) con permiso de edicion pueden tomar."""
    roles = {role.get('codigo') for role in current_user.get('roles', [])}
    if not roles & _RESPONSIBLE_ROLES:
        raise HTTPException(
            status_code=403,
            detail='Solo un responsable puede tomar incidencias',
        )
    return _TAKE_PERMISSION(current_user)


@contextmanager
def gestion_errors():
    with catalog_errors():
        try:
            yield
        except IncidentNotFoundError as exc:
            raise HTTPException(status_code=404, detail='La incidencia no existe') from exc
        except ResponsableNotFoundError as exc:
            raise HTTPException(status_code=404, detail='El responsable no existe') from exc
        except ResponsableInactiveError as exc:
            raise HTTPException(status_code=422, detail='El responsable no esta activo') from exc
        except ResponsableNotAllowedError as exc:
            raise HTTPException(
                status_code=422,
                detail='El usuario no tiene rol o permiso para atender incidencias',
            ) from exc
        except AreaResolutionError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except StateNotFoundError as exc:
            raise HTTPException(
                status_code=422, detail=str(exc) or 'El estado solicitado no existe'
            ) from exc
        except StateTransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except IncidentAlreadyAssignedError as exc:
            raise HTTPException(
                status_code=409,
                detail='La incidencia ya esta asignada a ese responsable',
            ) from exc
        except IncidentNotAvailableError as exc:
            raise HTTPException(
                status_code=409,
                detail='La incidencia ya no esta disponible para tomar',
            ) from exc
        except OperationForbiddenError as exc:
            raise HTTPException(
                status_code=403,
                detail=str(exc) or 'No puede gestionar esta incidencia',
            ) from exc
        except PermissionRevokedError as exc:
            raise HTTPException(
                status_code=403,
                detail='Tu rol o permiso ya no permite esta operacion',
            ) from exc


@router.get('/areas', response_model=list[AreaResponsableResponse])
def list_responsible_areas(current_user: dict = Depends(_ASSIGN_READ)):
    """Areas activas para asignar responsables."""
    with gestion_errors():
        return _REPOSITORY.list_areas()


@router.get('/disponibles', response_model=IncidenciaGestionListResponse)
def list_available_incidents(
    params: IncidenciaListQuery = Depends(),
    current_user: dict = Depends(_ASSIGN_READ),
):
    """Incidencias activas, no finales y sin asignacion vigente."""
    if params.fecha_desde and params.fecha_hasta and params.fecha_desde > params.fecha_hasta:
        raise HTTPException(
            status_code=422,
            detail='La fecha inicial no puede ser posterior a la fecha final',
        )
    with gestion_errors():
        return _REPOSITORY.list_available(params.model_dump())


@router.get('/asignadas', response_model=IncidenciaGestionListResponse)
def list_my_assigned_incidents(
    params: IncidenciaListQuery = Depends(),
    current_user: dict = Depends(_ASSIGN_READ),
):
    """Incidencias con asignacion vigente del usuario autenticado."""
    if params.fecha_desde and params.fecha_hasta and params.fecha_desde > params.fecha_hasta:
        raise HTTPException(
            status_code=422,
            detail='La fecha inicial no puede ser posterior a la fecha final',
        )
    with gestion_errors():
        return _REPOSITORY.list_assigned(
            params.model_dump(), responsable_id=current_user['usuario_id']
        )


@router.get('/asignaciones', response_model=AsignacionListResponse)
def list_assignments(
    params: AsignacionListQuery = Depends(),
    current_user: dict = Depends(_ASSIGN_READ),
):
    """Asignaciones. El administrador filtra por responsable; otros solo ven las propias."""
    is_admin = _REPOSITORY.is_admin(current_user)
    responsable_public_id = params.responsable_public_id
    if not is_admin:
        if responsable_public_id is not None and responsable_public_id != current_user['public_id']:
            raise HTTPException(
                status_code=403,
                detail='No puede consultar asignaciones de otro responsable',
            )
        responsable_public_id = current_user['public_id']
    with gestion_errors():
        return _REPOSITORY.list_assignments(
            params.model_dump(),
            responsable_public_id=responsable_public_id,
            incidencia_public_id=params.incidencia_public_id,
        )


@router.post('/{public_id}/asignaciones', response_model=AsignacionResponse, status_code=201)
def assign_incident(
    public_id: UUID,
    data: AsignacionCreate,
    current_user: dict = Depends(_ASSIGN_CREATE),
):
    """Asigna o reasigna una incidencia a un responsable autorizado."""
    with gestion_errors():
        return _REPOSITORY.assign(
            public_id, data.model_dump(),
            actor_id=current_user['usuario_id'], actor_user=current_user,
        )


@router.post('/{public_id}/tomar', response_model=AsignacionResponse, status_code=201)
def take_incident(public_id: UUID, current_user: dict = Depends(require_taker)):
    """Toma una incidencia disponible mediante bloqueo transaccional."""
    with gestion_errors():
        return _REPOSITORY.take(
            public_id,
            actor_id=current_user['usuario_id'], actor_user=current_user,
        )


@router.patch('/{public_id}/estado', response_model=EstadoActualResponse)
def change_incident_state(
    public_id: UUID,
    data: CambioEstadoCreate,
    current_user: dict = Depends(_STATE_PERMISSION),
):
    """Cambia el estado validando catalogo, permisos y transicion."""
    with gestion_errors():
        return _REPOSITORY.change_state(
            public_id, data.model_dump(),
            actor_id=current_user['usuario_id'], actor_user=current_user,
        )


@router.get('/{public_id}/asignaciones', response_model=AsignacionListResponse)
def list_incident_assignments(
    public_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(_ASSIGN_READ),
):
    """Historial de asignaciones de una incidencia."""
    with gestion_errors():
        return _REPOSITORY.list_incident_assignments(
            public_id, viewer_id=current_user['usuario_id'],
            is_admin=_REPOSITORY.is_admin(current_user),
            page=page, page_size=page_size,
        )


@router.get('/{public_id}/estado', response_model=EstadoActualResponse)
def get_incident_status(public_id: UUID, current_user: dict = Depends(get_current_user)):
    """Estado actual; solo administrador o responsable vigente."""
    with gestion_errors():
        return _REPOSITORY.get_status(
            public_id, viewer_id=current_user['usuario_id'],
            is_admin=_REPOSITORY.is_admin(current_user),
        )


@router.get('/{public_id}/historial', response_model=HistorialListResponse)
def get_incident_history(
    public_id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(_ADMIN_HISTORY),
):
    """Trazabilidad de estados; exclusiva de administradores."""
    with gestion_errors():
        return _REPOSITORY.list_history(public_id, page=page, page_size=page_size)
