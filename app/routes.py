"""Flask routes and API endpoints for authentication, dashboard, reports, schedules, and analytics."""

import json
import os
from datetime import date, timedelta

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func

from app import bcrypt
from app.forms import AnalyticsEntryForm, LoginForm, RegisterForm, ScheduleForm, SendEmailForm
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
from app.services.email_service import send_report_email
from app.services.query_engine import execute_data_query
from app.services.report_generator import create_and_generate_report
from app.services.scheduler_service import calculate_next_run, run_due_schedules
from app.tasks import dispatch_schedule_execution

main_bp = Blueprint("main", __name__)


def _safe_json_loads(raw: str | None, default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return default


# ---------------------------------------------------------------------------
# Home & Authentication
# ---------------------------------------------------------------------------


@main_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("main.login"))


@main_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        identifier = form.username.data.strip()
        user = User.query.filter(
            (User.username == identifier) | (User.email == identifier)
        ).first()

        if user and bcrypt.check_password_hash(user.password, form.password.data):
            login_user(user, remember=form.remember.data)
            flash(f"Welcome back, {user.username}!", "success")
            next_page = request.args.get("next")
            if next_page and next_page.startswith("/"):
                return redirect(next_page)
            return redirect(url_for("main.dashboard"))

        flash("Invalid username/email or password.", "danger")

    return render_template("login.html", form=form)


@main_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        email = form.email.data.strip().lower()

        if User.query.filter_by(username=username).first():
            flash("Username is already taken.", "warning")
            return render_template("register.html", form=form)
        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "warning")
            return render_template("register.html", form=form)

        hashed_pw = bcrypt.generate_password_hash(form.password.data).decode("utf-8")
        user = User(username=username, email=email, password=hashed_pw)
        db.session.add(user)
        db.session.commit()
        flash("Account created successfully! Please sign in.", "success")
        return redirect(url_for("main.login"))

    return render_template("register.html", form=form)


@main_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("main.login"))


# ---------------------------------------------------------------------------
# Dashboard & Widgets
# ---------------------------------------------------------------------------


@main_bp.route("/dashboard")
@login_required
def dashboard():
    total_revenue = db.session.query(func.coalesce(func.sum(SalesRecord.revenue), 0.0)).scalar() or 0.0
    total_orders = SalesRecord.query.count()
    total_reports = Report.query.count()
    active_schedules = ReportSchedule.query.filter_by(is_active=True).count()
    total_templates = ReportTemplate.query.count()

    recent_reports = Report.query.order_by(Report.created_at.desc()).limit(6).all()
    upcoming_schedules = (
        ReportSchedule.query.filter_by(is_active=True)
        .order_by(ReportSchedule.next_run.asc())
        .limit(5)
        .all()
    )
    widgets = (
        DashboardWidget.query.filter_by(is_active=True)
        .order_by(DashboardWidget.position.asc(), DashboardWidget.id.asc())
        .all()
    )

    # Chart 1: Revenue by Region
    region_rows = (
        db.session.query(SalesRecord.region, func.coalesce(func.sum(SalesRecord.revenue), 0.0))
        .group_by(SalesRecord.region)
        .order_by(func.sum(SalesRecord.revenue).desc())
        .all()
    )
    region_chart = {
        "labels": [r[0] for r in region_rows],
        "values": [round(float(r[1]), 2) for r in region_rows],
    }

    # Chart 2: Revenue by Category
    cat_rows = (
        db.session.query(SalesRecord.category, func.coalesce(func.sum(SalesRecord.revenue), 0.0))
        .group_by(SalesRecord.category)
        .order_by(func.sum(SalesRecord.revenue).desc())
        .all()
    )
    category_chart = {
        "labels": [c[0] for c in cat_rows],
        "values": [round(float(c[1]), 2) for c in cat_rows],
    }

    # Chart 3: Monthly Revenue Trend from AnalyticsData
    trend_rows = (
        db.session.query(AnalyticsData.date, func.coalesce(func.sum(AnalyticsData.metric_value), 0.0))
        .filter(AnalyticsData.metric_name == "revenue")
        .group_by(AnalyticsData.date)
        .order_by(AnalyticsData.date.asc())
        .all()
    )
    trend_chart = {
        "labels": [t[0].strftime("%b %d") if t[0] else "" for t in trend_rows],
        "values": [round(float(t[1]), 2) for t in trend_rows],
    }

    # Chart 4: Reports by Format
    fmt_rows = (
        db.session.query(Report.format, func.count(Report.id))
        .group_by(Report.format)
        .all()
    )
    format_chart = {
        "labels": [f[0].upper() for f in fmt_rows] or ["PDF", "EXCEL", "CSV", "JSON"],
        "values": [int(f[1]) for f in fmt_rows] or [0, 0, 0, 0],
    }

    return render_template(
        "dashboard.html",
        kpis={
            "total_revenue": total_revenue,
            "total_orders": total_orders,
            "total_reports": total_reports,
            "active_schedules": active_schedules,
            "total_templates": total_templates,
        },
        recent_reports=recent_reports,
        upcoming_schedules=upcoming_schedules,
        widgets=widgets,
        chart_data={
            "region": region_chart,
            "category": category_chart,
            "trend": trend_chart,
            "formats": format_chart,
        },
    )


