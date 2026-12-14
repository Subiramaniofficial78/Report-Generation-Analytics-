"""Flask application factory, extension initialization, and CLI commands."""

import os
from pathlib import Path

import click
from flask import Flask
from flask_bcrypt import Bcrypt
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect

from app.models import User, db
from app.services.email_service import mail
from app.tasks import init_celery
from config import config_by_name

bcrypt = Bcrypt()
csrf = CSRFProtect()
login_manager = LoginManager()
login_manager.login_view = "main.login"
login_manager.login_message_category = "info"


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    try:
        return db.session.get(User, int(user_id))
    except (ValueError, TypeError):
        return None


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    env_name = config_name or os.environ.get("FLASK_ENV", "default")
    cfg_class = config_by_name.get(env_name, config_by_name["default"])

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(cfg_class)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["REPORTS_DIR"]).mkdir(parents=True, exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    bcrypt.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    mail.init_app(app)
    init_celery(app)

    # Register blueprints
    from app.routes import main_bp

    app.register_blueprint(main_bp)

    # Register CLI commands
    @app.cli.command("init-db")
    def init_db_command():
        """Create all database tables."""
        db.create_all()
        click.echo("Initialized database tables.")

    @app.cli.command("seed-db")
    def seed_db_command():
        """Seed database with demo user, data sources, sample data, and templates."""
        from app.services.seed_data import seed_all

        db.create_all()
        summary = seed_all(bcrypt=bcrypt)
        click.echo(f"Database seeded: {summary}")

    return app
