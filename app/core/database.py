"""Conexión sencilla a PostgreSQL usando la variable DATABASE_URL."""
import os
import json
import logging
import shutil
import subprocess
import time
from contextlib import contextmanager
from ipaddress import IPv4Address
from threading import Lock

import psycopg2
from psycopg2.extensions import parse_dsn
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
_DNS_CACHE: dict[str, tuple[float, tuple[str, ...]]] = {}
_DNS_LOCK = Lock()


def _is_dns_error(error: psycopg2.Error) -> bool:
    detail = str(error).lower()
    return any(text in detail for text in (
        "could not translate host name", "name or service not known", "no such host",
    ))


def _windows_dns_addresses(host: str) -> tuple[str, ...]:
    """Usa el DNS configurado en Windows; conserva las IP solo 30 segundos."""
    with _DNS_LOCK:
        cached = _DNS_CACHE.get(host)
        if cached and cached[0] > time.monotonic():
            return cached[1]
        executable = shutil.which("pwsh.exe") or shutil.which("powershell.exe")
        if not executable:
            raise OSError("PowerShell no esta disponible para resolver DNS")
        environment = dict(os.environ)
        for setting in ("DATABASE_URL", "JWT_SECRET_KEY"):
            environment.pop(setting, None)
        # El host se pasa como dato del entorno, nunca como codigo PowerShell.
        environment["IUB_DB_DNS_HOST"] = host
        command = (
            "$ErrorActionPreference = 'Stop'; "
            "@(Resolve-DnsName -Name $env:IUB_DB_DNS_HOST -Type A -DnsOnly "
            "| Where-Object { $_.Type -eq 'A' } "
            "| Select-Object -ExpandProperty IPAddress -Unique) "
            "| ConvertTo-Json -Compress"
        )
        for attempt in range(2):
            try:
                result = subprocess.run(
                    [executable, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", command],
                    env=environment, capture_output=True, text=True, timeout=12, check=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                break
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                if attempt == 1:
                    raise
                time.sleep(0.2)
        values = json.loads(result.stdout)
        if isinstance(values, str):
            values = [values]
        if not isinstance(values, list) or not values:
            raise ValueError("Windows no devolvio direcciones IPv4")
        addresses = tuple(dict.fromkeys(str(IPv4Address(value)) for value in values))
        _DNS_CACHE[host] = (time.monotonic() + 30, addresses)
        logger.info("PostgreSQL: resolucion DNS alternativa de Windows disponible")
        return addresses


def get_connection():
    """Abre una conexión; el consumidor debe cerrarla."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Falta configurar DATABASE_URL en el archivo .env")
    options = {"connect_timeout": 10, "cursor_factory": RealDictCursor}
    for attempt in range(2):
        try:
            return psycopg2.connect(database_url, **options)
        except psycopg2.OperationalError as original_error:
            if os.name != "nt" or not _is_dns_error(original_error):
                raise
            parameters = parse_dsn(database_url)
            host = parameters.get("host", "")
            if not host or "," in host or parameters.get("hostaddr"):
                raise
            if attempt == 0:
                time.sleep(0.2)
                continue
            try:
                addresses = _windows_dns_addresses(host)
            except (OSError, ValueError, subprocess.SubprocessError):
                # No mostrar stderr de PowerShell ni alterar el error PostgreSQL original.
                raise original_error from None
            try:
                # libpq usa hostaddr para TCP y conserva host para TLS/SNI/autenticacion.
                return psycopg2.connect(
                    database_url, host=",".join([host] * len(addresses)),
                    hostaddr=",".join(addresses), **options,
                )
            except psycopg2.OperationalError:
                with _DNS_LOCK:
                    _DNS_CACHE.pop(host, None)
                raise


def database_error_message(error: Exception) -> str:
    """Diagnostico sin URL, credenciales, tokens ni errores SQL crudos."""
    if isinstance(error, RuntimeError):
        return "Falta configurar DATABASE_URL en el archivo .env."
    if isinstance(error, (psycopg2.errors.UndefinedTable, psycopg2.errors.UndefinedColumn)):
        return (
            "La BD conectada no tiene el esquema esperado de usuarios y permisos. "
            "Verifica que DATABASE_URL apunte a la nueva BD."
        )
    if isinstance(error, psycopg2.errors.InsufficientPrivilege):
        return "El usuario de PostgreSQL no tiene permisos para esta operacion."
    if isinstance(error, psycopg2.OperationalError):
        if _is_dns_error(error):
            return (
                "No se pudo resolver el host de DATABASE_URL (error DNS). "
                "Comprueba la cadena actual de Neon y la resolucion DNS de Windows."
            )
        if "password authentication failed" in str(error).lower():
            return "PostgreSQL rechazo las credenciales. Revisa el usuario y la contrasena de DATABASE_URL."
        return "No se pudo conectar con PostgreSQL. Revisa DATABASE_URL, la red y la disponibilidad de la BD."
    return "No se pudo completar la operacion en PostgreSQL. No se confirmaron cambios."


@contextmanager
def connection_scope():
    """Entrega una conexión y garantiza su cierre al terminar."""
    connection = get_connection()
    try:
        yield connection
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()
