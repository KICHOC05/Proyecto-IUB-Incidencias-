"""Diagnostico del bootstrap sin conectar ni crear cuentas reales."""
import unittest
from unittest.mock import MagicMock, patch

import psycopg2

from scripts import crear_admin_inicial as bootstrap


class AdminBootstrapTests(unittest.TestCase):
    def test_dns_failure_is_explained_without_leaking_connection_details(self):
        error = psycopg2.OperationalError('could not translate host name "private-host" password=secret')
        message = bootstrap.database_error_message(error)
        self.assertIn("DNS", message)
        self.assertNotIn("private-host", message)
        self.assertNotIn("secret", message)

    def test_credentials_and_schema_failures_have_distinct_messages(self):
        cases = (
            (psycopg2.OperationalError("password authentication failed"), "credenciales"),
            (psycopg2.errors.UndefinedTable(), "esquema esperado"),
            (psycopg2.errors.UndefinedColumn(), "esquema esperado"),
            (psycopg2.errors.InsufficientPrivilege(), "permisos"),
        )
        for error, expected in cases:
            with self.subTest(error=type(error).__name__):
                self.assertIn(expected, bootstrap.database_error_message(error))

    def test_preflight_uses_a_readonly_session_and_does_not_fetch_accounts(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        with patch("app.core.database.get_connection", return_value=connection):
            bootstrap.verify_database_connection()
        connection.set_session.assert_called_once_with(readonly=True)
        cursor.fetchone.assert_not_called()
        cursor.fetchall.assert_not_called()
        connection.commit.assert_not_called()
        connection.close.assert_called_once()

    def test_verify_flag_does_not_ask_for_credentials_or_create_an_account(self):
        with (
            patch("sys.argv", ["crear_admin_inicial.py", "--verificar"]),
            patch.object(bootstrap, "verify_database_connection") as verify,
            patch("builtins.input") as prompt,
            patch.object(bootstrap, "connection_scope") as write_connection,
            patch("builtins.print"),
        ):
            bootstrap.main()
        verify.assert_called_once()
        prompt.assert_not_called()
        write_connection.assert_not_called()

    def test_failed_connection_exits_before_asking_for_password(self):
        with (
            patch("sys.argv", ["crear_admin_inicial.py"]),
            patch.object(bootstrap, "verify_database_connection", side_effect=psycopg2.OperationalError("could not translate host name")),
            patch("builtins.input") as prompt,
            patch.object(bootstrap, "getpass") as password_prompt,
        ):
            with self.assertRaisesRegex(SystemExit, "DNS"):
                bootstrap.main()
        prompt.assert_not_called()
        password_prompt.assert_not_called()


if __name__ == "__main__":
    unittest.main()
