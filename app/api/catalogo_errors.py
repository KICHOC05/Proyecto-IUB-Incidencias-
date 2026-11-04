"""Errores comunes de los CRUD administrativos, sin datos de conexion."""
from contextlib import contextmanager
import logging
import psycopg2
from fastapi import HTTPException
from app.core.database import database_error_message
from app.repositories.catalogo_repo import CatalogNotFoundError, CatalogReferenceError

logger = logging.getLogger(__name__)


@contextmanager
def catalog_errors():
    try:
        yield
    except CatalogNotFoundError as exc:
        raise HTTPException(status_code=404, detail='El registro no existe') from exc
    except CatalogReferenceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except psycopg2.errors.UniqueViolation as exc:
        if exc.diag.constraint_name == 'uq_prioridades_nivel':
            raise HTTPException(status_code=409, detail='Ya existe una prioridad con ese nivel; si esta inactiva, reactiva el registro existente') from exc
        raise HTTPException(status_code=409, detail='Ya existe un registro con ese codigo o esa relacion; si esta inactivo, reactivalo con PATCH') from exc
    except psycopg2.errors.ForeignKeyViolation as exc:
        raise HTTPException(status_code=409, detail='La operacion entra en conflicto con registros relacionados') from exc
    except psycopg2.errors.CheckViolation as exc:
        raise HTTPException(status_code=422, detail='Los datos no cumplen las restricciones de la BD') from exc
    except psycopg2.Error as exc:
        logger.error('Error en catalogo: %s', database_error_message(exc))
        raise HTTPException(status_code=503, detail='No fue posible completar la operacion en PostgreSQL') from exc
