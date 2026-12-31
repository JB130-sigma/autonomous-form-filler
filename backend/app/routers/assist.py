"""
routers/assist.py
-----------------
Full Voice Assistance Mode — conversational, document-free form filling.
Acts like a knowledgeable human form clerk:
  1. GET  /api/v1/assist/{session_id}/questions?lang=en|hi|mr
     Returns an ordered list of human-friendly spoken questions for every
     detected/registered field on the uploaded blank form.
  2. POST /api/v1/assist/{session_id}/fill
     Takes the user's spoken/typed answers, validates & cleans them without
     fabricating any missing values, fills the uploaded PDF using the unified
     pdf_service dual-engine (AcroForm + overlay + Stage 2C geometric fallback),
     writes manifest.json, and records a redacted AuditEvent.
"""

from __future__ import annotations

import json
import os
import re
from glob import glob
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.models import Application, InferredSchema
from app.db.session import get_db
from app.engine.validators import (
    validate_aadhaar_strict,
    validate_ifsc_strict,
    validate_pan_strict,
)
from app.graph.build_graph import get_graph
from app.registry.form_registry import get_form_config
from app.routers.auth import get_current_user, verify_session_access
from app.schemas.agent_io import ManifestEntry, SchemaSource
from app.services import pdf_service, storage_service
from app.services.audit_service import record_audit_event
from app.services.translation_service import localize_field_question

router = APIRouter(dependencies=[Depends(get_current_user)])


class AssistFillRequest(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)
    lang: str = "en"


_DEFAULT_FALLBACK_FIELDS: list[str] = [
    "applicant_name",
    "father_name",
    "date_of_birth",
    "gender",
    "mobile",
    "email",
    "address",
    "pincode",
    "pan_number",
    "aadhaar_number",
]