@main_bp.route("/widgets/add", methods=["POST"])
@login_required
def add_widget():
    name = (request.form.get("name") or "").strip()
    widget_type = (request.form.get("type") or "chart").strip()
    group_by = (request.form.get("group_by") or "region").strip()
    chart_type = (request.form.get("chart_type") or "bar").strip()

    if not name:
        flash("Widget name is required.", "warning")
        return redirect(url_for("main.dashboard"))

    max_pos = db.session.query(func.coalesce(func.max(DashboardWidget.position), 0)).scalar() or 0
    widget = DashboardWidget(
        name=name,
        type=widget_type,
        data_source=json.dumps({"table": "sales_records", "group_by": group_by, "metric": "revenue"}),
        config=json.dumps({"chart_type": chart_type}),
        position=max_pos + 1,
        is_active=True,
        created_by=current_user.id,
    )
    db.session.add(widget)
    db.session.commit()
    flash(f"Dashboard widget '{name}' added.", "success")
    return redirect(url_for("main.dashboard"))


@main_bp.route("/widgets/<int:widget_id>/delete", methods=["POST"])
@login_required
def delete_widget(widget_id: int):
    widget = db.session.get(DashboardWidget, widget_id)
    if widget:
        db.session.delete(widget)
        db.session.commit()
        flash("Dashboard widget removed.", "info")
    return redirect(url_for("main.dashboard"))


# ---------------------------------------------------------------------------
# Custom Report Builder & Generation
# ---------------------------------------------------------------------------


@main_bp.route("/reports/builder")
@login_required
def report_builder():
    data_sources = DataSource.query.order_by(DataSource.name.asc()).all()
    templates = ReportTemplate.query.order_by(ReportTemplate.created_at.desc()).all()

    selected_template = None
    template_id = request.args.get("template_id", type=int)
    if template_id:
        selected_template = db.session.get(ReportTemplate, template_id)

    return render_template(
        "report_builder.html",
        data_sources=[ds.to_dict() for ds in data_sources],
        templates=templates,
        selected_template=selected_template.to_dict() if selected_template else None,
    )


