"""
tests/agents/test_decision_and_audit.py
---------------------------------------
Tests for Agent 9 (decision_agent) and runtime AuditEvent logging + PII redaction.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.agents.decision_agent import decision_agent
from app.db.models import Application, AuditEvent, Base
from app.db.session import SessionLocal, engine
from app.graph.state import initial_state
from app.main import app
from app.routers.auth import create_access_token
from app.services.audit_service import record_audit_event, redact_sensitive_text, serialize_audit_event


def test_decision_agent_routes_clean_state_to_continue():
    state = initial_state("dec-1", "blank.pdf")
    state["validation_results"] = [{"field_name": "pan_number", "status": "passed", "reason": "Valid"}]
    out = decision_agent(state)
    assert "decision_agent" in out["route_history"]
    assert out["confidence_decision"]["decision"] == "continue"


def test_decision_agent_routes_conflicts_and_low_conf_to_human_review():
    state = initial_state("dec-2", "blank.pdf")
    state["validation_results"] = [{"field_name": "pan_number", "status": "passed", "reason": "OK"}]
    state["low_confidence_pages"] = ["aadhaar.pdf:page_0"]
    state["cumulative_fields"] = {"_conflicts": {"applicant_name": ["Rajesh", "Ramesh"]}}
    out = decision_agent(state)
    assert out["confidence_decision"]["decision"] == "human_review"
    assert any(f["field_name"] == "applicant_name" and f["severity"] == "blocking" for f in out["human_review_flags"])


def test_audit_redaction_strips_secrets_pan_aadhaar():
    raw = "password=mysecret123 PAN ABCDE1234F Aadhaar 2345 6789 0124 eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1MSJ9.sig123456"
    clean = redact_sensitive_text(raw)
    assert "mysecret123" not in clean
    assert "ABCDE1234F" not in clean
    assert "2345 6789 0124" not in clean
    assert "eyJhbGciOiJIUzI1NiJ9" not in clean
    assert "XXXX-XXXX-0124" in clean
    assert "XXXXXX234F" in clean
    assert "[REDACTED_JWT]" in clean


def test_audit_endpoint_enforces_ownership_and_returns_redacted_events():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    sess_id = "audit-test-session-1"
    try:
        db.query(AuditEvent).filter_by(application_id=sess_id).delete()
        db.query(Application).filter_by(session_id=sess_id).delete()
        db.add(Application(session_id=sess_id, owner_username="alice", status="created"))
        db.commit()
        ev = record_audit_event(
            db,
            application_id=sess_id,
            owner_username="alice",
            agent_name="validate_agent",
            execution_status="failed",
            confidence_score=0.62,
            error_details="PAN ABCDE1234F mismatch; password=secretpass",
            human_decision="confirm: pan_number -> ABCDE1234F",
            metadata={"aadhaar_number": "234567890124", "token": "tok123"},
        )
        ser = serialize_audit_event(ev)
        assert ser["metadata"]["token"] == "[REDACTED]"
        assert "234567890124" not in str(ser["metadata"]["aadhaar_number"])
        assert "secretpass" not in (ser["error_details"] or "")
    finally:
        db.close()

    client = TestClient(app)
    alice_tok = create_access_token({"sub": "alice", "username": "alice"})
    bob_tok = create_access_token({"sub": "bob", "username": "bob"})

    r_alice = client.get(f"/api/v1/audit/{sess_id}", headers={"Authorization": f"Bearer {alice_tok}"})
    assert r_alice.status_code == 200
    assert r_alice.json()["count"] >= 1

    r_bob = client.get(f"/api/v1/audit/{sess_id}", headers={"Authorization": f"Bearer {bob_tok}"})
    assert r_bob.status_code == 403
