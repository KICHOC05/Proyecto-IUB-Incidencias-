"""Edicion y baja logica sin modificar cuentas de la BD activa."""
import asyncio
from uuid import uuid4
from unittest import TestCase
from unittest.mock import patch

from pydantic import ValidationError
import psycopg2

from app.api import rutas_usuarios
from app.models.usuario import UserUpdate
from app.repositories.usuario_repo import UserNotFoundError, RoleNotFoundError
import test_usuarios_permisos as fixtures
from test_cors import request as cors_request


class UpdateModelTests(TestCase):
    def test_partial_data_and_aliases_are_normalized(self):
        value = UserUpdate(nombres=" Ana ", rol_codigos=[" docente ", "DOCENTE"])
        self.assertEqual(value.model_dump(exclude_unset=True), {"nombre": "Ana", "rol_codigos": ["DOCENTE"]})

    def test_empty_null_unsafe_or_invalid_changes_are_rejected(self):
        for value in ({}, {"nombre": None}, {"nombre": "  "}, {"password": "corta"},
                      {"rol_codigos": []}, {"rol_codigos": [" "]},
                      {"rol_codigo": "DOCENTE", "rol_codigos": ["DOCENTE"]},
                      {"estado": False}, {"contrasena_hash": "hash"}, {"id": 1}):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                UserUpdate(**value)


class MutationTransactionTests(TestCase):
    def setUp(self):
        fixtures.RepositoryTransactionTests.setUp(self)
        self.target = uuid4()

    def test_edit_commits_and_leaves_omitted_roles_unchanged(self):
        row = fixtures.user_row(nombre="Nuevo")
        self.cursor.fetchone.side_effect = [{"id": 42}, row]
        result = self.repository.update_user(self.target, changes={"nombre": "Nuevo"})
        self.assertEqual(result["nombre"], "Nuevo")
        self.cursor.executemany.assert_not_called()
        self.connection.commit.assert_called_once()
        self.connection.rollback.assert_not_called()

    def test_roles_are_linked_in_same_transaction(self):
        self.cursor.fetchone.side_effect = [{"id": 42}, fixtures.user_row()]
        self.cursor.fetchall.return_value = [{"id": 3, "codigo": "DOCENTE"}, {"id": 8, "codigo": "RESPONSABLE"}]
        self.repository.update_user(self.target, changes={"rol_codigos": ["DOCENTE", "RESPONSABLE"]})
        self.assertEqual(self.cursor.executemany.call_args.args[1], [(42, 3), (42, 8)])
        self.connection.commit.assert_called_once()

    def test_unknown_or_inactive_role_rolls_back_entire_edit(self):
        self.cursor.fetchone.return_value = {"id": 42}
        self.cursor.fetchall.return_value = []
        with self.assertRaises(RoleNotFoundError):
            self.repository.update_user(self.target, changes={"nombre": "Nuevo", "rol_codigos": ["DOCENTE"]})
        self.cursor.executemany.assert_not_called()
        self.connection.commit.assert_not_called()
        self.connection.rollback.assert_called_once()

    def test_failure_after_role_change_rolls_back(self):
        self.cursor.fetchone.return_value = {"id": 42}
        self.cursor.fetchall.return_value = [{"id": 3, "codigo": "DOCENTE"}]
        self.cursor.executemany.side_effect = psycopg2.IntegrityError()
        with self.assertRaises(psycopg2.IntegrityError):
            self.repository.update_user(self.target, changes={"rol_codigos": ["DOCENTE"]})
        self.connection.commit.assert_not_called()
        self.connection.rollback.assert_called_once()

    def test_unknown_user_is_not_created(self):
        self.cursor.fetchone.return_value = None
        with self.assertRaises(UserNotFoundError):
            self.repository.deactivate_user(self.target)
        self.assertEqual(self.cursor.execute.call_count, 1)
        self.connection.commit.assert_not_called()

    def test_duplicate_email_rolls_back_role_and_account_changes(self):
        class EmailConflict(psycopg2.errors.UniqueViolation):
            @property
            def diag(self):
                return fixtures.SimpleNamespace(constraint_name='uq_usuarios_correo_ci')

        self.cursor.fetchone.return_value = {'id': 42}
        self.cursor.fetchall.return_value = [{'id': 3, 'codigo': 'DOCENTE'}]
        def execute(query, parameters):
            if query.startswith('UPDATE public.usuarios'):
                raise EmailConflict()
        self.cursor.execute.side_effect = execute
        with self.assertRaises(fixtures.UserEmailAlreadyExistsError):
            self.repository.update_user(self.target, changes={'correo': 'duplicado@example.com', 'rol_codigos': ['DOCENTE']})
        self.cursor.executemany.assert_called_once()
        self.connection.rollback.assert_called_once()
        self.connection.commit.assert_not_called()

    def test_deactivation_is_soft_and_can_be_repeated(self):
        for _ in range(2):
            self.cursor.fetchone.side_effect = [{"id": 42}, fixtures.user_row(estado=False)]
            result = self.repository.deactivate_user(self.target)
            self.assertFalse(result["estado"])
        calls = self.cursor.execute.call_args_list
        updates = [call for call in calls if call.args[0].startswith('UPDATE public.usuarios')]
        self.assertEqual([call.args[1] for call in updates], [(False, 42), (False, 42)])
        self.assertFalse(any('DELETE FROM' in call.args[0] for call in calls))
        self.cursor.executemany.assert_not_called()
        self.assertEqual(self.connection.commit.call_count, 2)


