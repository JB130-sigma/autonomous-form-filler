"""
tests/routers/test_engine_fill.py
---------------------------------
Tests for the Engine -> LangGraph Bridge endpoint (POST /api/v1/process/engine-fill):
- 401 Unauthorized when unauthenticated
- 400 Bad Request when form PDF is missing
- 200 OK with full execution of 7-stage engine pipeline
- Download endpoints for engine-filled PDF and fill_report.json
"""

import os
import fitz
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers.auth import create_access_token

client = TestClient(app)


@pytest.fixture
def sample_blank_pdf():
    """Creates a temporary sample form PDF inside approved UPLOAD_DIR."""
    from app.services import storage_service
    sess_id = "test_engine_fill_fixture"
    upload_dir = storage_service.get_session_upload_dir(sess_id)
    pdf_path = os.path.join(upload_dir, "form_blank_form.pdf")
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    page.insert_text(fitz.Point(50, 95), "Applicant Name:", fontsize=10)
    page.draw_rect(fitz.Rect(50, 100, 300, 130), color=(0, 0, 0), width=1)
    doc.save(pdf_path)
    doc.close()
    return pdf_path


def test_engine_fill_unauthenticated_401(sample_blank_pdf):
    """Calling POST /api/v1/process/engine-fill without credentials must return 401."""
    resp = client.post(
        "/api/v1/process/engine-fill",
        json={"pdf_path": sample_blank_pdf, "profile_data": {"applicant_name": "Aarav Sharma"}},
    )
    assert resp.status_code == 401
    assert "Missing authentication credentials" in resp.json()["detail"]


def test_engine_fill_arbitrary_outside_path_403(tmp_path):
    """Calling with a pdf_path outside UPLOAD_DIR must return 403 Forbidden."""
    outside_pdf = str(tmp_path / "outside.pdf")
    token = create_access_token(data={"sub": "test_user"})
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.post(
        "/api/v1/process/engine-fill",
        json={"pdf_path": outside_pdf, "profile_data": {}},
        headers=headers,
    )
    assert resp.status_code == 403
    assert "approved upload storage" in resp.json()["detail"].lower()


def test_engine_fill_missing_pdf_400():
    """Calling with a non-existent session/PDF inside UPLOAD_DIR must return 400."""
    token = create_access_token(data={"sub": "test_user"})
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.post(
        "/api/v1/process/engine-fill",
        json={"session_id": "non_existent_engine_session", "profile_data": {}},
        headers=headers,
    )
    assert resp.status_code == 400
    assert "Form PDF not found" in resp.json()["detail"]


def test_engine_fill_success_and_downloads(sample_blank_pdf):
    """Calling with valid PDF and profile data executes 7 stages and allows file download."""
    token = create_access_token(data={"sub": "test_user"})
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "pdf_path": sample_blank_pdf,
        "profile_data": {
            "applicant_name": "Aarav Sharma",
        },
        "sample_mode": False,
    }

    resp = client.post(
        "/api/v1/process/engine-fill",
        json=payload,
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] in ("SUCCESS", "NEEDS_REVIEW")
    assert data["total_fields"] >= 1
    assert data["filled_count"] >= 1
    assert os.path.exists(data["output_pdf_path"])
    assert os.path.exists(data["fill_report_path"])
    assert "triage" in data
    assert "report" in data

    session_id = data["session_id"]

    # Test PDF download
    pdf_resp = client.get(f"/api/v1/process/download-engine/{session_id}", headers=headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert len(pdf_resp.content) > 0

    # Test Report download
    rep_resp = client.get(f"/api/v1/process/report/{session_id}", headers=headers)
    assert rep_resp.status_code == 200
    assert rep_resp.headers["content-type"] == "application/json"
    rep_json = rep_resp.json()
    assert "checks" in rep_json
    assert "status" in rep_json
