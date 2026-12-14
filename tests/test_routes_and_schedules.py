"""Integration tests for Flask routes, custom report builder, scheduling, and analytics APIs."""

import json
from datetime import datetime, timedelta

from app.models import DataSource, Report, ReportSchedule, ReportTemplate, db, utcnow
from app.services.scheduler_service import calculate_next_run, run_due_schedules


def test_auth_protection_and_registration(client):
    # Unauthenticated access redirects to login
    resp = client.get("/dashboard")
    assert resp.status_code == 302
    assert "/login" in resp.location

    # Register a new user and sign in
    reg = client.post(
        "/register",
        data={
            "username": "analyst1",
            "email": "analyst1@example.com",
            "password": "Secret123!",
            "confirm_password": "Secret123!",
        },
        follow_redirects=True,
    )
    assert reg.status_code == 200
    assert b"Account created successfully" in reg.data

    login = client.post(
        "/login",
        data={"username": "analyst1", "password": "Secret123!"},
        follow_redirects=True,
    )
    assert login.status_code == 200
    assert b"Executive Dashboard" in login.data


def test_report_builder_preview_generate_and_download(auth_client):
    ds = DataSource.query.filter_by(table_name="sales_records").first()

    # Live preview API
    preview_resp = auth_client.post(
        "/api/reports/preview",
        json={
            "data_source_id": ds.id,
            "fields": ["region", "product_name", "revenue"],
            "filters": [{"field": "category", "operator": "equals", "value": "Cloud Software"}],
            "sort_by": "revenue",
            "sort_order": "desc",
        },
    )
    assert preview_resp.status_code == 200
    preview_data = preview_resp.get_json()
    assert preview_data["ok"] is True
    assert preview_data["total_rows"] > 0

    # Generate report & save template
    gen_resp = auth_client.post(
        "/reports/generate",
        data={
            "report_name": "Cloud Software Excel Export",
            "data_source_id": str(ds.id),
            "format": "excel",
            "fields_json": json.dumps(["region", "product_name", "revenue"]),
            "filters_json": json.dumps(
                [{"field": "category", "operator": "equals", "value": "Cloud Software"}]
            ),
            "sort_by": "revenue",
            "sort_order": "desc",
            "save_template": "on",
            "template_name": "Cloud Software Saved Template",
        },
        follow_redirects=True,
    )
    assert gen_resp.status_code == 200
    assert b"Cloud Software Excel Export" in gen_resp.data

    report = Report.query.filter_by(name="Cloud Software Excel Export").first()
    assert report is not None
    assert report.status == "completed"
    assert ReportTemplate.query.filter_by(name="Cloud Software Saved Template").first() is not None

    # Download increments download_count
    dl_resp = auth_client.get(f"/reports/{report.id}/download")
    assert dl_resp.status_code == 200
    db.session.refresh(report)
    assert report.download_count == 1


def test_scheduling_and_due_execution(auth_client, app):
    tmpl = ReportTemplate.query.first()
    ref = datetime(2026, 6, 15, 10, 0, 0)  # Monday

    next_daily = calculate_next_run("daily", "09:00", reference_time=ref)
    assert next_daily == datetime(2026, 6, 16, 9, 0, 0)

    next_weekly = calculate_next_run("weekly", "14:00", day_of_week=2, reference_time=ref)
    assert next_weekly == datetime(2026, 6, 17, 14, 0, 0)

    next_monthly = calculate_next_run("monthly", "08:00", day_of_month=20, reference_time=ref)
    assert next_monthly == datetime(2026, 6, 20, 8, 0, 0)

    # Create schedule via UI route
    create_resp = auth_client.post(
        "/schedules/new",
        data={
            "name": "Daily Morning Digest",
            "template_id": str(tmpl.id),
            "format": "pdf",
            "frequency": "daily",
            "time": "08:00",
            "recipient_emails": "team@example.com",
            "is_active": "y",
        },
        follow_redirects=True,
    )
    assert create_resp.status_code == 200
    sched = ReportSchedule.query.filter_by(name="Daily Morning Digest").first()
    assert sched is not None

    # Force schedule due and execute due schedules
    sched.next_run = utcnow() - timedelta(minutes=5)
    db.session.commit()

    results = run_due_schedules()
    assert len(results) >= 1
    assert any(r["ok"] for r in results)

    db.session.refresh(sched)
    assert sched.last_run is not None
    assert sched.next_run > utcnow()


def test_analytics_dashboard_and_api(auth_client):
    page = auth_client.get("/analytics")
    assert page.status_code == 200
    assert b"Interactive Analytics" in page.data

    api_resp = auth_client.get("/api/analytics/summary?region=North+America&metric=revenue")
    assert api_resp.status_code == 200
    data = api_resp.get_json()
    assert data["ok"] is True
    assert data["kpis"]["total_revenue"] > 0
    assert len(data["sales_timeline"]["labels"]) > 0


def test_all_authenticated_pages_render_cleanly(auth_client):
    for path in (
        "/dashboard",
        "/reports/builder",
        "/templates",
        "/reports",
        "/schedules",
        "/schedules/new",
        "/analytics",
    ):
        resp = auth_client.get(path)
        assert resp.status_code == 200, f"Unexpected status {resp.status_code} for {path}"

