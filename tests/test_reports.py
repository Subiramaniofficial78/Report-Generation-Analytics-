"""Tests for query engine, PDF/Excel/CSV/JSON generation, and Flask-Mail delivery."""

import csv
import json
import os

from openpyxl import load_workbook

from app.models import DataSource, ReportLog
from app.services.email_service import mail, send_report_email
from app.services.query_engine import execute_data_query
from app.services.report_generator import create_and_generate_report


def test_query_engine_filters_and_summary(app):
    ds = DataSource.query.filter_by(table_name="sales_records").first()
    result = execute_data_query(
        data_source=ds,
        selected_fields=["region", "category", "units_sold", "revenue", "status"],
        filters=[{"field": "status", "operator": "equals", "value": "Completed"}],
        sort_by="revenue",
        sort_order="desc",
    )
    assert result["total_rows"] > 0
    assert all(row["status"] == "Completed" for row in result["rows"])
    assert "Revenue" in result["summary"]
    assert result["summary"]["Revenue"]["sum"] > 0


def test_generate_all_four_report_formats(app, admin_user):
    ds = DataSource.query.filter_by(table_name="sales_records").first()
    fields = ["order_date", "region", "product_name", "units_sold", "revenue"]
    filters = [{"field": "region", "operator": "equals", "value": "North America"}]

    # 1. PDF (ReportLab)
    pdf_rpt = create_and_generate_report(
        name="NA Sales PDF",
        report_format="pdf",
        data_source=ds,
        reports_dir=app.config["REPORTS_DIR"],
        user_id=admin_user.id,
        selected_fields=fields,
        filters=filters,
    )
    assert pdf_rpt.status == "completed"
    assert pdf_rpt.file_size > 0
    with open(pdf_rpt.file_path, "rb") as fh:
        assert fh.read(4) == b"%PDF"

    # 2. Excel (OpenPyXL)
    xlsx_rpt = create_and_generate_report(
        name="NA Sales Excel",
        report_format="excel",
        data_source=ds,
        reports_dir=app.config["REPORTS_DIR"],
        user_id=admin_user.id,
        selected_fields=fields,
        filters=filters,
    )
    assert xlsx_rpt.status == "completed"
    wb = load_workbook(xlsx_rpt.file_path)
    assert "Report Data" in wb.sheetnames
    assert "Summary" in wb.sheetnames
    assert wb["Report Data"]["A1"].value == "Order Date"

    # 3. CSV
    csv_rpt = create_and_generate_report(
        name="NA Sales CSV",
        report_format="csv",
        data_source=ds,
        reports_dir=app.config["REPORTS_DIR"],
        user_id=admin_user.id,
        selected_fields=fields,
        filters=filters,
    )
    assert csv_rpt.status == "completed"
    with open(csv_rpt.file_path, "r", encoding="utf-8") as fh:
        reader = list(csv.reader(fh))
        assert len(reader) > 1
        assert "Region" in reader[0]

    # 4. JSON
    json_rpt = create_and_generate_report(
        name="NA Sales JSON",
        report_format="json",
        data_source=ds,
        reports_dir=app.config["REPORTS_DIR"],
        user_id=admin_user.id,
        selected_fields=fields,
        filters=filters,
    )
    assert json_rpt.status == "completed"
    with open(json_rpt.file_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
        assert payload["total_rows"] > 0
        assert all(rec["region"] == "North America" for rec in payload["records"])


def test_email_delivery_attaches_report(app, admin_user):
    ds = DataSource.query.filter_by(table_name="sales_records").first()
    rpt = create_and_generate_report(
        name="Email Attachment Check",
        report_format="pdf",
        data_source=ds,
        reports_dir=app.config["REPORTS_DIR"],
        user_id=admin_user.id,
    )

    with mail.record_messages() as outbox:
        ok, msg = send_report_email(rpt, ["stakeholder@example.com"])
        assert ok is True
        assert "stakeholder@example.com" in msg
        assert len(outbox) == 1
        assert len(outbox[0].attachments) == 1
        assert outbox[0].attachments[0].filename == os.path.basename(rpt.file_path)

    logs = ReportLog.query.filter_by(report_id=rpt.id, status="emailed").all()
    assert len(logs) == 1
