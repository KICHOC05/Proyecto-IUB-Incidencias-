"""Modelos del CRUD de public.edificios."""
from pydantic import Field
from app.models.catalogo import CatalogInput, CatalogUpdate, CatalogResponse, CatalogPage


class EdificioCreate(CatalogInput):
    codigo: str = Field(min_length=1, max_length=30)
    nombre: str = Field(min_length=1, max_length=100)


class EdificioUpdate(CatalogUpdate):
    codigo: str | None = Field(default=None, min_length=1, max_length=30)
    nombre: str | None = Field(default=None, min_length=1, max_length=100)
    estado: bool | None = None


class EdificioResponse(CatalogResponse):
    codigo: str
    nombre: str


class EdificioListResponse(CatalogPage[EdificioResponse]):
    pass
