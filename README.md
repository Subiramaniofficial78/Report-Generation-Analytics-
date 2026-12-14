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
## Setup & Installation (Windows – VS Code)

### 1. Clone the Repository

```powershell
git clone https://github.com/Subiramaniofficial78/Report-Generation-Analytics-.git
cd Report-Generation-Analytics-
```

### 2. Create and Activate Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

### 4. Configure SQLite Database (No MySQL Required)

Copy the environment configuration file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and configure the following values for local development:

```env
FLASK_ENV=development
SECRET_KEY=change-this-to-a-secure-secret-key
DATABASE_URL=sqlite:///report.db
USE_SQLITE_FALLBACK=false
```

SQLite is used for local development. A running MySQL server is not required.

### 5. Run the Application

```powershell
python run.py
```

The application automatically creates the database tables and loads demo data when it starts.

Open the application in your browser:

[**http://127.0.0.1:5000**](http://127.0.0.1:5000)

### 6. Demo Login Credentials

- **Username:** `admin`
- **Password:** `Admin@123`

### 7. Access from a Mobile Phone (Optional)

Make sure your computer and mobile phone are connected to the same Wi-Fi network.

Find your computer's IPv4 address using:

```powershell
ipconfig
```

Open the following URL on your phone, replacing the IP address with your computer's IPv4 address:

```text
http://YOUR_IPV4_ADDRESS:5000
```

### 8. Stop the Application

Press `CTRL + C` in the VS Code terminal.

**Note:** Redis and Celery are optional for background scheduling tasks. The local Flask application can be started using `python run.py` without starting Redis or Celery.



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
