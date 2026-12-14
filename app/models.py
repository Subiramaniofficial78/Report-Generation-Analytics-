"""Database schema and SQLAlchemy models for the Report Generation & Analytics platform."""

import json
from datetime import datetime, timezone
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utcnow() -> datetime:
    """Return current UTC timestamp as a naive datetime compatible with MySQL/SQLite."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(db.Model, UserMixin):
    """Application user account."""

    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    reports = db.relationship("Report", backref="user", lazy=True)
    schedules = db.relationship("ReportSchedule", backref="user", lazy=True)

    def __repr__(self) -> str:
        return f"<User {self.username}>"


class DataSource(db.Model):
    """Registered queryable table metadata for the custom report builder."""

    __tablename__ = "data_source"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    table_name = db.Column(db.String(100), nullable=False, unique=True)
    fields = db.Column(db.Text)  # JSON list of field definitions: [{name, label, type}]
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    templates = db.relationship("ReportTemplate", backref="data_source", lazy=True)

    def get_fields(self) -> list[dict]:
        """Parse JSON field metadata into a Python list."""
        if not self.fields:
            return []
        try:
            data = json.loads(self.fields)
            return data if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "table_name": self.table_name,
            "fields": self.get_fields(),
        }

    def __repr__(self) -> str:
        return f"<DataSource {self.name} ({self.table_name})>"


class ReportTemplate(db.Model):
    """Reusable custom report template storing selected fields, filters, and sorting."""

    __tablename__ = "report_template"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    data_source_id = db.Column(db.Integer, db.ForeignKey("data_source.id"))
    fields = db.Column(db.Text)  # JSON field selection
    filters = db.Column(db.Text)  # JSON filters
    sort_by = db.Column(db.String(100))
    sort_order = db.Column(db.String(10), default="asc")
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    creator = db.relationship("User", foreign_keys=[created_by], lazy=True)
    reports = db.relationship("Report", backref="template", lazy=True)
    schedules = db.relationship("ReportSchedule", backref="template", lazy=True)

    def get_fields(self) -> list[str]:
        if not self.fields:
            return []
        try:
            data = json.loads(self.fields)
            return data if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    def get_filters(self) -> list[dict]:
        if not self.filters:
            return []
        try:
            data = json.loads(self.filters)
            return data if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description or "",
            "data_source_id": self.data_source_id,
            "data_source_name": self.data_source.name if self.data_source else None,
            "fields": self.get_fields(),
            "filters": self.get_filters(),
            "sort_by": self.sort_by,
            "sort_order": self.sort_order or "asc",
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return f"<ReportTemplate {self.name}>"


class Report(db.Model):
    """Generated report artifact and export history record."""

    __tablename__ = "report"

    FORMAT_CHOICES = [
        ("pdf", "PDF"),
        ("excel", "Excel"),
        ("csv", "CSV"),
        ("json", "JSON"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("generating", "Generating"),
        ("completed", "Completed"),
        ("failed", "Failed"),
    ]

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    template_id = db.Column(db.Integer, db.ForeignKey("report_template.id"))
    format = db.Column(db.String(10), default="pdf")
    status = db.Column(db.String(20), default="pending")
    file_path = db.Column(db.String(500))
    file_size = db.Column(db.BigInteger, default=0)
    filters_applied = db.Column(db.Text)  # JSON filters applied
    generated_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    generated_at = db.Column(db.DateTime)
    download_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    logs = db.relationship(
        "ReportLog", backref="report", lazy=True, cascade="all, delete-orphan"
    )

    def get_filters_applied(self) -> list[dict]:
        if not self.filters_applied:
            return []
        try:
            data = json.loads(self.filters_applied)
            return data if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    @property
    def human_file_size(self) -> str:
        size = self.file_size or 0
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024.0:
                return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
            size /= 1024.0
        return f"{size:.1f} TB"

    def __repr__(self) -> str:
        return f"<Report {self.name} ({self.format}, {self.status})>"


class ReportSchedule(db.Model):
    """Automated report generation and email delivery schedule."""

    __tablename__ = "report_schedule"

    FREQUENCY_CHOICES = [
        ("once", "Once"),
        ("daily", "Daily"),
        ("weekly", "Weekly"),
        ("monthly", "Monthly"),
    ]

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    template_id = db.Column(db.Integer, db.ForeignKey("report_template.id"))
    format = db.Column(db.String(10), default="pdf")
    frequency = db.Column(db.String(20), default="daily")
    time = db.Column(db.String(20), default="09:00")  # HH:MM format
    day_of_week = db.Column(db.Integer)  # 0-6 for weekly (0=Monday)
    day_of_month = db.Column(db.Integer)  # 1-31 for monthly
    recipient_emails = db.Column(db.Text)  # Comma separated emails
    is_active = db.Column(db.Boolean, default=True)
    last_run = db.Column(db.DateTime)
    next_run = db.Column(db.DateTime)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    def get_recipients(self) -> list[str]:
        if not self.recipient_emails:
            return []
        return [email.strip() for email in self.recipient_emails.split(",") if email.strip()]

    def __repr__(self) -> str:
        return f"<ReportSchedule {self.name} ({self.frequency})>"


class ReportLog(db.Model):
    """Audit trail log entry for report generation and delivery events."""

    __tablename__ = "report_log"

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("report.id"))
    status = db.Column(db.String(20))
    message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=utcnow)

    def __repr__(self) -> str:
        return f"<ReportLog report={self.report_id} status={self.status}>"


class DashboardWidget(db.Model):
    """Configurable dashboard analytics widget."""

    __tablename__ = "dashboard_widget"

    WIDGET_TYPES = [
        ("chart", "Chart"),
        ("table", "Table"),
        ("metric", "Metric"),
        ("kpi", "KPI"),
    ]

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    type = db.Column(db.String(20), default="chart")
    data_source = db.Column(db.Text)  # JSON data source config
    config = db.Column(db.Text)  # JSON widget config
    position = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    def get_data_source_config(self) -> dict:
        if not self.data_source:
            return {}
        try:
            data = json.loads(self.data_source)
            return data if isinstance(data, dict) else {}
        except (ValueError, TypeError):
            return {}

    def get_config(self) -> dict:
        if not self.config:
            return {}
        try:
            data = json.loads(self.config)
            return data if isinstance(data, dict) else {}
        except (ValueError, TypeError):
            return {}

    def __repr__(self) -> str:
        return f"<DashboardWidget {self.name} ({self.type})>"


class AnalyticsData(db.Model):
    """Time-series and dimensional business metrics for analytics & reporting."""

    __tablename__ = "analytics_data"

    id = db.Column(db.Integer, primary_key=True)
    metric_name = db.Column(db.String(100), nullable=False)
    metric_value = db.Column(db.Float)
    dimension = db.Column(db.String(100))
    dimension_value = db.Column(db.String(200))
    date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=utcnow)

    def __repr__(self) -> str:
        return f"<AnalyticsData {self.metric_name}={self.metric_value} ({self.date})>"


class SalesRecord(db.Model):
    """Operational sales transactions table available as a live report data source."""

    __tablename__ = "sales_records"

    id = db.Column(db.Integer, primary_key=True)
    order_date = db.Column(db.Date, nullable=False)
    region = db.Column(db.String(80), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    product_name = db.Column(db.String(150), nullable=False)
    sales_rep = db.Column(db.String(100), nullable=False)
    units_sold = db.Column(db.Integer, nullable=False, default=1)
    unit_price = db.Column(db.Float, nullable=False, default=0.0)
    revenue = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(30), nullable=False, default="Completed")
    created_at = db.Column(db.DateTime, default=utcnow)

    def __repr__(self) -> str:
        return f"<SalesRecord {self.product_name} ${self.revenue}>"
