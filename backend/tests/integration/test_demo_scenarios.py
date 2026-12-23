"""
tests/integration/test_demo_scenarios.py
-----------------------------------------
Stage 4: Four canonical demo scenario tests covering the complete
system end-to-end for each major user path.

Scenario A — Clean/Happy Path:
  CKYC form, Aadhaar (bilingual) + PAN supplied, all validation passes,
  manifest written with schema_source="registry", no human review flags.

Scenario B — Low-Confidence / Validation Failure Path:
  CKYC form, malformed PAN supplied, validation fails,
  human_review_agent triggered with a blocking flag and actionable reason.

Scenario C — Non-English (Devanagari) Path:
  Bank Account Opening form, Aadhaar entirely in Hindi script,
  translate_agent fires before extraction continues,
  extraction ultimately succeeds after normalization.

Scenario D — Unknown Form / Schema Inference Path:
  Form NOT in the registry (PM Surya Ghar solar subsidy application),
  schema_inference_agent runs, schema_source="inferred",
  required_docs list has ≥ 2 entries each with a non-trivial reason.
"""

import pytest
from app.graph.build_graph import build_graph
from app.graph.state import initial_state
from tests.fixtures.sample_docs import (
    SAMPLE_AADHAAR_TEXT_BILINGUAL,
    SAMPLE_PAN_TEXT,
    SAMPLE_DISCHARGE_SUMMARY_TEXT,
    SAMPLE_HOSPITAL_BILL_INVALID_DATES,
    SAMPLE_UNKNOWN_FORM_SOLAR,
)

# ---------------------------------------------------------------------------
# Shared fixture: compiled graph (module-scoped, created once per file)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def graph():
    return build_graph()


# ---------------------------------------------------------------------------
# Scenario A — Clean / Happy Path
# ---------------------------------------------------------------------------

class TestScenarioACleanPath:
    """
    A CKYC form where all documents are valid and all validation checks pass.
    Expected: no human_review_flags generated, manifest has ≥ 3 entries,
    every entry carries schema_source='registry'.
    """

    @pytest.fixture(scope="class")
    def result(self, graph):
        state = initial_state("demo-a-clean", "ckyc_blank.pdf")
        state["supplied_docs"] = [
            {
                "path": "aadhaar.pdf",
                "doc_type": None,
                "total_pages": 1,
                "pages_processed": [],
                "mock_text": SAMPLE_AADHAAR_TEXT_BILINGUAL,
            },
            {
                "path": "pan.pdf",
                "doc_type": None,
                "total_pages": 1,
                "pages_processed": [],
                "mock_text": SAMPLE_PAN_TEXT,
            },
        ]
        state["total_pages"] = 2
        config = {"configurable": {"thread_id": "demo-a-clean"}}
        return graph.invoke(state, config=config)

    def test_a_all_key_agents_visited(self, result):
        history = result.get("route_history", [])
        for node in ["form_type_agent", "document_guidance_agent", "ocr_agent",
                     "doc_classify_agent", "extract_agent", "validate_agent", "map_agent"]:
            assert node in history, f"Expected node '{node}' in route_history: {history}"

    def test_a_translate_agent_fired_for_bilingual_aadhaar(self, result):
        """Bilingual Aadhaar triggers translate_agent before extraction completes."""
        history = result.get("route_history", [])
        assert "translate_agent" in history, (
            "translate_agent must appear for Devanagari-containing Aadhaar document"
        )

    def test_a_schema_source_is_registry(self, result):
        assert result.get("schema_source") == "registry"

    def test_a_key_fields_extracted(self, result):
        cum = result.get("cumulative_fields", {})
        assert cum.get("applicant_name", "").upper() == "RAJESH SHARMA"
        assert cum.get("pan_number") == "ABCDE1234F"
        assert cum.get("aadhaar_number") == "123456789012"

    def test_a_all_validation_checks_passed(self, result):
        vr = result.get("validation_results", [])
        assert len(vr) >= 1
        failed = [
            r for r in vr
            if (isinstance(r, dict) and r.get("status") == "failed")
        ]
        assert len(failed) == 0, f"Unexpected validation failures: {failed}"

    def test_a_manifest_has_registry_entries(self, result):
        manifest = result.get("manifest", [])
        assert len(manifest) >= 3
        for entry in manifest:
            assert entry.get("schema_source") == "registry"

    def test_a_no_blocking_review_flags(self, result):
        flags = result.get("human_review_flags", [])
        blocking = [
            f for f in flags
            if (isinstance(f, dict) and f.get("severity") == "blocking")
        ]
        assert len(blocking) == 0, f"Unexpected blocking flags in clean path: {blocking}"

    def test_a_required_docs_all_have_reasons(self, result):
        required = result.get("required_docs", [])
        assert len(required) >= 2
        for doc in required:
            reason = doc.get("reason") if isinstance(doc, dict) else doc.reason
            assert reason and len(reason) > 20, (
                f"Document reason is too short or empty: '{reason}'"
            )
            assert reason.lower().strip() not in ("required", "needed", "mandatory"), (
                "Reason must be a plain-language WHY, not just 'required'"
            )


