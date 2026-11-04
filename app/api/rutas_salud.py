"""Rutas y endpoints para comprobar la disponibilidad de la API y PostgreSQL."""
from fastapi import APIRouter, HTTPException

from app.core.database import connection_scope

router = APIRouter(prefix="/health", tags=["Salud"])


@router.get("")
def estado_api():
    return {"status": "ok", "service": "iub-incidencias-api"}


@router.get("/database")
def estado_base_de_datos():
    try:
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_database() AS database_name")
                row = cursor.fetchone()
        return {"status": "ok", "database": "connected", "name": row["database_name"]}
    except Exception as exc:
        # No incluir la URL ni credenciales en la respuesta HTTP.
        raise HTTPException(
            status_code=503,
            detail="No fue posible conectar con PostgreSQL. Revisa DATABASE_URL.",
        ) from exc
