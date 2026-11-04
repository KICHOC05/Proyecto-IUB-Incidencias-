"""Contexto minimo y vigente de acceso para el servicio auxiliar."""
import logging
import psycopg2
from fastapi import APIRouter, Depends, HTTPException
from app.api.dependencies import get_current_user, _USER_REPOSITORY
from app.core.database import database_error_message

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get('/auth/contexto-notificaciones', tags=['Autenticacion'])
def notification_context(user: dict = Depends(get_current_user)):
    admin = any(role.get('codigo') == 'ADMINISTRADOR' for role in user.get('roles', []))
    try:
        can_read = admin and _USER_REPOSITORY.has_permission(user_id=user['usuario_id'], module_code='INCIDENCIAS', permission='leer')
    except psycopg2.Error as exc:
        logger.error('Error al validar contexto: %s', database_error_message(exc))
        raise HTTPException(status_code=503, detail='No fue posible validar los permisos de notificaciones') from exc
    return {'public_id': user['public_id'], 'puede_ver_incidencias': bool(can_read)}
