"""
agents/map_agent.py
--------------------
Maps extracted and validated field values onto the target form's schema.

AGENT_RULES compliance:
  - Rule 8: Every mapped field carries schema_source through to the manifest.
  - Page-aware: Tracks source document, confidence, and review need.
"""

from __future__ import annotations

import os
import re
from typing import Any, Optional
from app.graph.state import AgentState
from app.schemas.agent_io import ManifestEntry, SchemaSource


_STOP_TOKENS = {
    "of", "the", "a", "an", "in", "for", "to", "and", "or", "by", "on", "at",
    "please", "enter", "your", "applicant", "details", "detail", "field",
    "form", "info", "information", "value", "box", "if", "any", "as", "per",
}

_TOKEN_SYNONYMS = {
    "no": "number",
    "num": "number",
    "nos": "number",
    "dob": "birth",
    "birthdate": "birth",
    "tel": "phone",
    "telephone": "phone",
    "contact": "mobile",
    "cell": "mobile",
    "mail": "email",
    "addr": "address",
    "res": "residential",
    "perm": "permanent",
    "pin": "pincode",
    "postal": "pincode",
    "zip": "pincode",
    "acct": "account",
    "ac": "account",
    "org": "organization",
    "comp": "company",
    "desig": "designation",
    "qual": "qualification",
    "amt": "amount",
    "sal": "salary",
    "reg": "registration",
    "veh": "vehicle",
}

_ROLE_TOKENS = {"father", "mother", "spouse", "wife", "husband", "nominee", "guardian", "co", "guarantor", "witness", "employer"}


def _semantic_tokens(name: str) -> set[str]:
    raw_tokens = re.findall(r"[a-z0-9]+", (name or "").lower())
    out: set[str] = set()
    for tok in raw_tokens:
        norm = _TOKEN_SYNONYMS.get(tok, tok)
        if norm and norm not in _STOP_TOKENS:
            out.add(norm)
    return out


def _semantic_token_match(cumulative: dict[str, Any], target_field: str) -> Optional[Any]:
    """
    Universal offline semantic matcher using normalized token overlap.
    Prevents cross-role mismatches (e.g., father_name never matches applicant_name).
    """
    t_toks = _semantic_tokens(target_field)
    if not t_toks:
        return None
    t_roles = t_toks & _ROLE_TOKENS

    best_score = 0.0
    best_val: Optional[Any] = None

    for k, v in cumulative.items():
        if str(k).startswith("_") or v is None or str(v).strip() == "":
            continue
        k_toks = _semantic_tokens(str(k))
        if not k_toks:
            continue
        k_roles = k_toks & _ROLE_TOKENS
        # Strictly prevent mapping a father/mother/nominee/employer value onto another role
        if t_roles != k_roles:
            continue
        if t_toks == k_toks:
            return v
        overlap = len(t_toks & k_toks)
        if overlap == 0:
            continue
        score = overlap / float(len(t_toks | k_toks))
        if score >= 0.6 and score > best_score:
            best_score = score
            best_val = v

    return best_val


def _discover_pdf_labels(target_form_path: Optional[str]) -> list[str]:
    """Discover real printed/widget field labels from any uploaded PDF."""
    if not target_form_path or not os.path.exists(target_form_path) or not target_form_path.lower().endswith(".pdf"):
        return []
    try:
        from app.engine.field_detector import discover_form_schema
        schema = discover_form_schema(target_form_path)
        labels: list[str] = []
        seen: set[str] = set()
        for f in schema.fields:
            if f.is_protected or f.field_type == "protected":
                continue
            raw_lbl = (f.label_text or "").strip()
            if not raw_lbl or len(raw_lbl) < 2:
                continue
            slug = re.sub(r"[^a-z0-9]+", "_", raw_lbl.lower()).strip("_")
            if slug and len(slug) >= 2 and slug not in seen and len(labels) < 80:
                seen.add(slug)
                labels.append(slug)
        return labels
    except Exception:
        return []


