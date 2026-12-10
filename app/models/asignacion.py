"""Modelos Pydantic de asignacion, toma y cambio de estado de incidencias."""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.catalogo import CatalogListQuery, CatalogPage


class AsignacionCreate(BaseModel):
    """Datos para asignar una incidencia a un responsable."""

    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    responsable_public_id: UUID = Field(description='UUID publico del responsable que atendera la incidencia')
    area_public_id: UUID | None = Field(
        default=None,
        description='Area responsable. Si se omite, se deduce del codigo de la categoria.',
    )
    observacion: str | None = Field(default=None, max_length=1000)

    @field_validator('observacion')
    @classmethod
    def normalize_observation(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class CambioEstadoCreate(BaseModel):
    """Solicitud de cambio de estado usando el UUID publico del catalogo."""

    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    estado_incidencia_public_id: UUID
    observacion: str | None = Field(default=None, max_length=1000)

    @field_validator('observacion')
    @classmethod
    def normalize_observation(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class AsignacionResumen(BaseModel):
    """Asignacion vigente embebida en una incidencia."""

    public_id: UUID
    area_public_id: UUID
    area_codigo: str
    area_nombre: str
    responsable_public_id: UUID | None
    responsable_nombre: str | None
    responsable_correo: str | None
    asignado_en: datetime
    finalizado_en: datetime | None
    observaciones: str | None


class AsignacionResponse(AsignacionResumen):
    """Asignacion completa con datos de la incidencia y del actor."""

    incidencia_public_id: UUID
    folio: str
    asignado_por_public_id: UUID
    asignado_por_nombre: str
    estado: bool
    creado: datetime
    actualizado: datetime


class AsignacionListQuery(CatalogListQuery):
    responsable_public_id: UUID | None = None
    incidencia_public_id: UUID | None = None
    solo_vigentes: bool = True


class AsignacionListResponse(CatalogPage[AsignacionResponse]):
    pass


class IncidenciaGestionSummary(BaseModel):
    """Incidencia con su asignacion vigente, sin identificadores internos."""

    public_id: UUID
    folio: str
    titulo: str
    reportado_por_public_id: UUID
    reportado_por_nombre: str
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
    creado: datetime
    actualizado: datetime
    resuelta_en: datetime | None
    asignacion: AsignacionResumen | None


class IncidenciaGestionListResponse(CatalogPage[IncidenciaGestionSummary]):
    pass


class EstadoActualResponse(BaseModel):
    """Estado actual de la incidencia y responsable vigente."""

    public_id: UUID
    folio: str
    actualizado: datetime
    resuelta_en: datetime | None
    estado_incidencia_public_id: UUID
    codigo: str
    nombre: str
    es_final: bool
    asignacion: AsignacionResumen | None


class HistorialItem(BaseModel):
    public_id: UUID
    incidencia_public_id: UUID
    folio: str
    cambiado_por_public_id: UUID
    cambiado_por_nombre: str
    estado_anterior_public_id: UUID | None
    estado_anterior_codigo: str | None
    estado_anterior_nombre: str | None
    estado_nuevo_public_id: UUID
    estado_nuevo_codigo: str
    estado_nuevo_nombre: str
    observacion: str | None
    creado: datetime


class HistorialListResponse(CatalogPage[HistorialItem]):
    pass


class AreaResponsableResponse(BaseModel):
    public_id: UUID
    codigo: str
    nombre: str
