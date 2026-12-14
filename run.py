"""Development server entry point."""

import os
from app import bcrypt, create_app
from app.models import db
from app.services.seed_data import seed_all

app = create_app(os.environ.get("FLASK_ENV", "development"))

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        seed_all(bcrypt=bcrypt)
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=app.config.get("DEBUG", True))