def _find_field_value(cumulative: dict[str, Any], target_field: str) -> Optional[Any]:
    """Search for target_field in cumulative_fields considering standard aliases."""
    if target_field in cumulative and cumulative[target_field] is not None:
        return cumulative[target_field]

    # Alias table
    aliases = {
        "dob": ["date_of_birth", "birth_date"],
        "date_of_birth": ["dob", "birth_date"],
        "pan_number": ["pan", "pan_card", "pan_no"],
        "aadhaar_number": ["aadhaar", "uid", "aadhaar_no"],
        "applicant_name": ["name", "full_name", "patient_name", "owner_name", "member_name", "student_name", "proposer_name", "insured_name", "claimant_name"],
        "full_name": ["applicant_name", "name", "patient_name", "owner_name", "member_name", "student_name", "proposer_name"],
        "owner_name": ["applicant_name", "name", "full_name", "owner"],
        "father_name": ["father_spouse_name", "care_of", "guardian_name"],
        "care_of": ["father_name", "father_spouse_name"],
        "address": ["permanent_address", "address_line1", "site_address", "residential_address", "communication_address"],
        "permanent_address": ["address", "address_line1", "residential_address"],
        "current_address": ["address", "communication_address", "present_address"],
        "present_address": ["address", "communication_address", "current_address"],
        "mobile": ["mobile_number", "phone", "contact", "telephone_mobile"],
        "mobile_number": ["mobile", "phone", "contact", "telephone_mobile"],
        "email": ["email_id", "email_address"],
        "pincode": ["pin_code", "postal_code", "pin"],
        "city": ["district", "village_town_city"],
        "state": ["state_name"],
        "bank_account_number": ["account_number", "account_no", "bank_account_no"],
        "ifsc": ["ifsc_code"],
        "gross_monthly_income": ["monthly_salary", "annual_income", "gross_income"],
        "monthly_salary": ["gross_monthly_income", "net_monthly_income"],
        "chassis_number": ["chassis_no", "chassis"],
        "engine_number": ["engine_no", "engine"],
        "make": ["maker", "maker_name", "manufacturer"],
        "model": ["vehicle_model", "make_model"],
        "fuel_type": ["fuel", "fuel_used"],
        "seating_capacity": ["seats", "capacity"],
        "invoice_date": ["date", "agreement_date"],
        "purchase_price": ["sale_amount", "amount", "property_value"],
        "insurance_company": ["insurer", "insurance_name", "company"],
        "insurance_policy_number": ["policy_number", "policy_no"],
        "claim_amount": ["amount_claimed"],
        "total_hospital_bill": ["total_amount", "bill_amount"],
    }

    alt_names = aliases.get(target_field, [])
    for alt in alt_names:
        if alt in cumulative and cumulative[alt] is not None:
            return cumulative[alt]

    # Universal normalized token overlap fallback for arbitrary/unknown forms
    return _semantic_token_match(cumulative, target_field)


