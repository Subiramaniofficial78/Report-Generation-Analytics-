"""Report scheduling calculation and execution helpers."""

import calendar
from datetime import datetime, timedelta

from flask import current_app

from app.models import DataSource, Report, ReportLog, ReportSchedule, ReportTemplate, db, utcnow
from app.services.email_service import send_report_email
from app.services.report_generator import create_and_generate_report


def _parse_time_str(time_str: str | None) -> tuple[int, int]:
    """Parse HH:MM time string into (hour, minute), defaulting to 09:00."""
    try:
        parts = (time_str or "09:00").strip().split(":")
        hour = max(0, min(23, int(parts[0])))
        minute = max(0, min(59, int(parts[1])))
        return hour, minute
    except (ValueError, IndexError):
        return 9, 0


def calculate_next_run(
    frequency: str,
    time_str: str = "09:00",
    day_of_week: int | None = None,
    day_of_month: int | None = None,
    reference_time: datetime | None = None,
) -> datetime | None:
    """Compute the next UTC execution timestamp for a report schedule."""
    now = reference_time or utcnow()
    hour, minute = _parse_time_str(time_str)
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    freq = (frequency or "daily").lower()

    if freq == "once":
        return candidate if candidate > now else candidate + timedelta(days=1)

    if freq == "daily":
        return candidate if candidate > now else candidate + timedelta(days=1)

    if freq == "weekly":
        target_dow = 0 if day_of_week is None else max(0, min(6, int(day_of_week)))
        days_ahead = (target_dow - now.weekday()) % 7
        next_dt = candidate + timedelta(days=days_ahead)
        if next_dt <= now:
            next_dt += timedelta(days=7)
        return next_dt

    if freq == "monthly":
        target_day = 1 if day_of_month is None else max(1, min(31, int(day_of_month)))
        days_in_month = calendar.monthrange(now.year, now.month)[1]
        clamped_day = min(target_day, days_in_month)
        next_dt = candidate.replace(day=clamped_day)
        if next_dt <= now:
            year = now.year + (1 if now.month == 12 else 0)
            month = 1 if now.month == 12 else now.month + 1
            days_in_next = calendar.monthrange(year, month)[1]
            next_dt = candidate.replace(year=year, month=month, day=min(target_day, days_in_next))
        return next_dt

    return candidate + timedelta(days=1)


def execute_schedule(schedule_id: int) -> dict:
    """Run a single ReportSchedule: generate its report, optionally email recipients, update timestamps."""
    schedule = db.session.get(ReportSchedule, schedule_id)
    if not schedule:
        return {"ok": False, "message": f"Schedule {schedule_id} not found."}

    template = db.session.get(ReportTemplate, schedule.template_id)
    if not template:
        return {"ok": False, "message": "Associated report template not found."}

    data_source = db.session.get(DataSource, template.data_source_id)
    if not data_source:
        return {"ok": False, "message": "Associated data source not found."}

    report_name = f"{schedule.name} ({utcnow().strftime('%Y-%m-%d %H:%M')})"
    report: Report = create_and_generate_report(
        name=report_name,
        report_format=schedule.format or "pdf",
        data_source=data_source,
        reports_dir=current_app.config["REPORTS_DIR"],
        user_id=schedule.created_by,
        template=template,
        selected_fields=template.get_fields(),
        filters=template.get_filters(),
        sort_by=template.sort_by,
        sort_order=template.sort_order or "asc",
    )

    email_status = "No recipients configured."
    recipients = schedule.get_recipients()
    if recipients:
        _, email_status = send_report_email(
            report=report,
            recipients=recipients,
            subject=f"[Scheduled Report] {schedule.name}",
        )

    now = utcnow()
    schedule.last_run = now
    if (schedule.frequency or "").lower() == "once":
        schedule.is_active = False
        schedule.next_run = None
    else:
        schedule.next_run = calculate_next_run(
            frequency=schedule.frequency,
            time_str=schedule.time,
            day_of_week=schedule.day_of_week,
            day_of_month=schedule.day_of_month,
            reference_time=now,
        )

    db.session.add(
        ReportLog(
            report_id=report.id,
            status="scheduled_run",
            message=f"Executed schedule '{schedule.name}'. {email_status}",
        )
    )
    db.session.commit()

    return {
        "ok": True,
        "report_id": report.id,
        "message": f"Schedule executed (Report #{report.id}). {email_status}",
    }


def run_due_schedules() -> list[dict]:
    """Find and execute all active schedules whose next_run timestamp has passed."""
    now = utcnow()
    due_schedules = (
        ReportSchedule.query.filter(
            ReportSchedule.is_active.is_(True),
            ReportSchedule.next_run.isnot(None),
            ReportSchedule.next_run <= now,
        )
        .order_by(ReportSchedule.next_run.asc())
        .all()
    )
    results = []
    for sched in due_schedules:
        results.append(execute_schedule(sched.id))
    return results
