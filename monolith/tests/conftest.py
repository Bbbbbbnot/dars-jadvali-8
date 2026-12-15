import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SEED_DEMO"] = "0"
os.environ["CONFLICT_MODE"] = "local"

from app import create_app, seed_demo  # noqa: E402
from models import db  # noqa: E402


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("CONFLICT_MODE", "local")
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "SECRET_KEY": "test"})
    with app.app_context():
        seed_demo()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()