_FIELD_HINTS: dict[str, dict[str, str]] = {
    "applicant_name": {
        "hint": "Full legal name as printed on your ID proof.",
        "example": "Rohan Kumar Verma",
        "why_asked": "Confirms your legal identity so the form matches your government records.",
        "where_to_find": "Front of your Aadhaar, PAN card, or Passport.",
    },
    "full_name": {
        "hint": "Full legal name as printed on your ID proof.",
        "example": "Rohan Kumar Verma",
        "why_asked": "Used to uniquely identify you across verification checks.",
        "where_to_find": "Front of your Aadhaar, PAN card, or Passport.",
    },
    "owner_name": {
        "hint": "Full name of the registered owner.",
        "example": "Aarav Sharma",
        "why_asked": "Official ownership title is registered under this exact name.",
        "where_to_find": "Sale invoice or ID proof of the buyer.",
    },
    "father_name": {
        "hint": "Father's full legal name.",
        "example": "Suresh Chandra Verma",
        "why_asked": "Used to distinguish applicants who share the same name.",
        "where_to_find": "PAN card, Passport, or 10th marksheet.",
    },
    "mother_name": {
        "hint": "Mother's full legal name.",
        "example": "Meena Verma",
        "why_asked": "Secondary family identifier required by many official forms.",
        "where_to_find": "Birth certificate, Passport, or school certificate.",
    },
    "spouse_name": {
        "hint": "Spouse's full name, or say skip if not applicable.",
        "example": "Priya Verma",
        "why_asked": "Needed for joint liability, nominee, or family record linkage.",
        "where_to_find": "Marriage certificate or Passport spouse page.",
    },
    "date_of_birth": {
        "hint": "Say day, month, and year (DD/MM/YYYY).",
        "example": "15/08/1990",
        "why_asked": "Determines age eligibility, loan tenure limits, and identity match.",
        "where_to_find": "Aadhaar card, PAN card, Passport, or Birth Certificate.",
    },
    "dob": {
        "hint": "Say day, month, and year (DD/MM/YYYY).",
        "example": "15/08/1990",
        "why_asked": "Determines age eligibility and verifies your identity.",
        "where_to_find": "Aadhaar card, PAN card, Passport, or Birth Certificate.",
    },
    "gender": {
        "hint": "Say Male, Female, or Third Gender.",
        "example": "Male",
        "why_asked": "Demographic field required on KYC and government applications.",
        "where_to_find": "Your government ID card.",
    },
    "marital_status": {
        "hint": "Say Single, Married, Divorced, or Widowed.",
        "example": "Married",
        "why_asked": "Helps determine whether spouse/nominee details are required.",
        "where_to_find": "Personal declaration.",
    },
    "mobile": {
        "hint": "10-digit Indian mobile number.",
        "example": "9876543210",
        "why_asked": "Used to send OTPs, status updates, and official alerts.",
        "where_to_find": "Your active SIM/phone number linked to your bank or Aadhaar.",
    },
    "phone": {
        "hint": "10-digit contact phone number.",
        "example": "9876543210",
        "why_asked": "Used for official verification calls and SMS notifications.",
        "where_to_find": "Your active phone number.",
    },
    "email": {
        "hint": "Your email address.",
        "example": "name@example.com",
        "why_asked": "Digital receipts, agreements, and sanction letters are sent here.",
        "where_to_find": "Your email app account settings.",
    },
    "address": {
        "hint": "Full residential address including house/flat number and city.",
        "example": "Flat 302, Shreeji Residency, Vadodara",
        "why_asked": "Required for physical verification and postal correspondence.",
        "where_to_find": "Back of Aadhaar card, electricity bill, or rent agreement.",
    },
    "permanent_address": {
        "hint": "Permanent residential address.",
        "example": "House No 12, Civil Lines, Jaipur",
        "why_asked": "Long-term address on record even if you currently live elsewhere.",
        "where_to_find": "Aadhaar card, Passport, or Voter ID.",
    },
    "pincode": {
        "hint": "6-digit postal PIN code.",
        "example": "390007",
        "why_asked": "Routes postal mail and maps your exact service branch/jurisdiction.",
        "where_to_find": "End of your address on Aadhaar or utility bills.",
    },
    "pan_number": {
        "hint": "10-character PAN (5 letters, 4 digits, 1 letter).",
        "example": "ABCPV1234F",
        "why_asked": "Mandatory for tax tracking, credit score checks, and high-value transactions.",
        "where_to_find": "Front of your Income Tax PAN card (bold 10-character code).",
    },
    "aadhaar_number": {
        "hint": "12-digit Aadhaar number.",
        "example": "234567890124",
        "why_asked": "Uniquely verifies identity and address under Indian KYC rules.",
        "where_to_find": "Bottom center of your Aadhaar card (3 groups of 4 digits).",
    },
    "ifsc_code": {
        "hint": "11-character bank IFSC code.",
        "example": "SBIN0001234",
        "why_asked": "Identifies your exact bank branch for electronic transfers (NEFT/RTGS/EMI).",
        "where_to_find": "Printed on the top left of your cheque leaf or first page of passbook.",
    },
    "bank_account_number": {
        "hint": "Your bank account number digits.",
        "example": "30123456789",
        "why_asked": "Used for disbursing money, refunds, or setting up automatic payments.",
        "where_to_find": "First page of your bank passbook, bank statement, or cheque leaf.",
    },
    "bank_name": {
        "hint": "Name of your bank.",
        "example": "State Bank of India",
        "why_asked": "Identifies the financial institution holding your account.",
        "where_to_find": "Top logo on your passbook, statement, or debit card.",
    },
    "branch_name": {
        "hint": "Your bank branch name.",
        "example": "Gotri Branch",
        "why_asked": "Specifies which physical branch manages your account.",
        "where_to_find": "First page of your passbook or top of your bank statement.",
    },
    "employer_name": {
        "hint": "Name of your company or employer.",
        "example": "Nexbridge Technologies Pvt. Ltd.",
        "why_asked": "Helps verify income stability and employment type.",
        "where_to_find": "Header of your monthly salary slip or offer letter.",
    },
    "occupation": {
        "hint": "Say Salaried, Self-Employed, Business, or Student.",
        "example": "Salaried",
        "why_asked": "Determines which income proof documents and risk rules apply to you.",
        "where_to_find": "Your current job/business status.",
    },
    "annual_income": {
        "hint": "Your total yearly income in rupees.",
        "example": "1140000",
        "why_asked": "Assesses repayment capacity, subsidy eligibility, or tax bracket.",
        "where_to_find": "Form 16, ITR acknowledgement, or gross monthly salary × 12.",
    },
    "gross_monthly_income": {
        "hint": "Gross monthly income in rupees (BEFORE taxes and deductions).",
        "example": "95000",
        "why_asked": "Shows your total earning before PF, tax, and other deductions.",
        "where_to_find": "'Total Earnings' / 'Gross Pay' line on your salary slip.",
    },
    "net_monthly_income": {
        "hint": "Net take-home monthly income in rupees (AFTER taxes and deductions).",
        "example": "75000",
        "why_asked": "Shows the actual cash that enters your bank account to pay monthly EMIs.",
        "where_to_find": "'Net Pay' / 'Take Home' at the bottom of your salary slip.",
    },
    "requested_loan_amount": {
        "hint": "Total loan amount you are requesting in rupees.",
        "example": "4650000",
        "why_asked": "Sets the principal amount the lender will underwrite.",
        "where_to_find": "Your planned purchase cost minus your down payment (margin money).",
    },
    "repayment_mode": {
        "hint": "Say NACH or Standing Instruction.",
        "example": "NACH",
        "why_asked": "Tells the bank how to collect your monthly EMI automatically.",
        "where_to_find": "Choose NACH if paying from another bank, or Standing Instruction if same bank.",
    },
    "residential_status": {
        "hint": "Say Resident Indian or Non-Resident Indian.",
        "example": "Resident Indian",
        "why_asked": "Tax and banking regulations differ significantly for NRIs vs residents.",
        "where_to_find": "Resident if you stayed in India 182+ days in the previous financial year.",
    },
}

