"""
schemas/agent_io.py
-------------------
Pydantic models shared across agents and the AgentState.

AGENT_RULES compliance:
  - Every structured LLM output must use one of these models — never parse
    raw text with regex or string-splitting.
  - Side effects (DB writes) belong in services/, not here.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator


# ── Enumerations & Canonical Document Types ────────────────────────────────────

KNOWN_DOC_TYPES: set[str] = {
    "aadhaar",
    "pan",
    "passport",
    "bank_statement",
    "salary_slip",
    "property_doc",
    "vehicle_doc",
    "policy_doc",
    "medical_record",
    "death_certificate",
    "income_certificate",
    "photograph",
    "discharge_summary",
    "hospital_bill",
    "electricity_bill",
    "driving_license",
    "voter_id",
    "dob_doc",
    "academic_transcripts",
    "udyam_registration",
    "project_report",
    "poi_doc",
    "poa_doc",
    "por_doc",
    "supporting_document",
    "other",
}


class SchemaSource(str, Enum):
    registry = "registry"
    inferred = "inferred"
    unknown  = "unknown"


class DocType(str, Enum):
    aadhaar             = "aadhaar"
    pan                 = "pan"
    passport            = "passport"
    bank_statement      = "bank_statement"
    salary_slip         = "salary_slip"
    property_doc        = "property_doc"
    vehicle_doc         = "vehicle_doc"
    policy_doc          = "policy_doc"
    medical_record      = "medical_record"
    death_certificate   = "death_certificate"
    income_certificate  = "income_certificate"
    photograph          = "photograph"
    discharge_summary   = "discharge_summary"
    hospital_bill       = "hospital_bill"
    electricity_bill    = "electricity_bill"
    driving_license     = "driving_license"
    voter_id            = "voter_id"
    dob_doc             = "dob_doc"
    academic_transcripts = "academic_transcripts"
    udyam_registration  = "udyam_registration"
    project_report      = "project_report"
    poi_doc             = "poi_doc"
    poa_doc             = "poa_doc"
    por_doc             = "por_doc"
    supporting_document = "supporting_document"
    other               = "other"


class ValidationStatus(str, Enum):
    passed  = "passed"
    failed  = "failed"
    warning = "warning"
    skipped = "skipped"


class ReviewSeverity(str, Enum):
    blocking    = "blocking"     # graph cannot proceed without resolution
    non_blocking = "non_blocking"  # user should review but graph can continue


# ── Core domain models ────────────────────────────────────────────────────────

class RequiredDoc(BaseModel):
    """A document the system requires, with the plain-language reason why."""
    doc_type: str = Field(..., description="Canonical document type key (e.g. 'aadhaar')")
    display_name: str = Field(..., description="Human-readable label shown in the checklist")
    reason: str = Field(
        ...,
        description=(
            "Plain-language explanation of WHY this document is needed for "
            "THIS specific form. Never just 'required'."
        ),
    )
    schema_source: SchemaSource = Field(
        SchemaSource.registry,
        description="'registry' if the reason came from a curated entry; 'inferred' if the LLM generated it.",
    )


class SuppliedDoc(BaseModel):
    """A supporting document uploaded by the user."""
    path: str = Field(..., description="Absolute or relative path to the uploaded file")
    doc_type: str | None = Field(None, description="Detected type; None until doc_classify_agent runs")
    doc_type_known: bool = Field(True, description="Whether doc_type matches KNOWN_DOC_TYPES")
    total_pages: int = Field(1, ge=1)
    pages_processed: list[int] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_doc_type_known(self) -> SuppliedDoc:
        if self.doc_type is not None:
            self.doc_type_known = self.doc_type.lower() in KNOWN_DOC_TYPES
        else:
            self.doc_type_known = True
        return self


class OCRPageResult(BaseModel):
    """OCR output for a single page of a single document."""
    doc_path: str
    page_number: int
    raw_text: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    bboxes: list[dict[str, Any]] = Field(
        default_factory=list,
        description="List of {text, bbox, confidence} dicts from OCR provider",
    )
    language_detected: str | None = None
    is_blank_page: bool = False
    provider_used: str = "rapidocr"
    preprocessing_applied: list[str] = Field(default_factory=list)


class ValidationResult(BaseModel):
    """Result of a single validation check on a field."""
    field_name: str
    status: ValidationStatus
    reason: str = Field(
        ...,
        description="Plain-language explanation of what passed/failed and WHY — never just 'invalid'.",
    )
    schema_source: SchemaSource = SchemaSource.registry


class GuidanceBlock(BaseModel):
    """
    Human-readable guidance for a field that could not be filled or needs review.
    Generated by engine/guidance.py and attached to ReviewFlag objects.
    """
    summary: str = Field("", description="One-line explanation of what happened with this field")
    action_hint: str = Field("", description="What the user should do next")
    term_help: str = Field("", description="Glossary definitions for hard terms found in the label")


class ReviewFlag(BaseModel):
    """An issue surfaced by the human_review_agent that requires user attention."""
    severity: ReviewSeverity
    field_name: str | None = None
    doc_type: str | None = None
    message: str = Field(
        ...,
        description="Plain-language description of the issue, including what the user should do next.",
    )
    schema_source: SchemaSource = SchemaSource.registry
    guidance: GuidanceBlock | None = Field(
        None,
        description=(
            "Structured guidance generated from engine/guidance.py. Null for non-field flags "
            "(e.g. error or missing-doc flags)."
        ),
    )


class ManifestEntry(BaseModel):
    """One entry in the final JSON manifest output."""
    field_name: str
    value: str | None
    source_doc: str | None = Field(None, description="Path or display name of the source document")
    confidence: float = Field(..., ge=0.0, le=1.0)
    schema_source: SchemaSource
    page_number: int | None = None
    needs_review: bool = False


# ── Inferred-schema model (LLM structured output) ────────────────────────────

class InferredFormSchema(BaseModel):
    """
    Structured output produced by schema_inference_agent via an LLM.
    Must be parsed through this model — never via raw text parsing.
    """
    form_name: str
    inferred_purpose: str = Field(..., description="Plain-language description of what this form is for")
    complexity_tier: Literal[1, 2, 3, 4]
    required_docs: list[RequiredDoc]
    key_fields: list[str] = Field(..., description="Field names expected on the form")
    confidence: float = Field(..., ge=0.0, le=1.0)
    reasoning: str = Field(..., description="LLM's chain-of-thought for why it inferred this schema")
    llm_available: bool = Field(True, description="Whether LLM was reachable during inference")


# ── Base agent I/O ────────────────────────────────────────────────────────────

class AgentOutput(BaseModel):
    """Minimal typed wrapper every agent returns before merging into AgentState."""
    agent_name: str
    partial_state: dict[str, Any]
    error: str | None = None
