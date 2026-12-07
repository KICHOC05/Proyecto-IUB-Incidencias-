"""Generacion del PDF institucional de incidencias con ReportLab."""
from datetime import datetime, timezone
from html import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Image, LongTable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from app.core.reportes_config import logo_path
from app.services.reporte_utils import (
    applicant_name, distribution_text, filters_text, format_datetime, format_period,
)

_INSTITUTION = 'Sistema de Gestión de Incidencias IUB'
_HEADERS = [
    'Folio', 'Título', 'Descripción', 'Fecha', 'Categoría', 'Estado',
    'Prioridad', 'Edificio', 'Ubicación', 'Reportante',
]
_WIDTHS = [55, 82, 145, 55, 55, 58, 48, 62, 82, 78]


def _text(value) -> str:
    raw = '' if value is None else str(value)
    raw = ''.join(char for char in raw if char >= ' ' or char in '\n\t')
    return escape(raw, quote=False)


def _clip(value, limit: int) -> str:
    raw = '' if value is None else str(value).strip()
    return raw if len(raw) <= limit else raw[:limit - 1].rstrip() + '…'


def _styles():
    base = getSampleStyleSheet()
    return {
        'system': ParagraphStyle(
            'ReportSystem', parent=base['Normal'], fontName='Helvetica-Bold',
            fontSize=14, leading=17, alignment=TA_CENTER, textColor=colors.HexColor('#1F3864'),
        ),
        'title': ParagraphStyle(
            'ReportTitle', parent=base['Normal'], fontName='Helvetica-Bold',
            fontSize=17, leading=21, alignment=TA_CENTER, textColor=colors.HexColor('#1F3864'),
        ),
        'subtitle': ParagraphStyle(
            'ReportSubtitle', parent=base['Normal'], fontName='Helvetica',
            fontSize=9, leading=12, alignment=TA_CENTER, textColor=colors.HexColor('#44546A'),
        ),
        'section': ParagraphStyle(
            'ReportSection', parent=base['Normal'], fontName='Helvetica-Bold',
            fontSize=9.5, leading=12, textColor=colors.HexColor('#1F3864'),
        ),
        'meta': ParagraphStyle(
            'ReportMeta', parent=base['Normal'], fontName='Helvetica',
            fontSize=8.5, leading=11, textColor=colors.HexColor('#262626'),
        ),
        'meta_bold': ParagraphStyle(
            'ReportMetaBold', parent=base['Normal'], fontName='Helvetica-Bold',
            fontSize=8.5, leading=11, textColor=colors.HexColor('#1F3864'),
        ),
        'cell': ParagraphStyle(
            'ReportCell', parent=base['Normal'], fontName='Helvetica',
            fontSize=7.1, leading=8.7, alignment=TA_LEFT,
        ),
        'cell_center': ParagraphStyle(
            'ReportCellCenter', parent=base['Normal'], fontName='Helvetica',
            fontSize=7.1, leading=8.7, alignment=TA_CENTER,
        ),
        'header': ParagraphStyle(
            'ReportHeader', parent=base['Normal'], fontName='Helvetica-Bold',
            fontSize=7.2, leading=8.8, alignment=TA_CENTER, textColor=colors.white,
        ),
        'empty': ParagraphStyle(
            'ReportEmpty', parent=base['Normal'], fontName='Helvetica-Oblique',
            fontSize=9, leading=12, alignment=TA_CENTER, textColor=colors.HexColor('#595959'),
        ),
    }


