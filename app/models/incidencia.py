"""Registro desde QR y consultas administrativas de incidencias (script 02)."""
from datetime import date, datetime
from uuid import UUID
from pydantic import BaseModel, Field, UUID4
from app.models.catalogo import CatalogInput, CatalogListQuery, CatalogPage


class IncidenciaCreate(CatalogInput):
    solicitud_id: UUID4 = Field(description='UUID v4 estable por envio; se reutiliza al reintentar y se guarda como public_id')
    qr_public_id: UUID
    categoria_public_id: UUID
    prioridad_public_id: UUID
    titulo: str = Field(min_length=1, max_length=160)
    descripcion: str = Field(min_length=1)


class IncidenciaSummary(BaseModel):
    public_id: UUID
    folio: str
    titulo: str
    reportado_por_public_id: UUID
    reportado_por_nombre: str
    reportado_por_correo: str
    ubicacion_public_id: UUID
    ubicacion_codigo: str
    ubicacion_nombre: str
    edificio_public_id: UUID
    edificio_nombre: str
    categoria_public_id: UUID
    categoria_nombre: str
    prioridad_public_id: UUID
    prioridad_nombre: str
    prioridad_nivel: int
    estado_incidencia_public_id: UUID
    estado_incidencia_codigo: str
    estado_incidencia_nombre: str
    es_final: bool
    estado: bool
    creado: datetime


class IncidenciaResponse(IncidenciaSummary):
    descripcion: str
    qr_public_id: UUID | None
    piso: str
    tipo: str
    actualizado: datetime
    resuelta_en: datetime | None


class IncidenciaListQuery(CatalogListQuery):
    categoria_public_id: UUID | None = None
    prioridad_public_id: UUID | None = None
    estado_incidencia_public_id: UUID | None = None
    ubicacion_public_id: UUID | None = None
    reportado_por_public_id: UUID | None = None
    fecha_desde: date | None = None
    fecha_hasta: date | None = None


class IncidenciaListResponse(CatalogPage[IncidenciaSummary]):
    pass


class CategoriaOpcion(BaseModel):
    public_id: UUID
    codigo: str
    nombre: str
    descripcion: str | None


class PrioridadOpcion(BaseModel):
    public_id: UUID
    codigo: str
    nombre: str
    nivel: int


class EstadoInicialOpcion(BaseModel):
    public_id: UUID
    codigo: str
    nombre: str


class IncidenciaOpciones(BaseModel):
    categorias: list[CategoriaOpcion]
    prioridades: list[PrioridadOpcion]
    estado_inicial: EstadoInicialOpcion
