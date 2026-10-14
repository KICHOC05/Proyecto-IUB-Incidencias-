"""Conexión sencilla a PostgreSQL usando la variable DATABASE_URL."""
import os
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    """Abre una conexión; el consumidor debe cerrarla."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Falta configurar DATABASE_URL en el archivo .env")
    return psycopg2.connect(
        database_url,
        connect_timeout=10,
        cursor_factory=RealDictCursor,
    )


@contextmanager
def connection_scope():
    """Entrega una conexión y garantiza su cierre al terminar."""
    connection = get_connection()
    try:
        yield connection
    finally:
        connection.close()
