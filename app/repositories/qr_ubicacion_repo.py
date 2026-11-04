"""Repositorio de QR, con vigencia calculada a partir de sus padres y fechas."""
from app.repositories.catalogo_repo import CatalogRepository, CatalogNotFoundError
from app.core.database import connection_scope


class QrUnavailableError(Exception):
    pass


class QrUbicacionRepository(CatalogRepository):
    table = 'qr_ubicacion'
    columns = '''l.public_id AS ubicacion_public_id, l.nombre AS ubicacion_nombre,
        c.public_id AS creado_por_public_id, t.etiqueta, t.vence_en,
        (t.estado AND l.estado AND e.estado AND (t.vence_en IS NULL OR t.vence_en > CURRENT_TIMESTAMP)) AS vigente'''
    joins = '''JOIN public.ubicaciones AS l ON l.id = t.ubicacion_id
        JOIN public.edificios AS e ON e.id = l.edificio_id
        JOIN public.usuarios AS c ON c.id = t.creado_por_id'''
    write_fields = ('etiqueta', 'vence_en')
    search_columns = ('t.etiqueta', 'l.nombre')
    parent_filters = {'ubicacion_public_id': 'l.public_id'}
    references = {'ubicacion_public_id': ('ubicacion_id', '''SELECT p.id FROM public.ubicaciones AS p
        JOIN public.edificios AS e ON e.id = p.edificio_id
        WHERE p.{key} = %s AND p.estado = TRUE AND e.estado = TRUE FOR SHARE OF p, e''')}

    def scan_context(self, public_id):
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute('''
                    SELECT q.public_id AS qr_public_id, l.public_id AS ubicacion_public_id,
                           e.public_id AS edificio_public_id, l.codigo AS ubicacion_codigo,
                           l.nombre AS ubicacion_nombre, e.nombre AS edificio_nombre, l.piso, l.tipo,
                           (q.estado AND l.estado AND e.estado AND
                            (q.vence_en IS NULL OR q.vence_en > CURRENT_TIMESTAMP)) AS vigente
                    FROM public.qr_ubicacion q
                    JOIN public.ubicaciones l ON l.id = q.ubicacion_id
                    JOIN public.edificios e ON e.id = l.edificio_id
                    WHERE q.public_id = %s
                ''', (str(public_id),))
                row = cursor.fetchone()
        if row is None:
            raise CatalogNotFoundError()
        result = dict(row)
        if not result.pop('vigente'):
            raise QrUnavailableError()
        return result
