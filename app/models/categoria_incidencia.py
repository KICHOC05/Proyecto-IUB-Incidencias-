"""Catalogo categorias_incidencia del script 02."""
from typing import ClassVar
from pydantic import Field
from app.models.catalogo import CatalogInput, CatalogUpdate, CatalogResponse, CatalogPage


class CategoriaIncidenciaCreate(CatalogInput):
    codigo: str = Field(min_length=1, max_length=40)
    nombre: str = Field(min_length=1, max_length=80)
    descripcion: str | None = None


class CategoriaIncidenciaUpdate(CatalogUpdate):
    nullable_fields: ClassVar[frozenset[str]] = frozenset({'descripcion'})
    codigo: str | None = Field(default=None, min_length=1, max_length=40)
    nombre: str | None = Field(default=None, min_length=1, max_length=80)
    descripcion: str | None = None
    estado: bool | None = None


class CategoriaIncidenciaResponse(CatalogResponse):
    codigo: str
    nombre: str
    descripcion: str | None


class CategoriaIncidenciaListResponse(CatalogPage[CategoriaIncidenciaResponse]):
    pass
