"""Pruebas del modulo de reportes sin escribir en la base real."""
import asyncio
import base64
import json
import os
from datetime import date, datetime, timezone
from io import BytesIO
from unittest import TestCase
from unittest.mock import MagicMock, patch
from urllib.parse import urlencode
from uuid import uuid4

import psycopg2
import requests
from app.api import dependencies, rutas_reportes
from app.core.security import create_access_token
from app.models.reporte import ReporteCorreoRequest, ReporteFiltros, ReporteListaQuery
from app.repositories.reporte_repo import ReporteFiltroInvalidoError
from app.services.reporte_correo import (
    ReporteCorreoConfigError, ReporteCorreoError, send_report_email,
)
from openpyxl import load_workbook
from pydantic import ValidationError
import test_usuarios_permisos as fixtures
from main import app


async def raw_request(method, path, *, payload=None, token=None, query=None):
    body = b''
    headers = []
    if payload is not None:
        body = json.dumps(payload).encode()
        headers.append((b'content-type', b'application/json'))
    if token:
        headers.append((b'authorization', f'Bearer {token}'.encode()))
    headers.append((b'content-length', str(len(body)).encode()))
    messages = []
    body_sent = False

    async def receive():
        nonlocal body_sent
        if not body_sent:
            body_sent = True
            return {'type': 'http.request', 'body': body, 'more_body': False}
        await asyncio.Event().wait()

    async def send(message):
        messages.append(message)

    await app(
        {
            'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1',
            'scheme': 'http', 'method': method, 'path': path,
            'raw_path': path.encode(), 'query_string': urlencode(query or {}).encode(),
            'root_path': '', 'server': ('127.0.0.1', 8000),
            'client': ('127.0.0.1', 12345), 'headers': headers,
        }, receive, send,
    )
    start = next(item for item in messages if item['type'] == 'http.response.start')
    headers = {key.decode().lower(): value.decode() for key, value in start['headers']}
    body = b''.join(item.get('body', b'') for item in messages
                    if item['type'] == 'http.response.body')
    return start['status'], headers, body


def json_body(body):
    return json.loads(body.decode('utf-8'))


def sample_item(**extra):
    return {
        'folio': 'IUB-DEMO-001', 'titulo': 'Luminaria averiada',
        'descripcion': 'No enciende la luz del laboratorio.',
        'fecha_registro': datetime(2026, 1, 15, 14, 30, tzinfo=timezone.utc),
        'categoria': 'Electricidad', 'estado': 'Abierta', 'prioridad': 'Alta',
        'edificio': 'Bloque A', 'ubicacion': 'A-201 - Laboratorio', 'piso': '2',
        'tipo': 'Laboratorio', 'reportado_por': 'Ana Perez',
        'reportado_por_correo': 'ana@example.com', **extra,
    }


def sample_summary(total=1):
    return {
        'total': total,
        'por_estado': [{'nombre': 'Abierta', 'total': total}],
        'por_categoria': [{'nombre': 'Electricidad', 'total': total}],
        'por_prioridad': [{'nombre': 'Alta', 'total': total}],
    }


class ReportModelTests(TestCase):
    def filters(self, **extra):
        return {'fecha_inicial': '2026-01-01', 'fecha_final': '2026-01-31', **extra}

    def test_required_range_rejects_inverted_dates_and_excessive_span(self):
        with self.assertRaises(ValidationError):
            ReporteFiltros(**self.filters(fecha_inicial='2026-02-01'))
        with self.assertRaises(ValidationError):
            ReporteFiltros(fecha_inicial='2020-01-01', fecha_final='2022-01-01')

    def test_unknown_fields_and_oversized_preview_are_rejected(self):
        with self.assertRaises(ValidationError):
            ReporteFiltros(**self.filters(public_id=str(uuid4())))
        with self.assertRaises(ValidationError):
            ReporteListaQuery(**self.filters(page_size=101))

    def test_email_recipient_format_is_validated(self):
        with self.assertRaises(ValidationError):
            ReporteCorreoRequest(
                destinatario='no-es-correo', asunto='Reporte', mensaje='Adjunto',
                formato='pdf', filtros=self.filters(),
            )


