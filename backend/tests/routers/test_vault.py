import io
import pymupdf
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def _auth_headers(username: str) -> dict[str, str]:
    client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": "strong_password_123"},
    )
    resp = client.post(
        "/api/v1/auth/token",
        json={"username": username, "password": "strong_password_123"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _make_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def test_vault_requires_auth():
    resp = client.get("/api/v1/vault")
    assert resp.status_code == 401


def test_vault_save_reuse_profile_and_delete():
    headers = _auth_headers("vault_tester_01")

    # 1. Upload first blank form
    form1 = client.post(
        "/api/v1/upload/form",
        headers=headers,
        files={"file": ("blank_form_1.pdf", io.BytesIO(_make_pdf_bytes("Application Form\nName: ____")), "application/pdf")},
    )
    assert form1.status_code == 201
    sid1 = form1.json()["session_id"]

    # 2. Upload supporting doc -> auto-saved to vault
    doc_bytes = _make_pdf_bytes("PAN Card\nName: Aarav Sharma\nABCDE1234F")
    up_doc = client.post(
        f"/api/v1/upload/{sid1}/document",
        headers=headers,
        files={"file": ("my_pan.pdf", io.BytesIO(doc_bytes), "application/pdf")},
        data={"doc_type": "pan"},
    )
    assert up_doc.status_code == 201
    vault_doc_id = up_doc.json()["vault_doc_id"]
    assert vault_doc_id

    # 3. Verify vault lists saved doc
    vault = client.get("/api/v1/vault", headers=headers)
    assert vault.status_code == 200
    docs = vault.json()["documents"]
    assert any(d["doc_id"] == vault_doc_id and d["doc_type"] == "pan" for d in docs)

    # 4. Upload second blank form & attach saved doc WITHOUT re-uploading
    form2 = client.post(
        "/api/v1/upload/form",
        headers=headers,
        files={"file": ("blank_form_2.pdf", io.BytesIO(_make_pdf_bytes("Second Form\nPAN: ____")), "application/pdf")},
    )
    assert form2.status_code == 201
    sid2 = form2.json()["session_id"]

    attach = client.post(
        f"/api/v1/vault/documents/{vault_doc_id}/attach/{sid2}?doc_type=pan",
        headers=headers,
    )
    assert attach.status_code == 200
    assert attach.json()["session_id"] == sid2

    # 5. Update and delete profile field
    prof = client.put(
        "/api/v1/vault/profile",
        headers=headers,
        json={"fields": {"full_name": "Aarav Sharma", "pan": "ABCDE1234F"}},
    )
    assert prof.status_code == 200
    assert prof.json()["profile_fields"]["full_name"] == "Aarav Sharma"

    del_field = client.delete("/api/v1/vault/profile/pan", headers=headers)
    assert del_field.status_code == 200
    assert "pan" not in del_field.json()["profile_fields"]

    # 6. Delete saved vault document
    del_doc = client.delete(f"/api/v1/vault/documents/{vault_doc_id}", headers=headers)
    assert del_doc.status_code == 200
    assert del_doc.json()["deleted"] is True

    # Cleanup test sessions
    client.delete(f"/api/v1/applications/{sid1}", headers=headers)
    client.delete(f"/api/v1/applications/{sid2}", headers=headers)
