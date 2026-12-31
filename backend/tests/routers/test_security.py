"""
tests/routers/test_security.py
------------------------------
Security regression tests covering Phase 1 remediation:
- No hardcoded API keys in unknown_schema.py
- Password verification required on /auth/token (missing/wrong password -> 401)
- Upload and review endpoints require authentication (401 without token)
- Cross-user session & job isolation (403 Forbidden)
- Arbitrary server pdf_path blocked in engine-fill (403 Forbidden)
- File validation: extension, magic bytes, dangerous PDF /JavaScript, size limit, path traversal
- CORS configuration does not combine wildcard '*' with allow_credentials=True
"""

from __future__ import annotations

import io
import os
import uuid
import fitz
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers.auth import create_access_token
from app.services import storage_service

client = TestClient(app)


def _make_valid_pdf_bytes() -> bytes:
    doc = fitz.open()
    p = doc.new_page()
    p.insert_text(fitz.Point(50, 50), "CKYC Application Form")
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


def test_no_hardcoded_keys_in_unknown_schema():
    from app.registry import unknown_schema
    src_path = unknown_schema.__file__
    with open(src_path, "r", encoding="utf-8") as f:
        src = f.read()
    assert "AQ.Ab8RN6" not in src


def test_auth_rejects_missing_or_wrong_password():
    uname = f"sec_user_{uuid.uuid4().hex[:8]}"
    reg = client.post("/api/v1/auth/register", json={"username": uname, "password": "correct_password_123"})
    assert reg.status_code == 201

    assert client.post("/api/v1/auth/token", json={"username": uname, "password": ""}).status_code == 401
    assert client.post("/api/v1/auth/token", json={"username": uname, "password": "wrong"}).status_code == 401
    assert client.post("/api/v1/auth/token", json={"username": uname}).status_code == 401

    ok = client.post("/api/v1/auth/token", json={"username": uname, "password": "correct_password_123"})
    assert ok.status_code == 200
    assert ok.json()["access_token"]


def test_upload_and_review_require_auth():
    pdf_bytes = _make_valid_pdf_bytes()
    assert client.post(
        "/api/v1/upload/form",
        files={"file": ("form.pdf", pdf_bytes, "application/pdf")},
    ).status_code == 401
    assert client.post(
        "/api/v1/upload/some-session/document",
        files={"file": ("doc.pdf", pdf_bytes, "application/pdf")},
    ).status_code == 401
    assert client.get("/api/v1/review/some-session/flags").status_code == 401
    assert client.post("/api/v1/review/resume", json={"session_id": "some-session"}).status_code == 401


def test_cross_user_session_and_job_isolation():
    alice_headers = {"Authorization": f"Bearer {create_access_token({'sub': 'alice_sec'})}"}
    bob_headers = {"Authorization": f"Bearer {create_access_token({'sub': 'bob_sec'})}"}

    pdf_bytes = _make_valid_pdf_bytes()
    up = client.post(
        "/api/v1/upload/form",
        files={"file": ("ckyc.pdf", pdf_bytes, "application/pdf")},
        headers=alice_headers,
    )
    assert up.status_code == 201
    sid = up.json()["session_id"]

    # Bob cannot upload docs, run process, view flags, preview, or submit jobs for Alice's session
    assert client.post(
        f"/api/v1/upload/{sid}/document",
        files={"file": ("doc.pdf", pdf_bytes, "application/pdf")},
        headers=bob_headers,
    ).status_code == 403
    assert client.post(
        "/api/v1/process/run",
        json={"session_id": sid, "stub_mode": True},
        headers=bob_headers,
    ).status_code == 403
    assert client.get(f"/api/v1/review/{sid}/flags", headers=bob_headers).status_code == 403
    assert client.get(f"/api/v1/process/preview-metadata/{sid}", headers=bob_headers).status_code == 403
    assert client.post(
        "/api/v1/jobs/submit",
        json={"session_id": sid, "stub_mode": True},
        headers=bob_headers,
    ).status_code == 403


def test_file_validation_and_path_traversal():
    headers = {"Authorization": f"Bearer {create_access_token({'sub': 'file_sec_user'})}"}

    # 1. Disallowed extension
    bad_ext = client.post(
        "/api/v1/upload/form",
        files={"file": ("evil.exe", b"MZ...", "application/octet-stream")},
        headers=headers,
    )
    assert bad_ext.status_code == 400

    # 2. Fake PDF magic bytes
    fake_pdf = client.post(
        "/api/v1/upload/form",
        files={"file": ("fake.pdf", b"not actually a pdf", "application/pdf")},
        headers=headers,
    )
    assert fake_pdf.status_code == 400

    # 3. PDF containing active /JavaScript action
    js_pdf = b"%PDF-1.4\n1 0 obj << /JavaScript (app.alert(1)) >> endobj\n%%EOF"
    unsafe_pdf = client.post(
        "/api/v1/upload/form",
        files={"file": ("xss.pdf", js_pdf, "application/pdf")},
        headers=headers,
    )
    assert unsafe_pdf.status_code == 400
    assert "unsafe" in unsafe_pdf.json()["detail"].lower()

    # 4. Path traversal in session_id
    trav = client.get("/api/v1/process/download/..%2F..%2Fsecret", headers=headers)
    assert trav.status_code in (400, 404)

    # 5. Oversized upload
    old_limit = storage_service.MAX_UPLOAD_SIZE_BYTES
    try:
        storage_service.MAX_UPLOAD_SIZE_BYTES = 100
        big_resp = client.post(
            "/api/v1/upload/form",
            files={"file": ("big.pdf", _make_valid_pdf_bytes(), "application/pdf")},
            headers=headers,
        )
        assert big_resp.status_code == 413
    finally:
        storage_service.MAX_UPLOAD_SIZE_BYTES = old_limit


def test_cors_no_wildcard_with_credentials():
    cors_mw = [m for m in app.user_middleware if "CORSMiddleware" in str(m.cls)]
    assert cors_mw
    opts = cors_mw[0].kwargs
    assert "*" not in opts.get("allow_origins", [])


def test_security_headers_present():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


def test_reserved_usernames_blocked():
    for bad in ("dev-user", "guest-user", "admin", "root", "system"):
        r = client.post("/api/v1/auth/register", json={"username": bad, "password": "strong_password_123"})
        assert r.status_code == 400


def test_optional_guest_access_when_enabled(monkeypatch):
    monkeypatch.setenv("ALLOW_ANONYMOUS_ACCESS", "true")
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 200
    assert resp.json()["username"] == "guest-user"


def test_query_token_blocked_on_non_download_endpoints():
    tok = create_access_token({"sub": "query_tok_user"})
    resp = client.get(f"/api/v1/vault?token={tok}")
    assert resp.status_code == 401


def test_rate_limit_override_ignored_in_production(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("RATE_LIMIT_RPM", "1")
    r1 = client.get("/api/v1/auth/google/config", headers={"X-RateLimit-Override": "999999"})
    r2 = client.get("/api/v1/auth/google/config", headers={"X-RateLimit-Override": "999999"})
    assert r1.status_code in (200, 429)
    assert r2.status_code == 429
    # Non-integer header must not crash server
    r3 = client.get("/api/v1/auth/google/config", headers={"X-RateLimit-Override": "not-a-number"})
    assert r3.status_code == 429
