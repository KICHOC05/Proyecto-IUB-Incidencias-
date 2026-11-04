"""Configuraciones globales del backend obtenidas del entorno."""
import os
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv()

# El estado se crea/administra desde el catalogo existente, nunca al arrancar.
INCIDENCIA_ESTADO_INICIAL = os.getenv('INCIDENCIA_ESTADO_INICIAL', 'ABIERTA').strip().upper()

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
    return origins


# Bearer no necesita cookies. Render nunca hereda los origenes locales por defecto.
CORS_ORIGINS = parse_cors_origins(
    os.getenv('CORS_ORIGINS'),
    production=os.getenv('RENDER') == 'true' or os.getenv('ENVIRONMENT') == 'production',
)
