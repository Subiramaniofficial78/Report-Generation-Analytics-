"""Email delivery service using Flask-Mail for sending generated report attachments."""

import os
from flask import current_app
from flask_mail import Mail, Message

from app.models import Report, ReportLog, db

mail = Mail()

MIME_TYPES = {
    "pdf": "application/pdf",
    "excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
    "json": "application/json",
}


def send_report_email(
    report: Report,
    recipients: list[str],
    subject: str | None = None,
    body: str | None = None,
) -> tuple[bool, str]:
    """
    Send a generated report file via Flask-Mail to the given recipients.

    Returns (success, message). Logs the delivery attempt in ReportLog.
    """
    clean_recipients = [r.strip() for r in recipients if r and r.strip()]
    if not clean_recipients:
        return False, "No recipient email addresses provided."

    if not report.file_path or not os.path.exists(report.file_path):
        msg = "Report file is missing on disk; generate the report before sending."
        db.session.add(ReportLog(report_id=report.id, status="email_failed", message=msg))
        db.session.commit()
        return False, msg

    suppress_send = current_app.config.get("MAIL_SUPPRESS_SEND", False)
    mail_server = current_app.config.get("MAIL_SERVER", "")
    mail_user = current_app.config.get("MAIL_USERNAME", "")

    if not suppress_send and (not mail_server or (mail_server == "smtp.gmail.com" and not mail_user)):
        msg = (
            "SMTP credentials are not configured in .env (MAIL_USERNAME/MAIL_PASSWORD). "
            "Configure SMTP or set MAIL_SUPPRESS_SEND=true for local testing."
        )
        db.session.add(ReportLog(report_id=report.id, status="email_skipped", message=msg))
        db.session.commit()
        return False, msg

    email_subject = subject or f"[ReportPulse] {report.name} ({report.format.upper()})"
    email_body = body or (
        f"Hello,\n\n"
        f"Please find attached your requested report '{report.name}'.\n"
        f"Format: {report.format.upper()}\n"
        f"Size: {report.human_file_size}\n"
        f"Generated At (UTC): {report.generated_at or report.created_at}\n\n"
        f"Regards,\nReportPulse Analytics Platform"
    )

    mime_type = MIME_TYPES.get((report.format or "").lower(), "application/octet-stream")
    filename = os.path.basename(report.file_path)

    message = Message(
        subject=email_subject,
        recipients=clean_recipients,
        body=email_body,
    )
    with open(report.file_path, "rb") as fh:
        message.attach(filename, mime_type, fh.read())

    try:
        mail.send(message)
        status_note = (
            f"Simulated email dispatch (MAIL_SUPPRESS_SEND=true) to: {', '.join(clean_recipients)}"
            if suppress_send
            else f"Report emailed successfully to: {', '.join(clean_recipients)}"
        )
        db.session.add(ReportLog(report_id=report.id, status="emailed", message=status_note))
        db.session.commit()
        return True, status_note
    except Exception as exc:
        err_msg = f"Email delivery failed: {exc}"
        db.session.add(ReportLog(report_id=report.id, status="email_failed", message=err_msg))
        db.session.commit()
        return False, err_msg