# ---------------------------------------------------------------------------
# Scenario B — Low-Confidence / Validation Failure Path
# ---------------------------------------------------------------------------

SAMPLE_INVALID_PAN_DOC = """
INCOME TAX DEPARTMENT
GOVT. OF INDIA

NAME: RAJESH SHARMA
PAN: INVALID_PAN_99
DATE OF BIRTH: 15/08/1985
"""

SAMPLE_AADHAAR_ONLY_TEXT = """
GOVERNMENT OF INDIA
Rajesh Sharma
DOB: 15/08/1985
1234 5678 9012
Address: House No 42, Civil Lines, Jaipur 302001
"""


class TestScenarioBValidationFailure:
    """
    A CKYC form where the PAN document contains a malformed PAN number.
    Expected: validate_agent produces a 'failed' result for pan_number,
    human_review_agent is triggered with a blocking, actionable flag,
    the flag message contains the field name and a specific reason.
    """

    @pytest.fixture(scope="class")
    def result(self, graph):
        state = initial_state("demo-b-fail", "ckyc_blank.pdf")
        state["supplied_docs"] = [
            {
                "path": "aadhaar.pdf",
                "doc_type": None,
                "total_pages": 1,
                "pages_processed": [],
                "mock_text": SAMPLE_AADHAAR_ONLY_TEXT,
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
        config = {"configurable": {"thread_id": "demo-b-fail"}}
        return graph.invoke(state, config=config)

    def test_b_validate_agent_ran(self, result):
        assert "validate_agent" in result.get("route_history", [])

    def test_b_human_review_agent_triggered(self, result):
        assert "human_review_agent" in result.get("route_history", [])

    def test_b_pan_validation_failed(self, result):
        vr = result.get("validation_results", [])
        pan_failures = [
            r for r in vr
            if (isinstance(r, dict) and r.get("field_name") == "pan_number"
                and r.get("status") == "failed")
        ]
        assert len(pan_failures) >= 1, "Expected at least one pan_number validation failure"

    def test_b_review_flag_is_blocking(self, result):
        flags = result.get("human_review_flags", [])
        assert len(flags) >= 1
        blocking = [f for f in flags if (isinstance(f, dict) and f.get("severity") == "blocking")]
        assert len(blocking) >= 1, "Expected at least one blocking review flag"

    def test_b_review_flag_message_is_actionable(self, result):
        """Every flag message must tell the user WHAT to do, not just say 'error'."""
        flags = result.get("human_review_flags", [])
        for flag in flags:
            msg = flag.get("message") if isinstance(flag, dict) else flag.message
            assert msg and len(msg) > 30, f"Flag message too short: '{msg}'"
            assert "upload" in msg.lower() or "correct" in msg.lower() or "provide" in msg.lower() or "action" in msg.lower(), (
                f"Flag message must contain an actionable instruction: '{msg}'"
            )

    def test_b_schema_source_is_still_registry(self, result):
        """Even in failure path, schema came from registry."""
        assert result.get("schema_source") == "registry"


# ---------------------------------------------------------------------------
# Scenario C — Non-English (Devanagari) Path
# ---------------------------------------------------------------------------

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


class TestScenarioCDevanagariPath:
    """
    Bank Account Opening form submitted with a Devanagari-only Aadhaar.
    Expected: translate_agent runs BEFORE extraction completes,
    aadhaar_number is still correctly extracted after normalization,
    schema_source remains 'registry'.
    """

    @pytest.fixture(scope="class")
    def result(self, graph):
        state = initial_state("demo-c-hindi", "bank_account_blank.pdf")
        # Hint the form type to Bank Account Opening so we skip form_type_agent
        # and focus on the non-English OCR/translate path
        state["supplied_docs"] = [
            {
                "path": "hindi_aadhaar.pdf",
                "doc_type": None,
                "total_pages": 1,
                "pages_processed": [],
                "mock_text": SAMPLE_PURE_HINDI_AADHAAR,
            },
            {
                "path": "pan.pdf",
                "doc_type": None,
                "total_pages": 1,
                "pages_processed": [],
                "mock_text": SAMPLE_PAN_TEXT,
            },
        ]
        state["total_pages"] = 2
        config = {"configurable": {"thread_id": "demo-c-hindi"}}
        return graph.invoke(state, config=config)

    def test_c_translate_agent_fired(self, result):
        """translate_agent must appear in route_history for pure Hindi document."""
        history = result.get("route_history", [])
        assert "translate_agent" in history, (
            f"translate_agent must fire for Devanagari-only document. History: {history}"
        )

    def test_c_ocr_ran_before_translate(self, result):
        """ocr_agent must appear before translate_agent (page-by-page rule)."""
        history = result.get("route_history", [])
        assert "ocr_agent" in history
        assert "translate_agent" in history
        assert history.index("ocr_agent") < history.index("translate_agent"), (
            "ocr_agent must precede translate_agent in route_history"
        )

    def test_c_aadhaar_extracted_after_translation(self, result):
        cum = result.get("cumulative_fields", {})
        aadhaar = cum.get("aadhaar_number", "")
        assert aadhaar == "123456789012", (
            f"Expected aadhaar_number='123456789012' after Devanagari translation, got '{aadhaar}'"
        )

    def test_c_schema_source_is_registry(self, result):
        assert result.get("schema_source") == "registry"

    def test_c_no_translation_sentinel_left_in_state(self, result):
        """Translation sentinel flags must be cleared after translate_agent runs."""
        cum = result.get("cumulative_fields", {})
        leftover = [k for k in cum if k.startswith("_needs_translation_")]
        still_set = [k for k in leftover if cum[k]]
        assert len(still_set) == 0, (
            f"Translation sentinels still set after translate_agent: {still_set}"
        )


# ---------------------------------------------------------------------------
# Scenario D — Unknown Form / Schema Inference Path
# ---------------------------------------------------------------------------

class TestScenarioDUnknownFormInference:
    """
    A form NOT in the registry (PM Surya Ghar solar subsidy application).
    Expected: schema_inference_agent runs, schema_source='inferred',
    required_docs list populated with ≥ 2 entries having non-trivial reasons,
    each reason must exceed 10 chars and must NOT be 'required'.
    """

    @pytest.fixture(scope="class")
    def result(self, graph):
        state = initial_state("demo-d-unknown", "solar_application.pdf")
        state["target_form_text"] = SAMPLE_UNKNOWN_FORM_SOLAR
        state["form_type"] = "UNKNOWN"
        state["schema_source"] = "inferred"
        # Provide a supplied doc so the orchestrator can advance beyond the
        # "no docs uploaded" gate and reach document_guidance_agent
        state["supplied_docs"] = [
            {
                "path": "aadhaar.pdf",
                "doc_type": None,
                "total_pages": 1,
                "pages_processed": [],
                "mock_text": SAMPLE_AADHAAR_TEXT_BILINGUAL,
            }
        ]
        state["total_pages"] = 1
        config = {"configurable": {"thread_id": "demo-d-unknown"}}
        return graph.invoke(state, config=config)

    def test_d_schema_inference_agent_ran(self, result):
        history = result.get("route_history", [])
        assert "schema_inference_agent" in history, (
            f"schema_inference_agent must run for unknown form. History: {history}"
        )

    def test_d_schema_source_is_inferred(self, result):
        assert result.get("schema_source") == "inferred"

    def test_d_required_docs_populated(self, result):
        req_docs = result.get("required_docs", [])
        assert len(req_docs) >= 2, (
            f"Expected at least 2 required_docs from inference, got {len(req_docs)}"
        )

    def test_d_all_doc_reasons_are_specific(self, result):
        """Every inferred doc reason must be a specific WHY (Rule 6)."""
        req_docs = result.get("required_docs", [])
        for doc in req_docs:
            reason = doc.get("reason") if isinstance(doc, dict) else doc.reason
            assert reason and len(reason) > 10, (
                f"Reason too short for inferred doc: '{reason}'"
            )
            assert reason.lower().strip() not in ("required", "needed", "mandatory"), (
                f"Reason must be specific, not generic: '{reason}'"
            )

    def test_d_document_guidance_agent_ran_or_inference_populated_docs(self, result):
        """
        For inferred forms, EITHER document_guidance_agent runs OR schema_inference_agent
        populates required_docs directly. Both are valid — the important thing is that
        required_docs is non-empty with specific reasons.
        """
        history = result.get("route_history", [])
        req_docs = result.get("required_docs", [])
        # At least one of these two paths must have produced required_docs
        guidance_ran = "document_guidance_agent" in history
        inference_ran = "schema_inference_agent" in history
        assert guidance_ran or inference_ran, (
            "Either schema_inference_agent or document_guidance_agent must have run"
        )
        assert len(req_docs) >= 2, (
            f"required_docs must be non-empty regardless of which agent populated it. Got: {req_docs}"
        )

    def test_d_schema_inference_populates_required_docs_directly(self, result):
        """
        When schema_inference_agent runs for an inferred form, it sets required_docs
        itself, which correctly bypasses document_guidance_agent (required_docs is
        already non-empty when the orchestrator evaluates priority 4).
        schema_inference_agent must appear BEFORE any doc-processing nodes.
        """
        history = result.get("route_history", [])
        assert "schema_inference_agent" in history
        assert "ocr_agent" in history
        # schema_inference_agent must precede ocr_agent (schema needed before extraction)
        assert history.index("schema_inference_agent") < history.index("ocr_agent"), (
            "schema_inference_agent must run before ocr_agent begins extraction loop"
        )
