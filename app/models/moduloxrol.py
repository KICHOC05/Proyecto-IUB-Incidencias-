"""Matriz de permisos de un rol sobre un modulo."""
from uuid import UUID
from pydantic import StrictBool
from app.models.catalogo import CatalogInput, CatalogUpdate, CatalogResponse, CatalogPage, CatalogListQuery


class ModuloXRolCreate(CatalogInput):
    rol_public_id: UUID
    modulo_public_id: UUID
    puede_leer: StrictBool = False
    puede_crear: StrictBool = False
    puede_editar: StrictBool = False
    puede_eliminar: StrictBool = False


class ModuloXRolUpdate(CatalogUpdate):
    rol_public_id: UUID | None = None
    modulo_public_id: UUID | None = None
    puede_leer: StrictBool | None = None
    puede_crear: StrictBool | None = None
    puede_editar: StrictBool | None = None
    puede_eliminar: StrictBool | None = None
    estado: bool | None = None


class ModuloXRolResponse(CatalogResponse):
    rol_public_id: UUID
    rol_codigo: str
    rol_nombre: str
    modulo_public_id: UUID
    modulo_codigo: str
    modulo_nombre: str
    puede_leer: bool
    puede_crear: bool
    puede_editar: bool
    puede_eliminar: bool


class ModuloXRolListQuery(CatalogListQuery):
    rol_public_id: UUID | None = None
    modulo_public_id: UUID | None = None


class ModuloXRolListResponse(CatalogPage[ModuloXRolResponse]):
    pass
