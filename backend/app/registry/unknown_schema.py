"""
app/registry/unknown_schema.py
==============================
UNKNOWN SCHEMA HANDLER — Gemini-Powered Dynamic Schema Inference
=================================================================
When a form is uploaded that does NOT match any registered schema in
form_registry.py, this module is invoked to:

  1. Call Google Gemini to read the form title / visible text / OCR text.
  2. Ask Gemini to infer:
       - The form's probable purpose & domain
       - A list of required documents with plain-English reasons
       - A list of key fields to fill
       - A complexity tier (1-4)
  3. Return the inferred schema in the same shape as a registry entry
     so the rest of the pipeline (UploadFlow checklist, agents) works
     transparently.

API KEY ROTATION — fallback mechanism
======================================
You can configure up to 4 Gemini API keys below. The handler tries
them in order; if one is exhausted (429 Too Many Requests) or invalid,
it silently falls back to the next. This gives continuous availability
even when one key's free quota runs out.

HOW TO CONFIGURE
=================
Paste your API key(s) below under the GEMINI_API_KEYS list.
You may set keys in one of two ways:

  OPTION A — directly in this file (simple, no .env needed):
      GEMINI_API_KEYS = [
          "AIzaSyXXXXXXXXXXXXXXXXXXXXXXXXXXXXX",   # Key 1 (primary)
          "AIzaSyYYYYYYYYYYYYYYYYYYYYYYYYYYYYY",   # Key 2 (fallback 1)
          "AIzaSyZZZZZZZZZZZZZZZZZZZZZZZZZZZZZ",   # Key 3 (fallback 2)
          "AIzaSyWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",   # Key 4 (fallback 3)
      ]

  OPTION B — via environment variables in .env (more secure):
      GEMINI_API_KEY_1=AIzaSyXXXXXXX...
      GEMINI_API_KEY_2=AIzaSyYYYYYYY...
      GEMINI_API_KEY_3=AIzaSyZZZZZZZ...
      GEMINI_API_KEY_4=AIzaSyWWWWWWW...

Both options may be combined — env vars take priority over list values.


WHICH AGENTS USE API KEYS (reference map)
==========================================

  ┌─────────────────────────────────────┬────────────────────────────────┐
  │ Agent / Module                      │ API Key Required               │
  ├─────────────────────────────────────┼────────────────────────────────┤
  │ unknown_schema.py  (THIS FILE)      │ GEMINI_API_KEY_1 … _4          │
  │   — Dynamic schema inference for   │ (paste keys in list below)     │
  │     unregistered / new forms        │                                │
  ├─────────────────────────────────────┼────────────────────────────────┤
  │ agents/extract_agent.py             │ GEMINI_API_KEY  (primary)      │
  │   — LLM-powered field extraction   │ set in backend/.env            │
  │     from OCR text of documents      │ key: GEMINI_API_KEY=...        │
  ├─────────────────────────────────────┼────────────────────────────────┤
  │ agents/map_agent.py                 │ GEMINI_API_KEY  (primary)      │
  │   — Semantic mapping of extracted  │ set in backend/.env            │
  │     fields → form fields            │                                │
  ├─────────────────────────────────────┼────────────────────────────────┤
  │ agents/schema_inference_agent.py    │ CLOUD_LLM_API_KEY  (optional)  │
  │   — Escalation fallback when local │ set in backend/.env            │
  │     Ollama confidence < 0.85        │ CLOUD_LLM_PROVIDER=gemini      │
  ├─────────────────────────────────────┼────────────────────────────────┤
  │ agents/form_type_agent.py           │ GEMINI_API_KEY  (primary)      │
  │   — Classifies unknown forms into  │ set in backend/.env            │
  │     nearest known category          │                                │
  ├─────────────────────────────────────┼────────────────────────────────┤
  │ agents/doc_classify_agent.py        │ GEMINI_API_KEY  (primary)      │
  │   — Classifies uploaded supporting │ set in backend/.env            │
  │     documents against required list │                                │
  ├─────────────────────────────────────┼────────────────────────────────┤
  │ services/vision_service.py          │ VISION_API_KEY  (optional)     │
  │   — Post-fill visual QA of form    │ set in backend/.env            │
  │     (checks text placement)         │ VISION_PROVIDER=openai/gemini  │
  ├─────────────────────────────────────┼────────────────────────────────┤
  │ services/translation_service.py     │ GOOGLE_TRANSLATE_API_KEY       │
  │   — Regional language translation  │  or BHASHINI_API_KEY           │
  │     of form labels / extracted text │ set in backend/.env            │
  └─────────────────────────────────────┴────────────────────────────────┘

TO ADD YOUR KEYS: scroll down to the GEMINI_API_KEYS list and paste them.
"""

