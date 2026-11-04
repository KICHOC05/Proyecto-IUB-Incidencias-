"""Contratos y transacciones del script 01, sin acceder a la BD activa."""
import asyncio
from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid4

import psycopg2
from pydantic import ValidationError
from app.api import dependencies, rutas_roles, rutas_modulos, rutas_usuario_rol, rutas_moduloxrol
from app.core.security import create_access_token
from app.models.rol import RolCreate, RolUpdate
from app.models.modulo import ModuloCreate, ModuloUpdate
from app.models.usuario_rol import UsuarioRolCreate, UsuarioRolUpdate
from app.models.moduloxrol import ModuloXRolCreate, ModuloXRolUpdate
from app.repositories.catalogo_repo import CatalogNotFoundError, CatalogReferenceError
from app.repositories.rol_repo import RolRepository
from app.repositories.modulo_repo import ModuloRepository
from app.repositories.usuario_rol_repo import UsuarioRolRepository
from app.repositories.moduloxrol_repo import ModuloXRolRepository
import test_usuarios_permisos as fixtures


CASES = [
    ('roles', rutas_roles, RolRepository, RolCreate, RolUpdate, {'codigo': 'TECNICO', 'nombre': 'Tecnico'}),
    ('modulos', rutas_modulos, ModuloRepository, ModuloCreate, ModuloUpdate, {'codigo': 'SOPORTE', 'nombre': 'Soporte'}),
    ('usuarios-rol', rutas_usuario_rol, UsuarioRolRepository, UsuarioRolCreate, UsuarioRolUpdate,
     {'usuario_public_id': str(uuid4()), 'rol_public_id': str(uuid4())}),
    ('moduloxrol', rutas_moduloxrol, ModuloXRolRepository, ModuloXRolCreate, ModuloXRolUpdate,
     {'rol_public_id': str(uuid4()), 'modulo_public_id': str(uuid4()), 'puede_leer': True}),
]


def row(kind):
    result = dict(public_id=uuid4(), estado=True, creado=datetime.now(timezone.utc), actualizado=datetime.now(timezone.utc))
    if kind in ('roles', 'modulos'):
        result.update(codigo='SOPORTE', nombre='Soporte')
    else:
        result.update(rol_public_id=uuid4(), rol_codigo='TECNICO', rol_nombre='Tecnico')
        if kind == 'usuarios-rol':
            result.update(usuario_public_id=uuid4(), usuario_correo='ana@example.com')
        else:
            result.update(modulo_public_id=uuid4(), modulo_codigo='SOPORTE', modulo_nombre='Soporte',
                          puede_leer=True, puede_crear=False, puede_editar=False, puede_eliminar=False)
    return result


class PermissionModelsTests(TestCase):
    def test_codes_and_lengths_match_the_schema(self):
        for model, length in [(RolCreate, 40), (ModuloCreate, 50)]:
            self.assertEqual(model(codigo=' tecnico ', nombre=' Tecnico ').codigo, 'TECNICO')
            model(codigo='X' * length, nombre='N' * 80)
            for body in [{'codigo': 'X' * (length + 1), 'nombre': 'Valido'},
                         {'codigo': 'X', 'nombre': 'N' * 81}, {'codigo': ' ', 'nombre': 'Valido'}]:
                with self.subTest(model=model, body=body), self.assertRaises(ValidationError):
                    model(**body)

    def test_updates_reject_empty_unknown_null_and_internal_identifiers(self):
        for _, _, _, _, model, _ in CASES:
            for data in [{}, {'estado': None}, {'id': 1}, {'actualizado': '2030-01-01'},
                         {'rol_id': 1}, {'public_id': str(uuid4())}]:
                with self.subTest(model=model, data=data), self.assertRaises(ValidationError):
                    model(**data)
            self.assertEqual(model(estado=False).model_dump(exclude_unset=True), {'estado': False})

    def test_relationships_require_public_uuids(self):
        for _, _, _, create, update, body in CASES[2:]:
            for field in (key for key in body if key.endswith('_public_id')):
                with self.subTest(field=field), self.assertRaises(ValidationError):
                    create(**{**body, field: '1'})
                with self.assertRaises(ValidationError):
                    update(**{field: None})

    def test_permission_flags_default_to_false_and_update_does_not_reset_others(self):
        permissions = ['puede_leer', 'puede_crear', 'puede_editar', 'puede_eliminar']
        data = ModuloXRolCreate(rol_public_id=uuid4(), modulo_public_id=uuid4()).model_dump()
        self.assertTrue(all(data[name] is False for name in permissions))
        self.assertEqual(ModuloXRolUpdate(puede_editar=False).model_dump(exclude_unset=True), {'puede_editar': False})
        for field in permissions:
            for value in [None, 'false', 1]:
                with self.subTest(field=field, value=value), self.assertRaises(ValidationError):
                    ModuloXRolUpdate(**{field: value})


