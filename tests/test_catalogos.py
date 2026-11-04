"""CRUD de edificios, ubicaciones y QR con BD simulada y control de administrador."""
import asyncio
from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import uuid4
import psycopg2
from pydantic import ValidationError
from app.api import dependencies, rutas_edificios, rutas_ubicaciones, rutas_qr_ubicacion
from app.models.edificio import EdificioCreate, EdificioUpdate
from app.models.ubicacion import UbicacionCreate
from app.models.qr_ubicacion import QrUbicacionCreate, QrUbicacionUpdate
from app.repositories.catalogo_repo import CatalogNotFoundError, CatalogReferenceError
from app.repositories.edificio_repo import EdificioRepository
from app.repositories.ubicacion_repo import UbicacionRepository
from app.repositories.qr_ubicacion_repo import QrUbicacionRepository
from app.core.security import create_access_token
import test_usuarios_permisos as fixtures


def row(kind):
    value = dict(public_id=uuid4(), estado=True, creado=datetime.now(timezone.utc), actualizado=datetime.now(timezone.utc))
    if kind != 'qr':
        value.update(codigo='A', nombre='Principal')
    if kind == 'ubicacion':
        value.update(edificio_public_id=uuid4(), edificio_nombre='Edificio A', piso='1', tipo='Aula')
    if kind == 'qr':
        value.update(ubicacion_public_id=uuid4(), ubicacion_nombre='Aula A', creado_por_public_id=uuid4(), etiqueta='QR aula', vence_en=None, vigente=True)
    return value


CASES = [
    ('/api/v1/edificios', rutas_edificios, 'edificio', {'codigo': 'A', 'nombre': 'Principal'}),
    ('/api/v1/ubicaciones', rutas_ubicaciones, 'ubicacion', {'edificio_public_id': str(uuid4()), 'codigo': 'A', 'nombre': 'Aula', 'piso': '1', 'tipo': 'Aula'}),
    ('/api/v1/qr-ubicacion', rutas_qr_ubicacion, 'qr', {'ubicacion_public_id': str(uuid4()), 'etiqueta': 'QR aula'}),
]


class CatalogModelTests(TestCase):
    def test_normalizes_codes_and_rejects_blank_and_unknown_fields(self):
        self.assertEqual(EdificioCreate(codigo=' a ', nombre=' Principal ').model_dump(), {'codigo': 'A', 'nombre': 'Principal'})
        for data in ({}, {'nombre': None}, {'codigo': ' '}, {'codigo': 'X' * 31}, {'id': 1}):
            with self.subTest(data=data), self.assertRaises(ValidationError):
                EdificioUpdate(**data)

    def test_parent_uses_public_uuid(self):
        with self.assertRaises(ValidationError):
            UbicacionCreate(edificio_public_id='1', codigo='A', nombre='Aula', piso='1', tipo='Aula')

    def test_qr_expiry_must_be_future_and_timezone_aware(self):
        for value in (datetime.now(timezone.utc) - timedelta(days=1), '2035-01-01T12:00:00'):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                QrUbicacionCreate(ubicacion_public_id=uuid4(), etiqueta='Aula', vence_en=value)
        self.assertEqual(QrUbicacionUpdate(vence_en=None).model_dump(exclude_unset=True), {'vence_en': None})
        with self.assertRaises(ValidationError):
            QrUbicacionCreate(ubicacion_public_id=uuid4(), etiqueta='Aula', creado_por_id=1)


