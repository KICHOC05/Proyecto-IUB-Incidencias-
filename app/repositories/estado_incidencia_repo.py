"""Repositorio de public.estados_incidencia, ordenados por orden ascendente."""
from app.repositories.catalogo_repo import CatalogRepository


class EstadoIncidenciaRepository(CatalogRepository):
    table = 'estados_incidencia'
    columns = 't.codigo, t.nombre, t.orden, t.es_final'
    write_fields = ('codigo', 'nombre', 'orden', 'es_final')
    search_columns = ('t.codigo', 't.nombre')
    order_by = 't.orden ASC, t.id ASC'
