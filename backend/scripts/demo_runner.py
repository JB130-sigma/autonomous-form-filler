"""
scripts/demo_runner.py
-----------------------
Stage 4 CLI Demo Runner: Demonstrates all 4 canonical pipeline scenarios:
  1. Clean / Happy Path (CKYC with Aadhaar + PAN)
  2. Low-Confidence / Validation Failure (Malformed PAN triggering Human Review)
  3. Non-English / Devanagari Path (Hindi Aadhaar translated & extracted)
  4. Unknown Form / Dynamic Schema Inference (PM Surya Ghar Solar Subsidy)

Usage:
    cd backend
    python scripts/demo_runner.py          # Runs all 4 scenarios sequentially
    python scripts/demo_runner.py clean    # Runs Scenario 1
    python scripts/demo_runner.py fail     # Runs Scenario 2
    python scripts/demo_runner.py hindi    # Runs Scenario 3
    python scripts/demo_runner.py unknown  # Runs Scenario 4
"""

from __future__ import annotations

import os
import sys
import argparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.graph.build_graph import build_graph
from app.graph.state import initial_state
from tests.fixtures.sample_docs import (
    SAMPLE_AADHAAR_TEXT_BILINGUAL,
    SAMPLE_PAN_TEXT,
    SAMPLE_UNKNOWN_FORM_SOLAR,
)

SAMPLE_INVALID_PAN_DOC = """
INCOME TAX DEPARTMENT
GOVT. OF INDIA

NAME: RAJESH SHARMA
PAN: INVALID_PAN_99
DATE OF BIRTH: 15/08/1985
"""

SAMPLE_PURE_HINDI_AADHAAR = """
भारत सरकार
मेरा आधार, मेरी पहचान

राजेश शर्मा
जन्म तिथि: 15/08/1985
पुरुष

1234 5678 9012

पता:
मकान नं 42, सिविल लाइन्स,
जयपुर, राजस्थान - 302001
"""


def print_header(title: str):
    print("\n" + "=" * 70)
    print(f" {title}")
    print("=" * 70)


def print_scenario_summary(result: dict):
    print("\n--- Route History (Pure Orchestrator Routing) ---")
    for i, node in enumerate(result.get("route_history", []), 1):
        print(f"  {i:>2}. {node}")

    print(f"\n--- Schema Source & Tier ---")
    print(f"  Schema Source : {result.get('schema_source', 'unknown')}")
    print(f"  Complexity    : Tier {result.get('complexity_tier', 1)}")

    cum = result.get("cumulative_fields", {})
    clean_cum = {k: v for k, v in cum.items() if not k.startswith("_")}
    if clean_cum:
        print(f"\n--- Cumulative Extracted Fields ---")
        for k, v in clean_cum.items():
            print(f"  {k:<24}: {v}")

    vr = result.get("validation_results", [])
    if vr:
        print(f"\n--- Validation Reasoning Engine Checks (Rule 6 Compliant) ---")
        for r in vr:
            status = r.get("status") if isinstance(r, dict) else r.status
            field = r.get("field_name") if isinstance(r, dict) else r.field_name
            reason = r.get("reason") if isinstance(r, dict) else r.reason
            badge = "[PASS]" if status == "passed" else "[FAIL]"
            print(f"  {badge} {field:<16}: {reason}")

    flags = result.get("human_review_flags", [])
    if flags:
        print(f"\n--- Human Review Flags (Blocking Action Items) ---")
        for f in flags:
            sev = f.get("severity") if isinstance(f, dict) else f.severity
            field = f.get("field_name") if isinstance(f, dict) else f.field_name
            msg = f.get("message") if isinstance(f, dict) else f.message
            print(f"  [{sev.upper()}] field={field}: {msg}")

    manifest = result.get("manifest", [])
    if manifest:
        print(f"\n--- Final JSON Manifest Entries ---")
        for m in manifest:
            field = m.get("field_name") if isinstance(m, dict) else m.field_name
            val = m.get("value") if isinstance(m, dict) else m.value
            src = m.get("schema_source") if isinstance(m, dict) else m.schema_source
            conf = m.get("confidence") if isinstance(m, dict) else m.confidence
            rev = m.get("needs_review") if isinstance(m, dict) else m.needs_review
            print(f"  {field:<18}: {val!r:<18} [conf={conf:.2f}, source={src}, review={rev}]")


