"""Creacion desde QR y listado/detalle exclusivos del administrador."""
from contextlib import contextmanager
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response
from app.api.dependencies import get_current_user, require_permission, require_admin_permission
from app.api.catalogo_errors import catalog_errors
from app.models.incidencia import IncidenciaCreate, IncidenciaResponse, IncidenciaListQuery, IncidenciaListResponse, IncidenciaOpciones
from app.repositories.incidencia_repo import IncidenciaRepository, InitialStateError, IncidentRequestConflict, IncidentPermissionError
from app.repositories.qr_ubicacion_repo import QrUnavailableError

router = APIRouter(prefix='/incidencias', tags=['Incidencias'], responses={
    401: {'description': 'Autenticacion requerida'}, 403: {'description': 'Rol o permiso INCIDENCIAS insuficiente'},
    404: {'description': 'Registro inexistente'}, 409: {'description': 'Solicitud reutilizada con datos diferentes o conflicto de folio'},
    410: {'description': 'QR vencido o espacio inactivo'}, 422: {'description': 'Datos o referencias invalidos'},
    503: {'description': 'PostgreSQL no disponible o estado inicial sin configurar'},
})
_REPOSITORY = IncidenciaRepository()
_CREATE_PERMISSION = require_permission('INCIDENCIAS', 'crear')


def require_reporter(current_user: dict = Depends(get_current_user)):
    if not any(role.get('codigo') in {'ESTUDIANTE', 'DOCENTE', 'ADMINISTRADOR'} for role in current_user.get('roles', [])):
        raise HTTPException(status_code=403, detail='Esta cuenta no puede registrar incidencias')
    return _CREATE_PERMISSION(current_user)


@contextmanager
def incidence_errors():
    with catalog_errors():
        try:
            yield
        except InitialStateError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except QrUnavailableError as exc:
            raise HTTPException(status_code=410, detail='El QR vencio o su ubicacion ya no esta disponible') from exc
        except IncidentRequestConflict as exc:
            raise HTTPException(status_code=409, detail='Esta solicitud ya fue utilizada con otros datos; no se creo otra incidencia') from exc
        except IncidentPermissionError as exc:
            raise HTTPException(status_code=403, detail='Tu cuenta o permiso para registrar incidencias ya no esta disponible') from exc


@router.get('/opciones', response_model=IncidenciaOpciones)
def form_options(current_user: dict = Depends(require_reporter)):
    """Opciones activas; no habilita el CRUD de categorias ni estados."""
    with incidence_errors():
        return _REPOSITORY.options()


@router.post('', response_model=IncidenciaResponse, status_code=201, responses={200: {'description': 'Reintento de una solicitud ya registrada'}})
def create_incident(data: IncidenciaCreate, response: Response, current_user: dict = Depends(require_reporter)):
    with incidence_errors():
        result, created = _REPOSITORY.create(data.model_dump(), actor_id=current_user['usuario_id'])
        response.status_code = 201 if created else 200
        return result


@router.get('', response_model=IncidenciaListResponse)
def list_incidents(params: IncidenciaListQuery = Depends(), current_user: dict = Depends(require_admin_permission('leer', 'INCIDENCIAS'))):
    if params.fecha_desde and params.fecha_hasta and params.fecha_desde > params.fecha_hasta:
        raise HTTPException(status_code=422, detail='La fecha inicial no puede ser posterior a la fecha final')
    with incidence_errors():
        return _REPOSITORY.list(**params.model_dump())


@router.get('/{public_id}', response_model=IncidenciaResponse)
def get_incident(public_id: UUID, current_user: dict = Depends(require_admin_permission('leer', 'INCIDENCIAS'))):
    with incidence_errors():
        return _REPOSITORY.get(public_id)
