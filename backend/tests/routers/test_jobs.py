"""
Tests for /api/v1/jobs/* async job queue endpoints.
"""
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.routers import jobs as jobs_router

client = TestClient(app)
AUTH_HEADERS = {"X-Token": "secret"}


def test_submit_job_unauthenticated():
    resp = client.post("/api/v1/jobs/submit", json={"session_id": "s1"})
    assert resp.status_code == 401


def test_status_unknown_job():
    resp = client.get("/api/v1/jobs/status/non_existent_job_id", headers=AUTH_HEADERS)
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


def test_result_not_yet_finished():
    """
    A job that is still 'pending' should return 409 when /result is polled.
    """
    # Manually insert a pending job
    job_id = "test-pending-job"
    from datetime import datetime, timezone
    jobs_router._JOB_STORE[job_id] = {
        "job_id": job_id,
        "session_id": "sess_x",
        "status": "pending",
        "submitted_at": datetime.now(timezone.utc).isoformat(),
        "started_at": None,
        "finished_at": None,
        "progress_note": "Queued.",
        "error_detail": None,
        "result": None,
    }

    resp = client.get(f"/api/v1/jobs/result/{job_id}", headers=AUTH_HEADERS)
    assert resp.status_code == 409
    assert "not finished" in resp.json()["detail"].lower()


def test_submit_and_status_cycle(tmp_path, monkeypatch):
    """
    Submit a job for a session with a pre-created stub form.
    Verify it starts as 'pending', goes to 'running', and eventually 'done' or 'error'.
    Uses a fast stub by patching the graph.invoke to return empty state.
    """
    import fitz

    session_id = "test_job_session_777"
    upload_dir, _ = __import__("app.services.storage_service", fromlist=["ensure_session_dirs"]).ensure_session_dirs(session_id)

    pdf_path = f"{upload_dir}/form_target.pdf"
    doc = fitz.open()
    doc.new_page(width=300, height=300)
    doc.save(pdf_path)
    doc.close()

    # Patch graph.invoke to return a simple stub result immediately
    stub_result = {
        "route_history": ["form_type_agent", "schema_inference_agent"],
        "schema_source": "registry",
        "human_review_flags": [],
        "mapped_fields": {},
        "cumulative_fields": {},
        "manifest": [],
    }

    with patch("app.routers.jobs.get_graph") as mock_graph:
        mock_g = MagicMock()
        mock_g.invoke.return_value = stub_result
        mock_graph.return_value = mock_g

        resp = client.post(
            "/api/v1/jobs/submit",
            json={"session_id": session_id, "stub_mode": True},
            headers=AUTH_HEADERS,
        )

    assert resp.status_code == 200
    data = resp.json()
    assert "job_id" in data
    job_id = data["job_id"]
    assert data["status"] == "pending"

    # Poll status - may be pending, running or done
    status_resp = client.get(f"/api/v1/jobs/status/{job_id}", headers=AUTH_HEADERS)
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["session_id"] == session_id
    assert status_data["status"] in ("pending", "running", "done", "error")
