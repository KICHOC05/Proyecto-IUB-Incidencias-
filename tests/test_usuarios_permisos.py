"""Pruebas del contrato HTTP y transacciones sin escribir en la BD activa."""
import asyncio
from datetime import datetime, timezone
import json
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import urlencode
from uuid import UUID, uuid4

from pydantic import ValidationError
import psycopg2

from app.api import dependencies, rutas_auth, rutas_usuarios
from app.core.security import create_access_token, decode_access_token, hash_password
from app.models.usuario import UserCreate, UserResponse
from app.repositories.usuario_repo import (
    RoleNotFoundError, UserEmailAlreadyExistsError, UserRepository,
)
from main import app


def user_row(*, roles=None, **extra):
    return {
        "public_id": uuid4(), "correo": "ana@example.com",
        "nombre": "Ana", "apellido": "Perez", "estado": True,
        "creado": datetime.now(timezone.utc), "actualizado": datetime.now(timezone.utc),
        "roles": roles if roles is not None else [
            {"codigo": "DOCENTE", "nombre": "Docente"},
            {"codigo": "RESPONSABLE", "nombre": "Responsable"},
        ],
        **extra,
    }


def public_user(**extra):
    return {**UserRepository._to_public_user(user_row()), **extra}


async def http_request(method, path, *, payload=None, form=None, token=None, query=None):
    body = b""
    headers = []
    if payload is not None:
        body = json.dumps(payload).encode()
        headers.append((b"content-type", b"application/json"))
    if form is not None:
        body = urlencode(form).encode()
        headers.append((b"content-type", b"application/x-www-form-urlencoded"))
    if token:
        headers.append((b"authorization", f"Bearer {token}".encode()))
    headers.append((b"content-length", str(len(body)).encode()))
    messages = []
    body_sent = False

    async def receive():
        nonlocal body_sent
        if not body_sent:
            body_sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        await asyncio.Event().wait()

    async def send(message):
        messages.append(message)

    await app(
        {
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "scheme": "http", "method": method, "path": path,
            "raw_path": path.encode(), "query_string": urlencode(query or {}).encode(), "root_path": "",
            "server": ("127.0.0.1", 8000), "client": ("127.0.0.1", 12345),
            "headers": headers,
        }, receive, send,
    )
    start = next(item for item in messages if item["type"] == "http.response.start")
    response = b"".join(item.get("body", b"") for item in messages if item["type"] == "http.response.body")
    return start["status"], json.loads(response)


class UserModelsTests(unittest.TestCase):
    def data(self, **extra):
        return {"correo": "ANA@example.com", "nombre": " Ana ", "apellido": " Perez ",
                "password": "UnaClave123!", **extra}

    def test_legacy_single_role_payload_still_works(self):
        data = UserCreate(**self.data(rol_codigo=" docente "))
        self.assertEqual(data.role_codes, ["DOCENTE"])
        self.assertEqual((data.nombre, data.apellido, data.correo), ("Ana", "Perez", "ana@example.com"))

    def test_new_column_names_and_multiple_roles_are_accepted(self):
        data = UserCreate(correo="ana@example.com", nombres="Ana", apellidos="Perez",
                          password="UnaClave123!", rol_codigos=["responsable", " DOCENTE ", "docente"])
        self.assertEqual(data.role_codes, ["DOCENTE", "RESPONSABLE"])
        self.assertEqual((data.nombre, data.apellido), ("Ana", "Perez"))

    def test_invalid_role_selection_is_rejected(self):
        for roles in ({}, {"rol_codigos": []}, {"rol_codigos": ["  "]},
                      {"rol_codigo": "  "}, {"rol_codigos": ["X" * 41]},
                      {"rol_codigo": "DOCENTE", "rol_codigos": ["RESPONSABLE"]}):
            with self.subTest(roles=roles), self.assertRaises(ValidationError):
                UserCreate(**self.data(**roles))

    def test_public_response_excludes_hashes_and_internal_ids(self):
        data = public_user(usuario_id=12, contrasena_hash="secret", password_hash="old-secret")
        result = UserResponse.model_validate(data).model_dump()
        self.assertTrue({"usuario_id", "contrasena_hash", "password_hash"}.isdisjoint(result))
        self.assertEqual(len(result["roles"]), 2)

    def test_account_without_active_roles_has_no_invented_role(self):
        data = UserRepository._to_public_user(user_row(roles=[]))
        result = UserResponse.model_validate(data)
        self.assertEqual(result.roles, [])
        self.assertIsNone(result.rol)


