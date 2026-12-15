import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CONFLICT_API_KEY", "test-kalit")
    return create_app().test_client()


@pytest.fixture
def auth():
    return {"X-API-Key": "test-kalit"}
