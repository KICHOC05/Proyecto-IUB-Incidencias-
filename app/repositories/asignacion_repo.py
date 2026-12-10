"""Asignacion, toma, cambio de estado y consultas sobre el esquema real.

Reutiliza public.asignaciones, public.areas_responsables y
public.historial_incidencia. No crea tablas ni cambia catalogos.
"""
from uuid import UUID

import psycopg2

from app.core.database import connection_scope

ASSIGNED_STATE = 'ASIGNADA'
RESOLVED_STATE = 'RESUELTA'
RESPONSIBLE_ROLE = 'RESPONSABLE'
ADMIN_ROLE = 'ADMINISTRADOR'

# Los codigos de categoria del catalogo real y de los datos demo no siempre
# coinciden con el codigo del area. El cliente puede enviar area_public_id para
# evitar esta deduccion.
_AREA_BY_CATEGORY = {
    'ELECTRICIDAD': 'ELECTRICA',
    'AL4IUB': 'ELECTRICA',
    'ILUM': 'ELECTRICA',
    'HIDROSANITARIA': 'SANITARIA',
    'CONECTIVIDAD': 'REDES',
    'EQUIPOS_TI': 'SOPORTE_TI',
    'ASEO_RESIDUOS': 'ASEO',
    'SEGURIDAD_ACCESO': 'SEGURIDAD',
    'CLIMATIZACION': 'CLIMATIZACION',
    'AUDIOVISUALES': 'AUDIOVISUALES',
    'MOBILIARIO': 'MOBILIARIO',
    'INFRAESTRUCTURA': 'INFRAESTRUCTURA',
}

_STATE_TRANSITIONS = {
    'ABIERTA': {'EN_VALIDACION', 'ASIGNADA', 'RECHAZADA', 'CANCELADA', 'DUPLICADA'},
    'EN_VALIDACION': {'ABIERTA', 'ASIGNADA', 'RECHAZADA', 'CANCELADA', 'DUPLICADA'},
    'ASIGNADA': {'EN_ATENCION', 'EN_ESPERA', 'RESUELTA', 'CANCELADA', 'RECHAZADA', 'ASIGNADA'},
    'EN_ATENCION': {'EN_ESPERA', 'ASIGNADA', 'RESUELTA', 'CANCELADA'},
    'EN_ESPERA': {'EN_ATENCION', 'ASIGNADA', 'RESUELTA', 'CANCELADA'},
    'RESUELTA': {'CERRADA'},
    'CERRADA': set(),
    'RECHAZADA': set(),
    'CANCELADA': set(),
    'DUPLICADA': set(),
}

_RESPONSIBLE_STATE_CODES = {'EN_ATENCION', 'EN_ESPERA', 'RESUELTA'}

_PERMISSION_COLUMNS = {
    'leer': 'puede_leer',
    'crear': 'puede_crear',
    'editar': 'puede_editar',
    'actualizar': 'puede_editar',
    'eliminar': 'puede_eliminar',
}


class AssignmentError(Exception):
    """Error de negocio controlado del modulo."""


class IncidentNotFoundError(AssignmentError):
    pass


class ResponsableNotFoundError(AssignmentError):
    pass


class ResponsableInactiveError(AssignmentError):
    pass


class ResponsableNotAllowedError(AssignmentError):
    pass


class IncidentAlreadyAssignedError(AssignmentError):
    pass


class IncidentNotAvailableError(AssignmentError):
    pass


class AreaResolutionError(AssignmentError):
    pass


class StateNotFoundError(AssignmentError):
    pass


class StateTransitionError(AssignmentError):
    pass


class OperationForbiddenError(AssignmentError):
    pass


class PermissionRevokedError(AssignmentError):
    pass


