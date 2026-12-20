import os
import tempfile
import uuid
from pathlib import Path

import pytest

_TEST_DATABASE_PATH = Path(tempfile.gettempdir()) / f"verifai-tests-{uuid.uuid4().hex}.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DATABASE_PATH.as_posix()}"

from fastapi.testclient import TestClient

from app.db import Base, engine
from app.limiter import limiter
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def remove_temporary_database():
    yield
    engine.dispose()
    _TEST_DATABASE_PATH.unlink(missing_ok=True)


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    limiter.reset()
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_user(client):
    def create_user(email: str = "a@example.com") -> dict[str, str]:
        registered = client.post(
            "/api/auth/register",
            json={
                "email": email,
                "full_name": "Ada Student",
                "password": "correct-horse-battery",
            },
        )
        assert registered.status_code == 201
        token = client.post(
            "/api/auth/login",
            json={"email": email, "password": "correct-horse-battery"},
        )
        assert token.status_code == 200
        return {"Authorization": f"Bearer {token.json()['access_token']}"}

    return create_user


@pytest.fixture
def auth_headers(make_user):
    return make_user()
