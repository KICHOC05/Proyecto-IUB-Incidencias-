"""Pruebas ASGI de CORS sin tocar PostgreSQL ni crear cuentas.

Ejecutar desde api2026_iub: python -m unittest discover -s tests -v
"""
import asyncio
import unittest

from main import app


async def request(method, path, headers):
    messages = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        messages.append(message)

    await app(
        {
            "type": "http", "asgi": {"version": "3.0"},
            "http_version": "1.1", "scheme": "http", "method": method,
            "path": path, "raw_path": path.encode(), "query_string": b"",
            "root_path": "", "server": ("127.0.0.1", 8000),
            "client": ("127.0.0.1", 12345),
            "headers": [(key.lower().encode(), value.encode()) for key, value in headers.items()],
        },
        receive,
        send,
    )
    start = next(message for message in messages if message["type"] == "http.response.start")
    return start["status"], {key.decode(): value.decode() for key, value in start["headers"]}


class CorsTests(unittest.TestCase):
    def test_browser_preflight_accepts_local_frontends_and_bearer_header(self):
        for origin in ("http://localhost:5173", "http://127.0.0.1:5173", "https://localhost"):
            with self.subTest(origin=origin):
                status, headers = asyncio.run(request("OPTIONS", "/api/v1/users", {
                    "Origin": origin, "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "authorization,content-type",
                }))
                self.assertEqual(status, 200)
                self.assertEqual(headers["access-control-allow-origin"], origin)
                self.assertIn("Authorization", headers["access-control-allow-headers"])
                self.assertNotIn("access-control-allow-credentials", headers)

    def test_unknown_origin_is_rejected(self):
        status, headers = asyncio.run(request("OPTIONS", "/api/v1/users", {
            "Origin": "https://untrusted.example", "Access-Control-Request-Method": "POST",
        }))
        self.assertEqual(status, 400)
        self.assertNotIn("access-control-allow-origin", headers)

    def test_unused_method_is_rejected(self):
        status, _ = asyncio.run(request("OPTIONS", "/api/v1/users", {
            "Origin": "http://localhost:5173", "Access-Control-Request-Method": "PUT",
        }))
        self.assertEqual(status, 400)

    def test_authentication_error_is_readable_by_frontend(self):
        status, headers = asyncio.run(request("GET", "/api/v1/users", {
            "Origin": "http://localhost:5173",
        }))
        self.assertEqual(status, 401)
        self.assertEqual(headers["access-control-allow-origin"], "http://localhost:5173")
        self.assertEqual(headers["www-authenticate"], "Bearer")

    def test_health_is_public_and_readable(self):
        status, headers = asyncio.run(request("GET", "/health", {
            "Origin": "http://localhost:5173",
        }))
        self.assertEqual(status, 200)
        self.assertEqual(headers["access-control-allow-origin"], "http://localhost:5173")


if __name__ == "__main__":
    unittest.main()
