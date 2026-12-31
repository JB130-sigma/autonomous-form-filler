"""
tests/integration/test_api.py
------------------------------
FastAPI endpoint integration tests using TestClient:
- Target form upload and session creation
- Supporting document upload
- Pipeline processing triggering LangGraph execution
- Review flags inspection and resolution via resume
- Output filled PDF and manifest download
"""

import io
import os
import pytest
from fastapi.testclient import TestClient
import pymupdf

from app.main import app
from app.routers.auth import create_access_token

client = TestClient(app)
auth_headers = {"Authorization": f"Bearer {create_access_token(data={'sub': 'test_admin'})}"}


@pytest.fixture
def dummy_pdf_bytes():
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text(pymupdf.Point(72, 100), "CKYC Application Form", fontsize=14)
    page.insert_text(pymupdf.Point(72, 150), "Applicant Name: ________________", fontsize=11)
    page.insert_text(pymupdf.Point(72, 180), "PAN Number: ____________________", fontsize=11)
    stream = io.BytesIO()
    doc.save(stream)
    doc.close()
    return stream.getvalue()


def test_api_upload_form_endpoint(dummy_pdf_bytes):
    response = client.post(
        "/api/v1/upload/form",
        files={"file": ("blank_ckyc.pdf", dummy_pdf_bytes, "application/pdf")},
        headers=auth_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert "session_id" in data
    assert data["total_pages"] == 1
    assert "blank_ckyc.pdf" in data["filename"]


def test_api_upload_document_endpoint(dummy_pdf_bytes):
    # 1. Create session first
    up_res = client.post(
        "/api/v1/upload/form",
        files={"file": ("target.pdf", dummy_pdf_bytes, "application/pdf")},
        headers=auth_headers,
    )
    session_id = up_res.json()["session_id"]

    # 2. Upload supporting document
    doc_res = client.post(
        f"/api/v1/upload/{session_id}/document",
        files={"file": ("aadhaar_card.pdf", dummy_pdf_bytes, "application/pdf")},
        headers=auth_headers,
    )
    assert doc_res.status_code == 201
    doc_data = doc_res.json()
    assert doc_data["session_id"] == session_id
    assert doc_data["doc_name"] == "aadhaar_card.pdf"


def test_api_process_run_endpoint(dummy_pdf_bytes):
    # 1. Upload form
    up_res = client.post(
        "/api/v1/upload/form",
        files={"file": ("ckyc_form.pdf", dummy_pdf_bytes, "application/pdf")},
        headers=auth_headers,
    )
    session_id = up_res.json()["session_id"]

    # 2. Run process with stub_mode=True
    proc_res = client.post(
        "/api/v1/process/run",
        json={"session_id": session_id, "stub_mode": True},
        headers=auth_headers,
    )
    assert proc_res.status_code == 200
    pdata = proc_res.json()
    assert pdata["session_id"] == session_id
    assert len(pdata["route_history"]) > 0
    assert "form_type_agent" in pdata["route_history"]


def test_api_review_and_resume_endpoint(dummy_pdf_bytes):
    # 1. Create and run session that triggers review
    up_res = client.post(
        "/api/v1/upload/form",
        files={"file": ("ckyc_form.pdf", dummy_pdf_bytes, "application/pdf")},
        headers=auth_headers,
    )
    session_id = up_res.json()["session_id"]

    client.post(
        "/api/v1/process/run",
        json={"session_id": session_id, "stub_mode": True},
        headers=auth_headers,
    )

    # 2. Check review flags
    flags_res = client.get(f"/api/v1/review/{session_id}/flags", headers=auth_headers)
    assert flags_res.status_code == 200
    fdata = flags_res.json()
    assert fdata["session_id"] == session_id

    # 3. Resume with corrected PAN number
    resume_res = client.post(
        "/api/v1/review/resume",
        json={
            "session_id": session_id,
            "corrections": {"pan_number": "ABCDE1234F"},
        },
        headers=auth_headers,
    )
    assert resume_res.status_code == 200
    rdata = resume_res.json()
    assert rdata["status"] == "resumed"
