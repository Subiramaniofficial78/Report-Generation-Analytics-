"""Application configuration classes for development, testing, and production."""

import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Base configuration shared across all environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-reportpulse-secret-key-change-in-prod")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    DEFAULT_MYSQL_URI = (
        "mysql+pymysql://report_user:your_password@localhost:3306/report_db?charset=utf8mb4"
    )
    USE_SQLITE_FALLBACK = _as_bool(os.environ.get("USE_SQLITE_FALLBACK"), default=False)
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or (
        f"sqlite:///{os.path.join(BASE_DIR, 'instance', 'report_db.sqlite')}"
        if USE_SQLITE_FALLBACK
        else DEFAULT_MYSQL_URI
    )

    if not SQLALCHEMY_DATABASE_URI.startswith("sqlite"):
        SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True,
            "pool_recycle": 280,
        }

    # Session & CSRF
    REMEMBER_COOKIE_DURATION = timedelta(days=7)
    WTF_CSRF_ENABLED = True

    # Generated files storage
    REPORTS_DIR = os.path.abspath(
        os.environ.get("REPORTS_DIR", os.path.join(BASE_DIR, "instance", "generated_reports"))
    )
    MAX_CONTENT_LENGTH = 32 * 1024 * 1024

    # Flask-Mail configuration
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 587))
    MAIL_USE_TLS = _as_bool(os.environ.get("MAIL_USE_TLS"), default=True)
    MAIL_USE_SSL = _as_bool(os.environ.get("MAIL_USE_SSL"), default=False)
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", "noreply@reportpulse.local")
    MAIL_SUPPRESS_SEND = _as_bool(os.environ.get("MAIL_SUPPRESS_SEND"), default=False)

    # Celery / Redis configuration
    CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
    CELERY_TASK_ALWAYS_EAGER = _as_bool(os.environ.get("CELERY_TASK_ALWAYS_EAGER"), default=False)
    CELERY_TIMEZONE = os.environ.get("CELERY_TIMEZONE", "UTC")


class DevelopmentConfig(Config):
    """Local development configuration."""

    DEBUG = True


class TestingConfig(Config):
    """Isolated test configuration using in-memory/temp SQLite."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    MAIL_SUPPRESS_SEND = True
    CELERY_TASK_ALWAYS_EAGER = True


class ProductionConfig(Config):
    """Production configuration requiring strong secret key and MySQL."""

    DEBUG = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
