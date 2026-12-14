"""Multi-format report generation service (PDF, Excel, CSV, JSON)."""

import json
import os
import re
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import DataSource, Report, ReportLog, ReportTemplate, db, utcnow
from app.services.query_engine import execute_data_query


FORMAT_EXTENSIONS = {
    "pdf": ".pdf",
    "excel": ".xlsx",
    "csv": ".csv",
    "json": ".json",
}


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", name.strip()).strip("_")
    return cleaned[:60] or "report"


def _add_log(report_id: int, status: str, message: str) -> None:
    db.session.add(ReportLog(report_id=report_id, status=status, message=message))


def _format_cell_display(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:,.2f}"
    return str(value)


def _export_pdf(
    output_path: str,
    report_title: str,
    data_source_name: str,
    columns: list[dict],
    rows: list[dict],
    summary: dict[str, dict[str, float]],
    filters: list[dict],
) -> None:
    """Generate a professionally styled PDF report using ReportLab."""
    page_size = landscape(A4) if len(columns) > 5 else A4
    doc = SimpleDocTemplate(
        output_path,
        pagesize=page_size,
        leftMargin=0.45 * inch,
        rightMargin=0.45 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
        title=report_title,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#64748b"),
        spaceAfter=12,
    )
    section_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#4f46e5"),
        spaceBefore=8,
        spaceAfter=6,
    )
    cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#1e293b"),
    )
    header_cell_style = ParagraphStyle(
        "TableHeaderCell",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=10,
        textColor=colors.white,
        fontName="Helvetica-Bold",
    )

    story = [
        Paragraph(report_title, title_style),
        Paragraph(
            f"Data Source: <b>{data_source_name}</b> &nbsp;|&nbsp; "
            f"Generated UTC: <b>{utcnow().strftime('%Y-%m-%d %H:%M:%S')}</b> &nbsp;|&nbsp; "
            f"Total Records: <b>{len(rows)}</b>",
            subtitle_style,
        ),
    ]

    if filters:
        filter_text = ", ".join(
            f"{f.get('field')} {f.get('operator')} '{f.get('value')}'" for f in filters
        )
        story.append(Paragraph(f"Applied Filters: {filter_text}", subtitle_style))

    # Numeric summary KPI table
    if summary:
        story.append(Paragraph("Numeric Summary (Pandas Analysis)", section_style))
        summary_data = [["Metric", "Sum", "Average", "Minimum", "Maximum"]]
        for label, stats in summary.items():
            summary_data.append(
                [
                    label,
                    f"{stats['sum']:,.2f}",
                    f"{stats['mean']:,.2f}",
                    f"{stats['min']:,.2f}",
                    f"{stats['max']:,.2f}",
                ]
            )
        summary_table = Table(summary_data, hAlign="LEFT")
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2ff")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#3730a3")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(summary_table)
        story.append(Spacer(1, 12))

    # Main Data Table
    story.append(Paragraph("Detailed Records", section_style))
    if rows and columns:
        usable_width = page_size[0] - (0.9 * inch)
        col_width = usable_width / max(len(columns), 1)
        table_data = [[Paragraph(col["label"], header_cell_style) for col in columns]]
        for row in rows:
            table_data.append(
                [Paragraph(_format_cell_display(row.get(col["name"])), cell_style) for col in columns]
            )

        data_table = Table(table_data, colWidths=[col_width] * len(columns), repeatRows=1)
        data_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#e2e8f0")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(data_table)
    else:
        story.append(Paragraph("No records matched the selected criteria.", styles["Normal"]))

    def _draw_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#94a3b8"))
        canvas.drawRightString(
            page_size[0] - 0.45 * inch, 0.3 * inch, f"ReportPulse Analytics • Page {doc_obj.page}"
        )
        canvas.restoreState()

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)


