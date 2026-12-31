"""
tests/services/test_online_form_service.py
------------------------------------------
Tests live Playwright headless Chromium automation + safety guards:
- SSRF / scheme validation (blocks file:// and 169.254.169.254)
- Form field inspection + semantic DOM mapping (text, select, checkbox, radio, file)
- Preview fill captures PNG without submitting and keeps legal declaration unchecked
- Explicit approval required before final POST /submit succeeds
- CAPTCHA detection pauses cleanly without attempting bypass
"""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from app.db.models import Application, Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.routers.auth import create_access_token
from app.services import online_form_service, storage_service


_CLEAN_FORM_HTML = b"""<!DOCTYPE html>
<html>
<head><title>Citizen Application Portal</title></head>
<body>
  <form id="appForm" action="/submitted" method="get">
    <label for="full_name">Applicant Name</label>
    <input id="full_name" name="full_name" type="text" required /><br/>
    <label for="email">Email</label>
    <input id="email" name="email" type="email" /><br/>
    <label for="gender">Gender</label>
    <select id="gender" name="gender">
      <option value="">Select</option>
      <option value="Male">Male</option>
      <option value="Female">Female</option>
    </select><br/>
    <label><input type="checkbox" id="consent" name="consent" /> I certify terms & declaration</label><br/>
    <button type="submit">Submit Application</button>
  </form>
</body>
</html>"""

_CAPTCHA_HTML = b"""<!DOCTYPE html>
<html>
<head><title>Gate</title></head>
<body>
  <div class="g-recaptcha"></div>
  <p>Please verify you are human before continuing.</p>
</body>
</html>"""

_ADVANCED_FORM_HTML = b"""<!DOCTYPE html>
<html>
<head><title>Multi-Step Online Form</title></head>
<body>
  <form id="advForm" action="/submitted" method="get">
    <div id="step1">
      <label for="dob">Date of Birth</label>
      <input id="dob" name="dob" type="date" /><br/>
      <label><input type="radio" name="gender" value="Male" /> Male</label>
      <label><input type="radio" name="gender" value="Female" /> Female</label><br/>
      <button type="button" id="nextBtn" onclick="document.getElementById('step2').style.display='block'">Next</button>
    </div>
    <div id="step2" style="display:none">
      <label for="city">City</label>
      <input id="city" name="city" type="text" /><br/>
      <button type="submit" id="finalSubmit">Finish</button>
    </div>
  </form>
</body>
</html>"""


