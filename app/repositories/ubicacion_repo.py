"""Repositorio SQL de ubicaciones y su edificio activo."""
from app.repositories.catalogo_repo import CatalogRepository


class UbicacionRepository(CatalogRepository):
    table = 'ubicaciones'
    columns = 'e.public_id AS edificio_public_id, e.nombre AS edificio_nombre, t.codigo, t.nombre, t.piso, t.tipo'
    joins = 'JOIN public.edificios AS e ON e.id = t.edificio_id'
    write_fields = ('codigo', 'nombre', 'piso', 'tipo')
    search_columns = ('t.codigo', 't.nombre', 't.piso', 't.tipo')
    parent_filters = {'edificio_public_id': 'e.public_id'}
    references = {'edificio_public_id': ('edificio_id', 'SELECT p.id FROM public.edificios AS p WHERE p.{key} = %s AND p.estado = TRUE FOR SHARE')}
