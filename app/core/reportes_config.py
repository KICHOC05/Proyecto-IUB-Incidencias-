"""Configuracion del modulo de reportes leida exclusivamente del entorno."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from email_validator import EmailNotValidError, validate_email

load_dotenv()

REPORT_TIMEZONE = os.getenv('REPORT_TIMEZONE', 'America/Bogota').strip() or 'America/Bogota'
BREVO_API_URL = 'https://api.brevo.com/v3/smtp/email'
BREVO_MAX_ATTACHMENT_BYTES = 4 * 1024 * 1024


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name, str(default))
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f'{name} debe ser un numero entero') from exc
    if value <= 0:
        raise RuntimeError(f'{name} debe ser mayor que cero')
    return value


def max_export_rows() -> int:
    """Tope configurable de filas por exportacion y por correo."""
    return _positive_int('REPORTS_MAX_EXPORT_ROWS', 5000)


def max_range_days() -> int:
    """Dias maximos permitidos entre fecha inicial y final."""
    return _positive_int('REPORTS_MAX_RANGE_DAYS', 366)


def max_preview_page_size() -> int:
    return _positive_int('REPORTS_MAX_PREVIEW_PAGE_SIZE', 100)


def logo_path() -> Path | None:
    """Ruta opcional al logotipo institucional; no se inventa un recurso."""
    raw = os.getenv('REPORTS_LOGO_PATH', '').strip()
    if not raw:
        return None
    path = Path(raw)
    return path if path.is_file() else None


@dataclass(frozen=True)
class BrevoConfig:
    api_key: str
    sender_email: str
    sender_name: str
    timeout: int


class BrevoNotConfiguredError(Exception):
    """Faltan variables de entorno obligatorias para enviar correo."""


def brevo_config() -> BrevoConfig:
    """Lee Brevo en cada envio para no requerir configuracion en pruebas."""
    api_key = os.getenv('BREVO_API_KEY', '').strip()
    raw_sender = os.getenv('BREVO_SENDER_EMAIL', '').strip()
    sender_name = os.getenv('BREVO_SENDER_NAME', '').strip() or 'Incidencias IUB'
    if not api_key or not raw_sender:
        raise BrevoNotConfiguredError('El servicio de correo no esta configurado')
    try:
        sender_email = validate_email(
            raw_sender, check_deliverability=False,
        ).normalized
    except EmailNotValidError as exc:
        raise BrevoNotConfiguredError('BREVO_SENDER_EMAIL no es valido') from exc
    try:
        timeout = int(os.getenv('BREVO_TIMEOUT', '20'))
    except (TypeError, ValueError) as exc:
        raise BrevoNotConfiguredError('BREVO_TIMEOUT no es un numero valido') from exc
    if timeout <= 0:
        raise BrevoNotConfiguredError('BREVO_TIMEOUT debe ser mayor que cero')
    return BrevoConfig(
        api_key=api_key, sender_email=sender_email,
        sender_name=sender_name, timeout=timeout,
    )