class RepositoryTransactionTests(unittest.TestCase):
    def setUp(self):
        self.connection = MagicMock()
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        self.connection_patch = patch("app.core.database.get_connection", return_value=self.connection)
        self.connection_patch.start()
        self.addCleanup(self.connection_patch.stop)
        self.repository = UserRepository()

    def create(self, **extra):
        return self.repository.create_user(
            correo="ANA@example.com", nombre=" Ana ", apellido=" Perez ",
            password_hash="hash", rol_codigos=extra.get("rol_codigos", ["DOCENTE", "RESPONSABLE"]),
        )

    def test_user_and_all_role_links_commit_together(self):
        self.cursor.fetchall.return_value = [{"id": 2, "codigo": "DOCENTE"}, {"id": 8, "codigo": "RESPONSABLE"}]
        self.cursor.fetchone.side_effect = [{"id": 42}, user_row()]
        created = self.create()
        self.assertEqual(self.cursor.executemany.call_args.args[1], [(42, 2), (42, 8)])
        self.assertEqual(len(created["roles"]), 2)
        self.connection.commit.assert_called_once()
        self.connection.rollback.assert_not_called()
        self.connection.close.assert_called_once()

    def test_missing_role_rejects_entire_creation(self):
        self.cursor.fetchall.return_value = [{"id": 2, "codigo": "DOCENTE"}]
        with self.assertRaises(RoleNotFoundError):
            self.create()
        self.cursor.fetchone.assert_not_called()
        self.cursor.executemany.assert_not_called()
        self.connection.commit.assert_not_called()
        self.connection.rollback.assert_called_once()

    def test_link_failure_rolls_back_account(self):
        self.cursor.fetchall.return_value = [{"id": 2, "codigo": "DOCENTE"}, {"id": 8, "codigo": "RESPONSABLE"}]
        self.cursor.fetchone.return_value = {"id": 42}
        self.cursor.executemany.side_effect = psycopg2.IntegrityError("link failed")
        with self.assertRaises(psycopg2.IntegrityError):
            self.create()
        self.connection.commit.assert_not_called()
        self.connection.rollback.assert_called_once()

    def test_email_unique_constraint_is_translated(self):
        class EmailConflict(psycopg2.errors.UniqueViolation):
            @property
            def diag(self):
                return SimpleNamespace(constraint_name="uq_usuarios_correo_ci")

        self.cursor.execute.side_effect = EmailConflict()
        with self.assertRaises(UserEmailAlreadyExistsError):
            self.create()
        self.connection.rollback.assert_called_once()

    def test_other_unique_constraint_is_not_misreported_as_email(self):
        self.cursor.execute.side_effect = psycopg2.errors.UniqueViolation()
        with self.assertRaises(psycopg2.errors.UniqueViolation):
            self.create()

    def test_no_roles_does_not_open_connection(self):
        with self.assertRaises(RoleNotFoundError):
            self.create(rol_codigos=[])
        self.connection.cursor.assert_not_called()

    def test_list_retains_users_without_roles(self):
        self.cursor.fetchone.return_value = {"total": 2}
        self.cursor.fetchall.return_value = [user_row(), user_row(roles=[])]
        items, total = self.repository.list_users(page=2, page_size=2, search=" Ana ", estado=False)
        self.assertEqual(total, 2)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[1]["roles"], [])
        self.assertEqual(self.cursor.execute.call_args.args[1], ("%ana%", "%ana%", "%ana%", False, 2, 2))

    def test_unsupported_permission_does_not_open_connection(self):
        with self.assertRaises(ValueError):
            self.repository.has_permission(user_id=1, module_code="USUARIOS", permission="DROP TABLE")
        self.connection.cursor.assert_not_called()


