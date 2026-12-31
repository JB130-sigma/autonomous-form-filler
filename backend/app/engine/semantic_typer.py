"""
app/engine/semantic_typer.py
----------------------------
Stage 2: Semantic Typing (Form-Agnostic Ontology).
Maps discovered form fields to universal semantic concepts:
- person.given_name, person.family_name, person.full_name, person.father_name
- date.birth, date.signing, date.generic, date.expiry
- id.national, id.tax, id.passport, id.registration
- contact.phone, contact.email
- address.line, address.city, address.region, address.postal, address.country
- money.amount, money.currency
- quantity.area, percentage, yes_no, enum, free_text, signature, place.signing
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from typing import Optional
from app.engine.field_detector import FieldDefinition, FormSchema


_I18N_LABELS_PATH = os.path.join(os.path.dirname(__file__), "semantic_labels_i18n.json")
_I18N_PATTERNS: list[tuple[str, str, float]] = []


def _load_i18n_patterns() -> list[tuple[str, str, float]]:
    global _I18N_PATTERNS
    if _I18N_PATTERNS:
        return _I18N_PATTERNS
    if os.path.exists(_I18N_LABELS_PATH):
        try:
            with open(_I18N_LABELS_PATH, "r", encoding="utf-8") as f:
                data: dict[str, list[str]] = json.load(f)
            patterns = []
            for sem_type, kws in data.items():
                for kw in kws:
                    norm_kw = unicodedata.normalize("NFC", kw).strip().lower()
                    if norm_kw:
                        patterns.append((sem_type, norm_kw, 0.95))
            # Sort longest-first to ensure multi-word specific phrases match first
            patterns.sort(key=lambda x: len(x[1]), reverse=True)
            _I18N_PATTERNS = patterns
        except Exception:
            _I18N_PATTERNS = []
    return _I18N_PATTERNS


SEMANTIC_PATTERNS: list[tuple[str, list[str], float]] = [
    # (semantic_type, keyword_patterns, default_confidence)
    # Most specific multi-word patterns MUST appear before generic ones!
    ("employment.employer_name", ["employer's name", "employer’s name", "employer name", "company name"], 0.95),
    ("employment.designation", ["designation", "occupation"], 0.92),
    ("financials.bank_name", ["bank name"], 0.95),
    ("financials.branch_name", ["branch name"], 0.94),
    ("property.project_name", ["project name"], 0.93),
    ("property.type", ["property type"], 0.93),
    ("property.seller_name", ["name of seller", "seller"], 0.93),
    ("person.father_name", ["name of father", "father name", "father's name", "father/spouse", "son/wife/daughter of", "care of", "parent name", "guardian name"], 0.94),
    ("person.mother_name", ["name of mother", "mother name", "mother's name"], 0.94),
    ("person.spouse_name", ["name of spouse", "spouse name", "spouse's name"], 0.94),
    ("person.given_name", ["first name", "given name", "forename"], 0.95),
    ("person.middle_name", ["middle name"], 0.95),
    ("person.family_name", ["last name", "surname", "family name"], 0.95),
    ("person.full_name", ["full name", "applicant name", "name of applicant", "name in full", "candidate name", "insured name", "client name", "borrower name", "patient name", "student name", "owner name", "proprietor name", "full name of person"], 0.95),
    ("person.gender", ["gender", "sex"], 0.95),
    ("person.marital_status", ["marital status"], 0.95),
    ("person.residential_status", ["residential status"], 0.95),
    ("person.age", ["age of person", "applicant age", "age"], 0.92),

    # Dates (specific before generic)
    ("date.birth", ["date of birth", "birth date", "dob", "born on", "d.o.b"], 0.96),
    ("date.agreement", ["date of agreement to sale", "date of agreement", "agreement date"], 0.94),
    ("date.admission", ["date of admission", "admission date"], 0.94),
    ("date.discharge", ["date of discharge", "discharge date"], 0.94),
    ("date.signing", ["date of signature", "signing date", "date of execution", "dated this", "date:"], 0.88),
    ("date.expiry", ["expiry date", "valid until", "expiration date", "valid up to", "visa issue date"], 0.92),
    ("date.generic", ["date", "effective date", "invoice date"], 0.80),

    # Identifiers & Banking Codes
    ("id.ifsc", ["ifsc code", "ifsc"], 0.97),
    ("id.bank_account", ["account number", "account no", "bank account"], 0.95),
    ("id.tax", ["pan number", "pan no", "pan", "tax id", "ssn", "social security", "tin", "ein", "national insurance"], 0.96),
    ("id.national", ["aadhaar/uid no", "aadhaar number", "aadhaar", "uid no", "national id", "civil id", "emirates id", "uidai", "id number"], 0.96),
    ("id.passport", ["passport no", "passport number", "travel document number"], 0.95),
    ("id.voter", ["voter id no", "voter id"], 0.95),
    ("id.driving_license", ["driving license no", "driving licence no"], 0.95),
    ("id.registration", ["chassis", "engine no", "vin", "registration no", "rc no", "udyam", "license no", "licence no"], 0.92),

    # Contacts
    ("contact.phone", ["mobile", "phone", "telephone", "cell", "contact no", "tel no", "phone number"], 0.95),
    ("contact.email", ["email", "e-mail", "email address", "electronic mail", "email id"], 0.96),

    # Address (specific lines & components before generic address)
    ("address.line1", ["current address line 1", "address line 1", "address 1"], 0.94),
    ("address.line2", ["address line 2", "address 2"], 0.94),
    ("address.line3", ["address line 3", "address 3"], 0.94),
    ("address.postal", ["pincode", "pin code", "postal code", "zip", "zip code", "post code", "pin"], 0.96),
    ("address.district", ["district"], 0.93),
    ("address.village", ["village"], 0.90),
    ("address.city", ["city", "town", "municipality", "place of birth"], 0.90),
    ("address.region", ["state", "province", "region", "territory"], 0.90),
    ("address.country", ["country", "nationality", "citizenship"], 0.88),
    ("address.line", ["permanent address", "residential address", "current address", "property address", "address"], 0.92),

    # Employment & Banking
    ("financials.gross_monthly_income", ["gross monthly income", "gross salary"], 0.95),
    ("financials.net_monthly_income", ["net monthly income", "net salary"], 0.95),
    ("financials.annual_income", ["household annual income", "annual income"], 0.95),
    ("financials.requested_loan_amount", ["requested loan amount", "loan amount"], 0.95),
    ("financials.property_value", ["property value", "amount as per agreement to sale", "total cost"], 0.94),
    ("financials.tenure_months", ["tenure"], 0.90),
    ("quantity.area", ["super built-up area", "built up area", "built-up area", "carpet area", "area", "sq ft", "plot size", "hectares", "acres"], 0.90),

    # Generic Financials & Numbers
    ("money.amount", ["amount", "salary", "income", "price", "cost", "sum assured", "turnover", "total", "premium", "consideration", "fee"], 0.88),
    ("money.currency", ["currency", "in inr", "in usd", "in eur", "in gbp"], 0.92),
    ("percentage", ["percentage", "percent", "%", "shareholding"], 0.88),

    # Protected / Execution
    ("signature", ["signature", "sign", "specimen signature", "thumb impression", "applicant sign"], 0.98),
    ("place.signing", ["place", "station", "signed at", "location:"], 0.88),
]


CHECKBOX_OPTION_SEMANTICS: list[tuple[str, list[str]]] = [
    ("person.gender", ["male", "female", "third gender", "transgender"]),
    ("person.marital_status", ["single", "married", "divorced", "widowed"]),
    ("person.residential_status", ["resident indian", "non-resident indian", "person of indian origin", "foreign citizen"]),
    ("address.residential_type", ["owned", "rented", "company lease"]),
    ("employment.occupation", ["salaried", "self-employed", "self employed", "business", "agriculturist", "retired", "pensioner", "student", "home maker", "unemployed"]),
    ("financials.loan_purpose", ["purchase of a new house", "purchase of flat", "purchase of old house", "purchase of plot", "construction", "extension", "repair or renovation", "takeover"]),
    ("financials.repayment_mode", ["nach", "standing instruction"]),
    ("financials.collateral_type", ["immovable property", "term deposit", "nsc/kvp", "life insurance policy", "third party guarantee"]),
    ("vehicle.ownership_type", ["individual", "autonomous body", "central government"]),
    ("vehicle.condition", ["a new vehicle", "ex-army vehicle", "imported vehicle"]),
]


def infer_semantic_type(field: FieldDefinition) -> tuple[str, float]:
    """
    Infers the semantic type from the field's label text, shape, and length hints.
    Supports English as well as Indic regional languages (Hindi, Bengali, Tamil, Telugu, Gujarati, Marathi).
    Returns (semantic_type, confidence).
    """
    label_norm = unicodedata.normalize("NFC", field.label_text).strip().lower()

    if field.is_protected:
        sign_words = ["sign", "हस्ताक्षर", "दस्तखत", "सही", "स्वाक्षरी", "স্বাক্ষর", "கையொப்பம்", "సంతకం", "સહી"]
        is_sign = any(w in label_norm for w in sign_words)
        return ("signature" if is_sign else "protected_area", 0.99)

    # 1. Check I18N Indic labels (longest match first)
    i18n_patterns = _load_i18n_patterns()
    for sem_type, kw, base_conf in i18n_patterns:
        if kw in label_norm:
            conf = base_conf
            if sem_type == "id.tax" and field.field_type == "comb" and field.max_chars == 10:
                conf = 0.99
            elif sem_type == "id.national" and field.field_type == "comb" and field.max_chars == 12:
                conf = 0.99
            elif sem_type == "address.postal" and field.max_chars in (5, 6):
                conf = 0.99
            elif sem_type.startswith("date.") and (field.max_chars == 8 or field.field_type == "date_split"):
                conf = 0.98
            return sem_type, conf

    # Exact standalone label match for bare 'name' (never match 'Building name', 'Business Name', etc.)
    if label_norm in ("name", "applicant", "borrower"):
        return "person.full_name", 0.95

    # Ignore long declaration sentences or POA/Chairman third-party fields
    if len(label_norm) > 65 or any(tp in label_norm for tp in ("poa holder", "chairman", "guarantor")):
        return "free_text", 0.60

    # 2. Exact or keyword substring match for English patterns
    for sem_type, keywords, base_conf in SEMANTIC_PATTERNS:
        for kw in keywords:
            # Word boundary search
            if re.search(rf"\b{re.escape(kw)}\b", label_norm):
                # Format hint reinforcement
                conf = base_conf
                if sem_type == "id.tax" and field.field_type == "comb" and field.max_chars == 10:
                    conf = 0.99
                elif sem_type == "id.national" and field.field_type == "comb" and field.max_chars == 12:
                    conf = 0.99
                elif sem_type == "address.postal" and field.max_chars in (5, 6):
                    conf = 0.99
                elif sem_type.startswith("date.") and (field.max_chars == 8 or field.field_type == "date_split"):
                    conf = 0.98
                return sem_type, conf

    # Shape-based defaults
    if field.field_type == "checkbox":
        for sem_type, opt_kws in CHECKBOX_OPTION_SEMANTICS:
            if any(re.search(rf"\b{re.escape(okw)}\b", label_norm) for okw in opt_kws):
                return sem_type, 0.92
        return "yes_no", 0.85
    elif field.field_type == "radio_group":
        return "enum", 0.85
    elif field.field_type == "comb" and field.max_chars in (5, 6) and not any(
        bad in label_norm for bad in ("rs", "inr", "amount", "cost", "and", "or", "the", "customer")
    ):
        return "address.postal", 0.70
    elif field.field_type == "comb" and field.max_chars in (8, 10):
        return "id.generic_code", 0.65

    return "free_text", 0.60


def type_form_schema(schema: FormSchema) -> FormSchema:
    """
    Applies semantic typing across all discovered fields in the schema.
    """
    typed_fields: list[FieldDefinition] = []

    for f in schema.fields:
        sem_type, conf = infer_semantic_type(f)
        f.semantic_type = sem_type
        # Calibrate overall field confidence
        f.confidence = round(min(f.confidence, conf), 2)
        typed_fields.append(f)

    schema.fields = typed_fields
    return schema
