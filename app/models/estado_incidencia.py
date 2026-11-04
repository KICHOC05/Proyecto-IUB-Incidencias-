"""Catalogo estados_incidencia: orden smallint y marca de estado final."""
from pydantic import Field, StrictBool
from app.models.catalogo import CatalogInput, CatalogUpdate, CatalogResponse, CatalogPage


class EstadoIncidenciaCreate(CatalogInput):
    codigo: str = Field(min_length=1, max_length=30)
    nombre: str = Field(min_length=1, max_length=50)
    orden: int = Field(strict=True, ge=-32768, le=32767)
    es_final: StrictBool = False


class EstadoIncidenciaUpdate(CatalogUpdate):
    codigo: str | None = Field(default=None, min_length=1, max_length=30)
    nombre: str | None = Field(default=None, min_length=1, max_length=50)
    orden: int | None = Field(default=None, strict=True, ge=-32768, le=32767)
    es_final: StrictBool | None = None
    estado: bool | None = None


class EstadoIncidenciaResponse(CatalogResponse):
    codigo: str
    nombre: str
    orden: int
    es_final: bool


class EstadoIncidenciaListResponse(CatalogPage[EstadoIncidenciaResponse]):
    pass
