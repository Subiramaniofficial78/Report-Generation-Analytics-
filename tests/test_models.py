"""Unit tests for SQLAlchemy models and database seeding."""

import json
from app import bcrypt
from app.models import (
    AnalyticsData,
    DashboardWidget,
    DataSource,
    Report,
    ReportLog,
    ReportSchedule,
    ReportTemplate,
    SalesRecord,
    User,
    db,
)
from app.services.seed_data import seed_all


def test_seed_data_is_idempotent(app):
    initial_sources = DataSource.query.count()
    initial_sales = SalesRecord.query.count()
    initial_templates = ReportTemplate.query.count()

    assert initial_sources >= 3
    assert initial_sales >= 10
    assert initial_templates >= 3

    # Running seed_all a second time should not duplicate rows
    summary = seed_all(bcrypt=bcrypt)
    assert summary["users"] == 0
    assert summary["data_sources"] == 0
    assert summary["sales_records"] == 0
    assert DataSource.query.count() == initial_sources
    assert SalesRecord.query.count() == initial_sales


def test_model_relationships_and_helpers(app, admin_user):
    ds = DataSource.query.filter_by(table_name="sales_records").first()
    assert ds is not None
    assert len(ds.get_fields()) >= 5

    tmpl = ReportTemplate(
        name="Test Template",
        description="Checks JSON helpers",
        data_source_id=ds.id,
        fields=json.dumps(["region", "revenue"]),
        filters=json.dumps([{"field": "region", "operator": "equals", "value": "Europe"}]),
        sort_by="revenue",
        sort_order="desc",
        created_by=admin_user.id,
    )
    db.session.add(tmpl)
    db.session.flush()

    rpt = Report(
        name="Test Report",
        template_id=tmpl.id,
        format="pdf",
        status="completed",
        file_size=2048,
        generated_by=admin_user.id,
    )
    db.session.add(rpt)
    db.session.flush()

    log = ReportLog(report_id=rpt.id, status="completed", message="All good")
    db.session.add(log)
    db.session.commit()

    assert tmpl.get_fields() == ["region", "revenue"]
    assert tmpl.get_filters()[0]["value"] == "Europe"
    assert rpt.human_file_size == "2.0 KB"
    assert rpt.user.id == admin_user.id
    assert len(rpt.logs) == 1
    assert DashboardWidget.query.count() >= 1
    assert AnalyticsData.query.count() >= 1
    assert ReportSchedule.query.count() >= 1
