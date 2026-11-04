"""Repositorio de public.usuario_rol; no elimina cuentas ni roles."""
from app.repositories.catalogo_repo import CatalogRepository


class UsuarioRolRepository(CatalogRepository):
    table = 'usuario_rol'
    columns = ('u.public_id AS usuario_public_id, u.correo AS usuario_correo, '
               'r.public_id AS rol_public_id, r.codigo AS rol_codigo, r.nombre AS rol_nombre')
    joins = ('JOIN public.usuarios AS u ON u.id = t.usuario_id '
             'JOIN public.roles AS r ON r.id = t.rol_id')
    search_columns = ('u.correo', 'u.nombres', 'u.apellidos', 'r.codigo', 'r.nombre')
    parent_filters = {'usuario_public_id': 'u.public_id', 'rol_public_id': 'r.public_id'}
    references = {
        'usuario_public_id': ('usuario_id', 'SELECT p.id FROM public.usuarios AS p WHERE p.{key} = %s AND p.estado = TRUE FOR SHARE'),
        'rol_public_id': ('rol_id', 'SELECT p.id FROM public.roles AS p WHERE p.{key} = %s AND p.estado = TRUE FOR SHARE'),
    }
