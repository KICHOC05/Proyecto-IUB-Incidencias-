"""Repositorio de public.roles."""
from app.repositories.catalogo_repo import CatalogRepository


class RolRepository(CatalogRepository):
    table = 'roles'
    columns = 't.codigo, t.nombre'
    write_fields = ('codigo', 'nombre')
    search_columns = ('t.codigo', 't.nombre')
