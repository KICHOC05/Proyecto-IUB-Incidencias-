"""Origenes de produccion sin red ni base de datos."""
import unittest
from app.core.config import parse_cors_origins


class RenderConfigTests(unittest.TestCase):
    def test_production_requires_explicit_https_origins(self):
        for value in (None, '', '  ', '*', 'https://*.onrender.com',
                      'http://portal.example', 'https://portal.example/login',
                      'https://user:password@portal.example', 'https://portal.example?token=x',
                      'https://portal.example#hash', 'https://portal.example:wrong'):
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                parse_cors_origins(value, production=True)

    def test_exact_origins_are_trimmed_and_deduplicated(self):
        self.assertEqual(parse_cors_origins(
            ' https://portal.example/,https://portal.example, https://otro.example ', True),
            ['https://portal.example', 'https://otro.example', 'https://localhost'])

    def test_local_defaults_remain_available(self):
        self.assertEqual(parse_cors_origins(None),
                         ['http://localhost:5173', 'http://127.0.0.1:5173', 'https://localhost'])
