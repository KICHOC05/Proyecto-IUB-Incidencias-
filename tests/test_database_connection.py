"""Resolucion DNS alternativa al abrir conexiones, sin tocar una BD real."""
import json
import subprocess
import unittest
from unittest.mock import MagicMock, patch

import psycopg2

from app.core import database


TEST_URL = "postgresql://test:fake-password@db.example.com/app?sslmode=require&channel_binding=require"


class DatabaseConnectionTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(database.os.environ, {"DATABASE_URL": TEST_URL})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        database._DNS_CACHE.clear()
        self.addCleanup(database._DNS_CACHE.clear)

    def test_normal_connection_does_not_invoke_alternative_dns(self):
        with patch.object(database.psycopg2, "connect") as connect, patch.object(database, "_windows_dns_addresses") as resolve:
            self.assertIs(database.get_connection(), connect.return_value)
        connect.assert_called_once()
        resolve.assert_not_called()

    def test_dns_fallback_preserves_dsn_tls_and_matching_host_names(self):
        connection = MagicMock()
        dns_error = psycopg2.OperationalError("could not translate host name")
        with (
            patch.object(database.os, "name", "nt"),
            patch.object(database.psycopg2, "connect", side_effect=[dns_error, dns_error, connection]) as connect,
            patch.object(database, "_windows_dns_addresses", return_value=("203.0.113.10", "203.0.113.11")),
        ):
            self.assertIs(database.get_connection(), connection)
        self.assertEqual(connect.call_count, 3)
        retry = connect.call_args
        self.assertEqual(retry.args, (TEST_URL,))
        self.assertEqual(retry.kwargs["host"], "db.example.com,db.example.com")
        self.assertEqual(retry.kwargs["hostaddr"], "203.0.113.10,203.0.113.11")
        self.assertNotIn("sslmode", retry.kwargs)
        self.assertNotIn("channel_binding", retry.kwargs)

    def test_authentication_failure_is_never_retried(self):
        error = psycopg2.OperationalError("password authentication failed")
        with patch.object(database.psycopg2, "connect", side_effect=error) as connect, patch.object(database, "_windows_dns_addresses") as resolve:
            with self.assertRaises(psycopg2.OperationalError) as caught:
                database.get_connection()
        self.assertIs(caught.exception, error)
        connect.assert_called_once()
        resolve.assert_not_called()

    def test_transient_dns_failure_recovers_without_powershell(self):
        connection = MagicMock()
        with (
            patch.object(database.os, "name", "nt"),
            patch.object(database.psycopg2, "connect", side_effect=[psycopg2.OperationalError("could not translate host name"), connection]),
            patch.object(database, "_windows_dns_addresses") as resolve,
        ):
            self.assertIs(database.get_connection(), connection)
        resolve.assert_not_called()

    def test_linux_keeps_its_configured_resolver(self):
        error = psycopg2.OperationalError("could not translate host name")
        with patch.object(database.os, "name", "posix"), patch.object(database.psycopg2, "connect", side_effect=error), patch.object(database, "_windows_dns_addresses") as resolve:
            with self.assertRaises(psycopg2.OperationalError):
                database.get_connection()
        resolve.assert_not_called()

    def test_explicit_hostaddr_is_not_overridden(self):
        error = psycopg2.OperationalError("could not translate host name")
        with patch.dict(database.os.environ, {"DATABASE_URL": TEST_URL + "&hostaddr=203.0.113.10"}), patch.object(database.psycopg2, "connect", side_effect=error), patch.object(database, "_windows_dns_addresses") as resolve:
            with self.assertRaises(psycopg2.OperationalError):
                database.get_connection()
        resolve.assert_not_called()

    def test_failed_native_lookup_preserves_original_error(self):
        error = psycopg2.OperationalError("could not translate host name")
        with patch.object(database.os, "name", "nt"), patch.object(database.psycopg2, "connect", side_effect=error) as connect, patch.object(database, "_windows_dns_addresses", side_effect=subprocess.TimeoutExpired("pwsh", 12)):
            with self.assertRaises(psycopg2.OperationalError) as caught:
                database.get_connection()
        self.assertIs(caught.exception, error)
        self.assertEqual(connect.call_count, 2)

    def test_failed_connection_clears_cached_addresses(self):
        database._DNS_CACHE["db.example.com"] = (99999999, ("203.0.113.10",))
        with (
            patch.object(database.os, "name", "nt"),
            patch.object(database.psycopg2, "connect", side_effect=[psycopg2.OperationalError("could not translate host name"), psycopg2.OperationalError("could not translate host name"), psycopg2.OperationalError("connection refused")]),
            patch.object(database, "_windows_dns_addresses", return_value=("203.0.113.10",)),
        ):
            with self.assertRaisesRegex(psycopg2.OperationalError, "connection refused"):
                database.get_connection()
        self.assertNotIn("db.example.com", database._DNS_CACHE)

    def test_native_resolver_caches_briefly_and_does_not_receive_secrets(self):
        result = subprocess.CompletedProcess([], 0, json.dumps(["203.0.113.10"]), "")
        with (
            patch.object(database.shutil, "which", return_value="pwsh.exe"),
            patch.object(database.subprocess, "run", return_value=result) as run,
            patch.object(database.time, "monotonic", return_value=100) as clock,
            patch.dict(database.os.environ, {"JWT_SECRET_KEY": "test-secret"}),
        ):
            self.assertEqual(database._windows_dns_addresses("db.example.com"), ("203.0.113.10",))
            database._windows_dns_addresses("db.example.com")
            self.assertEqual(run.call_count, 1)
            child_environment = run.call_args.kwargs["env"]
            self.assertNotIn("DATABASE_URL", child_environment)
            self.assertNotIn("JWT_SECRET_KEY", child_environment)
            self.assertEqual(child_environment["IUB_DB_DNS_HOST"], "db.example.com")
            clock.return_value = 131
            database._windows_dns_addresses("db.example.com")
            self.assertEqual(run.call_count, 2)

    def test_resolver_rejects_non_numeric_addresses(self):
        result = subprocess.CompletedProcess([], 0, '["untrusted.example.com"]', "")
        with patch.object(database.shutil, "which", return_value="pwsh.exe"), patch.object(database.subprocess, "run", return_value=result):
            with self.assertRaises(ValueError):
                database._windows_dns_addresses("db.example.com")

    def test_native_resolver_retries_one_transient_dns_refusal(self):
        result = subprocess.CompletedProcess([], 0, '["203.0.113.10"]', "")
        with (
            patch.object(database.shutil, "which", return_value="pwsh.exe"),
            patch.object(database.subprocess, "run", side_effect=[subprocess.CalledProcessError(1, "pwsh"), result]) as run,
            patch.object(database.time, "sleep"),
        ):
            self.assertEqual(database._windows_dns_addresses("db.example.com"), ("203.0.113.10",))
        self.assertEqual(run.call_count, 2)


if __name__ == "__main__":
    unittest.main()
