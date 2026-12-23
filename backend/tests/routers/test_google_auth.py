"""
tests/routers/test_google_auth.py
---------------------------------
Unit tests for Google OAuth ID-token sign-in:
- /google/config reports enabled=False when GOOGLE_CLIENT_ID unset
- /google returns 503 when GOOGLE_CLIENT_ID unset
- /google rejects audience mismatch (401) and unverified email (401)
- /google verifies valid token claims, creates local User, and issues JWT access+refresh tokens
"""

from __future__ import annotations

import uuid
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.db.models import User
from app.db.session import SessionLocal
from app.main import app


def test_google_config_and_unconfigured_503(monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("VITE_GOOGLE_CLIENT_ID", raising=False)
    client = TestClient(app)

    cfg = client.get("/api/v1/auth/google/config")
    assert cfg.status_code == 200
    assert cfg.json() == {"enabled": False, "client_id": None}

    res = client.post("/api/v1/auth/google", json={"credential": "fake.google.token.value"})
    assert res.status_code == 503


def test_google_auth_rejects_wrong_audience_and_unverified_email(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "my-app.apps.googleusercontent.com")
    client = TestClient(app)

    bad_aud = MagicMock()
    bad_aud.status_code = 200
    bad_aud.json.return_value = {
        "aud": "other-app.apps.googleusercontent.com",
        "iss": "https://accounts.google.com",
        "email": "user@example.com",
        "email_verified": "true",
    }
    with patch("httpx.Client.get", return_value=bad_aud):
        r = client.post("/api/v1/auth/google", json={"credential": "tok.with.wrong.aud"})
        assert r.status_code == 401

    unverified = MagicMock()
    unverified.status_code = 200
    unverified.json.return_value = {
        "aud": "my-app.apps.googleusercontent.com",
        "iss": "https://accounts.google.com",
        "email": "user@example.com",
        "email_verified": "false",
    }
    with patch("httpx.Client.get", return_value=unverified):
        r = client.post("/api/v1/auth/google", json={"credential": "tok.unverified.email"})
        assert r.status_code == 401


def test_google_auth_valid_token_creates_user_and_issues_jwt(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "my-app.apps.googleusercontent.com")
    email = f"guser_{uuid.uuid4().hex[:8]}@example.com"
    client = TestClient(app)

    good = MagicMock()
    good.status_code = 200
    good.json.return_value = {
        "aud": "my-app.apps.googleusercontent.com",
        "iss": "https://accounts.google.com",
        "email": email,
        "email_verified": "true",
        "name": "Google Test User",
    }
    with patch("httpx.Client.get", return_value=good):
        r = client.post("/api/v1/auth/google", json={"credential": "valid.google.id.token"})
        assert r.status_code == 200
        body = r.json()
        assert body["access_token"]
        assert body["refresh_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["username"] == email

    db = SessionLocal()
    try:
        db.query(User).filter_by(username=email).delete()
        db.commit()
    finally:
        db.close()