def _export_excel(
    output_path: str,
    report_title: str,
    data_source_name: str,
    columns: list[dict],
    rows: list[dict],
    summary: dict[str, dict[str, float]],
    filters: list[dict],
) -> None:
    """Generate a formatted multi-sheet Excel workbook using OpenPyXL."""
    wb = Workbook()

    # Sheet 1: Report Data
    ws_data = wb.active
    ws_data.title = "Report Data"

    header_fill = PatternFill(start_color="4F46E5", end_color="4F46E5", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    alt_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin", color="E2E8F0"),
        right=Side(style="thin", color="E2E8F0"),
        top=Side(style="thin", color="E2E8F0"),
        bottom=Side(style="thin", color="E2E8F0"),
    )

    headers = [col["label"] for col in columns]
    ws_data.append(headers)
    for idx in range(1, len(headers) + 1):
        cell = ws_data.cell(row=1, column=idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")
        cell.border = thin_border
    ws_data.row_dimensions[1].height = 24
    ws_data.freeze_panes = "A2"

    for row_idx, row in enumerate(rows, start=2):
        values = [row.get(col["name"]) for col in columns]
        ws_data.append(values)
        for col_idx, col_meta in enumerate(columns, start=1):
            cell = ws_data.cell(row=row_idx, column=col_idx)
            cell.border = thin_border
            if row_idx % 2 == 1:
                cell.fill = alt_fill
            if col_meta.get("type") == "number" and isinstance(cell.value, (int, float)):
                cell.number_format = "#,##0.00" if isinstance(cell.value, float) else "#,##0"

    if headers:
        last_col_letter = get_column_letter(len(headers))
        ws_data.auto_filter.ref = f"A1:{last_col_letter}{max(len(rows) + 1, 1)}"

    for col_idx, col_meta in enumerate(columns, start=1):
        max_len = max(
            [len(col_meta["label"])]
            + [len(str(row.get(col_meta["name"], ""))) for row in rows[:200]]
        )
        ws_data.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 5, 42)

    # Sheet 2: Summary & Metadata
    ws_summary = wb.create_sheet(title="Summary")
    ws_summary["A1"] = report_title
    ws_summary["A1"].font = Font(size=14, bold=True, color="1E293B")
    ws_summary["A3"] = "Data Source"
    ws_summary["B3"] = data_source_name
    ws_summary["A4"] = "Generated UTC"
    ws_summary["B4"] = utcnow().strftime("%Y-%m-%d %H:%M:%S")
    ws_summary["A5"] = "Total Rows"
    ws_summary["B5"] = len(rows)
    ws_summary["A6"] = "Filters"
    ws_summary["B6"] = json.dumps(filters) if filters else "None"

    if summary:
        ws_summary["A8"] = "Metric"
        ws_summary["B8"] = "Sum"
        ws_summary["C8"] = "Average"
        ws_summary["D8"] = "Minimum"
        ws_summary["E8"] = "Maximum"
        for c_idx in range(1, 6):
            cell = ws_summary.cell(row=8, column=c_idx)
            cell.fill = header_fill
            cell.font = header_font

        for r_offset, (label, stats) in enumerate(summary.items(), start=9):
            ws_summary.cell(row=r_offset, column=1, value=label)
            ws_summary.cell(row=r_offset, column=2, value=stats["sum"]).number_format = "#,##0.00"
            ws_summary.cell(row=r_offset, column=3, value=stats["mean"]).number_format = "#,##0.00"
            ws_summary.cell(row=r_offset, column=4, value=stats["min"]).number_format = "#,##0.00"
            ws_summary.cell(row=r_offset, column=5, value=stats["max"]).number_format = "#,##0.00"

    for col_letter, width in [("A", 28), ("B", 24), ("C", 18), ("D", 18), ("E", 18)]:
        ws_summary.column_dimensions[col_letter].width = width

    wb.save(output_path)


