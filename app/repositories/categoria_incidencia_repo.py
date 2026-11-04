"""Repositorio de public.categorias_incidencia."""
from app.repositories.catalogo_repo import CatalogRepository


class CategoriaIncidenciaRepository(CatalogRepository):
    table = 'categorias_incidencia'
    columns = 't.codigo, t.nombre, t.descripcion'
    write_fields = ('codigo', 'nombre', 'descripcion')
    search_columns = ('t.codigo', 't.nombre', 't.descripcion')
