"""Pruebas del Modulo 6 con BD simulada; no escriben en Neon."""
import asyncio
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import uuid4

import psycopg2
from pydantic import ValidationError

from app.api import dependencies, rutas_asignaciones
from app.core.security import create_access_token
from app.models.asignacion import AsignacionCreate, CambioEstadoCreate
from app.repositories.asignacion_repo import (
    IncidentAlreadyAssignedError,
    IncidentNotFoundError,
    IncidentNotAvailableError,
    OperationForbiddenError,
    PermissionRevokedError,
    ResponsableInactiveError,
    ResponsableNotAllowedError,
    ResponsableNotFoundError,
    AreaResolutionError,
    StateNotFoundError,
    StateTransitionError,
    AssignmentRepository,
)
import test_usuarios_permisos as fixtures


def now():
    return datetime.now(timezone.utc)


def incident_row(**extra):
    return {
        'public_id': uuid4(), 'folio': 'IUB-PRUEBA', 'titulo': 'Luz averiada',
        'reportado_por_public_id': uuid4(), 'reportado_por_nombre': 'Ana',
        'ubicacion_public_id': uuid4(), 'ubicacion_codigo': 'C1-101',
        'ubicacion_nombre': 'Aula 101', 'edificio_public_id': uuid4(),
        'edificio_nombre': 'C1', 'categoria_public_id': uuid4(),
        'categoria_nombre': 'Electricidad', 'prioridad_public_id': uuid4(),
        'prioridad_nombre': 'Alta', 'prioridad_nivel': 1,
        'estado_incidencia_public_id': uuid4(), 'estado_incidencia_codigo': 'ASIGNADA',
        'estado_incidencia_nombre': 'Asignada', 'es_final': False,
        'creado': now(), 'actualizado': now(), 'resuelta_en': None,
        'asignacion_public_id': uuid4(), 'asignado_en': now(), 'finalizado_en': None,
        'asignacion_observaciones': None, 'area_public_id': uuid4(),
        'area_codigo': 'ELECTRICA', 'area_nombre': 'Electrica',
        'responsable_public_id': uuid4(), 'responsable_nombre': 'Oscar',
        'responsable_correo': 'oscar@example.com', **extra,
    }


def assignment_row(**extra):
    return {
        'public_id': uuid4(), 'asignado_en': now(), 'finalizado_en': None,
        'observaciones': None, 'estado': True, 'creado': now(), 'actualizado': now(),
        'incidencia_public_id': uuid4(), 'folio': 'IUB-PRUEBA',
        'area_public_id': uuid4(), 'area_codigo': 'ELECTRICA',
        'area_nombre': 'Electrica', 'responsable_public_id': uuid4(),
        'responsable_nombre': 'Oscar', 'responsable_correo': 'oscar@example.com',
        'asignado_por_public_id': uuid4(), 'asignado_por_nombre': 'Admin', **extra,
    }


class AssignmentModelTests(TestCase):
    def test_assignment_payload_normalizes_and_rejects_extra_or_invalid_fields(self):
        data = AsignacionCreate(responsable_public_id=uuid4(), observacion='  Revisar  ')
        self.assertEqual(data.observacion, 'Revisar')
        self.assertIsNone(AsignacionCreate(responsable_public_id=uuid4(), observacion='  ').observacion)
        for change in ({'responsable_public_id': 'no-uuid'}, {'incidencia_id': 1},
                       {'observacion': 'x' * 1001}):
            with self.subTest(change=change), self.assertRaises(ValidationError):
                AsignacionCreate(**{'responsable_public_id': uuid4(), **change})

    def test_state_payload_requires_public_uuid_and_normalizes_observation(self):
        data = CambioEstadoCreate(estado_incidencia_public_id=uuid4(), observacion=' ok ')
        self.assertEqual(data.observacion, 'ok')
        for change in ({'estado_incidencia_public_id': 'x'}, {'estado_incidencia_id': 1},
                       {'codigo': 'CERRADA'}):
            with self.subTest(change=change), self.assertRaises(ValidationError):
                CambioEstadoCreate(**{'estado_incidencia_public_id': uuid4(), **change})


