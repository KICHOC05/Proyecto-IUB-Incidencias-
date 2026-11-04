"""Registro y consultas con BD simulada: no crea incidencias en Neon."""
import asyncio
from datetime import date, datetime, timezone
from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import uuid4
import psycopg2
from pydantic import ValidationError
from app.api import dependencies, rutas_incidencias
from app.core.security import create_access_token
from app.models.incidencia import IncidenciaCreate
from app.repositories.incidencia_repo import IncidenciaRepository, InitialStateError, IncidentRequestConflict, IncidentPermissionError
from app.repositories.catalogo_repo import CatalogNotFoundError, CatalogReferenceError
from app.repositories.qr_ubicacion_repo import QrUnavailableError
import test_usuarios_permisos as fixtures


def payload():
    return dict(solicitud_id=uuid4(), qr_public_id=uuid4(), categoria_public_id=uuid4(), prioridad_public_id=uuid4(),
                titulo='Luminaria averiada', descripcion='No enciende la luz del laboratorio.')


def record(data):
    return dict(public_id=data['solicitud_id'], folio='IUB-REPORTE-DE-PRUEBA', titulo=data['titulo'], descripcion=data['descripcion'],
                reportado_por_public_id=uuid4(), reportado_por_nombre='Ana IUB', reportado_por_correo='ana@example.com',
                ubicacion_public_id=uuid4(), ubicacion_codigo='LAB-201', ubicacion_nombre='Laboratorio', edificio_public_id=uuid4(),
                edificio_nombre='Edificio A', categoria_public_id=data['categoria_public_id'], categoria_nombre='Electricidad',
                prioridad_public_id=data['prioridad_public_id'], prioridad_nombre='Alta', prioridad_nivel=1,
                estado_incidencia_public_id=uuid4(), estado_incidencia_codigo='ABIERTA', estado_incidencia_nombre='Abierta',
                es_final=False, estado=True, creado=datetime.now(timezone.utc), actualizado=datetime.now(timezone.utc),
                qr_public_id=data['qr_public_id'], piso='2', tipo='Laboratorio', resuelta_en=None)


def options():
    return dict(categorias=[dict(public_id=uuid4(), codigo='ELEC', nombre='Electricidad', descripcion=None)],
                prioridades=[dict(public_id=uuid4(), codigo='ALTA', nombre='Alta', nivel=1)],
                estado_inicial=dict(public_id=uuid4(), codigo='ABIERTA', nombre='Abierta'))


class IncidentModelTests(TestCase):
    def test_report_fields_are_normalized_and_server_fields_cannot_be_spoofed(self):
        data = payload()
        self.assertEqual(IncidenciaCreate(**{**data, 'titulo': ' Luz '}).titulo, 'Luz')
        for change in [{'reportado_por_id': 1}, {'estado_incidencia_id': 1}, {'estado': False}, {'folio': 'x'},
                       {'ubicacion_public_id': str(uuid4())}, {'resuelta_en': '2030-01-01'}, {'duplicada_de_id': 1},
                       {'titulo': ' '}, {'titulo': 'T' * 161}, {'descripcion': '  '}, {'solicitud_id': '1'}, {'qr_public_id': None}]:
            with self.subTest(change=change), self.assertRaises(ValidationError):
                IncidenciaCreate(**{**data, **change})


