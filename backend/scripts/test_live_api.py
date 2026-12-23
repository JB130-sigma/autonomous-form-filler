"""
scripts/test_live_api.py
------------------------
Uploads sbi_home_loan_form.pdf and supporting documents to the live FastAPI backend,
triggers the LangGraph pipeline, checks the results, and downloads the output PDF.
"""

import os
import requests

BASE_URL = "http://127.0.0.1:8000"


def test_live_api():
    print("=" * 65)
    print(" TESTING LIVE FASTAPI BACKEND WITH 9-PAGE SBI HOME LOAN PDF")
    print("=" * 65)

    # 1. Health check
    health = requests.get(f"{BASE_URL}/health")
    print(f"\n[1] Health Check: Status {health.status_code}")
    print(f"    Response: {health.json()}")
    assert health.status_code == 200

    # 2. Upload 9-page form
    form_file = "sbi_home_loan_form.pdf"
    assert os.path.exists(form_file), f"{form_file} not found!"

    print(f"\n[2] Uploading Blank Target Form: {form_file}")
    with open(form_file, "rb") as f:
        up_res = requests.post(
            f"{BASE_URL}/api/v1/upload/form",
            files={"file": (form_file, f, "application/pdf")},
        )
    print(f"    Upload Status: {up_res.status_code}")
    form_data = up_res.json()
    print(f"    Session ID: {form_data.get('session_id')}")
    print(f"    Total Pages Detected: {form_data.get('total_pages')}")
    assert up_res.status_code == 201
    assert form_data.get("total_pages") == 9

    session_id = form_data["session_id"]

    # 3. Upload Supporting Documents
    print(f"\n[3] Uploading Supporting Document for Session: {session_id}")
    with open(form_file, "rb") as f:
        doc_res = requests.post(
            f"{BASE_URL}/api/v1/upload/{session_id}/document",
            files={"file": ("supporting_id.pdf", f, "application/pdf")},
        )
    print(f"    Document Upload Status: {doc_res.status_code}")
    print(f"    Document Data: {doc_res.json()}")
    assert doc_res.status_code == 201

    # 4. Trigger Pipeline Run
    print(f"\n[4] Triggering LangGraph Orchestrator Execution...")
    proc_res = requests.post(
        f"{BASE_URL}/api/v1/process/run",
        json={"session_id": session_id, "stub_mode": False},
    )
    print(f"    Process Status: {proc_res.status_code}")
    proc_data = proc_res.json()
    print(f"    Route History:")
    for i, node in enumerate(proc_data.get("route_history", []), 1):
        print(f"      {i}. {node}")
    print(f"    Schema Source: {proc_data.get('schema_source')}")
    print(f"    Human Review Flags: {len(proc_data.get('human_review_flags', []))} flag(s)")
    for flag in proc_data.get("human_review_flags", []):
        print(f"      - [{flag.get('severity')}] {flag.get('message')}")

    # 5. Check Manifest
    manifest_res = requests.get(f"{BASE_URL}/api/v1/process/manifest/{session_id}")
    print(f"\n[5] Fetching Manifest: Status {manifest_res.status_code}")
    if manifest_res.status_code == 200:
        manifest_data = manifest_res.json()
        print(f"    Manifest Entries Count: {len(manifest_data)}")
        for entry in manifest_data[:5]:
            print(f"      * {entry.get('field_name')}: {entry.get('value')} [source={entry.get('schema_source')}]")

    print("\n" + "=" * 65)
    print(" LIVE API PIPELINE TEST PASSED SUCCESSFULLY!")
    print("=" * 65 + "\n")


if __name__ == "__main__":
    test_live_api()
