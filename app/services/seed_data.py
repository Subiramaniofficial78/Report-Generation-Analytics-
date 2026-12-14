"""Idempotent database seeding helpers for sample business data, templates, and widgets."""

import json
from datetime import date, timedelta

from app.models import (
    AnalyticsData,
    DashboardWidget,
    DataSource,
    ReportSchedule,
    ReportTemplate,
    SalesRecord,
    User,
    db,
    utcnow,
)


DEFAULT_DATA_SOURCES = [
    {
        "name": "Sales Transactions",
        "table_name": "sales_records",
        "fields": [
            {"name": "id", "label": "ID", "type": "number"},
            {"name": "order_date", "label": "Order Date", "type": "date"},
            {"name": "region", "label": "Region", "type": "string"},
            {"name": "category", "label": "Category", "type": "string"},
            {"name": "product_name", "label": "Product Name", "type": "string"},
            {"name": "sales_rep", "label": "Sales Rep", "type": "string"},
            {"name": "units_sold", "label": "Units Sold", "type": "number"},
            {"name": "unit_price", "label": "Unit Price", "type": "number"},
            {"name": "revenue", "label": "Revenue", "type": "number"},
            {"name": "status", "label": "Order Status", "type": "string"},
        ],
    },
    {
        "name": "Analytics Metrics",
        "table_name": "analytics_data",
        "fields": [
            {"name": "id", "label": "ID", "type": "number"},
            {"name": "metric_name", "label": "Metric Name", "type": "string"},
            {"name": "metric_value", "label": "Metric Value", "type": "number"},
            {"name": "dimension", "label": "Dimension", "type": "string"},
            {"name": "dimension_value", "label": "Dimension Value", "type": "string"},
            {"name": "date", "label": "Date", "type": "date"},
        ],
    },
    {
        "name": "Generated Reports Audit",
        "table_name": "report",
        "fields": [
            {"name": "id", "label": "Report ID", "type": "number"},
            {"name": "name", "label": "Report Name", "type": "string"},
            {"name": "format", "label": "Format", "type": "string"},
            {"name": "status", "label": "Status", "type": "string"},
            {"name": "file_size", "label": "File Size (B)", "type": "number"},
            {"name": "download_count", "label": "Downloads", "type": "number"},
            {"name": "generated_at", "label": "Generated At", "type": "date"},
        ],
    },
]