class PermissionEndpointTests(TestCase):
    def setUp(self):
        self.user = fixtures.public_user(usuario_id=42, roles=[{'codigo': 'ADMINISTRADOR', 'nombre': 'Administrador'}])
        self.token = create_access_token(self.user['public_id'])
        self.context = self.enterContext(patch.object(dependencies._USER_REPOSITORY, 'get_authenticated_context', return_value=self.user))
        self.permission = self.enterContext(patch.object(dependencies._USER_REPOSITORY, 'has_permission', return_value=True))

    def request(self, method, path, **kwargs):
        kwargs.setdefault('token', self.token)
        return asyncio.run(fixtures.http_request(method, '/api/v1/' + path, **kwargs))

    def test_twenty_operations_use_usuarios_permissions_and_hide_internal_data(self):
        for kind, module, _, _, _, body in CASES:
            value = row(kind)
            for method, suffix, operation, payload, permission, expected in [
                ('GET', '', 'list', None, 'leer', 200),
                ('GET', '/' + str(value['public_id']), 'get', None, 'leer', 200),
                ('POST', '', 'create', body, 'crear', 201),
                ('PATCH', '/' + str(value['public_id']), 'update', {'estado': False}, 'editar', 200),
                ('DELETE', '/' + str(value['public_id']), 'deactivate', None, 'eliminar', 200),
            ]:
                private = {**value, 'id': 11, 'usuario_id': 12, 'rol_id': 13, 'contrasena_hash': 'secret'}
                result = {'items': [private], 'total': 1, 'page': 1, 'page_size': 20} if operation == 'list' else private
                with self.subTest(kind=kind, method=method), patch.object(module._REPOSITORY, operation, return_value=result) as call:
                    code, response = self.request(method, kind + suffix, **({'payload': payload} if payload is not None else {}))
                    self.assertEqual(code, expected, response)
                    self.permission.assert_called_with(user_id=42, module_code='USUARIOS', permission=permission)
                    public = response['items'][0] if operation == 'list' else response
                    self.assertTrue({'id', 'usuario_id', 'rol_id', 'contrasena_hash'}.isdisjoint(public))
                    if operation == 'update':
                        self.assertEqual(call.call_args.args[1], payload)

    def test_no_operation_can_be_used_anonymously_by_other_roles_or_without_permission(self):
        for kind, module, _, _, _, body in CASES:
            for method, suffix, operation, payload in [
                ('GET', '', 'list', None), ('GET', '/' + str(uuid4()), 'get', None),
                ('POST', '', 'create', body), ('PATCH', '/' + str(uuid4()), 'update', {'estado': False}),
                ('DELETE', '/' + str(uuid4()), 'deactivate', None),
            ]:
                for mode in ['anonymous', 'student', 'no-permission']:
                    self.user['roles'] = [{'codigo': 'ESTUDIANTE' if mode == 'student' else 'ADMINISTRADOR'}]
                    self.permission.reset_mock()
                    self.permission.return_value = mode != 'no-permission'
                    with self.subTest(kind=kind, method=method, mode=mode), patch.object(module._REPOSITORY, operation) as call:
                        code, _ = self.request(method, kind + suffix, token=None if mode == 'anonymous' else self.token,
                                               **({'payload': payload} if payload is not None else {}))
                        self.assertEqual(code, 401 if mode == 'anonymous' else 403)
                        call.assert_not_called()
                        if mode == 'student':
                            self.permission.assert_not_called()

    def test_pagination_state_search_and_relationship_filters_reach_the_repository(self):
        for kind, module, _, _, _, body in CASES:
            query = {'page': '2', 'page_size': '10', 'estado': 'false', 'search': ' Tecnico '}
            parents = {key: value for key, value in body.items() if key.endswith('_public_id')}
            with self.subTest(kind=kind), patch.object(module._REPOSITORY, 'list', return_value={'items': [], 'total': 0, 'page': 2, 'page_size': 10}) as listing:
                code, _ = self.request('GET', kind, query={**query, **parents})
                self.assertEqual(code, 200)
                self.assertEqual(listing.call_args.kwargs, dict(page=2, page_size=10, estado=False, search='Tecnico',
                                                               **{key: UUID(value) for key, value in parents.items()}))

    def test_invalid_payloads_and_queries_do_not_touch_the_repository(self):
        for kind, module, _, _, _, body in CASES:
            for method, suffix, data in [('POST', '', {**body, 'id': 1}), ('PATCH', '/' + str(uuid4()), {}),
                                         ('PATCH', '/' + str(uuid4()), {'estado': None})]:
                with self.subTest(kind=kind, method=method), patch.object(module._REPOSITORY, 'create') as create, patch.object(module._REPOSITORY, 'update') as update:
                    self.assertEqual(self.request(method, kind + suffix, payload=data)[0], 422)
                    create.assert_not_called()
                    update.assert_not_called()
            with patch.object(module._REPOSITORY, 'list') as listing:
                self.assertEqual(self.request('GET', kind, query={'page_size': 101})[0], 422)
                listing.assert_not_called()
            with patch.object(module._REPOSITORY, 'get') as get:
                self.assertEqual(self.request('GET', kind + '/1')[0], 422)
                get.assert_not_called()

    def test_errors_are_translated_without_leaking_sql_or_credentials(self):
        for kind, module, _, _, _, body in CASES:
            for error, expected in [(CatalogNotFoundError(), 404), (CatalogReferenceError('Rol inactivo'), 422),
                                    (psycopg2.errors.UniqueViolation('private'), 409),
                                    (psycopg2.errors.ForeignKeyViolation('private'), 409),
                                    (psycopg2.OperationalError('private'), 503)]:
                with self.subTest(kind=kind, error=type(error).__name__), patch.object(module._REPOSITORY, 'create', side_effect=error):
                    code, response = self.request('POST', kind, payload=body)
                    self.assertEqual(code, expected)
                    self.assertNotIn('private', str(response))

    def test_revoked_admin_or_permission_applies_to_an_existing_token(self):
        with patch.object(rutas_roles._REPOSITORY, 'list', return_value={'items': [], 'total': 0, 'page': 1, 'page_size': 20}) as listing:
            self.assertEqual(self.request('GET', 'roles')[0], 200)
            self.user['roles'] = [{'codigo': 'DOCENTE'}]
            self.assertEqual(self.request('GET', 'roles')[0], 403)
            self.user['roles'] = [{'codigo': 'ADMINISTRADOR'}]
            self.permission.return_value = False
            self.assertEqual(self.request('GET', 'roles')[0], 403)
            self.context.return_value = None
            self.assertEqual(self.request('GET', 'roles')[0], 401)
            listing.assert_called_once()


