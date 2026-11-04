"""Repositorio de public.moduloxrol; permisos independientes, sin concesiones implicitas."""
from app.repositories.catalogo_repo import CatalogRepository


class ModuloXRolRepository(CatalogRepository):
    table = 'moduloxrol'
    columns = ('r.public_id AS rol_public_id, r.codigo AS rol_codigo, r.nombre AS rol_nombre, '
               'm.public_id AS modulo_public_id, m.codigo AS modulo_codigo, m.nombre AS modulo_nombre, '
               't.puede_leer, t.puede_crear, t.puede_editar, t.puede_eliminar')
    joins = ('JOIN public.roles AS r ON r.id = t.rol_id '
             'JOIN public.modulos AS m ON m.id = t.modulo_id')
    write_fields = ('puede_leer', 'puede_crear', 'puede_editar', 'puede_eliminar')
    search_columns = ('r.codigo', 'r.nombre', 'm.codigo', 'm.nombre')
    parent_filters = {'rol_public_id': 'r.public_id', 'modulo_public_id': 'm.public_id'}
    references = {
        'rol_public_id': ('rol_id', 'SELECT p.id FROM public.roles AS p WHERE p.{key} = %s AND p.estado = TRUE FOR SHARE'),
        'modulo_public_id': ('modulo_id', 'SELECT p.id FROM public.modulos AS p WHERE p.{key} = %s AND p.estado = TRUE FOR SHARE'),
    }