class EndpointTests(unittest.TestCase):
    def setUp(self):
        self.user = public_user(usuario_id=42)
        self.token = create_access_token(self.user["public_id"])
        context_patch = patch.object(dependencies._USER_REPOSITORY, "get_authenticated_context", return_value=self.user)
        permission_patch = patch.object(dependencies._USER_REPOSITORY, "has_permission", return_value=True)
        self.context = context_patch.start()
        self.permission = permission_patch.start()
        self.addCleanup(context_patch.stop)
        self.addCleanup(permission_patch.stop)

    def request(self, method, path, **kwargs):
        return asyncio.run(http_request(method, path, **kwargs))

    def test_login_reads_new_hash_column_and_issues_valid_token(self):
        user = {"public_id": self.user["public_id"], "contrasena_hash": hash_password("UnaClave123!")}
        with patch.object(rutas_auth._USER_REPOSITORY, "get_for_authentication", return_value=user):
            status, response = self.request("POST", "/api/v1/auth/login", form={"username": "ana@example.com", "password": "UnaClave123!"})
        self.assertEqual(status, 200)
        self.assertEqual(decode_access_token(response["access_token"])["sub"], str(user["public_id"]))

    def test_bad_password_or_no_active_role_is_unauthorized(self):
        for user in (None, {"public_id": uuid4(), "contrasena_hash": hash_password("OtraClave123!")}):
            with self.subTest(user_exists=user is not None), patch.object(rutas_auth._USER_REPOSITORY, "get_for_authentication", return_value=user):
                status, _ = self.request("POST", "/api/v1/auth/login", form={"username": "ana@example.com", "password": "UnaClave123!"})
                self.assertEqual(status, 401)

    def test_me_exposes_all_roles_but_not_internal_context(self):
        status, response = self.request("GET", "/api/v1/auth/me", token=self.token)
        self.assertEqual(status, 200)
        self.assertEqual(len(response["roles"]), 2)
        self.assertNotIn("usuario_id", response)
        self.context.assert_called_once_with(UUID(str(self.user["public_id"])))

    def test_revoked_role_invalidates_existing_token(self):
        self.context.return_value = None
        status, _ = self.request("GET", "/api/v1/auth/me", token=self.token)
        self.assertEqual(status, 401)

    def test_database_failure_is_logged_without_exposing_private_details(self):
        self.context.side_effect = psycopg2.OperationalError(
            'could not translate host name "private-db" password=secret'
        )
        with self.assertLogs("app.api.dependencies", level="ERROR") as logs:
            status, response = self.request("GET", "/api/v1/auth/me", token=self.token)
        self.assertEqual(status, 503)
        self.assertEqual(response["detail"], "No fue posible validar el usuario en PostgreSQL")
        self.assertIn("DNS", " ".join(logs.output))
        for private in ("private-db", "password=secret", self.token):
            self.assertNotIn(private, " ".join(logs.output))
            self.assertNotIn(private, json.dumps(response))

    def test_permission_uses_user_not_displayed_role(self):
        with patch.object(rutas_usuarios._USER_REPOSITORY, "list_users", return_value=([self.user], 1)):
            status, response = self.request("GET", "/api/v1/users", token=self.token)
        self.assertEqual(status, 200)
        self.assertEqual(response["total"], 1)
        self.permission.assert_called_once_with(user_id=42, module_code="USUARIOS", permission="leer")

    def test_denied_permission_does_not_access_users(self):
        self.permission.return_value = False
        with patch.object(rutas_usuarios._USER_REPOSITORY, "list_users") as listing:
            status, _ = self.request("GET", "/api/v1/users", token=self.token)
        self.assertEqual(status, 403)
        listing.assert_not_called()

    def test_create_accepts_legacy_or_multiple_roles_and_passes_a_hash(self):
        for selection in ({"rol_codigo": "DOCENTE"}, {"rol_codigos": ["DOCENTE", "RESPONSABLE"]}):
            with self.subTest(selection=selection), patch.object(rutas_usuarios._USER_REPOSITORY, "create_user", return_value=self.user) as create:
                status, response = self.request("POST", "/api/v1/users", token=self.token, payload={
                    "correo": "ana@example.com", "nombres": "Ana", "apellidos": "Perez",
                    "password": "UnaClave123!", **selection,
                })
                self.assertEqual(status, 201)
                self.assertEqual(create.call_args.kwargs["rol_codigos"], selection.get("rol_codigos", ["DOCENTE"]))
                self.assertTrue(create.call_args.kwargs["password_hash"].startswith("$argon2id$"))
                self.assertNotIn("contrasena_hash", response)

    def test_creation_errors_keep_expected_http_status(self):
        for error, expected in ((UserEmailAlreadyExistsError(), 409), (RoleNotFoundError(), 422), (psycopg2.OperationalError(), 503)):
            with self.subTest(error=type(error).__name__), patch.object(rutas_usuarios._USER_REPOSITORY, "create_user", side_effect=error):
                status, _ = self.request("POST", "/api/v1/users", token=self.token, payload={
                    "correo": "ana@example.com", "nombre": "Ana", "apellido": "Perez",
                    "password": "UnaClave123!", "rol_codigo": "DOCENTE",
                })
                self.assertEqual(status, expected)

    def test_empty_or_conflicting_role_selection_is_422(self):
        with patch.object(rutas_usuarios._USER_REPOSITORY, "create_user") as create:
            status, _ = self.request("POST", "/api/v1/users", token=self.token, payload={
                "correo": "ana@example.com", "nombre": "Ana", "apellido": "Perez",
                "password": "UnaClave123!", "rol_codigos": [],
            })
        self.assertEqual(status, 422)
        create.assert_not_called()


if __name__ == "__main__":
    unittest.main()
