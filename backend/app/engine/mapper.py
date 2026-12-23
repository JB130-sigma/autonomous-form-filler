"""
app/engine/mapper.py
--------------------
Stage 4: Form-Agnostic Mapping Engine.
Links discovered FormSchema fields with CanonicalProfile data:
- Resolves semantic types and label aliases
- Applies Stage 4 normalizers (casing, comb splitting, date formats, abbreviations)
- Enforces pluggable validation and junk rejection (FF-A value_sanitizer)
- Hard/soft validator tiers (FF-E): hard fail → needs_review; soft → fill + flagged
- Provenance tracking: every MappedField records source, confidence, derived flag (FF-D)
- Determines fallback policy ('N/A', '-', or blank) for unsupplied fields
- Never truncates: if calculate_field_fit returns None, flags for annexure/review (FF-B)
"""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

from app.engine.canonical_profile import CanonicalProfile
from app.engine.field_detector import FieldDefinition, FormSchema
from app.engine.normalizers import (
    calculate_field_fit,
    match_option_choice,
    normalize_amount,
    normalize_date,
    normalize_name,
    normalize_text,
)
from app.engine.validators import (
    is_junk_or_boilerplate,
    validate_aadhaar,
    validate_aadhaar_strict,
    validate_date,
    validate_ifsc,
    validate_ifsc_strict,
    validate_pan,
    validate_pan_strict,
    validate_phone,
    validate_us_ssn,
    validate_vin,
    validate_vin_strict,
    validate_mobile_strict,
    is_placeholder_value,
)
from app.engine.value_sanitizer import sanitize_value


class MappedField(BaseModel):
    field_id: str
    page: int
    label_text: str
    field_type: str
    geometry: tuple[float, float, float, float]
    semantic_type: Optional[str]
    raw_value: Optional[Any] = None
    normalized_value: Optional[str] = None
    font_size: float = 9.0
    action: Literal["fill", "tick", "n_a", "protected", "needs_review", "blank"]
    reason: Optional[str] = None
    confidence: float = 1.0
    source: str = "canonical_profile"
    # FF-D: Provenance tracking
    source_doc: Optional[str] = None        # e.g. "aadhaar.pdf"
    source_page: Optional[int] = None       # page index in source doc
    source_bbox: Optional[tuple[float, float, float, float]] = None
    extractor: str = "rule_based"           # "rule_based" | "llm" | "ocr" | "user_input"
    derived: bool = False                   # True when value is computed, not directly extracted
    derived_formula: Optional[str] = None  # e.g. "dob→age"
    validator_hard_fail: bool = False       # Hard validation failure flag
    validator_soft_warn: bool = False       # Soft validation warning flag
    validator_message: Optional[str] = None
    cells: list[tuple[float, float, float, float]] = Field(default_factory=list)
    options_to_tick: list[str] = Field(default_factory=list)  # option_ids to tick


class Annexure(BaseModel):
    annexure_id: str = "Annexure A"
    title: str = "Supplementary Details - Continuation Sheet"
    section: str = "Continuation Details"
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)


class MappingPlan(BaseModel):
    form_fingerprint: str
    total_fields: int
    fields: list[MappedField]
    needs_review_count: int = 0
    filled_count: int = 0
    n_a_count: int = 0
    protected_count: int = 0
    annexures: list[Annexure] = Field(default_factory=list)


