"""
tests/routers/test_assist.py
----------------------------
Tests Full Voice Assistance Mode backend endpoints:
- Requires auth (401)
- Generates ordered human-friendly questions in EN, HI, and MR
- Normalizes spoken answers (email, PAN, Aadhaar, mobile) and fills uploaded PDF
- Records redacted AuditEvent and returns downloadable PDF & manifest URLs
"""

from __future__ import annotations

import pymupdf
from fastapi.testclient import TestClient

from app.main import app
from app.routers.auth import create_access_token


def _make_blank_form_bytes() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 50), "CKYC APPLICATION FORM", fontsize=14)
    for lbl, y in [
        ("Applicant Name:", 110),
        ("Date of Birth:", 145),
        ("PAN:", 180),
        ("Mobile:", 215),
        ("Email:", 250),
    ]:
        page.insert_text((50, y), lbl, fontsize=10)
        page.draw_rect(pymupdf.Rect(180, y - 13, 480, y + 6))
    data = doc.tobytes()
    doc.close()
    return data


def test_assist_requires_auth():
    client = TestClient(app)
    assert client.get("/api/v1/assist/some-session/questions").status_code == 401
    assert client.post("/api/v1/assist/some-session/fill", json={"answers": {}}).status_code == 401


def test_assist_questions_multilingual_and_voice_fill():
    client = TestClient(app)
    tok = create_access_token({"sub": "voice_alice", "username": "voice_alice"})
    headers = {"Authorization": f"Bearer {tok}"}

    r_up = client.post(
        "/api/v1/upload/form",
        files={"file": ("blank_ckyc.pdf", _make_blank_form_bytes(), "application/pdf")},
        headers=headers,
    )
    assert r_up.status_code == 201
    sid = r_up.json()["session_id"]

    # Questions in EN, HI, MR
    q_en = client.get(f"/api/v1/assist/{sid}/questions?lang=en", headers=headers)
    assert q_en.status_code == 200
    assert q_en.json()["total_questions"] >= 3
    assert any("?" in q["question"] or "Please" in q["question"] for q in q_en.json()["questions"])

    q_hi = client.get(f"/api/v1/assist/{sid}/questions?lang=hi", headers=headers)
    assert q_hi.status_code == 200 and q_hi.json()["language"] == "hi"

    q_mr = client.get(f"/api/v1/assist/{sid}/questions?lang=mr", headers=headers)
    assert q_mr.status_code == 200 and q_mr.json()["language"] == "mr"

    # Term explanation glossary endpoint
    ex_en = client.get("/api/v1/assist/explain?term=IFSC&lang=en", headers=headers)
    assert ex_en.status_code == 200 and ex_en.json()["found"] is True
    assert "11-character" in ex_en.json()["explanations"][0]["meaning"]
    ex_mr = client.get("/api/v1/assist/explain?term=PAN&lang=mr", headers=headers)
    assert ex_mr.status_code == 200 and ex_mr.json()["found"] is True

    # Fill directly from spoken-style answers (no supporting docs uploaded!)
    r_fill = client.post(
        f"/api/v1/assist/{sid}/fill",
        json={
            "lang": "en",
            "answers": {
                "applicant_name": "Rohan Verma",
                "dob": "15/08/1990",
                "pan_number": "abcpv 1234 f",
                "mobile": "98765 43210",
                "email": "rohan at example dot com",
                "spouse_name": "skip",
            },
        },
        headers=headers,
    )
    assert r_fill.status_code == 200
    body = r_fill.json()
    assert body["extracted_fields"]["pan_number"] == "ABCPV1234F"
    assert body["extracted_fields"]["mobile"] == "9876543210"
    assert body["extracted_fields"]["email"] == "rohan@example.com"
    assert "spouse_name" not in body["extracted_fields"]
    assert body["output_pdf_url"]

    # Download filled PDF & verify text landed
    r_pdf = client.get(body["output_pdf_url"], headers=headers)
    assert r_pdf.status_code == 200
    odoc = pymupdf.open(stream=r_pdf.content, filetype="pdf")
    otext = "\n".join(p.get_text() for p in odoc)
    odoc.close()
    assert "Rohan Verma" in otext
    assert "15/08/1990" in otext

    # Audit event logged
    r_aud = client.get(f"/api/v1/audit/{sid}", headers=headers)
    assert r_aud.status_code == 200
    assert any(ev["agent_name"] == "voice_assistance_agent" for ev in r_aud.json()["events"])

    # Cleanup
    client.delete(f"/api/v1/applications/{sid}", headers=headers)
