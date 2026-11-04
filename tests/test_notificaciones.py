"""Cola y contexto de acceso sin red ni escrituras en las bases activas."""
import asyncio
import json
import os
from unittest import TestCase
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError
from uuid import uuid4
import psycopg2
from app.services import notificaciones as service
from app.api import dependencies
from app.core.security import create_access_token
import test_usuarios_permisos as fixtures
from test_incidencias import payload, record


class NotificationQueueTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {'AUX_NOTIFICATIONS_ENABLED': 'true', 'AUX_API_URL': 'http://127.0.0.1:3000', 'AUX_SERVICE_KEY': 'k' * 48}))

    def test_enqueue_only_uses_reporter_and_current_authorized_admins(self):
        cursor = MagicMock(); admin = uuid4(); cursor.fetchall.return_value = [{'public_id': admin}]
        incident = record(payload())
        service.enqueue_incident(cursor, incident)
        sql, args = cursor.execute.call_args_list[0].args
        self.assertIn("r.codigo = 'ADMINISTRADOR'", sql)
        self.assertIn('mr.puede_leer', sql); self.assertIn('u.estado', sql)
        self.assertEqual(args, (str(incident['reportado_por_public_id']),))
        event = json.loads(cursor.execute.call_args.args[1][1])
        self.assertEqual(event['destinatarios'], [{'usuario_public_id': str(incident['reportado_por_public_id']), 'tipo': 'PERSONAL'}, {'usuario_public_id': str(admin), 'tipo': 'ADMINISTRADOR'}])
        self.assertNotIn('descripcion', event); self.assertNotIn('correo', event)
        self.assertIn('ON CONFLICT', cursor.execute.call_args.args[0])

    def test_disabled_integration_never_changes_incident_transaction(self):
        cursor = MagicMock()
        with patch.dict(os.environ, {'AUX_NOTIFICATIONS_ENABLED': 'false'}):
            service.enqueue_incident(cursor, record(payload()))
        cursor.execute.assert_not_called()

    def test_delivery_uses_private_key_and_disables_redirects(self):
        opener = MagicMock(); opener.open.return_value.__enter__.return_value.status = 200
        with patch.object(service, 'build_opener', return_value=opener) as build:
            self.assertIsNone(service.deliver({'evento': 'prueba'}))
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_header('X-aux-service-key'), 'k' * 48)
        self.assertIsNone(request.get_header('Authorization'))
        self.assertEqual(opener.open.call_args.kwargs['timeout'], 5)
        self.assertIsInstance(build.call_args.args[0], service.NoRedirect)
        self.assertIsNone(service.NoRedirect().redirect_request(None, None, 302, '', {}, 'http://untrusted.example'))

    def test_delivery_errors_are_codes_and_never_contain_credentials(self):
        for error, expected in [(HTTPError('http://internal', 503, '', {}, None), 'AUX_HTTP_503'), (URLError('secret'), 'AUX_NO_DISPONIBLE'), (TimeoutError('secret'), 'AUX_NO_DISPONIBLE')]:
            opener = MagicMock(); opener.open.side_effect = error
            with patch.object(service, 'build_opener', return_value=opener):
                self.assertEqual(service.deliver({}), expected)
        with patch.dict(os.environ, {'AUX_SERVICE_KEY': ''}), patch.object(service, 'build_opener') as build:
            self.assertEqual(service.deliver({}), 'CONFIGURACION_INCOMPLETA'); build.assert_not_called()

    def test_worker_marks_delivered_or_reschedules_without_changing_payload(self):
        for failure in [None, 'AUX_HTTP_503']:
            connection = MagicMock(); cursor = connection.cursor.return_value.__enter__.return_value
            event = {'evento_public_id': str(uuid4())}
            cursor.fetchall.return_value = [{'incidencia_public_id': uuid4(), 'payload': event, 'intentos': 5}]
            with patch('app.core.database.get_connection', return_value=connection), patch.object(service, 'deliver', return_value=failure) as send:
                self.assertEqual(service.dispatch_batch(), 1)
            send.assert_called_once_with(event)
            self.assertIn('FOR UPDATE SKIP LOCKED', cursor.execute.call_args_list[0].args[0])
            update = cursor.execute.call_args
            if failure:
                self.assertIn('disponible_desde', update.args[0]); self.assertEqual(update.args[1][:2], (failure, 64))
            else:
                self.assertIn('entregado_en = clock_timestamp()', update.args[0])
            connection.commit.assert_called_once()

    def test_lost_queue_commit_rolls_back_for_idempotent_redelivery(self):
        connection = MagicMock(); cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchall.return_value = [{'incidencia_public_id': uuid4(), 'payload': {}, 'intentos': 0}]
        connection.commit.side_effect = psycopg2.OperationalError()
        with patch('app.core.database.get_connection', return_value=connection), patch.object(service, 'deliver', return_value=None):
            with self.assertRaises(psycopg2.OperationalError): service.dispatch_batch()
        connection.rollback.assert_called_once()


class NotificationContextTests(TestCase):
    def setUp(self):
        self.user = fixtures.public_user(usuario_id=42, roles=[{'codigo': 'ESTUDIANTE'}])
        self.token = create_access_token(self.user['public_id'])
        self.context = self.enterContext(patch.object(dependencies._USER_REPOSITORY, 'get_authenticated_context', return_value=self.user))
        self.permission = self.enterContext(patch.object(dependencies._USER_REPOSITORY, 'has_permission', return_value=True))

    def get(self, token=True):
        return asyncio.run(fixtures.http_request('GET', '/api/v1/auth/contexto-notificaciones', token=self.token if token else None))

    def test_minimal_context_and_admin_permission_are_current(self):
        code, response = self.get(); self.assertEqual(code, 200)
        self.assertEqual(set(response), {'public_id', 'puede_ver_incidencias'})
        self.assertFalse(response['puede_ver_incidencias']); self.permission.assert_not_called()
        self.user['roles'] = [{'codigo': 'ADMINISTRADOR'}]
        self.assertTrue(self.get()[1]['puede_ver_incidencias'])
        self.permission.return_value = False
        self.assertFalse(self.get()[1]['puede_ver_incidencias'])

    def test_revoked_accounts_missing_tokens_and_db_failure_are_rejected(self):
        self.assertEqual(self.get(False)[0], 401)
        self.context.return_value = None; self.assertEqual(self.get()[0], 401)
        self.context.return_value = self.user; self.user['roles'] = [{'codigo': 'ADMINISTRADOR'}]
        self.permission.side_effect = psycopg2.OperationalError('secret')
        code, response = self.get(); self.assertEqual(code, 503); self.assertNotIn('secret', str(response))
