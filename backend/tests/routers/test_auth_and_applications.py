"""
tests/routers/test_auth_and_applications.py
-------------------------------------------
Tests complete auth lifecycle (register, login, refresh token, server-side logout, profile),
application lifecycle (create, list, ownership-enforced delete, retention cleanup), and 429 rate limiting.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db.models import Application, User
from app.db.session import SessionLocal
from app.main import app


def test_auth_refresh_profile_and_logout():
    client = TestClient(app)
    uname = f"u_{uuid.uuid4().hex[:10]}"
    pw = "StrongPass123!"

    r_reg = client.post("/api/v1/auth/register", json={"username": uname, "password": pw})
    assert r_reg.status_code == 201

    r_tok = client.post("/api/v1/auth/token", json={"username": uname, "password": pw})
    assert r_tok.status_code == 200
    body = r_tok.json()
    access = body["access_token"]
    refresh = body["refresh_token"]
    assert access and refresh

    # Refresh cannot be used directly as Bearer access token
    r_bad = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {refresh}"})
    assert r_bad.status_code == 401

    # Profile works with valid access token
    r_me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert r_me.status_code == 200
    assert r_me.json()["username"] == uname

    # Refresh issues a new valid access token
    r_ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert r_ref.status_code == 200
    new_access = r_ref.json()["access_token"]

    # Logout revokes tokens cleanly
    r_out = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": refresh},
        headers={"Authorization": f"Bearer {new_access}"},
    )
    assert r_out.status_code == 200

    # Revoked access and refresh tokens must now fail with 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_access}"}).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh}).status_code == 401

    # Cleanup user
    db = SessionLocal()
    try:
        db.query(User).filter_by(username=uname).delete()
        db.commit()
    finally:
        db.close()


def test_application_crud_ownership_and_retention():
    client = TestClient(app)
    u1 = f"owner_{uuid.uuid4().hex[:8]}"
    u2 = f"other_{uuid.uuid4().hex[:8]}"
    for u in (u1, u2):
        client.post("/api/v1/auth/register", json={"username": u, "password": "Password1!"})
    t1 = client.post("/api/v1/auth/token", json={"username": u1, "password": "Password1!"}).json()["access_token"]
    t2 = client.post("/api/v1/auth/token", json={"username": u2, "password": "Password1!"}).json()["access_token"]

    r_create = client.post("/api/v1/applications", json={"form_type": "CKYC"}, headers={"Authorization": f"Bearer {t1}"})
    assert r_create.status_code == 201
    sid = r_create.json()["session_id"]

    # Other user cannot delete u1's application
    r_forbid = client.delete(f"/api/v1/applications/{sid}", headers={"Authorization": f"Bearer {t2}"})
    assert r_forbid.status_code == 403

    # Owner deletes application cleanly
    r_del = client.delete(f"/api/v1/applications/{sid}", headers={"Authorization": f"Bearer {t1}"})
    assert r_del.status_code == 200 and r_del.json()["deleted"] is True

    # Retention cleanup removes expired application owned by u1
    r_old = client.post("/api/v1/applications", json={"form_type": "PAN_APPLICATION"}, headers={"Authorization": f"Bearer {t1}"})
    old_sid = r_old.json()["session_id"]
    db = SessionLocal()
    try:
        row = db.query(Application).filter_by(session_id=old_sid).first()
        row.updated_at = datetime.now(timezone.utc) - timedelta(days=45)
        db.commit()
    finally:
        db.close()

    r_clean = client.post("/api/v1/applications/retention/cleanup?retention_days=30", headers={"Authorization": f"Bearer {t1}"})
    assert r_clean.status_code == 200
    assert old_sid in r_clean.json()["deleted_sessions"]


def test_rate_limiter_enforces_429(monkeypatch):
    monkeypatch.setenv("ENV", "test")
    client = TestClient(app)
    headers = {"X-Enforce-RateLimit": "1", "X-RateLimit-Override": "3"}
    statuses = [client.get("/api/v1/auth/me", headers=headers).status_code for _ in range(4)]
    assert statuses[-1] == 429
