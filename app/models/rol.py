"""Modelos del catalogo de roles del script 01."""
from pydantic import Field
from app.models.catalogo import CatalogInput, CatalogUpdate, CatalogResponse, CatalogPage


class RolCreate(CatalogInput):
    codigo: str = Field(min_length=1, max_length=40)
    nombre: str = Field(min_length=1, max_length=80)


class RolUpdate(CatalogUpdate):
    codigo: str | None = Field(default=None, min_length=1, max_length=40)
    nombre: str | None = Field(default=None, min_length=1, max_length=80)
    estado: bool | None = None


class RolResponse(CatalogResponse):
    codigo: str
    nombre: str


class RolListResponse(CatalogPage[RolResponse]):
    pass