class AssignmentEndpointTests(TestCase):
    def setUp(self):
        self.user = fixtures.public_user(usuario_id=42, roles=[{'codigo': 'ADMINISTRADOR'}])
        self.token = create_access_token(self.user['public_id'])
        self.context = self.enterContext(
            patch.object(dependencies._USER_REPOSITORY, 'get_authenticated_context',
                         return_value=self.user)
        )
        self.permission = self.enterContext(
            patch.object(dependencies._USER_REPOSITORY, 'has_permission', return_value=True)
        )

    def request(self, method, path, **kwargs):
        kwargs.setdefault('token', self.token)
        if 'payload' in kwargs:
            kwargs['payload'] = {
                key: str(value) if hasattr(value, 'hex') else value
                for key, value in kwargs['payload'].items()
            }
        return asyncio.run(fixtures.http_request(method, '/api/v1/incidencias' + path, **kwargs))

    def test_assign_requires_asignaciones_create_and_returns_201(self):
        value = assignment_row()
        with patch.object(rutas_asignaciones._REPOSITORY, 'assign', return_value=value) as assign:
            code, response = self.request('POST', '/%s/asignaciones' % uuid4(),
                                          payload={'responsable_public_id': uuid4()})
        self.assertEqual(code, 201, response)
        self.assertEqual(response['folio'], value['folio'])
        self.permission.assert_called_with(user_id=42, module_code='ASIGNACIONES', permission='crear')
        self.assertEqual(assign.call_args.kwargs['actor_id'], 42)

    def test_take_requires_responsible_role_and_edit_permission(self):
        self.user['roles'] = [{'codigo': 'RESPONSABLE'}]
        with patch.object(rutas_asignaciones._REPOSITORY, 'take', return_value=assignment_row()) as take:
            code, _ = self.request('POST', '/%s/tomar' % uuid4())
        self.assertEqual(code, 201)
        self.permission.assert_called_with(user_id=42, module_code='ASIGNACIONES', permission='editar')
        self.assertEqual(take.call_args.kwargs['actor_id'], 42)
        for role in ('ESTUDIANTE', 'DOCENTE'):
            self.user['roles'] = [{'codigo': role}]
            with patch.object(rutas_asignaciones._REPOSITORY, 'take') as blocked:
                self.assertEqual(self.request('POST', '/%s/tomar' % uuid4())[0], 403)
                blocked.assert_not_called()

    def test_change_state_requires_incidencias_edit_and_docente_is_denied_without_it(self):
        status = AssignmentRepository._status_dict(incident_row())
        with patch.object(rutas_asignaciones._REPOSITORY, 'change_state', return_value=status) as change:
            code, _ = self.request('PATCH', '/%s/estado' % uuid4(),
                                   payload={'estado_incidencia_public_id': uuid4()})
        self.assertEqual(code, 200)
        self.permission.assert_called_with(user_id=42, module_code='INCIDENCIAS', permission='editar')
        self.user['roles'] = [{'codigo': 'DOCENTE'}]
        self.permission.return_value = False
        with patch.object(rutas_asignaciones._REPOSITORY, 'change_state') as blocked:
            self.assertEqual(self.request('PATCH', '/%s/estado' % uuid4(),
                                          payload={'estado_incidencia_public_id': uuid4()})[0], 403)
            blocked.assert_not_called()

    def test_available_assigned_and_incident_queries_use_module_permission(self):
        listing = {'items': [AssignmentRepository._incident_dict(incident_row())],
                   'total': 1, 'page': 1, 'page_size': 20}
        with patch.object(rutas_asignaciones._REPOSITORY, 'list_available', return_value=listing) as available, \
             patch.object(rutas_asignaciones._REPOSITORY, 'list_assigned', return_value=listing) as assigned:
            self.assertEqual(self.request('GET', '/disponibles')[0], 200)
            self.assertEqual(self.request('GET', '/asignadas')[0], 200)
        available.assert_called_once()
        self.assertEqual(assigned.call_args.kwargs['responsable_id'], 42)
        self.permission.assert_any_call(user_id=42, module_code='ASIGNACIONES', permission='leer')
        self.user['roles'] = [{'codigo': 'ESTUDIANTE'}]
        self.permission.return_value = False
        with patch.object(rutas_asignaciones._REPOSITORY, 'list_available') as blocked:
            self.assertEqual(self.request('GET', '/disponibles')[0], 403)
            blocked.assert_not_called()

    def test_global_assignments_scope_non_admin_to_own_uuid(self):
        self.user['roles'] = [{'codigo': 'RESPONSABLE'}]
        listing = {'items': [assignment_row()], 'total': 1, 'page': 1, 'page_size': 20}
        with patch.object(rutas_asignaciones._REPOSITORY, 'list_assignments', return_value=listing) as listing_call:
            code, _ = self.request('GET', '/asignaciones')
        self.assertEqual(code, 200)
        self.assertEqual(listing_call.call_args.kwargs['responsable_public_id'], self.user['public_id'])
        other = uuid4()
        with patch.object(rutas_asignaciones._REPOSITORY, 'list_assignments') as blocked:
            self.assertEqual(self.request('GET', '/asignaciones', query={'responsable_public_id': str(other)})[0], 403)
            blocked.assert_not_called()

    def test_static_routes_are_resolved_before_the_incident_detail_route(self):
        listing = {'items': [], 'total': 0, 'page': 1, 'page_size': 20}
        with patch.object(rutas_asignaciones._REPOSITORY, 'list_available', return_value=listing), \
             patch('app.api.rutas_incidencias._REPOSITORY.get') as detail:
            self.assertEqual(self.request('GET', '/disponibles')[0], 200)
            detail.assert_not_called()

    def test_invalid_uuid_or_payload_does_not_touch_repository(self):
        with patch.object(rutas_asignaciones._REPOSITORY, 'assign') as assign:
            self.assertEqual(self.request('POST', '/no-es-uuid/asignaciones',
                                          payload={'responsable_public_id': uuid4()})[0], 422)
            self.assertEqual(self.request('POST', '/%s/asignaciones' % uuid4(),
                                          payload={'responsable_public_id': 'x'})[0], 422)
            assign.assert_not_called()

    def test_domain_errors_keep_expected_status_and_do_not_leak_details(self):
        cases = [
            (IncidentNotFoundError(), 404), (ResponsableNotFoundError(), 404),
            (ResponsableInactiveError(), 422), (ResponsableNotAllowedError(), 422),
            (AreaResolutionError('area'), 422), (StateNotFoundError('estado'), 422),
            (StateTransitionError('transicion'), 409), (IncidentAlreadyAssignedError(), 409),
            (IncidentNotAvailableError(), 409), (OperationForbiddenError(), 403),
            (PermissionRevokedError(), 403), (psycopg2.OperationalError('secret'), 503),
        ]
        for error, expected in cases:
            with self.subTest(error=type(error).__name__), \
                 patch.object(rutas_asignaciones._REPOSITORY, 'assign', side_effect=error):
                code, response = self.request('POST', '/%s/asignaciones' % uuid4(),
                                              payload={'responsable_public_id': uuid4()})
                self.assertEqual(code, expected)
                self.assertNotIn('secret', str(response))

    def test_anonymous_is_rejected_before_repository(self):
        with patch.object(rutas_asignaciones._REPOSITORY, 'assign') as assign:
            self.assertEqual(self.request('POST', '/%s/asignaciones' % uuid4(), token=None,
                                          payload={'responsable_public_id': uuid4()})[0], 401)
            assign.assert_not_called()