class AssignmentRepository:
    _INCIDENT_COLUMNS = '''
        i.public_id, i.folio, i.titulo, i.creado, i.actualizado, i.resuelta_en,
        u.public_id AS reportado_por_public_id,
        concat_ws(' ', u.nombres, u.apellidos) AS reportado_por_nombre,
        l.public_id AS ubicacion_public_id, l.codigo AS ubicacion_codigo, l.nombre AS ubicacion_nombre,
        e.public_id AS edificio_public_id, e.nombre AS edificio_nombre,
        c.public_id AS categoria_public_id, c.nombre AS categoria_nombre,
        p.public_id AS prioridad_public_id, p.nombre AS prioridad_nombre, p.nivel AS prioridad_nivel,
        s.public_id AS estado_incidencia_public_id, s.codigo AS estado_incidencia_codigo,
        s.nombre AS estado_incidencia_nombre, s.es_final,
        a.public_id AS asignacion_public_id, a.asignado_en, a.finalizado_en,
        a.observaciones AS asignacion_observaciones,
        ar.public_id AS area_public_id, ar.codigo AS area_codigo, ar.nombre AS area_nombre,
        ru.public_id AS responsable_public_id,
        NULLIF(concat_ws(' ', ru.nombres, ru.apellidos), '') AS responsable_nombre,
        ru.correo AS responsable_correo
    '''
    _INCIDENT_FROM = '''
        FROM public.incidencias i
        JOIN public.usuarios u ON u.id = i.reportado_por_id
        JOIN public.ubicaciones l ON l.id = i.ubicacion_id
        JOIN public.edificios e ON e.id = l.edificio_id
        JOIN public.categorias_incidencia c ON c.id = i.categoria_id
        JOIN public.prioridades p ON p.id = i.prioridad_id
        JOIN public.estados_incidencia s ON s.id = i.estado_incidencia_id
        LEFT JOIN LATERAL (
            SELECT ax.id, ax.public_id, ax.area_id, ax.responsable_id,
                   ax.asignado_en, ax.finalizado_en, ax.observaciones
            FROM public.asignaciones ax
            WHERE ax.incidencia_id = i.id AND ax.estado = TRUE AND ax.finalizado_en IS NULL
            ORDER BY ax.asignado_en DESC, ax.id DESC
            LIMIT 1
        ) a ON TRUE
        LEFT JOIN public.areas_responsables ar ON ar.id = a.area_id
        LEFT JOIN public.usuarios ru ON ru.id = a.responsable_id
    '''
    _ASSIGNMENT_COLUMNS = '''
        a.public_id, a.asignado_en, a.finalizado_en, a.observaciones, a.estado, a.creado, a.actualizado,
        i.public_id AS incidencia_public_id, i.folio,
        ar.public_id AS area_public_id, ar.codigo AS area_codigo, ar.nombre AS area_nombre,
        ru.public_id AS responsable_public_id,
        NULLIF(concat_ws(' ', ru.nombres, ru.apellidos), '') AS responsable_nombre,
        ru.correo AS responsable_correo,
        ap.public_id AS asignado_por_public_id,
        concat_ws(' ', ap.nombres, ap.apellidos) AS asignado_por_nombre
    '''
    _ASSIGNMENT_FROM = '''
        FROM public.asignaciones a
        JOIN public.incidencias i ON i.id = a.incidencia_id
        JOIN public.areas_responsables ar ON ar.id = a.area_id
        LEFT JOIN public.usuarios ru ON ru.id = a.responsable_id
        JOIN public.usuarios ap ON ap.id = a.asignado_por_id
    '''

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _roles(user: dict) -> set[str]:
        return {role.get('codigo') for role in user.get('roles', [])}

    @classmethod
    def is_admin(cls, user: dict) -> bool:
        return ADMIN_ROLE in cls._roles(user)

    @staticmethod
    def _incident_dict(row: dict) -> dict:
        data = dict(row)
        asignacion = None
        if data.get('asignacion_public_id') is not None:
            asignacion = {
                'public_id': data.pop('asignacion_public_id'),
                'area_public_id': data.pop('area_public_id'),
                'area_codigo': data.pop('area_codigo'),
                'area_nombre': data.pop('area_nombre'),
                'responsable_public_id': data.pop('responsable_public_id'),
                'responsable_nombre': data.pop('responsable_nombre'),
                'responsable_correo': data.pop('responsable_correo'),
                'asignado_en': data.pop('asignado_en'),
                'finalizado_en': data.pop('finalizado_en'),
                'observaciones': data.pop('asignacion_observaciones'),
            }
        else:
            for key in ('asignacion_public_id', 'asignado_en', 'finalizado_en',
                        'asignacion_observaciones', 'area_public_id', 'area_codigo', 'area_nombre',
                        'responsable_public_id', 'responsable_nombre', 'responsable_correo'):
                data.pop(key, None)
        data['asignacion'] = asignacion
        return data

    @staticmethod
    def _status_dict(row: dict) -> dict:
        data = dict(row)
        asignacion = None
        if data.get('asignacion_public_id') is not None:
            asignacion = {
                'public_id': data.pop('asignacion_public_id'),
                'area_public_id': data.pop('area_public_id'),
                'area_codigo': data.pop('area_codigo'),
                'area_nombre': data.pop('area_nombre'),
                'responsable_public_id': data.pop('responsable_public_id'),
                'responsable_nombre': data.pop('responsable_nombre'),
                'responsable_correo': data.pop('responsable_correo'),
                'asignado_en': data.pop('asignado_en'),
                'finalizado_en': data.pop('finalizado_en'),
                'observaciones': data.pop('asignacion_observaciones'),
            }
        else:
            for key in ('asignacion_public_id', 'asignado_en', 'finalizado_en',
                        'asignacion_observaciones', 'area_public_id', 'area_codigo', 'area_nombre',
                        'responsable_public_id', 'responsable_nombre', 'responsable_correo'):
                data.pop(key, None)
        return {
            'public_id': data['public_id'],
            'folio': data['folio'],
            'actualizado': data['actualizado'],
            'resuelta_en': data['resuelta_en'],
            'estado_incidencia_public_id': data['estado_incidencia_public_id'],
            'codigo': data['estado_incidencia_codigo'],
            'nombre': data['estado_incidencia_nombre'],
            'es_final': data['es_final'],
            'asignacion': asignacion,
        }

    @staticmethod
    def _permission_clause(permission: str) -> str:
        try:
            return _PERMISSION_COLUMNS[permission]
        except KeyError as exc:
            raise ValueError('Permiso no soportado') from exc

    def _assert_permission(self, cursor, *, actor_id, module_code, permission, allowed_roles=None):
        column = self._permission_clause(permission)
        sql = f'''
            SELECT 1
            FROM public.usuarios u
            JOIN public.usuario_rol ur ON ur.usuario_id = u.id
            JOIN public.roles r ON r.id = ur.rol_id
            JOIN public.moduloxrol mr ON mr.rol_id = r.id
            JOIN public.modulos m ON m.id = mr.modulo_id
            WHERE u.id = %s AND u.estado = TRUE AND ur.estado = TRUE AND r.estado = TRUE
              AND mr.estado = TRUE AND m.estado = TRUE
              AND m.codigo = %s AND mr.{column} = TRUE
        '''
        values = [actor_id, module_code]
        if allowed_roles:
            sql += ' AND r.codigo = ANY(%s)'
            values.append(list(allowed_roles))
        sql += ' LIMIT 1 FOR SHARE OF u, ur, r, mr, m'
        cursor.execute(sql, tuple(values))
        if cursor.fetchone() is None:
            raise PermissionRevokedError()

    def _lock_incident(self, cursor, public_id) -> dict:
        cursor.execute('''
            SELECT i.id, i.public_id, i.folio, i.estado_incidencia_id,
                   s.codigo AS estado_codigo, s.es_final,
                   c.codigo AS categoria_codigo
            FROM public.incidencias i
            JOIN public.estados_incidencia s ON s.id = i.estado_incidencia_id
            JOIN public.categorias_incidencia c ON c.id = i.categoria_id
            WHERE i.public_id = %s AND i.estado = TRUE
            FOR UPDATE OF i
        ''', (str(public_id),))
        row = cursor.fetchone()
        if row is None:
            raise IncidentNotFoundError()
        return row

    def _responsable(self, cursor, public_id) -> dict:
        cursor.execute('''
            SELECT u.id, u.public_id, u.estado,
                   concat_ws(' ', u.nombres, u.apellidos) AS nombre, u.correo,
                   EXISTS (
                       SELECT 1 FROM public.usuario_rol ur
                       JOIN public.roles r ON r.id = ur.rol_id
                       WHERE ur.usuario_id = u.id AND ur.estado AND r.estado
                         AND r.codigo = 'RESPONSABLE'
                   ) AS es_responsable,
                   EXISTS (
                       SELECT 1 FROM public.usuario_rol ur2
                       JOIN public.roles r2 ON r2.id = ur2.rol_id
                       JOIN public.moduloxrol mr ON mr.rol_id = r2.id
                       JOIN public.modulos m ON m.id = mr.modulo_id
                       WHERE ur2.usuario_id = u.id AND ur2.estado AND r2.estado
                         AND mr.estado AND m.estado AND m.codigo = 'ASIGNACIONES'
                         AND mr.puede_editar
                   ) AS puede_atender
            FROM public.usuarios u
            WHERE u.public_id = %s
        ''', (str(public_id),))
        row = cursor.fetchone()
        if row is None:
            raise ResponsableNotFoundError()
        if not row['estado']:
            raise ResponsableInactiveError()
        if not (row['es_responsable'] or row['puede_atender']):
            raise ResponsableNotAllowedError()
        return row

    def _resolve_area(self, cursor, *, area_public_id, categoria_codigo) -> dict:
        if area_public_id is not None:
            cursor.execute('''
                SELECT id, public_id, codigo, nombre
                FROM public.areas_responsables
                WHERE public_id = %s AND estado = TRUE
            ''', (str(area_public_id),))
            area = cursor.fetchone()
            if area is None:
                raise AreaResolutionError('El area indicada no existe o esta inactiva')
            return area
        candidate = _AREA_BY_CATEGORY.get(categoria_codigo, categoria_codigo)
        cursor.execute('''
            SELECT id, public_id, codigo, nombre
            FROM public.areas_responsables
            WHERE codigo = %s AND estado = TRUE
        ''', (candidate,))
        area = cursor.fetchone()
        if area is not None:
            return area
        cursor.execute('''
            SELECT id, public_id, codigo, nombre
            FROM public.areas_responsables
            WHERE estado = TRUE
            ORDER BY id
            LIMIT 2
        ''')
        areas = cursor.fetchall()
        if len(areas) != 1:
            raise AreaResolutionError(
                'No se pudo determinar el area responsable; indica area_public_id'
            )
        return areas[0]

    def _active_assignment(self, cursor, incidencia_id) -> dict | None:
        cursor.execute('''
            SELECT a.id, a.public_id, a.responsable_id,
                   ru.public_id AS responsable_public_id,
                   NULLIF(concat_ws(' ', ru.nombres, ru.apellidos), '') AS responsable_nombre
            FROM public.asignaciones a
            LEFT JOIN public.usuarios ru ON ru.id = a.responsable_id
            WHERE a.incidencia_id = %s AND a.estado = TRUE AND a.finalizado_en IS NULL
            ORDER BY a.asignado_en DESC, a.id DESC
            LIMIT 1
            FOR UPDATE OF a
        ''', (incidencia_id,))
        return cursor.fetchone()

    @staticmethod
    def _state_by_code(cursor, code) -> dict:
        cursor.execute('''
            SELECT id, public_id, codigo, nombre, es_final
            FROM public.estados_incidencia
            WHERE codigo = %s AND estado = TRUE
            FOR SHARE
        ''', (code,))
        state = cursor.fetchone()
        if state is None:
            raise StateNotFoundError('El estado ' + code + ' no existe o esta inactivo')
        return state

    @staticmethod
    def _state_by_public_id(cursor, public_id) -> dict:
        cursor.execute('''
            SELECT id, public_id, codigo, nombre, es_final
            FROM public.estados_incidencia
            WHERE public_id = %s AND estado = TRUE
            FOR SHARE
        ''', (str(public_id),))
        state = cursor.fetchone()
        if state is None:
            raise StateNotFoundError()
        return state

    @staticmethod
    def _validate_transition(current_code, target_code):
        if current_code == target_code:
            return
        allowed = _STATE_TRANSITIONS.get(current_code)
        if allowed is None or target_code not in allowed:
            raise StateTransitionError(
                'La transicion de ' + current_code + ' a ' + target_code + ' no esta permitida'
            )

    def _close_assignment(self, cursor, assignment_id):
        cursor.execute('''
            UPDATE public.asignaciones
            SET finalizado_en = clock_timestamp(), actualizado = statement_timestamp()
            WHERE id = %s AND estado = TRUE AND finalizado_en IS NULL
        ''', (assignment_id,))

    def _insert_assignment(self, cursor, *, incidencia_id, area_id, responsable_id,
                           actor_id, observacion) -> str:
        try:
            cursor.execute('''
                INSERT INTO public.asignaciones
                    (incidencia_id, area_id, responsable_id, asignado_por_id, observaciones)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING public_id
            ''', (incidencia_id, area_id, responsable_id, actor_id, observacion))
        except psycopg2.errors.UniqueViolation as exc:
            if exc.diag.constraint_name == 'uq_asignaciones_vigente':
                raise IncidentAlreadyAssignedError() from exc
            raise
        return cursor.fetchone()['public_id']

    @staticmethod
    def _update_state(cursor, *, incidencia_id, state_id, clear_resolution=False,
                      mark_resolved=False):
        if mark_resolved:
            cursor.execute('''
                UPDATE public.incidencias
                SET estado_incidencia_id = %s,
                    resuelta_en = COALESCE(resuelta_en, clock_timestamp())
                WHERE id = %s
            ''', (state_id, incidencia_id))
        elif clear_resolution:
            cursor.execute('''
                UPDATE public.incidencias
                SET estado_incidencia_id = %s, resuelta_en = NULL
                WHERE id = %s
            ''', (state_id, incidencia_id))
        else:
            cursor.execute('''
                UPDATE public.incidencias
                SET estado_incidencia_id = %s
                WHERE id = %s
            ''', (state_id, incidencia_id))

    @staticmethod
    def _insert_history(cursor, *, incidencia_id, actor_id, previous_state_id,
                        new_state_id, observation):
        cursor.execute('''
            INSERT INTO public.historial_incidencia
                (incidencia_id, cambiado_por_id, estado_anterior_id, estado_nuevo_id, observacion)
            VALUES (%s, %s, %s, %s, %s)
        ''', (incidencia_id, actor_id, previous_state_id, new_state_id, observation))

    def _assignment_result(self, cursor, public_id) -> dict:
        cursor.execute('SELECT ' + self._ASSIGNMENT_COLUMNS + self._ASSIGNMENT_FROM +
                       ' WHERE a.public_id = %s', (str(public_id),))
        return dict(cursor.fetchone())

    # -------------------------------------------------------------- escrituras
    def assign(self, incidencia_public_id, data, *, actor_id, actor_user) -> dict:
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                incident = self._lock_incident(cursor, incidencia_public_id)
                self._assert_permission(
                    cursor, actor_id=actor_id, module_code='ASIGNACIONES', permission='crear'
                )
                responsable = self._responsable(cursor, data['responsable_public_id'])
                area = self._resolve_area(
                    cursor, area_public_id=data.get('area_public_id'),
                    categoria_codigo=incident['categoria_codigo'],
                )
                previous = self._active_assignment(cursor, incident['id'])
                if previous is not None:
                    if previous['responsable_id'] == responsable['id']:
                        raise IncidentAlreadyAssignedError()
                    self._close_assignment(cursor, previous['id'])
                target = self._state_by_code(cursor, ASSIGNED_STATE)
                self._validate_transition(incident['estado_codigo'], target['codigo'])
                new_public_id = self._insert_assignment(
                    cursor, incidencia_id=incident['id'], area_id=area['id'],
                    responsable_id=responsable['id'], actor_id=actor_id,
                    observacion=data.get('observacion'),
                )
                if incident['estado_incidencia_id'] != target['id']:
                    self._update_state(
                        cursor, incidencia_id=incident['id'], state_id=target['id'],
                        clear_resolution=not target['es_final'],
                    )
                previous_name = previous['responsable_nombre'] if previous else None
                action = 'REASIGNACION' if previous is not None else 'ASIGNACION'
                observation = (
                    f'[{action}] Responsable anterior: {previous_name or "sin asignar"}. '
                    f'Responsable nuevo: {responsable["nombre"]}.'
                )
                if data.get('observacion'):
                    observation += ' Observacion: ' + data['observacion']
                self._insert_history(
                    cursor, incidencia_id=incident['id'], actor_id=actor_id,
                    previous_state_id=None if incident['estado_codigo'] == target['codigo']
                    else incident['estado_incidencia_id'],
                    new_state_id=target['id'], observation=observation,
                )
                result = self._assignment_result(cursor, new_public_id)
            connection.commit()
        return result

    def take(self, incidencia_public_id, *, actor_id, actor_user) -> dict:
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                incident = self._lock_incident(cursor, incidencia_public_id)
                self._assert_permission(
                    cursor, actor_id=actor_id, module_code='ASIGNACIONES',
                    permission='editar', allowed_roles={RESPONSIBLE_ROLE, ADMIN_ROLE},
                )
                if self._active_assignment(cursor, incident['id']) is not None:
                    raise IncidentNotAvailableError()
                area = self._resolve_area(
                    cursor, area_public_id=None, categoria_codigo=incident['categoria_codigo']
                )
                target = self._state_by_code(cursor, ASSIGNED_STATE)
                self._validate_transition(incident['estado_codigo'], target['codigo'])
                new_public_id = self._insert_assignment(
                    cursor, incidencia_id=incident['id'], area_id=area['id'],
                    responsable_id=actor_id, actor_id=actor_id, observacion=None,
                )
                if incident['estado_incidencia_id'] != target['id']:
                    self._update_state(
                        cursor, incidencia_id=incident['id'], state_id=target['id'],
                        clear_resolution=not target['es_final'],
                    )
                self._insert_history(
                    cursor, incidencia_id=incident['id'], actor_id=actor_id,
                    previous_state_id=None if incident['estado_codigo'] == target['codigo']
                    else incident['estado_incidencia_id'],
                    new_state_id=target['id'],
                    observation='[TOMA] El responsable tomo la incidencia.',
                )
                result = self._assignment_result(cursor, new_public_id)
            connection.commit()
        return result

    def change_state(self, incidencia_public_id, data, *, actor_id, actor_user) -> dict:
        is_admin = self.is_admin(actor_user)
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                incident = self._lock_incident(cursor, incidencia_public_id)
                self._assert_permission(
                    cursor, actor_id=actor_id, module_code='INCIDENCIAS', permission='editar'
                )
                target = self._state_by_public_id(cursor, data['estado_incidencia_public_id'])
                if target['id'] == incident['estado_incidencia_id']:
                    raise StateTransitionError('La incidencia ya se encuentra en ese estado')
                self._validate_transition(incident['estado_codigo'], target['codigo'])
                if not is_admin:
                    active = self._active_assignment(cursor, incident['id'])
                    if active is None or active['responsable_id'] != actor_id:
                        raise OperationForbiddenError()
                    if target['codigo'] not in _RESPONSIBLE_STATE_CODES:
                        raise OperationForbiddenError(
                            'El responsable no puede aplicar ese estado administrativo'
                        )
                self._update_state(
                    cursor, incidencia_id=incident['id'], state_id=target['id'],
                    clear_resolution=not target['es_final'],
                    mark_resolved=target['codigo'] == RESOLVED_STATE,
                )
                observation = (
                    f'[CAMBIO_ESTADO] {incident["estado_codigo"]} -> {target["codigo"]}.'
                )
                if data.get('observacion'):
                    observation += ' Observacion: ' + data['observacion']
                self._insert_history(
                    cursor, incidencia_id=incident['id'], actor_id=actor_id,
                    previous_state_id=incident['estado_incidencia_id'],
                    new_state_id=target['id'], observation=observation,
                )
                cursor.execute('SELECT ' + self._INCIDENT_COLUMNS + self._INCIDENT_FROM +
                               ' WHERE i.public_id = %s', (str(incidencia_public_id),))
                result = self._status_dict(cursor.fetchone())
            connection.commit()
        return result

    # --------------------------------------------------------------- consultas
    @staticmethod
    def _incident_filters(query, *, require_available=False):
        clauses = ['i.estado = TRUE']
        values = []
        if require_available:
            clauses += [
                's.es_final = FALSE',
                'NOT EXISTS (SELECT 1 FROM public.asignaciones ax '
                'WHERE ax.incidencia_id = i.id AND ax.estado AND ax.finalizado_en IS NULL)',
            ]
        if query.get('search'):
            clauses.append(
                '(i.folio ILIKE %s OR i.titulo ILIKE %s OR u.correo ILIKE %s '
                'OR l.nombre ILIKE %s OR l.codigo ILIKE %s)'
            )
            values.extend([f'%{query["search"]}%'] * 5)
        if query.get('estado') is not None:
            clauses.append('i.estado = %s')
            values.append(query['estado'])
        if query.get('fecha_desde'):
            clauses.append("i.creado >= (%s::date::timestamp AT TIME ZONE 'America/Bogota')")
            values.append(query['fecha_desde'])
        if query.get('fecha_hasta'):
            clauses.append("i.creado < ((%s::date + 1)::timestamp AT TIME ZONE 'America/Bogota')")
            values.append(query['fecha_hasta'])
        for key, column in {
            'categoria_public_id': 'c.public_id',
            'prioridad_public_id': 'p.public_id',
            'estado_incidencia_public_id': 's.public_id',
            'ubicacion_public_id': 'l.public_id',
            'reportado_por_public_id': 'u.public_id',
        }.items():
            if query.get(key) is not None:
                clauses.append(column + ' = %s')
                values.append(str(query[key]))
        return clauses, values

    def list_available(self, query: dict) -> dict:
        clauses, values = self._incident_filters(query, require_available=True)
        where = ' WHERE ' + ' AND '.join(clauses)
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute('SELECT COUNT(*) AS total ' + self._INCIDENT_FROM + where,
                               tuple(values))
                total = int(cursor.fetchone()['total'])
                cursor.execute(
                    'SELECT ' + self._INCIDENT_COLUMNS + self._INCIDENT_FROM + where +
                    ' ORDER BY p.nivel ASC, i.creado ASC, i.id ASC LIMIT %s OFFSET %s',
                    tuple(values + [query['page_size'], (query['page'] - 1) * query['page_size']]),
                )
                items = [self._incident_dict(row) for row in cursor.fetchall()]
        return {'items': items, 'total': total, 'page': query['page'],
                'page_size': query['page_size']}

    def list_assigned(self, query: dict, *, responsable_id: int) -> dict:
        clauses, values = self._incident_filters(query)
        clauses += ['a.id IS NOT NULL', 'a.responsable_id = %s']
        values.append(responsable_id)
        where = ' WHERE ' + ' AND '.join(clauses)
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute('SELECT COUNT(*) AS total ' + self._INCIDENT_FROM + where,
                               tuple(values))
                total = int(cursor.fetchone()['total'])
                cursor.execute(
                    'SELECT ' + self._INCIDENT_COLUMNS + self._INCIDENT_FROM + where +
                    ' ORDER BY p.nivel ASC, i.creado ASC, i.id ASC LIMIT %s OFFSET %s',
                    tuple(values + [query['page_size'], (query['page'] - 1) * query['page_size']]),
                )
                items = [self._incident_dict(row) for row in cursor.fetchall()]
        return {'items': items, 'total': total, 'page': query['page'],
                'page_size': query['page_size']}

    def list_assignments(self, query: dict, *, responsable_public_id=None,
                         incidencia_public_id=None) -> dict:
        clauses, values = ['TRUE'], []
        if query.get('estado') is not None:
            clauses.append('a.estado = %s')
            values.append(query['estado'])
        if query.get('solo_vigentes'):
            clauses.append('a.finalizado_en IS NULL')
        if responsable_public_id is not None:
            clauses.append('ru.public_id = %s')
            values.append(str(responsable_public_id))
        if incidencia_public_id is not None:
            clauses.append('i.public_id = %s')
            values.append(str(incidencia_public_id))
        if query.get('search'):
            clauses.append('(i.folio ILIKE %s OR i.titulo ILIKE %s)')
            values.extend([f'%{query["search"]}%'] * 2)
        where = ' WHERE ' + ' AND '.join(clauses)
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute('SELECT COUNT(*) AS total ' + self._ASSIGNMENT_FROM + where,
                               tuple(values))
                total = int(cursor.fetchone()['total'])
                cursor.execute(
                    'SELECT ' + self._ASSIGNMENT_COLUMNS + self._ASSIGNMENT_FROM + where +
                    ' ORDER BY a.asignado_en DESC, a.id DESC LIMIT %s OFFSET %s',
                    tuple(values + [query['page_size'], (query['page'] - 1) * query['page_size']]),
                )
                items = [dict(row) for row in cursor.fetchall()]
        return {'items': items, 'total': total, 'page': query['page'],
                'page_size': query['page_size']}

    def _incident_access(self, cursor, public_id, *, viewer_id, is_admin) -> dict:
        cursor.execute('''
            SELECT i.id, a.responsable_id
            FROM public.incidencias i
            LEFT JOIN LATERAL (
                SELECT ax.responsable_id
                FROM public.asignaciones ax
                WHERE ax.incidencia_id = i.id AND ax.estado = TRUE AND ax.finalizado_en IS NULL
                ORDER BY ax.asignado_en DESC, ax.id DESC
                LIMIT 1
            ) a ON TRUE
            WHERE i.public_id = %s AND i.estado = TRUE
        ''', (str(public_id),))
        row = cursor.fetchone()
        if row is None:
            raise IncidentNotFoundError()
        if not is_admin and row['responsable_id'] != viewer_id:
            raise OperationForbiddenError()
        return row

    def list_incident_assignments(self, incidencia_public_id, *, viewer_id, is_admin,
                                  page=1, page_size=20) -> dict:
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                self._incident_access(cursor, incidencia_public_id,
                                      viewer_id=viewer_id, is_admin=is_admin)
                clauses, values = ['i.public_id = %s'], [str(incidencia_public_id)]
                if not is_admin:
                    clauses.append('a.responsable_id = %s')
                    values.append(viewer_id)
                where = ' WHERE ' + ' AND '.join(clauses)
                cursor.execute('SELECT COUNT(*) AS total ' + self._ASSIGNMENT_FROM + where,
                               tuple(values))
                total = int(cursor.fetchone()['total'])
                cursor.execute(
                    'SELECT ' + self._ASSIGNMENT_COLUMNS + self._ASSIGNMENT_FROM + where +
                    ' ORDER BY a.asignado_en DESC, a.id DESC LIMIT %s OFFSET %s',
                    tuple(values + [page_size, (page - 1) * page_size]),
                )
                items = [dict(row) for row in cursor.fetchall()]
        return {'items': items, 'total': total, 'page': page, 'page_size': page_size}

    def get_status(self, incidencia_public_id, *, viewer_id, is_admin) -> dict:
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                self._incident_access(cursor, incidencia_public_id,
                                      viewer_id=viewer_id, is_admin=is_admin)
                cursor.execute('SELECT ' + self._INCIDENT_COLUMNS + self._INCIDENT_FROM +
                               ' WHERE i.public_id = %s', (str(incidencia_public_id),))
                row = cursor.fetchone()
        if row is None:
            raise IncidentNotFoundError()
        return self._status_dict(row)

    def list_history(self, incidencia_public_id, *, page=1, page_size=20) -> dict:
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1 FROM public.incidencias WHERE public_id = %s AND estado = TRUE',
                               (str(incidencia_public_id),))
                if cursor.fetchone() is None:
                    raise IncidentNotFoundError()
                base = '''
                    FROM public.historial_incidencia h
                    JOIN public.incidencias i ON i.id = h.incidencia_id
                    JOIN public.usuarios u ON u.id = h.cambiado_por_id
                    LEFT JOIN public.estados_incidencia sa ON sa.id = h.estado_anterior_id
                    JOIN public.estados_incidencia sn ON sn.id = h.estado_nuevo_id
                    WHERE i.public_id = %s AND h.estado = TRUE
                '''
                values = (str(incidencia_public_id),)
                cursor.execute('SELECT COUNT(*) AS total ' + base, values)
                total = int(cursor.fetchone()['total'])
                cursor.execute('''
                    SELECT h.public_id, h.creado, h.observacion,
                           i.public_id AS incidencia_public_id, i.folio,
                           u.public_id AS cambiado_por_public_id,
                           concat_ws(' ', u.nombres, u.apellidos) AS cambiado_por_nombre,
                           sa.public_id AS estado_anterior_public_id,
                           sa.codigo AS estado_anterior_codigo,
                           sa.nombre AS estado_anterior_nombre,
                           sn.public_id AS estado_nuevo_public_id,
                           sn.codigo AS estado_nuevo_codigo,
                           sn.nombre AS estado_nuevo_nombre
                ''' + base + ' ORDER BY h.creado DESC, h.id DESC LIMIT %s OFFSET %s',
                    values + (page_size, (page - 1) * page_size))
                items = [dict(row) for row in cursor.fetchall()]
        return {'items': items, 'total': total, 'page': page, 'page_size': page_size}

    def list_areas(self) -> list[dict]:
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute('''
                    SELECT public_id, codigo, nombre
                    FROM public.areas_responsables
                    WHERE estado = TRUE
                    ORDER BY nombre, id
                ''')
                return [dict(row) for row in cursor.fetchall()]
