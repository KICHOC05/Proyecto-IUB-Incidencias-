"""Repositorio de public.prioridades, ordenadas por nivel ascendente."""
from app.repositories.catalogo_repo import CatalogRepository


class PrioridadRepository(CatalogRepository):
    table = 'prioridades'
    columns = 't.codigo, t.nombre, t.nivel'
    write_fields = ('codigo', 'nombre', 'nivel')
    search_columns = ('t.codigo', 't.nombre')
    order_by = 't.nivel ASC, t.id ASC'
