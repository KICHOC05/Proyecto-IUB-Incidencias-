"""Modelos del catalogo de modulos del script 01."""
from pydantic import Field
from app.models.catalogo import CatalogInput, CatalogUpdate, CatalogResponse, CatalogPage


class ModuloCreate(CatalogInput):
    codigo: str = Field(min_length=1, max_length=50)
    nombre: str = Field(min_length=1, max_length=80)


class ModuloUpdate(CatalogUpdate):
    codigo: str | None = Field(default=None, min_length=1, max_length=50)
    nombre: str | None = Field(default=None, min_length=1, max_length=80)
    estado: bool | None = None


class ModuloResponse(CatalogResponse):
    codigo: str
    nombre: str


class ModuloListResponse(CatalogPage[ModuloResponse]):
    pass
