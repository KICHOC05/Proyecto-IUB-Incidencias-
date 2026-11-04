"""Repositorio SQL de edificios."""
from app.repositories.catalogo_repo import CatalogRepository


class EdificioRepository(CatalogRepository):
    table = 'edificios'
    columns = 't.codigo, t.nombre'
    write_fields = ('codigo', 'nombre')
    search_columns = ('t.codigo', 't.nombre')
