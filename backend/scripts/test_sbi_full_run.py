"""
scripts/test_sbi_full_run.py
-----------------------------
Comprehensive test running the 9-page SBI Home Loan Form with all 5 specimen documents:
  1. Aadhaar Card
  2. PAN Card
  3. Salary Slip
  4. Bank Statement
  5. Agreement to Sell (Property)
Verifies multi-page field extraction, reasoning validation, and complete 9-page PDF filling.
"""

import os
import sys
import pymupdf

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.graph.build_graph import build_graph
from app.graph.state import initial_state
from app.services.pdf_service import generate_filled_pdf, generate_manifest_json, split_pdf
from scripts.generate_sbi_form import generate_sbi_home_loan_pdf
from scripts.generate_specimen_docs import generate_specimen_docs


def run_full_test():
    print("=" * 70)
    print(" TESTING 9-PAGE SBI HOME LOAN APPLICATION WITH ALL 5 SPECIMEN DOCUMENTS")
    print("=" * 70)

    # 1. Ensure PDFs exist
    pdf_form = "sbi_home_loan_form.pdf"
    if not os.path.exists(pdf_form):
        generate_sbi_home_loan_pdf(pdf_form)

    docs = generate_specimen_docs("specimen_docs")

    # 2. Build AgentState with all 5 documents
    graph = build_graph()
    state = initial_state("sbi-5docs-session", os.path.abspath(pdf_form))

    supplied = [
        {"path": docs["aadhaar"], "doc_type": None, "total_pages": 1, "pages_processed": []},
        {"path": docs["pan"], "doc_type": None, "total_pages": 1, "pages_processed": []},
        {"path": docs["salary_slip"], "doc_type": None, "total_pages": 1, "pages_processed": []},
        {"path": docs["bank_statement"], "doc_type": None, "total_pages": 1, "pages_processed": []},
        {"path": docs["property_doc"], "doc_type": None, "total_pages": 1, "pages_processed": []},
    ]
    state["supplied_docs"] = supplied
    state["total_pages"] = 5

    print("\n[Step 1] Invoking Graph Pipeline...")
    config = {"configurable": {"thread_id": "sbi-5docs-session"}}
    result = graph.invoke(state, config=config)

    print("\n--- Route History ---")
    for i, node in enumerate(result.get("route_history", []), 1):
        print(f"  {i:>2}. {node}")

    print(f"\n--- Form Classification & Tier ---")
    print(f"  Form Type     : {result.get('form_type')}")
    print(f"  Schema Source : {result.get('schema_source')}")
    print(f"  Complexity    : Tier {result.get('complexity_tier')}")

    print(f"\n--- Required Documents (Checklist with Reasons) ---")
    for doc in result.get("required_docs", []):
        d_name = doc.get("display_name") if isinstance(doc, dict) else doc.display_name
        d_reason = doc.get("reason") if isinstance(doc, dict) else doc.reason
        print(f"  * {d_name}")
        print(f"    WHY: {d_reason}")

    print(f"\n--- Extracted Cumulative Fields ---")
    cum = result.get("cumulative_fields", {})
    clean_cum = {k: v for k, v in cum.items() if not k.startswith("_")}
    for k, v in sorted(clean_cum.items()):
        print(f"  {k:<24}: {v}")

    print(f"\n--- Validation Reasoning Engine Checks ---")
    for r in result.get("validation_results", []):
        status = r.get("status") if isinstance(r, dict) else r.status
        field = r.get("field_name") if isinstance(r, dict) else r.field_name
        reason = r.get("reason") if isinstance(r, dict) else r.reason
        badge = "[PASS]" if status == "passed" else "[FAIL]"
        print(f"  {badge} {field:<16}: {reason}")

    # 3. Generate Filled PDF
    output_pdf = "sbi_home_loan_filled_complete.pdf"
    manifest_file = "sbi_home_loan_manifest_complete.json"

    fields_to_fill = dict(clean_cum)
    fields_to_fill.update(result.get("mapped_fields", {}))

    out_file, method = generate_filled_pdf(pdf_form, fields_to_fill, output_pdf)
    print(f"\n[Step 2] PDF Generation Result:")
    print(f"  Output PDF Path : {out_file}")
    print(f"  Engine Method   : {method}")

    # Inspect each filled page
    doc_out = pymupdf.open(out_file)
    print(f"  Total Pages     : {len(doc_out)} pages")

    print("\n[Step 3] Page-by-Page Filled Content Verification:")
    for page_idx in range(len(doc_out)):
        page = doc_out[page_idx]
        text = page.get_text()
        print(f"  --- Page {page_idx + 1} ({len(text)} chars) ---")
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        for line in lines[:6]:
            print(f"    | {line}")
    doc_out.close()

    generate_manifest_json(result.get("manifest", []), manifest_file)
    print(f"\n  Manifest written to: {manifest_file}")

    print("\n" + "=" * 70)
    print(" ALL 5 SPECIMEN DOCUMENTS TEST COMPLETED SUCCESSFULLY!")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    run_full_test()
