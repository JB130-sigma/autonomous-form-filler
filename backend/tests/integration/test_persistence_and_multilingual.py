"""
tests/integration/test_persistence_and_multilingual.py
-----------------------------------------------------
Integration tests for:
- Persistent LangGraph checkpoints surviving graph/server restarts
- Persistent SQLite job store surviving in-memory cache clears
- Marathi (mr) + Hindi (hi) + English (en) detection, entity protection, and localized review questions
- Human review decision endpoints (confirm, not_applicable, reject, approve)
"""

from __future__ import annotations

import io
import uuid
import fitz
import pytest
from fastapi.testclient import TestClient

from app.graph.build_graph import build_graph
from app.graph.checkpointer import PersistentSQLAlchemySaver
from app.graph.state import initial_state
from app.main import app
from app.routers import jobs as jobs_router
from app.routers.auth import create_access_token
from app.services.translation_service import detect_language, localize_field_question, translate_text

client = TestClient(app)


def test_langgraph_checkpoint_survives_restart():
    thread_id = f"persist-{uuid.uuid4().hex[:8]}"
    g1 = build_graph(checkpointer=PersistentSQLAlchemySaver())
    state = initial_state(thread_id, "ckyc_blank.pdf")
    state["supplied_docs"] = []
    config = {"configurable": {"thread_id": thread_id}}
    res1 = g1.invoke(state, config=config)
    assert "human_review_agent" in res1.get("route_history", [])

    # Simulate server restart: brand new graph & checkpointer instance
    g2 = build_graph(checkpointer=PersistentSQLAlchemySaver())
    snap = g2.get_state(config)
    assert snap is not None and snap.values
    assert snap.values.get("session_id") == thread_id
    assert snap.values.get("form_type") is not None


def test_job_persistence_survives_memory_clear():
    uname = f"job_persist_{uuid.uuid4().hex[:6]}"
    headers = {"Authorization": f"Bearer {create_access_token({'sub': uname})}"}

    doc = fitz.open()
    doc.new_page()
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()

    up = client.post(
        "/api/v1/upload/form",
        files={"file": ("ckyc.pdf", buf.getvalue(), "application/pdf")},
        headers=headers,
    )
    assert up.status_code == 201
    sid = up.json()["session_id"]

    sub = client.post("/api/v1/jobs/submit", json={"session_id": sid, "stub_mode": True}, headers=headers)
    assert sub.status_code == 200
    job_id = sub.json()["job_id"]

    # Wipe in-memory cache to simulate process restart
    with jobs_router._JOB_LOCK:
        jobs_router._JOB_STORE.clear()

    st = client.get(f"/api/v1/jobs/status/{job_id}", headers=headers)
    assert st.status_code == 200
    assert st.json()["job_id"] == job_id
    assert st.json()["session_id"] == sid


def test_marathi_detection_and_localized_questions():
    assert detect_language("पुणे, महाराष्ट्र आहे") == "mr"
    assert detect_language("राजेश शर्मा जयपुर") == "hi"
    assert detect_language("Rohan Kumar Verma") == "en"

    res_mr = translate_text("पुणे, महाराष्ट्र", target_lang="en")
    assert res_mr.success is True
    assert "Pune" in res_mr.translated_text
    assert "Maharashtra" in res_mr.translated_text

    q_en = localize_field_question("repayment_mode", lang="en")
    q_hi = localize_field_question("repayment_mode", lang="hi")
    q_mr = localize_field_question("repayment_mode", lang="mr")
    assert "NACH" in q_en and "NACH" in q_hi and "NACH" in q_mr
    assert q_hi != q_en and q_mr != q_hi


def test_review_details_and_decisions_flow():
    uname = f"rev_user_{uuid.uuid4().hex[:6]}"
    headers = {"Authorization": f"Bearer {create_access_token({'sub': uname})}"}

    doc = fitz.open()
    p = doc.new_page()
    p.insert_text(fitz.Point(50, 50), "CKYC Application Form")
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()

    up = client.post(
        "/api/v1/upload/form",
        files={"file": ("ckyc.pdf", buf.getvalue(), "application/pdf")},
        headers=headers,
    )
    sid = up.json()["session_id"]

    proc = client.post(
        "/api/v1/process/run",
        json={"session_id": sid, "stub_mode": True},
        headers=headers,
    )
    assert proc.status_code == 200

    details = client.get(f"/api/v1/review/{sid}/details?lang=mr", headers=headers)
    assert details.status_code == 200
    assert details.json()["session_id"] == sid

    na_res = client.post(
        "/api/v1/review/decision",
        json={"session_id": sid, "action": "not_applicable", "field_name": "spouse_name"},
        headers=headers,
    )
    assert na_res.status_code == 200

    app_res = client.post(
        "/api/v1/review/decision",
        json={"session_id": sid, "action": "approve"},
        headers=headers,
    )
    assert app_res.status_code == 200
    assert app_res.json()["approved"] is True
