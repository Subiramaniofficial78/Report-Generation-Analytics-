"""Celery worker & beat entry point.

Run worker: celery -A celery_app.celery worker --loglevel=info
Run beat:   celery -A celery_app.celery beat --loglevel=info
"""

import os
from app import create_app
from app.tasks import celery  # noqa: F401

flask_app = create_app(os.environ.get("FLASK_ENV", "default"))