def map_agent(state: AgentState) -> dict:
    """
    Maps cumulative_fields onto the form schema's key_fields and builds manifest.
    """
    route_history = list(state.get("route_history", []))
    route_history.append("map_agent")

    schema_source = state.get("schema_source", "unknown")
    source_enum = SchemaSource(schema_source) if schema_source in SchemaSource.__members__ else SchemaSource.unknown
    cumulative_fields = state.get("cumulative_fields", {})
    form_schema       = state.get("form_schema", {})
    key_fields        = form_schema.get("key_fields", [])
    supplied_docs     = state.get("supplied_docs", [])

    primary_doc = "supporting_document"
    if supplied_docs:
        first = supplied_docs[0]
        primary_doc = first.get("path", "doc.pdf") if isinstance(first, dict) else first.path

    # Combine schema key_fields with real labels discovered directly from the uploaded PDF
    discovered_labels = _discover_pdf_labels(state.get("target_form_path"))
    fields_to_map: list[str] = []
    for f_name in list(key_fields) + discovered_labels:
        if f_name and f_name not in fields_to_map:
            fields_to_map.append(f_name)
    if not fields_to_map:
        fields_to_map = [k for k in cumulative_fields.keys() if not k.startswith("_")]

    mapped: dict[str, Any] = {}
    manifest: list[dict] = []

    for field in fields_to_map:
        val = _find_field_value(cumulative_fields, field)
        mapped[field] = val

    # For any fields still unmapped, invoke frontier LLM to semantically match
    unmapped = [f for f in fields_to_map if mapped.get(f) is None]
    allow_llm = os.getenv("ENV", "dev").lower() != "test" or os.getenv("ENABLE_LLM_MAPPING", "").lower() in ("1", "true")
    if allow_llm and unmapped and cumulative_fields:
        try:
            import json
            from app.services.llm import get_llm_provider
            provider = get_llm_provider()
            if provider.health_check():
                clean_profile = {k: v for k, v in cumulative_fields.items() if not k.startswith("_") and v is not None}
                schema_spec = {
                    "type": "object",
                    "properties": {f: {"type": "string"} for f in unmapped},
                }
                prompt = (
                    "You are a semantic form field mapper.\n"
                    f"Match these unmapped form fields to the best value from the available extracted user data.\n"
                    f"Form fields to map: {unmapped}\n\n"
                    f"Extracted User Data:\n{json.dumps(clean_profile)}\n\n"
                    "Only map a value if there is a clear semantic match. If no match exists, return null. Never guess."
                )
                llm_matches = provider.complete_json(schema_spec, [{"role": "user", "content": prompt}])
                if isinstance(llm_matches, dict):
                    for k, v in llm_matches.items():
                        if k in mapped and mapped[k] is None and v is not None:
                            mapped[k] = v
        except Exception:
            pass

    for field in fields_to_map:
        val = mapped.get(field)
        has_value = (val is not None)
        entry = ManifestEntry(
            field_name=field,
            value=str(val) if has_value else None,
            source_doc=primary_doc,
            confidence=0.92 if has_value else 0.0,
            schema_source=source_enum,
            page_number=0,
            needs_review=(not has_value),
        )
        manifest.append(entry.model_dump())

    # Also include any extracted non-sentinel fields from cumulative_fields
    for k, v in cumulative_fields.items():
        if not k.startswith("_") and k not in mapped and v is not None:
            mapped[k] = v
            entry = ManifestEntry(
                field_name=k,
                value=str(v),
                source_doc=primary_doc,
                confidence=0.92,
                schema_source=source_enum,
                page_number=0,
                needs_review=False,
            )
            manifest.append(entry.model_dump())

    return {
        "mapped_fields": mapped,
        "manifest":      manifest,
        "route_history": route_history,
        "error":         None,
    }


def build_draft_manifest(state: AgentState) -> list[dict]:
    """
    Build a transparent manifest even when the graph paused in human_review_agent
    before reaching map_agent, preserving placeholder warnings and missing fields.
    """
    from app.engine.validators import is_placeholder_value

    schema_source = state.get("schema_source", "unknown")
    source_enum = SchemaSource(schema_source) if schema_source in SchemaSource.__members__ else SchemaSource.unknown
    cumulative_fields = state.get("cumulative_fields", {})
    form_schema = state.get("form_schema", {})
    key_fields = form_schema.get("key_fields", [])
    supplied_docs = state.get("supplied_docs", [])

    primary_doc = "supporting_document"
    if supplied_docs:
        first = supplied_docs[0]
        primary_doc = first.get("path", "doc.pdf") if isinstance(first, dict) else first.path

    fields_to_map = list(key_fields) if key_fields else [k for k in cumulative_fields.keys() if not k.startswith("_")]
    manifest: list[dict] = []
    seen: set[str] = set()

    for field in fields_to_map:
        seen.add(field)
        val = _find_field_value(cumulative_fields, field)
        is_ph = bool(val and is_placeholder_value(str(val)))
        has_val = val is not None and not is_ph
        manifest.append(
            ManifestEntry(
                field_name=field,
                value=str(val) if val is not None else None,
                source_doc=primary_doc,
                confidence=0.90 if has_val else 0.0,
                schema_source=source_enum,
                page_number=0,
                needs_review=(not has_val),
            ).model_dump()
        )

    for k, v in cumulative_fields.items():
        if not k.startswith("_") and k not in seen and v is not None:
            is_ph = is_placeholder_value(str(v))
            manifest.append(
                ManifestEntry(
                    field_name=k,
                    value=str(v),
                    source_doc=primary_doc,
                    confidence=0.90 if not is_ph else 0.0,
                    schema_source=source_enum,
                    page_number=0,
                    needs_review=is_ph,
                ).model_dump()
            )

    return manifest