@main_bp.route("/api/reports/preview", methods=["POST"])
@login_required
def api_preview_report():
    payload = request.get_json(silent=True) or {}
    data_source_id = payload.get("data_source_id")
    data_source = db.session.get(DataSource, data_source_id) if data_source_id else None
    if not data_source:
        return jsonify({"ok": False, "error": "Please select a valid data source."}), 400

    fields = payload.get("fields") or []
    filters = payload.get("filters") or []
    sort_by = payload.get("sort_by") or None
    sort_order = payload.get("sort_order") or "asc"

    try:
        result = execute_data_query(
            data_source=data_source,
            selected_fields=fields,
            filters=filters,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=50,
        )
        return jsonify(
            {
                "ok": True,
                "columns": result["columns"],
                "rows": result["rows"],
                "total_rows": result["total_rows"],
                "summary": result["summary"],
            }
        )
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@main_bp.route("/reports/generate", methods=["POST"])
@login_required
def generate_report():
    # Support both form submission and JSON fetch
    if request.is_json:
        payload = request.get_json(silent=True) or {}
    else:
        payload = {
            "report_name": request.form.get("report_name"),
            "data_source_id": request.form.get("data_source_id", type=int),
            "format": request.form.get("format", "pdf"),
            "fields": _safe_json_loads(request.form.get("fields_json"), []),
            "filters": _safe_json_loads(request.form.get("filters_json"), []),
            "sort_by": request.form.get("sort_by") or None,
            "sort_order": request.form.get("sort_order", "asc"),
            "save_template": request.form.get("save_template") == "on",
            "template_name": request.form.get("template_name"),
            "template_description": request.form.get("template_description"),
            "recipient_emails": request.form.get("recipient_emails", ""),
        }

    report_name = (payload.get("report_name") or "").strip() or "Custom Report"
    report_format = (payload.get("format") or "pdf").strip().lower()
    data_source_id = payload.get("data_source_id")
    data_source = db.session.get(DataSource, data_source_id) if data_source_id else None

    if not data_source:
        if request.is_json:
            return jsonify({"ok": False, "error": "Invalid data source."}), 400
        flash("Please select a valid data source.", "danger")
        return redirect(url_for("main.report_builder"))

    fields = payload.get("fields") or [f["name"] for f in data_source.get_fields()]
    filters = payload.get("filters") or []
    sort_by = payload.get("sort_by") or None
    sort_order = payload.get("sort_order") or "asc"

    template_obj = None
    if payload.get("save_template"):
        tmpl_name = (payload.get("template_name") or "").strip() or f"{report_name} Template"
        template_obj = ReportTemplate(
            name=tmpl_name,
            description=(payload.get("template_description") or "").strip(),
            data_source_id=data_source.id,
            fields=json.dumps(fields),
            filters=json.dumps(filters),
            sort_by=sort_by,
            sort_order=sort_order,
            created_by=current_user.id,
        )
        db.session.add(template_obj)
        db.session.commit()

    try:
        report = create_and_generate_report(
            name=report_name,
            report_format=report_format,
            data_source=data_source,
            reports_dir=current_app.config["REPORTS_DIR"],
            user_id=current_user.id,
            template=template_obj,
            selected_fields=fields,
            filters=filters,
            sort_by=sort_by,
            sort_order=sort_order,
        )
    except Exception as exc:
        if request.is_json:
            return jsonify({"ok": False, "error": str(exc)}), 500
        flash(f"Failed to generate report: {exc}", "danger")
        return redirect(url_for("main.report_builder"))

    recipients_raw = (payload.get("recipient_emails") or "").strip()
    email_note = None
    if recipients_raw:
        recipients = [e.strip() for e in recipients_raw.split(",") if e.strip()]
        _, email_note = send_report_email(report=report, recipients=recipients)

    if request.is_json:
        return jsonify(
            {
                "ok": True,
                "report_id": report.id,
                "redirect_url": url_for("main.report_detail", report_id=report.id),
                "download_url": url_for("main.download_report", report_id=report.id),
                "email_note": email_note,
            }
        )

    flash(f"Report '{report.name}' generated successfully ({report.format.upper()}).", "success")
    if email_note:
        flash(email_note, "info")
    return redirect(url_for("main.report_detail", report_id=report.id))


# ---------------------------------------------------------------------------
# Report Templates
# ---------------------------------------------------------------------------


@main_bp.route("/templates")
@login_required
def list_templates():
    templates = ReportTemplate.query.order_by(ReportTemplate.created_at.desc()).all()
    return render_template("templates.html", templates=templates)


@main_bp.route("/templates/<int:template_id>/generate", methods=["POST"])
@login_required
def generate_from_template(template_id: int):
    template = db.session.get(ReportTemplate, template_id)
    if not template or not template.data_source:
        flash("Report template or its data source was not found.", "danger")
        return redirect(url_for("main.list_templates"))

    report_format = (request.form.get("format") or "pdf").strip().lower()
    report_name = f"{template.name} ({report_format.upper()})"

    try:
        report = create_and_generate_report(
            name=report_name,
            report_format=report_format,
            data_source=template.data_source,
            reports_dir=current_app.config["REPORTS_DIR"],
            user_id=current_user.id,
            template=template,
            selected_fields=template.get_fields(),
            filters=template.get_filters(),
            sort_by=template.sort_by,
            sort_order=template.sort_order or "asc",
        )
        flash(f"Generated {report_format.upper()} report from '{template.name}'.", "success")
        return redirect(url_for("main.report_detail", report_id=report.id))
    except Exception as exc:
        flash(f"Error generating report: {exc}", "danger")
        return redirect(url_for("main.list_templates"))


