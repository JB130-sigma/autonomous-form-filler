"""
Unit tests verifying the 25 biggest and most comprehensive official forms in India
are registered with complete statutory metadata, required document checklists, and alias resolution.
"""
import pytest
from app.registry.form_registry import REGISTRY, match_form_type, get_form_config

CATALOG_25_FORMS = [
    ("ITR_FORM_3", "itr-3", "ITR-3 (Income Tax Return 3)"),
    ("FORM_SPICE_PLUS_INC32", "spice+", "Form SPICe+ (INC-32)"),
    ("UPSC_DAF_2", "upsc daf 2", "UPSC DAF-II (Detailed Application Form 2)"),
    ("FORM_AOC_4", "form aoc-4", "Form AOC-4"),
    ("FORM_3CD", "form 3cd", "Form 3CD (Tax Audit Report)"),
    ("ITR_FORM_7", "itr-7", "ITR-7 (Income Tax Return 7)"),
    ("FORM_MGT_7", "form mgt-7", "Form MGT-7 (Annual Return)"),
    ("FORM_FCGPR", "fc-gpr", "Form FCGPR (Foreign Collaboration General Permission Route)"),
    ("ENVIRONMENTAL_CLEARANCE_FORM_1_2", "form 1 & form 2", "Form 1 & Form 2 (Environmental Clearance Application)"),
    ("OCI_REGISTRATION", "oci registration", "Form OCI Registration (Overseas Citizenship of India)"),
    ("GSTR_9", "gstr-9", "GSTR-9 (GST Annual Return)"),
    ("PASSPORT_APPLICATION", "online passport application", "Online Passport Application (Fresh / Re-issue)"),
    ("PROPERTY_REGISTRATION_DEED", "form a property registration", "Form A (Property & Deed Registration)"),
    ("FSSAI_CENTRAL_LICENSE", "fssai central license", "FSSAI Central License Application"),
    ("VISA_APPLICATION_FORM_LONG_STAY", "form vaf", "Form VAF (Visa Application Form - Long Stay)"),
    ("DGCA_CPL_APPLICATION", "dgca commercial pilot license form", "DGCA Commercial Pilot License (CPL) Form"),
    ("INDUSTRIAL_LICENSE_APPLICATION", "industrial license application", "Industrial License Application (IL)"),
    ("EPF_COMPOSITE_CLAIM", "epfo composite claim form", "EPFO Composite Claim Form (Death / Maturity)"),
    ("ITR_FORM_5", "itr-5", "ITR-5 (Income Tax Return 5)"),
    ("ITR_FORM_6", "itr-6", "ITR-6 (Income Tax Return 6)"),
    ("CUSTOMS_BAGGAGE_DECLARATION_FORM_1", "customs baggage declaration", "Customs Baggage Declaration (Form I)"),
    ("LLP_FORM_2", "llp form 2", "Form LLP Form 2 (LLP Incorporation Document)"),
    ("FORM_16", "form 16", "Form 16 (Comprehensive Allocation)"),
    ("FORM_56_IT_EXEMPTION", "form 56", "Form 56 (Income Tax Exemptions)"),
    ("FORM_24G", "form 24g", "Form 24G"),
]


@pytest.mark.parametrize("form_key,alias,catalog_title", CATALOG_25_FORMS)
def test_catalog_form_structure(form_key, alias, catalog_title):
    """Every form in the 25-form catalog must be in REGISTRY with valid attributes."""
    cfg = get_form_config(form_key)
    assert cfg is not None, f"Form {form_key} missing from registry"
    assert cfg["form_type"] == form_key
    assert isinstance(cfg["display_name"], str) and len(cfg["display_name"]) >= 6
    assert isinstance(cfg["tier"], int) and 1 <= cfg["tier"] <= 4
    assert isinstance(cfg["domain"], str) and len(cfg["domain"]) >= 3
    assert isinstance(cfg["required_docs"], list) and len(cfg["required_docs"]) >= 3
    assert isinstance(cfg["key_fields"], list) and len(cfg["key_fields"]) >= 10
    assert isinstance(cfg["reasoning_checks"], list) and len(cfg["reasoning_checks"]) >= 2
    assert isinstance(cfg["aliases"], list) and len(cfg["aliases"]) >= 2


@pytest.mark.parametrize("form_key,alias,catalog_title", CATALOG_25_FORMS)
def test_catalog_form_required_docs(form_key, alias, catalog_title):
    """Required documents must have doc_type, display_name, and descriptive reasons."""
    cfg = REGISTRY[form_key]
    for doc in cfg["required_docs"]:
        assert "doc_type" in doc and len(doc["doc_type"]) > 0
        assert "display_name" in doc and len(doc["display_name"]) > 3
        assert "reason" in doc
        assert len(doc["reason"]) >= 20, f"Doc reason too short in {form_key}: {doc['reason']}"


@pytest.mark.parametrize("form_key,alias,catalog_title", CATALOG_25_FORMS)
def test_catalog_form_alias_matching(form_key, alias, catalog_title):
    """Form lookup helper must resolve alias or title to the expected form key."""
    matched = match_form_type(alias)
    assert matched == form_key, f"Alias '{alias}' matched '{matched}' instead of '{form_key}'"
