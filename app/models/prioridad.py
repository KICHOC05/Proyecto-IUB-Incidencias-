"""Catalogo prioridades: nivel smallint positivo y unico."""
from pydantic import Field
from app.models.catalogo import CatalogInput, CatalogUpdate, CatalogResponse, CatalogPage


class PrioridadCreate(CatalogInput):
    codigo: str = Field(min_length=1, max_length=30)
    nombre: str = Field(min_length=1, max_length=50)
    nivel: int = Field(strict=True, ge=1, le=32767)


class PrioridadUpdate(CatalogUpdate):
    codigo: str | None = Field(default=None, min_length=1, max_length=30)
    nombre: str | None = Field(default=None, min_length=1, max_length=50)
    nivel: int | None = Field(default=None, strict=True, ge=1, le=32767)
    estado: bool | None = None


class PrioridadResponse(CatalogResponse):
    codigo: str
    nombre: str
    nivel: int


class PrioridadListResponse(CatalogPage[PrioridadResponse]):
    pass