class _NumberedCanvas(canvas.Canvas):
    """Dibuja el pie institucional y el total de paginas al cerrar el PDF."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(total)
            super().showPage()
        super().save()

    def _draw_footer(self, total: int):
        width, _ = self._pagesize
        self.saveState()
        self.setStrokeColor(colors.HexColor('#B4C6E7'))
        self.setLineWidth(0.5)
        self.line(18 * mm, 13 * mm, width - 18 * mm, 13 * mm)
        self.setFillColor(colors.HexColor('#44546A'))
        self.setFont('Helvetica', 7)
        self.drawString(18 * mm, 8.5 * mm, f'{_INSTITUTION} - Documento generado automáticamente')
        self.setFont('Helvetica-Bold', 7.5)
        self.drawRightString(width - 18 * mm, 8.5 * mm, f'Página {self._pageNumber} de {total}')
        self.restoreState()


def _header_story(styles, filtros, labels, current_user, resumen, generated_at) -> list:
    story = []
    path = logo_path()
    if path is not None:
        try:
            image = Image(str(path))
            ratio = image.imageHeight / image.imageWidth if image.imageWidth else 1
            image.drawWidth = 22 * mm
            image.drawHeight = 22 * mm * ratio
            story.append(image)
            story.append(Spacer(1, 2 * mm))
        except Exception:
            pass
    story.append(Paragraph(_INSTITUTION, styles['system']))
    story.append(Paragraph('Reporte de incidencias', styles['title']))
    story.append(Paragraph(
        'Informe descriptivo de incidencias registradas en el campus', styles['subtitle']
    ))
    story.append(Spacer(1, 4 * mm))

    data = [
        [Paragraph('Periodo consultado', styles['meta_bold']),
         Paragraph(format_period(filtros.fecha_inicial, filtros.fecha_final), styles['meta'])],
        [Paragraph('Fecha y hora de generación', styles['meta_bold']),
         Paragraph(format_datetime(generated_at), styles['meta'])],
        [Paragraph('Usuario solicitante', styles['meta_bold']),
         Paragraph(_text(applicant_name(current_user)), styles['meta'])],
        [Paragraph('Total de registros', styles['meta_bold']),
         Paragraph(str(resumen.get('total', 0)), styles['meta'])],
        [Paragraph('Filtros aplicados', styles['meta_bold']),
         Paragraph(_text(filters_text(labels)), styles['meta'])],
    ]
    meta = Table(data, colWidths=[42 * mm, 215 * mm])
    meta.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#EEF2F8')),
        ('BOX', (0, 0), (-1, -1), 0.4, colors.HexColor('#B4C6E7')),
        ('INNERGRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#D9E2F3')),
    ]))
    story.append(meta)
    distribution = distribution_text(resumen)
    if distribution:
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph('Resumen: ' + _text(distribution), styles['meta']))
    story.append(Spacer(1, 5 * mm))
    return story


def _table(items, styles):
    header = [Paragraph(_text(label), styles['header']) for label in _HEADERS]
    rows = [header]
    for item in items:
        rows.append([
            Paragraph(_text(item['folio']), styles['cell']),
            Paragraph(_text(_clip(item['titulo'], 120)), styles['cell']),
            Paragraph(_text(_clip(item['descripcion'], 240)), styles['cell']),
            Paragraph(format_datetime(item['fecha_registro']), styles['cell_center']),
            Paragraph(_text(item['categoria']), styles['cell']),
            Paragraph(_text(item['estado']), styles['cell']),
            Paragraph(_text(item['prioridad']), styles['cell']),
            Paragraph(_text(item['edificio']), styles['cell']),
            Paragraph(_text(item['ubicacion']), styles['cell']),
            Paragraph(_text(item['reportado_por']), styles['cell']),
        ])
    table = LongTable(rows, colWidths=_WIDTHS, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1F3864')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('GRID', (0, 0), (-1, -1), 0.35, colors.HexColor('#B4C6E7')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#EEF2F8')]),
        ('LEFTPADDING', (0, 0), (-1, -1), 3),
        ('RIGHTPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    return table


def generate_pdf(*, items, resumen, filtros, labels, current_user,
                 generated_at: datetime | None = None) -> bytes:
    """Construye el PDF en memoria; el solicitante nunca aporta rutas."""
    generated_at = generated_at or datetime.now(timezone.utc)
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=landscape(A4),
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=14 * mm, bottomMargin=18 * mm,
        title='Reporte de incidencias - IUB', author=_INSTITUTION,
        subject='Reporte descriptivo de incidencias',
    )
    styles = _styles()
    story = _header_story(styles, filtros, labels, current_user, resumen, generated_at)
    if items:
        story.append(_table(items, styles))
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph(
            f'Total de registros mostrados: {len(items)}', styles['section']
        ))
    else:
        story.append(Paragraph(
            'No se encontraron incidencias para el periodo y los filtros seleccionados.',
            styles['empty'],
        ))
    document.build(story, canvasmaker=_NumberedCanvas)
    return buffer.getvalue()
