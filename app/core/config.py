"""Configuraciones globales del backend obtenidas del entorno."""
import os
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from dotenv import load_dotenv

load_dotenv()

# El estado se crea/administra desde el catalogo existente, nunca al arrancar.
INCIDENCIA_ESTADO_INICIAL = os.getenv('INCIDENCIA_ESTADO_INICIAL', 'ABIERTA').strip().upper()

# Origen local del WebView de Capacitor Android (server.androidScheme=https).
MOBILE_APP_ORIGINS = ('https://localhost',)


def parse_cors_origins(value, production=False):
    """Acepta origenes exactos; una URL con ruta o comodin no es un origen."""
    if not value or not value.strip():
        if production:
            raise RuntimeError('Configura CORS_ORIGINS con el origen HTTPS del frontend')
        value = 'http://localhost:5173,http://127.0.0.1:5173'
    origins = []
    for item in value.split(','):
        origin = item.strip().rstrip('/')
        if not origin:
            continue
        try:
            parts = urlsplit(origin)
            valid = (parts.scheme in ('http', 'https') and parts.hostname and
                     not parts.username and not parts.password and not parts.path and
                     not parts.query and not parts.fragment and '*' not in origin)
            parts.port  # Valida tambien los puertos mal formados.
        except ValueError:
            valid = False
        if not valid or (production and parts.scheme != 'https'):
            raise RuntimeError('CORS_ORIGINS debe contener origenes HTTP(S) exactos; HTTPS en produccion')
        if origin not in origins:
            origins.append(origin)
    if not origins:
        raise RuntimeError('CORS_ORIGINS debe contener al menos un origen')
    for origin in MOBILE_APP_ORIGINS:
        if origin not in origins:
            origins.append(origin)
    return origins


# Bearer no necesita cookies. Render nunca hereda los origenes locales por defecto.
CORS_ORIGINS = parse_cors_origins(
    os.getenv('CORS_ORIGINS'),
    production=os.getenv('RENDER') == 'true' or os.getenv('ENVIRONMENT') == 'production',
)


class PowerBiConfigError(Exception):
    """La configuracion del informe no esta completa o no es segura."""


@dataclass(frozen=True)
class PowerBiConfig:
    workspace_id: str
    report_id: str
    tenant_id: str
    embed_url: str


_POWERBI_VARIABLES = (
    'POWERBI_WORKSPACE_ID', 'POWERBI_REPORT_ID', 'POWERBI_TENANT_ID',
    'POWERBI_EMBED_URL',
)


def powerbi_config() -> PowerBiConfig:
    """Lee y valida la configuracion Secure Embed sin exponer valores sensibles."""
    values = {name: os.getenv(name, '').strip() for name in _POWERBI_VARIABLES}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise PowerBiConfigError('Faltan variables: ' + ', '.join(missing))

    identifiers = {}
    for name in ('POWERBI_WORKSPACE_ID', 'POWERBI_REPORT_ID', 'POWERBI_TENANT_ID'):
        try:
            identifiers[name] = str(UUID(values[name]))
        except (ValueError, AttributeError, TypeError) as exc:
            raise PowerBiConfigError(f'{name} no contiene un UUID valido') from exc

    embed_url = values['POWERBI_EMBED_URL']
    try:
        parts = urlsplit(embed_url)
        parts.port
    except ValueError as exc:
        raise PowerBiConfigError('POWERBI_EMBED_URL no es una URL valida') from exc
    if (
        parts.scheme != 'https'
        or (parts.hostname or '').lower() != 'app.powerbi.com'
        or parts.username or parts.password
        or parts.path.rstrip('/') != '/reportEmbed'
    ):
        raise PowerBiConfigError('POWERBI_EMBED_URL no es una URL Secure Embed valida')

    query = parse_qs(parts.query)
    if (
        query.get('reportId', [''])[0].lower() != identifiers['POWERBI_REPORT_ID']
        or query.get('ctid', [''])[0].lower() != identifiers['POWERBI_TENANT_ID']
    ):
        raise PowerBiConfigError('POWERBI_EMBED_URL no coincide con el informe o tenant configurado')

    return PowerBiConfig(
        workspace_id=identifiers['POWERBI_WORKSPACE_ID'],
        report_id=identifiers['POWERBI_REPORT_ID'],
        tenant_id=identifiers['POWERBI_TENANT_ID'],
        embed_url=embed_url,
    )
