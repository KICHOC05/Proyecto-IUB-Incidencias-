"""Asignaciones de roles a usuarios mediante UUID publicos."""
from uuid import UUID
from app.models.catalogo import CatalogInput, CatalogUpdate, CatalogResponse, CatalogPage, CatalogListQuery


class UsuarioRolCreate(CatalogInput):
    usuario_public_id: UUID
    rol_public_id: UUID


class UsuarioRolUpdate(CatalogUpdate):
    usuario_public_id: UUID | None = None
    rol_public_id: UUID | None = None
    estado: bool | None = None


class UsuarioRolResponse(CatalogResponse):
    usuario_public_id: UUID
    usuario_correo: str
    rol_public_id: UUID
    rol_codigo: str
    rol_nombre: str


class UsuarioRolListQuery(CatalogListQuery):
    usuario_public_id: UUID | None = None
    rol_public_id: UUID | None = None


class UsuarioRolListResponse(CatalogPage[UsuarioRolResponse]):
    pass