from __future__ import annotations

import json
import logging
import os
import time
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# PASTE YOUR GEMINI API KEYS HERE (1 to 4 keys supported)
# Keys are tried in order; exhausted keys are skipped automatically.
# ──────────────────────────────────────────────────────────────────────────────
GEMINI_API_KEYS: list[str] = [
    os.getenv("GEMINI_API_KEY_1", ""),
    os.getenv("GEMINI_API_KEY_2", ""),
    os.getenv("GEMINI_API_KEY_3", ""),
    os.getenv("GEMINI_API_KEY_4", ""),
    os.getenv("GEMINI_API_KEY_5", ""),
    os.getenv("GEMINI_API_KEY", ""),
]

# Deduplicate and filter out empty/placeholder keys
_seen_keys: set[str] = set()
_clean_keys: list[str] = []
for _k in GEMINI_API_KEYS:
    _ks = _k.strip()
    if _ks and not _ks.startswith("YOUR_") and _ks not in _seen_keys:
        _seen_keys.add(_ks)
        _clean_keys.append(_ks)
GEMINI_API_KEYS = _clean_keys

GEMINI_MODEL   = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_TIMEOUT = float(os.getenv("GEMINI_UNKNOWN_SCHEMA_TIMEOUT", "30.0"))

# ──────────────────────────────────────────────────────────────────────────────
# Prompt sent to Gemini for unknown schema inference
# ──────────────────────────────────────────────────────────────────────────────
_SYSTEM_PROMPT = """\
You are an expert Indian government and financial form analyst. 
You will be given the text extracted from an official Indian form whose type is not recognized.

Your task is to analyze the form and produce a JSON object with:
  - "form_name": short official name of the form
  - "display_name": full descriptive name (include statute/ministry if known)
  - "domain": category (e.g., "Income Tax", "Banking", "Government", "Legal", "Corporate Affairs", etc.)
  - "complexity_tier": integer 1-4 (1=simple, 4=complex multi-authority)
  - "probable_purpose": 1-2 sentence description of what this form is for
  - "required_docs": array of objects, each with:
      - "doc_type": snake_case identifier (e.g., "pan", "aadhaar", "bank_statement")
      - "display_name": human-readable document name
      - "reason": why this document is needed (minimum 25 characters, cite legal section if known)
  - "key_fields": array of snake_case field name strings that need to be filled
  - "confidence": float 0.0 to 1.0 indicating how confident you are in this inference

Rules:
- Return ONLY valid JSON. No markdown, no explanation outside the JSON.
- If the form mentions a specific Indian law/section, cite it in the reason.
- required_docs must have at least 3 items and at most 10 items.
- key_fields must have at least 5 items.
- Never guess doc types that are clearly not required for this form.
- If you cannot determine the form at all, set confidence < 0.4 and set required_docs to the universal Indian KYC set.
"""

_UNIVERSAL_KYC_DOCS = [
    {
        "doc_type": "aadhaar",
        "display_name": "Aadhaar Card",
        "reason": "Standard identity and address proof required across all Indian official forms.",
    },
    {
        "doc_type": "pan",
        "display_name": "PAN Card",
        "reason": "Mandatory tax identifier linking financial transactions and identity.",
    },
    {
        "doc_type": "passport_photo",
        "display_name": "Passport-size Photographs",
        "reason": "Biometric identification required for most Indian government and financial forms.",
    },
    {
        "doc_type": "address_proof",
        "display_name": "Address Proof (Utility Bill / Bank Statement)",
        "reason": "Verifies current residential address as required by KYC norms.",
    },
]


# ──────────────────────────────────────────────────────────────────────────────
# Gemini API call with key rotation
# ──────────────────────────────────────────────────────────────────────────────