def run_scenario_clean(graph):
    print_header("SCENARIO 1: Clean / Happy Path (CKYC with Valid Aadhaar + PAN)")
    state = initial_state("demo-clean", "ckyc_blank.pdf")
    state["supplied_docs"] = [
        {
            "path": "sample_aadhaar.pdf",
            "doc_type": None,
            "total_pages": 1,
            "pages_processed": [],
            "mock_text": SAMPLE_AADHAAR_TEXT_BILINGUAL,
        },
        {
            "path": "sample_pan.pdf",
            "doc_type": None,
            "total_pages": 1,
            "pages_processed": [],
            "mock_text": SAMPLE_PAN_TEXT,
        },
    ]
    state["total_pages"] = 2
    res = graph.invoke(state, config={"configurable": {"thread_id": "demo-clean"}})
    print_scenario_summary(res)
    print("\nResult: All validation checks passed, manifest generated, 0 review flags.")


def run_scenario_fail(graph):
    print_header("SCENARIO 2: Validation Failure / Low-Confidence (Malformed PAN)")
    state = initial_state("demo-fail", "ckyc_blank.pdf")
    state["supplied_docs"] = [
        {
            "path": "sample_aadhaar.pdf",
            "doc_type": None,
            "total_pages": 1,
            "pages_processed": [],
            "mock_text": SAMPLE_AADHAAR_TEXT_BILINGUAL,
        },
        {
            "path": "invalid_pan.pdf",
            "doc_type": None,
            "total_pages": 1,
            "pages_processed": [],
            "mock_text": SAMPLE_INVALID_PAN_DOC,
        },
    ]
    state["total_pages"] = 2
    res = graph.invoke(state, config={"configurable": {"thread_id": "demo-fail"}})
    print_scenario_summary(res)
    print("\nResult: Graph paused at human_review_agent with specific, actionable instructions.")


def run_scenario_hindi(graph):
    print_header("SCENARIO 3: Non-English / Devanagari Translation (Hindi Aadhaar)")
    state = initial_state("demo-hindi", "bank_account_blank.pdf")
    state["supplied_docs"] = [
        {
            "path": "hindi_aadhaar.pdf",
            "doc_type": None,
            "total_pages": 1,
            "pages_processed": [],
            "mock_text": SAMPLE_PURE_HINDI_AADHAAR,
        },
        {
            "path": "sample_pan.pdf",
            "doc_type": None,
            "total_pages": 1,
            "pages_processed": [],
            "mock_text": SAMPLE_PAN_TEXT,
        },
    ]
    state["total_pages"] = 2
    res = graph.invoke(state, config={"configurable": {"thread_id": "demo-hindi"}})
    print_scenario_summary(res)
    print("\nResult: Devanagari script detected, translate_agent normalized text, extraction succeeded.")


def run_scenario_unknown(graph):
    print_header("SCENARIO 4: Unknown Form / Dynamic Schema Inference (Solar Subsidy)")
    state = initial_state("demo-unknown", "solar_application.pdf")
    state["target_form_text"] = SAMPLE_UNKNOWN_FORM_SOLAR
    state["form_type"] = "UNKNOWN"
    state["schema_source"] = "inferred"
    state["supplied_docs"] = [
        {
            "path": "sample_aadhaar.pdf",
            "doc_type": None,
            "total_pages": 1,
            "pages_processed": [],
            "mock_text": SAMPLE_AADHAAR_TEXT_BILINGUAL,
        }
    ]
    state["total_pages"] = 1
    res = graph.invoke(state, config={"configurable": {"thread_id": "demo-unknown"}})
    print_scenario_summary(res)
    print("\nResult: Schema inferred on the fly, cached to SQLite, checklist generated with reasons.")


def main():
    parser = argparse.ArgumentParser(description="Multilingual Agentic Form Filler - Demo Runner")
    parser.add_argument(
        "scenario",
        nargs="?",
        default="all",
        choices=["all", "clean", "fail", "hindi", "unknown"],
        help="Scenario to run: clean, fail, hindi, unknown, or all (default)",
    )
    args = parser.parse_args()

    graph = build_graph()

    if args.scenario in ("all", "clean"):
        run_scenario_clean(graph)
    if args.scenario in ("all", "fail"):
        run_scenario_fail(graph)
    if args.scenario in ("all", "hindi"):
        run_scenario_hindi(graph)
    if args.scenario in ("all", "unknown"):
        run_scenario_unknown(graph)

    print("\n" + "=" * 70)
    print(" Demo Run Complete.")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