@main_bp.route("/templates/<int:template_id>/delete", methods=["POST"])
@login_required
def delete_template(template_id: int):
    template = db.session.get(ReportTemplate, template_id)
    if not template:
        flash("Template not found.", "warning")
        return redirect(url_for("main.list_templates"))

    if template.schedules:
        flash("Cannot delete a template that is linked to active or existing schedules.", "warning")
        return redirect(url_for("main.list_templates"))

    for rpt in template.reports:
        rpt.template_id = None
    db.session.delete(template)
    db.session.commit()
    flash(f"Template '{template.name}' deleted.", "info")
    return redirect(url_for("main.list_templates"))


# ---------------------------------------------------------------------------
# Export History & Report Detail / Download / Email
# ---------------------------------------------------------------------------


@main_bp.route("/reports")
@login_required
def list_reports():
    fmt_filter = (request.args.get("format") or "").strip().lower()
    status_filter = (request.args.get("status") or "").strip().lower()

    query = Report.query
    if fmt_filter:
        query = query.filter(Report.format == fmt_filter)
    if status_filter:
        query = query.filter(Report.status == status_filter)

    reports = query.order_by(Report.created_at.desc()).all()
    return render_template(
        "reports.html",
        reports=reports,
        fmt_filter=fmt_filter,
        status_filter=status_filter,
    )


@main_bp.route("/reports/<int:report_id>")
@login_required
def report_detail(report_id: int):
    report = Report.query.get_or_404(report_id)
    logs = ReportLog.query.filter_by(report_id=report.id).order_by(ReportLog.created_at.desc()).all()
    email_form = SendEmailForm()
    return render_template("report_detail.html", report=report, logs=logs, email_form=email_form)


@main_bp.route("/reports/<int:report_id>/download")
@login_required
def download_report(report_id: int):
    report = Report.query.get_or_404(report_id)
    if not report.file_path or not os.path.exists(report.file_path):
        flash("Report file is not available on disk.", "danger")
        return redirect(url_for("main.report_detail", report_id=report.id))

    report.download_count = (report.download_count or 0) + 1
    db.session.add(
        ReportLog(
            report_id=report.id,
            status="downloaded",
            message=f"Downloaded by {current_user.username} (total downloads: {report.download_count}).",
        )
    )
    db.session.commit()

    return send_file(
        report.file_path,
        as_attachment=True,
        download_name=os.path.basename(report.file_path),
    )


@main_bp.route("/reports/<int:report_id>/email", methods=["POST"])
@login_required
def email_report(report_id: int):
    report = Report.query.get_or_404(report_id)
    form = SendEmailForm()
    if form.validate_on_submit():
        recipients = [e.strip() for e in form.recipients.data.split(",") if e.strip()]
        ok, message = send_report_email(
            report=report,
            recipients=recipients,
            subject=form.subject.data.strip() if form.subject.data else None,
            body=form.body.data.strip() if form.body.data else None,
        )
        flash(message, "success" if ok else "warning")
    else:
        flash("Please enter at least one valid recipient email address.", "danger")

    return redirect(url_for("main.report_detail", report_id=report.id))


@main_bp.route("/reports/<int:report_id>/delete", methods=["POST"])
@login_required
def delete_report(report_id: int):
    report = Report.query.get_or_404(report_id)
    if report.file_path and os.path.exists(report.file_path):
        try:
            os.remove(report.file_path)
        except OSError:
            pass
    db.session.delete(report)
    db.session.commit()
    flash(f"Report '{report.name}' deleted.", "info")
    return redirect(url_for("main.list_reports"))


# ---------------------------------------------------------------------------
# Report Scheduling
# ---------------------------------------------------------------------------


@main_bp.route("/schedules")
@login_required
def list_schedules():
    schedules = ReportSchedule.query.order_by(ReportSchedule.created_at.desc()).all()
    return render_template("schedules.html", schedules=schedules)


def _populate_schedule_form(form: ScheduleForm) -> None:
    templates = ReportTemplate.query.order_by(ReportTemplate.name.asc()).all()
    form.template_id.choices = [(t.id, t.name) for t in templates]