def _call_gemini_with_rotation(prompt: str) -> Optional[dict[str, Any]]:
    """
    Delegate unknown-schema inference to GroqProvider (if configured) first,
    then GeminiProvider with multi-key rotation.
    Returns parsed JSON dict or None if no valid keys or all keys fail.
    """
    # 1. Prefer GroqProvider when GROQ_API_KEY_* are configured
    try:
        from app.services.llm.groq_provider import GroqProvider, load_groq_keys_from_env
        groq_keys = load_groq_keys_from_env()
        if groq_keys:
            g_provider = GroqProvider(api_keys=groq_keys, timeout_s=GEMINI_TIMEOUT)
            parsed = g_provider.complete_json(
                schema={},
                messages=[{"role": "user", "content": f"{_SYSTEM_PROMPT}\n\nForm text:\n{prompt[:8000]}"}],
                temperature=0.1,
            )
            if isinstance(parsed, dict) and parsed:
                logger.info("[UnknownSchema] Schema inferred via GroqProvider, confidence=%s", parsed.get("confidence", "?"))
                return parsed
    except Exception as exc:
        logger.warning("[UnknownSchema] Groq inference failed cleanly: %s", exc)

    # 2. Fallback to GeminiProvider
    try:
        from app.services.llm.gemini_provider import GeminiProvider, load_gemini_keys_from_env

        keys = GEMINI_API_KEYS or load_gemini_keys_from_env()
        provider = GeminiProvider(
            model_name=GEMINI_MODEL,
            api_keys=keys,
            timeout_s=GEMINI_TIMEOUT,
        )
        if not provider.health_check():
            logger.warning("[UnknownSchema] No Gemini API keys configured via environment variables.")
            return None

        parsed = provider.complete_json(
            schema={},
            messages=[{"role": "user", "content": f"{_SYSTEM_PROMPT}\n\nForm text:\n{prompt[:8000]}"}],
            temperature=0.1,
        )
        if isinstance(parsed, dict) and parsed:
            logger.info("[UnknownSchema] Schema inferred via GeminiProvider, confidence=%s", parsed.get("confidence", "?"))
            return parsed
    except Exception as exc:
        logger.warning("[UnknownSchema] Gemini inference failed cleanly: %s", exc)

    logger.warning("[UnknownSchema] Cloud LLMs unavailable; falling back to local structure analyzer.")
    return None


