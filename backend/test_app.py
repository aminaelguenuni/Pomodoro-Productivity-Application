"""Automated tests for the FocusFlow API.
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app as app_module  # noqa: E402

USER = {"full_name": "Test User", "email": "test@example.com", "password": "password123"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "DB_PATH", tmp_path / "test.db")
    app_module.init_db()
    app_module.app.config["TESTING"] = True
    sent = []
    monkeypatch.setattr(app_module.resend.Emails, "send", lambda params: sent.append(params))
    with app_module.app.test_client() as c:
        c.sent_emails = sent
        yield c


def register(client, **overrides):
    return client.post("/api/register", json={**USER, **overrides})


def test_register_success(client):
    res = register(client)
    assert res.status_code == 201
    assert res.get_json()["user"]["email"] == USER["email"]


def test_register_duplicate_email(client):
    register(client)
    assert register(client).status_code == 409


def test_register_validation(client):
    assert register(client, full_name="").status_code == 400
    assert register(client, email="not-an-email").status_code == 400
    assert register(client, password="short").status_code == 400


def test_login_success_and_me(client):
    register(client)
    client.post("/api/logout")
    res = client.post("/api/login", json={"email": USER["email"], "password": USER["password"]})
    assert res.status_code == 200
    assert client.get("/api/me").get_json()["user"]["full_name"] == USER["full_name"]


def test_login_wrong_password(client):
    register(client)
    res = client.post("/api/login", json={"email": USER["email"], "password": "wrongpassword"})
    assert res.status_code == 401


def test_me_requires_login(client):
    assert client.get("/api/me").status_code == 401


def test_update_profile(client):
    register(client)
    res = client.put("/api/profile", json={"full_name": "New Name", "email": "new@example.com"})
    assert res.status_code == 200
    assert res.get_json()["user"]["full_name"] == "New Name"
    assert res.get_json()["user"]["email"] == "new@example.com"


def test_update_profile_requires_login(client):
    res = client.put("/api/profile", json={"full_name": "X", "email": "x@example.com"})
    assert res.status_code == 401


def test_logout(client):
    register(client)
    assert client.post("/api/logout").status_code == 200
    assert client.get("/api/me").status_code == 401


def test_forgot_password_unknown_email_sends_nothing(client):
    res = client.post("/api/forgot-password", json={"email": "nobody@example.com"})
    assert res.status_code == 200
    assert client.sent_emails == []


def test_full_password_reset_flow(client):
    register(client)
    client.post("/api/logout")
    assert client.post("/api/forgot-password", json={"email": USER["email"]}).status_code == 200
    assert len(client.sent_emails) == 1

    token = re.search(r"token=([\w-]+)", client.sent_emails[0]["text"]).group(1)
    res = client.post("/api/reset-password", json={"token": token, "password": "brandnewpass1"})
    assert res.status_code == 200

    # New password works, old one does not
    assert client.post("/api/login", json={"email": USER["email"], "password": "brandnewpass1"}).status_code == 200
    assert client.post("/api/login", json={"email": USER["email"], "password": USER["password"]}).status_code == 401

    # Token cannot be reused
    assert client.post("/api/reset-password", json={"token": token, "password": "anotherpass1"}).status_code == 400


def test_reset_password_invalid_token(client):
    res = client.post("/api/reset-password", json={"token": "bogus", "password": "password123"})
    assert res.status_code == 400