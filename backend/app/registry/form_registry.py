"""
registry/form_registry.py
--------------------------
Static configuration for known form types (Tiers 1-4).

AGENT_RULES compliance (rule 5):
  - Adding a new known form NEVER requires editing agent logic.
  - Only add/edit entries in REGISTRY below.
  - Agents load via get_form_config(form_type) — they never inspect REGISTRY directly.

Registry structure per entry:
  {
    "form_type"       : str           # canonical key used in AgentState.form_type
    "display_name"    : str           # human-readable name
    "tier"            : int (1-4)
    "domain"          : str           # domain classification (Government, Banking, Insurance, etc.)
    "required_docs"   : list[dict]    # {doc_type, display_name, reason}
    "key_fields"      : list[str]     # expected form fields
    "reasoning_checks": list[str]     # plain-language checks the validate_agent applies
    "aliases"         : list[str]     # alternative names / OCR variants to match against
  }
"""

from __future__ import annotations

from typing import Any


# ── Comprehensive Form Registry (23 Standard Forms) ───────────────────────────

REGISTRY: dict[str, dict[str, Any]] = {

    # ═════════════════════════════════════════════════════════════════════════
    # ── Tier 1: Document-Heavy (Straightforward Extraction & Standard KYC) ───
    # ═════════════════════════════════════════════════════════════════════════

    "AADHAAR_ENROLMENT_UPDATE": {
        "form_type":    "AADHAAR_ENROLMENT_UPDATE",
        "display_name": "Aadhaar Enrolment / Correction / Update Form (UIDAI)",
        "tier":         1,
        "domain":       "Government",
        "required_docs": [
            {
                "doc_type":     "poi_doc",
                "display_name": "Proof of Identity (POI)",
                "reason": (
                    "Proof of Identity (Passport, PAN Card, Voter ID, Driving Licence, or "
                    "Govt Photo ID) is legally mandatory under UIDAI regulations to verify "
                    "the applicant's legal name and photograph."
                ),
            },
            {
                "doc_type":     "poa_doc",
                "display_name": "Proof of Address (POA)",
                "reason": (
                    "Proof of Address (Electricity bill, Bank passbook, Gas bill, Water bill, "
                    "or Voter ID) is required under UIDAI regulations to verify and record "
                    "the applicant's residential address."
                ),
            },
            {
                "doc_type":     "dob_doc",
                "display_name": "Proof of Date of Birth (PDB / DOB)",
                "reason": (
                    "Proof of Date of Birth (Birth Certificate, SSLC/Matriculation Certificate, "
                    "or Passport) is required by UIDAI to establish verified date of birth status."
                ),
            },
            {
                "doc_type":     "por_doc",
                "display_name": "Proof of Relationship (POR)",
                "reason": (
                    "Proof of Relationship (Ration card, PDS card, Birth certificate, or "
                    "CGHS card) is mandatory when enrolment or update is based on Head of Family (HoF) "
                    "or for minor children."
                ),
            },
            {
                "doc_type":     "photograph",
                "display_name": "Recent Photograph / Biometric Capture",
                "reason": (
                    "A live facial photograph and biometric iris/fingerprint scan is taken at the "
                    "UIDAI enrolment center to link biometric identity to the Aadhaar database."
                ),
            },
        ],
        "key_fields": [
            "resident_type", "enrolment_type", "aadhaar_number", "applicant_name",
            "gender", "dob", "dob_verification_type", "care_of", "house_no",
            "street", "landmark", "area_locality", "village_town_city", "post_office",
            "district", "state", "pincode", "mobile", "email", "poi_document_name",
            "poa_document_name", "dob_document_name", "hof_name", "hof_aadhaar",
        ],
        "reasoning_checks": [
            "For Aadhaar update/correction, the existing 12-digit Aadhaar number is mandatory.",
            "Applicant name must match the name on the submitted Proof of Identity (POI) document.",
            "Address fields (house, street, district, state, pincode) must match the submitted Proof of Address (POA).",
            "Date of birth must be corroborated by a valid DOB proof document (Birth Certificate, Passport, or Marksheet).",
            "When Head of Family (HoF) verification is selected, the HoF's 12-digit Aadhaar number and valid POR document are mandatory.",
        ],
        "aliases": [
            "aadhaar enrolment", "aadhaar update", "aadhaar correction", "uidai enrolment",
            "uidai update", "aadhar update form", "aadhar enrolment", "aadhar form",
            "aadhaar form", "aadhaar enrolment / correction / update form", "uidai aadhaar form",
        ],
    },

    "CKYC": {
        "form_type":    "CKYC",
        "display_name": "Central KYC (CKYC) Registration Form",
        "tier":         1,
        "domain":       "Banking",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card",
                "reason": (
                    "Aadhaar is accepted as both identity proof and address proof "
                    "under CERSAI/CKYC norms and uniquely links the KYC record to "
                    "a single individual."
                ),
            },
            {
                "doc_type":     "pan",
                "display_name": "PAN Card",
                "reason": (
                    "PAN is mandatory for the CKYC record under SEBI/RBI KYC "
                    "guidelines and is used to cross-link financial accounts."
                ),
            },
            {
                "doc_type":     "photograph",
                "display_name": "Recent Photograph",
                "reason": (
                    "A recent photograph is required to complete the CKYC "
                    "registration and is stored in the CERSAI central repository."
                ),
            },
        ],
        "key_fields": [
            "applicant_name", "dob", "gender", "father_name", "mother_name",
            "pan_number", "aadhaar_number", "address_line1", "address_line2",
            "city", "state", "pincode", "mobile", "email",
        ],
        "reasoning_checks": [
            "PAN number must be exactly 10 characters (AAAAA9999A format).",
            "Aadhaar number must be exactly 12 digits.",
            "Date of birth on ID documents must match the date entered on the form.",
            "Address on Aadhaar must match the address entered on the form.",
        ],
        "aliases": ["ckyc", "central kyc", "ckyc registration", "kyc registration form", "central kyc registry"],
    },

    "BANK_ACCOUNT_OPENING": {
        "form_type":    "BANK_ACCOUNT_OPENING",
        "display_name": "Bank Account Opening Form",
        "tier":         1,
        "domain":       "Banking",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card",
                "reason": (
                    "Aadhaar is the primary OVD (Officially Valid Document) "
                    "accepted for identity and address verification under RBI KYC directions."
                ),
            },
            {
                "doc_type":     "pan",
                "display_name": "PAN Card",
                "reason": (
                    "PAN is mandatory for bank account opening under the Income "
                    "Tax Act (section 139A) and RBI/PMLA guidelines."
                ),
            },
            {
                "doc_type":     "photograph",
                "display_name": "Recent Photograph",
                "reason": (
                    "Photograph is required for bank records and branch-level "
                    "identity verification."
                ),
            },
        ],
        "key_fields": [
            "applicant_name", "dob", "pan_number", "aadhaar_number",
            "account_type", "branch_name", "ifsc", "mobile", "email",
            "nominee_name", "nominee_relation",
        ],
        "reasoning_checks": [
            "PAN format validation (10-character alphanumeric).",
            "Aadhaar must be 12 digits.",
            "Account type must be one of: Savings, Current, Fixed Deposit.",
        ],
        "aliases": [
            "bank account opening", "account opening form", "savings account form",
            "current account form", "retail bank account opening",
        ],
    },

    "PASSPORT_APPLICATION": {
        "form_type":    "PASSPORT_APPLICATION",
        "display_name": "Passport Application Form (Passport Seva / MEA)",
        "tier":         1,
        "domain":       "Government",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card (Identity & Address Proof)",
                "reason": (
                    "Aadhaar provides officially verified identity and current address proof "
                    "under the Passports Rules, 1980 for police verification."
                ),
            },
            {
                "doc_type":     "dob_doc",
                "display_name": "Proof of Date of Birth (Birth Certificate / School Leaving Certificate)",
                "reason": (
                    "Mandatory under the Passports Act, 1967 to determine age, place of birth, "
                    "and citizenship eligibility."
                ),
            },
            {
                "doc_type":     "educational_certificate",
                "display_name": "Educational Qualification Certificate (10th/12th/Degree)",
                "reason": (
                    "A matriculation or higher qualification certificate is mandatory to "
                    "qualify for Non-ECR (Emigration Check Not Required) passport status."
                ),
            },
            {
                "doc_type":     "pan",
                "display_name": "PAN Card (Optional)",
                "reason": (
                    "PAN card serves as supplementary identity verification and facilitates "
                    "faster background clearance."
                ),
            },
        ],
        "key_fields": [
            "service_type", "booklet_type", "applicant_name", "given_name", "surname",
            "gender", "dob", "place_of_birth", "district_of_birth", "state_of_birth",
            "marital_status", "citizenship_by", "pan_number", "voter_id", "employment_type",
            "educational_qualification", "non_ecr_eligible", "father_name", "mother_name",
            "spouse_name", "present_address", "permanent_address", "pincode", "mobile",
            "email", "emergency_contact_name", "emergency_contact_mobile",
        ],
        "reasoning_checks": [
            "Date of birth on passport application must match the birth certificate/marksheet exactly.",
            "Non-ECR eligibility requires educational qualification of 10th standard or higher.",
            "Emergency contact details (name and mobile number) are mandatory under Ministry of External Affairs regulations.",
            "Present residential address must be valid for physical police verification.",
        ],
        "aliases": [
            "passport application", "passport seva", "tatkaal passport", "fresh passport",
            "passport reissue", "indian passport form", "online passport application",
            "online passport application (fresh / re-issue)", "online passport application (fresh/re-issue)",
            "passport fresh reissue", "passport application fresh reissue",
        ],
    },

    "PAN_CARD_CORRECTION": {
        "form_type":    "PAN_CARD_CORRECTION",
        "display_name": "PAN Card Correction / Reprint Form (Form 49A / NSDL / UTIITSL)",
        "tier":         1,
        "domain":       "Tax",
        "required_docs": [
            {
                "doc_type":     "existing_pan_proof",
                "display_name": "Copy of Existing PAN Card / Allotment Letter",
                "reason": (
                    "Proves the current 10-character PAN number registered with the "
                    "Income Tax Department for modification."
                ),
            },
            {
                "doc_type":     "poi_doc",
                "display_name": "Proof of Identity (Aadhaar / Passport / Voter ID)",
                "reason": (
                    "Mandatory under Rule 114 of Income Tax Rules to verify the correct "
                    "legal name and personal identity."
                ),
            },
            {
                "doc_type":     "poa_doc",
                "display_name": "Proof of Address",
                "reason": (
                    "Required for dispatching the physical laminated PAN card to the applicant's "
                    "correct communication address."
                ),
            },
            {
                "doc_type":     "change_proof",
                "display_name": "Documentary Proof of Requested Change",
                "reason": (
                    "Statutory evidence (e.g. marriage certificate for surname change, gazette "
                    "notification, or revised Aadhaar) validating the requested modification."
                ),
            },
        ],
        "key_fields": [
            "existing_pan_number", "applicant_name", "last_name", "first_name", "middle_name",
            "name_on_card", "dob", "gender", "father_name", "address", "pincode",
            "mobile", "email", "aadhaar_number", "fields_to_update",
        ],
        "reasoning_checks": [
            "Existing PAN number must be exactly 10 alphanumeric characters (AAAAA9999A format).",
            "Aadhaar number is mandatory for linking with the revised PAN record under Section 139AA.",
            "If name correction is requested, documentary proof supporting the correction is mandatory.",
        ],
        "aliases": [
            "pan card correction", "pan update form", "form 49a correction", "pan change request",
            "nsdl pan correction", "utiitsl pan update", "pan reprint application",
        ],
    },

    "PERSONAL_LOAN_APPLICATION": {
        "form_type":    "PERSONAL_LOAN_APPLICATION",
        "display_name": "Personal Loan Application Form",
        "tier":         1,
        "domain":       "Banking",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card (Identity & Address Proof)",
                "reason": "Officially Valid Document (OVD) to verify borrower identity and address.",
            },
            {
                "doc_type":     "pan",
                "display_name": "PAN Card",
                "reason": "Mandatory for CIBIL credit score check and RBI regulatory reporting.",
            },
            {
                "doc_type":     "salary_slip",
                "display_name": "Last 3 Months Salary Slips",
                "reason": "Confirms steady employment and calculates Fixed Obligation to Income Ratio (FOIR).",
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Bank Statement (Last 6 Months)",
                "reason": "Verifies salary credit, average monthly balance, and existing loan repayment deductions.",
            },
        ],
        "key_fields": [
            "applicant_name", "dob", "gender", "marital_status", "pan_number", "aadhaar_number",
            "current_address", "permanent_address", "employer_name", "monthly_salary",
            "loan_amount", "tenure_months", "mobile", "email",
        ],
        "reasoning_checks": [
            "Applicant age must be at least 21 years and not exceed retirement age.",
            "PAN format must match 10-character alphanumeric structure.",
            "Monthly salary must meet minimum disposable income criteria.",
        ],
        "aliases": [
            "personal loan", "personal loan application", "unsecured loan application",
            "retail personal loan", "instant personal loan form",
        ],
    },

    "COLLEGE_ADMISSION_APPLICATION": {
        "form_type":    "COLLEGE_ADMISSION_APPLICATION",
        "display_name": "University / College Admission Application Form (UG / PG)",
        "tier":         1,
        "domain":       "Education",
        "required_docs": [
            {
                "doc_type":     "academic_transcripts",
                "display_name": "Class 10th & 12th / Graduation Marksheets",
                "reason": (
                    "Validates minimum percentage eligibility and core subject prerequisites "
                    "for the chosen university program."
                ),
            },
            {
                "doc_type":     "transfer_certificate",
                "display_name": "Transfer Certificate (TC) & Migration Certificate",
                "reason": (
                    "Confirms formal exit from the previous institution and ensures the student "
                    "is not concurrently enrolled elsewhere."
                ),
            },
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card",
                "reason": (
                    "Required for identity verification and registration in the National Academic "
                    "Bank of Credits (ABC / APAAR ID) portal."
                ),
            },
            {
                "doc_type":     "category_certificate",
                "display_name": "Caste / EWS / PwD Certificate (if applicable)",
                "reason": (
                    "Mandatory under government affirmative action regulations to claim "
                    "reserved category quota benefits."
                ),
            },
        ],
        "key_fields": [
            "student_name", "gender", "dob", "blood_group", "nationality", "category",
            "father_name", "mother_name", "guardian_annual_income", "permanent_address",
            "mobile", "email", "qualifying_exam_name", "qualifying_exam_board",
            "year_of_passing", "percentage_marks", "course_applied", "stream_applied",
        ],
        "reasoning_checks": [
            "Student's percentage in the qualifying examination must meet or exceed program cutoff.",
            "Date of birth must establish age eligibility under university statutes.",
            "Aadhaar details must match candidate marksheet name.",
        ],
        "aliases": [
            "college admission", "university admission form", "ug admission form",
            "pg admission application", "degree admission form", "college application form",
        ],
    },


    # ═════════════════════════════════════════════════════════════════════════
    # ── Tier 2: Reasoning-Heavy (Eligibility, Financial & Medical Checks) ────
    # ═════════════════════════════════════════════════════════════════════════

    "HOME_LOAN_APPLICATION": {
        "form_type":    "HOME_LOAN_APPLICATION",
        "display_name": "Home Loan Application Form",
        "tier":         2,
        "domain":       "Banking",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card (Identity & Address Proof)",
                "reason": (
                    "Aadhaar is accepted as both identity proof and address proof "
                    "under KYC norms and uniquely verifies the borrower."
                ),
            },
            {
                "doc_type":     "pan",
                "display_name": "PAN Card",
                "reason": (
                    "PAN is mandatory for loan underwriting and credit bureau checks "
                    "under RBI and Income Tax regulations."
                ),
            },
            {
                "doc_type":     "salary_slip",
                "display_name": "Income Proof / Salary Slips",
                "reason": (
                    "Income proof and salary slips let the lender assess "
                    "repayment capacity and calculate eligible loan amount."
                ),
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Bank Statements (Last 6 Months)",
                "reason": (
                    "Bank statements verify salary credits, regular income, "
                    "and existing debt/EMI obligations."
                ),
            },
            {
                "doc_type":     "property_doc",
                "display_name": "Property Documents",
                "reason": (
                    "Property documents (agreement to sale, title deeds) establish "
                    "the collateral security and valuation for the home loan."
                ),
            },
        ],
        "key_fields": [
            "applicant_name", "dob", "pan_number", "aadhaar_number",
            "mobile", "email", "father_name", "spouse_name",
            "residential_status", "gross_monthly_income", "net_monthly_income",
            "employer_name", "requested_loan_amount", "property_value",
            "repayment_mode",
        ],
        "reasoning_checks": [
            "PAN format validation (10-character alphanumeric).",
            "Aadhaar must be 12 digits.",
            "Date of birth must establish age between 21 and 65 years.",
            "Requested loan amount cannot exceed 90% of property value (LTV ratio check).",
        ],
        "aliases": [
            "home loan", "home loan application", "home loan application form",
            "sbi home loan", "sbi home loans", "housing loan", "housing loan application",
        ],
    },

    "HEALTH_INSURANCE_CLAIM": {
        "form_type":    "HEALTH_INSURANCE_CLAIM",
        "display_name": "Health Insurance Claim Form",
        "tier":         2,
        "domain":       "Insurance",
        "required_docs": [
            {
                "doc_type":     "policy_doc",
                "display_name": "Health Insurance Policy Document",
                "reason": (
                    "The policy document is required to verify the policy number, "
                    "coverage dates, and that the claimed treatment falls within "
                    "covered benefits."
                ),
            },
            {
                "doc_type":     "medical_record",
                "display_name": "Hospital Bills / Discharge Summary",
                "reason": (
                    "Hospital bills establish the actual cost incurred; the "
                    "discharge summary is needed to verify the diagnosis and "
                    "treatment match the claimed condition."
                ),
            },
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card (Claimant)",
                "reason": (
                    "Aadhaar is required to establish the identity of the "
                    "claimant and confirm they are the insured person."
                ),
            },
        ],
        "key_fields": [
            "policy_number", "insured_name", "claimant_name", "dob",
            "hospital_name", "admission_date", "discharge_date",
            "diagnosis", "treatment_cost", "bank_account_number", "ifsc",
        ],
        "reasoning_checks": [
            "Policy must be active (policy end date > admission date).",
            "Discharge date must be after admission date.",
            "Diagnosis on discharge summary must match the claimed diagnosis on the form.",
            "Treatment cost on bills must equal or account for the amount claimed.",
            "Claimant must be the insured person or an immediate family member.",
        ],
        "aliases": [
            "health claim", "mediclaim form", "health insurance reimbursement",
            "cashless claim form", "health insurance claim form",
        ],
    },

    "PMEGP_LOAN_APPLICATION": {
        "form_type":    "PMEGP_LOAN_APPLICATION",
        "display_name": "Prime Minister's Employment Generation Programme (PMEGP) Loan Application",
        "tier":         2,
        "domain":       "MSME",
        "required_docs": [
            {
                "doc_type":     "project_report",
                "display_name": "Detailed Project Report (DPR)",
                "reason": (
                    "A Detailed Project Report (DPR) is mandatory under KVIC guidelines to "
                    "evaluate project feasibility, capital expenditure, and working capital needs."
                ),
            },
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card",
                "reason": (
                    "Aadhaar verifies borrower identity and residency for government subsidy "
                    "disbursement into the beneficiary bank account."
                ),
            },
            {
                "doc_type":     "caste_certificate",
                "display_name": "Special Category / Caste Certificate (if applicable)",
                "reason": (
                    "Mandatory for claiming higher subsidy rates (up to 35%) under Special Categories "
                    "(SC/ST/OBC/Women/Ex-servicemen/PH/Minorities)."
                ),
            },
            {
                "doc_type":     "edp_certificate",
                "display_name": "EDP Training Certificate",
                "reason": (
                    "Entrepreneurship Development Programme (EDP) training is a statutory prerequisite "
                    "before release of the first loan installment."
                ),
            },
            {
                "doc_type":     "educational_certificate",
                "display_name": "Educational Qualification Certificate (8th Pass or higher)",
                "reason": (
                    "Proof of at least 8th standard pass is mandatory for manufacturing projects "
                    "exceeding Rs. 10 Lakh or service projects exceeding Rs. 5 Lakh."
                ),
            },
        ],
        "key_fields": [
            "applicant_name", "gender", "category", "special_category", "dob", "qualification",
            "communication_address", "pan_number", "aadhaar_number", "mobile", "email",
            "edp_training_completed", "project_type", "activity_name", "project_cost_capital",
            "project_cost_working_capital", "total_project_cost", "own_contribution",
            "bank_name", "branch_name", "ifsc",
        ],
        "reasoning_checks": [
            "For manufacturing project costs > 10 Lakh or service > 5 Lakh, educational qualification of 8th pass is mandatory.",
            "Applicant own contribution must be at least 5% (special category) or 10% (general category) of total project cost.",
            "Applicant age must be 18 years or older.",
        ],
        "aliases": [
            "pmegp application", "pmegp loan", "prime minister employment generation programme",
            "kvic pmegp form", "pmegp loan application", "pmegp scheme",
        ],
    },

    "MUDRA_LOAN_APPLICATION": {
        "form_type":    "MUDRA_LOAN_APPLICATION",
        "display_name": "Pradhan Mantri MUDRA Yojana (PMMY) Loan Application Form",
        "tier":         2,
        "domain":       "Banking",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card (Identity & Address Proof)",
                "reason": "Primary KYC document to confirm borrower identity and business premises address.",
            },
            {
                "doc_type":     "pan",
                "display_name": "PAN Card / Form 60",
                "reason": "Statutory requirement for credit assessment and reporting to CIBIL / RBI.",
            },
            {
                "doc_type":     "business_proof",
                "display_name": "Business Registration Proof (Udyam / Shop Act / GST)",
                "reason": "Confirms the legal existence and active operation of the micro/small business enterprise.",
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Bank Statements (Last 6 Months)",
                "reason": "Demonstrates regular sales turnover and cash flows to substantiate repayment ability.",
            },
        ],
        "key_fields": [
            "loan_category", "enterprise_name", "constitution", "business_address",
            "pan_number", "udyam_reg_number", "applicant_name", "father_spouse_name",
            "dob", "gender", "category", "residential_address", "mobile",
            "annual_turnover", "requested_loan_amount", "loan_purpose",
        ],
        "reasoning_checks": [
            "Loan category check: Shishu (<= 50,000 INR), Kishore (50,001 to 5,00,000 INR), Tarun (5,00,001 to 10,00,000 INR).",
            "Mudra loan limit cannot exceed Rs. 10,00,000 under statutory PMMY guidelines.",
            "PAN or Form 60 is mandatory for all loan categories.",
        ],
        "aliases": [
            "mudra loan", "pmmy form", "pradhan mantri mudra yojana", "mudra application",
            "shishu mudra", "kishore mudra", "tarun mudra", "mudra loan application",
        ],
    },

    "MSME_TERM_LOAN": {
        "form_type":    "MSME_TERM_LOAN",
        "display_name": "MSME Term Loan & Working Capital Application Form",
        "tier":         2,
        "domain":       "Banking",
        "required_docs": [
            {
                "doc_type":     "udyam_registration",
                "display_name": "Udyam Registration Certificate",
                "reason": "Mandatory under the MSMED Act to classify the enterprise as Micro, Small, or Medium.",
            },
            {
                "doc_type":     "financial_statements",
                "display_name": "Audited Financials / ITR with Computation (Last 2-3 Years)",
                "reason": "Essential for evaluating Debt Service Coverage Ratio (DSCR), net profit, and balance sheet strength.",
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Current Account Bank Statement (Last 12 Months)",
                "reason": "Analyzes primary business transactions, routing of proceeds, and cheque return frequency.",
            },
            {
                "doc_type":     "kyc_promoters",
                "display_name": "KYC (PAN & Aadhaar) of Promoters / Partners / Directors",
                "reason": "Mandatory under RBI Master Directions on KYC for beneficial owners and personal guarantors.",
            },
        ],
        "key_fields": [
            "company_name", "udyam_number", "constitution", "date_of_incorporation",
            "pan_number", "gstin", "registered_office_address", "factory_unit_address",
            "promoter_name", "promoter_pan", "promoter_aadhaar", "requested_term_loan_amount",
            "working_capital_limit", "collateral_offered_details",
        ],
        "reasoning_checks": [
            "Enterprise turnover and plant/machinery investment must fall within statutory MSME classification thresholds.",
            "Audited balance sheet is mandatory for credit requests exceeding Rs. 25 Lakhs.",
        ],
        "aliases": [
            "msme loan", "msme term loan", "udyam loan application", "sme loan form",
            "commercial term loan", "msme credit application",
        ],
    },

    "EDUCATION_LOAN_APPLICATION": {
        "form_type":    "EDUCATION_LOAN_APPLICATION",
        "display_name": "Vidya Lakshmi / Education Loan Application Form",
        "tier":         2,
        "domain":       "Banking",
        "required_docs": [
            {
                "doc_type":     "admission_letter",
                "display_name": "Admission Offer Letter / Proof of Admission",
                "reason": "Confirms admission into a recognized college/university and course duration.",
            },
            {
                "doc_type":     "fee_structure",
                "display_name": "Official College Fee Structure Schedule",
                "reason": "Provides a verified itemized breakdown of tuition fees, library, hostel, and exam charges.",
            },
            {
                "doc_type":     "academic_records",
                "display_name": "Academic Marksheets (10th, 12th, Degree, Entrance Exam)",
                "reason": "Evaluates academic merit and qualifying scores for education loan schemes.",
            },
            {
                "doc_type":     "co_borrower_income",
                "display_name": "Co-Borrower (Parent/Guardian) Income Proof (Salary Slips / ITR / Form 16)",
                "reason": "Mandatory under RBI/IBA guidelines as primary co-obligation for student loans.",
            },
        ],
        "key_fields": [
            "student_name", "dob", "pan_number", "aadhaar_number", "address", "mobile",
            "course_name", "institution_name", "institution_country", "course_duration_years",
            "total_course_fee", "loan_amount_requested", "co_borrower_name",
            "co_borrower_relation", "co_borrower_pan",
        ],
        "reasoning_checks": [
            "Co-borrower (parent or legal guardian) is mandatory for student education loans.",
            "Requested loan amount cannot exceed the total fee structure schedule plus approved living expenses.",
        ],
        "aliases": [
            "education loan", "student loan application", "vidya lakshmi", "study loan form",
            "higher education loan", "education loan application form",
        ],
    },

    "LIFE_INSURANCE_PROPOSAL": {
        "form_type":    "LIFE_INSURANCE_PROPOSAL",
        "display_name": "Life Insurance Proposal Form (Term / Endowment)",
        "tier":         2,
        "domain":       "Insurance",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card (Identity & Address Proof)",
                "reason": "Primary KYC document to confirm proposer and life assured identity and residence.",
            },
            {
                "doc_type":     "age_proof",
                "display_name": "Standard Age Proof (Birth Certificate / 10th Certificate / Passport)",
                "reason": (
                    "Age proof is statutory under Section 45 of Insurance Act to determine "
                    "actuarial mortality risk and premium tables."
                ),
            },
            {
                "doc_type":     "income_proof",
                "display_name": "Income Proof (ITR / Form 16 / Last 3 Months Salary Slips)",
                "reason": (
                    "Mandatory under IRDAI underwriting guidelines to validate Human Life Value (HLV) "
                    "for the chosen sum assured."
                ),
            },
        ],
        "key_fields": [
            "proposer_name", "life_assured_name", "dob", "gender", "marital_status",
            "pan_number", "occupation", "annual_income", "sum_assured", "policy_term",
            "premium_frequency", "nominee_name", "nominee_relation", "nominee_dob",
            "smoker_tobacco_user",
        ],
        "reasoning_checks": [
            "Nominee details (name, relation, age) are mandatory under Section 39 of the Insurance Act.",
            "Sum assured must be supported by verifiable annual income under IRDAI underwriting norms.",
        ],
        "aliases": [
            "life insurance proposal", "lic proposal form", "term insurance application",
            "insurance proposal form", "life insurance proposal form", "life insurance application",
        ],
    },

    "MOTOR_INSURANCE_CLAIM": {
        "form_type":    "MOTOR_INSURANCE_CLAIM",
        "display_name": "Motor Comprehensive Insurance Claim Form",
        "tier":         2,
        "domain":       "Insurance",
        "required_docs": [
            {
                "doc_type":     "policy_doc",
                "display_name": "Motor Insurance Policy / Cover Note",
                "reason": "Verifies active policy coverage, period of insurance, and deductible terms.",
            },
            {
                "doc_type":     "rc_book",
                "display_name": "Vehicle Registration Certificate (RC)",
                "reason": "Confirms vehicle ownership, engine number, and chassis number matching the policy.",
            },
            {
                "doc_type":     "driving_licence",
                "display_name": "Driving Licence of Person Driving at Accident Time",
                "reason": "Mandatory under Section 3 of the Motor Vehicles Act to establish legal driving authorization.",
            },
            {
                "doc_type":     "repair_estimate",
                "display_name": "Authorized Workshop Repair Estimate",
                "reason": "Itemized parts and labor cost estimate required for surveyor inspection and assessment.",
            },
        ],
        "key_fields": [
            "policy_number", "claim_number", "insured_name", "vehicle_reg_number", "make", "model",
            "driver_name", "driver_dl_number", "date_of_accident", "time_of_accident",
            "accident_location", "description_of_accident", "estimated_repair_cost", "workshop_name",
        ],
        "reasoning_checks": [
            "Driver's licence must have been valid on the date and time of the accident.",
            "Date of accident must fall strictly within the active policy tenure.",
            "Vehicle registration number must match the insured vehicle schedule.",
        ],
        "aliases": [
            "motor insurance claim", "car insurance claim", "two wheeler insurance claim",
            "motor comprehensive insurance claim form", "motor comprehensive",
            "vehicle insurance claim", "motor insurance claim form", "auto insurance claim",
        ],
    },

    "ESIC_MEDICAL_BENEFIT_CLAIM": {
        "form_type":    "ESIC_MEDICAL_BENEFIT_CLAIM",
        "display_name": "ESIC Medical Benefit & Sickness Claim (Form 9 / Form 142)",
        "tier":         2,
        "domain":       "Healthcare",
        "required_docs": [
            {
                "doc_type":     "esic_pehchan_card",
                "display_name": "ESIC Pehchan Card / e-Pehchan Certificate",
                "reason": "Confirms Insured Person (IP) number and active contributory eligibility under the ESI Act, 1948.",
            },
            {
                "doc_type":     "medical_certificate",
                "display_name": "Medical Certificate from ESI Dispensary / IMO (Form 7 / Form 8)",
                "reason": "Statutory certification of temporary disablement or sickness by an authorized Medical Officer.",
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Bank Passbook / Cancelled Cheque",
                "reason": "Required for direct benefit transfer (DBT) of cash sickness/disability benefit.",
            },
        ],
        "key_fields": [
            "ip_number", "insured_person_name", "employer_code", "employer_name",
            "dispensary_name", "date_of_first_certificate", "period_of_abstinence_from",
            "period_of_abstinence_to", "bank_account_number", "ifsc", "branch_name",
        ],
        "reasoning_checks": [
            "Insured Person (IP) number must be exactly 10 digits.",
            "Certificate dates must fall within statutory contribution period benefit limits.",
        ],
        "aliases": [
            "esic claim", "esic form 9", "esic medical benefit", "esi sickness benefit",
            "esic reimbursement", "esic medical benefit claim",
        ],
    },


    # ═════════════════════════════════════════════════════════════════════════
    # ── Tier 3: Form-Structure-Heavy (Multi-Part & Legal/Municipal Layouts) ───
    # ═════════════════════════════════════════════════════════════════════════

    "RTO_FORM_20": {
        "form_type":    "RTO_FORM_20",
        "display_name": "RTO Form 20 — Application for Registration of Motor Vehicle",
        "tier":         3,
        "domain":       "Government",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card",
                "reason": (
                    "Aadhaar is required as identity and address proof for the "
                    "vehicle registration record under the Motor Vehicles Act."
                ),
            },
            {
                "doc_type":     "vehicle_doc",
                "display_name": "Vehicle Invoice / Form 21 (Sale Certificate)",
                "reason": (
                    "The vehicle invoice confirms the make, model, chassis number, "
                    "and engine number being registered — these are cross-checked "
                    "with the physical vehicle."
                ),
            },
            {
                "doc_type":     "policy_doc",
                "display_name": "Vehicle Insurance Certificate",
                "reason": (
                    "A valid insurance certificate is a legal prerequisite for "
                    "registration under the Motor Vehicles Act, 1988."
                ),
            },
        ],
        "key_fields": [
            "owner_name", "address", "chassis_number", "engine_number",
            "make", "model", "fuel_type", "seating_capacity",
            "invoice_date", "purchase_price", "insurance_company",
            "insurance_policy_number", "insurance_expiry",
        ],
        "reasoning_checks": [
            "Chassis number on invoice must match chassis number entered on form.",
            "Engine number on invoice must match engine number entered on form.",
            "Insurance must be valid on the date of application.",
        ],
        "aliases": ["form 20", "rto form 20", "vehicle registration form", "motor vehicle registration"],
    },

    "PROPERTY_REGISTRATION_DEED": {
        "form_type":    "PROPERTY_REGISTRATION_DEED",
        "display_name": "Property Conveyance Deed & Registration Application Form",
        "tier":         3,
        "domain":       "Legal",
        "required_docs": [
            {
                "doc_type":     "title_deeds",
                "display_name": "Parent Title Deeds & Chain of Ownership",
                "reason": "Establishes unbroken 30-year marketable ownership title of the transferor.",
            },
            {
                "doc_type":     "encumbrance_certificate",
                "display_name": "Encumbrance Certificate (Form 15 / Form 16)",
                "reason": "Proves the property is free from court attachments, mortgages, or financial liabilities.",
            },
            {
                "doc_type":     "property_tax_receipts",
                "display_name": "Latest Property Tax Receipt & Municipal Khata Extract",
                "reason": "Validates assessment in municipal records and payment of local statutory taxes.",
            },
            {
                "doc_type":     "kyc_buyer_seller",
                "display_name": "Aadhaar & PAN of Transferor (Seller) and Transferee (Buyer)",
                "reason": "Mandatory under Section 32A of the Registration Act, 1908 and Income Tax Section 139A.",
            },
        ],
        "key_fields": [
            "property_schedule", "survey_khasra_number", "plot_flat_number", "village_taluk",
            "total_area_sqft", "guidance_value", "actual_sale_consideration",
            "transferor_seller_name", "transferor_pan", "transferor_aadhaar",
            "transferee_buyer_name", "transferee_pan", "transferee_aadhaar",
            "stamp_duty_paid", "registration_fee_paid",
        ],
        "reasoning_checks": [
            "Sale consideration cannot be below the government circle rate / guidance value.",
            "PAN numbers of both transferor and transferee are mandatory for property values exceeding Rs. 5 Lakhs.",
            "Section 32A photo identification details required for both parties.",
        ],
        "aliases": [
            "property registration", "deed of conveyance", "sale deed registration",
            "sub registrar property form", "property registration deed",
            "form a (property & deed registration)", "form a property registration",
            "form a deed registration", "form a", "property and deed registration",
        ],
    },

    "SALE_AGREEMENT_REGISTRATION": {
        "form_type":    "SALE_AGREEMENT_REGISTRATION",
        "display_name": "Agreement for Sale / Biyana Registration Form",
        "tier":         3,
        "domain":       "Legal",
        "required_docs": [
            {
                "doc_type":     "title_deed_copy",
                "display_name": "Certified Copy of Vendor Title Deed",
                "reason": "Verifies vendor's title rights prior to entering into an agreement to sell.",
            },
            {
                "doc_type":     "rera_registration",
                "display_name": "RERA Project Certificate (for builder/project sales)",
                "reason": "Mandatory under Section 3 of Real Estate (Regulation and Development) Act, 2016.",
            },
            {
                "doc_type":     "kyc_parties",
                "display_name": "Aadhaar & PAN of Vendor and Purchaser",
                "reason": "Identifies parties to the legal agreement under the Registration Act.",
            },
        ],
        "key_fields": [
            "vendor_name", "purchaser_name", "property_description", "total_sale_price",
            "earnest_money_paid", "balance_amount_due", "possession_date_agreed",
            "rera_registration_number",
        ],
        "reasoning_checks": [
            "Agreement must state specific timelines for balance payment and handover of vacant possession.",
            "Advance token amount must not exceed RERA statutory cap (10%) prior to registered agreement.",
        ],
        "aliases": [
            "sale agreement", "agreement for sale", "agreement to sell", "biyana agreement",
            "sale agreement registration",
        ],
    },

    "COURT_AFFIDAVIT_PETITION": {
        "form_type":    "COURT_AFFIDAVIT_PETITION",
        "display_name": "Court Affidavit & Sworn Petition Form",
        "tier":         3,
        "domain":       "Judiciary",
        "required_docs": [
            {
                "doc_type":     "deponent_id",
                "display_name": "Government ID Proof of Deponent (Aadhaar / Passport / Voter ID)",
                "reason": "Establishes identity of the deponent swearing before the Oath Commissioner / Notary.",
            },
            {
                "doc_type":     "supporting_annexures",
                "display_name": "Documentary Exhibits / Annexures",
                "reason": "Substantiates factual averments made in the numbered paragraphs of the petition.",
            },
        ],
        "key_fields": [
            "court_name", "case_suit_number", "petitioner_appellant_name", "respondent_name",
            "deponent_name", "deponent_age", "deponent_father_spouse_name",
            "deponent_residential_address", "deponent_aadhaar_pan", "verification_location",
            "verification_date",
        ],
        "reasoning_checks": [
            "Deponent must be at least 18 years of age (competent under Indian Oaths Act).",
            "Verification clause must explicitly distinguish between personal knowledge and information believed to be true.",
        ],
        "aliases": [
            "court affidavit", "sworn affidavit", "petition form", "notarized affidavit",
            "affidavit under order", "court affidavit / petition",
        ],
    },

    "BUILDING_PLAN_APPROVAL": {
        "form_type":    "BUILDING_PLAN_APPROVAL",
        "display_name": "Building Plan Approval & Sanction Application (Municipal / ULB)",
        "tier":         3,
        "domain":       "Municipal",
        "required_docs": [
            {
                "doc_type":     "site_plan_drawings",
                "display_name": "Blueprints & Architectural Site Plans (Drawn to Scale)",
                "reason": "Required for municipal authorities to evaluate Floor Area Ratio (FAR), setbacks, and height limits.",
            },
            {
                "doc_type":     "land_ownership_title",
                "display_name": "Land Title Deed / Mutation Certificate / Tax Receipt",
                "reason": "Establishes legal ownership and undisputed title over the proposed construction plot.",
            },
            {
                "doc_type":     "structural_stability_certificate",
                "display_name": "Structural Safety Certificate by Registered Structural Engineer",
                "reason": "Mandatory under the National Building Code (NBC) for seismic and structural design safety.",
            },
        ],
        "key_fields": [
            "applicant_name", "plot_khasra_number", "ward_zone_number", "plot_area_sqm",
            "proposed_builtup_area_sqm", "proposed_building_height_m", "fsi_far_calculated",
            "building_use", "licensed_architect_name", "architect_council_reg_number",
        ],
        "reasoning_checks": [
            "Proposed FAR/FSI cannot exceed maximum zoning limit prescribed in the Master Plan.",
            "Architect registration must be currently active with Council of Architecture (COA).",
        ],
        "aliases": [
            "building plan approval", "building plan sanction", "map approval form",
            "municipal building permit", "naksha pass", "building plan approval application",
        ],
    },

    "FACTORY_LICENCE_APPLICATION": {
        "form_type":    "FACTORY_LICENCE_APPLICATION",
        "display_name": "Factory Registration & Licence Application (Form 2 / Factories Act, 1948)",
        "tier":         3,
        "domain":       "Industrial",
        "required_docs": [
            {
                "doc_type":     "factory_site_plan",
                "display_name": "Approved Factory Building & Machinery Layout Plan",
                "reason": "Mandatory under Section 6 of Factories Act to inspect worker safety, ventilation, and emergency exits.",
            },
            {
                "doc_type":     "power_sanction",
                "display_name": "Electricity Sanction Order / Connected Industrial Load Proof",
                "reason": "Determines statutory applicability under Section 2(m)(i) (with power) or 2(m)(ii) (without power).",
            },
            {
                "doc_type":     "occupier_manager_kyc",
                "display_name": "KYC (PAN & Aadhaar) of Designated Occupier and Factory Manager",
                "reason": "Mandatory to establish designated statutory legal responsibility under the Factories Act.",
            },
        ],
        "key_fields": [
            "factory_name", "factory_address", "nature_of_manufacturing_process", "nic_code",
            "total_installed_power_hp", "maximum_workers_male", "maximum_workers_female",
            "total_workers", "occupier_name", "occupier_address", "factory_manager_name",
        ],
        "reasoning_checks": [
            "Factories Act applies if employing 10+ workers with electric power, or 20+ workers without power.",
            "Occupier must be a designated director (company) or partner (firm).",
        ],
        "aliases": [
            "factory licence", "factories act form 2", "factory registration",
            "industrial factory license", "factory licence application",
        ],
    },


    # ═════════════════════════════════════════════════════════════════════════
    # ── Tier 4: Government-Document-Heavy (Strict Legal/Statutory Regimes) ───
    # ═════════════════════════════════════════════════════════════════════════

    "EPF_COMPOSITE_CLAIM": {
        "form_type":    "EPF_COMPOSITE_CLAIM",
        "display_name": "EPF Composite Claim Form (Death / Maturity / Aadhaar)",
        "tier":         4,
        "domain":       "Employment",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card",
                "reason": (
                    "Aadhaar is mandatory for the composite claim form under "
                    "EPFO's Aadhaar-seeded UAN system — it replaces the earlier "
                    "employer-attested form requirement."
                ),
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Cancelled Cheque with Printed Name & IFSC or Member Passbook",
                "reason": (
                    "Required for direct NEFT/RTGS fund transfer of provident fund and "
                    "pension accumulations per EPFO statutory settlement norms."
                ),
            },
            {
                "doc_type":     "death_certificate",
                "display_name": "Original Death Certificate & Legal Heir Certificate",
                "reason": (
                    "Mandatory for beneficiary and nominee settlement in case of death claims "
                    "under Form 20/5IF EDLI insurance benefit."
                ),
            },
            {
                "doc_type":     "pan",
                "display_name": "PAN Card of Member / Claimant",
                "reason": (
                    "Mandatory to prevent TDS deduction at maximum marginal rate under Section 192A "
                    "if service is less than 5 years and withdrawal exceeds ₹50,000."
                ),
            },
            {
                "doc_type":     "other",
                "display_name": "Service Certificate / Exit Details",
                "reason": (
                    "The exit date from the employer must be recorded in the UAN "
                    "portal; a service certificate is needed if exit is not yet "
                    "updated by the employer."
                ),
            },
        ],
        "key_fields": [
            "uan_number", "member_name", "dob", "doj", "doe",
            "father_spouse_name", "mobile", "aadhaar_number",
            "bank_account_number", "ifsc", "bank_name",
            "claim_type",
        ],
        "reasoning_checks": [
            "UAN must be 12 digits.",
            "Date of exit (DOE) must be at least 2 months before the claim date for final settlement.",
            "Bank account IFSC must be an 11-character code (4 letters + 0 + 6 alphanumeric).",
            "Claim type must be one of: full_settlement, pension_withdrawal, advance, death_benefit.",
        ],
        "aliases": [
            "epf composite claim", "pf withdrawal form", "epf withdrawal",
            "composite claim form", "epf form 19", "epf composite claim form",
            "epfo composite claim form (death / maturity)", "epfo composite claim form",
            "epfo composite claim", "epf death claim", "epf maturity claim",
        ],
    },

    "POLLUTION_CONTROL_CONSENT": {
        "form_type":    "POLLUTION_CONTROL_CONSENT",
        "display_name": "Application for Consent to Establish (CTE) / Operate (CTO) (Pollution Control Board)",
        "tier":         4,
        "domain":       "Environment",
        "required_docs": [
            {
                "doc_type":     "project_report_schematic",
                "display_name": "Environmental Management Plan (EMP) & Process Flow Diagram",
                "reason": "Details industrial material balance, emission points, effluent streams, and hazardous waste.",
            },
            {
                "doc_type":     "etp_stp_design",
                "display_name": "Effluent Treatment Plant (ETP) / STP Design Specifications",
                "reason": "Statutory requirement under the Water (Prevention and Control of Pollution) Act, 1974.",
            },
            {
                "doc_type":     "apcd_design",
                "display_name": "Air Pollution Control Device (APCD) Specifications & Stack Heights",
                "reason": "Statutory requirement under the Air (Prevention and Control of Pollution) Act, 1981.",
            },
        ],
        "key_fields": [
            "industry_name", "industry_category", "capital_investment_rupees",
            "water_consumption_kl_per_day", "effluent_generation_kl_per_day",
            "stack_emission_parameters", "hazardous_waste_quantity_per_year",
            "occupier_name", "occupier_designation",
        ],
        "reasoning_checks": [
            "Industrial chimney stack height must satisfy statutory formula H = 14 * (Q_SO2)^0.3.",
            "Red category industries must provide Zero Liquid Discharge (ZLD) or compliant ETP treatment specs.",
        ],
        "aliases": [
            "pollution control consent", "consent to operate", "consent to establish",
            "spcb consent", "cto cte application", "pollution control consent application",
        ],
    },

    # ═════════════════════════════════════════════════════════════════════════
    # ── New Tier 2-3 Forms Added in Item #21 (8 new forms) ──────────────────
    # ═════════════════════════════════════════════════════════════════════════

    "FORM_26QB": {
        "form_type":    "FORM_26QB",
        "display_name": "Form 26QB: TDS on Sale of Immovable Property (Income Tax Dept)",
        "tier":         2,
        "domain":       "Tax",
        "required_docs": [
            {
                "doc_type":     "pan",
                "display_name": "PAN Card of Buyer",
                "reason": (
                    "Buyer's PAN is mandatory under Section 194-IA of the Income Tax Act 1961 "
                    "to deduct TDS on property transaction and file challan-cum-statement online."
                ),
            },
            {
                "doc_type":     "pan",
                "display_name": "PAN Card of Seller",
                "reason": (
                    "Seller's PAN must be quoted in Form 26QB to claim TDS credit and receive "
                    "Form 16B as proof of deduction."
                ),
            },
            {
                "doc_type":     "property_doc",
                "display_name": "Sale Deed / Agreement to Sell",
                "reason": (
                    "Required to verify the sale consideration, property address, and date of "
                    "execution for correct TDS calculation at 1% under Section 194-IA."
                ),
            },
        ],
        "key_fields": [
            "buyer_pan", "seller_pan", "buyer_name", "seller_name",
            "property_address", "pincode", "sale_consideration_total",
            "date_of_agreement", "date_of_payment", "tds_amount_paid",
            "assessment_year", "financial_year",
        ],
        "reasoning_checks": [
            "TDS rate is 1% of sale consideration (Section 194-IA); amount must equal consideration × 0.01.",
            "Form 26QB applies only if sale consideration exceeds ₹50 lakh.",
            "Buyer must deduct TDS at the time of payment/credit, whichever is earlier.",
            "Both buyer and seller PANs must follow pattern [A-Z]{5}[0-9]{4}[A-Z]{1}.",
        ],
        "aliases": [
            "form 26qb", "tds on property", "tds on immovable property",
            "section 194-ia", "property tds challan", "26qb challan",
        ],
    },

    "FORM_15G_15H": {
        "form_type":    "FORM_15G_15H",
        "display_name": "Form 15G / 15H: Declaration for No-TDS on Interest Income",
        "tier":         1,
        "domain":       "Tax",
        "required_docs": [
            {
                "doc_type":     "pan",
                "display_name": "PAN Card of Declarant",
                "reason": (
                    "PAN is compulsory under Rule 29C of Income Tax Rules; without PAN the "
                    "no-TDS declaration is invalid and TDS at maximum marginal rate applies."
                ),
            },
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar (for identity verification)",
                "reason": "Banks increasingly require Aadhaar-linked PAN for 15G/15H acceptance per CBDT."
            },
        ],
        "key_fields": [
            "declarant_name", "pan", "status_individual_huf",
            "assessment_year", "financial_year",
            "previous_year_total_income", "income_from_which_no_tds",
            "amount_of_income", "number_of_form_15g_filed",
            "aggregate_amount_15g", "ward_circle_range",
        ],
        "reasoning_checks": [
            "Form 15G is for individuals below 60 years; Form 15H is for senior citizens (≥60 years).",
            "Estimated total income for the year must not exceed the basic exemption limit for 15G validity.",
            "Assessment year must be the relevant financial year + 1.",
        ],
        "aliases": [
            "form 15g", "form 15h", "15g declaration", "15h declaration",
            "no tds declaration", "interest income tds exemption",
            "form 15g 15h", "bank tds declaration",
        ],
    },

    "NREGA_JOB_CARD_APPLICATION": {
        "form_type":    "NREGA_JOB_CARD_APPLICATION",
        "display_name": "NREGA / MGNREGS Job Card Application (Ministry of Rural Development)",
        "tier":         1,
        "domain":       "Government",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card of Applicant",
                "reason": (
                    "Aadhaar is mandatory for NREGA registration under DBT mandate; "
                    "wages are credited directly to Aadhaar-seeded bank account."
                ),
            },
            {
                "doc_type":     "poa_doc",
                "display_name": "Proof of Residence / Gram Panchayat Record",
                "reason": "Applicant must be a resident of the village (Gram Panchayat) to be eligible for NREGA job card.",
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Bank Passbook / Account Details",
                "reason": "Wages under NREGA (minimum ₹255/day) are transferred directly to bank or post-office account.",
            },
        ],
        "key_fields": [
            "applicant_name", "father_or_husband_name", "village_name",
            "gram_panchayat", "block", "district", "state",
            "category_sc_st_obc_general", "household_head_name",
            "number_of_adult_members", "aadhaar_number", "bank_account_number",
            "bank_name", "ifsc_code",
        ],
        "reasoning_checks": [
            "Applicant must be an adult (18+ years) resident of the applying Gram Panchayat.",
            "Only one Job Card is issued per household; additional household members are added to the same card.",
            "Aadhaar number must pass Verhoeff checksum validation.",
        ],
        "aliases": [
            "nrega job card", "mgnrega application", "job card application",
            "mahatma gandhi national rural employment", "nregs registration",
        ],
    },

    "PM_KISAN": {
        "form_type":    "PM_KISAN",
        "display_name": "PM Kisan Samman Nidhi: Farmer Beneficiary Registration Form",
        "tier":         1,
        "domain":       "Government",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card",
                "reason": "Mandatory for PM-KISAN DBT; ₹6000/year benefit transferred only to Aadhaar-seeded bank account.",
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Bank Account Passbook",
                "reason": "Instalment of ₹2000 per quarter is credited directly via PFMS to the registered bank account.",
            },
            {
                "doc_type":     "property_doc",
                "display_name": "Land Record / Khasra-Khatauni Document",
                "reason": (
                    "PM-KISAN is limited to farmer families owning cultivable land; "
                    "land ownership must be verified through Khasra/Khatauni or Patta documents."
                ),
            },
        ],
        "key_fields": [
            "farmer_name", "father_name", "category_sc_st_general",
            "aadhaar_number", "bank_account_number", "ifsc_code", "bank_name",
            "survey_khasra_no", "khatauni_number", "area_hectares",
            "village", "tehsil", "district", "state",
            "mobile_number",
        ],
        "reasoning_checks": [
            "Aadhaar number must be 12 digits and pass Verhoeff checksum.",
            "Only small and marginal farmers owning less than 2 hectares are eligible.",
            "Retired/current government employees, income tax payers, and professionals are excluded.",
            "IFSC must be 11 characters in format: 4 letters + 0 + 6 alphanumeric.",
        ],
        "aliases": [
            "pm kisan", "pm-kisan", "pm kisan samman nidhi", "kisan registration",
            "farmer benefit registration", "pm kisan beneficiary",
        ],
    },

    "EMPLOYEE_PENSION_EPS_10C": {
        "form_type":    "EMPLOYEE_PENSION_EPS_10C",
        "display_name": "EPF Form 10C: EPS (Employee Pension Scheme) Withdrawal / Scheme Certificate",
        "tier":         2,
        "domain":       "Labour",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card",
                "reason": "EPFO mandates Aadhaar-seeded UAN for processing pension withdrawal claims online.",
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Bank Account Passbook / Cancelled Cheque",
                "reason": "Withdrawal proceeds are credited directly to the IFSC-linked bank account post verification.",
            },
            {
                "doc_type":     "pan",
                "display_name": "PAN Card",
                "reason": (
                    "TDS at 10% is deducted on pension withdrawal if total credit exceeds ₹50,000 "
                    "and service is less than 5 years; PAN prevents maximum marginal rate deduction."
                ),
            },
        ],
        "key_fields": [
            "member_name", "uan_number", "epf_account_number",
            "date_of_birth", "date_of_joining", "date_of_leaving",
            "reason_for_leaving", "years_of_pensionable_service",
            "bank_account_number", "ifsc_code", "bank_name",
            "pan", "aadhaar_number", "claim_type_withdrawal_or_certificate",
        ],
        "reasoning_checks": [
            "UAN must be 12 digits.",
            "Form 10C is for EPS pension; use Form 19 for EPF PF withdrawal.",
            "If service < 10 years: member may withdraw EPS contributions or opt for scheme certificate.",
            "If service ≥ 10 years: only scheme certificate (pension at age 58) can be issued, no withdrawal.",
            "Date of leaving must be at least 2 months before claim submission date.",
        ],
        "aliases": [
            "eps withdrawal form 10c", "employee pension scheme form 10c",
            "employee pension scheme withdrawal", "pension scheme certificate",
            "eps withdrawal", "form 10c scheme certificate", "eps 10c",
            "epf form 10c", "employee pension scheme",
        ],
    },

    "VEHICLE_TRANSFER": {
        "form_type":    "VEHICLE_TRANSFER",
        "display_name": "Form 29/30: Transfer of Ownership of Motor Vehicle (RTO)",
        "tier":         2,
        "domain":       "Transport",
        "required_docs": [
            {
                "doc_type":     "vehicle_doc",
                "display_name": "Original Registration Certificate (RC)",
                "reason": "RC is the primary ownership document; transfer cannot proceed without it per Motor Vehicles Act.",
            },
            {
                "doc_type":     "poi_doc",
                "display_name": "Proof of Identity of Seller & Buyer",
                "reason": "Both seller and buyer identity verification required by RTO under MVA Section 50.",
            },
            {
                "doc_type":     "poa_doc",
                "display_name": "Proof of Address of Buyer",
                "reason": "New registration address (address of buyer) is required for updated RC issuance.",
            },
            {
                "doc_type":     "policy_doc",
                "display_name": "Valid Insurance Certificate",
                "reason": (
                    "Valid 3rd party motor insurance is mandatory at the time of transfer "
                    "under Motor Vehicles Act 1988."
                ),
            },
        ],
        "key_fields": [
            "vehicle_registration_number", "chassis_number", "engine_number",
            "seller_name", "seller_address", "seller_signature",
            "buyer_name", "buyer_address", "buyer_mobile",
            "date_of_sale", "sale_consideration",
            "hypothecation_status", "rto_office_code",
        ],
        "reasoning_checks": [
            "Registration number must follow Indian format: 2 letters + 2 digits + 4 digits/letters.",
            "Transfer must be reported to RTO within 14 days of delivery (Form 29 by seller, Form 30 by buyer).",
            "Insurance transfer must also be notified to insurer within 14 days.",
        ],
        "aliases": [
            "vehicle transfer", "form 29 30", "rto ownership transfer",
            "motor vehicle transfer", "rc transfer", "vehicle ownership change",
            "form 29", "form 30", "rto form 29",
        ],
    },

    "SCHOLARSHIP_APPLICATION": {
        "form_type":    "SCHOLARSHIP_APPLICATION",
        "display_name": "National Scholarship Portal (NSP) Application / State Merit Scholarship",
        "tier":         2,
        "domain":       "Education",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card",
                "reason": "NSP mandates Aadhaar-based authentication; scholarship amount is DBT-credited to Aadhaar-seeded account.",
            },
            {
                "doc_type":     "income_certificate",
                "display_name": "Family Income Certificate (from Tahsildar / SDM)",
                "reason": (
                    "Most state and central scholarship schemes are income-restricted; "
                    "certificate from authorised revenue officer must not be older than 6 months."
                ),
            },
            {
                "doc_type":     "academic_transcripts",
                "display_name": "Previous Year Marksheet / Qualifying Exam Certificate",
                "reason": "Merit-based eligibility requires minimum marks threshold (usually 50-60%) from previous examination.",
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Bank Passbook / Account Details",
                "reason": "Scholarship disbursement is transferred directly to student's bank account via PFMS.",
            },
        ],
        "key_fields": [
            "applicant_name", "date_of_birth", "aadhaar_number",
            "category_sc_st_obc_ews_general", "gender",
            "institution_name", "course_name", "academic_year",
            "previous_year_percentage", "annual_family_income",
            "bank_account_number", "ifsc_code",
            "father_name", "mother_name", "mobile_number", "email",
        ],
        "reasoning_checks": [
            "Aadhaar number must pass Verhoeff checksum validation.",
            "Annual income limits vary by scheme; Pre-matric: ₹2.5 lakh, Post-matric: ₹2.5-3.5 lakh.",
            "Age limit: NSP typically 18-30 years; verify per specific scheme.",
            "Institution must be recognised and registered on NSP portal.",
        ],
        "aliases": [
            "scholarship application", "nsp scholarship", "national scholarship portal",
            "post matric scholarship", "pre matric scholarship",
            "merit scholarship", "state scholarship", "central sector scholarship",
        ],
    },

    "DOMICILE_CERTIFICATE": {
        "form_type":    "DOMICILE_CERTIFICATE",
        "display_name": "Application for Domicile / Nativity / Residence Certificate (State Revenue Dept)",
        "tier":         1,
        "domain":       "Government",
        "required_docs": [
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card",
                "reason": "Aadhaar serves as primary residence-linked identity proof for domicile verification.",
            },
            {
                "doc_type":     "poa_doc",
                "display_name": "Proof of Residence (Utility bill, Ration card, Voter ID)",
                "reason": (
                    "Continuous residence proof for the specified period (usually 5-15 years depending on state) "
                    "is the key eligibility criterion for domicile certificate issuance."
                ),
            },
            {
                "doc_type":     "dob_doc",
                "display_name": "Date of Birth Proof (Birth Certificate / School Certificate)",
                "reason": "Applicant's date of birth is required to establish their age and residence since birth where applicable.",
            },
            {
                "doc_type":     "pan",
                "display_name": "PAN Card (for identity corroboration)",
                "reason": "PAN is accepted as secondary identity corroboration in most states' domicile verification process.",
            },
        ],
        "key_fields": [
            "applicant_name", "father_or_husband_name", "date_of_birth",
            "permanent_address", "taluka", "district", "state",
            "years_of_residence", "purpose_of_certificate",
            "aadhaar_number", "mobile_number",
        ],
        "reasoning_checks": [
            "Residence period requirement varies by state (typically 5-15 consecutive years).",
            "Certificate is issued by Tehsildar / SDM / Revenue Officer at district level.",
            "Purpose field must match intended use: education, employment, government schemes.",
            "Address in application must match address in proof documents.",
        ],
        "aliases": [
            "domicile certificate", "nativity certificate", "residence certificate",
            "permanent residence certificate", "state domicile",
            "local domicile application", "domicile application form",
        ],
    },

    "ITR_FORM_1": {
        "form_type":    "ITR_FORM_1",
        "display_name": "ITR-1 (SAHAJ): Income Tax Return for Individuals (Salary / One House Property)",
        "tier":         1,
        "domain":       "Income Tax",
        "required_docs": [
            {
                "doc_type":     "form_16",
                "display_name": "Form 16 / Salary Certificate",
                "reason": "Provides employer breakdown of gross salary, perquisites, standard deductions, and TDS deducted under Section 192.",
            },
            {
                "doc_type":     "pan",
                "display_name": "Permanent Account Number (PAN) Card",
                "reason": "Mandatory primary identifier for Income Tax e-filing and assessment with the Income Tax Department.",
            },
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card",
                "reason": "Section 139AA mandates linking and quoting Aadhaar for filing income tax returns.",
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Bank Account Statements / Interest Certificates",
                "reason": "Required to report savings account interest (Section 80TTA), FD interest, and pre-validate refund bank account.",
            },
            {
                "doc_type":     "form_26as_ais",
                "display_name": "Form 26AS / Annual Information Statement (AIS)",
                "reason": "Verifies total tax deducted at source (TDS/TCS) against tax credits recorded by the Income Tax Department.",
            },
        ],
        "key_fields": [
            "pan", "aadhaar_number", "first_name", "middle_name", "last_name",
            "full_name", "dob", "mobile", "email", "address", "pincode",
            "employer_category", "filing_section", "opted_new_regime",
            "gross_salary", "standard_deduction", "income_from_salary",
            "income_from_one_house_property", "income_from_other_sources",
            "gross_total_income", "deduction_80c", "deduction_80d",
            "deduction_80tta", "total_deductions", "total_income",
            "total_tax_payable", "tds_claimed", "tcs_claimed",
            "self_assessment_tax_paid", "net_tax_payable_or_refund",
            "bank_account_number", "ifsc_code", "bank_name",
        ],
        "reasoning_checks": [
            "Applicable only to resident individuals with total income up to ₹50 Lakhs from Salary, One House Property, and Other Sources.",
            "Cannot be used by an individual who is a Director in a company or has invested in unlisted equity shares.",
            "Cannot be used if individual has agricultural income exceeding ₹5,000.",
            "Aadhaar number must be linked with PAN per Section 139AA.",
        ],
        "aliases": [
            "itr 1", "itr-1", "sahaj", "itr form 1", "income tax return 1",
            "form itr 1", "itr1", "sahaj form", "itr 1 sahaj",
            "income tax return for individuals (salary",
        ],
    },

    "ITR_FORM_4": {
        "form_type":    "ITR_FORM_4",
        "display_name": "ITR-4 (SUGAM): Presumptive Business & Professional Income Tax Return",
        "tier":         2,
        "domain":       "Income Tax",
        "required_docs": [
            {
                "doc_type":     "pan",
                "display_name": "Permanent Account Number (PAN) Card",
                "reason": "Mandatory primary tax identifier for presumptive tax assessment under Sections 44AD, 44ADA, and 44AE.",
            },
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card",
                "reason": "Mandatory quoting and linkage under Section 139AA for e-filing tax returns.",
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Bank Passbooks / Current & Savings Account Statements",
                "reason": "Verifies gross digital receipts (6% presumptive rate) vs non-digital receipts (8% presumptive rate) and bank balances.",
            },
            {
                "doc_type":     "form_26as_ais",
                "display_name": "Form 26AS / AIS / TIS",
                "reason": "Cross-verifies business/professional TDS deductions (Section 194C, 194J, 194H) and advance tax payments.",
            },
            {
                "doc_type":     "turnover_summary",
                "display_name": "Gross Turnover / Gross Professional Receipts Summary",
                "reason": "Required to declare presumptive net profit under Section 44AD (business) or 44ADA (professions).",
            },
        ],
        "key_fields": [
            "pan", "aadhaar_number", "full_name", "business_name",
            "business_nature_code", "dob", "mobile", "email", "address", "pincode",
            "gross_turnover_digital", "gross_turnover_cash", "total_gross_turnover",
            "presumptive_income_44ad", "gross_receipts_44ada", "presumptive_income_44ada",
            "salary_income", "house_property_income", "other_sources_income",
            "gross_total_income", "chapter_via_deductions", "total_taxable_income",
            "total_tax_liability", "tds_claimed", "advance_tax_paid", "balance_tax_or_refund",
            "sundry_debtors", "sundry_creditors", "stock_in_trade", "cash_balance",
            "bank_account_number", "ifsc_code",
        ],
        "reasoning_checks": [
            "Applicable for resident individuals, HUFs, and partnership firms with total turnover up to ₹2 Crores (₹3 Cr for 95% digital) under 44AD, or ₹50 Lakhs (₹75 Lakhs digital) under 44ADA.",
            "Total income must not exceed ₹50 Lakhs.",
            "Cannot be used if assessee has capital gains or foreign assets.",
        ],
        "aliases": [
            "itr 4", "itr-4", "sugam", "itr form 4", "income tax return 4",
            "form itr 4", "itr4", "sugam form", "itr 4 sugam",
            "presumptive tax return",
        ],
    },

    "ITR_FORM_5": {
        "form_type":    "ITR_FORM_5",
        "display_name": "ITR-5: Income Tax Return for Firms, LLPs, AOPs, BOIs, and Estates",
        "tier":         3,
        "domain":       "Income Tax",
        "required_docs": [
            {
                "doc_type":     "pan",
                "display_name": "Entity PAN Card & Partner/Designated Partner PAN",
                "reason": "Mandatory entity identifier and authentication for LLPs, partnership firms, and associations.",
            },
            {
                "doc_type":     "financial_statements",
                "display_name": "Audited / Final Balance Sheet & Profit and Loss Account",
                "reason": "Provides book profit, partners' capital accounts, remuneration, interest, and depreciation schedules.",
            },
            {
                "doc_type":     "partnership_deed_llp_agreement",
                "display_name": "Partnership Deed / LLP Agreement with Profit-Sharing Ratio",
                "reason": "Confirms partner profit-sharing ratios, authorized partner salary, and interest on capital under Section 40(b).",
            },
            {
                "doc_type":     "tax_audit_report",
                "display_name": "Tax Audit Report (Form 3CA/3CB and Form 3CD)",
                "reason": "Mandatory under Section 44AB if turnover exceeds the prescribed threshold (₹1 Crore / ₹10 Crore digital).",
            },
            {
                "doc_type":     "form_26as_ais",
                "display_name": "Form 26AS / AIS for Firm / LLP",
                "reason": "Validates entity-level TDS credits, TCS credits, and advance tax payments.",
            },
        ],
        "key_fields": [
            "entity_pan", "entity_name", "date_of_incorporation_formation",
            "constitution_type", "registered_office_address", "managing_partner_name",
            "managing_partner_pan", "audit_applicable_44ab", "auditor_name",
            "auditor_membership_no", "gross_turnover", "net_profit_per_pnl",
            "partners_remuneration_40b", "partners_interest_on_capital",
            "depreciation_allowable_it_act", "business_income", "capital_gains",
            "income_from_other_sources", "gross_total_income", "deductions_chapter_via",
            "total_taxable_income", "tax_at_normal_rates", "alternate_minimum_tax_amt",
            "tds_credit", "advance_tax", "self_assessment_tax", "net_tax_payable_or_refundable",
            "bank_account_number", "ifsc_code",
        ],
        "reasoning_checks": [
            "Applicable to Firms, LLPs, AOPs, BOIs, Artificial Juridical Persons, and Estates of Deceased / Insolvents.",
            "Cannot be used by an Individual, HUF, Company, or entities filing under ITR-7.",
            "Digital Signature Certificate (DSC) is mandatory for LLPs and audit-applicable firms.",
        ],
        "aliases": [
            "itr 5", "itr-5", "itr form 5", "income tax return 5",
            "form itr 5", "itr5", "llp tax return", "partnership firm income tax return",
            "firm itr", "llp itr", "itr-5 (income tax return 5)", "itr 5 (income tax return 5)",
        ],
    },

    "ITR_FORM_3": {
        "form_type":    "ITR_FORM_3",
        "display_name": "ITR-3: Income Tax Return for Individuals & HUFs Having Income from Business / Profession",
        "tier":         2,
        "domain":       "Income Tax",
        "required_docs": [
            {
                "doc_type":     "pan",
                "display_name": "Permanent Account Number (PAN) Card",
                "reason": "Mandatory primary tax identifier for Individual / HUF business assessment under the Income Tax Act.",
            },
            {
                "doc_type":     "aadhaar",
                "display_name": "Aadhaar Card (Linked with Mobile)",
                "reason": "Mandatory linkage and e-verification under Section 139AA of the Income Tax Act.",
            },
            {
                "doc_type":     "audited_pnl_balance_sheet",
                "display_name": "Audited Profit & Loss (P&L) Account and Balance Sheet",
                "reason": "Statutory basis for computing proprietary business profits, capital accounts, drawings, and tax liability.",
            },
            {
                "doc_type":     "form_26as_ais",
                "display_name": "Form 26AS, Tax Credit Statement & Annual Information Statement (AIS)",
                "reason": "Cross-verifies business TDS/TCS credits, advance tax deposits, and high-value financial transactions (SFT).",
            },
            {
                "doc_type":     "bank_statement",
                "display_name": "Bank Account Statements (with Active IFSC Codes)",
                "reason": "Required to report all active operational and savings accounts and validate refund destination accounts.",
            },
            {
                "doc_type":     "gst_returns",
                "display_name": "GST Returns (GSTR-1 & GSTR-3B Matching Documentation)",
                "reason": "Mandatory reporting of annual gross turnover and reconciliation with GST portal filings.",
            },
            {
                "doc_type":     "fixed_asset_register",
                "display_name": "Fixed Asset Register & Depreciation Schedule",
                "reason": "Required for statutory calculation of allowable depreciation under Section 32 of the Income Tax Act.",
            },
        ],
        "key_fields": [
            "pan", "aadhaar_number", "full_name", "business_name", "nature_of_business_code",
            "audit_applicable_sec_44ab", "auditor_name", "auditor_membership_no", "udin",
            "gross_turnover", "gross_profit", "net_profit_as_per_pnl", "depreciation_claimed",
            "business_income", "salary_income", "house_property_income", "capital_gains",
            "other_sources_income", "gross_total_income", "chapter_via_deductions",
            "total_taxable_income", "advance_tax_paid", "tds_claimed", "tcs_claimed",
            "self_assessment_tax", "balance_tax_or_refund", "bank_account_number", "ifsc_code",
        ],
        "reasoning_checks": [
            "Applicable only to Individuals and HUFs carrying on a proprietary business or profession.",
            "Cannot be used by companies, partnership firms, or trusts.",
            "Tax audit under Section 44AB is mandatory if gross business turnover exceeds ₹1 Crore (₹10 Crores for 95% digital transactions).",
        ],
        "aliases": [
            "itr 3", "itr-3", "itr form 3", "income tax return 3", "form itr 3",
            "itr3", "proprietary business tax return", "itr-3 (income tax return 3)",
            "business itr 3",
        ],
    },

    "FORM_SPICE_PLUS_INC32": {
        "form_type":    "FORM_SPICE_PLUS_INC32",
        "display_name": "Form SPICe+ (INC-32): Integrated Company Incorporation Application (MCA)",
        "tier":         1,
        "domain":       "Corporate Affairs",
        "required_docs": [
            {
                "doc_type":     "director_identity_proof",
                "display_name": "PAN, Aadhaar & Photographs of All Directors / Subscribers",
                "reason": "Mandatory identity and residential verification for DIN allotment and company subscriber KYC.",
            },
            {
                "doc_type":     "digital_signature_certificate",
                "display_name": "Digital Signature Certificates (DSC Class 3) of Promoters",
                "reason": "Required for statutory electronic signing of incorporation documents on the MCA V3 portal.",
            },
            {
                "doc_type":     "registered_office_proof",
                "display_name": "Proof of Registered Office Address (Conveyance / Sale Deed or Rent Agreement)",
                "reason": "Statutory proof under Section 12 of the Companies Act, 2013 establishing corporate domicile.",
            },
            {
                "doc_type":     "premises_utility_bill",
                "display_name": "Utility Bill for Business Premises (Electricity/Gas/Water < 2 Months)",
                "reason": "Verifies physical existence and active utility connection of the proposed registered office.",
            },
            {
                "doc_type":     "owner_noc",
                "display_name": "No Objection Certificate (NOC) from Property Owner",
                "reason": "Authorizes the company to use the owner's premises as its registered corporate office.",
            },
            {
                "doc_type":     "moa_aoa_draft",
                "display_name": "Draft Articles of Association (AoA) and Memorandum of Association (MoA)",
                "reason": "Constitutional charter defining the company's authorized objects, share capital, and internal rules.",
            },
        ],
        "key_fields": [
            "proposed_company_name", "company_type", "state_roc_jurisdiction",
            "authorized_capital", "paid_up_capital", "number_of_directors",
            "director_1_name", "director_1_pan", "director_1_din",
            "director_2_name", "director_2_pan", "director_2_din",
            "registered_office_address", "pincode", "utility_bill_consumer_number",
            "main_business_activity_nic_code", "pan_tan_ao_code", "bank_name_preference",
        ],
        "reasoning_checks": [
            "At least one director must be a resident of India (stayed in India for >= 182 days in the previous financial year).",
            "Utility bill for registered office must not be older than two months from the date of filing.",
            "Proposed company name must comply with MCA name reservation guidelines and not infringe existing trademarks.",
        ],
        "aliases": [
            "form spice+ (inc-32)", "form spice+", "spice+", "spice plus",
            "inc-32", "form inc-32", "spice+ inc-32", "company incorporation form",
            "mca spice plus", "form spice plus",
        ],
    },

    "UPSC_DAF_2": {
        "form_type":    "UPSC_DAF_2",
        "display_name": "UPSC DAF-II: Detailed Application Form 2 (Civil Services Interview / Personality Test)",
        "tier":         1,
        "domain":       "Civil Services / UPSC",
        "required_docs": [
            {
                "doc_type":     "matriculation_certificate",
                "display_name": "Matriculation / Class 10th Certificate",
                "reason": "Constitutes the sole admissible legal proof of date of birth and parentage under UPSC examination rules.",
            },
            {
                "doc_type":     "graduation_degree_marksheet",
                "display_name": "Graduation Degree Certificate & Cumulative Semester Mark Sheets",
                "reason": "Proves the candidate possesses the minimum qualifying bachelor's degree from a recognized university.",
            },
            {
                "doc_type":     "caste_category_certificate",
                "display_name": "Category / Caste Certificates (SC/ST/OBC-NCL/EWS/PwBD Annexures)",
                "reason": "Statutory verification of reservation eligibility issued in the mandated Central Government format.",
            },
            {
                "doc_type":     "government_service_noc",
                "display_name": "No Objection Certificate (NOC) / Cadre Clearance",
                "reason": "Mandatory for candidates currently employed in permanent government or PSU positions.",
            },
            {
                "doc_type":     "scanned_photo_signature",
                "display_name": "Scanned Signature and Specifications-Compliant Photograph",
                "reason": "Biometric verification required for entry and identity confirmation at the UPSC interview board.",
            },
            {
                "doc_type":     "service_cadre_profile_certificates",
                "display_name": "Supportive Certificates for Achievements, Hobbies & Sports Profiles",
                "reason": "Validates extracurricular claims, leadership positions, prizes, and NCC credentials stated in DAF-II.",
            },
        ],
        "key_fields": [
            "roll_number", "candidate_full_name", "dob", "gender", "marital_status",
            "father_name", "mother_name", "state_of_domicile", "permanent_address",
            "cadre_preference_zone_1", "cadre_preference_zone_2", "cadre_preference_zone_3",
            "service_preference_ias", "service_preference_ips", "service_preference_ifs",
            "service_preference_irs", "graduation_degree", "university_name",
            "aggregate_percentage", "hobbies_interests", "sports_ncc_achievements",
            "govt_employment_designation", "annual_family_income",
        ],
        "reasoning_checks": [
            "Candidate must have qualified the Civil Services (Main) written examination for the current examination cycle.",
            "Zone and cadre preferences cannot be altered once submitted online.",
            "OBC Non-Creamy Layer / EWS certificates must be valid for the relevant financial year of examination.",
        ],
        "aliases": [
            "upsc daf-ii (detailed application form 2)", "upsc daf-ii", "upsc daf 2",
            "daf-ii", "daf 2", "detailed application form 2", "upsc daf",
            "upsc civil services interview form", "civil services daf 2",
        ],
    },

    "FORM_AOC_4": {
        "form_type":    "FORM_AOC_4",
        "display_name": "Form AOC-4: Annual Filing of Corporate Financial Statements to ROC (MCA)",
        "tier":         2,
        "domain":       "Corporate Affairs",
        "required_docs": [
            {
                "doc_type":     "audited_balance_sheet_pnl",
                "display_name": "Authenticated Balance Sheet and Profit and Loss Statement",
                "reason": "Mandatory annual financial statement disclosure required under Section 137 of the Companies Act, 2013.",
            },
            {
                "doc_type":     "auditors_board_report",
                "display_name": "Statutory Auditor's Report and Board of Directors' Report",
                "reason": "Contains independent audit opinions, CARO disclosures, and directors' statutory responsibility statements.",
            },
            {
                "doc_type":     "cash_flow_statement",
                "display_name": "Cash Flow Statement and Explicit Notes to Accounts",
                "reason": "Mandatory accounting disclosure detailing operational, investing, and financing cash flows.",
            },
            {
                "doc_type":     "subsidiaries_statement_aoc1",
                "display_name": "Statement of Subsidiaries / Associates in Form AOC-1",
                "reason": "Summarizes financial position of subsidiaries and joint ventures per Section 129(3).",
            },
            {
                "doc_type":     "csr_report",
                "display_name": "Corporate Social Responsibility (CSR) Policy & Spending Report",
                "reason": "Mandatory compliance filing under Section 135 detailing mandatory 2% CSR expenditure.",
            },
            {
                "doc_type":     "director_auditor_dsc",
                "display_name": "Digital Signature Certificates (DSC) of Director & Practicing Professional",
                "reason": "Required for statutory electronic authentication and CA/CS certification on the MCA portal.",
            },
        ],
        "key_fields": [
            "cin", "company_name", "registered_office", "financial_year_start",
            "financial_year_end", "date_of_agm", "authorized_capital", "paid_up_capital",
            "gross_turnover", "net_profit_before_tax", "profit_after_tax", "net_worth",
            "total_assets", "total_liabilities", "auditor_name", "auditor_firm_registration_no",
            "auditor_membership_no", "udin", "din_signing_director", "csr_spent_amount",
        ],
        "reasoning_checks": [
            "Must be filed within 30 days from the date of the Annual General Meeting (AGM).",
            "Auditor must be an active member of ICAI and provide a valid Unique Document Identification Number (UDIN).",
            "Balance sheet figures must strictly reconcile with the audited annual accounts.",
        ],
        "aliases": [
            "form aoc-4", "aoc-4", "aoc 4", "form aoc 4", "aoc4",
            "roc financial statements", "annual financial filing mca",
        ],
    },

    "FORM_3CD": {
        "form_type":    "FORM_3CD",
        "display_name": "Form 3CD: Statement of Particulars for Tax Audit under Section 44AB (Income Tax)",
        "tier":         2,
        "domain":       "Income Tax",
        "required_docs": [
            {
                "doc_type":     "trial_balance_ledgers",
                "display_name": "Complete Internal Trial Balance and General Ledger Printouts",
                "reason": "Foundational accounting records necessary for the auditor to verify debit/credit line particulars.",
            },
            {
                "doc_type":     "gst_reconciliation_statement",
                "display_name": "GST Reconciliations Matched with the General Ledger",
                "reason": "Mandatory under Clause 44 of Form 3CD to report total expenditure with GST registered vs unregistered entities.",
            },
            {
                "doc_type":     "form_26as_sales_reconciliation",
                "display_name": "Form 26AS Matched Against Sales Invoices & Revenue",
                "reason": "Verifies that gross turnover declared in books of account tallies with TDS deducted by customers.",
            },
            {
                "doc_type":     "tds_returns_challans",
                "display_name": "Tax Deducted at Source (TDS) Statements and Deposit Challans",
                "reason": "Required under Clause 34 to verify compliance with TDS chapter and disallowances under Section 40(a)(ia).",
            },
            {
                "doc_type":     "foreign_exchange_manifest",
                "display_name": "Foreign Currency Transaction Manifests & Remittances",
                "reason": "Required under Clause 31/33 to disclose foreign remittances and transfer pricing transactions.",
            },
        ],
        "key_fields": [
            "assessee_name", "pan", "address", "previous_year", "assessment_year",
            "section_under_which_audit_conducted", "nature_of_business", "books_of_account_maintained",
            "method_of_accounting", "method_of_stock_valuation", "depreciation_allowable_sec_32",
            "section_40a_disallowances", "tds_deducted_and_deposited", "clause_44_gst_expenditure",
            "auditor_name", "auditor_membership_no", "udin",
        ],
        "reasoning_checks": [
            "Mandatory if business turnover exceeds ₹1 Crore (₹10 Crores for cash transactions <= 5%).",
            "Report must be digitally signed by a practicing Chartered Accountant with a valid UDIN.",
            "Must be uploaded on the Income Tax e-filing portal on or before September 30th of the assessment year.",
        ],
        "aliases": [
            "form 3cd (tax audit report)", "form 3cd", "3cd", "form 3cd tax audit",
            "tax audit report", "section 44ab audit report", "form 3cd statement",
        ],
    },

    "ITR_FORM_7": {
        "form_type":    "ITR_FORM_7",
        "display_name": "ITR-7: Income Tax Return for Trusts, Political Parties, Colleges & Research Entities",
        "tier":         3,
        "domain":       "Income Tax",
        "required_docs": [
            {
                "doc_type":     "trust_registration_certificate",
                "display_name": "Registration Certificates under Section 12A / 12AB / 10(23C)",
                "reason": "Proves statutory exemption eligibility as a public charitable/religious trust or educational institution.",
            },
            {
                "doc_type":     "audited_financial_ledgers",
                "display_name": "Audited Financial Ledgers & Voluntary Contribution Receipts",
                "reason": "Required to account for all anonymous, corpus, and general donations received during the financial year.",
            },
            {
                "doc_type":     "form_10b_10bb",
                "display_name": "Form 10B / 10BB Audit Reports",
                "reason": "Mandatory statutory audit report filed by a Chartered Accountant prior to filing ITR-7.",
            },
            {
                "doc_type":     "corpus_donation_records",
                "display_name": "Corpus Donation Details & Investment Deployment Records",
                "reason": "Verifies that corpus donations and accumulated funds are invested in specified modes under Section 11(5).",
            },
            {
                "doc_type":     "pan_aadhaar",
                "display_name": "Entity PAN Card & Trustee Identification",
                "reason": "Mandatory entity tax identifier and managing trustee KYC for e-verification.",
            },
        ],
        "key_fields": [
            "entity_name", "entity_pan", "section_claimed_exemption", "12ab_urn_registration_no",
            "date_of_registration", "corpus_donations_received", "voluntary_contributions_general",
            "gross_receipts", "amount_applied_to_charitable_purposes", "percentage_applied_charitable",
            "accumulation_under_sec_11_2", "total_income_taxable", "tax_payable",
            "tds_tcs_claimed", "managing_trustee_name", "managing_trustee_pan",
        ],
        "reasoning_checks": [
            "At least 85% of trust income must be applied to charitable objectives in India to qualify for full exemption.",
            "Form 10B or 10BB audit report must be filed at least one month before the ITR-7 due date.",
            "Cannot claim exemption if investment of trust funds violates Section 13(1)(d).",
        ],
        "aliases": [
            "itr 7", "itr-7", "itr form 7", "income tax return 7", "itr-7 (income tax return 7)",
            "trust tax return", "political party tax return", "form itr 7", "itr7",
        ],
    },

    "FORM_MGT_7": {
        "form_type":    "FORM_MGT_7",
        "display_name": "Form MGT-7: Annual Return of Company to ROC (MCA)",
        "tier":         2,
        "domain":       "Corporate Affairs",
        "required_docs": [
            {
                "doc_type":     "shareholders_list_transfers",
                "display_name": "Updated List of Shareholders and Share Transfer Registers",
                "reason": "Statutory disclosure under Section 92 of Companies Act detailing equity/preference share ownership.",
            },
            {
                "doc_type":     "capital_structure_esop_details",
                "display_name": "Details of Stock Options (ESOPs), Capital Structure & Debentures",
                "reason": "Required to record changes in share capital, debenture issuances, and employee equity allotments.",
            },
            {
                "doc_type":     "agm_board_meeting_minutes",
                "display_name": "Minutes of the Annual General Meeting (AGM) and Board Meetings",
                "reason": "Evidences statutory meeting compliance, quorum validation, and director attendance records.",
            },
            {
                "doc_type":     "kmp_director_remuneration",
                "display_name": "Details of Directors' & Key Managerial Personnel (KMP) Remuneration",
                "reason": "Mandatory reporting of managerial compensation limits under Section 197 of Companies Act, 2013.",
            },
            {
                "doc_type":     "director_cs_dsc",
                "display_name": "Digital Signature Certificates (DSC) of Director and Company Secretary",
                "reason": "Required for statutory electronic filing and secretarial compliance certification on MCA.",
            },
        ],
        "key_fields": [
            "cin", "company_name", "registered_office", "financial_year_start",
            "financial_year_end", "date_of_agm", "principal_business_nic_code",
            "total_authorized_equity_shares", "total_issued_equity_shares",
            "promoter_shareholding_percentage", "public_shareholding_percentage",
            "number_of_board_meetings_held", "director_remuneration_total", "kmp_remuneration_total",
            "din_signing_director", "pcs_membership_number",
        ],
        "reasoning_checks": [
            "Must be filed with ROC within 60 days of the date of the Annual General Meeting (AGM).",
            "For listed and prescribed companies, MGT-7 must be certified by a practicing Company Secretary (PCS).",
            "Number of board meetings held must not have a gap exceeding 120 days between two consecutive meetings.",
        ],
        "aliases": [
            "form mgt-7 (annual return)", "form mgt-7", "mgt-7", "mgt 7",
            "form mgt 7", "mca annual return", "company annual return", "mgt7",
        ],
    },

    "FORM_FCGPR": {
        "form_type":    "FORM_FCGPR",
        "display_name": "Form FC-GPR: Foreign Collaboration General Permission Route (RBI FIRMS Portal)",
        "tier":         2,
        "domain":       "Foreign Exchange / RBI",
        "required_docs": [
            {
                "doc_type":     "firc_certificate",
                "display_name": "Foreign Inward Remittance Certificate (FIRC) / KYC from AD Bank",
                "reason": "Conclusive banking proof of receipt of inward foreign currency remittance for equity issuance.",
            },
            {
                "doc_type":     "overseas_kyc_report",
                "display_name": "Know Your Customer (KYC) Report Issued by Remitter's Overseas Bank",
                "reason": "Mandatory RBI AML/CFT compliance verification confirming identity of the foreign investor.",
            },
            {
                "doc_type":     "valuation_certificate",
                "display_name": "Valuation Certificate by Chartered Accountant / SEBI Merchant Banker",
                "reason": "Certifies that shares were issued at or above the fair market value determined by DCF method under FEMA.",
            },
            {
                "doc_type":     "board_resolution_share_allotment",
                "display_name": "Board Resolution Approving Share Allotment to Foreign Investor",
                "reason": "Authorizes the formal allotment of equity shares/convertible instruments to the non-resident investor.",
            },
            {
                "doc_type":     "company_incorporation_cs_cert",
                "display_name": "Practicing CS Certificate of Compliance with FDI Regulations",
                "reason": "Statutory certification that investment adheres to sectoral caps and automatic route conditions.",
            },
        ],
        "key_fields": [
            "cin", "company_name", "pan", "foreign_investor_name", "investor_country",
            "date_of_remittance", "firc_number", "amount_received_inr", "foreign_currency_value",
            "nature_of_instrument_equity_ccps", "number_of_shares_allotted", "face_value",
            "issue_price_per_share", "fair_value_per_share", "post_issue_foreign_holding_pct",
            "sectoral_cap_limit", "ad_bank_branch_ifsc",
        ],
        "reasoning_checks": [
            "Must be filed on RBI FIRMS portal within 30 days from the date of allotment of capital instruments.",
            "Issue price per share cannot be lower than the fair market value determined by the independent valuation report.",
            "Total foreign equity holding must remain within the permissible sectoral cap for the industry.",
        ],
        "aliases": [
            "form fcgpr", "fc-gpr", "fcgpr", "form fc-gpr", "rbi firms fcgpr",
            "fdi reporting form", "form fcgpr (foreign collaboration general permission route)",
            "foreign direct investment reporting",
        ],
    },

    "ENVIRONMENTAL_CLEARANCE_FORM_1_2": {
        "form_type":    "ENVIRONMENTAL_CLEARANCE_FORM_1_2",
        "display_name": "Form 1 & Form 2: Application for Prior Environmental Clearance (MoEFCC / PARIVESH)",
        "tier":         1,
        "domain":       "Environment & Ecology",
        "required_docs": [
            {
                "doc_type":     "pre_feasibility_report",
                "display_name": "Pre-Feasibility Project Report and Engineering Blueprints",
                "reason": "Provides project layout, technological processes, raw materials, and emission discharge estimates.",
            },
            {
                "doc_type":     "topography_shapefiles",
                "display_name": "Site Topography Maps and Digital Spatial Shapefiles (GIS / KML)",
                "reason": "Mandatory geospatial verification of plant boundary coordinates relative to forests and water bodies.",
            },
            {
                "doc_type":     "eia_baseline_data",
                "display_name": "Ecosystem Baseline Environmental Impact Assessment (EIA) Data",
                "reason": "Quantifies existing ambient air, water quality, soil characteristics, and biodiversity in project impact zone.",
            },
            {
                "doc_type":     "spcb_consent_to_establish",
                "display_name": "NOC / Consent to Establish (CTE) from State Pollution Control Board",
                "reason": "State-level environmental validation under the Water Act 1974 and Air Act 1981.",
            },
            {
                "doc_type":     "water_power_allocation_letters",
                "display_name": "Water Drawl and Power Grid Allocation Approval Letters",
                "reason": "Evidences statutory feasibility of utilities without depriving surrounding civic populations.",
            },
        ],
        "key_fields": [
            "project_name", "project_category_a_or_b", "parivesh_proposal_no",
            "project_location_state_district", "latitude_longitude_coordinates",
            "total_land_area_hectares", "built_up_area_sqm", "water_requirement_kld",
            "power_requirement_kva", "effluent_treatment_etp_capacity_kld",
            "hazardous_waste_quantity_tpa", "greenbelt_area_percentage", "estimated_project_cost_inr",
        ],
        "reasoning_checks": [
            "Category A projects must be submitted to Central MoEFCC Expert Appraisal Committee (EAC).",
            "Category B projects must be submitted to State Environment Impact Assessment Authority (SEIAA).",
            "Project site must not fall within 10 km of a National Park or Wildlife Sanctuary without NBWL clearance.",
        ],
        "aliases": [
            "form 1 & form 2", "form 1 & form 2 (environmental clearance application)",
            "environmental clearance form 1", "environmental clearance form 2",
            "parivesh form 1", "moefcc form 1", "ec application", "form 1 and form 2",
            "environmental clearance application",
        ],
    },

    "OCI_REGISTRATION": {
        "form_type":    "OCI_REGISTRATION",
        "display_name": "Form OCI Registration: Application for Overseas Citizenship of India Card",
        "tier":         1,
        "domain":       "Immigration & Home Affairs",
        "required_docs": [
            {
                "doc_type":     "foreign_passport",
                "display_name": "Current Foreign Passport Valid for Minimum 6 Months",
                "reason": "Establishes current foreign citizenship and travel document credentials under Citizenship Act, 1955.",
            },
            {
                "doc_type":     "indian_origin_proof",
                "display_name": "Proof of Indian Origin (Surrender Certificate of Indian Passport)",
                "reason": "Mandatory proof confirming formal renunciation of Indian citizenship and surrender of passport.",
            },
            {
                "doc_type":     "ancestral_documents",
                "display_name": "Parents' or Grandparents' Indian Passports / Ancestral Land Deeds",
                "reason": "Establishes lineal lineage to parents/grandparents who were eligible for Indian citizenship on 26/01/1950.",
            },
            {
                "doc_type":     "marriage_certificate",
                "display_name": "Registered Marriage Certificate (For Spouse-Based OCI Applications)",
                "reason": "Mandatory proof that marriage has been registered and subsisted for at least 2 continuous years.",
            },
            {
                "doc_type":     "applicant_photograph_signature",
                "display_name": "Digital Passport-Size Photograph & Signature (OCI Specs)",
                "reason": "Biometric photo and signature required for card printing and border immigration databases.",
            },
        ],
        "key_fields": [
            "applicant_full_name", "former_indian_name", "foreign_passport_number",
            "nationality", "dob", "place_of_birth", "father_full_name", "mother_full_name",
            "spouse_full_name", "basis_of_eligibility_self_parent_spouse",
            "surrender_certificate_number", "foreign_address", "current_occupation",
        ],
        "reasoning_checks": [
            "Applicant must not have ever been a citizen of Pakistan or Bangladesh.",
            "Surrender Certificate is mandatory if applicant was ever an Indian citizen holding an Indian passport.",
            "Foreign passport must have a minimum of 6 months remaining validity at the time of submission.",
        ],
        "aliases": [
            "form oci registration", "form oci registration (overseas citizenship of india)",
            "oci registration", "overseas citizenship of india", "form oci",
            "oci application", "oci card form", "oci card application",
        ],
    },

    "GSTR_9": {
        "form_type":    "GSTR_9",
        "display_name": "Form GSTR-9: Annual Goods and Services Tax (GST) Return",
        "tier":         2,
        "domain":       "GST / Indirect Taxes",
        "required_docs": [
            {
                "doc_type":     "consolidated_itc_gstr2b",
                "display_name": "Consolidated Input Tax Credit (ITC) Data Matching GSTR-2B",
                "reason": "Forms the basis for Table 8 reconciliation of auto-drafted ITC against actual credit claimed.",
            },
            {
                "doc_type":     "monthly_gstr1_gstr3b_filings",
                "display_name": "Monthly Filings of GSTR-1 and GSTR-3B Sheets",
                "reason": "Reconciles declared outward supplies in GSTR-1 with summary tax paid in GSTR-3B.",
            },
            {
                "doc_type":     "audited_annual_financials",
                "display_name": "Audited Financial Statements Matched to Central GST Portal Ledger",
                "reason": "Mandatory reconciliation of audited profit and loss revenue with aggregate turnover reported under GST.",
            },
            {
                "doc_type":     "hsn_summary_outward_inward",
                "display_name": "HSN-Wise Summary of Outward Supplies & Rate Reconciliations",
                "reason": "Statutory disclosure under Table 17 detailing 4-digit / 6-digit HSN codes and tax breakdown.",
            },
        ],
        "key_fields": [
            "gstin", "legal_name", "trade_name", "financial_year", "total_turnover",
            "taxable_outward_supplies", "b2b_supplies", "b2c_supplies", "zero_rated_exports",
            "total_itc_availed", "itc_reversed_rule_42_43", "net_itc_eligible",
            "tax_paid_in_cash", "tax_paid_through_itc", "late_fee_payable", "demands_refunds_claimed",
        ],
        "reasoning_checks": [
            "Mandatory for registered regular taxpayers having aggregate annual turnover exceeding ₹2 Crores.",
            "Outward supplies in GSTR-9 cannot be lower than total tax paid in monthly GSTR-3B filings.",
            "ITC claimed in Table 6 cannot exceed maximum eligible credit per Section 16(4).",
        ],
        "aliases": [
            "gstr-9 (gst annual return)", "gstr-9", "gstr 9", "gst annual return",
            "form gstr-9", "gstr9", "annual gst return", "form gstr 9",
        ],
    },

    "FSSAI_CENTRAL_LICENSE": {
        "form_type":    "FSSAI_CENTRAL_LICENSE",
        "display_name": "FSSAI Form B: Application for Central Food License (FSSAI FoSCoS)",
        "tier":         2,
        "domain":       "Food Safety & Hygiene",
        "required_docs": [
            {
                "doc_type":     "plant_blueprint_layout",
                "display_name": "Detailed Blueprint Layout Highlighting Food Production Zones",
                "reason": "Mandatory spatial inspection document verifying separation of processing, raw storage, and packing areas.",
            },
            {
                "doc_type":     "machinery_equipment_list",
                "display_name": "List of Active Machinery with Installed Horsepower Capacities",
                "reason": "Establishes total installed food production capacity per day to confirm Central Licensing threshold.",
            },
            {
                "doc_type":     "water_test_report",
                "display_name": "Water Testing Analysis Report Issued by NABL / Public Laboratory",
                "reason": "Validates that potable water used in food manufacturing conforms to IS 10500 drinking water parameters.",
            },
            {
                "doc_type":     "fsms_plan",
                "display_name": "Food Safety Management System (FSMS) Plan Checklist & HACCP Manual",
                "reason": "Mandatory under Section 31 of FSS Act, 2006 detailing hazard identification and food recall procedures.",
            },
            {
                "doc_type":     "authorized_signatory_kyc",
                "display_name": "Authorized Signatory Photo ID & Premises Possession Proof",
                "reason": "Establishes legal authority and operational title/lease for the manufacturing premises.",
            },
        ],
        "key_fields": [
            "food_business_operator_name", "premises_address", "state_district", "pincode",
            "kind_of_business_cob", "food_product_categories", "installed_capacity_mt_per_day",
            "connected_power_load_hp", "source_of_water", "technical_incharge_name",
            "technical_incharge_qualification", "turnover_projected_inr",
        ],
        "reasoning_checks": [
            "Central license is statutory for manufacturing units with production capacity > 2 MT/day or turnover > ₹20 Crores.",
            "Water testing report must be issued by a NABL-accredited or FSSAI-approved lab within the last 6 months.",
            "Technical in-charge must hold a degree in food technology, science, or dairy engineering.",
        ],
        "aliases": [
            "fssai central license application", "fssai central license", "fssai form b",
            "central food license", "foscos central license", "fssai manufacturer license",
            "central fssai license",
        ],
    },

    "VISA_APPLICATION_FORM_LONG_STAY": {
        "form_type":    "VISA_APPLICATION_FORM_LONG_STAY",
        "display_name": "Form VAF: Long Stay Visa Application Form (Employment / Student / Research)",
        "tier":         1,
        "domain":       "Immigration & Consular Affairs",
        "required_docs": [
            {
                "doc_type":     "valid_passport",
                "display_name": "Valid Passport with Adjacent Blank Pages & Minimum 12 Months Validity",
                "reason": "Primary sovereign travel document required for long-stay visa vignette endorsement.",
            },
            {
                "doc_type":     "employment_or_admission_contract",
                "display_name": "Official Employment Offer Contract or University Acceptance Letter",
                "reason": "Establishes legitimate occupational or academic grounds for extended territorial residence.",
            },
            {
                "doc_type":     "financial_sufficiency_bank_statements",
                "display_name": "Bank Statements Proving Financial Self-Sufficiency (Past 6 Months)",
                "reason": "Evidences adequate funds for maintenance and accommodation without relying on public welfare funds.",
            },
            {
                "doc_type":     "police_clearance_certificate",
                "display_name": "Police Clearance Certificate (PCC) Certifying Clean Records",
                "reason": "Mandatory statutory security screening verifying absence of criminal background or convictions.",
            },
            {
                "doc_type":     "medical_fitness_insurance",
                "display_name": "Medical Fitness Certificate & Comprehensive Health Insurance",
                "reason": "Guarantees medical screening against infectious diseases and coverage for hospitalization abroad.",
            },
        ],
        "key_fields": [
            "applicant_full_name", "nationality", "passport_number", "passport_issue_date",
            "passport_expiry_date", "visa_sub_category", "intended_stay_duration_months",
            "sponsor_employer_university_name", "sponsor_license_number", "intended_salary_inr",
            "accommodation_address_abroad", "pcc_issuing_authority", "bank_closing_balance",
        ],
        "reasoning_checks": [
            "Passport must possess at least two consecutive blank pages for visa affixation and border endorsements.",
            "Police Clearance Certificate must be issued within 6 months of visa submission date.",
            "Employment contracts must meet statutory minimum salary thresholds for foreign skilled personnel.",
        ],
        "aliases": [
            "form vaf (visa application form - long stay)", "form vaf", "vaf",
            "visa application form", "long stay visa form", "employment visa application",
            "student visa form vaf", "long duration visa form",
        ],
    },

    "DGCA_CPL_APPLICATION": {
        "form_type":    "DGCA_CPL_APPLICATION",
        "display_name": "DGCA CPL Application: Commercial Pilot License Certification Form (DGCA India)",
        "tier":         1,
        "domain":       "Aviation & Flight Safety",
        "required_docs": [
            {
                "doc_type":     "flight_pilot_logbook",
                "display_name": "Official Flight Pilot Logbook with Cross-Referenced Simulator & Flight Hours",
                "reason": "Mandatory flying log certified by CFI verifying completion of minimum 200 hours flight time under Aircraft Rules.",
            },
            {
                "doc_type":     "class_1_medical_fitness",
                "display_name": "Class 1 Medical Fitness Assessment by DGCA-Approved Doctors",
                "reason": "Statutory physical and mental fitness clearance under Rule 39B of the Aircraft Rules, 1937.",
            },
            {
                "doc_type":     "dgca_exam_scorecards",
                "display_name": "DGCA Theoretical Exam Result Scoreboards (Air Nav, Met, Regs)",
                "reason": "Validates successful completion of all statutory aeronautical knowledge examinations.",
            },
            {
                "doc_type":     "rtr_a_license",
                "display_name": "Radio Telephony License (RTR-A) Validation Certificate",
                "reason": "Mandatory aeronautical radio transmission certification issued by WPC Ministry of Communications.",
            },
            {
                "doc_type":     "educational_10_plus_2_marksheet",
                "display_name": "10+2 Certificate with Physics and Mathematics Verification",
                "reason": "Statutory prerequisite educational qualification for commercial pilot licensing in India.",
            },
        ],
        "key_fields": [
            "pilot_candidate_name", "dgca_computer_number", "dob", "class1_medical_file_number",
            "medical_validity_date", "flying_training_organization_fto", "total_flight_time_hours",
            "pilot_in_command_pic_hours", "solo_cross_country_hours", "instrument_time_hours",
            "night_flying_hours", "rtr_license_number", "skill_test_aircraft_type",
        ],
        "reasoning_checks": [
            "Candidate must have completed not less than 200 hours of flight time within the preceding 5 years.",
            "Class 1 medical assessment must be current and valid at the time of license issuance.",
            "RTR-A (Aero) license is mandatory before CPL can be endorsed by DGCA.",
        ],
        "aliases": [
            "dgca commercial pilot license (cpl) form", "dgca cpl form",
            "commercial pilot license (cpl) form", "dgca commercial pilot license form",
            "dgca cpl application", "cpl application form", "commercial pilot license form",
        ],
    },

    "INDUSTRIAL_LICENSE_APPLICATION": {
        "form_type":    "INDUSTRIAL_LICENSE_APPLICATION",
        "display_name": "Form IL: Industrial License Application under IDRA 1951 (DPIIT / NSWS)",
        "tier":         1,
        "domain":       "Industry & Commerce",
        "required_docs": [
            {
                "doc_type":     "plant_feasibility_safety_plan",
                "display_name": "Plant Feasibility Plan Highlighting Chemical / Safety Lines",
                "reason": "Mandatory safety blueprint for industries governed by compulsory licensing (explosives, aerospace, chemicals).",
            },
            {
                "doc_type":     "promoter_shareholding_chart",
                "display_name": "Promoter Shareholding Breakdown Charts & Incorporation Records",
                "reason": "Discloses ownership pattern, beneficial ownership, and foreign equity participation under Press Note 3.",
            },
            {
                "doc_type":     "infrastructure_allocation_letters",
                "display_name": "State-Level Infrastructure Allocations (Water & Power Grid Provisions)",
                "reason": "Confirms official state government allotment of industrial utility infrastructure for manufacturing.",
            },
            {
                "doc_type":     "land_possession_documents",
                "display_name": "Industrial Land Possession Deeds or Industrial Park Lease Allotment",
                "reason": "Confirms legal control and title of factory land outside prohibited urban municipal boundaries.",
            },
            {
                "doc_type":     "environmental_pre_clearance",
                "display_name": "Zoning & Municipal Environmental Clearance Consents",
                "reason": "Verifies that the factory location adheres to spatial urban master plans and pollution zoning.",
            },
        ],
        "key_fields": [
            "enterprise_name", "constitution_type", "pan", "registered_office",
            "plant_location_district_state", "scheduled_industry_item", "proposed_annual_production_capacity",
            "foreign_equity_percentage", "cif_value_imported_capital_goods", "power_requirement_kw",
            "water_requirement_kld", "proposed_employment_headcount", "project_investment_crores",
        ],
        "reasoning_checks": [
            "Compulsory licensing applies to defence equipment, aerospace, hazardous chemicals, and industrial explosives.",
            "Industrial location must be outside 25 km of urban agglomerations having population > 10 lakhs unless situated in a notified industrial area.",
            "FDI approval must be secured if foreign investment originates from land-border sharing nations.",
        ],
        "aliases": [
            "industrial license application (il)", "industrial license application",
            "form il", "industrial license form", "idra license form",
            "dpiit industrial license", "industrial manufacturing license",
        ],
    },

    "ITR_FORM_6": {
        "form_type":    "ITR_FORM_6",
        "display_name": "ITR-6: Income Tax Return for Companies (Corporate Tax Return)",
        "tier":         2,
        "domain":       "Income Tax",
        "required_docs": [
            {
                "doc_type":     "audited_financials_tax_audit",
                "display_name": "Audited Financial Statements and Tax Audit Reports (Form 3CA / 3CD)",
                "reason": "Statutory foundation for computing company book profits, tax adjustments, and disallowances under Section 44AB.",
            },
            {
                "doc_type":     "transfer_pricing_form_3ceb",
                "display_name": "Transfer Pricing Audit Report (Form 3CEB) for International Transactions",
                "reason": "Mandatory under Section 92E reporting arm's length pricing for cross-border group transactions.",
            },
            {
                "doc_type":     "mat_computation_report",
                "display_name": "Minimum Alternate Tax (MAT) Computation Tracking Records (Sec 115JB)",
                "reason": "Statutory reconciliation of tax under normal provisions versus 15% MAT on adjusted book profits.",
            },
            {
                "doc_type":     "form_26as_ais",
                "display_name": "Form 26AS, AIS, and Advance Tax Payment Receipts",
                "reason": "Validates corporate tax deducted at source, TCS collections, and self-assessment tax paid into the treasury.",
            },
            {
                "doc_type":     "corporate_pan_dsc",
                "display_name": "Company PAN Card and Class 3 DSC of Principal Officer",
                "reason": "Required for statutory electronic authentication by the Managing Director under Section 140.",
            },
        ],
        "key_fields": [
            "cin", "company_pan", "company_name", "date_of_incorporation",
            "nature_of_business_code", "section_115baa_115bab_opted", "gross_revenue_operations",
            "pbt", "pat", "mat_payable_sec_115jb", "mat_credit_utilized", "capital_gains",
            "business_income", "gross_total_income", "deductions_chapter_via", "total_tax_payable",
            "advance_tax_paid", "tds_tcs_claimed", "balance_tax_or_refund", "din_signing_director",
        ],
        "reasoning_checks": [
            "Mandatory for all domestic and foreign companies not claiming exemption under Section 11 (charitable/religious companies).",
            "Filing must be performed strictly electronically using the Digital Signature Certificate (DSC) of the Managing Director.",
            "Transfer pricing report Form 3CEB must be filed one month prior to the ITR-6 due date.",
        ],
        "aliases": [
            "itr 6", "itr-6", "itr form 6", "income tax return 6", "itr-6 (income tax return 6)",
            "corporate income tax return", "company tax return", "form itr 6", "itr6",
        ],
    },

    "CUSTOMS_BAGGAGE_DECLARATION_FORM_1": {
        "form_type":    "CUSTOMS_BAGGAGE_DECLARATION_FORM_1",
        "display_name": "Customs Form I: Baggage Declaration Form for Incoming Passengers (CBIC India)",
        "tier":         1,
        "domain":       "Customs & CBIC",
        "required_docs": [
            {
                "doc_type":     "passport_immigration_stamps",
                "display_name": "International Passport with Arrival & Departure Immigration Stamps",
                "reason": "Establishes passenger identity, travel duration abroad, and qualification for duty-free allowances.",
            },
            {
                "doc_type":     "airway_bill_boarding_pass",
                "display_name": "Airway Bill, Lading Note, or Flight Ticket / Boarding Pass Receipts",
                "reason": "Confirms flight number, origin country, port of entry, and baggage tag registration.",
            },
            {
                "doc_type":     "itemized_valuation_manifest",
                "display_name": "Itemized Valuation Manifest of Assets & Commercial Articles",
                "reason": "Mandatory itemized declaration of all dutiable electronics, jewelry, and commercial samples.",
            },
            {
                "doc_type":     "currency_declaration_form",
                "display_name": "Foreign Currency Declaration Form (CDF)",
                "reason": "Mandatory under FEMA regulations if cash foreign currency exceeds USD 5,000 or aggregate USD 10,000.",
            },
        ],
        "key_fields": [
            "passenger_full_name", "nationality", "passport_number", "date_of_arrival",
            "flight_number_vessel", "port_of_arrival", "countries_visited_last_6_days",
            "dutiable_goods_description", "gold_silver_quantity_grams", "commercial_goods_declared_value",
            "foreign_currency_cash_value", "total_declared_value_inr", "customs_duty_assessed",
        ],
        "reasoning_checks": [
            "Gold bullion or jewelry duty concession is only available to passengers residing abroad for more than one year.",
            "Passengers carrying dutiable goods in excess of free allowance (₹50,000 for air passengers) must pay customs tariff.",
            "Any unaccompanied baggage must be declared at the red channel upon arrival.",
        ],
        "aliases": [
            "customs baggage declaration (form i)", "customs baggage declaration",
            "customs form 1", "customs form i", "baggage declaration form",
            "baggage declaration form i", "cbic baggage declaration",
        ],
    },

    "LLP_FORM_2": {
        "form_type":    "LLP_FORM_2",
        "display_name": "Form FiLLiP (LLP Form 2): Incorporation of Limited Liability Partnership (MCA)",
        "tier":         1,
        "domain":       "Corporate Affairs",
        "required_docs": [
            {
                "doc_type":     "partners_kyc_identity",
                "display_name": "Partners' Identity & Residential Proofs (PAN, Aadhaar, Passport)",
                "reason": "Mandatory identity and residential verification for DPIN allotment and LLP partner onboarding.",
            },
            {
                "doc_type":     "run_llp_name_approval",
                "display_name": "LLP Name Approval Letter (RUN-LLP Allotment)",
                "reason": "Confirms Central Registration Centre (CRC) reservation of the unique LLP name.",
            },
            {
                "doc_type":     "registered_office_proof_noc",
                "display_name": "Proof of Registered Office Address Alongside Owner NOC",
                "reason": "Evidences lawful possession and owner consent for the LLP's principal place of business.",
            },
            {
                "doc_type":     "partners_consent_dpin",
                "display_name": "Consent to Act as Designated Partner (Form 9) & DPIN Records",
                "reason": "Statutory consent under Section 7 of the Limited Liability Partnership Act, 2008.",
            },
            {
                "doc_type":     "draft_llp_agreement_terms",
                "display_name": "Draft Terms of Proposed LLP Agreement & Contribution Breakdown",
                "reason": "Specifies monetary capital contribution, profit-sharing ratio, and mutual rights of partners.",
            },
        ],
        "key_fields": [
            "proposed_llp_name", "srfn_run_llp", "business_activity_nic_code",
            "registered_office_address", "pincode", "total_partners_count",
            "designated_partner_1_name", "designated_partner_1_dpin", "designated_partner_1_contribution",
            "designated_partner_2_name", "designated_partner_2_dpin", "designated_partner_2_contribution",
            "total_monetary_contribution_inr", "certifying_professional_ca_cs_membership",
        ],
        "reasoning_checks": [
            "At least two designated partners are mandatory, with at least one designated partner resident in India.",
            "Registered office proof and utility bill must not be older than two months.",
            "Form FiLLiP must be certified by a practicing CA, CS, or Cost Accountant.",
        ],
        "aliases": [
            "form llp form 2 (llp incorporation document)", "form llp form 2",
            "llp form 2", "form llp 2", "fillip", "form fillip",
            "llp incorporation document", "llp incorporation form",
        ],
    },

    "FORM_16": {
        "form_type":    "FORM_16",
        "display_name": "Form 16: Certificate of Tax Deducted at Source (TDS) on Salary (Sec 203 Income Tax)",
        "tier":         1,
        "domain":       "Income Tax",
        "required_docs": [
            {
                "doc_type":     "monthly_salary_slips",
                "display_name": "Monthly Salary Slips from Employer",
                "reason": "Provides month-wise breakdown of basic pay, DA, HRA, special allowances, and provident fund deductions.",
            },
            {
                "doc_type":     "tax_saving_investment_proofs",
                "display_name": "Tax-Saving Investment Proofs (Chapter VI-A: 80C, 80D, 80E, 80G)",
                "reason": "Substantiates deductions claimed for insurance, PPF, tuition fees, health insurance, and NPS.",
            },
            {
                "doc_type":     "employer_employee_pan_aadhaar",
                "display_name": "PAN and Aadhaar Information for Both Employer and Employee",
                "reason": "Mandatory tax identifiers to correlate employer TDS deductions with employee income tax ledger.",
            },
            {
                "doc_type":     "form_24q_tds_challan_receipts",
                "display_name": "Quarterly Form 24Q TDS Challans and BSR Code Particulars",
                "reason": "Confirms quarterly deposit of salary tax deductions into the Central Government treasury account.",
            },
        ],
        "key_fields": [
            "employer_name", "employer_tan", "employer_pan", "employer_address",
            "employee_name", "employee_pan", "employee_aadhaar", "assessment_year",
            "period_from", "period_to", "gross_salary_sec_17_1", "perquisites_sec_17_2",
            "standard_deduction_sec_16_ia", "total_deductions_sec_16", "chapter_via_deductions_total",
            "taxable_salary_income", "total_tax_payable", "total_tds_deducted", "total_tds_deposited",
        ],
        "reasoning_checks": [
            "Part A must be generated and downloaded strictly through the TRACES portal with genuine TRACES watermark.",
            "Part B must contain detailed salary breakdown and annexure of Chapter VI-A deductions.",
            "Total TDS deposited across quarters must match total tax deducted from employee salary.",
        ],
        "aliases": [
            "form 16 (comprehensive allocation)", "form 16", "form-16",
            "salary certificate form 16", "tds certificate form 16", "form 16 part a part b",
            "form16", "form 16 salary certificate",
        ],
    },

    "FORM_56_IT_EXEMPTION": {
        "form_type":    "FORM_56_IT_EXEMPTION",
        "display_name": "Form 56 / 56D: Application for Income Tax Exemption for Educational / Medical Institutions (Sec 10(23C))",
        "tier":         2,
        "domain":       "Income Tax",
        "required_docs": [
            {
                "doc_type":     "trust_deed_moa",
                "display_name": "Trust Deed or Memorandum of Association Showing Institutional Goals",
                "reason": "Confirms that the institution is established solely for educational or medical philanthropy without profit motives.",
            },
            {
                "doc_type":     "three_year_audited_balance_sheets",
                "display_name": "Audited Balance Sheets Covering the Last 3 Financial Years",
                "reason": "Statutory audit trail verifying financial continuity, fee receipts, government grants, and capital expenditure.",
            },
            {
                "doc_type":     "charitable_activity_fund_utilization",
                "display_name": "Details of Past Activities & Utilization of Funds for Charitable Purposes",
                "reason": "Demonstrates actual application of institution revenues directly to education or public healthcare.",
            },
            {
                "doc_type":     "section_12ab_80g_orders",
                "display_name": "Previous Orders of Registration under Section 12AB / 80G",
                "reason": "Evidences prior tax exemption history and regulatory standing with the Income Tax Department.",
            },
            {
                "doc_type":     "governing_body_trustee_list",
                "display_name": "List of Trustees, Governing Body Members & Key Donors",
                "reason": "Verifies that institution management has not diverted funds to interested persons under Section 13(3).",
            },
        ],
        "key_fields": [
            "institution_name", "pan", "registered_office_address", "category_educational_or_medical",
            "date_of_creation_incorporation", "annual_receipts_last_year", "aggregate_government_grants",
            "tuition_or_patient_fees", "surplus_generated_percentage", "capital_expenditure_incurred",
            "accumulated_funds_sec_11_5", "principal_officer_name", "principal_officer_pan",
        ],
        "reasoning_checks": [
            "Institution must exist solely for educational or medical purposes and not for purposes of profit.",
            "Approval from Principal Commissioner (PCIT/CIT) is mandatory if aggregate annual receipts exceed ₹5 Crores.",
            "At least 85% of institutional receipts must be applied to approved educational or medical objectives.",
        ],
        "aliases": [
            "form 56 (income tax exemptions)", "form 56", "form 56d",
            "income tax form 56", "section 10(23c) exemption form", "form 56 tax exemption",
            "educational institution exemption form 56",
        ],
    },

    "FORM_24G": {
        "form_type":    "FORM_24G",
        "display_name": "Form 24G: Monthly Statement of TDS Book Adjustments by Government Accounts Offices (TIN / NSDL)",
        "tier":         2,
        "domain":       "Income Tax / Government Accounts",
        "required_docs": [
            {
                "doc_type":     "bin_details",
                "display_name": "Book Identification Number (BIN) Details Generated on TIN Portal",
                "reason": "Unique identifier connecting book entry adjustments to quarterly TDS returns of Drawing & Disbursing Officers.",
            },
            {
                "doc_type":     "ddo_tax_deducted_records",
                "display_name": "DDO (Drawing and Disbursing Officer) Wise Details of Tax Deducted",
                "reason": "Mandatory breakdown of monthly salary and non-salary TDS deductions remitted by each constituent department.",
            },
            {
                "doc_type":     "treasury_challan_transfer_logs",
                "display_name": "Treasury Challan Lines and Account Transfer Vouchers",
                "reason": "Evidences inter-departmental book adjustment credit to the Central Government tax account.",
            },
            {
                "doc_type":     "pao_registration_ain",
                "display_name": "Accounts Office Identification Number (AIN) Registration Allotment",
                "reason": "Statutory 7-digit identifier allotted to Pay & Accounts Offices for filing Form 24G statements.",
            },
        ],
        "key_fields": [
            "ain_number", "accounts_office_pao_name", "state_ministry_name",
            "month_and_year_of_statement", "total_ddo_count", "total_tds_reported_inr",
            "ddo_registration_number", "ddo_tan", "ddo_name", "deduction_category_salary_or_others",
            "gross_amount_booked", "book_identification_number_bin", "transfer_voucher_number",
            "date_of_transfer_voucher",
        ],
        "reasoning_checks": [
            "Mandatory for Pay & Accounts Offices (PAO) and Treasury Officers where TDS is remitted via book entry without bank challan.",
            "Due date is the 10th day of the following month (30th April for the month of March).",
            "Every Form 24G requires a valid 7-digit Accounts Office Identification Number (AIN).",
        ],
        "aliases": [
            "form 24g", "form-24g", "form 24 g", "24g",
            "government tds book adjustment form 24g", "pao form 24g", "monthly tax statement 24g",
        ],
    },
}


