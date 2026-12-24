TEXT = "Artificial intelligence became an academic field in 1956 at Dartmouth."


def test_register_login_me(client, auth_headers):
    assert client.get("/api/auth/me", headers=auth_headers).json()["email"] == "a@example.com"


def test_password_not_stored_plaintext(make_user):
    from app.db import SessionLocal
    from app.models import User

    make_user()
    with SessionLocal() as db:
        assert db.query(User).first().password_hash.startswith("$argon2")


def test_wrong_password_and_unknown_user_same_error(client, make_user):
    make_user()
    r1 = client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong-password-1"})
    r2 = client.post("/api/auth/login", json={"email": "no@example.com", "password": "wrong-password-1"})
    assert r1.status_code == r2.status_code == 401 and r1.json() == r2.json()


def test_requires_auth(client):
    assert client.post("/api/verification/submit", json={"text": TEXT}).status_code == 401
    assert client.get("/api/verification/history", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_submit_and_history(client, auth_headers):
    r = client.post("/api/verification/submit", json={"text": TEXT, "subject": "Computer Science"}, headers=auth_headers)
    assert r.status_code == 201 and r.json()["status"] == "pending"
    assert len(client.get("/api/verification/history", headers=auth_headers).json()) == 1


def test_students_cannot_access_each_others_sessions(client, make_user):
    a, b = make_user("a@example.com"), make_user("b@example.com")
    sid = client.post("/api/verification/submit", json={"text": TEXT}, headers=a).json()["id"]
    assert client.get(f"/api/verification/{sid}", headers=b).status_code == 404
    assert client.delete(f"/api/verification/{sid}", headers=b).status_code == 404
    assert client.get(f"/api/verification/{sid}", headers=a).status_code == 200


def test_input_validation(client, auth_headers):
    assert client.post("/api/verification/submit", json={"text": "short"}, headers=auth_headers).status_code == 422
    assert client.post("/api/verification/submit", json={"text": "x" * 20001}, headers=auth_headers).status_code == 422


def test_control_characters_stripped(client, auth_headers):
    r = client.post("/api/verification/submit", json={"text": TEXT + "\x00\x07"}, headers=auth_headers).json()
    assert "\x00" not in client.get(f"/api/verification/{r['id']}", headers=auth_headers).json()["original_text"]


def test_account_deletion_removes_data(client, auth_headers):
    client.post("/api/verification/submit", json={"text": TEXT}, headers=auth_headers)
    assert client.delete("/api/auth/me", headers=auth_headers).status_code == 204
    assert client.get("/api/auth/me", headers=auth_headers).status_code == 401


def test_login_rate_limited(client):
    codes = [client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong-password-1"}).status_code for _ in range(12)]
    assert 429 in codes
