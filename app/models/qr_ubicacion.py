"""Metadatos de QR; public_id identifica el QR y su creador es la sesion."""
from datetime import datetime, timezone
from uuid import UUID
from pydantic import AwareDatetime, Field, field_validator
from app.models.catalogo import CatalogInput, CatalogUpdate, CatalogResponse, CatalogPage, CatalogListQuery


class QrExpiry(CatalogInput):
    @field_validator('vence_en', check_fields=False)
    @classmethod
    def future_expiry(cls, value):
        if value is not None and value <= datetime.now(timezone.utc):
            raise ValueError('vence_en debe ser una fecha futura con zona horaria')
        return value


class QrUbicacionCreate(QrExpiry):
    ubicacion_public_id: UUID
    etiqueta: str = Field(min_length=1, max_length=100)
    vence_en: AwareDatetime | None = None


class QrUbicacionUpdate(CatalogUpdate, QrExpiry):
    ubicacion_public_id: UUID | None = None
    etiqueta: str | None = Field(default=None, min_length=1, max_length=100)
    vence_en: AwareDatetime | None = None
    estado: bool | None = None


class QrUbicacionResponse(CatalogResponse):
    ubicacion_public_id: UUID
    ubicacion_nombre: str
    creado_por_public_id: UUID
    etiqueta: str
    vence_en: datetime | None
    vigente: bool


class QrUbicacionListQuery(CatalogListQuery):
    ubicacion_public_id: UUID | None = None


class QrUbicacionListResponse(CatalogPage[QrUbicacionResponse]):
    pass


class QrScanContext(CatalogInput):
    """Datos publicos minimos de un QR vigente para prellenar tras el login."""
    qr_public_id: UUID
    ubicacion_public_id: UUID
    edificio_public_id: UUID
    ubicacion_codigo: str
    ubicacion_nombre: str
    edificio_nombre: str
    piso: str
    tipo: str
