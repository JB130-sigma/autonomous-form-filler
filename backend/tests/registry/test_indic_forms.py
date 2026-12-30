"""
Tests for all 56 registered Hindi (28) and Marathi (28) form schemas.
"""

from app.registry.form_registry import REGISTRY, match_form_type
from app.registry.indic_forms import INDIC_FORMS


def test_indic_forms_count_is_56():
    hi = [k for k, v in INDIC_FORMS.items() if v.get("language") == "hi"]
    mr = [k for k, v in INDIC_FORMS.items() if v.get("language") == "mr"]
    assert len(hi) == 28
    assert len(mr) == 28
    assert len(INDIC_FORMS) == 56
    for k in INDIC_FORMS:
        assert k in REGISTRY


def test_all_56_indic_forms_match_by_display_name():
    mismatches = []
    for key, cfg in INDIC_FORMS.items():
        matched = match_form_type(cfg["display_name"])
        if matched != key:
            mismatches.append((key, cfg["display_name"], matched))
    assert not mismatches, f"Hindi/Marathi form_type mismatches: {mismatches}"


def test_all_56_indic_forms_have_devanagari_and_required_docs():
    for key, cfg in INDIC_FORMS.items():
        name = cfg["display_name"]
        assert any("\u0900" <= ch <= "\u097f" for ch in name), f"Missing Devanagari in {key}"
        assert len(cfg["required_docs"]) >= 2
        assert len(cfg["key_fields"]) >= 5
        assert len(cfg["aliases"]) >= 3
