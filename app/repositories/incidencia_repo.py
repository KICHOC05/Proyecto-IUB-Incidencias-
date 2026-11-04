"""Registro atomico e idempotente; ninguna escritura de catalogos ni DDL."""
from base64 import b32encode
from uuid import UUID
from app.core.config import INCIDENCIA_ESTADO_INICIAL
from app.core.database import connection_scope
from app.repositories.catalogo_repo import CatalogNotFoundError, CatalogReferenceError
from app.repositories.qr_ubicacion_repo import QrUnavailableError
from app.services.notificaciones import enqueue_incident


class InitialStateError(Exception):
    pass


class IncidentRequestConflict(Exception):
    pass


class IncidentPermissionError(Exception):
    pass


class IncidenciaRepository:
    _SUMMARY = '''i.public_id, i.folio, i.titulo, i.estado, i.creado,
        u.public_id AS reportado_por_public_id,
        concat_ws(' ', u.nombres, u.apellidos) AS reportado_por_nombre, u.correo AS reportado_por_correo,
        l.public_id AS ubicacion_public_id, l.codigo AS ubicacion_codigo, l.nombre AS ubicacion_nombre,
        e.public_id AS edificio_public_id, e.nombre AS edificio_nombre,
        c.public_id AS categoria_public_id, c.nombre AS categoria_nombre,
        p.public_id AS prioridad_public_id, p.nombre AS prioridad_nombre, p.nivel AS prioridad_nivel,
        s.public_id AS estado_incidencia_public_id, s.codigo AS estado_incidencia_codigo,
        s.nombre AS estado_incidencia_nombre, s.es_final'''
    _DETAIL = '''i.descripcion, q.public_id AS qr_public_id, l.piso, l.tipo,
        i.actualizado, i.resuelta_en'''
    _FROM = '''FROM public.incidencias i
        JOIN public.usuarios u ON u.id = i.reportado_por_id
        JOIN public.ubicaciones l ON l.id = i.ubicacion_id
        JOIN public.edificios e ON e.id = l.edificio_id
        JOIN public.categorias_incidencia c ON c.id = i.categoria_id
        JOIN public.prioridades p ON p.id = i.prioridad_id
        JOIN public.estados_incidencia s ON s.id = i.estado_incidencia_id
        LEFT JOIN public.qr_ubicacion q ON q.id = i.qr_id'''

    def _select(self, *, detail=False, actor=False):
        columns = self._SUMMARY
        if detail:
            columns += ', ' + self._DETAIL
        if actor:
            columns += ', i.reportado_por_id AS _actor_id'
        return 'SELECT ' + columns + ' ' + self._FROM

    @staticmethod
    def _initial_state(cursor, *, lock=False):
        cursor.execute('''SELECT id, public_id, codigo, nombre FROM public.estados_incidencia
            WHERE codigo = %s AND estado = TRUE AND es_final = FALSE''' + (' FOR SHARE' if lock else ''),
            (INCIDENCIA_ESTADO_INICIAL,))
        row = cursor.fetchone()
        if row is None:
            raise InitialStateError('Configura un estado inicial activo y no final con el codigo ' + INCIDENCIA_ESTADO_INICIAL)
        return row

    def options(self):
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                initial = self._initial_state(cursor)
                cursor.execute('SELECT public_id, codigo, nombre, descripcion FROM public.categorias_incidencia WHERE estado = TRUE ORDER BY nombre, id')
                categories = [dict(row) for row in cursor.fetchall()]
                cursor.execute('SELECT public_id, codigo, nombre, nivel FROM public.prioridades WHERE estado = TRUE ORDER BY nivel, id')
                priorities = [dict(row) for row in cursor.fetchall()]
        return {'categorias': categories, 'prioridades': priorities,
                'estado_inicial': {key: initial[key] for key in ('public_id', 'codigo', 'nombre')}}

    @staticmethod
    def _authorize_creation(cursor, actor_id):
        # Se comprueba y bloquea de nuevo dentro de la transaccion.
        cursor.execute('''SELECT u.id FROM public.usuarios u
            JOIN public.usuario_rol ur ON ur.usuario_id = u.id
            JOIN public.roles r ON r.id = ur.rol_id
            WHERE u.id = %s AND u.estado AND ur.estado AND r.estado
              AND r.codigo IN ('ESTUDIANTE', 'DOCENTE', 'ADMINISTRADOR')
            LIMIT 1 FOR SHARE OF u, ur, r''', (actor_id,))
        if cursor.fetchone() is None:
            raise IncidentPermissionError()
        cursor.execute('''SELECT mr.id FROM public.usuario_rol ur
            JOIN public.roles r ON r.id = ur.rol_id
            JOIN public.moduloxrol mr ON mr.rol_id = r.id
            JOIN public.modulos m ON m.id = mr.modulo_id
            WHERE ur.usuario_id = %s AND ur.estado AND r.estado AND mr.estado AND m.estado
              AND m.codigo = 'INCIDENCIAS' AND mr.puede_crear
            LIMIT 1 FOR SHARE OF ur, r, mr, m''', (actor_id,))
        if cursor.fetchone() is None:
            raise IncidentPermissionError()

    def _existing(self, cursor, public_id):
        cursor.execute(self._select(detail=True, actor=True) + ' WHERE i.public_id = %s', (str(public_id),))
        return cursor.fetchone()

    @staticmethod
    def _replay(existing, data, actor_id):
        result = dict(existing)
        owner = result.pop('_actor_id')
        same = owner == actor_id and all(str(result[key]) == str(data[key]) for key in (
            'qr_public_id', 'categoria_public_id', 'prioridad_public_id', 'titulo', 'descripcion'))
        if not same:
            raise IncidentRequestConflict()
        return result, False

    def create(self, data, *, actor_id):
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                self._authorize_creation(cursor, actor_id)
                existing = self._existing(cursor, data['solicitud_id'])
                if existing is not None:
                    return self._replay(existing, data, actor_id)
                cursor.execute('''SELECT q.id, q.ubicacion_id, q.vence_en,
                    (q.estado AND l.estado AND e.estado AND
                     (q.vence_en IS NULL OR q.vence_en > clock_timestamp())) AS vigente
                    FROM public.qr_ubicacion q JOIN public.ubicaciones l ON l.id = q.ubicacion_id
                    JOIN public.edificios e ON e.id = l.edificio_id
                    WHERE q.public_id = %s FOR SHARE OF q, l, e''', (str(data['qr_public_id']),))
                qr = cursor.fetchone()
                if qr is None:
                    raise CatalogNotFoundError()
                if not qr['vigente']:
                    raise QrUnavailableError()
                refs = {}
                for name, table in [('categoria', 'categorias_incidencia'), ('prioridad', 'prioridades')]:
                    cursor.execute(f'SELECT id FROM public.{table} WHERE public_id = %s AND estado = TRUE FOR SHARE', (str(data[name + '_public_id']),))
                    parent = cursor.fetchone()
                    if parent is None:
                        raise CatalogReferenceError(f'La {name} seleccionada no existe o esta inactiva')
                    refs[name] = parent['id']
                initial = self._initial_state(cursor, lock=True)
                request_id = UUID(str(data['solicitud_id']))
                folio = 'IUB-' + b32encode(request_id.bytes).decode('ascii').rstrip('=')
                cursor.execute('''INSERT INTO public.incidencias
                    (public_id, folio, reportado_por_id, ubicacion_id, qr_id, categoria_id,
                     prioridad_id, estado_incidencia_id, titulo, descripcion)
                    SELECT %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    WHERE %s::timestamptz IS NULL OR %s::timestamptz > clock_timestamp()
                    ON CONFLICT (public_id) DO NOTHING RETURNING id''',
                    (str(request_id), folio, actor_id, qr['ubicacion_id'], qr['id'], refs['categoria'],
                     refs['prioridad'], initial['id'], data['titulo'], data['descripcion'], qr['vence_en'], qr['vence_en']))
                inserted = cursor.fetchone()
                result = self._existing(cursor, request_id)
                if inserted is None:
                    if result is None:
                        raise QrUnavailableError()
                    return self._replay(result, data, actor_id)
                response = dict(result)
                response.pop('_actor_id')
                enqueue_incident(cursor, response)
            connection.commit()
        return response, True

    def get(self, public_id):
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute(self._select(detail=True) + ' WHERE i.public_id = %s', (str(public_id),))
                result = cursor.fetchone()
        if result is None:
            raise CatalogNotFoundError()
        return dict(result)

    def list(self, *, page=1, page_size=20, search=None, estado=None, fecha_desde=None, fecha_hasta=None, **filters):
        clauses, values = ['TRUE'], []
        if search:
            clauses.append('(i.folio ILIKE %s OR i.titulo ILIKE %s OR u.correo ILIKE %s OR l.nombre ILIKE %s OR l.codigo ILIKE %s)')
            values.extend([f'%{search}%'] * 5)
        if estado is not None:
            clauses.append('i.estado = %s'); values.append(estado)
        for key, column in {'categoria_public_id': 'c.public_id', 'prioridad_public_id': 'p.public_id',
                            'estado_incidencia_public_id': 's.public_id', 'ubicacion_public_id': 'l.public_id',
                            'reportado_por_public_id': 'u.public_id'}.items():
            if filters.get(key) is not None:
                clauses.append(column + ' = %s'); values.append(str(filters[key]))
        if fecha_desde:
            clauses.append("i.creado >= (%s::date::timestamp AT TIME ZONE 'America/Bogota')"); values.append(fecha_desde)
        if fecha_hasta:
            clauses.append("i.creado < ((%s::date + 1)::timestamp AT TIME ZONE 'America/Bogota')"); values.append(fecha_hasta)
        where = ' WHERE ' + ' AND '.join(clauses)
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute('SELECT COUNT(*) AS total ' + self._FROM + where, tuple(values))
                total = int(cursor.fetchone()['total'])
                cursor.execute(self._select() + where + ' ORDER BY i.creado DESC, i.id DESC LIMIT %s OFFSET %s', tuple(values + [page_size, (page - 1) * page_size]))
                items = [dict(row) for row in cursor.fetchall()]
        return {'items': items, 'total': total, 'page': page, 'page_size': page_size}
