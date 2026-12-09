"""Configuracion segura del informe Power BI para administradores."""
import logging

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import require_admin_permission
from app.core.config import PowerBiConfigError, powerbi_config
from app.models.powerbi import PowerBiEmbedConfig

logger = logging.getLogger(__name__)
router = APIRouter(prefix='/powerbi', tags=['Power BI'], responses={
    401: {'description': 'Autenticacion requerida'},
    403: {'description': 'Rol administrador o permiso INCIDENCIAS.leer insuficiente'},
    503: {'description': 'Configuracion del informe Power BI incompleta o invalida'},
})
_EMBED_PERMISSION = require_admin_permission('leer', 'INCIDENCIAS')


@router.get('/embed-config', response_model=PowerBiEmbedConfig)
def get_embed_config(current_user: dict = Depends(_EMBED_PERMISSION)):
    """Devuelve la configuracion de solo lectura del Secure Embed.

    No genera tokens, no usa OAuth, no modifica el informe y no expone secretos.
    La autorizacion real de Microsoft Power BI sigue siendo responsabilidad del
    servicio Secure Embed.
    """
    try:
        config = powerbi_config()
    except PowerBiConfigError as exc:
        logger.warning('Power BI no configurado: %s', exc)
        raise HTTPException(
            status_code=503,
            detail='La integración de Power BI no está configurada',
        ) from exc
    return PowerBiEmbedConfig(
        report_id=config.report_id,
        workspace_id=config.workspace_id,
        tenant_id=config.tenant_id,
        embed_url=config.embed_url,
    )