class ReportEndpointTests(TestCase):
    def setUp(self):
        self.user = fixtures.public_user(
            usuario_id=42, roles=[{'codigo': 'ADMINISTRADOR', 'nombre': 'Administrador'}],
        )
        self.token = create_access_token(self.user['public_id'])
        self.enterContext(patch.object(
            dependencies._USER_REPOSITORY, 'get_authenticated_context', return_value=self.user,
        ))
        self.permission = self.enterContext(patch.object(
            dependencies._USER_REPOSITORY, 'has_permission', return_value=True,
        ))

    def filters(self, **extra):
        return {'fecha_inicial': '2026-01-01', 'fecha_final': '2026-01-31', **extra}

    def preview(self, query, token='default'):
        token = self.token if token == 'default' else token
        return asyncio.run(raw_request(
            'GET', '/api/v1/reportes/incidencias', token=token, query=query,
        ))

    def export(self, formato, payload, token='default'):
        token = self.token if token == 'default' else token
        return asyncio.run(raw_request(
            'POST', f'/api/v1/reportes/incidencias/{formato}', token=token, payload=payload,
        ))

    def arm_export(self, *, items=None, total=None, exceeded=False, labels=None):
        items = [sample_item()] if items is None else items
        total = len(items) if total is None else total
        patches = [
            patch.object(rutas_reportes._REPOSITORY, 'validate_filters'),
            patch.object(rutas_reportes._REPOSITORY, 'filter_labels', return_value=labels or []),
            patch.object(rutas_reportes._REPOSITORY, 'export', return_value={
                'items': items, 'total': total, 'resumen': sample_summary(len(items)),
                'exceeded': exceeded,
            }),
        ]
        for item in patches:
            self.enterContext(item)

    def test_1_preview_without_optional_filters_is_paginated_and_descriptive(self):
        with patch.object(rutas_reportes._REPOSITORY, 'validate_filters'), \
             patch.object(rutas_reportes._REPOSITORY, 'list', return_value={
                 'items': [sample_item()], 'total': 1, 'page': 1, 'page_size': 20,
                 'resumen': sample_summary(),
             }) as listing:
            status, _, body = self.preview(self.filters())
        self.assertEqual(status, 200, body)
        data = json_body(body)
        self.assertEqual(data['total'], 1)
        self.assertEqual(data['items'][0]['folio'], 'IUB-DEMO-001')
        self.assertNotIn('public_id', data['items'][0])
        self.assertEqual(listing.call_args.kwargs['page'], 1)

    def test_2_date_range_is_required_and_forwarded_as_dates(self):
        status, _, body = self.preview({'fecha_final': '2026-01-31'})
        self.assertEqual(status, 422, body)
        status, _, _ = self.preview({'fecha_inicial': '2026-02-01', 'fecha_final': '2026-01-01'})
        self.assertEqual(status, 422)
        status, _, _ = self.export('pdf', {
            'fecha_inicial': '2026-02-01', 'fecha_final': '2026-01-01',
        })
        self.assertEqual(status, 422)
        with patch.object(rutas_reportes._REPOSITORY, 'validate_filters'), \
             patch.object(rutas_reportes._REPOSITORY, 'list', return_value={
                 'items': [], 'total': 0, 'page': 1, 'page_size': 20,
                 'resumen': sample_summary(0),
             }) as listing:
            status, _, _ = self.preview(self.filters())
        self.assertEqual(status, 200)
        model = listing.call_args.args[0]
        self.assertEqual(model.fecha_inicial, date(2026, 1, 1))
        self.assertEqual(model.fecha_final, date(2026, 1, 31))

    def test_3_preview_combines_category_and_state_filters(self):
        categoria, estado = uuid4(), uuid4()
        with patch.object(rutas_reportes._REPOSITORY, 'validate_filters') as validate, \
             patch.object(rutas_reportes._REPOSITORY, 'list', return_value={
                 'items': [sample_item()], 'total': 1, 'page': 1, 'page_size': 20,
                 'resumen': sample_summary(),
             }) as listing:
            status, _, body = self.preview(self.filters(
                categoria_public_id=str(categoria), estado_incidencia_public_id=str(estado),
            ))
        self.assertEqual(status, 200, body)
        model = listing.call_args.args[0]
        self.assertEqual(model.categoria_public_id, categoria)
        self.assertEqual(model.estado_incidencia_public_id, estado)
        validate.assert_called_once()

    def test_4_invalid_filters_are_rejected_without_querying(self):
        with patch.object(rutas_reportes._REPOSITORY, 'validate_filters',
                          side_effect=ReporteFiltroInvalidoError('Filtros inexistentes: categoria')), \
             patch.object(rutas_reportes._REPOSITORY, 'list') as listing:
            status, _, body = self.preview(self.filters(categoria_public_id=str(uuid4())))
        self.assertEqual(status, 422, body)
        self.assertIn('inexistentes', json_body(body)['detail'])
        listing.assert_not_called()

    def test_5_database_error_is_informative_without_leaking_details(self):
        with patch.object(rutas_reportes._REPOSITORY, 'validate_filters'), \
             patch.object(rutas_reportes._REPOSITORY, 'list',
                          side_effect=psycopg2.OperationalError('password=secreto')):
            status, _, body = self.preview(self.filters())
        self.assertEqual(status, 503)
        self.assertNotIn('secreto', body.decode())

    def test_6_unauthenticated_user_is_rejected(self):
        status, _, _ = self.preview(self.filters(), token=None)
        self.assertEqual(status, 401)

    def test_7_non_admin_or_revoked_permission_is_forbidden(self):
        for roles, permission in [
            ([{'codigo': 'DOCENTE', 'nombre': 'Docente'}], True),
            ([{'codigo': 'ADMINISTRADOR', 'nombre': 'Administrador'}], False),
        ]:
            self.user['roles'] = roles
            self.permission.return_value = permission
            status, _, _ = self.preview(self.filters())
            self.assertEqual(status, 403)
            self.permission.return_value = True
        self.user['roles'] = [{'codigo': 'ADMINISTRADOR', 'nombre': 'Administrador'}]

    def test_8_pdf_is_generated_and_downloaded(self):
        self.arm_export(labels=['Categoria: Electricidad'])
        status, headers, body = self.export('pdf', self.filters())
        self.assertEqual(status, 200, body[:200])
        self.assertEqual(headers['content-type'], 'application/pdf')
        self.assertIn('.pdf', headers['content-disposition'])
        self.assertEqual(headers['x-total-registros'], '1')
        self.assertTrue(body.startswith(b'%PDF'))

    def test_9_excel_is_generated_with_professional_sheet(self):
        self.arm_export()
        status, headers, body = self.export('excel', self.filters())
        self.assertEqual(status, 200, body[:200])
        self.assertIn('spreadsheetml.sheet', headers['content-type'])
        self.assertIn('.xlsx', headers['content-disposition'])
        workbook = load_workbook(BytesIO(body))
        sheet = workbook['Reporte de incidencias']
        self.assertEqual(sheet['A1'].value, 'Sistema de Gestión de Incidencias IUB')
        self.assertIsNotNone(sheet.freeze_panes)
        self.assertIsNotNone(sheet.auto_filter.ref)
        values = [cell.value for row in sheet.iter_rows() for cell in row]
        self.assertIn('IUB-DEMO-001', values)

    def test_10_report_without_results_still_generates_a_document(self):
        self.arm_export(items=[], total=0)
        status, headers, body = self.export('pdf', self.filters())
        self.assertEqual(status, 200)
        self.assertEqual(headers['x-total-registros'], '0')
        self.assertTrue(body.startswith(b'%PDF'))

    def test_11_email_success_attaches_server_generated_file(self):
        self.arm_export()
        with patch.object(rutas_reportes, 'send_report_email',
                          return_value='ana@example.com') as sender:
            payload = {
                'destinatario': 'ana@example.com', 'asunto': 'Reporte IUB',
                'mensaje': 'Adjunto el reporte solicitado.', 'formato': 'pdf',
                'filtros': self.filters(),
            }
            status, _, body = asyncio.run(raw_request(
                'POST', '/api/v1/reportes/incidencias/enviar-correo',
                token=self.token, payload=payload,
            ))
        self.assertEqual(status, 200, body)
        self.assertEqual(json_body(body)['total_registros'], 1)
        self.assertTrue(sender.call_args.kwargs['filename'].endswith('.pdf'))
        self.assertTrue(sender.call_args.kwargs['content'].startswith(b'%PDF'))
        self.assertNotIn('fecha_inicial', sender.call_args.kwargs)

    def test_12_email_failure_returns_502_without_secrets(self):
        self.arm_export()
        with patch.object(
            rutas_reportes, 'send_report_email',
            side_effect=ReporteCorreoError('No fue posible enviar el correo'),
        ):
            status, _, body = asyncio.run(raw_request(
                'POST', '/api/v1/reportes/incidencias/enviar-correo', token=self.token,
                payload={
                    'destinatario': 'ana@example.com', 'asunto': 'Reporte',
                    'mensaje': 'Adjunto', 'formato': 'excel', 'filtros': self.filters(),
                },
            ))
        self.assertEqual(status, 502)
        self.assertNotIn('password', body.decode().lower())

    def test_13_export_limit_returns_clear_error_without_building_file(self):
        self.arm_export(exceeded=True, total=6000)
        with patch.object(rutas_reportes, 'generate_pdf') as pdf:
            status, _, body = self.export('pdf', self.filters())
        self.assertEqual(status, 413, body)
        self.assertIn('limite', json_body(body)['detail'])
        pdf.assert_not_called()

    def test_14_documents_do_not_include_internal_ids(self):
        internal_id = str(uuid4())
        self.arm_export(items=[sample_item(public_id=internal_id, usuario_id=42)])
        _, _, pdf_body = self.export('pdf', self.filters())
        _, _, xlsx_body = self.export('excel', self.filters())
        self.assertNotIn(internal_id.encode(), pdf_body)
        workbook = load_workbook(BytesIO(xlsx_body))
        values = [str(cell.value) for row in workbook.active.iter_rows() for cell in row
                  if cell.value is not None]
        self.assertFalse(any(internal_id in value for value in values))
        self.assertNotIn('usuario_id', ' '.join(values))


