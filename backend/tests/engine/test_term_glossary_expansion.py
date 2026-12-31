"""
Tests for Item #22: Expanded Term Glossary (120+ terms) across
property, banking/finance, corporate, and healthcare/insurance domains.
"""
import pytest
from app.engine.guidance import TERM_GLOSSARY, explain_terms_in_label


def test_glossary_contains_at_least_120_terms():
    """Verify that TERM_GLOSSARY exceeds the 120 term threshold."""
    assert len(TERM_GLOSSARY) >= 120, f"Expected >= 120 terms, got {len(TERM_GLOSSARY)}"


@pytest.mark.parametrize("term", [
    # Property / Land
    "7/12 extract", "satbara", "khata", "a-khata", "b-khata", "khatian",
    "jamabandi", "mutation", "encumbrance", "patta", "fsi", "far", "rera",
    "na order", "khasra", "khatauni", "noc", "allotment letter", "possession letter",
    # Banking / Risk
    "pcr", "gnpa", "nnpa", "crar", "car", "ltv", "dti", "nim", "mclr",
    "eblr", "sma", "cibil", "sarfaesi", "form 16", "form 16a", "form 26as", "ais", "tis",
    # Corporate
    "cin", "din", "moa", "aoa", "mca-21", "mca", "dsc", "lei", "udyam", "board resolution",
    # Healthcare / Insurance
    "tpa", "pre-auth", "co-pay", "deductible", "room rent capping", "portability",
    "moratorium", "icd-10", "cpt", "discharge summary",
])
def test_expanded_terms_have_plain_english_definitions(term):
    """Every expanded term must exist with a detailed, non-trivial definition."""
    assert term in TERM_GLOSSARY, f"Term '{term}' missing from TERM_GLOSSARY"
    definition = TERM_GLOSSARY[term]
    assert isinstance(definition, str)
    assert len(definition) > 30, f"Definition for '{term}' too short: {definition}"


@pytest.mark.parametrize("label,expected_term", [
    ("Please submit 7/12 extract for land verification", "7/12 EXTRACT"),
    ("Enter property Khata number as per municipal record", "KHATA"),
    ("Upload hospital Discharge Summary with primary diagnosis", "DISCHARGE SUMMARY"),
    ("Provide Director Identification Number (DIN) of applicant", "DIN"),
    ("Mention applicable ICD-10 diagnostic code", "ICD-10"),
    ("State company Corporate Identification Number (CIN)", "CIN"),
    ("Verify property encumbrance before purchase", "ENCUMBRANCE"),
    ("Provide Udyam registration certificate number", "UDYAM"),
])
def test_explain_terms_in_label_matches_expanded_terms(label, expected_term):
    """explain_terms_in_label correctly recognizes and extracts expanded terms from labels."""
    matches = explain_terms_in_label(label)
    matched_terms = [m[0] for m in matches]
    assert expected_term in matched_terms, f"Expected {expected_term} in {matched_terms} for label '{label}'"
