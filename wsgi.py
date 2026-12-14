"""WSGI entry point for Gunicorn / PythonAnywhere / Heroku production deployments."""

import os
from app import create_app

app = create_app(os.environ.get("FLASK_ENV", "production"))
