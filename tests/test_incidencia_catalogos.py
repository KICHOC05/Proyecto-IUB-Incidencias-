"""Catalogos del script 02; roles, validaciones y transacciones sin BD real."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import uuid4
import psycopg2
from pydantic import ValidationError
from app.api import dependencies, rutas_categorias_incidencia, rutas_prioridades, rutas_estados_incidencia
from app.core.security import create_access_token
from app.models.categoria_incidencia import CategoriaIncidenciaCreate, CategoriaIncidenciaUpdate
from app.models.prioridad import PrioridadCreate, PrioridadUpdate
from app.models.estado_incidencia import EstadoIncidenciaCreate, EstadoIncidenciaUpdate
from app.repositories.categoria_incidencia_repo import CategoriaIncidenciaRepository
from app.repositories.prioridad_repo import PrioridadRepository
from app.repositories.estado_incidencia_repo import EstadoIncidenciaRepository
from app.repositories.catalogo_repo import CatalogNotFoundError
import test_usuarios_permisos as fixtures

CASES = [
    ('categorias-incidencia', rutas_categorias_incidencia, CategoriaIncidenciaRepository, CategoriaIncidenciaCreate, CategoriaIncidenciaUpdate,
     {'codigo': 'ELECTRICO', 'nombre': 'Electricidad', 'descripcion': 'Instalaciones'}),
    ('prioridades', rutas_prioridades, PrioridadRepository, PrioridadCreate, PrioridadUpdate,
     {'codigo': 'ALTA', 'nombre': 'Alta', 'nivel': 1}),
    ('estados-incidencia', rutas_estados_incidencia, EstadoIncidenciaRepository, EstadoIncidenciaCreate, EstadoIncidenciaUpdate,
     {'codigo': 'ABIERTA', 'nombre': 'Abierta', 'orden': 1, 'es_final': False}),
]


def row(body, **extra):
    return dict(public_id=uuid4(), estado=True, creado=datetime.now(timezone.utc), actualizado=datetime.now(timezone.utc), **body, **extra)


class IncidenceCatalogModelTests(TestCase):
    def test_lengths_normalization_and_unknown_fields_follow_script_02(self):
        for index, (_, _, _, create, update, body) in enumerate(CASES):
            code_length, name_length = (40, 80) if index == 0 else (30, 50)
            self.assertEqual(create(**{**body, 'codigo': ' alta '}).codigo, 'ALTA')
            create(**{**body, 'codigo': 'A' * code_length, 'nombre': 'N' * name_length})
            for change in [{'codigo': 'A' * (code_length + 1)}, {'nombre': 'N' * (name_length + 1)},
                           {'codigo': ' '}, {'id': 1}, {'public_id': str(uuid4())}]:
                with self.subTest(index=index, change=change), self.assertRaises(ValidationError):
                    create(**{**body, **change})
            for change in [{}, {'estado': None}, {'nombre': None}, {'actualizado': '2026-01-01'}]:
                with self.assertRaises(ValidationError):
                    update(**change)

    def test_description_can_be_omitted_preserved_or_cleared_with_null(self):
        self.assertIsNone(CategoriaIncidenciaCreate(codigo='A', nombre='A').descripcion)
        self.assertEqual(CategoriaIncidenciaUpdate(descripcion=None).model_dump(exclude_unset=True), {'descripcion': None})
        self.assertEqual(CategoriaIncidenciaUpdate(nombre='Nuevo').model_dump(exclude_unset=True), {'nombre': 'Nuevo'})

    def test_priority_level_is_a_positive_smallint_not_boolean_or_decimal(self):
        for level in [0, -1, 32768, 1.5, True, '2', None]:
            with self.subTest(level=level), self.assertRaises(ValidationError):
                PrioridadCreate(codigo='A', nombre='A', nivel=level)
        for level in [1, 32767]:
            self.assertEqual(PrioridadUpdate(nivel=level).nivel, level)

    def test_status_order_matches_smallint_and_es_final_is_independent_of_estado(self):
        for number in [-32768, 0, 32767]:
            self.assertEqual(EstadoIncidenciaCreate(codigo='A', nombre='A', orden=number).orden, number)
        for number in [-32769, 32768, True, '1', 0.5]:
            with self.assertRaises(ValidationError):
                EstadoIncidenciaUpdate(orden=number)
        self.assertFalse(EstadoIncidenciaCreate(codigo='A', nombre='A', orden=1).es_final)
        self.assertEqual(EstadoIncidenciaUpdate(es_final=True).model_dump(exclude_unset=True), {'es_final': True})
        for value in ['false', None, 1]:
            with self.assertRaises(ValidationError):
                EstadoIncidenciaUpdate(es_final=value)


class IncidenceCatalogEndpointTests(TestCase):
    def setUp(self):
        self.user = fixtures.public_user(usuario_id=42, roles=[{'codigo': 'ADMINISTRADOR'}])
        self.token = create_access_token(self.user['public_id'])
        self.context = self.enterContext(patch.object(dependencies._USER_REPOSITORY, 'get_authenticated_context', return_value=self.user))
        self.permission = self.enterContext(patch.object(dependencies._USER_REPOSITORY, 'has_permission', return_value=True))

    def request(self, method, path, **kwargs):
        kwargs.setdefault('token', self.token)
        return asyncio.run(fixtures.http_request(method, '/api/v1/' + path, **kwargs))

    def test_admin_can_perform_all_fifteen_operations_with_incidence_permissions(self):
        for path, module, _, _, _, body in CASES:
            value = row(body)
            for method, suffix, operation, payload, permission, expected in [
                ('GET', '', 'list', None, 'leer', 200), ('GET', '/' + str(value['public_id']), 'get', None, 'leer', 200),
                ('POST', '', 'create', body, 'crear', 201), ('PATCH', '/' + str(value['public_id']), 'update', {'estado': False}, 'editar', 200),
                ('DELETE', '/' + str(value['public_id']), 'deactivate', None, 'eliminar', 200),
            ]:
                result = {**value, 'id': 5}
                if operation == 'list':
                    result = {'items': [result], 'total': 1, 'page': 1, 'page_size': 20}
                with self.subTest(path=path, method=method), patch.object(module._REPOSITORY, operation, return_value=result) as call:
                    status, response = self.request(method, path + suffix, **({'payload': payload} if payload is not None else {}))
                    self.assertEqual(status, expected, response)
                    self.permission.assert_called_with(user_id=42, module_code='INCIDENCIAS', permission=permission)
                    self.assertNotIn('id', response['items'][0] if operation == 'list' else response)
                    if operation == 'update':
                        self.assertEqual(call.call_args.args[1], {'estado': False})

    def test_role_matrix_rejects_nonadmin_writes_and_private_catalog_reads(self):
        for code in ['ESTUDIANTE', 'DOCENTE', 'RESPONSABLE', 'PERSONALIZADO']:
            self.user['roles'] = [{'codigo': code}]
            for path, module, _, _, _, body in CASES:
                methods = [('POST', '', 'create', body), ('PATCH', '/' + str(uuid4()), 'update', {'nombre': 'Nuevo'}),
                           ('DELETE', '/' + str(uuid4()), 'deactivate', None)]
                if path != 'prioridades' or code not in ['ESTUDIANTE', 'DOCENTE']:
                    methods += [('GET', '', 'list', None), ('GET', '/' + str(uuid4()), 'get', None)]
                for method, suffix, operation, payload in methods:
                    with self.subTest(role=code, path=path, method=method), patch.object(module._REPOSITORY, operation) as call:
                        self.assertEqual(self.request(method, path + suffix, **({'payload': payload} if payload is not None else {}))[0], 403)
                        call.assert_not_called()

    def test_students_and_teachers_only_receive_active_priorities_even_with_false_filter(self):
        for code in ['ESTUDIANTE', 'DOCENTE']:
            self.user['roles'] = [{'codigo': code}]
            for state in [None, 'false', 'true']:
                query = {'page': 2, 'page_size': 10, 'search': ' Alta '}
                if state is not None:
                    query['estado'] = state
                with self.subTest(role=code, state=state), patch.object(rutas_prioridades._REPOSITORY, 'list', return_value={'items': [], 'total': 0, 'page': 2, 'page_size': 10}) as listing:
                    self.assertEqual(self.request('GET', 'prioridades', query=query)[0], 200)
                    listing.assert_called_once_with(page=2, page_size=10, search='Alta', estado=True)
                    self.permission.assert_called_with(user_id=42, module_code='INCIDENCIAS', permission='leer')
            for active in [True, False]:
                value = row(CASES[1][-1]); value['estado'] = active
                with patch.object(rutas_prioridades._REPOSITORY, 'get', return_value=value):
                    status, response = self.request('GET', 'prioridades/' + str(value['public_id']))
                    self.assertEqual(status, 200 if active else 404)
                    if not active:
                        self.assertNotIn('nivel', response)

    def test_admin_can_see_inactive_priorities_and_multirole_admin_is_recognized(self):
        self.user['roles'] = [{'codigo': 'ESTUDIANTE'}, {'codigo': 'ADMINISTRADOR'}]
        with patch.object(rutas_prioridades._REPOSITORY, 'list', return_value={'items': [], 'total': 0, 'page': 1, 'page_size': 20}) as listing:
            self.assertEqual(self.request('GET', 'prioridades', query={'estado': 'false'})[0], 200)
            self.assertFalse(listing.call_args.kwargs['estado'])

    def test_anonymous_and_revoked_module_permissions_cannot_read_or_write(self):
        for path, module, _, _, _, body in CASES:
            for token, allowed, expected in [(None, True, 401), (self.token, False, 403)]:
                self.permission.return_value = allowed
                with patch.object(module._REPOSITORY, 'list') as listing, patch.object(module._REPOSITORY, 'create') as create:
                    self.assertEqual(self.request('GET', path, token=token)[0], expected)
                    self.assertEqual(self.request('POST', path, token=token, payload=body)[0], expected)
                    listing.assert_not_called(); create.assert_not_called()
        self.user['roles'] = [{'codigo': 'ESTUDIANTE'}]
        self.assertEqual(self.request('GET', 'prioridades')[0], 403)

    def test_nullable_description_and_es_final_patch_do_not_change_other_fields(self):
        for module, path, body, change in [(rutas_categorias_incidencia, 'categorias-incidencia', CASES[0][-1], {'descripcion': None}),
                                           (rutas_estados_incidencia, 'estados-incidencia', CASES[2][-1], {'es_final': True})]:
            with patch.object(module._REPOSITORY, 'update', return_value={**row(body), **change}) as update:
                self.assertEqual(self.request('PATCH', path + '/' + str(uuid4()), payload=change)[0], 200)
                self.assertEqual(update.call_args.args[1], change)

    def test_database_errors_and_invalid_input_have_correct_status(self):
        class DuplicateLevel(psycopg2.errors.UniqueViolation):
            @property
            def diag(self):
                return SimpleNamespace(constraint_name='uq_prioridades_nivel')
        for error, expected in [(CatalogNotFoundError(), 404), (DuplicateLevel(), 409),
                                (psycopg2.errors.UniqueViolation(), 409), (psycopg2.errors.CheckViolation(), 422),
                                (psycopg2.OperationalError('private'), 503)]:
            with patch.object(rutas_prioridades._REPOSITORY, 'create', side_effect=error):
                status, response = self.request('POST', 'prioridades', payload=CASES[1][-1])
                self.assertEqual(status, expected)
                self.assertNotIn('private', str(response))
                if isinstance(error, DuplicateLevel):
                    self.assertIn('nivel', response['detail'])
        with patch.object(rutas_prioridades._REPOSITORY, 'create') as create:
            self.assertEqual(self.request('POST', 'prioridades', payload={**CASES[1][-1], 'nivel': 0})[0], 422)
            create.assert_not_called()


class IncidenceCatalogTransactionTests(TestCase):
    def setUp(self):
        self.connection = MagicMock()
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        self.enterContext(patch('app.core.database.get_connection', return_value=self.connection))

    def test_create_commits_public_record_and_level_conflicts_roll_back(self):
        self.cursor.fetchone.side_effect = [{'id': 9}, row(CASES[1][-1])]
        PrioridadRepository().create(CASES[1][-1])
        self.connection.commit.assert_called_once()
        self.connection.reset_mock()
        self.cursor.execute.side_effect = psycopg2.errors.UniqueViolation()
        with self.assertRaises(psycopg2.errors.UniqueViolation):
            PrioridadRepository().create(CASES[1][-1])
        self.connection.commit.assert_not_called()
        self.connection.rollback.assert_called_once()

    def test_description_null_and_status_final_updates_are_partial(self):
        for repository, body, change in [(CategoriaIncidenciaRepository, CASES[0][-1], {'descripcion': None}),
                                          (EstadoIncidenciaRepository, CASES[2][-1], {'es_final': True})]:
            self.connection.reset_mock()
            self.cursor.fetchone.side_effect = [{'id': 9}, {**row(body), **change}]
            repository().update(uuid4(), change)
            call = self.cursor.execute.call_args_list[1]
            self.assertEqual(call.args[1], (next(iter(change.values())), 9))
            self.assertNotIn('estado =', call.args[0])
            self.connection.commit.assert_called_once()

    def test_soft_delete_preserves_incidence_references_and_final_flag(self):
        for _, _, repository, _, _, body in CASES:
            self.connection.reset_mock()
            self.cursor.fetchone.side_effect = [{'id': 9}, {**row(body), 'estado': False}]
            repository().deactivate(uuid4())
            calls = self.cursor.execute.call_args_list
            self.assertEqual(calls[1].args[1], (False, 9))
            self.assertNotIn('es_final', calls[1].args[0])
            self.assertFalse(any('DELETE FROM' in call.args[0] for call in calls))

    def test_priority_and_status_order_and_search_are_bound(self):
        for repository, order in [(PrioridadRepository, 't.nivel ASC'), (EstadoIncidenciaRepository, 't.orden ASC')]:
            self.connection.reset_mock()
            self.cursor.fetchone.return_value = {'total': 0}
            self.cursor.fetchall.return_value = []
            repository().list(search="x' --", estado=True, page=2, page_size=10)
            sql, params = self.cursor.execute.call_args.args
            self.assertIn('ORDER BY ' + order, sql)
            self.assertNotIn("x' --", sql)
            self.assertEqual(params[-3:], (True, 10, 10))
