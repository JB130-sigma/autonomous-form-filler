"""
tests/engine/test_semantic_typer_i18n.py
----------------------------------------
Tests for multi-language semantic typing across Indic languages:
- Hindi, Bengali, Tamil, Telugu, Gujarati, Marathi
- Unicode NFC normalization resilience
- Longest-match-first disambiguation
- Format hint confidence boost
"""

import unicodedata
import pytest

from app.engine.field_detector import FieldDefinition
from app.engine.semantic_typer import infer_semantic_type


def _make_field(label: str, field_type: str = "box", max_chars: int = 40, is_protected: bool = False) -> FieldDefinition:
    return FieldDefinition(
        id="test_field",
        page=0,
        label_text=label,
        field_type=field_type,
        geometry=(0.0, 0.0, 100.0, 20.0),
        capacity_width=100.0,
        max_chars=max_chars,
        is_protected=is_protected,
    )


def test_hindi_semantic_typing():
    # Full name
    f1 = _make_field("आवेदक का नाम")
    sem_type, conf = infer_semantic_type(f1)
    assert sem_type == "person.full_name"
    assert conf >= 0.95

    # Date of birth
    f2 = _make_field("जन्म तिथि", field_type="comb", max_chars=8)
    sem_type, conf = infer_semantic_type(f2)
    assert sem_type == "date.birth"
    assert conf >= 0.98

    # PAN
    f3 = _make_field("पैन संख्या", field_type="comb", max_chars=10)
    sem_type, conf = infer_semantic_type(f3)
    assert sem_type == "id.tax"
    assert conf == 0.99

    # Aadhaar
    f4 = _make_field("आधार नंबर", field_type="comb", max_chars=12)
    sem_type, conf = infer_semantic_type(f4)
    assert sem_type == "id.national"
    assert conf == 0.99

    # Mobile
    f5 = _make_field("मोबाइल नंबर")
    sem_type, conf = infer_semantic_type(f5)
    assert sem_type == "contact.phone"

    # Signature protected
    f6 = _make_field("आवेदक के हस्ताक्षर", is_protected=True)
    sem_type, conf = infer_semantic_type(f6)
    assert sem_type == "signature"


def test_bengali_semantic_typing():
    f1 = _make_field("পূর্ণ নাম")
    sem_type, _ = infer_semantic_type(f1)
    assert sem_type == "person.full_name"

    f2 = _make_field("পিতার নাম")
    sem_type, _ = infer_semantic_type(f2)
    assert sem_type == "person.father_name"

    f3 = _make_field("স্থায়ী ঠিকানা")
    sem_type, _ = infer_semantic_type(f3)
    assert sem_type == "address.line"


def test_tamil_semantic_typing():
    f1 = _make_field("விண்ணப்பதாரர் பெயர்")
    sem_type, _ = infer_semantic_type(f1)
    assert sem_type == "person.full_name"

    f2 = _make_field("பிறந்த தேதி")
    sem_type, _ = infer_semantic_type(f2)
    assert sem_type == "date.birth"

    f3 = _make_field("விண்ணப்பதாரர் கையொப்பம்", is_protected=True)
    sem_type, _ = infer_semantic_type(f3)
    assert sem_type == "signature"


def test_telugu_and_gujarati_semantic_typing():
    # Telugu
    f_tel = _make_field("పూర్తి పేరు")
    sem_type, _ = infer_semantic_type(f_tel)
    assert sem_type == "person.full_name"

    f_tel_phone = _make_field("మొబైల్ నంబర్")
    sem_type, _ = infer_semantic_type(f_tel_phone)
    assert sem_type == "contact.phone"

    # Gujarati
    f_guj = _make_field("અરજદારનું નામ")
    sem_type, _ = infer_semantic_type(f_guj)
    assert sem_type == "person.full_name"

    f_guj_dob = _make_field("જન્મ તારીખ")
    sem_type, _ = infer_semantic_type(f_guj_dob)
    assert sem_type == "date.birth"


def test_longest_match_precedence():
    """Ensure specific multi-word phrases match before shorter generic terms."""
    f = _make_field("पिता / पति का नाम")
    sem_type, _ = infer_semantic_type(f)
    assert sem_type == "person.father_name"


def test_unicode_normalization_resilience():
    """Ensure decomposed (NFD) unicode labels are properly matched via NFC normalization."""
    raw = "जन्म तिथि"
    nfd_label = unicodedata.normalize("NFD", raw)
    f = _make_field(nfd_label)
    sem_type, _ = infer_semantic_type(f)
    assert sem_type == "date.birth"
