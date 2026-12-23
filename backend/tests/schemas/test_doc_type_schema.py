"""
tests/schemas/test_doc_type_schema.py
--------------------------------------
Tests for Item #7: DocType enum and KNOWN_DOC_TYPES validation:
- All labels emitted by doc_classify_agent are in KNOWN_DOC_TYPES.
- SuppliedDoc accepts valid types and sets doc_type_known=True.
- SuppliedDoc accepts unknown types without crashing and sets doc_type_known=False.
"""

import pytest
from app.schemas.agent_io import KNOWN_DOC_TYPES, SuppliedDoc


EMITTED_CLASSIFIER_LABELS = [
    "aadhaar",
    "pan",
    "salary_slip",
    "property_doc",
    "bank_statement",
    "discharge_summary",
    "hospital_bill",
    "electricity_bill",
    "vehicle_doc",
    "policy_doc",
    "driving_license",
    "passport",
    "voter_id",
    "dob_doc",
    "academic_transcripts",
    "udyam_registration",
    "project_report",
    "supporting_document",
]


def test_all_emitted_labels_in_known_doc_types():
    """Verify that every document type doc_classify_agent can emit is part of KNOWN_DOC_TYPES."""
    for label in EMITTED_CLASSIFIER_LABELS:
        assert label in KNOWN_DOC_TYPES, f"Label '{label}' is not in KNOWN_DOC_TYPES"


def test_supplied_doc_valid_known_type():
    """SuppliedDoc with a recognized doc_type sets doc_type_known=True."""
    doc = SuppliedDoc(path="/path/to/aadhaar.pdf", doc_type="aadhaar")
    assert doc.doc_type == "aadhaar"
    assert doc.doc_type_known is True


def test_supplied_doc_unknown_type_does_not_crash():
    """SuppliedDoc with an unknown doc_type succeeds without crashing and sets doc_type_known=False."""
    doc = SuppliedDoc(path="/path/to/custom_document.pdf", doc_type="custom_foreign_visa")
    assert doc.doc_type == "custom_foreign_visa"
    assert doc.doc_type_known is False


def test_supplied_doc_none_type():
    """SuppliedDoc with no doc_type defaults doc_type_known to True."""
    doc = SuppliedDoc(path="/path/to/pending.pdf", doc_type=None)
    assert doc.doc_type is None
    assert doc.doc_type_known is True
