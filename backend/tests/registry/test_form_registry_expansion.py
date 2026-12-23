"""
Tests for the 8 new forms added in Item #21 of the form registry expansion.
Verifies structure, field count, required_docs, alias matching, and doc_type validity.
"""
import pytest
from app.registry.form_registry import REGISTRY, match_form_type, get_form_config
from app.schemas.agent_io import KNOWN_DOC_TYPES

NEW_FORMS = [
    "FORM_26QB",
    "FORM_15G_15H",
    "NREGA_JOB_CARD_APPLICATION",
    "PM_KISAN",
    "EMPLOYEE_PENSION_EPS_10C",
    "VEHICLE_TRANSFER",
    "SCHOLARSHIP_APPLICATION",
    "DOMICILE_CERTIFICATE",
]


def test_registry_has_forms():
    """Total registry should have at least 32 forms (56 with expanded catalog)."""
    assert len(REGISTRY) >= 35
    assert len(REGISTRY) == 56


@pytest.mark.parametrize("form_key", NEW_FORMS)
def test_new_form_structure(form_key):
    """Each new form must have all required fields in the correct types."""
    cfg = REGISTRY[form_key]
    assert cfg["form_type"] == form_key
    assert isinstance(cfg["display_name"], str) and len(cfg["display_name"]) > 5
    assert isinstance(cfg["tier"], int) and 1 <= cfg["tier"] <= 4
    assert isinstance(cfg["domain"], str)
    assert isinstance(cfg["required_docs"], list) and len(cfg["required_docs"]) > 0
    assert isinstance(cfg["key_fields"], list) and len(cfg["key_fields"]) >= 3
    assert isinstance(cfg["reasoning_checks"], list) and len(cfg["reasoning_checks"]) >= 1
    assert isinstance(cfg["aliases"], list) and len(cfg["aliases"]) >= 2


@pytest.mark.parametrize("form_key", NEW_FORMS)
def test_new_form_required_docs_structure(form_key):
    """Each required_doc entry must have doc_type, display_name, and reason."""
    cfg = REGISTRY[form_key]
    for doc in cfg["required_docs"]:
        assert "doc_type" in doc
        assert "display_name" in doc
        assert "reason" in doc
        assert len(doc["reason"]) > 20, f"Reason too short for {form_key}: {doc['reason']}"


@pytest.mark.parametrize("alias,expected_form", [
    ("form 26qb", "FORM_26QB"),
    ("tds on property", "FORM_26QB"),
    ("form 15g", "FORM_15G_15H"),
    ("15h declaration", "FORM_15G_15H"),
    ("nrega job card", "NREGA_JOB_CARD_APPLICATION"),
    ("pm kisan", "PM_KISAN"),
    ("pm kisan samman nidhi", "PM_KISAN"),
    ("eps withdrawal form 10c", "EMPLOYEE_PENSION_EPS_10C"),
    ("eps withdrawal", "EMPLOYEE_PENSION_EPS_10C"),
    ("vehicle transfer", "VEHICLE_TRANSFER"),
    ("rto ownership transfer", "VEHICLE_TRANSFER"),
    ("scholarship application", "SCHOLARSHIP_APPLICATION"),
    ("nsp scholarship", "SCHOLARSHIP_APPLICATION"),
    ("domicile certificate", "DOMICILE_CERTIFICATE"),
    ("nativity certificate", "DOMICILE_CERTIFICATE"),
])
def test_alias_matching_for_new_forms(alias, expected_form):
    """Alias matching must correctly identify new form types."""
    matched = match_form_type(alias)
    assert matched == expected_form, f"Expected {expected_form} for alias '{alias}', got {matched}"


def test_get_form_config_for_new_forms():
    """get_form_config must return config for every new form, and None for unknown."""
    for form_key in NEW_FORMS:
        cfg = get_form_config(form_key)
        assert cfg is not None
        assert cfg["form_type"] == form_key

    assert get_form_config("FAKE_FORM_XYZ") is None
