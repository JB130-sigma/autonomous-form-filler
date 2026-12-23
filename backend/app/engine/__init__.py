"""
app/engine
----------
Universal General-Purpose PDF Form-Filling Engine Package.
"""

from app.engine.triage import triage_document, triage_page
from app.engine.field_detector import discover_form_schema, generate_review_overlay_png, FormSchema, FieldDefinition
from app.engine.semantic_typer import type_form_schema, infer_semantic_type
from app.engine.canonical_profile import CanonicalProfile, build_canonical_profile_from_dict
from app.engine.validators import (
    validate_pan,
    validate_aadhaar,
    validate_us_ssn,
    validate_uk_nino,
    validate_ifsc,
    validate_phone,
    validate_email,
    validate_vin,
    validate_date,
    is_junk_or_boilerplate,
)
from app.engine.normalizers import (
    normalize_text,
    normalize_name,
    normalize_date,
    normalize_amount,
    normalize_address,
    match_option_choice,
    calculate_field_fit,
)
from app.engine.mapper import map_schema_to_profile, MappingPlan
from app.engine.renderer import render_filled_pdf
from app.engine.verifier import verify_filled_pdf, FillReport

__all__ = [
    "triage_document",
    "triage_page",
    "discover_form_schema",
    "generate_review_overlay_png",
    "FormSchema",
    "FieldDefinition",
    "type_form_schema",
    "infer_semantic_type",
    "CanonicalProfile",
    "build_canonical_profile_from_dict",
    "validate_pan",
    "validate_aadhaar",
    "validate_us_ssn",
    "validate_uk_nino",
    "validate_ifsc",
    "validate_phone",
    "validate_email",
    "validate_vin",
    "validate_date",
    "is_junk_or_boilerplate",
    "normalize_text",
    "normalize_name",
    "normalize_date",
    "normalize_amount",
    "normalize_address",
    "match_option_choice",
    "calculate_field_fit",
    "map_schema_to_profile",
    "MappingPlan",
    "render_filled_pdf",
    "verify_filled_pdf",
    "FillReport",
]
