"""Pruebas del Secure Embed de Power BI sin llamar a servicios de Microsoft."""
import asyncio
import os
from unittest import TestCase
from unittest.mock import patch

from app.api import dependencies
from app.core.security import create_access_token
import test_usuarios_permisos as fixtures

WORKSPACE_ID = '0d9079f6-aec5-4870-87eb-59dce3ddf463'
REPORT_ID = '08f9916d-6927-472e-a88a-f052737fc78c'
TENANT_ID = '1e9aabe8-67f8-4f1c-a329-a754e92499ae'
EMBED_URL = (
    'https://app.powerbi.com/reportEmbed?reportId='
    '08f9916d-6927-472e-a88a-f052737fc78c&autoAuth=true&ctid='
    '1e9aabe8-67f8-4f1c-a329-a754e92499ae'
)
CONFIG_ENV = {
    'POWERBI_WORKSPACE_ID': WORKSPACE_ID,
    'POWERBI_REPORT_ID': REPORT_ID,
    'POWERBI_TENANT_ID': TENANT_ID,
    'POWERBI_EMBED_URL': EMBED_URL,
}


def request(*, token=None):
    return asyncio.run(fixtures.http_request(
        'GET', '/api/v1/powerbi/embed-config', token=token,
    ))


class PowerBiEndpointTests(TestCase):
    def setUp(self):
        self.user = fixtures.public_user(
            usuario_id=42, roles=[{'codigo': 'ADMINISTRADOR', 'nombre': 'Administrador'}],
        )
        self.token = create_access_token(self.user['public_id'])
        self.enterContext(patch.object(
            dependencies._USER_REPOSITORY, 'get_authenticated_context',
            return_value=self.user,
        ))
        self.permission = self.enterContext(patch.object(
            dependencies._USER_REPOSITORY, 'has_permission', return_value=True,
        ))

    def test_anonymous_user_gets_401_before_any_configuration_is_read(self):
        status, body = request(token=None)
        self.assertEqual(status, 401)
        self.assertIn('credenciales', body['detail'].lower())

    def test_non_admin_roles_are_forbidden_even_with_module_read(self):
        self.permission.return_value = True
        for role in ['ESTUDIANTE', 'DOCENTE', 'RESPONSABLE']:
            self.user['roles'] = [{'codigo': role, 'nombre': role}]
            with patch.dict(os.environ, CONFIG_ENV, clear=False):
                status, body = request(token=self.token)
            self.assertEqual(status, 403, body)
        self.user['roles'] = [{'codigo': 'ADMINISTRADOR', 'nombre': 'Administrador'}]

    def test_admin_with_incidence_read_permission_receives_only_public_config(self):
        with patch.dict(os.environ, CONFIG_ENV, clear=False):
            status, body = request(token=self.token)
        self.assertEqual(status, 200, body)
        self.assertEqual(set(body), {'report_id', 'workspace_id', 'tenant_id', 'embed_url'})
        self.assertEqual(body['workspace_id'], WORKSPACE_ID)
        self.assertEqual(body['report_id'], REPORT_ID)
        self.assertEqual(body['tenant_id'], TENANT_ID)
        self.assertEqual(body['embed_url'], EMBED_URL)
        self.permission.assert_called_with(
            user_id=42, module_code='INCIDENCIAS', permission='leer',
        )

    def test_admin_without_read_permission_gets_403(self):
        self.permission.return_value = False
        with patch.dict(os.environ, CONFIG_ENV, clear=False):
            status, body = request(token=self.token)
        self.assertEqual(status, 403, body)

    def test_each_missing_variable_returns_503_without_leaking_configuration(self):
        for missing in CONFIG_ENV:
            with patch.dict(os.environ, {**CONFIG_ENV, missing: ''}, clear=False):
                status, body = request(token=self.token)
            self.assertEqual(status, 503, missing)
            self.assertNotIn(WORKSPACE_ID, str(body))
            self.assertNotIn(REPORT_ID, str(body))
            self.assertNotIn(EMBED_URL, str(body))

    def test_invalid_embed_url_is_rejected_as_unavailable(self):
        for url in [
            'http://app.powerbi.com/reportEmbed?reportId=' + REPORT_ID + '&ctid=' + TENANT_ID,
            'https://evil.example/reportEmbed?reportId=' + REPORT_ID + '&ctid=' + TENANT_ID,
            'https://app.powerbi.com/reportEmbed?reportId=' + REPORT_ID + '&ctid=' + WORKSPACE_ID,
        ]:
            with patch.dict(
                os.environ, {**CONFIG_ENV, 'POWERBI_EMBED_URL': url}, clear=False,
            ):
                status, body = request(token=self.token)
            self.assertEqual(status, 503, body)
            self.assertNotIn('evil.example', str(body))
