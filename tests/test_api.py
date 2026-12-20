import os
os.environ["DATABASE_URL"] = "sqlite:///./test.db"

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.limiter import limiter
from app.db import Base, engine


@pytest.fixture(autouse=True)
def fresh():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limiter.reset()
    yield


client = TestClient(app)
TEXT = "Artificial intelligence became an academic field in 1956 at Dartmouth."


def make_user(email="a@example.com"):
    client.post("/api/auth/register", json={"email": email, "full_name": "Ada Student", "password": "correct-horse-battery"})
    t = client.post("/api/auth/login", json={"email": email, "password": "correct-horse-battery"}).json()["access_token"]
    return {"Authorization": f"Bearer {t}"}


def test_register_login_me():
    h = make_user()
    assert client.get("/api/auth/me", headers=h).json()["email"] == "a@example.com"


def test_password_not_stored_plaintext():
    from app.db import SessionLocal
    from app.models import User
    make_user()
    with SessionLocal() as db:
        assert db.query(User).first().password_hash.startswith("$argon2")


def test_wrong_password_and_unknown_user_same_error():
    make_user()
    r1 = client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong-password-1"})
    r2 = client.post("/api/auth/login", json={"email": "no@example.com", "password": "wrong-password-1"})
    assert r1.status_code == r2.status_code == 401 and r1.json() == r2.json()


def test_requires_auth():
    assert client.post("/api/verification/submit", json={"text": TEXT}).status_code == 401
    assert client.get("/api/verification/history", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_submit_and_history():
    h = make_user()
    r = client.post("/api/verification/submit", json={"text": TEXT, "subject": "Computer Science"}, headers=h)
    assert r.status_code == 201 and r.json()["status"] == "pending"
    assert len(client.get("/api/verification/history", headers=h).json()) == 1


def test_students_cannot_access_each_others_sessions():
    a, b = make_user("a@example.com"), make_user("b@example.com")
    sid = client.post("/api/verification/submit", json={"text": TEXT}, headers=a).json()["id"]
    assert client.get(f"/api/verification/{sid}", headers=b).status_code == 404
    assert client.delete(f"/api/verification/{sid}", headers=b).status_code == 404
    assert client.get(f"/api/verification/{sid}", headers=a).status_code == 200


def test_input_validation():
    h = make_user()
    assert client.post("/api/verification/submit", json={"text": "short"}, headers=h).status_code == 422
    assert client.post("/api/verification/submit", json={"text": "x" * 20001}, headers=h).status_code == 422


def test_control_characters_stripped():
    h = make_user()
    r = client.post("/api/verification/submit", json={"text": TEXT + "\x00\x07"}, headers=h).json()
    assert "\x00" not in client.get(f"/api/verification/{r['id']}", headers=h).json()["original_text"]


def test_account_deletion_removes_data():
    h = make_user()
    client.post("/api/verification/submit", json={"text": TEXT}, headers=h)
    assert client.delete("/api/auth/me", headers=h).status_code == 204
    assert client.get("/api/auth/me", headers=h).status_code == 401


def test_login_rate_limited():
    codes = [client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong-password-1"}).status_code for _ in range(12)]
    assert 429 in codes