def seed_all(bcrypt=None) -> dict[str, int]:
    """Populate the database with realistic sample data if tables are empty."""
    summary = {
        "users": 0,
        "data_sources": 0,
        "sales_records": 0,
        "analytics_data": 0,
        "templates": 0,
        "widgets": 0,
        "schedules": 0,
    }

    # 1. Demo admin user
    demo_user = User.query.filter_by(username="admin").first()
    if not demo_user:
        if bcrypt is None:
            from flask_bcrypt import Bcrypt

            bcrypt = Bcrypt()
        hashed_pw = bcrypt.generate_password_hash("Admin@123").decode("utf-8")
        demo_user = User(
            username="admin",
            email="admin@reportpulse.local",
            password=hashed_pw,
        )
        db.session.add(demo_user)
        db.session.flush()
        summary["users"] += 1

    # 2. Data sources
    sources_by_table: dict[str, DataSource] = {}
    for src_cfg in DEFAULT_DATA_SOURCES:
        existing = DataSource.query.filter_by(table_name=src_cfg["table_name"]).first()
        if not existing:
            existing = DataSource(
                name=src_cfg["name"],
                table_name=src_cfg["table_name"],
                fields=json.dumps(src_cfg["fields"]),
            )
            db.session.add(existing)
            db.session.flush()
            summary["data_sources"] += 1
        sources_by_table[src_cfg["table_name"]] = existing

    # 3. Sample Sales Records
    if SalesRecord.query.count() == 0:
        today = date.today()
        sample_rows = [
            (0, "North America", "Cloud Software", "Enterprise Analytics Suite", "Alicia Vance", 12, 1250.0, "Completed"),
            (1, "Europe", "Cloud Software", "Data Pipeline Pro", "Marcus Chen", 8, 950.0, "Completed"),
            (2, "Asia Pacific", "Hardware", "Edge Gateway X4", "Priya Nair", 20, 420.0, "Completed"),
            (3, "North America", "Services", "Onboarding & Training Pack", "Alicia Vance", 5, 1800.0, "Completed"),
            (4, "Latin America", "Cloud Software", "BI Connector License", "Carlos Mendez", 15, 350.0, "Pending"),
            (6, "Europe", "Services", "Custom SLA Support", "Elena Rostova", 4, 2400.0, "Completed"),
            (7, "Asia Pacific", "Cloud Software", "Enterprise Analytics Suite", "Priya Nair", 6, 1250.0, "Completed"),
            (9, "North America", "Hardware", "Telemetry Sensor Kit", "Devon Brooks", 35, 180.0, "Completed"),
            (11, "Middle East", "Cloud Software", "Data Pipeline Pro", "Tariq Al-Mansoor", 10, 950.0, "Completed"),
            (13, "Europe", "Hardware", "Edge Gateway X4", "Marcus Chen", 14, 420.0, "Completed"),
            (15, "North America", "Cloud Software", "BI Connector License", "Devon Brooks", 25, 350.0, "Completed"),
            (18, "Asia Pacific", "Services", "Architecture Audit", "Priya Nair", 3, 3200.0, "Completed"),
            (21, "Latin America", "Hardware", "Telemetry Sensor Kit", "Carlos Mendez", 22, 180.0, "Refunded"),
            (24, "Europe", "Cloud Software", "Enterprise Analytics Suite", "Elena Rostova", 9, 1250.0, "Completed"),
            (27, "North America", "Services", "Custom SLA Support", "Alicia Vance", 6, 2400.0, "Completed"),
            (30, "Asia Pacific", "Cloud Software", "BI Connector License", "Priya Nair", 18, 350.0, "Completed"),
            (34, "Middle East", "Services", "Onboarding & Training Pack", "Tariq Al-Mansoor", 4, 1800.0, "Completed"),
            (38, "North America", "Hardware", "Edge Gateway X4", "Devon Brooks", 16, 420.0, "Completed"),
        ]
        for days_ago, region, category, product, rep, units, price, status in sample_rows:
            rec = SalesRecord(
                order_date=today - timedelta(days=days_ago),
                region=region,
                category=category,
                product_name=product,
                sales_rep=rep,
                units_sold=units,
                unit_price=price,
                revenue=round(units * price, 2),
                status=status,
            )
            db.session.add(rec)
            summary["sales_records"] += 1

    # 4. Sample Analytics Data
    if AnalyticsData.query.count() == 0:
        today = date.today()
        monthly_points = [
            (150, "revenue", "channel", "Direct Sales", 42500.0),
            (150, "revenue", "channel", "Partner Network", 28400.0),
            (120, "revenue", "channel", "Direct Sales", 46800.0),
            (120, "revenue", "channel", "Partner Network", 31200.0),
            (90, "revenue", "channel", "Direct Sales", 51200.0),
            (90, "revenue", "channel", "Partner Network", 34900.0),
            (60, "revenue", "channel", "Direct Sales", 54700.0),
            (60, "revenue", "channel", "Partner Network", 37600.0),
            (30, "revenue", "channel", "Direct Sales", 61400.0),
            (30, "revenue", "channel", "Partner Network", 41200.0),
            (5, "revenue", "channel", "Direct Sales", 67900.0),
            (5, "revenue", "channel", "Partner Network", 44800.0),
            (30, "active_users", "plan", "Enterprise", 420.0),
            (30, "active_users", "plan", "Growth", 1180.0),
            (30, "active_users", "plan", "Starter", 2340.0),
            (5, "active_users", "plan", "Enterprise", 485.0),
            (5, "active_users", "plan", "Growth", 1310.0),
            (5, "active_users", "plan", "Starter", 2520.0),
            (30, "conversion_rate", "region", "North America", 4.6),
            (30, "conversion_rate", "region", "Europe", 3.9),
            (30, "conversion_rate", "region", "Asia Pacific", 4.2),
            (30, "conversion_rate", "region", "Latin America", 3.1),
            (5, "conversion_rate", "region", "North America", 5.1),
            (5, "conversion_rate", "region", "Europe", 4.3),
            (5, "conversion_rate", "region", "Asia Pacific", 4.7),
            (5, "conversion_rate", "region", "Latin America", 3.4),
        ]
        for days_ago, metric, dim, dim_val, val in monthly_points:
            db.session.add(
                AnalyticsData(
                    metric_name=metric,
                    metric_value=val,
                    dimension=dim,
                    dimension_value=dim_val,
                    date=today - timedelta(days=days_ago),
                )
            )
            summary["analytics_data"] += 1

    # 5. Pre-built Report Templates
    if ReportTemplate.query.count() == 0:
        sales_src = sources_by_table["sales_records"]
        analytics_src = sources_by_table["analytics_data"]
        templates = [
            ReportTemplate(
                name="Executive Revenue Summary",
                description="Completed sales orders sorted by highest revenue across regions and categories.",
                data_source_id=sales_src.id,
                fields=json.dumps(
                    ["order_date", "region", "category", "product_name", "sales_rep", "units_sold", "revenue", "status"]
                ),
                filters=json.dumps([{"field": "status", "operator": "equals", "value": "Completed"}]),
                sort_by="revenue",
                sort_order="desc",
                created_by=demo_user.id,
            ),
            ReportTemplate(
                name="Regional Cloud Software Performance",
                description="All Cloud Software transactions broken down by sales representative and region.",
                data_source_id=sales_src.id,
                fields=json.dumps(
                    ["order_date", "region", "product_name", "sales_rep", "units_sold", "unit_price", "revenue"]
                ),
                filters=json.dumps([{"field": "category", "operator": "equals", "value": "Cloud Software"}]),
                sort_by="order_date",
                sort_order="desc",
                created_by=demo_user.id,
            ),
            ReportTemplate(
                name="Monthly KPI & Channel Metrics",
                description="Time-series business KPIs across sales channels, user plans, and regions.",
                data_source_id=analytics_src.id,
                fields=json.dumps(
                    ["date", "metric_name", "dimension", "dimension_value", "metric_value"]
                ),
                filters=json.dumps([]),
                sort_by="date",
                sort_order="desc",
                created_by=demo_user.id,
            ),
        ]
        for tmpl in templates:
            db.session.add(tmpl)
            summary["templates"] += 1
        db.session.flush()

    # 6. Default Dashboard Widgets
    if DashboardWidget.query.count() == 0:
        widgets = [
            DashboardWidget(
                name="Revenue by Region",
                type="chart",
                data_source=json.dumps({"table": "sales_records", "group_by": "region", "metric": "revenue"}),
                config=json.dumps({"chart_type": "bar", "color": "#4f46e5"}),
                position=1,
                is_active=True,
                created_by=demo_user.id,
            ),
            DashboardWidget(
                name="Revenue Share by Category",
                type="chart",
                data_source=json.dumps({"table": "sales_records", "group_by": "category", "metric": "revenue"}),
                config=json.dumps({"chart_type": "doughnut"}),
                position=2,
                is_active=True,
                created_by=demo_user.id,
            ),
            DashboardWidget(
                name="Monthly Channel Revenue Trend",
                type="chart",
                data_source=json.dumps({"table": "analytics_data", "metric_name": "revenue"}),
                config=json.dumps({"chart_type": "line"}),
                position=3,
                is_active=True,
                created_by=demo_user.id,
            ),
        ]
        for w in widgets:
            db.session.add(w)
            summary["widgets"] += 1

    # 7. Sample Schedule
    if ReportSchedule.query.count() == 0:
        first_template = ReportTemplate.query.first()
        if first_template:
            db.session.add(
                ReportSchedule(
                    name="Weekly Executive Revenue Digest",
                    template_id=first_template.id,
                    format="pdf",
                    frequency="weekly",
                    time="08:30",
                    day_of_week=0,
                    recipient_emails="leadership@reportpulse.local, finance@reportpulse.local",
                    is_active=True,
                    next_run=utcnow() + timedelta(days=7),
                    created_by=demo_user.id,
                )
            )
            summary["schedules"] += 1

    db.session.commit()
    return summary