_TERMINOLOGY_GLOSSARY: dict[str, dict[str, str]] = {
    "pan": {
        "en": "PAN (Permanent Account Number): A unique 10-character code (5 letters, 4 digits, 1 letter) issued by the Income Tax Department to track financial transactions and taxes.",
        "hi": "PAN (स्थायी खाता संख्या): आयकर विभाग द्वारा जारी 10 अक्षरों/अंकों का कोड जो वित्तीय लेनदेन और टैक्स को ट्रैक करता है।",
        "mr": "PAN (कायम खाते क्रमांक): आयकर विभागाने दिलेला 10 अंकी/अक्षरी क्रमांक जो आर्थिक व्यवहार आणि कर नोंदणीसाठी वापरतात.",
    },
    "aadhaar": {
        "en": "Aadhaar (UID): A 12-digit unique identity number issued by UIDAI that acts as both proof of identity and proof of address in India.",
        "hi": "आधार (UID): UIDAI द्वारा जारी 12 अंकों की विशिष्ट पहचान संख्या, जो पहचान और पते दोनों के प्रमाण के रूप में मान्य है।",
        "mr": "आधार (UID): UIDAI ने दिलेला 12 अंकी ओळख क्रमांक, जो ओळख आणि पत्त्याचा पुरावा म्हणून वापरला जातो.",
    },
    "ifsc": {
        "en": "IFSC (Indian Financial System Code): An 11-character code (4 bank letters + 0 + 6 branch characters) that identifies your exact bank branch for online transfers.",
        "hi": "IFSC कोड: 11 अक्षरों/अंकों का कोड (4 बैंक अक्षर + 0 + 6 शाखा कोड) जो ऑनलाइन पैसे भेजने के लिए आपकी बैंक शाखा पहचानता है।",
        "mr": "IFSC कोड: ऑनलाइन व्यवहारासाठी बँक शाखा ओळखणारा 11 अक्षरी/अंकी कोड (4 बँक अक्षरे + 0 + 6 शाखा कोड).",
    },
    "nach": {
        "en": "NACH (National Automated Clearing House): An automatic bank mandate that lets a lender deduct your monthly EMI from an account held at ANY bank.",
        "hi": "NACH: एक स्वचालित बैंकिंग अनुमति जिससे किसी भी बैंक खाते से हर महीने आपकी EMI अपने आप कट सकती है।",
        "mr": "NACH: कोणत्याही बँक खात्यातून दरमहा तुमचा EMI आपोआप कापण्यासाठी दिलेली स्वयंचलित परवानगी.",
    },
    "standing instruction": {
        "en": "Standing Instruction (SI): An instruction to automatically transfer your monthly EMI from an account held in the SAME bank.",
        "hi": "स्टैंडिंग इंस्ट्रक्शन (SI): उसी बैंक में स्थित आपके खाते से हर महीने अपने आप EMI काटने का निर्देश।",
        "mr": "स्टँडिंग इन्स्ट्रक्शन (SI): त्याच बँकेतील तुमच्या खात्यातून दरमहा EMI आपोआप कापण्याची सूचना.",
    },
    "gross": {
        "en": "Gross Income: Your total salary/earnings BEFORE subtracting tax, PF, or other deductions.",
        "hi": "ग्रॉस आय (कुल आय): टैक्स, PF या अन्य कटौतियों से पहले की आपकी कुल कमाई।",
        "mr": "एकूण उत्पन्न (Gross Income): कर, PF किंवा इतर कपातीपूर्वीचे तुमचे संपूर्ण उत्पन्न.",
    },
    "net": {
        "en": "Net Income (Take-Home): The actual money you receive in your bank account AFTER subtracting tax, PF, and deductions.",
        "hi": "नेट आय (हाथ में आने वाली आय): टैक्स और कटौतियां घटाने के बाद बैंक खाते में वास्तव में आने वाली राशि।",
        "mr": "निव्वळ उत्पन्न (Net Income): कर व कपातीनंतर बँक खात्यात प्रत्यक्षात येणारी रक्कम.",
    },
    "resident indian": {
        "en": "Resident Indian (RI): A person living in India for 182 days or more in the previous financial year.",
        "hi": "निवासी भारतीय (RI): वह व्यक्ति जो पिछले वित्तीय वर्ष में 182 दिन या उससे अधिक भारत में रहा हो।",
        "mr": "निवासी भारतीय (RI): मागील आर्थिक वर्षात 182 दिवस किंवा त्याहून अधिक काळ भारतात राहिलेली व्यक्ती.",
    },
    "nri": {
        "en": "NRI (Non-Resident Indian): An Indian citizen residing outside India for employment, business, or long-term stay.",
        "hi": "NRI (अनिवासी भारतीय): ऐसा भारतीय नागरिक जो नौकरी या व्यवसाय के कारण भारत के बाहर रहता है।",
        "mr": "NRI (अनिवासी भारतीय): नोकरी किंवा व्यवसायासाठी भारताबाहेर राहणारा भारतीय नागरिक.",
    },
    "kyc": {
        "en": "KYC (Know Your Customer): Mandatory identity and address verification required by banks and regulators to prevent fraud.",
        "hi": "KYC (अपने ग्राहक को जानें): धोखाधड़ी रोकने के लिए बैंकों द्वारा की जाने वाली अनिवार्य पहचान और पते की जांच।",
        "mr": "KYC: फसवणूक टाळण्यासाठी बँकांकडून केली जाणारी ओळख व पत्त्याची अनिवार्य पडताळणी.",
    },
    "collateral": {
        "en": "Collateral: An asset (like a house, land, or fixed deposit) pledged as security against a loan.",
        "hi": "कोलैटरल (गिरवी संपत्ति): लोन की सुरक्षा के लिए बैंक के पास रखी जाने वाली संपत्ति (जैसे घर, जमीन या FD)।",
        "mr": "कोलॅटरल (तारण): कर्जाच्या सुरक्षिततेसाठी बँकेकडे गहाण ठेवलेली मालमत्ता (घर, जमीन किंवा FD).",
    },
    "tenure": {
        "en": "Tenure: The total time period (in months or years) over which you agree to repay a loan.",
        "hi": "टेन्योर (अवधि): लोन चुकाने की कुल समय-सीमा (महीनों या वर्षों में)।",
        "mr": "कालावधी (Tenure): कर्ज परतफेडीचा एकूण कालावधी (महिने किंवा वर्षांमध्ये).",
    },
    "nominee": {
        "en": "Nominee: The trusted person you authorize to receive funds/benefits in case something happens to the account holder.",
        "hi": "नॉमिनी (नामित व्यक्ति): वह व्यक्ति जिसे खाताधारक की अनुपस्थिति में खाते/पॉलिसी की राशि प्राप्त करने का अधिकार दिया जाता है।",
        "mr": "नॉमिनी (वारस/नामनिर्देशित): खातेदाराच्या पश्चात खात्यातील रक्कम स्वीकारण्यासाठी नेमलेली व्यक्ती.",
    },
    "micr": {
        "en": "MICR: A 9-digit numeric code printed at the bottom of a cheque leaf used to process cheques electronically.",
        "hi": "MICR कोड: चेक के नीचे छपा 9 अंकों का कोड जो चेक क्लियरिंग में काम आता है।",
        "mr": "MICR कोड: चेकच्या तळाशी छापलेला 9 अंकी क्रमांक जो चेक प्रक्रिया करण्यासाठी वापरतात.",
    },
    "pincode": {
        "en": "PIN Code (Postal Index Number): A 6-digit Indian postal code that identifies your exact post office area.",
        "hi": "पिन कोड: 6 अंकों का भारतीय डाक कोड जो आपके क्षेत्र के डाकघर को पहचानता है।",
        "mr": "पिन कोड: तुमच्या भागातील पोस्ट ऑफिस ओळखणारा 6 अंकी टपाल क्रमांक.",
    },
    "chassis": {
        "en": "Chassis Number (VIN): A unique 17-character serial number stamped on a vehicle's metal frame that identifies it permanently.",
        "hi": "चेसिस नंबर (VIN): वाहन के फ्रेम पर अंकित 17 अक्षरों/अंकों की विशिष्ट संख्या जो वाहन की स्थायी पहचान होती है।",
        "mr": "चेसिस क्रमांक (VIN): वाहनाच्या फ्रेमवर कोरलेला 17 अंकी/अक्षरी विशिष्ट ओळख क्रमांक.",
    },
    "gstin": {
        "en": "GSTIN: A 15-character Goods and Services Tax identification number assigned to registered businesses in India.",
        "hi": "GSTIN: भारत में पंजीकृत व्यवसायों को दिया गया 15 अक्षरों/अंकों का GST पहचान नंबर।",
        "mr": "GSTIN: भारतातील नोंदणीकृत व्यवसायांना दिलेला 15 अंकी/अक्षरी GST क्रमांक.",
    },
    "margin money": {
        "en": "Margin Money (Down Payment): The portion of a property or asset cost that you pay upfront from your own savings.",
        "hi": "मार्जिन मनी (डाउन पेमेंट): संपत्ति की कुल कीमत का वह हिस्सा जो आप अपनी बचत से खुद चुकाते हैं।",
        "mr": "मार्जिन मनी (डाऊन पेमेंट): मालमत्तेच्या एकूण किमतीपैकी तुम्ही स्वतःच्या बचतीतून भरणारी रक्कम.",
    },
}


