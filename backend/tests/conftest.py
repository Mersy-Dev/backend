import os
import socket
import tempfile
import uuid
from pathlib import Path

import pytest

_TEST_DATABASE_PATH = Path(tempfile.gettempdir()) / f"verifai-tests-{uuid.uuid4().hex}.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DATABASE_PATH.as_posix()}"
os.environ["EMBEDDING_WARMUP_ON_STARTUP"] = "false"
os.environ["SEMANTIC_SCHOLAR_SNIPPETS_ENABLED"] = "false"

from fastapi.testclient import TestClient

from app.db import Base, engine
from app.limiter import limiter
from app import models as _models
from app.services.retrieval_limits import (
    reference_submission_quota,
    search_submission_quota,
    source_request_limiter,
)
from alembic import command
from alembic.config import Config

_ALEMBIC_CONFIG_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"
command.upgrade(Config(str(_ALEMBIC_CONFIG_PATH)), "head")

from app.main import app


_original_socket_connect = socket.socket.connect


def _blocked_socket_connect(sock, address):
    host = address[0] if isinstance(address, tuple) and address else address
    if host in {"127.0.0.1", "::1", "localhost"}:
        return _original_socket_connect(sock, address)
    raise RuntimeError("Real network access is blocked in backend tests")


@pytest.fixture(scope="session", autouse=True)
def remove_temporary_database():
    yield
    engine.dispose()
    _TEST_DATABASE_PATH.unlink(missing_ok=True)


@pytest.fixture(autouse=True)
def clean_database(monkeypatch, request):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    limiter.reset()
    search_submission_quota.clear()
    reference_submission_quota.clear()
    source_request_limiter.reset()
    if request.node.get_closest_marker("network") is None:
        for variable in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
        ):
            monkeypatch.delenv(variable, raising=False)
        monkeypatch.setattr(socket.socket, "connect", _blocked_socket_connect)
        monkeypatch.setattr(source_request_limiter, "wait", lambda: None)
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
