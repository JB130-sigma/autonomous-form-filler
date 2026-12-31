"""
app/services/online_form_service.py
------------------------------------
Playwright browser automation service for user-authorized online web forms.
Strictly separate from offline PDF filling (`pdf_service.py`), while sharing
canonical field synonym mapping & safe path restrictions (`storage_service.py`).
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import subprocess
import tempfile
import uuid
from typing import Any, Optional
from urllib.parse import urlparse

from app.services import storage_service

_RUNNER_JS = os.path.join(os.path.dirname(__file__), "playwright_runner.js")

_FIELD_SYNONYMS: dict[str, tuple[str, ...]] = {
    "full_name": ("applicant_name", "name", "student_name", "customer_name", "candidate_name", "full_legal_name"),
    "applicant_name": ("full_name", "name", "student_name", "customer_name", "candidate_name"),
    "father_name": ("fathers_name", "guardian_name", "parent_name"),
    "mother_name": ("mothers_name",),
    "spouse_name": ("husband_name", "wife_name"),
    "date_of_birth": ("dob", "birth_date", "birthdate"),
    "dob": ("date_of_birth", "birth_date", "birthdate"),
    "mobile": ("phone", "phone_number", "mobile_number", "contact", "contact_number", "telephone"),
    "phone": ("mobile", "mobile_number", "phone_number", "contact", "telephone"),
    "email": ("email_id", "email_address", "e_mail"),
    "pan_number": ("pan", "pan_no", "tax_id"),
    "pan": ("pan_number", "pan_no"),
    "aadhaar_number": ("aadhaar", "aadhar", "aadhar_number", "uid", "national_id"),
    "aadhaar": ("aadhaar_number", "aadhar", "uid"),
    "address": ("permanent_address", "residential_address", "current_address", "street_address"),
    "pincode": ("pin_code", "postal_code", "zip", "zip_code"),
    "city": ("town", "village", "city_town"),
    "district": ("dist",),
    "state": ("province", "state_ut"),
    "country": ("nationality",),
    "nationality": ("country", "citizenship"),
    "passport_number": ("passport_no", "passport"),
    "bank_account_number": ("account_number", "account_no", "bank_account"),
    "ifsc_code": ("ifsc", "routing_code"),
    "annual_income": ("income", "yearly_income"),
    "occupation": ("profession", "employment_type"),
    "gender": ("sex",),
    "marital_status": ("marital",),
}


def validate_online_target_url(url: str) -> str:
    """
    Validate target URL against allowed schemes and SSRF restrictions.
    Blocks file://, javascript:, data:, and cloud metadata IPs (169.254.0.0/16).
    """
    cleaned = (url or "").strip()
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("Only http:// and https:// URLs are permitted for online form automation.")

    host = (parsed.hostname or "").lower()
    if not host:
        raise ValueError("Target URL must specify a valid hostname.")

    if host in ("metadata.google.internal", "metadata", "metadata.azure.internal"):
        raise ValueError("Cloud metadata hostnames are blocked.")

    env = os.getenv("ENV", "dev").lower()
    dev_mode = os.getenv("DEV_MODE", "").lower()
    default_allow_local = "false" if (env not in ("dev", "test") or dev_mode in ("false", "0", "no")) else "true"
    allow_local = os.getenv("ALLOW_LOCALHOST_ONLINE_FORMS", default_allow_local).lower() in ("1", "true", "yes")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_link_local or str(ip).startswith("169.254."):
            raise ValueError("Link-local / cloud metadata IP addresses are blocked.")
        if (ip.is_loopback or ip.is_private) and not allow_local:
            raise ValueError("Private/loopback URLs are disabled by server configuration.")
    except ValueError as exc:
        if "blocked" in str(exc).lower() or "disabled" in str(exc).lower():
            raise
        if host in ("localhost", "127.0.0.1", "::1") and not allow_local:
            raise ValueError("Localhost URLs are disabled by server configuration.")
    return cleaned


def _norm_key(raw: str) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", raw or "")
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def build_dom_field_mappings(
    discovered_fields: list[dict[str, Any]],
    profile_values: dict[str, Any],
    doc_files: Optional[list[str]] = None,
) -> list[dict[str, Any]]:
    """Map canonical user profile data onto discovered HTML form DOM controls."""
    # Expand lookup dictionary with canonical aliases
    lookup: dict[str, Any] = {}
    for k, v in profile_values.items():
        if v is None or str(v).strip() == "" or str(k).startswith("_"):
            continue
        nk = _norm_key(str(k))
        if nk:
            lookup.setdefault(nk, v)
            for syn in _FIELD_SYNONYMS.get(nk, ()):
                lookup.setdefault(syn, v)

    mappings: list[dict[str, Any]] = []
    for df in discovered_fields:
        tag = df.get("tag", "input")
        ftype = df.get("type", "text")
        if tag == "button" or ftype in ("submit", "button", "reset"):
            continue

        # Never map onto password or payment inputs
        if ftype == "password" or df.get("is_payment_field"):
            continue

        probes = [
            _norm_key(df.get("name") or ""),
            _norm_key(df.get("id") or ""),
            _norm_key(df.get("label") or ""),
        ]
        matched_val = None
        for p in probes:
            if not p:
                continue
            if p in lookup:
                matched_val = lookup[p]
                break
            for lk, lv in lookup.items():
                if len(lk) >= 3 and (lk == p or f"_{lk}_" in f"_{p}_" or f"_{p}_" in f"_{lk}_"):
                    matched_val = lv
                    break
            if matched_val is not None:
                break

        if ftype == "radio":
            val_attr = str(df.get("value_attr") or "").strip().lower()
            lbl_low = str(df.get("label") or "").strip().lower()
            if matched_val is not None:
                m_low = str(matched_val).strip().lower()
                if m_low != val_attr and m_low != lbl_low:
                    continue
        elif ftype == "file":
            file_to_attach = None
            for p_file in (doc_files or []):
                real_f = os.path.realpath(p_file)
                if storage_service.is_within_directory(real_f, storage_service.UPLOAD_DIR) and os.path.exists(real_f):
                    file_to_attach = real_f
                    break
            if not file_to_attach:
                continue
            mappings.append({
                "selector": df["selector"],
                "label": df.get("label", ""),
                "field_type": "file",
                "file_path": file_to_attach,
                "is_legal_declaration": False,
                "is_payment_field": False,
            })
            continue

        if matched_val is None:
            continue

        mappings.append({
            "selector": df["selector"],
            "label": df.get("label", ""),
            "field_type": "select" if tag == "select" else ftype,
            "value": matched_val,
            "is_legal_declaration": bool(df.get("is_legal_declaration", False)),
            "is_payment_field": bool(df.get("is_payment_field", False)),
        })

    return mappings


def run_playwright_action(
    *,
    action: str,
    url: str,
    mappings: Optional[list[dict[str, Any]]] = None,
    screenshot_path: Optional[str] = None,
    explicit_user_approval: bool = False,
    legal_declaration_approved: bool = False,
    multi_step_next_selector: Optional[str] = None,
    submit_selector: Optional[str] = None,
) -> dict[str, Any]:
    """Execute bounded headless Playwright Chromium automation safely."""
    safe_url = validate_online_target_url(url)
    if screenshot_path:
        real_shot = os.path.realpath(screenshot_path)
        if not storage_service.is_within_directory(real_shot, storage_service.OUTPUT_DIR):
            raise ValueError("Screenshot path must remain inside OUTPUT_DIR.")

    payload = {
        "action": action,
        "url": safe_url,
        "mappings": mappings or [],
        "screenshot_path": screenshot_path,
        "explicit_user_approval": bool(explicit_user_approval),
        "legal_declaration_approved": bool(legal_declaration_approved),
        "multi_step_next_selector": multi_step_next_selector,
        "submit_selector": submit_selector,
    }
    tmp_file = None
    try:
        fd, tmp_file = tempfile.mkstemp(prefix="pw_run_", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f)
        proc = subprocess.run(
            ["node", _RUNNER_JS, tmp_file],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        raw_out = (proc.stdout or "").strip()
        if not raw_out:
            return {
                "status": "error",
                "error": (proc.stderr or f"Playwright exited with code {proc.returncode}").strip(),
            }
        return json.loads(raw_out)
    finally:
        if tmp_file and os.path.exists(tmp_file):
            try:
                os.remove(tmp_file)
            except OSError:
                pass