class IncidentEndpointTests(TestCase):
    def setUp(self):
        self.user = fixtures.public_user(usuario_id=42, roles=[{'codigo': 'ESTUDIANTE'}])
        self.token = create_access_token(self.user['public_id'])
        self.context = self.enterContext(patch.object(dependencies._USER_REPOSITORY, 'get_authenticated_context', return_value=self.user))
        self.permission = self.enterContext(patch.object(dependencies._USER_REPOSITORY, 'has_permission', return_value=True))

    def request(self, method, path='', **kwargs):
        kwargs.setdefault('token', self.token)
        if 'payload' in kwargs:
            kwargs['payload'] = {key: str(value) if hasattr(value, 'hex') else value for key, value in kwargs['payload'].items()}
        return asyncio.run(fixtures.http_request(method, '/api/v1/incidencias' + path, **kwargs))

    def test_student_teacher_and_admin_create_from_session_and_can_read_limited_options(self):
        for role in ['ESTUDIANTE', 'DOCENTE', 'ADMINISTRADOR']:
            self.user['roles'] = [{'codigo': role}]
            data = payload(); value = record(data)
            for created in [True, False]:
                with patch.object(rutas_incidencias._REPOSITORY, 'create', return_value=({**value, 'id': 1}, created)) as create:
                    code, response = self.request('POST', payload=data)
                    self.assertEqual(code, 201 if created else 200, response)
                    self.assertEqual(create.call_args.kwargs, {'actor_id': 42})
                    self.assertNotIn('id', response)
                    self.assertEqual(response['public_id'], str(data['solicitud_id']))
                    self.permission.assert_called_with(user_id=42, module_code='INCIDENCIAS', permission='crear')
            with patch.object(rutas_incidencias._REPOSITORY, 'options', return_value=options()):
                code, response = self.request('GET', '/opciones')
                self.assertEqual(code, 200)
                self.assertEqual(set(response), {'categorias', 'prioridades', 'estado_inicial'})
                self.assertNotIn('id', response['estado_inicial'])

    def test_other_roles_anonymous_and_revoked_permissions_do_not_access_repository(self):
        for role, token, permission, expected in [('RESPONSABLE', self.token, True, 403), ('OTRO', self.token, True, 403),
                                                   ('ESTUDIANTE', None, True, 401), ('DOCENTE', self.token, False, 403)]:
            self.user['roles'] = [{'codigo': role}]; self.permission.return_value = permission
            with patch.object(rutas_incidencias._REPOSITORY, 'create') as create, patch.object(rutas_incidencias._REPOSITORY, 'options') as get_options:
                self.assertEqual(self.request('POST', payload=payload(), token=token)[0], expected)
                self.assertEqual(self.request('GET', '/opciones', token=token)[0], expected)
                create.assert_not_called(); get_options.assert_not_called()

    def test_only_admin_can_list_and_view_details_even_when_student_has_module_read(self):
        data = payload(); value = record(data)
        for role in ['ESTUDIANTE', 'DOCENTE', 'RESPONSABLE']:
            self.user['roles'] = [{'codigo': role}]
            with patch.object(rutas_incidencias._REPOSITORY, 'list') as listing, patch.object(rutas_incidencias._REPOSITORY, 'get') as detail:
                self.assertEqual(self.request('GET')[0], 403)
                self.assertEqual(self.request('GET', '/' + str(data['solicitud_id']))[0], 403)
                listing.assert_not_called(); detail.assert_not_called()
        self.user['roles'] = [{'codigo': 'ADMINISTRADOR'}]
        with patch.object(rutas_incidencias._REPOSITORY, 'list', return_value={'items': [value], 'total': 1, 'page': 1, 'page_size': 20}):
            code, response = self.request('GET'); self.assertEqual(code, 200)
            self.assertNotIn('descripcion', response['items'][0])
            self.permission.assert_called_with(user_id=42, module_code='INCIDENCIAS', permission='leer')
        with patch.object(rutas_incidencias._REPOSITORY, 'get', return_value=value):
            code, response = self.request('GET', '/' + str(data['solicitud_id']))
            self.assertEqual(code, 200); self.assertEqual(response['descripcion'], data['descripcion'])
        self.permission.return_value = False
        self.assertEqual(self.request('GET')[0], 403)

    def test_invalid_payload_never_creates_and_filters_are_passed_as_typed_data(self):
        with patch.object(rutas_incidencias._REPOSITORY, 'create') as create:
            self.assertEqual(self.request('POST', payload={**payload(), 'reportado_por_id': 99})[0], 422)
            create.assert_not_called()
        self.user['roles'] = [{'codigo': 'ADMINISTRADOR'}]
        with patch.object(rutas_incidencias._REPOSITORY, 'list', return_value={'items': [], 'total': 0, 'page': 2, 'page_size': 10}) as listing:
            category = uuid4()
            code, _ = self.request('GET', query={'page': 2, 'page_size': 10, 'categoria_public_id': str(category), 'fecha_desde': '2026-01-01', 'fecha_hasta': '2026-01-02', 'estado': 'false'})
            self.assertEqual(code, 200)
            self.assertEqual(listing.call_args.kwargs['categoria_public_id'], category)
            self.assertEqual(listing.call_args.kwargs['fecha_desde'], date(2026, 1, 1))
            self.assertFalse(listing.call_args.kwargs['estado'])
            listing.reset_mock()
            self.assertEqual(self.request('GET', query={'fecha_desde': '2026-02-01', 'fecha_hasta': '2026-01-01'})[0], 422)
            self.assertEqual(self.request('GET', query={'page_size': 101})[0], 422)
            listing.assert_not_called()

    def test_errors_distinguish_expiry_unavailable_catalogs_idempotency_and_database(self):
        for error, expected in [(CatalogNotFoundError(), 404), (CatalogReferenceError('Categoria inactiva'), 422),
                                (QrUnavailableError(), 410), (InitialStateError('Configura ABIERTA'), 503),
                                (IncidentPermissionError(), 403), (IncidentRequestConflict(), 409),
                                (psycopg2.OperationalError('secret'), 503)]:
            with patch.object(rutas_incidencias._REPOSITORY, 'create', side_effect=error):
                code, response = self.request('POST', payload=payload())
                self.assertEqual(code, expected); self.assertNotIn('secret', str(response))
        self.context.return_value = None
        self.assertEqual(self.request('POST', payload=payload())[0], 401)


