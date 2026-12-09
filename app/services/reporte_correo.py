"""Envio de reportes mediante la API HTTPS de Brevo."""
import base64
import logging

import requests
from email_validator import EmailNotValidError, validate_email

from app.core.reportes_config import (
    BREVO_API_URL, BREVO_MAX_ATTACHMENT_BYTES, BrevoNotConfiguredError,
    brevo_config,
)

logger = logging.getLogger(__name__)

_MIME = {
    'pdf': ('application', 'pdf'),
    'excel': (
        'application',
        'vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    ),
}


class ReporteCorreoError(Exception):
    """Error publico y sin detalles sensibles del envio de correo."""


class ReporteCorreoConfigError(ReporteCorreoError):
    """Falta configuracion del proveedor de correo; no se intenta enviar."""


def validate_recipient(value: str) -> str:
    try:
        return validate_email(value, check_deliverability=False).normalized
    except EmailNotValidError as exc:
        raise ReporteCorreoError('El correo destinatario no es valido') from exc


def send_report_email(*, destinatario: str, asunto: str, mensaje: str,
                      formato: str, filename: str, content: bytes) -> str:
    """Envia el adjunto generado en servidor; nunca acepta rutas del cliente."""
    recipient = validate_recipient(destinatario)
    if formato not in _MIME:
        raise ReporteCorreoError('El formato del reporte no es valido')
    if len(content) >= BREVO_MAX_ATTACHMENT_BYTES:
        raise ReporteCorreoError('El archivo adjunto supera el limite de 4 MB')

    try:
        config = brevo_config()
    except BrevoNotConfiguredError as exc:
        raise ReporteCorreoConfigError(
            'El servicio de correo no esta configurado',
        ) from exc

    payload = {
        'sender': {'name': config.sender_name, 'email': config.sender_email},
        'to': [{'email': recipient}],
        'subject': asunto,
        'textContent': mensaje,
        'attachment': [{
            'content': base64.b64encode(content).decode('ascii'),
            'name': filename,
        }],
    }
    headers = {
        'api-key': config.api_key,
        'accept': 'application/json',
        'content-type': 'application/json',
    }
    try:
        response = requests.post(
            BREVO_API_URL, json=payload, headers=headers, timeout=config.timeout,
        )
    except requests.RequestException as exc:
        logger.error(
            'Fallo de red al enviar correo por Brevo (%s)',
            type(exc).__name__,
        )
        raise ReporteCorreoError('No fue posible enviar el correo') from exc

    if response.status_code not in {200, 201, 202}:
        logger.error('Brevo rechazo el envio (HTTP %s)', response.status_code)
        raise ReporteCorreoError('No fue posible enviar el correo')
    return recipient