class AssignmentTransactionTests(TestCase):
    def setUp(self):
        self.connection = MagicMock()
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        self.enterContext(patch('app.core.database.get_connection', return_value=self.connection))
        self.repository = AssignmentRepository()
        self.actor = fixtures.public_user(usuario_id=42, roles=[{'codigo': 'ADMINISTRADOR'}])
        self.incident = {
            'id': 1, 'public_id': uuid4(), 'folio': 'IUB-PRUEBA',
            'estado_incidencia_id': 1, 'estado_codigo': 'ABIERTA',
            'es_final': False, 'categoria_codigo': 'ELECTRICIDAD',
        }
        self.responsable = {
            'id': 21, 'public_id': uuid4(), 'estado': True,
            'nombre': 'Oscar', 'correo': 'oscar@example.com',
            'es_responsable': True, 'puede_atender': True,
        }
        self.area = {'id': 2, 'public_id': uuid4(), 'codigo': 'ELECTRICA', 'nombre': 'Electrica'}
        self.assigned_state = {'id': 4, 'public_id': uuid4(), 'codigo': 'ASIGNADA',
                               'nombre': 'Asignada', 'es_final': False}
        self.attending_state = {'id': 5, 'public_id': uuid4(), 'codigo': 'EN_ATENCION',
                                'nombre': 'En atencion', 'es_final': False}
        self.result = assignment_row()

    def test_assign_locks_incident_inserts_assignment_updates_state_and_history(self):
        new_id = uuid4()
        self.cursor.fetchone.side_effect = [
            self.incident, {'ok': 1}, self.responsable, self.area, None,
            self.assigned_state, {'public_id': new_id}, self.result,
        ]
        result = self.repository.assign(
            self.incident['public_id'],
            {'responsable_public_id': self.responsable['public_id'],
             'area_public_id': self.area['public_id'], 'observacion': 'Coordinar acceso'},
            actor_id=42, actor_user=self.actor,
        )
        self.assertEqual(result['folio'], self.result['folio'])
        statements = [call.args[0] for call in self.cursor.execute.call_args_list]
        self.assertTrue(any('FOR UPDATE OF i' in sql for sql in statements))
        insert = next(call for call in self.cursor.execute.call_args_list
                      if 'INSERT INTO public.asignaciones' in call.args[0])
        self.assertEqual(insert.args[1], (1, 2, 21, 42, 'Coordinar acceso'))
        self.assertTrue(any('UPDATE public.incidencias' in sql for sql in statements))
        history = next(call for call in self.cursor.execute.call_args_list
                       if 'INSERT INTO public.historial_incidencia' in call.args[0])
        self.assertIn('[ASIGNACION]', history.args[1][-1])
        self.assertIn('Coordinar acceso', history.args[1][-1])
        self.connection.commit.assert_called_once()
        self.connection.rollback.assert_not_called()

    def test_reassignment_closes_previous_and_records_both_responsibles(self):
        previous = {'id': 9, 'public_id': uuid4(), 'responsable_id': 20,
                    'responsable_public_id': uuid4(), 'responsable_nombre': 'Anterior'}
        self.cursor.fetchone.side_effect = [
            self.incident, {'ok': 1}, self.responsable, self.area, previous,
            self.assigned_state, {'public_id': uuid4()}, self.result,
        ]
        self.repository.assign(
            self.incident['public_id'],
            {'responsable_public_id': self.responsable['public_id'],
             'area_public_id': self.area['public_id'], 'observacion': None},
            actor_id=42, actor_user=self.actor,
        )
        statements = [call.args[0] for call in self.cursor.execute.call_args_list]
        self.assertTrue(any('UPDATE public.asignaciones' in sql and 'finalizado_en' in sql
                            for sql in statements))
        history = next(call for call in self.cursor.execute.call_args_list
                       if 'INSERT INTO public.historial_incidencia' in call.args[0])
        self.assertIn('[REASIGNACION]', history.args[1][-1])
        self.assertIn('Anterior', history.args[1][-1])
        self.assertIn('Oscar', history.args[1][-1])

    def test_duplicate_or_concurrent_assignment_rolls_back_without_insert(self):
        previous = {'id': 9, 'public_id': uuid4(), 'responsable_id': 21,
                    'responsable_public_id': self.responsable['public_id'],
                    'responsable_nombre': 'Oscar'}
        self.cursor.fetchone.side_effect = [
            self.incident, {'ok': 1}, self.responsable, self.area, previous,
        ]
        with self.assertRaises(IncidentAlreadyAssignedError):
            self.repository.assign(
                self.incident['public_id'],
                {'responsable_public_id': self.responsable['public_id'],
                 'area_public_id': self.area['public_id'], 'observacion': None},
                actor_id=42, actor_user=self.actor,
            )
        self.assertFalse(any('INSERT INTO public.asignaciones' in call.args[0]
                             for call in self.cursor.execute.call_args_list))
        self.connection.rollback.assert_called_once()
        self.connection.commit.assert_not_called()

    def test_unique_index_conflict_is_translated_to_already_assigned(self):
        class UniqueConflict(psycopg2.errors.UniqueViolation):
            @property
            def diag(self):
                return SimpleNamespace(constraint_name='uq_asignaciones_vigente')

        self.cursor.fetchone.side_effect = [
            self.incident, {'ok': 1}, self.responsable, self.area, None, self.assigned_state,
        ]
        self.cursor.execute.side_effect = lambda sql, args=None: (
            (_ for _ in ()).throw(UniqueConflict())
            if 'INSERT INTO public.asignaciones' in sql else None
        )
        with self.assertRaises(IncidentAlreadyAssignedError):
            self.repository.assign(
                self.incident['public_id'],
                {'responsable_public_id': self.responsable['public_id'],
                 'area_public_id': self.area['public_id'], 'observacion': None},
                actor_id=42, actor_user=self.actor,
            )
        self.connection.rollback.assert_called_once()
        self.connection.commit.assert_not_called()

    def test_take_locks_incident_and_rejects_incident_already_taken(self):
        self.cursor.fetchone.side_effect = [
            self.incident, {'ok': 1}, {'id': 9, 'responsable_id': 22,
                                       'responsable_nombre': 'Otro', 'public_id': uuid4()},
        ]
        with self.assertRaises(IncidentNotAvailableError):
            self.repository.take(self.incident['public_id'], actor_id=42, actor_user=self.actor)
        self.assertFalse(any('INSERT INTO public.asignaciones' in call.args[0]
                             for call in self.cursor.execute.call_args_list))
        self.connection.rollback.assert_called_once()

    def test_two_responsibles_take_serially_and_only_one_succeeds(self):
        self.cursor.fetchone.side_effect = [
            self.incident, {'ok': 1}, None, self.area, self.assigned_state,
            {'public_id': uuid4()}, self.result,
        ]
        result = self.repository.take(self.incident['public_id'], actor_id=42, actor_user=self.actor)
        self.assertEqual(result['folio'], self.result['folio'])
        self.assertTrue(any('FOR UPDATE OF i' in call.args[0]
                            for call in self.cursor.execute.call_args_list))
        self.connection.commit.assert_called_once()
        self.connection.reset_mock()
        self.cursor.fetchone.side_effect = [
            self.incident, {'ok': 1}, {'id': 9, 'responsable_id': 42,
                                       'responsable_nombre': 'Oscar', 'public_id': uuid4()},
        ]
        with self.assertRaises(IncidentNotAvailableError):
            self.repository.take(self.incident['public_id'], actor_id=43, actor_user=self.actor)
        self.connection.commit.assert_not_called()
        self.connection.rollback.assert_called_once()

    def test_change_state_admin_can_transition_and_records_history(self):
        current = {**self.incident, 'estado_incidencia_id': 4, 'estado_codigo': 'ASIGNADA'}
        self.cursor.fetchone.side_effect = [
            current, {'ok': 1}, self.attending_state, incident_row(),
        ]
        result = self.repository.change_state(
            self.incident['public_id'],
            {'estado_incidencia_public_id': self.attending_state['public_id'],
             'observacion': 'Inicia atencion'},
            actor_id=42, actor_user=self.actor,
        )
        self.assertEqual(result['codigo'], 'ASIGNADA')
        statements = [call.args[0] for call in self.cursor.execute.call_args_list]
        self.assertTrue(any('UPDATE public.incidencias' in sql for sql in statements))
        history = next(call for call in self.cursor.execute.call_args_list
                       if 'INSERT INTO public.historial_incidencia' in call.args[0])
        self.assertIn('ASIGNADA -> EN_ATENCION', history.args[1][-1])
        self.connection.commit.assert_called_once()

    def test_responsible_can_only_change_own_incident_to_operational_state(self):
        current = {**self.incident, 'estado_incidencia_id': 4, 'estado_codigo': 'ASIGNADA'}
        responsible = fixtures.public_user(usuario_id=42, roles=[{'codigo': 'RESPONSABLE'}])
        other_active = {'id': 9, 'responsable_id': 99, 'responsable_nombre': 'Otro',
                        'public_id': uuid4()}
        self.cursor.fetchone.side_effect = [current, {'ok': 1}, self.attending_state, other_active]
        with self.assertRaises(OperationForbiddenError):
            self.repository.change_state(
                self.incident['public_id'],
                {'estado_incidencia_public_id': self.attending_state['public_id'],
                 'observacion': None},
                actor_id=42, actor_user=responsible,
            )
        self.connection.rollback.assert_called_once()
        self.connection.reset_mock()
        resolved = {**self.incident, 'estado_incidencia_id': 6, 'estado_codigo': 'RESUELTA',
                    'es_final': True}
        cerrar = {'id': 7, 'public_id': uuid4(), 'codigo': 'CERRADA',
                  'nombre': 'Cerrada', 'es_final': True}
        own_active = {'id': 9, 'responsable_id': 42, 'responsable_nombre': 'Oscar',
                      'public_id': uuid4()}
        self.cursor.fetchone.side_effect = [resolved, {'ok': 1}, cerrar, own_active]
        with self.assertRaises(OperationForbiddenError):
            self.repository.change_state(
                self.incident['public_id'],
                {'estado_incidencia_public_id': cerrar['public_id'], 'observacion': None},
                actor_id=42, actor_user=responsible,
            )
        self.connection.commit.assert_not_called()

    def test_invalid_transition_and_missing_state_do_not_update_or_commit(self):
        current = {**self.incident, 'estado_incidencia_id': 7, 'estado_codigo': 'CERRADA',
                   'es_final': True}
        self.cursor.fetchone.side_effect = [current, {'ok': 1}, self.attending_state]
        with self.assertRaises(StateTransitionError):
            self.repository.change_state(
                self.incident['public_id'],
                {'estado_incidencia_public_id': self.attending_state['public_id'],
                 'observacion': None},
                actor_id=42, actor_user=self.actor,
            )
        self.connection.rollback.assert_called_once()
        self.connection.reset_mock()
        self.cursor.fetchone.side_effect = [current, {'ok': 1}, None]
        with self.assertRaises(StateNotFoundError):
            self.repository.change_state(
                self.incident['public_id'], {'estado_incidencia_public_id': uuid4(),
                                             'observacion': None},
                actor_id=42, actor_user=self.actor,
            )
        self.connection.commit.assert_not_called()

    def test_missing_permission_or_incident_aborts_before_writes(self):
        for sequence, error in [([None], IncidentNotFoundError),
                                ([self.incident, None], PermissionRevokedError)]:
            self.connection.reset_mock()
            self.cursor.fetchone.side_effect = sequence
            with self.assertRaises(error):
                self.repository.take(self.incident['public_id'], actor_id=42, actor_user=self.actor)
            self.assertFalse(any('INSERT INTO public.asignaciones' in call.args[0]
                                 for call in self.cursor.execute.call_args_list))
            self.connection.commit.assert_not_called()
            self.connection.rollback.assert_called_once()

    def test_available_and_assignment_lists_bind_filters_and_pagination(self):
        self.cursor.fetchone.return_value = {'total': 1}
        self.cursor.fetchall.return_value = [incident_row()]
        category = uuid4()
        desde, hasta = date(2026, 1, 1), date(2026, 1, 31)
        query = {'page': 2, 'page_size': 10, 'search': "x' --", 'estado': None,
                 'categoria_public_id': category, 'prioridad_public_id': None,
                 'estado_incidencia_public_id': None, 'ubicacion_public_id': None,
                 'reportado_por_public_id': None,
                 'fecha_desde': desde, 'fecha_hasta': hasta}
        result = self.repository.list_available(query)
        self.assertEqual(result['total'], 1)
        sql, args = self.cursor.execute.call_args.args
        self.assertNotIn("x' --", sql)
        self.assertIn(str(category), args)
        self.assertIn(desde, args)
        self.assertIn(hasta, args)
        self.assertTrue(any('NOT EXISTS' in call.args[0]
                            for call in self.cursor.execute.call_args_list))
        self.assertEqual(args[-2:], (10, 10))

    def test_incident_assignments_hide_other_responsibles_from_non_admin(self):
        self.cursor.fetchone.return_value = {'id': 1, 'responsable_id': 99}
        with self.assertRaises(OperationForbiddenError):
            self.repository.list_incident_assignments(
                uuid4(), viewer_id=42, is_admin=False
            )
        self.assertEqual(self.cursor.execute.call_count, 1)

    def test_unknown_incident_in_status_or_history_is_404(self):
        self.cursor.fetchone.return_value = None
        with self.assertRaises(IncidentNotFoundError):
            self.repository.get_status(uuid4(), viewer_id=1, is_admin=True)
        with self.assertRaises(IncidentNotFoundError):
            self.repository.list_history(uuid4())


if __name__ == '__main__':
    import unittest
    unittest.main()
