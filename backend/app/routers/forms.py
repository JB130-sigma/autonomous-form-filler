"""
routers/forms.py
----------------
Public read-only catalog of all 56 registered offline form schemas
with their canonical keys, domains, tiers, and official government/portal URLs.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.registry.form_registry import REGISTRY

router = APIRouter()

# Official form URLs mapped to each registered form key.
# Tuple format: (url, url_type, download_note)
#   - "pdf"           : Direct downloadable PDF form
#   - "download_page" : Specific official forms-download page (where portals rotate/gate PDFs)
#   - "online_only"   : Official e-filing portal (no standalone blank paper PDF issued)
OFFICIAL_FORM_LINKS: dict[str, tuple[str, str, str]] = {
    "AADHAAR_ENROLMENT_UPDATE": (
        "https://cdn.s3waas.gov.in/s3ffeabd223de0d4eacb9a3e6e53e5448d/uploads/2026/02/17700302636328.pdf",
        "pdf",
        "Direct PDF",
    ),
    "CKYC": (
        "https://www.ckycindia.in/downloads.html",
        "download_page",
        "Official Download Page",
    ),
    "BANK_ACCOUNT_OPENING": (
        "https://sbi.co.in/web/personal-banking/home/registration-forms",
        "download_page",
        "Official Download Page",
    ),
    "PASSPORT_APPLICATION": (
        "https://www.passportindia.gov.in/psp/PrintForm",
        "download_page",
        "Official Download Page",
    ),
    "PAN_CARD_CORRECTION": (
        "https://tinpan.proteantech.in/downloads/pan/download/Request-for-New-PAN-Card-or-and-Changes-or-Correction-in-PAN-Data-Form.pdf",
        "pdf",
        "Direct PDF",
    ),
    "PERSONAL_LOAN_APPLICATION": (
        "https://sbi.co.in/web/personal-banking/home/registration-forms",
        "download_page",
        "Official Download Page",
    ),
    "COLLEGE_ADMISSION_APPLICATION": (
        "https://cuet.nta.nic.in/",
        "online_only",
        "Online Portal Only",
    ),
    "HOME_LOAN_APPLICATION": (
        "https://cdn.s3waas.gov.in/s38eefcfdf5990e441f0fb6f3fad709e21/uploads/2018/04/2018040957.pdf",
        "pdf",
        "Direct PDF",
    ),
    "HEALTH_INSURANCE_CLAIM": (
        "https://www.irdai.gov.in/",
        "download_page",
        "Insurer / TPA Download",
    ),
    "PMEGP_LOAN_APPLICATION": (
        "https://www.kviconline.gov.in/pmegpeportal/pmegphome/index.jsp",
        "online_only",
        "Online Portal Only",
    ),
    "MUDRA_LOAN_APPLICATION": (
        "https://www.slbcbihar.com/documents/Common%20loan%20Application%20form%20Under%20Pradhan%20Mantri%20MUDRA%20Yojana.docx",
        "download_page",
        "Official Application Form",
    ),
    "MSME_TERM_LOAN": (
        "https://udyamregistration.gov.in/",
        "online_only",
        "Online Portal Only",
    ),
    "EDUCATION_LOAN_APPLICATION": (
        "https://www.vidyalakshmi.co.in/Students/index",
        "online_only",
        "Online Portal Only",
    ),
    "LIFE_INSURANCE_PROPOSAL": (
        "https://licindia.in/web/guest/forms",
        "download_page",
        "Official Download Page",
    ),
    "MOTOR_INSURANCE_CLAIM": (
        "https://www.irdai.gov.in/",
        "download_page",
        "Insurer Download",
    ),
    "ESIC_MEDICAL_BENEFIT_CLAIM": (
        "https://portal.esic.gov.in/EmployeePortal/IPDocuments/CLAIM%20FORM%20FOR%20DEPENDANTS%20BENEFIT.pdf",
        "pdf",
        "Direct PDF",
    ),
    "RTO_FORM_20": (
        "https://parivahan.gov.in/sites/default/files/DownloadForm/cmvr/FORM-20.pdf",
        "pdf",
        "Direct PDF",
    ),
    "PROPERTY_REGISTRATION_DEED": (
        "https://igrmaharashtra.gov.in/",
        "download_page",
        "State Registrar Portal",
    ),
    "SALE_AGREEMENT_REGISTRATION": (
        "https://igrmaharashtra.gov.in/",
        "download_page",
        "State Registrar Portal",
    ),
    "COURT_AFFIDAVIT_PETITION": (
        "https://services.ecourts.gov.in/",
        "online_only",
        "Online Portal Only",
    ),
    "BUILDING_PLAN_APPROVAL": (
        "https://www.mohua.gov.in/",
        "download_page",
        "Municipal Portal",
    ),
    "FACTORY_LICENCE_APPLICATION": (
        "https://labour.gov.in/forms-and-downloads",
        "download_page",
        "Official Download Page",
    ),
    "EPF_COMPOSITE_CLAIM": (
        "https://www.epfindia.gov.in/site_en/Downloads.php",
        "download_page",
        "Official Download Page",
    ),
    "POLLUTION_CONTROL_CONSENT": (
        "https://cpcb.nic.in/",
        "download_page",
        "State PCB Portal",
    ),
    "FORM_26QB": (
        "https://www.tin-nsdl.com/services/oltas/tds-on-property.html",
        "online_only",
        "Online Portal Only",
    ),
    "FORM_15G_15H": (
        "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-forms",
        "download_page",
        "Official Download Page",
    ),
    "NREGA_JOB_CARD_APPLICATION": (
        "https://meghalaya.gov.in/sites/default/files/forms/Application_for_registration_under_MGNREGS.pdf",
        "pdf",
        "Direct PDF",
    ),
    "PM_KISAN": (
        "https://pmkisan.gov.in/",
        "online_only",
        "Online Portal Only",
    ),
    "EMPLOYEE_PENSION_EPS_10C": (
        "https://www.epfindia.gov.in/site_en/Downloads.php",
        "download_page",
        "Official Download Page",
    ),
    "VEHICLE_TRANSFER": (
        "https://transport.delhi.gov.in/sites/default/files/generic_multiple_files/form-30.pdf",
        "pdf",
        "Direct PDF (Form 30)",
    ),
    "SCHOLARSHIP_APPLICATION": (
        "https://scholarships.gov.in/",
        "online_only",
        "Online Portal Only",
    ),
    "DOMICILE_CERTIFICATE": (
        "https://imphalwest.nic.in/document/domicile-certificate-application-form/",
        "download_page",
        "Official Download Page",
    ),
    "ITR_FORM_1": (
        "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-forms",
        "download_page",
        "Official Download Page",
    ),
    "ITR_FORM_4": (
        "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-forms",
        "download_page",
        "Official Download Page",
    ),
    "ITR_FORM_5": (
        "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-forms",
        "download_page",
        "Official Download Page",
    ),
    "ITR_FORM_3": (
        "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-forms",
        "download_page",
        "Official Download Page",
    ),
    "FORM_SPICE_PLUS_INC32": (
        "https://www.mca.gov.in/content/mca/global/en/mca/e-filing/incorporation-change-services/spice.html",
        "online_only",
        "Online Portal Only",
    ),
    "UPSC_DAF_2": (
        "https://upsconline.nic.in/",
        "online_only",
        "Online Portal Only",
    ),
    "FORM_AOC_4": (
        "https://www.mca.gov.in/content/mca/global/en/mca/e-filing/annual-filing-services/aoc-4.html",
        "online_only",
        "Online Portal Only",
    ),
    "FORM_3CD": (
        "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-forms",
        "download_page",
        "Official Download Page",
    ),
    "ITR_FORM_7": (
        "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-forms",
        "download_page",
        "Official Download Page",
    ),
    "FORM_MGT_7": (
        "https://www.mca.gov.in/content/mca/global/en/mca/e-filing/annual-filing-services/mgt-7.html",
        "online_only",
        "Online Portal Only",
    ),
    "FORM_FCGPR": (
        "https://firms.rbi.org.in/",
        "online_only",
        "Online Portal Only",
    ),
    "ENVIRONMENTAL_CLEARANCE_FORM_1_2": (
        "https://parivesh.nic.in/",
        "online_only",
        "Online Portal Only",
    ),
    "OCI_REGISTRATION": (
        "https://ociservices.gov.in/",
        "online_only",
        "Online Portal Only",
    ),
    "GSTR_9": (
        "https://www.gst.gov.in/",
        "online_only",
        "Online Portal Only",
    ),
    "FSSAI_CENTRAL_LICENSE": (
        "https://foscos.fssai.gov.in/",
        "online_only",
        "Online Portal Only",
    ),
    "VISA_APPLICATION_FORM_LONG_STAY": (
        "https://indianvisaonline.gov.in/",
        "online_only",
        "Online Portal Only",
    ),
    "DGCA_CPL_APPLICATION": (
        "https://www.dgca.gov.in/digigov-portal/",
        "download_page",
        "Official Download Page",
    ),
    "INDUSTRIAL_LICENSE_APPLICATION": (
        "https://www.nsws.gov.in/",
        "online_only",
        "Online Portal Only",
    ),
    "ITR_FORM_6": (
        "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-forms",
        "download_page",
        "Official Download Page",
    ),
    "CUSTOMS_BAGGAGE_DECLARATION_FORM_1": (
        "https://www.cbic.gov.in/resources/htdocs-cbec/travellerguide_atithi.pdf",
        "pdf",
        "Direct PDF",
    ),
    "LLP_FORM_2": (
        "https://www.mca.gov.in/content/mca/global/en/mca/e-filing/llp-services.html",
        "online_only",
        "Online Portal Only",
    ),
    "FORM_16": (
        "https://www.tdscpc.gov.in/",
        "online_only",
        "TRACES Portal Only",
    ),
    "FORM_56_IT_EXEMPTION": (
        "https://www.incometax.gov.in/iec/foportal/downloads/income-tax-forms",
        "download_page",
        "Official Download Page",
    ),
    "FORM_24G": (
        "https://www.tin-nsdl.com/services/oltas/index.html",
        "download_page",
        "Official Download Page",
    ),
}


@router.get("/supported")
def list_supported_forms() -> dict[str, Any]:
    """Return all registered offline form types (EN + HI + MR) with direct PDF or official download links."""
    forms: list[dict[str, Any]] = []
    for key, cfg in REGISTRY.items():
        if not isinstance(cfg, dict):
            continue
        base_key = cfg.get("base_form_type") or key
        url, url_type, download_note = OFFICIAL_FORM_LINKS.get(
            key,
            OFFICIAL_FORM_LINKS.get(
                base_key,
                ("https://services.india.gov.in/", "download_page", "Official Portal"),
            ),
        )
        forms.append(
            {
                "form_type": key,
                "display_name": cfg.get("display_name", key),
                "domain": cfg.get("domain", "General"),
                "language": cfg.get("language", "en"),
                "tier": cfg.get("tier", 1),
                "required_doc_count": len(cfg.get("required_docs", [])),
                "key_field_count": len(cfg.get("key_fields", [])),
                "official_url": cfg.get("official_url") or url,
                "url_type": url_type,
                "download_note": download_note,
            }
        )
    forms.sort(key=lambda item: (item["language"], item["domain"], item["display_name"]))
    return {
        "total": len(forms),
        "supports_custom_forms": True,
        "forms": forms,
    }
