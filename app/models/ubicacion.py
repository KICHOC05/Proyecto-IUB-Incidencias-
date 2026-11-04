"""Modelos del CRUD de public.ubicaciones; relaciones mediante UUID."""
from uuid import UUID
from pydantic import Field
from app.models.catalogo import CatalogInput, CatalogUpdate, CatalogResponse, CatalogPage, CatalogListQuery


class UbicacionCreate(CatalogInput):
    edificio_public_id: UUID
    codigo: str = Field(min_length=1, max_length=30)
    nombre: str = Field(min_length=1, max_length=100)
    piso: str = Field(min_length=1, max_length=20)
    tipo: str = Field(min_length=1, max_length=40)


class UbicacionUpdate(CatalogUpdate):
    edificio_public_id: UUID | None = None
    codigo: str | None = Field(default=None, min_length=1, max_length=30)
    nombre: str | None = Field(default=None, min_length=1, max_length=100)
    piso: str | None = Field(default=None, min_length=1, max_length=20)
    tipo: str | None = Field(default=None, min_length=1, max_length=40)
    estado: bool | None = None


class UbicacionResponse(CatalogResponse):
    edificio_public_id: UUID
    edificio_nombre: str
    codigo: str
    nombre: str
    piso: str
    tipo: str


class UbicacionListQuery(CatalogListQuery):
    edificio_public_id: UUID | None = None


class UbicacionListResponse(CatalogPage[UbicacionResponse]):
    pass
