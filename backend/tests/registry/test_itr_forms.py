"""
Tests for ITR Form 1, ITR Form 4, and ITR Form 5 in the form registry.
"""
import pytest
from app.registry.form_registry import REGISTRY, match_form_type, get_form_config

ITR_FORMS = ["ITR_FORM_1", "ITR_FORM_4", "ITR_FORM_5"]


@pytest.mark.parametrize("form_key", ITR_FORMS)
def test_itr_form_structure(form_key):
    """Each ITR form must have complete and valid registry configuration."""
    cfg = REGISTRY[form_key]
    assert cfg["form_type"] == form_key
    assert isinstance(cfg["display_name"], str) and len(cfg["display_name"]) > 10
    assert isinstance(cfg["tier"], int) and 1 <= cfg["tier"] <= 4
    assert cfg["domain"] == "Income Tax"
    assert isinstance(cfg["required_docs"], list) and len(cfg["required_docs"]) >= 4
    assert isinstance(cfg["key_fields"], list) and len(cfg["key_fields"]) >= 15
    assert isinstance(cfg["reasoning_checks"], list) and len(cfg["reasoning_checks"]) >= 2
    assert isinstance(cfg["aliases"], list) and len(cfg["aliases"]) >= 5


@pytest.mark.parametrize("form_key", ITR_FORMS)
def test_itr_form_required_docs(form_key):
    """Each required doc for ITR must have valid doc_type, display_name, and descriptive reason."""
    cfg = REGISTRY[form_key]
    for doc in cfg["required_docs"]:
        assert "doc_type" in doc
        assert "display_name" in doc
        assert "reason" in doc
        assert len(doc["reason"]) > 25, f"Reason too brief in {form_key}: {doc['reason']}"


@pytest.mark.parametrize("alias,expected_form", [
    ("itr 1", "ITR_FORM_1"),
    ("itr-1", "ITR_FORM_1"),
    ("sahaj", "ITR_FORM_1"),
    ("itr form 1", "ITR_FORM_1"),
    ("sahaj form", "ITR_FORM_1"),
    ("itr 4", "ITR_FORM_4"),
    ("itr-4", "ITR_FORM_4"),
    ("sugam", "ITR_FORM_4"),
    ("itr form 4", "ITR_FORM_4"),
    ("presumptive tax return", "ITR_FORM_4"),
    ("itr 5", "ITR_FORM_5"),
    ("itr-5", "ITR_FORM_5"),
    ("itr form 5", "ITR_FORM_5"),
    ("partnership firm income tax return", "ITR_FORM_5"),
    ("llp tax return", "ITR_FORM_5"),
])
def test_itr_alias_matching(alias, expected_form):
    """Registry matcher must properly resolve ITR aliases."""
    matched = match_form_type(alias)
    assert matched == expected_form, f"Expected {expected_form} for '{alias}', got '{matched}'"


def test_itr_form_config_retrieval():
    """get_form_config must return valid config for each ITR form."""
    for key in ITR_FORMS:
        cfg = get_form_config(key)
        assert cfg is not None
        assert cfg["form_type"] == key
        assert "pan" in [d["doc_type"] for d in cfg["required_docs"]]