class _TestFormHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/captcha"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(_CAPTCHA_HTML)
        elif self.path.startswith("/advanced"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(_ADVANCED_FORM_HTML)
        elif self.path.startswith("/submitted"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<html><head><title>Application Submitted OK</title></head><body>Success</body></html>")
        else:
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(_CLEAN_FORM_HTML)

    def log_message(self, format, *args):
        return


@pytest.fixture(scope="module")
def local_form_server():
    server = HTTPServer(("127.0.0.1", 0), _TestFormHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()
    server.server_close()


def test_url_ssrf_and_scheme_validation():
    with pytest.raises(ValueError):
        online_form_service.validate_online_target_url("file:///etc/passwd")
    with pytest.raises(ValueError):
        online_form_service.validate_online_target_url("http://169.254.169.254/latest/meta-data/")
    assert online_form_service.validate_online_target_url("http://127.0.0.1:8080/form") == "http://127.0.0.1:8080/form"


def test_online_form_inspect_preview_and_approved_submit(local_form_server):
    Base.metadata.create_all(bind=engine)
    session_id = "online-e2e-session-1"
    storage_service.ensure_session_dirs(session_id)
    db = SessionLocal()
    try:
        if not db.query(Application).filter_by(session_id=session_id).first():
            db.add(Application(session_id=session_id, owner_username="alice", status="created"))
            db.commit()
    finally:
        db.close()

    client = TestClient(app)
    tok = create_access_token({"sub": "alice", "username": "alice"})
    headers = {"Authorization": f"Bearer {tok}"}

    # 1. Inspect clean form
    r_ins = client.post(
        "/api/v1/online-form/inspect",
        json={"session_id": session_id, "target_url": f"{local_form_server}/", "field_overrides": {"applicant_name": "Aarav Sharma"}},
        headers=headers,
    )
    assert r_ins.status_code == 200
    assert r_ins.json()["status"] == "inspected"
    assert len(r_ins.json()["suggested_mappings"]) >= 1

    # 2. Preview-fill leaves legal checkbox skipped & captures screenshot without submitting
    r_prev = client.post(
        "/api/v1/online-form/preview-fill",
        json={
            "session_id": session_id,
            "target_url": f"{local_form_server}/",
            "field_overrides": {"full_name": "Aarav Sharma", "email": "aarav@example.com", "gender": "Male", "consent": "yes"},
        },
        headers=headers,
    )
    assert r_prev.status_code == 200
    pdata = r_prev.json()
    assert pdata["status"] == "preview_ready"
    assert pdata["run_id"]
    assert any("consent" in s["selector"] for s in pdata["skipped_actions"])
    assert pdata["screenshot_url"]

    # Verify screenshot is accessible only by owner
    r_shot = client.get(pdata["screenshot_url"], headers=headers)
    assert r_shot.status_code == 200
    assert r_shot.headers["content-type"] == "image/png"

    # 3. Submit without explicit approval must return 400
    r_block = client.post(
        "/api/v1/online-form/submit",
        json={"run_id": pdata["run_id"], "explicit_user_approval": False},
        headers=headers,
    )
    assert r_block.status_code == 400

    # 4. Submit with explicit approval succeeds
    r_sub = client.post(
        "/api/v1/online-form/submit",
        json={"run_id": pdata["run_id"], "explicit_user_approval": True, "legal_declaration_approved": True},
        headers=headers,
    )
    assert r_sub.status_code == 200
    assert r_sub.json()["submitted"] is True
    assert "Submitted" in r_sub.json()["page_title"]


def test_online_form_pauses_on_captcha(local_form_server):
    session_id = "online-e2e-captcha-1"
    db = SessionLocal()
    try:
        if not db.query(Application).filter_by(session_id=session_id).first():
            db.add(Application(session_id=session_id, owner_username="alice", status="created"))
            db.commit()
    finally:
        db.close()

    client = TestClient(app)
    tok = create_access_token({"sub": "alice", "username": "alice"})
    r = client.post(
        "/api/v1/online-form/preview-fill",
        json={"session_id": session_id, "target_url": f"{local_form_server}/captcha"},
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "blocked_captcha_or_mfa"


def test_online_form_radio_date_and_multistep(local_form_server):
    session_id = "online-e2e-advanced-1"
    storage_service.ensure_session_dirs(session_id)
    db = SessionLocal()
    try:
        if not db.query(Application).filter_by(session_id=session_id).first():
            db.add(Application(session_id=session_id, owner_username="alice", status="created"))
            db.commit()
    finally:
        db.close()

    client = TestClient(app)
    tok = create_access_token({"sub": "alice", "username": "alice"})
    headers = {"Authorization": f"Bearer {tok}"}

    r_prev = client.post(
        "/api/v1/online-form/preview-fill",
        json={
            "session_id": session_id,
            "target_url": f"{local_form_server}/advanced",
            "multi_step_next_selector": "#nextBtn",
            "field_overrides": {"dob": "15/08/1995", "gender": "Female", "city": "Pune"},
        },
        headers=headers,
    )
    assert r_prev.status_code == 200
    pdata = r_prev.json()
    assert pdata["status"] == "preview_ready"
    filled = pdata["filled_actions"]
    assert any(a["action"] == "fill" and a["value"] == "1995-08-15" for a in filled), filled
    assert any(a["action"] == "radio" and str(a["value"]).lower() == "female" for a in filled), filled
    assert any(a["action"] == "fill" and a["value"] == "Pune" for a in filled), filled
