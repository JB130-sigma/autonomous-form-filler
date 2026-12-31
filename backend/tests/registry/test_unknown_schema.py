from unittest.mock import patch
from app.registry.unknown_schema import infer_unknown_schema


def test_unknown_form_infers_locally_when_gemini_fails():
    sample_text = """
    Greenfield Solar Irrigation Subsidy Application
    Applicant Name: ____________________
    Father's Name: _____________________
    Date of Birth: _____________________
    Mobile Number: _____________________
    Bank Account Number: _______________
    IFSC Code: _________________________
    Annual Income: _____________________
    """
    with patch("app.registry.unknown_schema._call_gemini_with_rotation", return_value=None):
        result = infer_unknown_schema(sample_text, filename="solar_subsidy.pdf")

    assert result["schema_source"] == "inferred"
    assert result["form_type"].startswith("INFERRED_")
    assert "full_name" in result["key_fields"]
    assert "bank_account" in result["key_fields"]
    assert "ifsc" in result["key_fields"]
    doc_types = {d["doc_type"] for d in result["required_docs"]}
    assert "bank_statement" in doc_types
    assert "salary_slip" in doc_types
    assert result["confidence"] > 0.5


def test_unknown_form_handles_malformed_gemini_response():
    malformed = {
        "form_name": None,
        "complexity_tier": "not-an-int",
        "confidence": "bad-float",
        "required_docs": "invalid",
        "key_fields": "invalid",
    }
    with patch("app.registry.unknown_schema._call_gemini_with_rotation", return_value=malformed):
        result = infer_unknown_schema("Some random form text", filename="mystery.pdf")

    assert result["schema_source"] == "inferred_by_gemini"
    assert result["tier"] == 2
    assert result["confidence"] == 0.6
    assert isinstance(result["required_docs"], list) and len(result["required_docs"]) >= 3