class PermissionTransactionTests(TestCase):
    def setUp(self):
        self.connection = MagicMock()
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        self.enterContext(patch('app.core.database.get_connection', return_value=self.connection))

    def test_create_resolves_public_ids_and_commits_the_entire_row(self):
        for kind, _, repository, create, _, body in CASES:
            self.connection.reset_mock()
            repo = repository()
            self.cursor.fetchone.side_effect = [{'id': i + 10} for i in range(len(repo.references))] + [{'id': 99}, row(kind)]
            repo.create(create(**body).model_dump())
            insert = next(call for call in self.cursor.execute.call_args_list if call.args[0].startswith('INSERT'))
            self.assertIn(f'public.{repo.table}', insert.args[0])
            self.assertNotIn('public_id', insert.args[0])
            self.assertNotIn('ON CONFLICT', insert.args[0])
            for i, (_, (column, _)) in enumerate(repo.references.items()):
                self.assertIn(column, insert.args[0])
                self.assertIn(i + 10, insert.args[1])
            self.connection.commit.assert_called_once()
            self.connection.rollback.assert_not_called()
            self.connection.close.assert_called_once()

    def test_relationship_creation_with_any_missing_parent_rolls_back(self):
        for kind, _, repository, _, _, body in CASES[2:]:
            for unavailable in [0, 1]:
                self.connection.reset_mock()
                self.cursor.fetchone.side_effect = [{'id': 10}] * unavailable + [None]
                with self.subTest(kind=kind, unavailable=unavailable), self.assertRaises(CatalogReferenceError):
                    repository().create(body)
                self.assertFalse(any(call.args[0].startswith('INSERT') for call in self.cursor.execute.call_args_list))
                self.connection.commit.assert_not_called()
                self.connection.rollback.assert_called_once()

    def test_duplicate_pairs_do_not_silently_grant_or_overwrite_permissions(self):
        for kind, _, repository, _, _, body in CASES[2:]:
            self.connection.reset_mock()
            self.cursor.fetchone.side_effect = [{'id': 10}, {'id': 11}]
            def execute(sql, args):
                if sql.startswith('INSERT'):
                    raise psycopg2.errors.UniqueViolation()
            self.cursor.execute.side_effect = execute
            with self.subTest(kind=kind), self.assertRaises(psycopg2.errors.UniqueViolation):
                repository().create(body)
            self.connection.commit.assert_not_called()
            self.connection.rollback.assert_called_once()

    def test_partial_permission_update_preserves_other_flags_and_relationships(self):
        self.cursor.fetchone.side_effect = [{'id': 7, 'rol_id': 8, 'modulo_id': 9}, row('moduloxrol')]
        ModuloXRolRepository().update(uuid4(), {'puede_editar': False})
        update = self.cursor.execute.call_args_list[1]
        self.assertIn('puede_editar = %s', update.args[0])
        for field in ['puede_leer', 'puede_crear', 'puede_eliminar', 'rol_id', 'modulo_id']:
            self.assertNotIn(field + ' =', update.args[0])
        self.assertEqual(update.args[1], (False, 7))
        self.connection.commit.assert_called_once()

    def test_deactivation_is_soft_and_does_not_require_active_parents(self):
        for kind, _, repository, _, _, _ in CASES:
            self.connection.reset_mock()
            self.cursor.fetchone.side_effect = [{'id': 7, 'estado': False}, {**row(kind), 'estado': False}]
            value = repository().deactivate(uuid4())
            self.assertFalse(value['estado'])
            calls = self.cursor.execute.call_args_list
            self.assertEqual(len(calls), 3)
            self.assertFalse(any('DELETE FROM' in call.args[0] for call in calls))
            self.assertEqual(calls[1].args[1], (False, 7))
            self.connection.commit.assert_called_once()

    def test_reactivation_checks_both_parents_and_rolls_back_if_inactive(self):
        for kind, _, repository, _, _, _ in CASES[2:]:
            for unavailable in [0, 1]:
                self.connection.reset_mock()
                self.cursor.fetchone.side_effect = [{'id': 7, 'usuario_id': 8, 'rol_id': 9, 'modulo_id': 10}] + [{'id': 9}] * unavailable + [None]
                with self.subTest(kind=kind, unavailable=unavailable), self.assertRaises(CatalogReferenceError):
                    repository().update(uuid4(), {'estado': True})
                self.connection.commit.assert_not_called()
                self.connection.rollback.assert_called_once()

    def test_relationship_change_resolves_uuid_and_rolls_back_conflicts(self):
        self.cursor.fetchone.side_effect = [{'id': 7}, {'id': 9}]
        def execute(sql, args):
            if sql.startswith('UPDATE'):
                raise psycopg2.errors.UniqueViolation()
        self.cursor.execute.side_effect = execute
        with self.assertRaises(psycopg2.errors.UniqueViolation):
            UsuarioRolRepository().update(uuid4(), {'rol_public_id': uuid4()})
        self.connection.commit.assert_not_called()
        self.connection.rollback.assert_called_once()

    def test_reactivation_keeps_identity_and_checks_active_parents(self):
        for kind, _, repository, _, _, _ in CASES[2:]:
            self.connection.reset_mock()
            current = {'id': 7, 'estado': False, 'usuario_id': 8, 'rol_id': 9, 'modulo_id': 10}
            self.cursor.fetchone.side_effect = [current, {'id': 8}, {'id': 9}, row(kind)]
            repository().update(uuid4(), {'estado': True})
            calls = self.cursor.execute.call_args_list
            self.assertEqual(len(calls), 5)
            for call in calls[1:3]:
                self.assertIn('p.id = %s', call.args[0])
                self.assertIn('p.estado = TRUE FOR SHARE', call.args[0])
            self.assertTrue(calls[3].args[0].startswith('UPDATE'))
            self.assertEqual(calls[3].args[1], (True, 7))
            self.connection.commit.assert_called_once()

    def test_get_missing_record_does_not_return_a_fake_record(self):
        for _, _, repository, _, _, _ in CASES:
            self.cursor.fetchone.return_value = None
            with self.assertRaises(CatalogNotFoundError):
                repository().get(uuid4())

    def test_list_binds_filters_and_includes_inactive_relationships(self):
        for kind, _, repository, _, _, body in CASES:
            self.connection.reset_mock()
            self.cursor.fetchone.return_value = {'total': 0}
            self.cursor.fetchall.return_value = []
            repo = repository()
            filters = {key: UUID(body[key]) for key in repo.parent_filters}
            repo.list(page=3, page_size=10, search="x' OR TRUE --", estado=False, **filters)
            count, listing = self.cursor.execute.call_args_list
            for call in [count, listing]:
                self.assertNotIn("x' OR TRUE --", call.args[0])
                self.assertIn(False, call.args[1])
                self.assertNotIn('.estado = TRUE', call.args[0])
                for value in filters.values():
                    self.assertIn(str(value), call.args[1])
            self.assertEqual(listing.args[1][-2:], (10, 20))

    def test_missing_update_does_not_insert_and_unknown_fields_never_connect(self):
        for _, _, repository, _, _, _ in CASES:
            self.connection.reset_mock()
            self.cursor.fetchone.return_value = None
            with self.assertRaises(CatalogNotFoundError):
                repository().update(uuid4(), {'estado': False})
            self.connection.commit.assert_not_called()
            self.connection.rollback.assert_called_once()
            self.assertEqual(self.cursor.execute.call_count, 1)
            self.connection.reset_mock()
            with self.assertRaises(ValueError):
                repository().create({'id': 1})
            self.connection.cursor.assert_not_called()