@main_bp.route("/schedules/new", methods=["GET", "POST"])
@login_required
def create_schedule():
    form = ScheduleForm()
    _populate_schedule_form(form)

    if not form.template_id.choices:
        flash("Create at least one report template before adding a schedule.", "warning")
        return redirect(url_for("main.report_builder"))

    if form.validate_on_submit():
        next_run = None
        if form.is_active.data:
            next_run = calculate_next_run(
                frequency=form.frequency.data,
                time_str=form.time.data,
                day_of_week=form.day_of_week.data,
                day_of_month=form.day_of_month.data,
            )

        schedule = ReportSchedule(
            name=form.name.data.strip(),
            template_id=form.template_id.data,
            format=form.format.data,
            frequency=form.frequency.data,
            time=form.time.data.strip(),
            day_of_week=form.day_of_week.data if form.frequency.data == "weekly" else None,
            day_of_month=form.day_of_month.data if form.frequency.data == "monthly" else None,
            recipient_emails=(form.recipient_emails.data or "").strip(),
            is_active=form.is_active.data,
            next_run=next_run,
            created_by=current_user.id,
        )
        db.session.add(schedule)
        db.session.commit()
        flash(f"Schedule '{schedule.name}' created.", "success")
        return redirect(url_for("main.list_schedules"))

    return render_template("schedule_form.html", form=form, schedule=None)


@main_bp.route("/schedules/<int:schedule_id>/edit", methods=["GET", "POST"])
@login_required
def edit_schedule(schedule_id: int):
    schedule = ReportSchedule.query.get_or_404(schedule_id)
    form = ScheduleForm(obj=schedule)
    _populate_schedule_form(form)

    if form.validate_on_submit():
        schedule.name = form.name.data.strip()
        schedule.template_id = form.template_id.data
        schedule.format = form.format.data
        schedule.frequency = form.frequency.data
        schedule.time = form.time.data.strip()
        schedule.day_of_week = form.day_of_week.data if form.frequency.data == "weekly" else None
        schedule.day_of_month = form.day_of_month.data if form.frequency.data == "monthly" else None
        schedule.recipient_emails = (form.recipient_emails.data or "").strip()
        schedule.is_active = form.is_active.data
        schedule.next_run = (
            calculate_next_run(
                frequency=schedule.frequency,
                time_str=schedule.time,
                day_of_week=schedule.day_of_week,
                day_of_month=schedule.day_of_month,
            )
            if schedule.is_active
            else None
        )
        db.session.commit()
        flash(f"Schedule '{schedule.name}' updated.", "success")
        return redirect(url_for("main.list_schedules"))

    return render_template("schedule_form.html", form=form, schedule=schedule)


@main_bp.route("/schedules/<int:schedule_id>/toggle", methods=["POST"])
@login_required
def toggle_schedule(schedule_id: int):
    schedule = ReportSchedule.query.get_or_404(schedule_id)
    schedule.is_active = not schedule.is_active
    if schedule.is_active:
        schedule.next_run = calculate_next_run(
            frequency=schedule.frequency,
            time_str=schedule.time,
            day_of_week=schedule.day_of_week,
            day_of_month=schedule.day_of_month,
        )
    else:
        schedule.next_run = None
    db.session.commit()
    state = "activated" if schedule.is_active else "paused"
    flash(f"Schedule '{schedule.name}' {state}.", "info")
    return redirect(url_for("main.list_schedules"))


@main_bp.route("/schedules/<int:schedule_id>/run", methods=["POST"])
@login_required
def run_schedule_now(schedule_id: int):
    schedule = ReportSchedule.query.get_or_404(schedule_id)
    _, message = dispatch_schedule_execution(schedule.id)
    flash(message, "success")
    return redirect(url_for("main.list_schedules"))


@main_bp.route("/schedules/run-due", methods=["POST"])
@login_required
def process_due_schedules():
    results = run_due_schedules()
    if results:
        flash(f"Executed {len(results)} due schedule(s).", "success")
    else:
        flash("No active schedules are currently due.", "info")
    return redirect(url_for("main.list_schedules"))


@main_bp.route("/schedules/<int:schedule_id>/delete", methods=["POST"])
@login_required
def delete_schedule(schedule_id: int):
    schedule = ReportSchedule.query.get_or_404(schedule_id)
    db.session.delete(schedule)
    db.session.commit()
    flash(f"Schedule '{schedule.name}' deleted.", "info")
    return redirect(url_for("main.list_schedules"))


# ---------------------------------------------------------------------------
# Analytics & Data Visualization
# ---------------------------------------------------------------------------