from app.registry.indic_forms import INDIC_FORMS

REGISTRY.update(INDIC_FORMS)


# ── Lookup helpers ─────────────────────────────────────────────────────────────

def get_form_config(form_type: str) -> dict[str, Any] | None:
    """Return the registry entry for *form_type*, or None if not found."""
    return REGISTRY.get(form_type)


def match_form_type(text: str) -> str | None:
    """
    Attempt to match a raw string (e.g. extracted from form header/text) to a
    known registry key. Supports English (Latin) and Hindi/Marathi (Devanagari).
    
    Strategy:
      1. Exact key match (case-insensitive).
      2. Alias matching sorted by length descending, so longer/more specific
         aliases match before shorter generic substrings.
      3. Normalized alphanumeric + Devanagari matching.
    """
    if not text:
        return None

    text_lower = text.lower().strip()

    # 1. Exact canonical key match
    for key in REGISTRY:
        if text_lower == key.lower():
            return key

    # 2. Check aliases sorted by length descending with word boundaries (Latin + Devanagari)
    import re
    all_aliases: list[tuple[str, str]] = []
    for key, config in REGISTRY.items():
        for alias in config.get("aliases", []):
            all_aliases.append((alias.lower().strip(), key))

    all_aliases.sort(key=lambda item: len(item[0]), reverse=True)

    wb_l = r"(?<![a-z0-9\u0900-\u097f])"
    wb_r = r"(?![a-z0-9\u0900-\u097f])"

    for alias, key in all_aliases:
        if alias and re.search(rf"{wb_l}{re.escape(alias)}{wb_r}", text_lower):
            return key

    # 3. Normalized alphanumeric + Devanagari fallback
    norm_text = re.sub(r'[^a-z0-9\u0900-\u097f]+', ' ', text_lower).strip()
    if norm_text:
        for alias, key in all_aliases:
            norm_alias = re.sub(r'[^a-z0-9\u0900-\u097f]+', ' ', alias).strip()
            if norm_alias and re.search(rf"{wb_l}{re.escape(norm_alias)}{wb_r}", norm_text):
                return key

    return None


def list_form_types() -> list[str]:
    """Return all registered form-type keys."""
    return list(REGISTRY.keys())