class MutationEndpointTests(TestCase):
    def setUp(self):
        fixtures.EndpointTests.setUp(self)
        self.target = uuid4()
        self.path = f"/api/v1/users/{self.target}"

    def request(self, method, **kwargs):
        return asyncio.run(fixtures.http_request(method, self.path, **kwargs))

    def test_edit_requires_edit_permission_and_hashes_password(self):
        with patch.object(rutas_usuarios._USER_REPOSITORY, 'update_user', return_value=self.user) as update:
            code, result = self.request('PATCH', token=self.token, payload={"nombre": "Nuevo", "password": "UnaClave123!", "rol_codigo": "docente"})
        self.assertEqual(code, 200)
        self.permission.assert_called_once_with(user_id=42, module_code='USUARIOS', permission='editar')
        changes = update.call_args.kwargs['changes']
        self.assertEqual(changes['rol_codigos'], ['DOCENTE'])
        self.assertTrue(changes['password_hash'].startswith('$argon2id$'))
        self.assertNotIn('password', changes)
        self.assertNotIn('password_hash', result)

    def test_soft_delete_requires_delete_permission_and_returns_inactive_user(self):
        with patch.object(rutas_usuarios._USER_REPOSITORY, 'deactivate_user', return_value={**self.user, 'estado': False}) as delete:
            code, result = self.request('DELETE', token=self.token)
        self.assertEqual(code, 200)
        self.assertFalse(result['estado'])
        delete.assert_called_once_with(self.target)
        self.permission.assert_called_once_with(user_id=42, module_code='USUARIOS', permission='eliminar')

    def test_denied_permissions_do_not_modify_accounts(self):
        self.permission.return_value = False
        for method, operation in [('PATCH', 'update_user'), ('DELETE', 'deactivate_user')]:
            with self.subTest(method=method), patch.object(rutas_usuarios._USER_REPOSITORY, operation) as mutate:
                code, _ = self.request(method, token=self.token, **({'payload': {'nombre': 'Nuevo'}} if method == 'PATCH' else {}))
                self.assertEqual(code, 403)
                mutate.assert_not_called()

    def test_anonymous_requests_cannot_edit_or_deactivate(self):
        for method in ['PATCH', 'DELETE']:
            code, _ = self.request(method, **({'payload': {'nombre': 'Nuevo'}} if method == 'PATCH' else {}))
            self.assertEqual(code, 401)

    def test_domain_errors_are_translated(self):
        for error, expected in [(UserNotFoundError(), 404), (fixtures.UserEmailAlreadyExistsError(), 409), (RoleNotFoundError(), 422), (psycopg2.OperationalError(), 503)]:
            with self.subTest(error=type(error).__name__), patch.object(rutas_usuarios._USER_REPOSITORY, 'update_user', side_effect=error):
                code, _ = self.request('PATCH', token=self.token, payload={'nombre': 'Nuevo'})
                self.assertEqual(code, expected)

    def test_missing_user_on_deactivation_is_404(self):
        with patch.object(rutas_usuarios._USER_REPOSITORY, 'deactivate_user', side_effect=UserNotFoundError()):
            code, _ = self.request('DELETE', token=self.token)
        self.assertEqual(code, 404)

    def test_invalid_uuid_or_payload_is_422(self):
        self.path = '/api/v1/users/no-es-uuid'
        code, _ = self.request('PATCH', token=self.token, payload={'nombre': 'Nuevo'})
        self.assertEqual(code, 422)
        self.path = f'/api/v1/users/{self.target}'
        for payload in [{}, {'estado': False}, {'nombre': None}]:
            with self.subTest(payload=payload):
                code, _ = self.request('PATCH', token=self.token, payload=payload)
                self.assertEqual(code, 422)

    def test_browser_preflight_accepts_patch_and_delete(self):
        for method in ['PATCH', 'DELETE']:
            code, headers = asyncio.run(cors_request('OPTIONS', self.path, {
                'Origin': 'http://localhost:5173', 'Access-Control-Request-Method': method,
                'Access-Control-Request-Headers': 'authorization,content-type',
            }))
            self.assertEqual(code, 200)
            self.assertIn(method, headers['access-control-allow-methods'])
