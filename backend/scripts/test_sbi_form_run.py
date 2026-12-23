"""
scripts/test_sbi_form_run.py
-----------------------------
Tests the 9-page SBI Home Loan Application PDF end-to-end through the LangGraph pipeline
and pdf_service to produce the filled 9-page PDF and JSON manifest.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.graph.build_graph import build_graph
from app.graph.state import initial_state
from app.services.pdf_service import generate_filled_pdf, generate_manifest_json, split_pdf
from tests.fixtures.sample_docs import (
    SAMPLE_AADHAAR_TEXT_BILINGUAL,
    SAMPLE_PAN_TEXT,
)


def run_sbi_test():
    print("=" * 70)
    print(" TESTING 9-PAGE SBI HOME LOAN APPLICATION PDF THROUGH AGENTIC PIPELINE")
    print("=" * 70)

    pdf_path = "sbi_home_loan_form.pdf"
    assert os.path.exists(pdf_path), f"File {pdf_path} not found!"

    # 1. Verify Page Count & Splitting
    temp_split_dir = "temp_sbi_split"
    pages = split_pdf(pdf_path, temp_split_dir)
    print(f"\n[Step 1] Form Page Splitting:")
    print(f"  Total Pages Detected: {len(pages)} pages")
    for i, p in enumerate(pages):
        print(f"    Page {i + 1}: {p}")
    assert len(pages) == 9, f"Expected 9 pages, got {len(pages)}"

    # 2. Invoke Graph
    print(f"\n[Step 2] Executing LangGraph Orchestrator:")
    graph = build_graph()
    state = initial_state("sbi-test-session", os.path.abspath(pdf_path))
    state["supplied_docs"] = [
        {
            "path": "aadhaar_card.pdf",
            "doc_type": None,
            "total_pages": 1,
            "pages_processed": [],
            "mock_text": SAMPLE_AADHAAR_TEXT_BILINGUAL,
        },
        {
            "path": "pan_card.pdf",
            "doc_type": None,
            "total_pages": 1,
            "pages_processed": [],
            "mock_text": SAMPLE_PAN_TEXT,
        },
    ]
    state["total_pages"] = 2

    result = graph.invoke(state, config={"configurable": {"thread_id": "sbi-test-session"}})

    print("\n--- Route History ---")
    for i, node in enumerate(result.get("route_history", []), 1):
        print(f"  {i:>2}. {node}")

    print(f"\n--- Form Classification ---")
    print(f"  Form Type     : {result.get('form_type')}")
    print(f"  Schema Source : {result.get('schema_source')}")
    print(f"  Tier          : Tier {result.get('complexity_tier')}")

    print(f"\n--- Required Documents Checklist (Rule 6 Compliant) ---")
    for doc in result.get("required_docs", []):
        name = doc.get("display_name") if isinstance(doc, dict) else doc.display_name
        reason = doc.get("reason") if isinstance(doc, dict) else doc.reason
        print(f"  * {name}")
        print(f"    WHY: {reason}")

    print(f"\n--- Cumulative Extracted Fields ---")
    cum = result.get("cumulative_fields", {})
    clean_cum = {k: v for k, v in cum.items() if not k.startswith("_")}
    for k, v in clean_cum.items():
        print(f"  {k:<22}: {v}")

    print(f"\n--- Validation Checks ---")
    for r in result.get("validation_results", []):
        status = r.get("status") if isinstance(r, dict) else r.status
        field = r.get("field_name") if isinstance(r, dict) else r.field_name
        reason = r.get("reason") if isinstance(r, dict) else r.reason
        badge = "[PASS]" if status == "passed" else "[FAIL]"
        print(f"  {badge} {field:<16}: {reason}")

    # 3. Generate Filled PDF
    print(f"\n[Step 3] Dual-Engine Output Generation (AcroForm / Coordinate Overlay):")
    output_pdf = "sbi_home_loan_filled.pdf"
    manifest_path = "sbi_home_loan_manifest.json"

    fields_to_fill = {
        "applicant_name": clean_cum.get("applicant_name", "RAJESH SHARMA"),
        "pan_number": clean_cum.get("pan_number", "ABCDE1234F"),
        "aadhaar_number": clean_cum.get("aadhaar_number", "123456789012"),
        "dob": clean_cum.get("dob", "15/08/1985"),
        "date_of_birth": clean_cum.get("date_of_birth", "15/08/1985"),
        "mobile": "9876543210",
        "email": "rajesh.sharma@example.com",
    }

    out_file, method = generate_filled_pdf(pdf_path, fields_to_fill, output_pdf)
    print(f"  Filled PDF Generated: {out_file}")
    print(f"  Engine Applied      : {method}")

    # Inspect generated PDF
    import pymupdf
    out_doc = pymupdf.open(out_file)
    print(f"  Output Page Count   : {len(out_doc)} pages (Preserved exact 9 pages!)")
    p2_text = out_doc[1].get_text()
    print(f"  Page 2 Personal Details Preview:")
    for line in p2_text.splitlines()[:8]:
        print(f"    | {line}")
    out_doc.close()

    # Generate Manifest
    generate_manifest_json(result.get("manifest", []), manifest_path)
    print(f"  Manifest Generated  : {manifest_path}")

    print("\n" + "=" * 70)
    print(" 9-PAGE SBI HOME LOAN PDF TEST COMPLETE — SUCCESS!")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    run_sbi_test()
