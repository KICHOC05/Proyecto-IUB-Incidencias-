"""Repositorio de public.modulos."""
from app.repositories.catalogo_repo import CatalogRepository


class ModuloRepository(CatalogRepository):
    table = 'modulos'
    columns = 't.codigo, t.nombre'
    write_fields = ('codigo', 'nombre')
    search_columns = ('t.codigo', 't.nombre')
