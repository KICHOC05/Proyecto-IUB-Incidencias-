"""Utilidades compartidas por la generacion de documentos de reportes."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.core.reportes_config import REPORT_TIMEZONE

try:
    _ZONE = ZoneInfo(REPORT_TIMEZONE)
except Exception:  # Zona invalida configurada: se conserva la hora recibida.
    _ZONE = None


def local_time(value: datetime | None) -> datetime | None:
    """Convierte una fecha de PostgreSQL a la zona configurada del reporte."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(_ZONE) if _ZONE else value


def format_datetime(value: datetime | None) -> str:
    local = local_time(value)
    return local.strftime('%d/%m/%Y %H:%M') if local else '-'


def format_period(fecha_inicial, fecha_final) -> str:
    return f'{fecha_inicial.strftime("%d/%m/%Y")} al {fecha_final.strftime("%d/%m/%Y")}'


def applicant_name(current_user: dict) -> str:
    name = ' '.join(
        part.strip() for part in (
            str(current_user.get('nombre') or ''), str(current_user.get('apellido') or ''),
        ) if part and part.strip()
    )
    return name or str(current_user.get('correo') or 'Usuario autenticado')


def filters_text(labels: list[str]) -> str:
    return '; '.join(labels) if labels else 'Sin filtros adicionales (solo periodo)'


def build_filename(formato: str, generated_at: datetime | None = None) -> str:
    stamp = (generated_at or datetime.now(timezone.utc)).strftime('%Y%m%d_%H%M%S')
    extension = 'xlsx' if formato == 'excel' else 'pdf'
    return f'reporte_incidencias_{stamp}.{extension}'


def distribution_text(resumen: dict) -> str:
    parts = []
    for etiqueta, key in (('Estado', 'por_estado'), ('Categoria', 'por_categoria'),
                          ('Prioridad', 'por_prioridad')):
        values = resumen.get(key) or []
        if values:
            detalle = ', '.join(f'{item["nombre"]} ({item["total"]})' for item in values)
            parts.append(f'{etiqueta}: {detalle}')
    return ' | '.join(parts)