def map_schema_to_profile(schema: FormSchema, profile: CanonicalProfile) -> MappingPlan:
    """
    Produces the complete MappingPlan mapping each schema field to a normalized value.
    Handles repeating groups and generates Annexure overflow entries when data exceeds available slots.
    """
    mapped_fields: list[MappedField] = []
    plan_annexures: list[Annexure] = []
    form_labels = [f.label_text for f in schema.fields if f.label_text]

    # Track repeat group capacities and consumption
    repeat_counts: dict[str, int] = {}
    repeat_capacities: dict[str, int] = {}
    for f in schema.fields:
        if f.repeat_group:
            repeat_capacities[f.repeat_group] = repeat_capacities.get(f.repeat_group, 0) + 1

    for f in schema.fields:
        field_reason: Optional[str] = None

        # 1. Protected fields (signatures, photos, stamps)
        if f.is_protected or f.field_type == "protected":
            mapped_fields.append(
                MappedField(
                    field_id=f.id,
                    page=f.page,
                    label_text=f.label_text,
                    field_type=f.field_type,
                    geometry=f.geometry,
                    semantic_type=f.semantic_type,
                    action="protected",
                    reason="Protected field (signature/stamp/photo/official use only) - must not be filled by AI.",
                    confidence=1.0,
                )
            )
            continue

        # 2. Checkbox / Radio fields
        if f.field_type in ("checkbox", "radio_group"):
            # Check if profile has value for semantic type or field label
            choice_val = profile.get_semantic_value(f.semantic_type or "yes_no")
            if choice_val is None:
                choice_val = profile.get_semantic_value(f.label_text)

            option_labels = [opt.label for opt in f.options]
            # Strict single-checkbox matching: e.g. checkbox labeled 'Male' when gender=='Male',
            # avoiding false substring match of 'ri' or 'male' inside 'Female'.
            matched_opt = None
            if choice_val is not None:
                c_str = str(choice_val).strip().lower()
                if len(option_labels) == 1:
                    opt_l = option_labels[0].strip().lower()
                    opt_clean = opt_l.split("(")[0].strip()
                    if c_str and (
                        c_str == opt_l
                        or c_str == opt_clean
                        or (f"({c_str})" in opt_l)
                        or (opt_clean in c_str and len(opt_clean) >= 4)
                    ):
                        matched_opt = option_labels[0]
                if matched_opt is None and len(option_labels) > 1:
                    matched_opt = match_option_choice(choice_val, option_labels)

            if matched_opt:
                # Find matching option ID
                matched_ids = [opt.option_id for opt in f.options if opt.label == matched_opt]
                mapped_fields.append(
                    MappedField(
                        field_id=f.id,
                        page=f.page,
                        label_text=f.label_text,
                        field_type=f.field_type,
                        geometry=f.geometry,
                        semantic_type=f.semantic_type,
                        raw_value=choice_val,
                        normalized_value=matched_opt,
                        action="tick",
                        options_to_tick=matched_ids,
                        reason=f"Option '{matched_opt}' selected based on profile data.",
                    )
                )
            else:
                mapped_fields.append(
                    MappedField(
                        field_id=f.id,
                        page=f.page,
                        label_text=f.label_text,
                        field_type=f.field_type,
                        geometry=f.geometry,
                        semantic_type=f.semantic_type,
                        action="blank" if f.fallback_policy == "blank" else "n_a",
                        reason="Option not selected / not applicable.",
                    )
                )
            continue

        # 3. Text / Comb / Line fields with repeat-group & list overflow handling
        if f.repeat_group:
            group_key = f.repeat_group
            group_val = profile.get_semantic_value(group_key)
            if group_val is None:
                for k, pv in profile.raw_kv.items():
                    if k.lower() == group_key.lower():
                        group_val = pv.value
                        break

            if isinstance(group_val, list):
                idx = repeat_counts.get(group_key, 0)
                repeat_counts[group_key] = idx + 1
                if idx < len(group_val):
                    item = group_val[idx]
                    if isinstance(item, dict):
                        val = item.get(f.semantic_type) or item.get(f.label_text) or next(iter(item.values()), str(item))
                    else:
                        val = item
                else:
                    val = None

                cap = repeat_capacities.get(group_key, 1)
                if idx == cap - 1 and len(group_val) > cap:
                    overflow_items = group_val[cap:]
                    field_reason = f"Data exceeds form capacity (overflow); {len(overflow_items)} item(s) moved to Annexure A"
                    headers = []
                    rows = []
                    if overflow_items and isinstance(overflow_items[0], dict):
                        headers = [str(k).replace("_", " ").title() for k in overflow_items[0].keys()]
                        for it in overflow_items:
                            rows.append([str(it.get(k, "")) for k in overflow_items[0].keys()])
                    else:
                        headers = [f.label_text or "Details"]
                        for it in overflow_items:
                            rows.append([str(it)])

                    plan_annexures.append(
                        Annexure(
                            annexure_id="Annexure A",
                            title="Supplementary Overflow Information",
                            section=f.section or group_key.replace("_", " ").title(),
                            headers=headers,
                            rows=rows,
                        )
                    )
            else:
                val = group_val
        else:
            val = profile.get_semantic_value(f.semantic_type or "")
            if val is None:
                val = profile.get_semantic_value(f.label_text)

            if isinstance(val, list):
                if len(val) > 1:
                    overflow_items = val[1:]
                    field_reason = f"Data exceeds field capacity (overflow); {len(overflow_items)} item(s) moved to Annexure A"
                    val = val[0]
                    rows = []
                    headers = []
                    if overflow_items and isinstance(overflow_items[0], dict):
                        headers = [str(k).replace("_", " ").title() for k in overflow_items[0].keys()]
                        for it in overflow_items:
                            rows.append([str(it.get(k, "")) for k in overflow_items[0].keys()])
                    else:
                        headers = [f.label_text or "Details"]
                        for it in overflow_items:
                            rows.append([str(it)])

                    plan_annexures.append(
                        Annexure(
                            annexure_id="Annexure A",
                            title="Supplementary Overflow Information",
                            section=f.section or f.label_text,
                            headers=headers,
                            rows=rows,
                        )
                    )
                elif len(val) == 1:
                    val = val[0]
                else:
                    val = None

        # Handle Missing Values
        if val is None or str(val).strip() == "":
            if f.required:
                mapped_fields.append(
                    MappedField(
                        field_id=f.id,
                        page=f.page,
                        label_text=f.label_text,
                        field_type=f.field_type,
                        geometry=f.geometry,
                        semantic_type=f.semantic_type,
                        action="needs_review",
                        reason=f"Required field '{f.label_text}' is missing from user data.",
                        confidence=0.0,
                    )
                )
            else:
                fallback_str = "N/A" if f.fallback_policy == "N/A" else ("-" if f.fallback_policy == "dash" else "")
                mapped_fields.append(
                    MappedField(
                        field_id=f.id,
                        page=f.page,
                        label_text=f.label_text,
                        field_type=f.field_type,
                        geometry=f.geometry,
                        semantic_type=f.semantic_type,
                        normalized_value=fallback_str if fallback_str else None,
                        action="n_a" if fallback_str else "blank",
                        reason="Optional field without user data — applied fallback policy.",
                        confidence=1.0,
                    )
                )
            continue

        # FF-A: Run value through the hygiene sanitizer first
        field_type_hint = "text"
        sem_lower = (f.semantic_type or "").lower()
        if "tax" in sem_lower or "pan" in sem_lower:
            field_type_hint = "pan"
        elif "national" in sem_lower or "aadhaar" in sem_lower or "uid" in sem_lower:
            field_type_hint = "aadhaar"
        elif "ifsc" in sem_lower or "bank_code" in sem_lower:
            field_type_hint = "ifsc"
        elif "vin" in sem_lower or "chassis" in sem_lower:
            field_type_hint = "vin"
        elif "phone" in sem_lower or "mobile" in sem_lower:
            field_type_hint = "phone"
        elif "email" in sem_lower:
            field_type_hint = "email"
        elif "pin" in sem_lower or "pincode" in sem_lower or "postal" in sem_lower:
            field_type_hint = "pin"

        sanitized_val, san_reason = sanitize_value(
            val,
            field_type=field_type_hint,
            form_label_tokens=set(form_labels),
            field_label=f.label_text or "",
        )

        if sanitized_val is None:
            mapped_fields.append(
                MappedField(
                    field_id=f.id,
                    page=f.page,
                    label_text=f.label_text,
                    field_type=f.field_type,
                    geometry=f.geometry,
                    semantic_type=f.semantic_type,
                    raw_value=val,
                    action="needs_review",
                    reason=f"FF-A sanitizer rejected value: {san_reason}",
                    confidence=0.0,
                )
            )
            continue

        val = sanitized_val

        # FF-E: Strict hard/soft validation for typed fields
        hard_fail = False
        soft_warn = False
        val_msg = ""
        if field_type_hint == "aadhaar":
            hard_fail, soft_warn, val_msg = validate_aadhaar_strict(str(val))
        elif field_type_hint == "pan":
            hard_fail, soft_warn, val_msg = validate_pan_strict(str(val))
        elif field_type_hint == "ifsc":
            hard_fail, soft_warn, val_msg = validate_ifsc_strict(str(val))
        elif field_type_hint == "vin":
            hard_fail, soft_warn, val_msg = validate_vin_strict(str(val))
        elif field_type_hint == "phone":
            hard_fail, soft_warn, val_msg = validate_mobile_strict(str(val))

        # Check placeholder values (any type)
        if not hard_fail and is_placeholder_value(str(val)):
            hard_fail = True
            val_msg = f"Known placeholder/test value rejected: '{val}'"

        if hard_fail:
            mapped_fields.append(
                MappedField(
                    field_id=f.id,
                    page=f.page,
                    label_text=f.label_text,
                    field_type=f.field_type,
                    geometry=f.geometry,
                    semantic_type=f.semantic_type,
                    raw_value=val,
                    action="needs_review",
                    reason=f"FF-E hard validation fail: {val_msg}",
                    confidence=0.0,
                    validator_hard_fail=True,
                    validator_message=val_msg,
                )
            )
            continue

        # Legacy junk check (belt-and-suspenders, sanitizer catches most)
        is_junk, junk_reason = is_junk_or_boilerplate(val, form_labels)
        if is_junk:
            mapped_fields.append(
                MappedField(
                    field_id=f.id,
                    page=f.page,
                    label_text=f.label_text,
                    field_type=f.field_type,
                    geometry=f.geometry,
                    semantic_type=f.semantic_type,
                    raw_value=val,
                    action="needs_review",
                    reason=f"Rejected junk value: {junk_reason}",
                    confidence=0.0,
                )
            )
            continue

        # 4. Normalization based on Semantic Type and Field Shape
        norm_val = str(val).strip()
        sem = f.semantic_type or ""

        if sem.startswith("person."):
            norm_val = normalize_name(norm_val, target_format="full", uppercase=True)
        elif sem.startswith("date."):
            norm_val = normalize_date(norm_val, comb_mode=(f.field_type == "comb"))
        elif sem == "id.tax":
            vr = validate_pan(norm_val)
            norm_val = vr.normalized_value or norm_val.upper()
        elif sem == "id.national":
            vr = validate_aadhaar(norm_val)
            norm_val = vr.normalized_value or norm_val
        elif sem in ("money.amount",) or sem.startswith("financials.") and any(m in sem for m in ("income", "amount", "value")):
            norm_val = normalize_amount(norm_val, style="indian", decimals=0)
        elif sem == "quantity.area":
            import re as _re
            cleaned_num = _re.sub(r"[^0-9.]", "", norm_val).strip(".")
            norm_val = cleaned_num or norm_val
        elif sem == "contact.phone":
            norm_val = normalize_text(norm_val, uppercase=False)
        elif sem == "contact.email":
            norm_val = norm_val.lower().strip()
        else:
            norm_val = normalize_text(norm_val, uppercase=True)

        # 5. Field Capacity & Fit Check (FF-B: None → annexure/review, never truncate)
        fitted_val, chosen_font_size = calculate_field_fit(
            norm_val,
            field_width=f.capacity_width,
            base_font_size=9.0,
            min_font_size=6.5,
        )

        if fitted_val is None:
            # Text overflows even with abbreviations — flag for review/annexure
            mapped_fields.append(
                MappedField(
                    field_id=f.id,
                    page=f.page,
                    label_text=f.label_text,
                    field_type=f.field_type,
                    geometry=f.geometry,
                    semantic_type=f.semantic_type,
                    raw_value=val,
                    action="needs_review",
                    reason=f"FF-B: value too long to fit field without truncation. Consider annexure.",
                    confidence=0.5,
                    validator_soft_warn=True,
                    validator_message="Value overflow — flagged for annexure or review",
                )
            )
            continue

        mapped_fields.append(
            MappedField(
                field_id=f.id,
                page=f.page,
                label_text=f.label_text,
                field_type=f.field_type,
                geometry=f.geometry,
                semantic_type=f.semantic_type,
                raw_value=val,
                normalized_value=fitted_val,
                font_size=chosen_font_size,
                action="fill",
                reason=field_reason,
                confidence=f.confidence,
                cells=f.cells,
                extractor="rule_based",
                validator_soft_warn=soft_warn,
                validator_message=val_msg if soft_warn else None,
            )
        )

    # Summarize plan metrics
    needs_review = sum(1 for m in mapped_fields if m.action == "needs_review")
    filled = sum(1 for m in mapped_fields if m.action in ("fill", "tick"))
    n_a = sum(1 for m in mapped_fields if m.action == "n_a")
    protected = sum(1 for m in mapped_fields if m.action == "protected")

    return MappingPlan(
        form_fingerprint=schema.form_fingerprint,
        total_fields=len(mapped_fields),
        fields=mapped_fields,
        needs_review_count=needs_review,
        filled_count=filled,
        n_a_count=n_a,
        protected_count=protected,
        annexures=plan_annexures,
    )
