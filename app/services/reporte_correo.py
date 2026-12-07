"""Envio SMTP de reportes generados por el backend."""
import logging
import smtplib
import ssl
from email.message import EmailMessage

from email_validator import EmailNotValidError, validate_email

from app.core.reportes_config import SmtpNotConfiguredError, smtp_config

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
    """Falta configuracion SMTP; no se intenta conectar."""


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

    try:
        config = smtp_config()
    except SmtpNotConfiguredError as exc:
        raise ReporteCorreoConfigError('El servicio SMTP no esta configurado') from exc

    maintype, subtype = _MIME[formato]
    email = EmailMessage()
    email['From'] = config.sender
    email['To'] = recipient
    email['Subject'] = asunto
    email.set_content(mensaje)
    email.add_attachment(content, maintype=maintype, subtype=subtype, filename=filename)

    server = None
    try:
        if config.use_ssl:
            server = smtplib.SMTP_SSL(
                config.host, config.port, timeout=config.timeout,
                context=ssl.create_default_context(),
            )
        else:
            server = smtplib.SMTP(config.host, config.port, timeout=config.timeout)
        server.ehlo()
        if config.use_tls and not config.use_ssl:
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
        if config.user:
            server.login(config.user, config.password)
        server.send_message(email)
        return recipient
    except smtplib.SMTPAuthenticationError as exc:
        logger.error('SMTP rechazo la autenticacion en %s:%s', config.host, config.port)
        raise ReporteCorreoError('El servidor SMTP rechazo las credenciales') from exc
    except (smtplib.SMTPException, OSError) as exc:
        logger.error('Fallo SMTP en %s:%s (%s)', config.host, config.port, type(exc).__name__)
        raise ReporteCorreoError('No fue posible enviar el correo por SMTP') from exc
    finally:
        if server is not None:
            try:
                server.quit()
            except (smtplib.SMTPException, OSError):
                pass
