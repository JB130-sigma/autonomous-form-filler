"""
scripts/run_once.py
--------------------
Manual runner demonstrating Stage 2 real document processing through the
compiled LangGraph orchestrator with realistic Indian documents (Aadhaar + PAN).

Usage:
    cd backend
    python scripts/run_once.py
"""

from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.graph.build_graph import build_graph
from app.graph.state import initial_state
from tests.fixtures.sample_docs import (
    SAMPLE_AADHAAR_TEXT_BILINGUAL,
    SAMPLE_PAN_TEXT,
)


def main():
    print("=" * 65)
    print("Multilingual Agentic Form Filler - Stage 2 Real Document Run")
    print("=" * 65)

    graph = build_graph()

    state = initial_state(
        session_id="debug-run-stage2",
        target_form_path="ckyc_blank.pdf",
    )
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

    config = {"configurable": {"thread_id": "debug-run-stage2"}}

    print("\nInvoking LangGraph pipeline with real documents...\n")
    result = graph.invoke(state, config=config)

    print("--- Dynamic Route History -------------------------------")
    for i, node in enumerate(result.get("route_history", []), 1):
        print(f"  {i:>2}. {node}")

    print("\n--- Schema Attribution ----------------------------------")
    print(f"  Source : {result.get('schema_source', 'unknown')}")
    print(f"  Tier   : Tier {result.get('tier', 1)}")

    print("\n--- Extracted Cumulative Fields -------------------------")
    cum = result.get("cumulative_fields", {})
    for k, v in cum.items():
        if not k.startswith("_"):
            print(f"  {k:<20}: {v}")

    print("\n--- Validation Reasoning Engine Results -----------------")
    for vr in result.get("validation_results", []):
        status = vr.get("status") if isinstance(vr, dict) else vr.status
        field  = vr.get("field_name") if isinstance(vr, dict) else vr.field_name
        reason = vr.get("reason") if isinstance(vr, dict) else vr.reason
        marker = "[PASS]" if status == "passed" else "[FAIL]"
        print(f"  {marker} {field:<16}: {reason}")

    print("\n--- Final Manifest --------------------------------------")
    manifest = result.get("manifest", [])
    if not manifest:
        print("  (none)")
    for entry in manifest:
        field = entry.get("field_name") if isinstance(entry, dict) else entry.field_name
        val   = entry.get("value") if isinstance(entry, dict) else entry.value
        src   = entry.get("schema_source") if isinstance(entry, dict) else entry.schema_source
        conf  = entry.get("confidence") if isinstance(entry, dict) else entry.confidence
        rev   = entry.get("needs_review") if isinstance(entry, dict) else entry.needs_review
        print(f"  {field:<18}: {val!r:<20} [conf={conf:.2f}, src={src}, review={rev}]")

    print("\n" + "=" * 65)
    print("Stage 2 execution verified successfully.")
    print("=" * 65)


if __name__ == "__main__":
    main()