def _lookup_terms_for_field(field_name: str, question_text: str, lang: str) -> list[dict[str, str]]:
    lang_code = (lang or "en").lower().split("-")[0]
    if lang_code not in ("en", "hi", "mr"):
        lang_code = "en"
    hay = f"{field_name.replace('_', ' ')} {question_text}".lower()
    matched: list[dict[str, str]] = []
    seen: set[str] = set()
    for term_key, localized in _TERMINOLOGY_GLOSSARY.items():
        if term_key in seen:
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(term_key)}(?![a-z0-9])", hay):
            seen.add(term_key)
            matched.append({
                "term": term_key.upper() if len(term_key) <= 5 else term_key.title(),
                "meaning": localized.get(lang_code) or localized["en"],
            })
    return matched


def _slugify_label(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", (raw or "").strip().lower()).strip("_")
    return cleaned[:48]


def _normalize_spoken_answer(field_name: str, raw_val: Any) -> str:
    """Conservatively clean spoken transcript punctuation/spacing without fabricating data."""
    if raw_val is None:
        return ""
    s = str(raw_val).strip().rstrip(".,;")
    if not s or s.lower() in ("skip", "none", "n/a", "na", "not applicable", "pass"):
        return ""

    f_low = field_name.lower()
    if f_low in ("email", "email_id", "email_address"):
        s = s.lower().replace(" at ", "@").replace(" dot ", ".").replace(" ", "")
    elif re.search(r"(?:^|_)pan(?:_no|_number|_card|$)", f_low):
        s = re.sub(r"\s+", "", s).upper()
    elif re.search(r"(?:^|_)(?:aadhaar|aadhar)(?:_no|_number|$)", f_low):
        s = re.sub(r"\D+", "", s)
    elif re.search(r"(?:^|_)ifsc(?:_code|$)", f_low):
        s = re.sub(r"\s+", "", s).upper()
    elif f_low in ("mobile", "phone", "mobile_number", "phone_number", "pincode", "pin_code"):
        digits = re.sub(r"\D+", "", s)
        if digits:
            s = digits
    return s


def _resolve_target_form_path(session_id: str, app_record: Application | None) -> str | None:
    if app_record and app_record.target_form_path and os.path.exists(app_record.target_form_path):
        return app_record.target_form_path
    upload_dir = storage_service.get_session_upload_dir(session_id)
    form_files = glob(os.path.join(upload_dir, "form_*")) or glob(os.path.join(upload_dir, "*.pdf"))
    return form_files[0] if form_files else None


def _discover_form_fields(session_id: str, app_record: Application | None, target_pdf: str | None) -> tuple[list[str], str]:
    """Collect ordered real form fields from registry, inferred state, or PDF geometry."""
    fields: list[str] = []
    source = "registry"

    # 1. Registry schema
    if app_record and app_record.form_type:
        cfg = get_form_config(app_record.form_type)
        if cfg and cfg.get("key_fields"):
            fields = [str(f).strip() for f in cfg["key_fields"] if str(f).strip()]
            source = "registry"

    # 2. LangGraph checkpoint schema if already inferred
    if not fields:
        try:
            graph = get_graph()
            snap = graph.get_state({"configurable": {"thread_id": session_id}})
            if snap and snap.values:
                f_schema = snap.values.get("form_schema") or {}
                k_fields = f_schema.get("key_fields") or []
                if k_fields:
                    fields = [str(f).strip() for f in k_fields if str(f).strip()]
                    source = str(snap.values.get("schema_source") or "inferred")
        except Exception:
            pass

    # 3. Live geometric field detection for completely unseen custom forms
    if not fields and target_pdf and os.path.exists(target_pdf):
        try:
            from app.engine.field_detector import detect_form_schema

            detected = detect_form_schema(target_pdf)
            seen: set[str] = set()
            for df in detected.fields:
                if df.is_protected or df.field_type == "protected":
                    continue
                label = (df.label_text or "").strip()
                if not label or len(label) < 2:
                    continue
                slug = _slugify_label(label)
                if slug and slug not in seen and len(slug) >= 2:
                    seen.add(slug)
                    fields.append(slug)
            if fields:
                source = "inferred"
        except Exception:
            pass

    # 4. Safe universal fallback
    if not fields:
        fields = list(_DEFAULT_FALLBACK_FIELDS)
        source = "unknown"

    # Deduplicate while preserving order, cap at 35 questions for a practical voice session
    deduped: list[str] = []
    seen_all: set[str] = set()
    for f in fields:
        if f not in seen_all:
            seen_all.add(f)
            deduped.append(f)
    return deduped[:35], source


def _build_spoken_question(field_name: str, lang: str) -> str:
    lang_code = (lang or "en").lower().split("-")[0]
    readable = field_name.replace("_", " ").strip()
    if lang_code == "en":
        custom_prompts = {
            "applicant_name": "What is your full legal name?",
            "full_name": "What is your full legal name?",
            "father_name": "What is your father's full name?",
            "mother_name": "What is your mother's full name?",
            "spouse_name": "What is your spouse's name? Say skip if not applicable.",
            "date_of_birth": "What is your date of birth? Please say day, month, and year.",
            "dob": "What is your date of birth? Please say day, month, and year.",
            "gender": "What is your gender? You can say Male, Female, or Third Gender.",
            "marital_status": "What is your marital status? Single, Married, Divorced, or Widowed.",
            "mobile": "What is your 10-digit mobile number?",
            "phone": "What is your phone number?",
            "email": "What is your email address?",
            "address": "What is your full residential address?",
            "permanent_address": "What is your permanent address?",
            "pincode": "What is your 6-digit area PIN code?",
            "pan_number": "Please tell me your 10-character PAN number.",
            "aadhaar_number": "Please tell me your 12-digit Aadhaar number.",
            "ifsc_code": "What is your bank branch's 11-character IFSC code?",
            "bank_account_number": "What is your bank account number?",
            "bank_name": "Which bank do you hold your account with?",
            "branch_name": "What is your bank branch name?",
            "employer_name": "Who is your employer or company name?",
            "occupation": "What is your occupation? Salaried, Self-Employed, Business, or Student.",
            "annual_income": "What is your total annual income in rupees?",
            "gross_monthly_income": "What is your gross monthly income in rupees?",
            "net_monthly_income": "What is your net monthly take-home income in rupees?",
            "requested_loan_amount": "How much loan amount are you requesting?",
            "repayment_mode": "Which repayment mode do you prefer: NACH or Standing Instruction?",
            "residential_status": "Are you a Resident Indian or a Non-Resident Indian?",
        }
        if field_name in custom_prompts:
            return custom_prompts[field_name]
        return f"Please tell me your {readable}."
    return localize_field_question(field_name, lang=lang_code)


@router.get("/{session_id}/questions")
def get_assistance_questions(
    session_id: str,
    lang: str = Query("en"),
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Return ordered spoken/interactive questions for every field on the uploaded blank form."""
    storage_service.validate_session_id(session_id)
    app_record = verify_session_access(db, session_id, current_user)
    target_pdf = _resolve_target_form_path(session_id, app_record)
    if not target_pdf:
        raise HTTPException(status_code=404, detail="No blank form found for this session. Upload a form first.")

    fields, source = _discover_form_fields(session_id, app_record, target_pdf)
    questions = []
    for idx, f_name in enumerate(fields):
        meta = _FIELD_HINTS.get(f_name, {})
        q_text = _build_spoken_question(f_name, lang)
        terms = _lookup_terms_for_field(f_name, q_text, lang)
        questions.append({
            "index": idx,
            "field_name": f_name,
            "label": f_name.replace("_", " ").title(),
            "question": q_text,
            "hint": meta.get("hint", "Speak clearly or type the value as it should appear on the form."),
            "example": meta.get("example", ""),
            "why_asked": meta.get("why_asked", "Used to accurately complete this section of your official form."),
            "where_to_find": meta.get("where_to_find", "Check your supporting ID, bank, or application records."),
            "terms": terms,
        })

    return {
        "session_id": session_id,
        "form_type": app_record.form_type if app_record else None,
        "schema_source": source,
        "language": lang,
        "total_questions": len(questions),
        "questions": questions,
    }


@router.get("/explain")
def explain_form_term(
    term: str = Query(..., min_length=1, max_length=80),
    lang: str = Query("en"),
):
    """Explain any form-filling terminology in plain English, Hindi, or Marathi."""
    q = term.strip().lower()
    lang_code = (lang or "en").lower().split("-")[0]
    if lang_code not in ("en", "hi", "mr"):
        lang_code = "en"

    matches = []
    for k, localized in _TERMINOLOGY_GLOSSARY.items():
        if q in k or k in q:
            matches.append({
                "term": k.upper() if len(k) <= 5 else k.title(),
                "meaning": localized.get(lang_code) or localized["en"],
            })

    if not matches:
        # Fallback to engine glossary if available
        try:
            from app.engine.guidance import TERM_GLOSSARY
            for k, desc in TERM_GLOSSARY.items():
                if q in k.lower() or k.lower() in q:
                    matches.append({"term": k, "meaning": str(desc)})
        except Exception:
            pass

    return {
        "query": term,
        "language": lang_code,
        "found": len(matches) > 0,
        "explanations": matches or [{
            "term": term,
            "meaning": f"No exact glossary entry found for '{term}'. Enter the exact value as printed on your official document, or skip if not applicable.",
        }],
    }


@router.post("/{session_id}/fill")
def fill_from_voice_answers(
    session_id: str,
    req: AssistFillRequest,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Clean spoken/typed answers, validate sensitive IDs, and generate the filled PDF."""
    storage_service.validate_session_id(session_id)
    app_record = verify_session_access(db, session_id, current_user)
    target_pdf = _resolve_target_form_path(session_id, app_record)
    if not target_pdf or not os.path.exists(target_pdf):
        raise HTTPException(status_code=404, detail="No blank form found for this session.")

    cleaned: dict[str, str] = {}
    warnings: list[dict[str, str]] = []
    for k, raw_v in (req.answers or {}).items():
        val = _normalize_spoken_answer(k, raw_v)
        if not val:
            continue
        k_low = k.lower()
        if re.search(r"(?:^|_)pan(?:_no|_number|_card|$)", k_low):
            hard, _, msg = validate_pan_strict(val)
            if hard:
                warnings.append({"field_name": k, "reason": msg or "Invalid PAN format"})
        elif re.search(r"(?:^|_)(?:aadhaar|aadhar)(?:_no|_number|$)", k_low):
            hard, _, msg = validate_aadhaar_strict(val)
            if hard:
                warnings.append({"field_name": k, "reason": msg or "Invalid Aadhaar format"})
        elif re.search(r"(?:^|_)ifsc(?:_code|$)", k_low):
            hard, _, msg = validate_ifsc_strict(val)
            if hard:
                warnings.append({"field_name": k, "reason": msg or "Invalid IFSC format"})
        cleaned[k] = val

    if not cleaned:
        raise HTTPException(status_code=400, detail="Please provide at least one answer before generating the PDF.")

    out_pdf = storage_service.get_output_path(session_id, "filled_application.pdf")
    _, method_used = pdf_service.generate_filled_pdf(target_pdf, cleaned, out_pdf)

    source_enum = SchemaSource.registry
    if app_record and app_record.schema_source in SchemaSource.__members__:
        source_enum = SchemaSource(app_record.schema_source)

    manifest = [
        ManifestEntry(
            field_name=k,
            value=v,
            source_doc="voice_assistance",
            confidence=0.95 if not any(w["field_name"] == k for w in warnings) else 0.55,
            schema_source=source_enum,
            page_number=0,
            needs_review=any(w["field_name"] == k for w in warnings),
        ).model_dump()
        for k, v in cleaned.items()
    ]

    manifest_path = storage_service.get_output_path(session_id, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, indent=2)

    if app_record:
        app_record.output_pdf_path = out_pdf
        app_record.manifest_json = json.dumps(manifest)
        app_record.status = "review_required" if warnings else "completed"
        app_record.route_history = ["voice_assistance_agent", "map_agent"]
        db.commit()

    # Keep LangGraph checkpoint aligned if a thread already exists
    try:
        graph = get_graph()
        config = {"configurable": {"thread_id": session_id}}
        snap = graph.get_state(config)
        if snap and snap.values:
            cum = dict(snap.values.get("cumulative_fields") or {})
            cum.update(cleaned)
            graph.update_state(config, {"cumulative_fields": cum, "mapped_fields": cleaned, "manifest": manifest})
    except Exception:
        pass

    record_audit_event(
        db,
        application_id=session_id,
        owner_username=current_user.get("username"),
        agent_name="voice_assistance_agent",
        model_identifier="web_speech+pdf_dual_engine",
        execution_status="review_required" if warnings else "success",
        confidence_score=0.95 if not warnings else 0.70,
        metadata={"answered_fields": len(cleaned), "warnings_count": len(warnings), "method": method_used},
    )

    return {
        "session_id": session_id,
        "filled_count": len(cleaned),
        "method_used": method_used,
        "warnings": warnings,
        "output_pdf_url": f"/api/v1/process/download/{session_id}",
        "manifest_url": f"/api/v1/process/manifest/{session_id}",
        "manifest": manifest,
        "extracted_fields": cleaned,
        "route_history": ["voice_assistance_agent", "map_agent"],
    }
