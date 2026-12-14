"""Celery background tasks and graceful synchronous fallback dispatcher."""

from celery import Celery
from celery.schedules import crontab
from flask import current_app

celery = Celery("reportpulse")


def init_celery(app) -> Celery:
    """Bind Celery configuration and Flask application context to the shared Celery instance."""
    celery.conf.update(
        broker_url=app.config.get("CELERY_BROKER_URL", "redis://localhost:6379/0"),
        result_backend=app.config.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/0"),
        task_always_eager=app.config.get("CELERY_TASK_ALWAYS_EAGER", False),
        timezone=app.config.get("CELERY_TIMEZONE", "UTC"),
        accept_content=["json"],
        task_serializer="json",
        result_serializer="json",
        beat_schedule={
            "check-due-report-schedules-every-minute": {
                "task": "app.tasks.process_due_schedules_task",
                "schedule": crontab(minute="*"),
            }
        },
    )

    class ContextTask(celery.Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = ContextTask
    return celery


@celery.task(name="app.tasks.generate_report_async")
def generate_report_async(
    report_id: int,
    data_source_id: int,
    selected_fields: list[str] | None = None,
    filters: list[dict] | None = None,
    sort_by: str | None = None,
    sort_order: str = "asc",
    recipient_emails: list[str] | None = None,
) -> dict:
    """Background Celery task to generate a report file and optionally email recipients."""
    from app.models import DataSource, Report, db
    from app.services.email_service import send_report_email
    from app.services.report_generator import generate_report_file

    report = db.session.get(Report, report_id)
    data_source = db.session.get(DataSource, data_source_id)
    if not report or not data_source:
        return {"ok": False, "message": "Report or DataSource not found."}

    generate_report_file(
        report=report,
        reports_dir=current_app.config["REPORTS_DIR"],
        data_source=data_source,
        selected_fields=selected_fields,
        filters=filters,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    email_msg = None
    if recipient_emails:
        _, email_msg = send_report_email(report=report, recipients=recipient_emails)

    return {"ok": True, "report_id": report.id, "email": email_msg}


@celery.task(name="app.tasks.execute_schedule_async")
def execute_schedule_async(schedule_id: int) -> dict:
    """Background Celery task to run a single ReportSchedule."""
    from app.services.scheduler_service import execute_schedule

    return execute_schedule(schedule_id)


@celery.task(name="app.tasks.process_due_schedules_task")
def process_due_schedules_task() -> list[dict]:
    """Periodic Celery Beat task that executes all due report schedules."""
    from app.services.scheduler_service import run_due_schedules

    return run_due_schedules()


def dispatch_schedule_execution(schedule_id: int) -> tuple[bool, str]:
    """
    Dispatch a schedule run via Celery if broker is reachable, else run synchronously.

    Returns (dispatched_async, status_message).
    """
    if current_app.config.get("CELERY_TASK_ALWAYS_EAGER"):
        res = execute_schedule_async.apply(args=[schedule_id]).get()
        return False, res.get("message", "Executed synchronously.")

    try:
        # Quick broker check before queuing so local dev without Redis doesn't hang
        with celery.connection_for_write() as conn:
            conn.ensure_connection(max_retries=1, interval_start=0.1, interval_step=0.1)
        execute_schedule_async.delay(schedule_id)
        return True, "Schedule queued in Celery background worker."
    except Exception:
        from app.services.scheduler_service import execute_schedule

        res = execute_schedule(schedule_id)
        return False, res.get("message", "Executed locally.")
