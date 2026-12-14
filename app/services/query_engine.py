"""Safe dynamic query engine for registered report data sources."""

from datetime import date, datetime
from typing import Any

import pandas as pd
from sqlalchemy import asc, desc

from app.models import AnalyticsData, DataSource, Report, SalesRecord


# Whitelist of queryable SQLAlchemy models keyed by table_name
MODEL_REGISTRY = {
    "sales_records": SalesRecord,
    "analytics_data": AnalyticsData,
    "report": Report,
}


def _coerce_value(column, raw_value: Any) -> Any:
    """Convert filter string values to the target SQLAlchemy column Python type."""
    if raw_value is None or raw_value == "":
        return raw_value

    python_type = None
    try:
        python_type = column.type.python_type
    except (NotImplementedError, AttributeError):
        return raw_value

    if python_type is int:
        return int(float(raw_value))
    if python_type is float:
        return float(raw_value)
    if python_type is date:
        if isinstance(raw_value, date) and not isinstance(raw_value, datetime):
            return raw_value
        return datetime.strptime(str(raw_value)[:10], "%Y-%m-%d").date()
    if python_type is datetime:
        if isinstance(raw_value, datetime):
            return raw_value
        text = str(raw_value).strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(text[:19], fmt)
            except ValueError:
                continue
        return datetime.fromisoformat(text)
    if python_type is bool:
        return str(raw_value).strip().lower() in {"1", "true", "yes", "on"}
    return str(raw_value)


def _serialize_cell(value: Any) -> Any:
    """Convert dates/datetimes to ISO strings for consistent tabular/JSON output."""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.isoformat()
    return value


def execute_data_query(
    data_source: DataSource,
    selected_fields: list[str] | None = None,
    filters: list[dict] | None = None,
    sort_by: str | None = None,
    sort_order: str = "asc",
    limit: int | None = None,
) -> dict[str, Any]:
    """
    Query a registered DataSource safely using SQLAlchemy ORM and summarize via Pandas.

    Returns a dictionary containing:
      - columns: list of field metadata dicts [{name, label, type}]
      - rows: list of row dicts keyed by field name
      - total_rows: int
      - summary: dict of numeric column aggregations (sum, mean, min, max)
      - dataframe: pandas.DataFrame
    """
    model = MODEL_REGISTRY.get(data_source.table_name)
    if model is None:
        raise ValueError(f"Unsupported data source table: {data_source.table_name}")

    available_fields = data_source.get_fields()
    field_meta_map = {f["name"]: f for f in available_fields}

    # Validate selected fields against both metadata and SQLAlchemy model columns
    valid_columns = [
        f_name
        for f_name in (selected_fields or [f["name"] for f in available_fields])
        if f_name in field_meta_map and hasattr(model, f_name)
    ]
    if not valid_columns:
        valid_columns = [f["name"] for f in available_fields if hasattr(model, f["name"])]

    query = model.query

    # Apply structured filters
    for rule in filters or []:
        field_name = (rule.get("field") or "").strip()
        operator = (rule.get("operator") or "equals").strip().lower()
        raw_value = rule.get("value")

        if not field_name or field_name not in field_meta_map or not hasattr(model, field_name):
            continue
        if raw_value is None or str(raw_value).strip() == "":
            continue

        column = getattr(model, field_name)
        try:
            coerced = _coerce_value(column, raw_value)
        except (ValueError, TypeError):
            # Ignore malformed filter values gracefully rather than crashing report runs
            continue

        if operator == "equals":
            query = query.filter(column == coerced)
        elif operator == "not_equals":
            query = query.filter(column != coerced)
        elif operator == "contains":
            query = query.filter(column.ilike(f"%{raw_value}%"))
        elif operator in ("gt", "after"):
            query = query.filter(column > coerced)
        elif operator == "gte":
            query = query.filter(column >= coerced)
        elif operator in ("lt", "before"):
            query = query.filter(column < coerced)
        elif operator == "lte":
            query = query.filter(column <= coerced)

    # Apply sorting
    if sort_by and sort_by in field_meta_map and hasattr(model, sort_by):
        sort_col = getattr(model, sort_by)
        order_fn = desc if str(sort_order).lower() == "desc" else asc
        query = query.order_by(order_fn(sort_col))
    elif hasattr(model, "id"):
        query = query.order_by(desc(model.id))

    if limit and limit > 0:
        query = query.limit(limit)

    records = query.all()

    rows: list[dict[str, Any]] = []
    for record in records:
        row = {col: _serialize_cell(getattr(record, col, None)) for col in valid_columns}
        rows.append(row)

    columns = [field_meta_map[col] for col in valid_columns]

    df = pd.DataFrame(rows, columns=valid_columns) if rows else pd.DataFrame(columns=valid_columns)

    # Compute numeric aggregations using Pandas for report summaries
    numeric_summary: dict[str, dict[str, float]] = {}
    for col_meta in columns:
        col_name = col_meta["name"]
        if col_meta.get("type") == "number" and col_name != "id" and not df.empty:
            series = pd.to_numeric(df[col_name], errors="coerce").dropna()
            if not series.empty:
                numeric_summary[col_meta["label"]] = {
                    "sum": round(float(series.sum()), 2),
                    "mean": round(float(series.mean()), 2),
                    "min": round(float(series.min()), 2),
                    "max": round(float(series.max()), 2),
                }

    return {
        "columns": columns,
        "rows": rows,
        "total_rows": len(rows),
        "summary": numeric_summary,
        "dataframe": df,
    }
