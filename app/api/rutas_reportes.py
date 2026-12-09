"""Reportes de incidencias: consulta, PDF, Excel y envio por Brevo."""
import logging
from contextlib import contextmanager
from datetime import date, datetime, timezone
from uuid import UUID

import psycopg2
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import ValidationError

from app.api.dependencies import require_admin_permission
from app.core.database import database_error_message
from app.core.reportes_config import max_export_rows
from app.models.reporte import (
    DireccionOrden, OrdenReporte, ReporteCorreoRequest, ReporteCorreoResponse,
    ReporteFiltros, ReporteListaQuery, ReporteListaResponse, ReporteOpcionesResponse,
)
from app.repositories.reporte_repo import ReporteFiltroInvalidoError, ReporteRepository
from app.services.reporte_correo import (
    ReporteCorreoConfigError, ReporteCorreoError, send_report_email,
)
from app.services.reporte_excel import generate_excel
from app.services.reporte_pdf import generate_pdf
from app.services.reporte_utils import build_filename

logger = logging.getLogger(__name__)
router = APIRouter(prefix='/reportes', tags=['Reportes'], responses={
    401: {'description': 'Autenticacion requerida'},
    403: {'description': 'Rol administrador o permiso INCIDENCIAS.leer insuficiente'},
    422: {'description': 'Filtros o solicitud invalidos'},
    503: {'description': 'PostgreSQL o servicio de correo no disponible'},
})
_REPOSITORY = ReporteRepository()
_REPORTS_PERMISSION = require_admin_permission('leer', 'INCIDENCIAS')


@contextmanager
def report_errors():
    try:
        yield
    except ReporteFiltroInvalidoError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except psycopg2.Error as exc:
        logger.error('Error al consultar reportes: %s', database_error_message(exc))
        raise HTTPException(
            status_code=503, detail='No fue posible consultar las incidencias en PostgreSQL'
        ) from exc


def _document(formato: str, filtros: ReporteFiltros, current_user: dict) -> tuple[dict, str, bytes]:
    """Genera un documento desde filtros validados; nunca desde rutas del cliente."""
    limit = max_export_rows()
    with report_errors():
        _REPOSITORY.validate_filters(filtros)
        labels = _REPOSITORY.filter_labels(filtros)
        data = _REPOSITORY.export(filtros, limit=limit)
    if data['exceeded']:
        raise HTTPException(
            status_code=413,
            detail=(
                f'El reporte supera el limite de {limit} registros. '
                'Reduce el rango de fechas o aplica mas filtros.'
            ),
        )
    generated_at = datetime.now(timezone.utc)
    filename = build_filename(formato, generated_at)
    content = generate_pdf(
        items=data['items'], resumen=data['resumen'], filtros=filtros, labels=labels,
        current_user=current_user, generated_at=generated_at,
    ) if formato == 'pdf' else generate_excel(
        items=data['items'], resumen=data['resumen'], filtros=filtros, labels=labels,
        current_user=current_user, generated_at=generated_at,
    )
    return data, filename, content


def _attachment_response(filename: str, content: bytes, media_type: str,
                        total: int) -> StreamingResponse:
    return StreamingResponse(
        iter([content]), media_type=media_type,
        headers={
            'Content-Disposition': f'attachment; filename="{filename}"',
            'Content-Length': str(len(content)),
            'X-Total-Registros': str(total),
        },
    )


def report_list_params(
    fecha_inicial: date = Query(...),
    fecha_final: date = Query(...),
    categoria_public_id: UUID | None = Query(default=None),
    estado_incidencia_public_id: UUID | None = Query(default=None),
    prioridad_public_id: UUID | None = Query(default=None),
    edificio_public_id: UUID | None = Query(default=None),
    ubicacion_public_id: UUID | None = Query(default=None),
    reportado_por_public_id: UUID | None = Query(default=None),
    folio: str | None = Query(default=None, min_length=1, max_length=30),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1),
    orden: OrdenReporte = Query(default='creado'),
    direccion: DireccionOrden = Query(default='desc'),
) -> ReporteListaQuery:
    """Convierte los parametros HTTP en el modelo con validacion de rango."""
    try:
        return ReporteListaQuery(
            fecha_inicial=fecha_inicial, fecha_final=fecha_final,
            categoria_public_id=categoria_public_id,
            estado_incidencia_public_id=estado_incidencia_public_id,
            prioridad_public_id=prioridad_public_id,
            edificio_public_id=edificio_public_id,
            ubicacion_public_id=ubicacion_public_id,
            reportado_por_public_id=reportado_por_public_id,
            folio=folio, page=page, page_size=page_size,
            orden=orden, direccion=direccion,
        )
    except ValidationError as exc:
        detail = '; '.join(error['msg'] for error in exc.errors())
        raise HTTPException(status_code=422, detail=detail) from exc


@router.get('/incidencias', response_model=ReporteListaResponse)
def list_incident_reports(
    params: ReporteListaQuery = Depends(report_list_params),
    current_user: dict = Depends(_REPORTS_PERMISSION),
):
    """Vista previa paginada con filtros obligatorios de periodo."""
    with report_errors():
        _REPOSITORY.validate_filters(params)
        return _REPOSITORY.list(
            params, page=params.page, page_size=params.page_size,
            orden=params.orden, direccion=params.direccion,
        )


@router.get('/opciones', response_model=ReporteOpcionesResponse)
def report_options(current_user: dict = Depends(_REPORTS_PERMISSION)):
    """Catalogos activos realmente disponibles para filtrar."""
    with report_errors():
        return _REPOSITORY.options()


@router.post('/incidencias/pdf')
def download_pdf(
    filtros: ReporteFiltros,
    current_user: dict = Depends(_REPORTS_PERMISSION),
):
    data, filename, content = _document('pdf', filtros, current_user)
    return _attachment_response(filename, content, 'application/pdf', data['total'])


@router.post('/incidencias/excel')
def download_excel(
    filtros: ReporteFiltros,
    current_user: dict = Depends(_REPORTS_PERMISSION),
):
    data, filename, content = _document('excel', filtros, current_user)
    return _attachment_response(
        filename, content,
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        data['total'],
    )


@router.post('/incidencias/enviar-correo', response_model=ReporteCorreoResponse)
def send_report_by_email(
    request: ReporteCorreoRequest,
    current_user: dict = Depends(_REPORTS_PERMISSION),
):
    """Genera el reporte en el servidor y lo adjunta al correo indicado.

    FastAPI ejecuta esta ruta sincrona en su threadpool, por lo que ni la
    generacion del archivo ni el envio HTTPS a Brevo bloquean el event loop.
    """
    data, filename, content = _document(request.formato, request.filtros, current_user)
    try:
        recipient = send_report_email(
            destinatario=str(request.destinatario), asunto=request.asunto,
            mensaje=request.mensaje, formato=request.formato,
            filename=filename, content=content,
        )
    except ReporteCorreoConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ReporteCorreoError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return ReporteCorreoResponse(
        mensaje='Reporte enviado correctamente',
        destinatario=recipient, formato=request.formato,
        total_registros=data['total'], nombre_archivo=filename,
    )