class CatalogEndpointTests(TestCase):
    def setUp(self):
        self.user = fixtures.public_user(usuario_id=42, roles=[{'codigo': 'ADMINISTRADOR', 'nombre': 'Administrador'}])
        self.token = create_access_token(self.user['public_id'])
        context = patch.object(dependencies._USER_REPOSITORY, 'get_authenticated_context', return_value=self.user)
        permission = patch.object(dependencies._USER_REPOSITORY, 'has_permission', return_value=True)
        context.start()
        self.permission = permission.start()
        self.addCleanup(context.stop)
        self.addCleanup(permission.stop)

    def request(self, method, path, **kwargs):
        return asyncio.run(fixtures.http_request(method, path, **kwargs))

    def test_admin_crud_all_resources_and_correct_permissions(self):
        for path, module, kind, body in CASES:
            value = row(kind)
            for method, suffix, operation, payload, permission, expected in [
                ('GET', '', 'list', None, 'leer', 200),
                ('GET', '/' + str(value['public_id']), 'get', None, 'leer', 200),
                ('POST', '', 'create', body, 'crear', 201),
                ('PATCH', '/' + str(value['public_id']), 'update', {'estado': False}, 'editar', 200),
                ('DELETE', '/' + str(value['public_id']), 'deactivate', None, 'eliminar', 200),
            ]:
                result = {'items': [value], 'total': 1, 'page': 1, 'page_size': 20} if operation == 'list' else value
                with self.subTest(kind=kind, method=method, operation=operation), patch.object(module._REPOSITORY, operation, return_value=result) as mock:
                    code, response = self.request(method, path + suffix, token=self.token, **({'payload': payload} if payload is not None else {}))
                    self.assertEqual(code, expected)
                    self.permission.assert_called_with(user_id=42, module_code='UBICACIONES_QR', permission=permission)
                    self.assertNotIn('id', response)
                    if operation == 'create' and kind == 'qr':
                        self.assertEqual(mock.call_args.kwargs['actor_id'], 42)

    def test_other_roles_cannot_access_any_operation_even_with_module_permission(self):
        self.user['roles'] = [{'codigo': 'ESTUDIANTE', 'nombre': 'Estudiante'}]
        for path, module, kind, body in CASES:
            for method, suffix, payload in [('GET', '', None), ('GET', '/' + str(uuid4()), None), ('POST', '', body), ('PATCH', '/' + str(uuid4()), {'estado': False}), ('DELETE', '/' + str(uuid4()), None)]:
                with self.subTest(path=path, method=method):
                    code, _ = self.request(method, path + suffix, token=self.token, **({'payload': payload} if payload is not None else {}))
                    self.assertEqual(code, 403)
        self.permission.assert_not_called()

    def test_no_session_and_admin_without_permission_are_rejected(self):
        for path, _, _, _ in CASES:
            self.assertEqual(self.request('GET', path)[0], 401)
            self.permission.return_value = False
            self.assertEqual(self.request('GET', path, token=self.token)[0], 403)

    def test_errors_do_not_leak_database_details(self):
        for error, status in [(CatalogNotFoundError(), 404), (CatalogReferenceError('Padre inactivo'), 422), (psycopg2.errors.UniqueViolation(), 409), (psycopg2.errors.ForeignKeyViolation(), 409), (psycopg2.errors.CheckViolation(), 422), (psycopg2.OperationalError('secret-uri'), 503)]:
            with self.subTest(error=type(error).__name__), patch.object(rutas_edificios._REPOSITORY, 'get', side_effect=error):
                code, result = self.request('GET', '/api/v1/edificios/' + str(uuid4()), token=self.token)
                self.assertEqual(code, status)
                self.assertNotIn('secret-uri', str(result))