@main_bp.route("/analytics", methods=["GET", "POST"])
@login_required
def analytics():
    form = AnalyticsEntryForm()
    if form.validate_on_submit():
        entry = AnalyticsData(
            metric_name=form.metric_name.data.strip(),
            metric_value=form.metric_value.data,
            dimension=form.dimension.data.strip(),
            dimension_value=form.dimension_value.data.strip(),
            date=form.date.data,
        )
        db.session.add(entry)
        db.session.commit()
        flash("Analytics metric recorded.", "success")
        return redirect(url_for("main.analytics"))

    regions = [r[0] for r in db.session.query(SalesRecord.region).distinct().order_by(SalesRecord.region).all()]
    categories = [c[0] for c in db.session.query(SalesRecord.category).distinct().order_by(SalesRecord.category).all()]
    metrics = [m[0] for m in db.session.query(AnalyticsData.metric_name).distinct().order_by(AnalyticsData.metric_name).all()]
    recent_metrics = AnalyticsData.query.order_by(AnalyticsData.date.desc(), AnalyticsData.id.desc()).limit(25).all()

    return render_template(
        "analytics.html",
        form=form,
        regions=regions,
        categories=categories,
        metrics=metrics,
        recent_metrics=recent_metrics,
    )


@main_bp.route("/api/analytics/summary")
@login_required
def api_analytics_summary():
    region = (request.args.get("region") or "").strip()
    category = (request.args.get("category") or "").strip()
    metric_name = (request.args.get("metric") or "revenue").strip()
    days = request.args.get("days", type=int)

    sales_q = SalesRecord.query
    if region:
        sales_q = sales_q.filter(SalesRecord.region == region)
    if category:
        sales_q = sales_q.filter(SalesRecord.category == category)
    if days and days > 0:
        cutoff = date.today() - timedelta(days=days)
        sales_q = sales_q.filter(SalesRecord.order_date >= cutoff)

    sales_rows = sales_q.all()

    total_rev = sum(r.revenue for r in sales_rows)
    total_units = sum(r.units_sold for r in sales_rows)
    avg_order = (total_rev / len(sales_rows)) if sales_rows else 0.0

    # Aggregate by region, category, and sales rep
    by_region: dict[str, float] = {}
    by_category: dict[str, float] = {}
    by_rep: dict[str, float] = {}
    by_date: dict[str, float] = {}

    for r in sales_rows:
        by_region[r.region] = by_region.get(r.region, 0.0) + r.revenue
        by_category[r.category] = by_category.get(r.category, 0.0) + r.revenue
        by_rep[r.sales_rep] = by_rep.get(r.sales_rep, 0.0) + r.revenue
        d_key = r.order_date.isoformat()
        by_date[d_key] = by_date.get(d_key, 0.0) + r.revenue

    sorted_dates = sorted(by_date.keys())
    sorted_reps = sorted(by_rep.items(), key=lambda x: x[1], reverse=True)

    # AnalyticsData metric series
    analytics_q = AnalyticsData.query.filter(AnalyticsData.metric_name == metric_name)
    if days and days > 0:
        cutoff = date.today() - timedelta(days=days)
        analytics_q = analytics_q.filter(AnalyticsData.date >= cutoff)
    analytics_rows = analytics_q.order_by(AnalyticsData.date.asc()).all()

    metric_by_dim: dict[str, float] = {}
    metric_by_date: dict[str, float] = {}
    for row in analytics_rows:
        dim_label = row.dimension_value or row.dimension or "All"
        metric_by_dim[dim_label] = metric_by_dim.get(dim_label, 0.0) + (row.metric_value or 0.0)
        if row.date:
            d_str = row.date.isoformat()
            metric_by_date[d_str] = metric_by_date.get(d_str, 0.0) + (row.metric_value or 0.0)

    return jsonify(
        {
            "ok": True,
            "kpis": {
                "total_revenue": round(total_rev, 2),
                "total_units": total_units,
                "order_count": len(sales_rows),
                "avg_order_value": round(avg_order, 2),
            },
            "sales_timeline": {
                "labels": sorted_dates,
                "values": [round(by_date[d], 2) for d in sorted_dates],
            },
            "by_region": {
                "labels": list(by_region.keys()),
                "values": [round(v, 2) for v in by_region.values()],
            },
            "by_category": {
                "labels": list(by_category.keys()),
                "values": [round(v, 2) for v in by_category.values()],
            },
            "by_rep": {
                "labels": [x[0] for x in sorted_reps],
                "values": [round(x[1], 2) for x in sorted_reps],
            },
            "metric_series": {
                "metric_name": metric_name,
                "by_dimension": {
                    "labels": list(metric_by_dim.keys()),
                    "values": [round(v, 2) for v in metric_by_dim.values()],
                },
                "timeline": {
                    "labels": sorted(metric_by_date.keys()),
                    "values": [round(metric_by_date[d], 2) for d in sorted(metric_by_date.keys())],
                },
            },
        }
    )
