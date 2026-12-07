"""Configuracion del modulo de reportes leida exclusivamente del entorno."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

REPORT_TIMEZONE = os.getenv('REPORT_TIMEZONE', 'America/Bogota').strip() or 'America/Bogota'


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name, str(default))
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f'{name} debe ser un numero entero') from exc
    if value <= 0:
        raise RuntimeError(f'{name} debe ser mayor que cero')
    return value


def _bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {'1', 'true', 'yes', 'si', 'on'}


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
class SmtpConfig:
    host: str
    port: int
    user: str
    password: str
    sender: str
    use_tls: bool
    use_ssl: bool
    timeout: int


class SmtpNotConfiguredError(Exception):
    """Faltan variables de entorno obligatorias para enviar correo."""


def smtp_config() -> SmtpConfig:
    """Lee SMTP en cada envio para no requerir configuracion en entornos de prueba."""
    host = os.getenv('SMTP_HOST', '').strip()
    user = os.getenv('SMTP_USER', '').strip()
    password = os.getenv('SMTP_PASSWORD', '')
    sender = os.getenv('SMTP_FROM', '').strip() or user
    if not host or not sender:
        raise SmtpNotConfiguredError('El servicio SMTP no esta configurado')
    try:
        port = int(os.getenv('SMTP_PORT', '587'))
    except (TypeError, ValueError) as exc:
        raise SmtpNotConfiguredError('SMTP_PORT no es un numero valido') from exc
    if port <= 0 or port > 65535:
        raise SmtpNotConfiguredError('SMTP_PORT esta fuera de rango')
    try:
        timeout = int(os.getenv('SMTP_TIMEOUT', '20'))
    except (TypeError, ValueError) as exc:
        raise SmtpNotConfiguredError('SMTP_TIMEOUT no es un numero valido') from exc
    use_ssl = _bool('SMTP_USE_SSL')
    use_tls = _bool('SMTP_USE_TLS', default=not use_ssl)
    if use_ssl and use_tls:
        raise SmtpNotConfiguredError('SMTP_USE_SSL y SMTP_USE_TLS son excluyentes')
    return SmtpConfig(
        host=host, port=port, user=user, password=password, sender=sender,
        use_tls=use_tls, use_ssl=use_ssl, timeout=max(1, timeout),
    )