class CatalogTransactionTests(TestCase):
    def setUp(self):
        self.connection = MagicMock()
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        factory = patch('app.core.database.get_connection', return_value=self.connection)
        factory.start()
        self.addCleanup(factory.stop)

    def test_create_location_resolves_uuid_before_insert_and_commits(self):
        self.cursor.fetchone.side_effect = [{'id': 7}, {'id': 8}, row('ubicacion')]
        UbicacionRepository().create({'edificio_public_id': uuid4(), 'codigo': 'A', 'nombre': 'Aula', 'piso': '1', 'tipo': 'Aula'})
        insert = next(call for call in self.cursor.execute.call_args_list if call.args[0].startswith('INSERT'))
        self.assertIn(7, insert.args[1])
        self.connection.commit.assert_called_once()

    def test_invalid_parent_aborts_without_inserting(self):
        self.cursor.fetchone.return_value = None
        with self.assertRaises(CatalogReferenceError):
            UbicacionRepository().create({'edificio_public_id': uuid4(), 'codigo': 'A', 'nombre': 'Aula', 'piso': '1', 'tipo': 'Aula'})
        self.assertEqual(self.cursor.execute.call_count, 1)
        self.connection.commit.assert_not_called()
        self.connection.rollback.assert_called_once()

    def test_qr_creator_is_inserted_from_actor(self):
        self.cursor.fetchone.side_effect = [{'id': 8}, {'id': 9}, row('qr')]
        QrUbicacionRepository().create({'ubicacion_public_id': uuid4(), 'etiqueta': 'QR'}, actor_id=42)
        insert = next(call for call in self.cursor.execute.call_args_list if call.args[0].startswith('INSERT'))
        self.assertIn('creado_por_id', insert.args[0])
        self.assertEqual(insert.args[1][-1], 42)

    def test_soft_delete_does_not_require_active_parent_or_remove_rows(self):
        self.cursor.fetchone.side_effect = [{'id': 8, 'estado': True, 'edificio_id': 7}, row('ubicacion')]
        UbicacionRepository().deactivate(uuid4())
        calls = self.cursor.execute.call_args_list
        self.assertEqual(len(calls), 3)
        self.assertFalse(any('DELETE FROM' in call.args[0] for call in calls))
        self.assertEqual(calls[1].args[1], (False, 8))

    def test_reactivation_requires_active_ancestors(self):
        self.cursor.fetchone.side_effect = [{'id': 8, 'estado': False, 'edificio_id': 7}, None]
        with self.assertRaises(CatalogReferenceError):
            UbicacionRepository().update(uuid4(), {'estado': True})
        self.connection.rollback.assert_called_once()
        self.connection.commit.assert_not_called()

    def test_editing_metadata_does_not_reassign_or_reactivate_parents(self):
        self.cursor.fetchone.side_effect = [{'id': 8, 'estado': True, 'edificio_id': 7}, row('ubicacion')]
        UbicacionRepository().update(uuid4(), {'nombre': 'Otro nombre'})
        self.assertEqual(self.cursor.execute.call_count, 3)
        self.connection.commit.assert_called_once()

    def test_conflicting_qr_move_rolls_back(self):
        self.cursor.fetchone.side_effect = [{'id': 9, 'estado': True, 'ubicacion_id': 8}, {'id': 10}]
        def execute(sql, args):
            if sql.startswith('UPDATE'):
                raise psycopg2.errors.ForeignKeyViolation()
        self.cursor.execute.side_effect = execute
        with self.assertRaises(psycopg2.errors.ForeignKeyViolation):
            QrUbicacionRepository().update(uuid4(), {'ubicacion_public_id': uuid4()})
        self.connection.rollback.assert_called_once()
        self.connection.commit.assert_not_called()

    def test_unknown_record_is_not_created_by_update(self):
        self.cursor.fetchone.return_value = None
        with self.assertRaises(CatalogNotFoundError):
            EdificioRepository().update(uuid4(), {'nombre': 'Otro'})
        self.assertEqual(self.cursor.execute.call_count, 1)

    def test_list_paginates_and_binds_search_and_parent_filter(self):
        parent = uuid4()
        self.cursor.fetchone.return_value = {'total': 0}
        self.cursor.fetchall.return_value = []
        result = UbicacionRepository().list(page=2, page_size=10, search="a'", estado=False, edificio_public_id=parent)
        self.assertEqual(result['total'], 0)
        params = self.cursor.execute.call_args.args[1]
        self.assertEqual(params[-4:], (False, str(parent), 10, 10))
