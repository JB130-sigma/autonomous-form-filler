import io
import fitz
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import storage_service

client = TestClient(app)
AUTH_HEADERS = {"X-Token": "secret"}


@pytest.fixture
def mock_session_form(tmp_path, monkeypatch):
    """Creates a sample PDF and associates it with a test session."""
    session_id = "test_preview_session_123"
    upload_dir, _ = storage_service.ensure_session_dirs(session_id)

    pdf_path = f"{upload_dir}/form_target.pdf"
    doc = fitz.open()
    page = doc.new_page(width=300, height=300)
    # Draw sample rect and text
    page.draw_rect(fitz.Rect(50, 50, 200, 70), color=(0, 0, 0))
    page.insert_text(fitz.Point(50, 45), "Applicant Name:", fontsize=10)
    doc.save(pdf_path)
    doc.close()

    return session_id, pdf_path


def test_preview_page_unauthenticated():
    resp = client.get("/api/v1/process/preview-page/sess_123/0")
    assert resp.status_code == 401


def test_preview_page_not_found():
    resp = client.get("/api/v1/process/preview-page/non_existent_session/0", headers=AUTH_HEADERS)
    assert resp.status_code == 404
    assert "Target form not found" in resp.json()["detail"]


def test_preview_page_and_metadata_success(mock_session_form):
    session_id, _ = mock_session_form

    # 1. Test metadata endpoint
    meta_resp = client.get(f"/api/v1/process/preview-metadata/{session_id}", headers=AUTH_HEADERS)
    assert meta_resp.status_code == 200
    meta = meta_resp.json()
    assert meta["session_id"] == session_id
    assert meta["total_pages"] == 1
    assert "fields" in meta

    # 2. Test valid page PNG endpoint
    page_resp = client.get(f"/api/v1/process/preview-page/{session_id}/0", headers=AUTH_HEADERS)
    assert page_resp.status_code == 200
    assert page_resp.headers["content-type"] == "image/png"
    # Verify PNG magic number: 89 50 4E 47 0D 0A 1A 0A
    assert page_resp.content.startswith(b"\x89PNG\r\n\x1a\n")

    # 3. Test out of range page
    oor_resp = client.get(f"/api/v1/process/preview-page/{session_id}/5", headers=AUTH_HEADERS)
    assert oor_resp.status_code == 400
    assert "out of range" in oor_resp.json()["detail"]