def _infer_schema_locally(form_text: str, filename: str = "") -> Optional[dict[str, Any]]:
    """
    Deterministic offline form analyzer for completely unknown forms.
    Reads actual printed labels/keywords from the uploaded PDF so unknown forms
    succeed accurately even when cloud LLM keys are missing, rate-limited, or 403/404.
    """
    import re

    text = (form_text or "").strip()
    if len(text) < 15:
        return None

    low = text.lower()

    # 1. Infer readable title from first meaningful line or filename
    title = ""
    for line in text.splitlines():
        cleaned = re.sub(r"\s+", " ", line).strip(" :-_\t")
        if 4 <= len(cleaned) <= 90 and any(ch.isalpha() for ch in cleaned):
            title = cleaned
            break
    if not title:
        title = os.path.splitext(os.path.basename(filename or "Unknown Form"))[0].replace("_", " ").replace("-", " ").strip() or "Unknown Form"

    # 2. Detect domain
    domain = "General"
    domain_rules = [
        ("Banking / Loan", ("loan", "mortgage", "emi", "collateral", "sanction", "ifsc", "bank account", "branch")),
        ("Income Tax / Finance", ("income tax", "assessment year", "tds", "gstin", "turnover", "itr")),
        ("Transport / Vehicle", ("chassis", "engine no", "rto", "vehicle", "registration no", "driving licence")),
        ("Education / Scholarship", ("university", "college", "student", "scholarship", "marksheet", "semester", "course")),
        ("Property / Housing", ("property", "built up", "survey no", "sale deed", "flat", "plot", "land")),
        ("Healthcare / Insurance", ("policy no", "sum assured", "hospital", "medical", "diagnosis", "insurer")),
        ("Employment / HR", ("employer", "employee", "designation", "joining date", "payroll", "department")),
    ]
    for dom_name, kws in domain_rules:
        if any(kw in low for kw in kws):
            domain = dom_name
            break

    # 3. Detect concrete key fields from printed text
    field_patterns: list[tuple[str, tuple[str, ...]]] = [
        ("full_name", ("full name", "applicant name", "name of applicant", "student name", "beneficiary name", "name")),
        ("father_name", ("father's name", "father name", "spouse name", "guardian name")),
        ("dob", ("date of birth", "dob", "birth date")),
        ("gender", ("gender", "sex")),
        ("mobile", ("mobile", "phone", "contact no", "telephone")),
        ("email", ("email", "e-mail")),
        ("address", ("address", "residential", "permanent address", "correspondence")),
        ("pincode", ("pin code", "pincode", "postal code")),
        ("pan", ("pan no", "pan number", "pan card", "permanent account number")),
        ("aadhaar_number", ("aadhaar", "aadhar", "uidai")),
        ("bank_account", ("account no", "account number", "a/c no", "bank account")),
        ("ifsc", ("ifsc", "micr")),
        ("monthly_income", ("income", "salary", "annual income", "gross pay", "net pay")),
        ("employer_name", ("employer", "company name", "organization", "occupation")),
        ("loan_amount", ("loan amount", "amount required", "requested amount", "subsidy", "grant amount")),
        ("tenure", ("tenure", "repayment period", "duration")),
        ("nominee_name", ("nominee", "beneficiary")),
        ("property_value", ("property value", "market value", "estimated cost", "total cost")),
        ("vehicle_reg_no", ("registration no", "vehicle no", "rc no")),
        ("chassis_no", ("chassis", "engine no")),
        ("gstin", ("gstin", "gst no", "gst number")),
        ("policy_no", ("policy no", "policy number")),
        ("education_qualification", ("qualification", "degree", "marksheet", "percentage", "cgpa")),
    ]
    detected_fields: list[str] = []
    for key, phrases in field_patterns:
        if any(re.search(r"(?<![a-z0-9])" + re.escape(p) + r"(?![a-z0-9])", low) for p in phrases):
            detected_fields.append(key)

    # Also capture explicit "Some Label: ____" style fields
    for m in re.finditer(r"(?m)^\s*([A-Za-z][A-Za-z0-9 /()'-]{2,34}?)\s*(?::|\s+_{2,})", text):
        raw_lbl = re.sub(r"[^a-z0-9]+", "_", m.group(1).lower()).strip("_")
        if raw_lbl and len(raw_lbl) >= 3 and raw_lbl not in detected_fields and len(detected_fields) < 30:
            detected_fields.append(raw_lbl)

    if not detected_fields:
        return None

    # 4. Build tailored required_docs based on detected fields
    req_docs: list[dict[str, str]] = [
        {
            "doc_type": "aadhaar",
            "display_name": "Aadhaar Card / Identity Proof",
            "reason": f"Verifies applicant identity and address for '{title}'.",
        },
        {
            "doc_type": "pan",
            "display_name": "PAN Card",
            "reason": f"Standard tax & KYC identifier referenced for '{title}'.",
        },
    ]
    if any(f in detected_fields for f in ("bank_account", "ifsc")):
        req_docs.append({
            "doc_type": "bank_statement",
            "display_name": "Bank Passbook / Statement",
            "reason": "Verifies account number, IFSC code, and banking details requested on this form.",
        })
    if any(f in detected_fields for f in ("monthly_income", "employer_name", "loan_amount")):
        req_docs.append({
            "doc_type": "salary_slip",
            "display_name": "Salary Slip / Income Proof",
            "reason": "Substantiates income, employment, and financial eligibility fields on this form.",
        })
    if any(f in detected_fields for f in ("property_value",)) or domain == "Property / Housing":
        req_docs.append({
            "doc_type": "property_agreement",
            "display_name": "Property / Sale Agreement",
            "reason": "Provides property address, area, and valuation details required by this form.",
        })
    if any(f in detected_fields for f in ("education_qualification",)) or domain == "Education / Scholarship":
        req_docs.append({
            "doc_type": "marksheet",
            "display_name": "Educational Certificate / Marksheet",
            "reason": "Verifies academic qualification and institution details listed on this form.",
        })
    if any(f in detected_fields for f in ("vehicle_reg_no", "chassis_no")) or domain == "Transport / Vehicle":
        req_docs.append({
            "doc_type": "vehicle_rc",
            "display_name": "Vehicle RC / Invoice",
            "reason": "Provides registration, chassis, and engine numbers requested by this form.",
        })
    if len(req_docs) < 3:
        req_docs.append({
            "doc_type": "address_proof",
            "display_name": "Address Proof (Utility Bill / Bank Statement)",
            "reason": "Confirms current residential address for verification and correspondence.",
        })

    confidence = min(0.82, round(0.50 + 0.04 * len(detected_fields), 2))
    slug = re.sub(r"[^A-Z0-9]+", "_", title.upper()).strip("_")[:36] or "UNKNOWN"

    return {
        "form_type": f"INFERRED_{slug}",
        "display_name": title,
        "domain": domain,
        "tier": 2 if len(detected_fields) <= 10 else 3,
        "schema_source": "inferred",
        "confidence": confidence,
        "probable_purpose": f"Automatically analyzed {domain.lower()} form with {len(detected_fields)} detected field(s).",
        "required_docs": req_docs,
        "key_fields": detected_fields,
        "reasoning_checks": [
            f"Detected domain '{domain}' and {len(detected_fields)} field(s) directly from the uploaded form text.",
            "Please review the inferred checklist and confirm any domain-specific documents.",
        ],
        "aliases": [],
    }


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────

