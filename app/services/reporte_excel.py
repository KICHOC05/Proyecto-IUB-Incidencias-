"""Generacion del libro Excel (.xlsx) del reporte de incidencias."""
from datetime import datetime, timezone
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.services.reporte_utils import (
    applicant_name, filters_text, format_datetime, format_period, local_time,
)

_INSTITUTION = 'Sistema de Gestión de Incidencias IUB'
_HEADERS = [
    'Folio', 'Título', 'Descripción', 'Fecha', 'Categoría', 'Estado',
    'Prioridad', 'Edificio', 'Ubicación', 'Reportante',
]
_WIDTHS = [20, 34, 55, 18, 18, 18, 14, 22, 28, 26]
_TITLE_FILL = PatternFill('solid', fgColor='1F3864')
_HEADER_FILL = PatternFill('solid', fgColor='1F3864')
_ALT_FILL = PatternFill('solid', fgColor='EEF2F8')
_META_FILL = PatternFill('solid', fgColor='D9E2F3')
_THIN = Side(style='thin', color='B4C6E7')
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _write_meta(ws, row: int, label: str, value) -> None:
    ws.cell(row=row, column=1, value=label)
    ws.cell(row=row, column=1).font = Font(name='Calibri', size=10, bold=True, color='1F3864')
    ws.cell(row=row, column=1).fill = _META_FILL
    ws.cell(row=row, column=1).border = _BORDER
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=10)
    cell = ws.cell(row=row, column=2, value=value)
    cell.font = Font(name='Calibri', size=10)
    cell.alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
    for column in range(2, 11):
        ws.cell(row=row, column=column).border = _BORDER


def generate_excel(*, items, resumen, filtros, labels, current_user,
                   generated_at: datetime | None = None) -> bytes:
    """Construye el .xlsx en memoria, sin IDs internos ni rutas del cliente."""
    generated_at = generated_at or datetime.now(timezone.utc)
    workbook = Workbook()
    ws = workbook.active
    ws.title = 'Reporte de incidencias'
    ws.sheet_view.showGridLines = False
    for index, width in enumerate(_WIDTHS, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width

    ws.merge_cells('A1:J1')
    title = ws['A1']
    title.value = _INSTITUTION
    title.font = Font(name='Calibri', size=14, bold=True, color='FFFFFF')
    title.fill = _TITLE_FILL
    title.alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[1].height = 24

    ws.merge_cells('A2:J2')
    subtitle = ws['A2']
    subtitle.value = 'Reporte de incidencias'
    subtitle.font = Font(name='Calibri', size=16, bold=True, color='1F3864')
    subtitle.fill = PatternFill('solid', fgColor='EEF2F8')
    subtitle.alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[2].height = 28

    _write_meta(ws, 4, 'Periodo consultado', format_period(filtros.fecha_inicial, filtros.fecha_final))
    _write_meta(ws, 5, 'Fecha y hora de generación', format_datetime(generated_at))
    _write_meta(ws, 6, 'Usuario solicitante', applicant_name(current_user))
    _write_meta(ws, 7, 'Total de registros', int(resumen.get('total', 0)))
    _write_meta(ws, 8, 'Filtros aplicados', filters_text(labels))

    header_row = 10
    for column, label in enumerate(_HEADERS, start=1):
        cell = ws.cell(row=header_row, column=column, value=label)
        cell.font = Font(name='Calibri', size=10, bold=True, color='FFFFFF')
        cell.fill = _HEADER_FILL
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = _BORDER
    ws.row_dimensions[header_row].height = 26

    row = header_row
    for offset, item in enumerate(items):
        row = header_row + 1 + offset
        values = [
            item['folio'], item['titulo'], str(item['descripcion']),
            local_time(item['fecha_registro']), item['categoria'], item['estado'],
            item['prioridad'], item['edificio'], item['ubicacion'], item['reportado_por'],
        ]
        for column, value in enumerate(values, start=1):
            cell = ws.cell(row=row, column=column, value=value)
            cell.font = Font(name='Calibri', size=9)
            cell.alignment = Alignment(
                vertical='top', wrap_text=column in {2, 3, 5, 6, 8, 9, 10},
                horizontal='center' if column == 4 else 'left',
            )
            cell.border = _BORDER
            if offset % 2 == 1:
                cell.fill = _ALT_FILL
        date_cell = ws.cell(row=row, column=4)
        if isinstance(date_cell.value, datetime):
            date_cell.value = date_cell.value.replace(tzinfo=None)
            date_cell.number_format = 'DD/MM/YYYY HH:MM'

    if items:
        last_data_row = row
        ws.auto_filter.ref = f'A{header_row}:J{last_data_row}'
    else:
        row = header_row + 1
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=10)
        empty = ws.cell(row=row, column=1,
                        value='No se encontraron incidencias para el periodo y los filtros seleccionados.')
        empty.font = Font(name='Calibri', size=10, italic=True, color='595959')
        empty.alignment = Alignment(horizontal='center', vertical='center')
        empty.fill = PatternFill('solid', fgColor='EEF2F8')
        for column in range(1, 11):
            ws.cell(row=row, column=column).border = _BORDER

    total_row = row + 2
    ws.merge_cells(start_row=total_row, start_column=1, end_row=total_row, end_column=10)
    total = ws.cell(row=total_row, column=1,
                    value=f'Total de registros mostrados: {len(items)}')
    total.font = Font(name='Calibri', size=10, bold=True, color='1F3864')
    total.fill = _META_FILL
    total.alignment = Alignment(horizontal='right', vertical='center')
    for column in range(1, 11):
        ws.cell(row=total_row, column=column).border = _BORDER

    ws.freeze_panes = f'A{header_row + 1}'
    ws.auto_filter.ref = ws.auto_filter.ref or f'A{header_row}:J{header_row}'
    ws.print_title_rows = f'{header_row}:{header_row}'
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()
