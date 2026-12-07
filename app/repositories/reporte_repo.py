"""Consultas SQL de solo lectura para reportes de incidencias."""
from __future__ import annotations

from app.core.database import connection_scope
from app.core.reportes_config import REPORT_TIMEZONE
from app.models.reporte import ReporteFiltros


class ReporteFiltroInvalidoError(Exception):
    """Un valor de filtro no existe en su catalogo."""


class ReporteRepository:
    """Integra incidencias con usuarios, ubicaciones, edificios y catalogos."""

    _FROM = '''
        FROM public.incidencias i
        JOIN public.usuarios u ON u.id = i.reportado_por_id
        JOIN public.ubicaciones l ON l.id = i.ubicacion_id
        JOIN public.edificios e ON e.id = l.edificio_id
        JOIN public.categorias_incidencia c ON c.id = i.categoria_id
        JOIN public.prioridades p ON p.id = i.prioridad_id
        JOIN public.estados_incidencia s ON s.id = i.estado_incidencia_id
    '''

    _SELECT = '''
        SELECT i.folio, i.titulo, i.descripcion, i.creado AS fecha_registro,
            c.nombre AS categoria, s.nombre AS estado, p.nombre AS prioridad,
            e.nombre AS edificio, l.codigo || ' - ' || l.nombre AS ubicacion,
            l.piso, l.tipo,
            concat_ws(' ', u.nombres, u.apellidos) AS reportado_por,
            u.correo AS reportado_por_correo
    '''

    _ORDER = {
        'creado': ('i.creado',),
        'folio': ('i.folio',),
        'estado': ('s.orden', 's.nombre'),
        'prioridad': ('p.nivel', 'p.nombre'),
        'categoria': ('c.nombre',),
        'edificio': ('e.nombre',),
    }

    _CATALOGOS = (
        ('categoria_public_id', 'public.categorias_incidencia', 'categoria'),
        ('estado_incidencia_public_id', 'public.estados_incidencia', 'estado'),
        ('prioridad_public_id', 'public.prioridades', 'prioridad'),
        ('edificio_public_id', 'public.edificios', 'edificio'),
        ('ubicacion_public_id', 'public.ubicaciones', 'ubicacion'),
        ('reportado_por_public_id', 'public.usuarios', 'usuario reportante'),
    )

    @staticmethod
    def _like_pattern(value: str) -> str:
        escaped = value.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        return f'%{escaped}%'

    @classmethod
    def _clauses(cls, filtros: ReporteFiltros) -> tuple[str, list[object]]:
        clauses = [
            'i.creado >= (%s::date::timestamp AT TIME ZONE %s)',
            'i.creado < ((%s::date + 1)::timestamp AT TIME ZONE %s)',
        ]
        values: list[object] = [
            filtros.fecha_inicial, REPORT_TIMEZONE,
            filtros.fecha_final, REPORT_TIMEZONE,
        ]
        columns = {
            'categoria_public_id': 'c.public_id',
            'estado_incidencia_public_id': 's.public_id',
            'prioridad_public_id': 'p.public_id',
            'edificio_public_id': 'e.public_id',
            'ubicacion_public_id': 'l.public_id',
            'reportado_por_public_id': 'u.public_id',
        }
        for field, column in columns.items():
            value = getattr(filtros, field)
            if value is not None:
                clauses.append(f'{column} = %s')
                values.append(str(value))
        if filtros.folio:
            clauses.append("i.folio ILIKE %s ESCAPE '\\'")
            values.append(cls._like_pattern(filtros.folio))
        return 'WHERE ' + ' AND '.join(clauses), values

    def validate_filters(self, filtros: ReporteFiltros) -> None:
        """Comprueba en una sola consulta que los UUID pertenezcan a los catalogos."""
        checks = [(field, table, label) for field, table, label in self._CATALOGOS
                  if getattr(filtros, field) is not None]
        if not checks:
            return
        selects = [
            f'EXISTS(SELECT 1 FROM {table} x WHERE x.public_id = %s) AS {field}'
            for field, table, _ in checks
        ]
        values = [str(getattr(filtros, field)) for field, _, _ in checks]
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute('SELECT ' + ', '.join(selects), tuple(values))
                row = cursor.fetchone()
        missing = [label for field, _, label in checks if not row[field]]
        if missing:
            raise ReporteFiltroInvalidoError(
                'Filtros inexistentes: ' + ', '.join(missing)
            )

    def _summary(self, cursor, where: str, values: list[object]) -> tuple[int, dict]:
        cursor.execute('''
            SELECT s.nombre AS estado, c.nombre AS categoria,
                p.nombre AS prioridad, COUNT(*) AS total
            ''' + self._FROM + where + '''
            GROUP BY GROUPING SETS ((s.nombre), (c.nombre), (p.nombre), ())
        ''', tuple(values))
        resumen = {'total': 0, 'por_estado': [], 'por_categoria': [], 'por_prioridad': []}
        keys = {
            'estado': 'por_estado',
            'categoria': 'por_categoria',
            'prioridad': 'por_prioridad',
        }
        for row in cursor.fetchall():
            if row['estado'] is not None:
                resumen['por_estado'].append({'nombre': row['estado'], 'total': int(row['total'])})
            elif row['categoria'] is not None:
                resumen['por_categoria'].append({'nombre': row['categoria'], 'total': int(row['total'])})
            elif row['prioridad'] is not None:
                resumen['por_prioridad'].append({'nombre': row['prioridad'], 'total': int(row['total'])})
            else:
                resumen['total'] = int(row['total'])
        for key in keys.values():
            resumen[key].sort(key=lambda item: (-item['total'], item['nombre']))
        return resumen['total'], resumen

    def list(self, filtros: ReporteFiltros, *, page: int, page_size: int,
             orden: str, direccion: str) -> dict:
        where, values = self._clauses(filtros)
        direction = 'DESC' if direccion == 'desc' else 'ASC'
        order_parts = [
            f'{expression} {direction}'
            for expression in self._ORDER.get(orden, self._ORDER['creado'])
        ]
        order_parts.append(f'i.folio {direction}')
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                total, resumen = self._summary(cursor, where, values)
                cursor.execute(
                    self._SELECT + self._FROM + where +
                    ' ORDER BY ' + ', '.join(order_parts) + ' LIMIT %s OFFSET %s',
                    tuple(values + [page_size, (page - 1) * page_size]),
                )
                items = [dict(row) for row in cursor.fetchall()]
        return {'items': items, 'total': total, 'page': page,
                'page_size': page_size, 'resumen': resumen}

    def export(self, filtros: ReporteFiltros, *, limit: int) -> dict:
        """Devuelve como maximo limit filas e informa si hubo truncamiento."""
        where, values = self._clauses(filtros)
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                total, resumen = self._summary(cursor, where, values)
                cursor.execute(
                    self._SELECT + self._FROM + where +
                    ' ORDER BY i.creado DESC, i.folio DESC LIMIT %s',
                    tuple(values + [limit + 1]),
                )
                rows = [dict(row) for row in cursor.fetchall()]
        return {
            'items': rows[:limit],
            'total': total,
            'resumen': resumen,
            'exceeded': total > limit or len(rows) > limit,
        }

    def filter_labels(self, filtros: ReporteFiltros) -> list[str]:
        """Traduce los UUID validados a etiquetas descriptivas para los documentos."""
        labels: list[str] = []
        consultas = (
            ('categoria_public_id', 'SELECT nombre FROM public.categorias_incidencia WHERE public_id = %s', 'Categoria'),
            ('estado_incidencia_public_id', 'SELECT nombre FROM public.estados_incidencia WHERE public_id = %s', 'Estado'),
            ('prioridad_public_id', 'SELECT nombre FROM public.prioridades WHERE public_id = %s', 'Prioridad'),
            ('edificio_public_id', 'SELECT nombre FROM public.edificios WHERE public_id = %s', 'Edificio'),
            ('ubicacion_public_id', "SELECT codigo || ' - ' || nombre AS nombre FROM public.ubicaciones WHERE public_id = %s", 'Ubicacion'),
            ('reportado_por_public_id', "SELECT concat_ws(' ', nombres, apellidos) AS nombre FROM public.usuarios WHERE public_id = %s", 'Reportante'),
        )
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                for field, query, label in consultas:
                    value = getattr(filtros, field)
                    if value is None:
                        continue
                    cursor.execute(query, (str(value),))
                    row = cursor.fetchone()
                    if row is not None:
                        labels.append(f'{label}: {row["nombre"]}')
        if filtros.folio:
            labels.append(f'Folio: {filtros.folio}')
        return labels

    def options(self) -> dict:
        """Opciones activas para filtros; reutiliza los mismos catalogos de la BD."""
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute('''SELECT public_id, codigo, nombre, NULL::smallint AS nivel,
                    NULL::text AS edificio_nombre
                    FROM public.estados_incidencia WHERE estado = TRUE
                    ORDER BY orden, nombre, id''')
                estados = [dict(row) for row in cursor.fetchall()]
                cursor.execute('''SELECT public_id, codigo, nombre, NULL::smallint AS nivel,
                    NULL::text AS edificio_nombre
                    FROM public.categorias_incidencia WHERE estado = TRUE
                    ORDER BY nombre, id''')
                categorias = [dict(row) for row in cursor.fetchall()]
                cursor.execute('''SELECT public_id, codigo, nombre, nivel,
                    NULL::text AS edificio_nombre
                    FROM public.prioridades WHERE estado = TRUE
                    ORDER BY nivel, nombre, id''')
                prioridades = [dict(row) for row in cursor.fetchall()]
                cursor.execute('''SELECT public_id, codigo, nombre, NULL::smallint AS nivel,
                    NULL::text AS edificio_nombre
                    FROM public.edificios WHERE estado = TRUE
                    ORDER BY nombre, id''')
                edificios = [dict(row) for row in cursor.fetchall()]
                cursor.execute('''SELECT l.public_id, l.codigo, l.nombre,
                    NULL::smallint AS nivel, e.nombre AS edificio_nombre
                    FROM public.ubicaciones l
                    JOIN public.edificios e ON e.id = l.edificio_id
                    WHERE l.estado = TRUE AND e.estado = TRUE
                    ORDER BY e.nombre, l.nombre, l.id''')
                ubicaciones = [dict(row) for row in cursor.fetchall()]
        return {
            'estados': estados, 'categorias': categorias, 'prioridades': prioridades,
            'edificios': edificios, 'ubicaciones': ubicaciones,
        }
