"""
app/engine/cli.py
-----------------
Universal Form Filler CLI.
Usage:
  python -m app.engine.cli fill --pdf blank.pdf --profile profile.json --out filled.pdf [--sample]
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from typing import Any, Optional

from app.engine.canonical_profile import build_canonical_profile_from_dict
from app.engine.field_detector import discover_form_schema
from app.engine.mapper import map_schema_to_profile
from app.engine.renderer import render_filled_pdf
from app.engine.semantic_typer import type_form_schema
from app.engine.triage import triage_document
from app.engine.verifier import verify_filled_pdf


def run_form_fill_pipeline(
    pdf_path: str,
    profile: str | dict[str, Any],
    output_path: str,
    sample_mode: bool = False,
    report_path: Optional[str] = None,
) -> dict:
    """
    Executes the complete 7-stage universal form-filling pipeline:
    Triage -> Discovery -> Semantic Typing -> Profile Loading -> Mapping -> Render -> Verify
    """
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"Blank form PDF not found: {pdf_path}")

    # Stage 0: Triage
    triage_report = triage_document(pdf_path)

    # Stage 1: Field Discovery
    schema = discover_form_schema(pdf_path)

    # Stage 2: Semantic Typing
    typed_schema = type_form_schema(schema)

    # Stage 3: Canonical Profile Ingestion
    profile_data: dict[str, Any] = {}
    if isinstance(profile, dict):
        profile_data = profile
    elif isinstance(profile, str) and profile and os.path.exists(profile):
        with open(profile, "r", encoding="utf-8") as f:
            profile_data = json.load(f)

    canonical_profile = build_canonical_profile_from_dict(profile_data)

    # Stage 4: Mapping and Normalization
    plan = map_schema_to_profile(typed_schema, canonical_profile)

    # Stage 5: Precision Rendering
    render_filled_pdf(
        input_pdf_path=pdf_path,
        output_pdf_path=output_path,
        plan=plan,
        sample_mode=sample_mode,
    )

    # Stage 6: 8-Point Verification
    rep_path = report_path or os.path.splitext(output_path)[0] + "_fill_report.json"
    report = verify_filled_pdf(output_path, plan, report_output_path=rep_path)

    return {
        "status": report.status,
        "filled_pdf": output_path,
        "fill_report": rep_path,
        "total_fields": report.total_fields,
        "filled_count": len(report.filled),
        "needs_review_count": len(report.needs_review),
        "n_a_count": len(report.n_a),
        "triage": triage_report.model_dump(),
        "report": report.model_dump(),
    }


def main():
    parser = argparse.ArgumentParser(description="Universal Autonomous PDF Form Filler Engine")
    subparsers = parser.add_subparsers(dest="command")

    fill_parser = subparsers.add_parser("fill", help="Fill any PDF form from a canonical profile")
    fill_parser.add_argument("--pdf", required=True, help="Path to blank PDF form")
    fill_parser.add_argument("--profile", required=True, help="Path to user profile JSON")
    fill_parser.add_argument("--out", required=True, help="Destination path for filled PDF")
    fill_parser.add_argument("--sample", action="store_true", help="Enable sample watermark mode")
    fill_parser.add_argument("--report", help="Destination path for fill_report.json")

    args = parser.parse_args()

    if args.command == "fill":
        try:
            result = run_form_fill_pipeline(
                pdf_path=args.pdf,
                profile=args.profile,
                output_path=args.out,
                sample_mode=args.sample,
                report_path=args.report,
            )
            print("\n" + "=" * 60)
            print("  UNIVERSAL FORM FILLING PIPELINE COMPLETED")
            print("=" * 60)
            print(f" Status:           {result['status']}")
            print(f" Filled PDF:       {result['filled_pdf']}")
            print(f" Fill Report:      {result['fill_report']}")
            print(f" Total Fields:     {result['total_fields']}")
            print(f" Successfully Set: {result['filled_count']}")
            print(f" Marked N/A:       {result['n_a_count']}")
            print(f" Needs Review:     {result['needs_review_count']}")
            print("=" * 60 + "\n")
        except Exception as e:
            print(f"\n[ERROR] Form filling pipeline failed: {e}", file=sys.stderr)
            sys.exit(1)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