def _export_csv(output_path: str, dataframe, columns: list[dict]) -> None:
    """Export tabular records to UTF-8 CSV via Pandas."""
    rename_map = {col["name"]: col["label"] for col in columns}
    export_df = dataframe.rename(columns=rename_map)
    export_df.to_csv(output_path, index=False, encoding="utf-8")


def _export_json(
    output_path: str,
    report_title: str,
    data_source_name: str,
    columns: list[dict],
    rows: list[dict],
    summary: dict[str, dict[str, float]],
    filters: list[dict],
) -> None:
    """Export structured report metadata, summary stats, and records as JSON."""
    payload = {
        "report_name": report_title,
        "data_source": data_source_name,
        "generated_at_utc": utcnow().isoformat(),
        "total_rows": len(rows),
        "filters": filters,
        "summary": summary,
        "columns": columns,
        "records": rows,
    }
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, default=str)


def generate_report_file(
    report: Report,
    reports_dir: str,
    data_source: DataSource,
    selected_fields: list[str] | None = None,
    filters: list[dict] | None = None,
    sort_by: str | None = None,
    sort_order: str = "asc",
) -> Report:
    """Execute query, write the requested format file to disk, and update Report + ReportLog."""
    report_format = (report.format or "pdf").lower()
    if report_format not in FORMAT_EXTENSIONS:
        raise ValueError(f"Unsupported export format: {report_format}")

    Path(reports_dir).mkdir(parents=True, exist_ok=True)
    report.status = "generating"
    _add_log(report.id, "generating", f"Started generating {report_format.upper()} report.")
    db.session.commit()

    try:
        query_result = execute_data_query(
            data_source=data_source,
            selected_fields=selected_fields,
            filters=filters,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        columns = query_result["columns"]
        rows = query_result["rows"]
        summary = query_result["summary"]
        dataframe = query_result["dataframe"]

        timestamp = utcnow().strftime("%Y%m%d_%H%M%S")
        ext = FORMAT_EXTENSIONS[report_format]
        filename = f"{_safe_filename(report.name)}_{report.id}_{timestamp}{ext}"
        output_path = os.path.join(reports_dir, filename)

        applied_filters = filters or []
        if report_format == "pdf":
            _export_pdf(
                output_path, report.name, data_source.name, columns, rows, summary, applied_filters
            )
        elif report_format == "excel":
            _export_excel(
                output_path, report.name, data_source.name, columns, rows, summary, applied_filters
            )
        elif report_format == "csv":
            _export_csv(output_path, dataframe, columns)
        elif report_format == "json":
            _export_json(
                output_path, report.name, data_source.name, columns, rows, summary, applied_filters
            )

        report.file_path = output_path
        report.file_size = os.path.getsize(output_path)
        report.status = "completed"
        report.generated_at = utcnow()
        _add_log(
            report.id,
            "completed",
            f"Generated {report_format.upper()} file ({report.human_file_size}, {len(rows)} rows).",
        )
        db.session.commit()
        return report

    except Exception as exc:
        report.status = "failed"
        _add_log(report.id, "failed", f"Generation failed: {exc}")
        db.session.commit()
        raise


def create_and_generate_report(
    name: str,
    report_format: str,
    data_source: DataSource,
    reports_dir: str,
    user_id: int | None = None,
    template: ReportTemplate | None = None,
    selected_fields: list[str] | None = None,
    filters: list[dict] | None = None,
    sort_by: str | None = None,
    sort_order: str = "asc",
) -> Report:
    """Create a Report DB record and immediately generate its export file."""
    report = Report(
        name=name,
        template_id=template.id if template else None,
        format=report_format.lower(),
        status="pending",
        filters_applied=json.dumps(filters or []),
        generated_by=user_id,
    )
    db.session.add(report)
    db.session.commit()

    return generate_report_file(
        report=report,
        reports_dir=reports_dir,
        data_source=data_source,
        selected_fields=selected_fields,
        filters=filters,
        sort_by=sort_by,
        sort_order=sort_order,
    )
