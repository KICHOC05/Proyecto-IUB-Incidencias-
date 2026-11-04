"""Lectura publica minima del QR, sin habilitar el CRUD administrativo."""
import asyncio
from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import uuid4
import psycopg2
from app.api import rutas_qr_ubicacion
from app.repositories.qr_ubicacion_repo import QrUbicacionRepository, QrUnavailableError
from app.repositories.catalogo_repo import CatalogNotFoundError
import test_usuarios_permisos as fixtures


def context():
    return dict(qr_public_id=uuid4(), ubicacion_public_id=uuid4(), edificio_public_id=uuid4(), ubicacion_codigo='LAB-201', ubicacion_nombre='Laboratorio de Sistemas', edificio_nombre='Edificio A', piso='2', tipo='Laboratorio')


class QrScanTests(TestCase):
    def test_public_context_does_not_require_session_and_excludes_private_data(self):
        data = context()
        with patch.object(rutas_qr_ubicacion._REPOSITORY, 'scan_context', return_value=data):
            status, body = asyncio.run(fixtures.http_request('GET', f"/api/v1/qr/{data['qr_public_id']}/contexto"))
        self.assertEqual(status, 200)
        self.assertEqual(set(body), set(data))
        self.assertNotIn('creado_por_public_id', body)
        self.assertNotIn('id', body)

    def test_expired_missing_and_unavailable_database(self):
        for error, expected in [(QrUnavailableError(), 410), (CatalogNotFoundError(), 404), (psycopg2.OperationalError(), 503)]:
            with self.subTest(error=type(error).__name__), patch.object(rutas_qr_ubicacion._REPOSITORY, 'scan_context', side_effect=error):
                status, _ = asyncio.run(fixtures.http_request('GET', f'/api/v1/qr/{uuid4()}/contexto'))
                self.assertEqual(status, expected)

    def test_inactive_or_expired_qr_does_not_return_prefill_data(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = {**context(), 'vigente': False}
        with patch('app.core.database.get_connection', return_value=connection):
            with self.assertRaises(QrUnavailableError):
                QrUbicacionRepository().scan_context(uuid4())
        connection.commit.assert_not_called()

    def test_valid_qr_removes_internal_validity_flag(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = {**context(), 'vigente': True}
        with patch('app.core.database.get_connection', return_value=connection):
            result = QrUbicacionRepository().scan_context(uuid4())
        self.assertNotIn('vigente', result)
        self.assertEqual(result['ubicacion_codigo'], 'LAB-201')