class BrevoServiceTests(TestCase):
    def configuration(self):
        return {
            'BREVO_API_KEY': 'clave-de-prueba',
            'BREVO_SENDER_EMAIL': 'reportes@example.com',
            'BREVO_SENDER_NAME': 'Reportes IUB',
            'BREVO_TIMEOUT': '5',
        }

    def test_service_sends_attachment_and_uses_configured_sender(self):
        response = MagicMock(status_code=201)
        with patch.dict(os.environ, self.configuration(), clear=False), \
             patch('app.services.reporte_correo.requests.post',
                   return_value=response) as post:
            recipient = send_report_email(
                destinatario='destino@example.com', asunto='Reporte IUB',
                mensaje='Adjunto', formato='excel',
                filename='reporte.xlsx', content=b'PK-contenido',
            )
        self.assertEqual(recipient, 'destino@example.com')
        _, kwargs = post.call_args
        self.assertEqual(kwargs['headers']['api-key'], 'clave-de-prueba')
        self.assertEqual(
            kwargs['json']['sender'],
            {'name': 'Reportes IUB', 'email': 'reportes@example.com'},
        )
        self.assertEqual(kwargs['json']['to'], [{'email': 'destino@example.com'}])
        self.assertEqual(kwargs['json']['textContent'], 'Adjunto')
        self.assertEqual(kwargs['timeout'], 5)
        attachment = kwargs['json']['attachment'][0]
        self.assertEqual(attachment['name'], 'reporte.xlsx')
        self.assertEqual(base64.b64decode(attachment['content']), b'PK-contenido')

    def test_service_reports_api_failure_without_exposing_details(self):
        response = MagicMock(status_code=401)
        with patch.dict(os.environ, self.configuration(), clear=False), \
             patch('app.services.reporte_correo.requests.post',
                   return_value=response):
            with self.assertRaises(ReporteCorreoError) as context:
                send_report_email(
                    destinatario='destino@example.com', asunto='Reporte',
                    mensaje='Adjunto', formato='pdf', filename='r.pdf', content=b'%PDF',
                )
        self.assertNotIn('clave-de-prueba', str(context.exception))

    def test_service_reports_network_failure_without_exposing_details(self):
        with patch.dict(os.environ, self.configuration(), clear=False), \
             patch('app.services.reporte_correo.requests.post',
                   side_effect=requests.RequestException(
                       'connection refused api-key=secreto',
                   )):
            with self.assertRaises(ReporteCorreoError) as context:
                send_report_email(
                    destinatario='destino@example.com', asunto='Reporte',
                    mensaje='Adjunto', formato='pdf', filename='r.pdf', content=b'%PDF',
                )
        self.assertNotIn('secreto', str(context.exception))

    def test_service_rejects_oversized_attachment(self):
        with patch.dict(os.environ, self.configuration(), clear=False):
            with self.assertRaises(ReporteCorreoError) as context:
                send_report_email(
                    destinatario='destino@example.com', asunto='Reporte',
                    mensaje='Adjunto', formato='pdf', filename='r.pdf',
                    content=b'x' * (4 * 1024 * 1024),
                )
        self.assertIn('limite', str(context.exception))

    def test_missing_configuration_is_reported_as_service_unavailable(self):
        with patch.dict(
            os.environ,
            {'BREVO_API_KEY': '', 'BREVO_SENDER_EMAIL': ''},
            clear=False,
        ):
            with self.assertRaises(ReporteCorreoConfigError):
                send_report_email(
                    destinatario='destino@example.com', asunto='Reporte',
                    mensaje='Adjunto', formato='pdf', filename='r.pdf', content=b'%PDF',
                )


class ReportOptionsTests(TestCase):
    def test_options_returns_active_catalogs(self):
        user = fixtures.public_user(
            usuario_id=42, roles=[{'codigo': 'ADMINISTRADOR', 'nombre': 'Administrador'}],
        )
        token = create_access_token(user['public_id'])
        option = {'public_id': str(uuid4()), 'codigo': 'A', 'nombre': 'Abierta',
                  'nivel': None, 'edificio_nombre': None}
        with patch.object(dependencies._USER_REPOSITORY, 'get_authenticated_context',
                          return_value=user), \
             patch.object(dependencies._USER_REPOSITORY, 'has_permission', return_value=True), \
             patch.object(rutas_reportes._REPOSITORY, 'options', return_value={
                 'estados': [option], 'categorias': [option], 'prioridades': [option],
                 'edificios': [option], 'ubicaciones': [option],
             }):
            status, _, body = asyncio.run(raw_request(
                'GET', '/api/v1/reportes/opciones', token=token,
            ))
        self.assertEqual(status, 200, body)
        self.assertEqual(set(json_body(body)), {
            'estados', 'categorias', 'prioridades', 'edificios', 'ubicaciones',
        })
