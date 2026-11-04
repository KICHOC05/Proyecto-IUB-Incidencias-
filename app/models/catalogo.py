"""Validaciones y respuestas comunes de los catalogos administrativos."""
from datetime import datetime
from typing import ClassVar, Generic, TypeVar
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

T = TypeVar('T')


class CatalogInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

    @field_validator('codigo', mode='before', check_fields=False)
    @classmethod
    def normalize_code(cls, value):
        return value.strip().upper() if isinstance(value, str) else value


class CatalogUpdate(CatalogInput):
    nullable_fields: ClassVar[frozenset[str]] = frozenset({'vence_en'})

    @model_validator(mode='after')
    def validate_changes(self):
        if not self.model_fields_set:
            raise ValueError('Indica al menos un campo para editar')
        for field in self.model_fields_set:
            if getattr(self, field) is None and field not in self.nullable_fields:
                raise ValueError(f'{field} no puede ser null')
        return self


class CatalogResponse(BaseModel):
    public_id: UUID
    estado: bool
    creado: datetime
    actualizado: datetime


class CatalogListQuery(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    search: str | None = Field(default=None, max_length=100)
    estado: bool | None = None

    @field_validator('search')
    @classmethod
    def normalize_search(cls, value):
        return value.strip() or None if value is not None else None


class CatalogPage(BaseModel, Generic[T]):
    items: list[T]
    total: int = Field(ge=0)
    page: int
    page_size: int
