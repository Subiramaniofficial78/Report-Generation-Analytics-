# ReportPulse — Report Generation & Analytics Platform

A full-stack Flask & MySQL web application for **custom report building, multi-format exports (PDF, Excel, CSV, JSON), automated scheduling, email delivery, and interactive analytics dashboards**.

---

## Features

- **Custom Report Builder**: Choose registered MySQL data sources, toggle columns, apply multi-condition filters (`equals`, `not_equals`, `contains`, `gt`, `gte`, `lt`, `lte`), configure sorting, preview live query results with Pandas summary metrics, and save reusable templates.
- **Multiple Export Formats**:
  - **PDF** (`ReportLab`): Executive layout with metadata header, Pandas numeric KPI summary table, styled paginated data table, and page numbers.
  - **Excel** (`OpenPyXL`): Multi-sheet workbook (`Report Data` with frozen header, auto-filter, column sizing, and number formatting + `Summary` sheet with metadata & statistics).
  - **CSV & JSON**: UTF-8 CSV via Pandas and structured JSON with metadata, summary stats, and records.
- **Automated Scheduling & Background Tasks**:
  - Supports **Once**, **Daily**, **Weekly**, and **Monthly** schedules with automatic `next_run` calculation.
  - Powered by **Celery + Redis** (`worker` & `beat`) with graceful synchronous fallback when Redis is unavailable locally.
- **Email Delivery**: Send generated report files as attachments via **Flask-Mail** (`SMTP`) on demand or automatically from scheduled runs, with full `ReportLog` audit tracking.
- **Analytics Dashboard & Data Visualization**: Interactive **Bootstrap 5 + Chart.js** dashboards with KPI cards, custom `DashboardWidget` management, dynamic region/category/date/metric filters, and metric entry forms.
- **Export History & Pre-built Templates**: Track generated reports, file sizes, download counts, audit logs, and one-click template exports.

---

## Project Structure

```text
c:\task3\
├── app/
│   ├── __init__.py                 # Flask app factory, extensions, CLI commands
│   ├── models.py                   # SQLAlchemy models (User, DataSource, ReportTemplate, Report, etc.)
│   ├── forms.py                    # Flask-WTF forms
│   ├── routes.py                   # Web views & JSON API endpoints
│   ├── tasks.py                    # Celery async tasks & beat schedule
│   ├── services/
│   │   ├── query_engine.py         # Safe ORM query builder + Pandas summarization
│   │   ├── report_generator.py     # PDF, Excel, CSV, JSON exporters
│   │   ├── email_service.py        # Flask-Mail attachment delivery
│   │   ├── scheduler_service.py    # Next-run calculation & schedule runner
│   │   └── seed_data.py            # Idempotent sample data, templates & widgets
│   ├── static/
│   │   ├── css/styles.css
│   │   └── js/main.js
│   └── templates/                  # Bootstrap 5 + Chart.js Jinja2 templates
├── database/
│   └── init_mysql.sql              # MySQL database & user initialization SQL
├── tests/
│   ├── conftest.py
│   ├── test_models.py
│   ├── test_reports.py
│   └── test_routes_and_schedules.py
├── config.py                       # Development, Testing, and Production configs
├── celery_app.py                   # Celery worker & beat entrypoint
├── run.py                          # Local dev server entrypoint
├── wsgi.py                         # Production WSGI entrypoint
├── Procfile                        # Gunicorn + Celery process definitions
├── pytest.ini
├── requirements.txt
└── .env.example
```

---

## Setup & Installation

### 1. Virtual Environment & Dependencies

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. MySQL Database Configuration

Start MySQL Server and run the provided initialization script:

```powershell
mysql -u root -p < database/init_mysql.sql
```

Or run the SQL manually in MySQL:

```sql
CREATE DATABASE IF NOT EXISTS report_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'report_user'@'localhost' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON report_db.* TO 'report_user'@'localhost';
FLUSH PRIVILEGES;
```

Copy `.env.example` to `.env` and update your MySQL credentials, `SECRET_KEY`, `MAIL_*` SMTP credentials, and Redis URL:

```powershell
Copy-Item .env.example .env
```

> **Local preview without MySQL:** If you do not have a MySQL server running yet, set `USE_SQLITE_FALLBACK=true` in `.env` to run locally with SQLite (`instance/report_db.sqlite`).

### 3. Initialize & Seed Database

```powershell
$env:FLASK_APP = "run.py"
flask init-db
flask seed-db
```

Or via Python shell:

```python
from app import create_app, db
app = create_app()
with app.app_context():
    db.create_all()
```

### 4. Run the Application

**Flask Web Server:**

```powershell
python run.py
```

Open `http://127.0.0.1:5000` and sign in with the seeded demo account:
- **Username:** `admin`
- **Password:** `Admin@123`

**Celery Worker & Beat Scheduler (optional for async background execution with Redis):**

```powershell
# Terminal 1: Redis server
redis-server

# Terminal 2: Celery worker
celery -A celery_app.celery worker --loglevel=info

# Terminal 3: Celery Beat periodic scheduler
celery -A celery_app.celery beat --loglevel=info
```

---

## Running Tests

```powershell
python -m pytest -v
```

---

## Production Deployment

1. Set environment variables (`FLASK_ENV=production`, strong `SECRET_KEY`, MySQL `DATABASE_URL`, Redis `CELERY_BROKER_URL`, and SMTP `MAIL_*` credentials).
2. Run migrations/table initialization (`flask init-db`).
3. Serve with **Gunicorn** (on Linux/AWS/Heroku) using `wsgi:app` and `Procfile`:
   - `web: gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2 --threads 4`
   - `worker: celery -A celery_app.celery worker --loglevel=info`
   - `beat: celery -A celery_app.celery beat --loglevel=info`
4. On **PythonAnywhere**, point the WSGI configuration file to `wsgi.py` (`from wsgi import app as application`) and configure your PythonAnywhere MySQL connection string in `.env`.
