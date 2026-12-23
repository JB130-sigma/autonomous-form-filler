"""
agents/doc_classify_agent.py
-----------------------------
Detects the type of a supplied supporting document (Aadhaar, PAN, Hospital Bill, etc.)
by inspecting its page-by-page OCR text.

AGENT_RULES compliance:
  - Rule 1: Offline-first keyword and pattern classification.
  - Rule 4: One responsibility: document type detection only.
"""

from __future__ import annotations

import re
from app.graph.state import AgentState
from app.schemas.agent_io import KNOWN_DOC_TYPES


def doc_classify_agent(state: AgentState) -> dict:
    """
    Labels the current document's type using its OCR text.
    """
    route_history = list(state.get("route_history", []))
    route_history.append("doc_classify_agent")

    supplied_docs     = list(state.get("supplied_docs", []))
    current_doc_index = state.get("current_doc_index", 0)
    cumulative_fields = state.get("cumulative_fields", {})

    if not supplied_docs or current_doc_index >= len(supplied_docs):
        return {
            "error": "doc_classify_agent: no document to classify",
            "route_history": route_history,
        }

    # Aggregate OCR text across all processed pages for this document
    doc_text_parts = []
    prefix = f"_ocr_{current_doc_index}_page_"
    for key, val in cumulative_fields.items():
        if key.startswith(prefix):
            if isinstance(val, dict):
                doc_text_parts.append(val.get("raw_text", ""))
            elif hasattr(val, "raw_text"):
                doc_text_parts.append(val.raw_text)

    combined_text = "\n".join(doc_text_parts).lower()
    current_doc = supplied_docs[current_doc_index]
    doc_path = current_doc.get("path", "") if isinstance(current_doc, dict) else current_doc.path

    # Keyword and pattern based classification
    detected_type = "supporting_document"

    if any(k in combined_text for k in ["आधार", "aadhaar", "uidai", "unique identification"]):
        detected_type = "aadhaar"
    elif any(k in combined_text for k in ["permanent account number", "income tax department", "pan card"]) or re.search(r"\b[a-z]{5}[0-9]{4}[a-z]\b", combined_text):
        detected_type = "pan"
    elif any(k in combined_text for k in ["salary slip", "pay slip", "earnings", "basic salary", "gross monthly income", "net monthly income"]):
        detected_type = "salary_slip"
    elif any(k in combined_text for k in ["agreement to sell", "sale deed", "property address", "agreed property value", "rera approved", "built-up area"]):
        detected_type = "property_doc"
    elif any(k in combined_text for k in ["passbook", "bank account", "ifsc code", "account opening", "bank statement", "opening balance", "closing balance"]):
        detected_type = "bank_statement"
    elif any(k in combined_text for k in ["discharge summary", "discharge slip", "laparoscopic", "ipd no"]):
        detected_type = "discharge_summary"
    elif any(k in combined_text for k in ["hospital bill", "hospital invoice", "amount claimed"]):
        detected_type = "hospital_bill"
    elif any(k in combined_text for k in ["electricity bill", "consumer number", "discom", "muft bijli"]):
        detected_type = "electricity_bill"
    elif any(k in combined_text for k in ["sales certificate", "form 21", "dealer invoice", "chassis", "engine no", "sale amount", "motor vehicle", "sale certificate"]):
        detected_type = "vehicle_doc"
    elif any(k in combined_text for k in ["insurance policy", "certificate of insurance", "policy schedule", "policy no", "two wheeler insurance", "motor insurance"]):
        detected_type = "policy_doc"
    elif any(k in combined_text for k in ["driving licence", "driving license"]):
        detected_type = "driving_license"
    elif any(k in combined_text for k in ["passport", "republic of india passport"]):
        detected_type = "passport"
    elif any(k in combined_text for k in ["election commission of india", "voter id", "voter card", "epic no"]):
        detected_type = "voter_id"
    elif any(k in combined_text for k in ["birth certificate", "date of birth certificate", "form 5", "vital statistics"]):
        detected_type = "dob_doc"
    elif any(k in combined_text for k in ["marksheet", "statement of marks", "secondary school certificate", "degree certificate", "higher secondary"]):
        detected_type = "academic_transcripts"
    elif any(k in combined_text for k in ["udyam registration", "ministry of msme", "msme registration"]):
        detected_type = "udyam_registration"
    elif any(k in combined_text for k in ["project report", "detailed project report", "dpr", "techno-economic"]):
        detected_type = "project_report"
    else:
        # Fall back to filename hints if OCR text is ambiguous
        path_lower = doc_path.lower()
        if "aadhaar" in path_lower or "aadhar" in path_lower:
            detected_type = "aadhaar"
        elif "pan" in path_lower:
            detected_type = "pan"
        elif "salary" in path_lower or "payslip" in path_lower:
            detected_type = "salary_slip"
        elif "property" in path_lower or "agreement" in path_lower or "sale_deed" in path_lower:
            detected_type = "property_doc"
        elif "bank" in path_lower or "statement" in path_lower:
            detected_type = "bank_statement"
        elif "vehicle" in path_lower or "invoice" in path_lower or "form_21" in path_lower or "form21" in path_lower:
            detected_type = "vehicle_doc"
        elif "insurance" in path_lower or "policy" in path_lower:
            detected_type = "policy_doc"
        elif "passport" in path_lower:
            detected_type = "passport"
        elif "voter" in path_lower:
            detected_type = "voter_id"
        elif "birth" in path_lower or "dob" in path_lower:
            detected_type = "dob_doc"
        elif "marksheet" in path_lower or "transcript" in path_lower:
            detected_type = "academic_transcripts"
        elif "udyam" in path_lower:
            detected_type = "udyam_registration"
        elif "project" in path_lower or "dpr" in path_lower:
            detected_type = "project_report"

    updated_docs = []
    for i, doc in enumerate(supplied_docs):
        d = dict(doc) if isinstance(doc, dict) else doc.model_dump()
        if i == current_doc_index:
            d["doc_type"] = detected_type
            d["doc_type_known"] = detected_type.lower() in KNOWN_DOC_TYPES
        updated_docs.append(d)

    return {
        "supplied_docs": updated_docs,
        "route_history": route_history,
        "error":         None,
    }
