"""Funciones de hashing de contrasenas y tokens JWT."""
import os
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import jwt
from dotenv import load_dotenv
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

load_dotenv()


def _required_setting(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Falta configurar {name} en el archivo .env")
    return value


def _positive_integer_setting(name: str, default: int) -> int:
    raw_value = os.getenv(name, str(default))
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise RuntimeError(f"{name} debe ser un numero entero") from exc
    if value <= 0:
        raise RuntimeError(f"{name} debe ser mayor que cero")
    return value


JWT_SECRET_KEY = _required_setting("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES = _positive_integer_setting("JWT_EXPIRE_MINUTES", 30)
PASSWORD_HASHER = PasswordHash.recommended()

if JWT_ALGORITHM != "HS256":
    raise RuntimeError("JWT_ALGORITHM debe ser HS256")
if JWT_SECRET_KEY == "REEMPLAZAR_CON_UNA_CLAVE_ALEATORIA_SEGURA":
    raise RuntimeError("JWT_SECRET_KEY debe reemplazarse por una clave real")
if len(JWT_SECRET_KEY) < 32:
    raise RuntimeError("JWT_SECRET_KEY debe tener al menos 32 caracteres")


def hash_password(password: str) -> str:
    """Genera un hash Argon2id para almacenar la contrasena."""
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Comprueba una contrasena contra un hash almacenado."""
    try:
        return PASSWORD_HASHER.verify(password, password_hash)
    except UnknownHashError:
        # Un hash corrupto no debe convertirse en un error 500 durante el login.
        return False


def create_access_token(
    subject: UUID | str,
    expires_delta: timedelta | None = None,
) -> str:
    """Crea un JWT de acceso con identificadores y fechas estandar."""
    now = datetime.now(timezone.utc)
    expiration = now + (expires_delta or timedelta(minutes=JWT_EXPIRE_MINUTES))
    payload = {
        "sub": str(subject),
        "iat": now,
        "exp": expiration,
        "jti": str(uuid4()),
        "typ": "access",
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Valida un JWT y devuelve sus claims verificados."""
    payload = jwt.decode(
        token,
        JWT_SECRET_KEY,
        algorithms=[JWT_ALGORITHM],
        options={"require": ["sub", "iat", "exp", "jti"]},
    )

    if payload.get("typ") != "access":
        raise jwt.InvalidTokenError("Tipo de token no valido")

    try:
        UUID(str(payload["sub"]))
    except (ValueError, TypeError) as exc:
        raise jwt.InvalidTokenError("El subject del token no es un UUID valido") from exc

    return payload