class IncidentTransactionTests(TestCase):
    def setUp(self):
        self.enqueue = self.enterContext(patch('app.repositories.incidencia_repo.enqueue_incident'))
        self.connection = MagicMock()
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        self.enterContext(patch('app.core.database.get_connection', return_value=self.connection))
        self.data = payload(); self.value = {**record(self.data), '_actor_id': 42}
        self.qr = {'id': 11, 'ubicacion_id': 12, 'vence_en': None, 'vigente': True}
        self.initial = {'id': 15, 'public_id': uuid4(), 'codigo': 'ABIERTA', 'nombre': 'Abierta'}

    def successful_sequence(self, *, inserted=True):
        return [{'id': 42}, {'id': 8}, None, self.qr, {'id': 13}, {'id': 14}, self.initial,
                {'id': 16} if inserted else None, self.value]

    def test_insert_derives_actor_location_state_folio_and_commits_once(self):
        self.cursor.fetchone.side_effect = self.successful_sequence()
        result, created = IncidenciaRepository().create(self.data, actor_id=42)
        self.assertTrue(created); self.assertNotIn('_actor_id', result)
        insert = next(call for call in self.cursor.execute.call_args_list if call.args[0].startswith('INSERT'))
        args = insert.args[1]
        self.assertEqual(args[0], str(self.data['solicitud_id']))
        self.assertEqual(len(args[1]), 30); self.assertTrue(args[1].startswith('IUB-'))
        self.assertEqual(args[2:8], (42, 12, 11, 13, 14, 15))
        self.assertIn('ON CONFLICT (public_id) DO NOTHING', insert.args[0])
        self.assertIn('clock_timestamp()', insert.args[0])
        self.connection.commit.assert_called_once(); self.connection.rollback.assert_not_called()
        self.connection.close.assert_called_once()
        self.enqueue.assert_called_once_with(self.cursor, result)

    def test_outbox_is_atomic_and_no_http_is_called_in_registration(self):
        self.cursor.fetchone.side_effect = self.successful_sequence()
        self.enqueue.side_effect = lambda *args: self.connection.commit.assert_not_called()
        with patch('app.services.notificaciones.deliver') as deliver:
            IncidenciaRepository().create(self.data, actor_id=42)
        deliver.assert_not_called(); self.connection.commit.assert_called_once()
        self.connection.reset_mock(); self.cursor.fetchone.side_effect = self.successful_sequence()
        self.enqueue.side_effect = psycopg2.OperationalError()
        with self.assertRaises(psycopg2.OperationalError): IncidenciaRepository().create(self.data, actor_id=42)
        self.connection.rollback.assert_called_once(); self.connection.commit.assert_not_called()

    def test_replay_returns_existing_before_checking_expired_qr_or_changed_catalogs(self):
        self.cursor.fetchone.side_effect = [{'id': 42}, {'id': 8}, self.value]
        result, created = IncidenciaRepository().create(self.data, actor_id=42)
        self.assertFalse(created); self.assertEqual(result['folio'], self.value['folio'])
        self.assertEqual(self.cursor.execute.call_count, 3)
        self.connection.commit.assert_not_called()
        self.enqueue.assert_not_called()

    def test_concurrent_duplicate_uses_peer_record_without_a_second_commit(self):
        self.cursor.fetchone.side_effect = self.successful_sequence(inserted=False)
        result, created = IncidenciaRepository().create(self.data, actor_id=42)
        self.assertFalse(created); self.assertEqual(result['public_id'], self.data['solicitud_id'])
        self.connection.commit.assert_not_called()

    def test_reusing_request_with_other_actor_or_payload_is_rejected_without_leak(self):
        for changed in [{'titulo': 'Otro'}, {'categoria_public_id': uuid4()}, {'prioridad_public_id': uuid4()}, {'qr_public_id': uuid4()}, {'descripcion': 'Otro'}]:
            self.connection.reset_mock()
            self.cursor.fetchone.side_effect = [{'id': 42}, {'id': 8}, self.value]
            with self.assertRaises(IncidentRequestConflict):
                IncidenciaRepository().create({**self.data, **changed}, actor_id=42)
            self.connection.rollback.assert_called_once(); self.connection.commit.assert_not_called()
        self.cursor.fetchone.side_effect = [{'id': 43}, {'id': 8}, self.value]
        with self.assertRaises(IncidentRequestConflict):
            IncidenciaRepository().create(self.data, actor_id=43)

    def test_inactive_account_or_revoked_grant_is_checked_inside_transaction(self):
        for sequence in [[None], [{'id': 42}, None]]:
            self.connection.reset_mock(); self.cursor.fetchone.side_effect = sequence
            with self.assertRaises(IncidentPermissionError):
                IncidenciaRepository().create(self.data, actor_id=42)
            self.assertFalse(any(call.args[0].startswith('INSERT') for call in self.cursor.execute.call_args_list))
            self.connection.rollback.assert_called_once()

    def test_missing_or_inactive_qr_and_catalogs_and_initial_state_roll_back(self):
        prefix = [{'id': 42}, {'id': 8}, None]
        for tail, error in [([None], CatalogNotFoundError), ([{**self.qr, 'vigente': False}], QrUnavailableError),
                            ([self.qr, None], CatalogReferenceError), ([self.qr, {'id': 13}, None], CatalogReferenceError),
                            ([self.qr, {'id': 13}, {'id': 14}, None], InitialStateError)]:
            self.connection.reset_mock(); self.cursor.fetchone.side_effect = prefix + tail
            with self.assertRaises(error):
                IncidenciaRepository().create(self.data, actor_id=42)
            self.connection.commit.assert_not_called(); self.connection.rollback.assert_called_once()
            self.assertFalse(any(call.args[0].startswith('INSERT') for call in self.cursor.execute.call_args_list))

    def test_qr_expiring_at_insert_rolls_back_and_database_failure_never_commits(self):
        self.cursor.fetchone.side_effect = self.successful_sequence()[:-2] + [None, None]
        with self.assertRaises(QrUnavailableError):
            IncidenciaRepository().create(self.data, actor_id=42)
        self.connection.commit.assert_not_called(); self.connection.rollback.assert_called_once()
        self.connection.reset_mock(); self.cursor.fetchone.side_effect = self.successful_sequence()
        def execute(sql, args):
            if sql.startswith('INSERT'):
                raise psycopg2.OperationalError()
        self.cursor.execute.side_effect = execute
        with self.assertRaises(psycopg2.OperationalError):
            IncidenciaRepository().create(self.data, actor_id=42)
        self.connection.commit.assert_not_called(); self.connection.rollback.assert_called_once()

    def test_reference_and_authorization_rows_are_locked_for_the_write(self):
        self.cursor.fetchone.side_effect = self.successful_sequence()
        IncidenciaRepository().create(self.data, actor_id=42)
        calls = self.cursor.execute.call_args_list
        for index in [0, 1, 3, 4, 5, 6]:
            self.assertIn('FOR SHARE', calls[index].args[0])
        self.assertIn('es_final = FALSE', calls[6].args[0])

    def test_lost_commit_response_can_be_replayed_with_the_same_request(self):
        self.cursor.fetchone.side_effect = self.successful_sequence()
        self.connection.commit.side_effect = psycopg2.OperationalError('connection lost at commit')
        with self.assertRaises(psycopg2.OperationalError):
            IncidenciaRepository().create(self.data, actor_id=42)
        self.connection.rollback.assert_called_once(); self.connection.close.assert_called_once()
        self.connection.reset_mock(); self.connection.commit.side_effect = None
        self.cursor.fetchone.side_effect = [{'id': 42}, {'id': 8}, self.value]
        result, created = IncidenciaRepository().create(self.data, actor_id=42)
        self.assertFalse(created); self.assertEqual(result['public_id'], self.data['solicitud_id'])
        self.assertFalse(any(call.args[0].startswith('INSERT') for call in self.cursor.execute.call_args_list))
        self.connection.commit.assert_not_called()

    def test_options_only_returns_active_catalogs_and_configured_initial_state(self):
        self.cursor.fetchone.return_value = self.initial
        self.cursor.fetchall.side_effect = [[{'public_id': uuid4(), 'codigo': 'A', 'nombre': 'A', 'descripcion': None}],
                                           [{'public_id': uuid4(), 'codigo': 'B', 'nombre': 'B', 'nivel': 1}]]
        result = IncidenciaRepository().options()
        self.assertNotIn('id', result['estado_inicial'])
        for call in self.cursor.execute.call_args_list[1:]:
            self.assertIn('estado = TRUE', call.args[0])
        self.connection.commit.assert_not_called()

    def test_admin_search_filters_dates_and_pagination_are_bound_and_include_history(self):
        self.cursor.fetchone.return_value = {'total': 1}; self.cursor.fetchall.return_value = [record(self.data)]
        category = uuid4()
        result = IncidenciaRepository().list(page=2, page_size=10, search="x' --", estado=False, categoria_public_id=category,
                                            fecha_desde=date(2026, 1, 1), fecha_hasta=date(2026, 1, 2))
        self.assertEqual(result['total'], 1)
        sql, args = self.cursor.execute.call_args.args
        self.assertNotIn("x' --", sql); self.assertIn(str(category), args); self.assertIn(False, args)
        self.assertIn("America/Bogota", sql); self.assertNotIn('estado = TRUE', sql)
        self.assertEqual(args[-2:], (10, 10))

    def test_missing_admin_detail_is_not_fabricated(self):
        self.cursor.fetchone.return_value = None
        with self.assertRaises(CatalogNotFoundError):
            IncidenciaRepository().get(uuid4())