def infer_unknown_schema(form_text: str, filename: str = "") -> dict[str, Any]:
    """
    Main entry point.  Called by upload.py when no registry match is found.

    Returns a dict in the same shape as a form_registry.py entry:
      {
        "form_type":      str,
        "display_name":   str,
        "domain":         str,
        "tier":           int,
        "schema_source":  "inferred_by_gemini" | "inferred" | "universal_kyc_fallback",
        "confidence":     float,
        "probable_purpose": str,
        "required_docs":  [ { doc_type, display_name, reason }, ... ],
        "key_fields":     [ str, ... ],
        "reasoning_checks": [ str, ... ],
        "aliases":        [],
      }
    """
    prompt_parts = []
    if filename:
        prompt_parts.append(f"File name: {filename}")
    if form_text and form_text.strip():
        prompt_parts.append(f"Extracted text (first 8000 chars):\n{form_text.strip()[:8000]}")
    prompt = "\n\n".join(prompt_parts) if prompt_parts else "Unknown blank form, no text."

    inferred = _call_gemini_with_rotation(prompt)

    if inferred and isinstance(inferred, dict):
        # Normalise to registry shape
        required_docs = inferred.get("required_docs", [])
        if not isinstance(required_docs, list) or not required_docs:
            required_docs = _UNIVERSAL_KYC_DOCS

        # Validate each doc has all required keys
        clean_docs = []
        for doc in required_docs:
            if isinstance(doc, dict) and "doc_type" in doc and "display_name" in doc:
                if "reason" not in doc or len(str(doc.get("reason", ""))) < 10:
                    doc["reason"] = f"Required for {inferred.get('form_name', 'this form')}."
                clean_docs.append(doc)
        if not clean_docs:
            clean_docs = _UNIVERSAL_KYC_DOCS

        form_name = str(inferred.get("form_name") or filename or "Unknown Form")
        try:
            confidence = float(inferred.get("confidence", 0.6))
        except (TypeError, ValueError):
            confidence = 0.6
        try:
            tier = int(inferred.get("complexity_tier", 2))
        except (TypeError, ValueError):
            tier = 2

        reasoning = [str(inferred.get("probable_purpose") or "Form purpose inferred by Gemini AI.")]
        if confidence < 0.6:
            reasoning.append(
                "⚠️ Confidence is low — please verify required documents manually before proceeding."
            )

        return {
            "form_type":        f"INFERRED_{form_name.upper().replace(' ', '_').replace('-', '_')[:40]}",
            "display_name":     str(inferred.get("display_name") or form_name),
            "domain":           str(inferred.get("domain") or "Unknown"),
            "tier":             max(1, min(4, tier)),
            "schema_source":    "inferred_by_gemini",
            "confidence":       confidence,
            "probable_purpose": str(inferred.get("probable_purpose") or ""),
            "required_docs":    clean_docs,
            "key_fields":       inferred.get("key_fields", []) if isinstance(inferred.get("key_fields"), list) else [],
            "reasoning_checks": reasoning,
            "aliases":          [],
        }

    # ── Local deterministic analyzer (works offline / when cloud keys fail) ──
    local_inferred = _infer_schema_locally(form_text, filename=filename)
    if local_inferred:
        logger.info("[UnknownSchema] Inferred unknown form locally: %s (%d fields)", local_inferred["form_type"], len(local_inferred["key_fields"]))
        return local_inferred

    # ── Hard fallback: universal KYC documents ──────────────────────────────
    logger.warning("[UnknownSchema] Returning universal KYC fallback schema.")
    form_name = filename or "Unknown Form"
    return {
        "form_type":        "UNKNOWN_FORM",
        "display_name":     f"Unknown Form — {form_name}",
        "domain":           "Unknown",
        "tier":             2,
        "schema_source":    "universal_kyc_fallback",
        "confidence":       0.0,
        "probable_purpose": "Form type could not be determined automatically.",
        "required_docs":    _UNIVERSAL_KYC_DOCS,
        "key_fields":       ["full_name", "dob", "address", "mobile", "aadhaar_number", "pan"],
        "reasoning_checks": [
            "Form type could not be identified from text or filename.",
            "⚠️ Please review required documents and verify manually before submitting.",
        ],
        "aliases": [],
    }


def has_gemini_keys() -> bool:
    """Returns True if at least one valid Gemini API key is configured."""
    from app.services.llm.gemini_provider import load_gemini_keys_from_env
    return len(GEMINI_API_KEYS) > 0 or len(load_gemini_keys_from_env()) > 0
