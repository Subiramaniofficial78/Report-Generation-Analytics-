"""Pytest fixtures for testing models, report exports, scheduling, email, and routes."""

import pytest

from app import bcrypt, create_app
from app.models import User, db
from app.services.seed_data import seed_all


@pytest.fixture()
def app(tmp_path):
    """Create an isolated Flask app with in-memory SQLite and temp reports folder."""
    flask_app = create_app("testing")
    flask_app.config["REPORTS_DIR"] = str(tmp_path / "generated_reports")

    with flask_app.app_context():
        db.create_all()
        seed_all(bcrypt=bcrypt)
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth_client(client, app):
    """Test client authenticated as the seeded admin user."""
    response = client.post(
        "/login",
        data={"username": "admin", "password": "Admin@123"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    return client


@pytest.fixture()
def admin_user(app):
    return User.query.filter_by(username="admin").first()
