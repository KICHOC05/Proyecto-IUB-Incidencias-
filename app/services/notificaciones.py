"""Cola transaccional y entrega idempotente a Express; sin HTTP al crear."""
import asyncio
from contextlib import asynccontextmanager
import json
import logging
import os
import threading
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from app.core.database import connection_scope, database_error_message

logger = logging.getLogger(__name__)


def enabled():
    return os.getenv('AUX_NOTIFICATIONS_ENABLED', 'false').strip().lower() == 'true'


def enqueue_incident(cursor, incident):
    if not enabled():
        return
    cursor.execute('''SELECT DISTINCT u.public_id FROM public.usuarios u
        JOIN public.usuario_rol ur ON ur.usuario_id = u.id
        JOIN public.roles r ON r.id = ur.rol_id
        WHERE u.estado AND ur.estado AND r.estado AND r.codigo = 'ADMINISTRADOR'
          AND u.public_id <> %s
          AND EXISTS (SELECT 1 FROM public.usuario_rol ur2
            JOIN public.roles r2 ON r2.id = ur2.rol_id
            JOIN public.moduloxrol mr ON mr.rol_id = r2.id
            JOIN public.modulos m ON m.id = mr.modulo_id
            WHERE ur2.usuario_id = u.id AND ur2.estado AND r2.estado AND mr.estado AND m.estado
              AND m.codigo = 'INCIDENCIAS' AND mr.puede_leer)''',
        (str(incident['reportado_por_public_id']),))
    recipients = [{'usuario_public_id': str(incident['reportado_por_public_id']), 'tipo': 'PERSONAL'}]
    recipients += [{'usuario_public_id': str(row['public_id']), 'tipo': 'ADMINISTRADOR'} for row in cursor.fetchall()]
    event = {'evento_public_id': str(incident['public_id']), 'incidencia_public_id': str(incident['public_id']),
             'folio': incident['folio'], 'titulo': incident['titulo'],
             'ubicacion_nombre': incident['ubicacion_nombre'], 'prioridad_nombre': incident['prioridad_nombre'],
             'destinatarios': recipients}
    cursor.execute('''INSERT INTO public.notificacion_outbox (incidencia_public_id, payload)
        VALUES (%s, %s::jsonb) ON CONFLICT (incidencia_public_id) DO NOTHING''',
        (str(incident['public_id']), json.dumps(event, ensure_ascii=False)))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def deliver(event):
    origin = os.getenv('AUX_API_URL', 'http://127.0.0.1:3000').rstrip('/')
    parts = urlsplit(origin)
    key = os.getenv('AUX_SERVICE_KEY', '')
    if parts.scheme not in ('http', 'https') or not parts.netloc or parts.username or parts.password or parts.path or parts.query or parts.fragment or len(key) < 32:
        return 'CONFIGURACION_INCOMPLETA'
    request = Request(origin + '/api/v1/aux/interno/eventos/incidencia-creada',
                      data=json.dumps(event, ensure_ascii=False).encode(), method='POST',
                      headers={'Content-Type': 'application/json', 'X-Aux-Service-Key': key})
    try:
        with build_opener(NoRedirect()).open(request, timeout=5) as response:
            return None if response.status in (200, 201) else 'AUX_HTTP_' + str(response.status)
    except HTTPError as exc:
        return 'AUX_HTTP_' + str(exc.code)
    except (URLError, TimeoutError, OSError):
        return 'AUX_NO_DISPONIBLE'


def dispatch_batch(limit=10):
    with connection_scope() as connection:
        with connection.cursor() as cursor:
            cursor.execute('''SELECT incidencia_public_id, payload, intentos FROM public.notificacion_outbox
                WHERE entregado_en IS NULL AND disponible_desde <= clock_timestamp()
                ORDER BY creado LIMIT %s FOR UPDATE SKIP LOCKED''', (limit,))
            rows = cursor.fetchall()
            for row in rows:
                error = deliver(row['payload'])
                if error is None:
                    cursor.execute('''UPDATE public.notificacion_outbox SET entregado_en = clock_timestamp(),
                        intentos = intentos + 1, ultimo_error_codigo = NULL WHERE incidencia_public_id = %s''',
                        (str(row['incidencia_public_id']),))
                else:
                    delay = min(300, 2 ** min(row['intentos'] + 1, 9))
                    cursor.execute('''UPDATE public.notificacion_outbox SET intentos = intentos + 1,
                        ultimo_error_codigo = %s, disponible_desde = clock_timestamp() + %s * INTERVAL '1 second'
                        WHERE incidencia_public_id = %s''', (error, delay, str(row['incidencia_public_id'])))
        connection.commit()
    return len(rows)


def _run(stop):
    while not stop.is_set():
        try:
            count = dispatch_batch()
        except Exception as exc:
            logger.error('Cola de notificaciones no disponible: %s', database_error_message(exc))
            count = 0
        stop.wait(1 if count else 10)


@asynccontextmanager
async def notification_lifespan(app):
    stop = threading.Event()
    worker = None
    if enabled():
        worker = threading.Thread(target=_run, args=(stop,), name='iub-notificaciones', daemon=True)
        worker.start()
    try:
        yield
    finally:
        stop.set()
        if worker:
            await asyncio.to_thread(worker.join, 6)
