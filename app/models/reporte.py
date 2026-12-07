"""Esquemas de filtros, vista previa y solicitudes de reportes."""
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator,
)

from app.core.reportes_config import max_preview_page_size, max_range_days

OrdenReporte = Literal['creado', 'folio', 'estado', 'prioridad', 'categoria', 'edificio']
DireccionOrden = Literal['asc', 'desc']
FormatoReporte = Literal['pdf', 'excel']


class ReporteFiltros(BaseModel):
    """Rango obligatorio y filtros opcionales combinables."""

    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    fecha_inicial: date
    fecha_final: date
    categoria_public_id: UUID | None = None
    estado_incidencia_public_id: UUID | None = None
    prioridad_public_id: UUID | None = None
    edificio_public_id: UUID | None = None
    ubicacion_public_id: UUID | None = None
    reportado_por_public_id: UUID | None = None
    folio: str | None = Field(default=None, min_length=1, max_length=30)

    @field_validator('folio')
    @classmethod
    def normalize_folio(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().upper()
        return normalized or None

    @model_validator(mode='after')
    def validate_range(self):
        if self.fecha_inicial > self.fecha_final:
            raise ValueError('La fecha inicial no puede ser posterior a la fecha final')
        days = (self.fecha_final - self.fecha_inicial).days
        limit = max_range_days()
        if days > limit:
            raise ValueError(f'El rango de fechas no puede superar {limit} dias')
        return self


class ReporteListaQuery(ReporteFiltros):
    """Filtros mas paginacion y ordenamiento de la vista previa."""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1)
    orden: OrdenReporte = 'creado'
    direccion: DireccionOrden = 'desc'

    @field_validator('page_size')
    @classmethod
    def validate_page_size(cls, value: int) -> int:
        limit = max_preview_page_size()
        if value > limit:
            raise ValueError(f'page_size no puede superar {limit}')
        return value


class ReporteIncidencia(BaseModel):
    """Fila descriptiva sin IDs internos ni public_id de la incidencia."""

    folio: str
    titulo: str
    descripcion: str
    fecha_registro: datetime
    categoria: str
    estado: str
    prioridad: str
    edificio: str
    ubicacion: str
    piso: str
    tipo: str
    reportado_por: str
    reportado_por_correo: str


class ReporteConteo(BaseModel):
    nombre: str
    total: int = Field(ge=0)


class ReporteResumen(BaseModel):
    total: int = Field(ge=0)
    por_estado: list[ReporteConteo]
    por_categoria: list[ReporteConteo]
    por_prioridad: list[ReporteConteo]


class ReporteListaResponse(BaseModel):
    items: list[ReporteIncidencia]
    total: int = Field(ge=0)
    page: int
    page_size: int
    resumen: ReporteResumen


class ReporteOpcion(BaseModel):
    public_id: UUID
    codigo: str
    nombre: str
    nivel: int | None = None
    edificio_nombre: str | None = None


class ReporteOpcionesResponse(BaseModel):
    estados: list[ReporteOpcion]
    categorias: list[ReporteOpcion]
    prioridades: list[ReporteOpcion]
    edificios: list[ReporteOpcion]
    ubicaciones: list[ReporteOpcion]


class ReporteCorreoRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    destinatario: EmailStr
    asunto: str = Field(min_length=1, max_length=150)
    mensaje: str = Field(min_length=1, max_length=2000)
    formato: FormatoReporte
    filtros: ReporteFiltros

    @field_validator('destinatario')
    @classmethod
    def normalize_recipient(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class ReporteCorreoResponse(BaseModel):
    mensaje: str
    destinatario: str
    formato: FormatoReporte
    total_registros: int = Field(ge=0)
    nombre_archivo: str
