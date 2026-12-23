"""
app/engine/guidance.py
----------------------
User Guidance System for Form Filling.

Provides:
  1. TERM_GLOSSARY       – plain-English definitions for domain-specific /
                           legal / government terms that appear in form labels.
  2. build_field_guidance – generates a human-readable explanation for every
                            field whose action is needs_review, n_a, blank,
                            or protected.
  3. explain_term         – looks up any word in the label against the glossary
                            and returns a short definition string (or None).

Design principles
-----------------
- Zero hallucination: explanations are drawn from TERM_GLOSSARY only.
  If a term is unknown the function returns None rather than inventing text.
- Plain English: no legal / government jargon in the explanations themselves.
- Actionable: every needs_review message tells the user WHAT to do next.
- Composable: other modules import only `build_field_guidance` and
  `explain_terms_in_label`.
"""

from __future__ import annotations

import re
from typing import Optional

# ---------------------------------------------------------------------------
# Term Glossary
# ---------------------------------------------------------------------------
# Keys: lowercase, may contain hyphens. Values: 1-2 sentence plain-English
# definitions + (where relevant) where to find the value on a physical document.
# ---------------------------------------------------------------------------

TERM_GLOSSARY: dict[str, str] = {
    # ---- Indian financial / tax ----
    "pan": (
        "Permanent Account Number – a 10-character ID (e.g. ABCDE1234F) issued "
        "by the Income Tax Department of India. You'll find it on your PAN card."
    ),
    "tan": (
        "Tax Deduction and Collection Account Number – a 10-character code "
        "issued to entities that deduct or collect tax at source (TDS/TCS)."
    ),
    "uan": (
        "Universal Account Number – a 12-digit number assigned by EPFO (Employees' "
        "Provident Fund Organisation) to every employee. Find it on your PF passbook, "
        "payslip, or the EPFO member portal."
    ),
    "pf": (
        "Provident Fund – a government-mandated retirement savings scheme. "
        "Both the employee and employer contribute a fixed percentage of salary each month."
    ),
    "epf": (
        "Employees' Provident Fund – the specific PF scheme governed by EPFO."
    ),
    "esic": (
        "Employees' State Insurance Corporation – a social security and health insurance "
        "scheme for Indian workers. Your employer enrolls you; your ESIC card or "
        "payslip shows your ESIC number."
    ),
    "gstin": (
        "Goods and Services Tax Identification Number – a 15-character code assigned "
        "to every GST-registered business. Found on your GST registration certificate."
    ),
    "gst": (
        "Goods and Services Tax – India's unified indirect tax on goods and services."
    ),
    "cibil": (
        "Credit score from TransUnion CIBIL – a number between 300 and 900 that shows "
        "your loan-repayment history. A score above 750 is generally considered good. "
        "You can download your CIBIL report from the official CIBIL website."
    ),
    "cin": (
        "Corporate Identification Number – a 21-character code assigned by MCA "
        "(Ministry of Corporate Affairs) to every registered company in India."
    ),
    "din": (
        "Director Identification Number – an 8-digit number assigned by MCA to "
        "each director of an Indian company."
    ),
    "llpin": (
        "Limited Liability Partnership Identification Number – a 7-character code "
        "assigned by MCA to LLPs."
    ),
    # ---- Indian identity / Aadhaar ----
    "aadhaar": (
        "Aadhaar – a 12-digit biometric identity number issued by UIDAI to every "
        "resident of India. Never share the full number publicly; use the masked "
        "Aadhaar (showing only last 4 digits) where possible."
    ),
    "uid": "UID – short for Unique Identification number, i.e. your Aadhaar number.",
    "enrolment id": (
        "Aadhaar Enrolment ID – a 28-character number (14-digit EID + 14-digit date/time) "
        "printed at the top of your Aadhaar enrolment acknowledgement slip. This is "
        "used before your Aadhaar card is generated."
    ),
    "eid": (
        "Enrolment ID – see 'Enrolment ID' above. Printed on the slip given by the "
        "Aadhaar centre when you first enrolled."
    ),
    "hof": (
        "Head of Family – the senior family member in an Aadhaar-linked family unit. "
        "Other family members can be linked via the HoF's Aadhaar for address update "
        "purposes."
    ),
    "nre": (
        "Non-Resident External account – an Indian bank account for NRIs (Non-Resident "
        "Indians) to hold and manage income earned abroad in Indian Rupees."
    ),
    "nro": (
        "Non-Resident Ordinary account – an Indian bank account for NRIs to manage "
        "income earned in India (rent, dividends, etc.)."
    ),
    "non-ecr": (
        "Emigration Check Not Required – a passport category granted to holders with "
        "educational qualifications of 10th standard (matriculation) or above, or "
        "certain government roles. ECR passports require emigration clearance before "
        "travelling to certain countries for work; Non-ECR holders do not."
    ),
    "ecr": (
        "Emigration Check Required – printed on passports of individuals who may "
        "need emigration clearance before travelling abroad for employment."
    ),
    # ---- Indian banking ----
    "ifsc": (
        "Indian Financial System Code – an 11-character alphanumeric code that "
        "identifies your bank branch. The first 4 characters are the bank name, "
        "the 5th is always '0', and the last 6 identify the branch. You'll find it "
        "on the front of your cheque leaf or on your passbook."
    ),
    "micr": (
        "Magnetic Ink Character Recognition code – a 9-digit number at the bottom "
        "of a cheque that identifies the bank and branch. Found on cheque leaves."
    ),
    "rtgs": (
        "Real Time Gross Settlement – an electronic funds transfer system for large "
        "amounts (minimum ₹2 lakh) that settles transactions in real time."
    ),
    "neft": (
        "National Electronic Funds Transfer – an electronic payment system for "
        "transferring funds between bank accounts in India, settled in batches."
    ),
    "imps": (
        "Immediate Payment Service – an instant 24×7 interbank fund transfer service "
        "in India, accessible through net banking, mobile banking, or ATMs."
    ),
    "upi": (
        "Unified Payments Interface – an instant real-time payment system developed "
        "by NPCI. Your UPI ID (VPA) is usually in the form mobile@bankname."
    ),
    # ---- Indian government / property ----
    "rera": (
        "Real Estate Regulatory Authority – a government body set up under the RERA "
        "Act 2016 to regulate and promote the real estate sector. Builders must "
        "register projects with RERA before selling. The RERA registration number "
        "is provided by the builder."
    ),
    "oc": (
        "Occupancy Certificate – a document issued by the local municipal authority "
        "confirming that a building has been constructed as per the approved plan "
        "and is fit to be occupied."
    ),
    "cc": (
        "Commencement Certificate – issued by the local authority allowing construction "
        "to begin on a plot after the building plan is approved."
    ),
    "khata": (
        "Khata – a revenue document in Karnataka that records details of a property "
        "in municipal records. Required for property tax payment and various "
        "government approvals."
    ),
    "encumbrance certificate": (
        "Encumbrance Certificate (EC) – a document issued by the sub-registrar "
        "office listing all registered transactions (mortgages, sales) on a property. "
        "It shows whether the property has any legal dues or liabilities."
    ),
    "ec": (
        "Encumbrance Certificate – see 'Encumbrance Certificate' above."
    ),
    "patta": (
        "Patta / RTC (Rights, Tenancy, and Crops) – a revenue document in Tamil Nadu "
        "and Karnataka issued by the Tahsildar/Revenue Authority that proves ownership "
        "of agricultural land."
    ),
    "rtc": "Rights, Tenancy and Crops register – also known as a Patta in some states.",
    # ---- Loans / Finance ----
    "ltv": (
        "Loan-to-Value ratio – the percentage of the property value that the bank "
        "will lend you. E.g. 80% LTV on a ₹50L property = ₹40L loan."
    ),
    "emi": (
        "Equated Monthly Instalment – the fixed amount you pay every month to repay "
        "a loan. It includes both principal and interest."
    ),
    "dscr": (
        "Debt Service Coverage Ratio – a measure of how comfortably your business "
        "income covers your loan repayments. A DSCR above 1.25 is usually required "
        "by banks."
    ),
    "dpr": (
        "Detailed Project Report – a comprehensive document that describes a business "
        "plan, including costs, projected revenue, market analysis, and repayment "
        "schedule. Banks require it when appraising business loans."
    ),
    "tcl": "Term and Conditions Letter – the formal loan offer letter with all terms.",
    "cic": (
        "Credit Information Company – organisations like CIBIL, Equifax, Experian, "
        "CRIF Highmark that maintain credit records of individuals and businesses."
    ),
    "noc": (
        "No Objection Certificate – a document stating that the issuing party has "
        "no objection to the stated action (e.g. bank NOC confirming a loan is "
        "fully repaid and the property is free of charge)."
    ),
    # ---- Medical / Insurance ----
    "uhid": (
        "Unique Health ID – a unique identifier assigned to a patient within a "
        "hospital's system, or under Ayushman Bharat (AB-PMJAY) scheme."
    ),
    "abha": (
        "Ayushman Bharat Health Account – a 14-digit health ID issued under India's "
        "national digital health mission. It links your health records across hospitals."
    ),
    "pmjay": (
        "Pradhan Mantri Jan Arogya Yojana – India's national health insurance scheme "
        "providing free hospitalisation cover of up to ₹5 lakh per year for eligible "
        "families."
    ),
    "tlc": (
        "Total Leucocyte Count – the total count of white blood cells in a blood "
        "test, used to detect infection or immune conditions."
    ),
    "dlc": "Differential Leucocyte Count – breakdown of each type of white blood cell.",
    "esr": (
        "Erythrocyte Sedimentation Rate – a blood test that measures how quickly "
        "red blood cells settle; elevated ESR may indicate inflammation or infection."
    ),
    "bmi": (
        "Body Mass Index – a measure of body fat based on height and weight "
        "(weight in kg ÷ height² in m). Normal range: 18.5–24.9."
    ),
    # ---- HR / Employment ----
    "ctc": (
        "Cost to Company – the total annual expense a company incurs for an employee, "
        "including salary, allowances, and employer-side contributions (PF, ESIC, etc.)."
    ),
    "tds": (
        "Tax Deducted at Source – income tax deducted by your employer (or any payer) "
        "before crediting your salary or payment. Shown in your Form 16."
    ),
    "form 16": (
        "Form 16 – a certificate issued by your employer showing total salary paid "
        "and TDS deducted during the financial year. It is your primary proof of "
        "income for IT filing."
    ),
    "form 26as": (
        "Form 26AS – a consolidated annual tax statement available on the Income Tax "
        "portal showing all TDS, TCS, and advance tax paid against your PAN."
    ),
    "itr": (
        "Income Tax Return – the annual declaration of your income and taxes filed "
        "with the Income Tax Department of India."
    ),
    "nps": (
        "National Pension System – a government-backed retirement savings scheme. "
        "You have a PRAN (Permanent Retirement Account Number) under NPS."
    ),
    "pran": (
        "Permanent Retirement Account Number – a 12-digit number assigned to every "
        "NPS subscriber. Printed on your NPS account statement."
    ),
    "gratuity": (
        "Gratuity – a lump sum paid by an employer to an employee who has completed "
        "at least 5 years of continuous service, typically at retirement or resignation."
    ),
    # ---- Visa / Passport ----
    "mrz": (
        "Machine Readable Zone – the two lines of text at the bottom of a passport "
        "or visa page that encode your name, document number, nationality, and "
        "date of birth. Read by automated border systems."
    ),
    "doe": "Date of Expiry – the last day your passport or visa is valid.",
    "doi": "Date of Issue – the date your passport or visa was officially issued.",
    "por": (
        "Proof of Relationship – a document establishing the family relationship "
        "between two individuals (e.g. birth certificate, marriage certificate)."
    ),
    "poi": (
        "Proof of Identity – a government-issued document confirming who you are "
        "(e.g. Aadhaar, PAN card, passport, voter ID, driving licence)."
    ),
    "poa": (
        "Proof of Address – a document confirming your residential address "
        "(e.g. Aadhaar, utility bill, bank statement, ration card)."
    ),
    "dob proof": (
        "Date of Birth Proof – a document confirming your birth date (e.g. birth "
        "certificate, Class 10 marksheet, passport)."
    ),
    # ---- Legal ----
    "loi": (
        "Letter of Intent – a document declaring one party's preliminary commitment "
        "to a deal or agreement before a formal contract is signed."
    ),
    "mou": (
        "Memorandum of Understanding – a non-binding agreement outlining the terms "
        "of a partnership or collaboration between parties."
    ),
    "spa": (
        "Sale and Purchase Agreement (or Special Power of Attorney) – either a "
        "formal contract for a sale transaction, or a document authorising someone "
        "to act on your behalf in a specific legal matter."
    ),
    "poa_legal": (
        "Power of Attorney – a legal document granting one person (the agent) the "
        "authority to act on behalf of another (the principal) in legal or financial "
        "matters."
    ),
    "indemnity": (
        "Indemnity – a contractual obligation by one party to compensate the other "
        "for specific losses or damages that may arise."
    ),
    "affidavit": (
        "Affidavit – a written sworn statement of fact signed before a notary or "
        "judicial officer. It is legally binding."
    ),
    "notarised": (
        "Notarised – a document that has been authenticated by a notary public, "
        "confirming the identity of the signatories."
    ),
    "apostille": (
        "Apostille – an international certification (under the Hague Convention) "
        "that authenticates the seal of a public official on a document, making it "
        "legally valid in member countries without further legalisation."
    ),
    # ---- Generic field actions ----
    "n/a": (
        "Not Applicable – this field does not apply to your situation and has been "
        "left blank intentionally."
    ),
    "na": (
        "Not Applicable – this field does not apply to your situation and has been "
        "left blank intentionally."
    ),

    # ═════════════════════════════════════════════════════════════════════════
    # ---- Property / Land Records (Item #22) ----
    # ═════════════════════════════════════════════════════════════════════════
    "7/12 extract": (
        "7/12 Extract (Saat Baara / Satbara) – an official land revenue record in "
        "Maharashtra and Gujarat issued by the Talathi, detailing survey numbers, "
        "ownership rights, cultivation details, and outstanding agricultural loans."
    ),
    "satbara": (
        "Satbara (7/12 Extract) – the fundamental land title and revenue document "
        "in Maharashtra and Gujarat, containing Form VII (rights) and Form XII (crops)."
    ),
    "khata": (
        "Khata – a property assessment document issued by municipal corporations "
        "(such as BBMP) recording property ownership, location, dimensions, and tax payment liability."
    ),
    "a-khata": (
        "A-Khata – a certificate issued for properties having clear legal title and "
        "fully compliant with building bylaws, zoning regulations, and occupancy rules."
    ),
    "b-khata": (
        "B-Khata – a temporary register maintained by municipal authorities for "
        "properties having minor construction violations, pending taxes, or unauthorized layouts."
    ),
    "khatian": (
        "Khatian – Record of Rights (RoR) document used in Eastern India (West Bengal, "
        "Bihar, Jharkhand, Odisha) specifying land ownership, possession status, and shares."
    ),
    "jamabandi": (
        "Jamabandi – the record of rights (RoR) document in Punjab, Haryana, Himachal Pradesh, "
        "and Rajasthan, prepared by the Patwari showing land ownership, tenancy, and revenue dues."
    ),
    "mutation": (
        "Mutation (Dakhil Kharij) – the legal process of transferring land or property title "
        "from the previous owner to the new owner in municipal and revenue department records."
    ),
    "encumbrance": (
        "Encumbrance Certificate (EC) – an official certificate (Form 15/16) issued by "
        "the Sub-Registrar confirming whether a property has any registered financial mortgages, "
        "court attachments, or legal liabilities against it."
    ),
    "patta": (
        "Patta – a legal revenue document issued by the state revenue department (Tahsildar) "
        "establishing lawful ownership and possession of an agricultural or residential land parcel."
    ),
    "fsi": (
        "Floor Space Index (FSI) – the ratio between the total gross built-up floor area of a "
        "building and the total area of the plot on which it stands."
    ),
    "far": (
        "Floor Area Ratio (FAR) – equivalent to Floor Space Index (FSI); dictates the maximum "
        "permissible constructed area on a given land plot."
    ),
    "rera": (
        "Real Estate Regulatory Authority (RERA) – statutory body established under Real Estate "
        "(Regulation and Development) Act 2016 to protect homebuyers and ensure timely project completion."
    ),
    "na order": (
        "Non-Agricultural (NA) Order – official conversion order issued by the District Collector "
        "permitting agricultural land to be utilized for residential, commercial, or industrial purposes."
    ),
    "khasra": (
        "Khasra – an agricultural plot or survey number assigned by the land revenue department, "
        "specifying geographic boundaries, soil type, and crop history."
    ),
    "khatauni": (
        "Khatauni – a revenue register listing all Khasra parcels owned by a specific farmer or family unit."
    ),

    # ═════════════════════════════════════════════════════════════════════════
    # ---- Banking & Financial Risk Metrics (Item #22) ----
    # ═════════════════════════════════════════════════════════════════════════
    "pcr": (
        "Provisioning Coverage Ratio (PCR) – the percentage of non-performing assets (bad loans) "
        "for which a bank has set aside funds as reserves to absorb potential credit losses."
    ),
    "gnpa": (
        "Gross Non-Performing Assets (GNPA) – the total value of all defaulted or non-paying "
        "loans held by a financial institution before deducting loan-loss provisions."
    ),
    "nnpa": (
        "Net Non-Performing Assets (NNPA) – Gross NPAs minus the loan-loss provisions set aside "
        "by the bank, representing the actual credit exposure at risk."
    ),
    "crar": (
        "Capital to Risk-Weighted Assets Ratio (CRAR) – regulatory measure of a bank's available "
        "capital expressed as a percentage of its risk-weighted credit exposures."
    ),
    "car": (
        "Capital Adequacy Ratio (CAR) – alternative term for CRAR; statutory capital buffer required "
        "by the Reserve Bank of India under Basel III prudential norms."
    ),
    "ltv": (
        "Loan-to-Value (LTV) Ratio – the percentage of a property's assessed or market value that "
        "a financial institution is willing to disburse as a secured loan."
    ),
    "dti": (
        "Debt-to-Income (DTI) Ratio – the percentage of an applicant's gross monthly income that "
        "goes toward servicing all existing debt payments and loans."
    ),
    "nim": (
        "Net Interest Margin (NIM) – the difference between the interest income earned by a bank "
        "on loans and the interest expense paid on deposits, relative to its interest-earning assets."
    ),
    "mclr": (
        "Marginal Cost of Funds based Lending Rate (MCLR) – the internal benchmark lending rate "
        "below which commercial banks in India are not permitted to lend."
    ),
    "eblr": (
        "External Benchmark Lending Rate (EBLR) – floating retail and MSME loan interest rate linked "
        "directly to an external RBI benchmark such as the Repo Rate or Treasury Bill yield."
    ),
    "sma": (
        "Special Mention Account (SMA) – loan accounts showing incipient stress categorized by days overdue: "
        "SMA-0 (1-30 days), SMA-1 (31-60 days), or SMA-2 (61-90 days)."
    ),
    "cibil": (
        "CIBIL Score – a 3-digit credit score (between 300 and 900) calculated by TransUnion CIBIL "
        "evaluating an individual's past repayment track record and creditworthiness."
    ),

    # ═════════════════════════════════════════════════════════════════════════
    # ---- Corporate, MCA & Business Governance (Item #22) ----
    # ═════════════════════════════════════════════════════════════════════════
    "cin": (
        "Corporate Identification Number (CIN) – a 21-digit alphanumeric unique identifier "
        "assigned by the Registrar of Companies (ROC) to all companies registered in India."
    ),
    "din": (
        "Director Identification Number (DIN) – an 8-digit unique identification number issued "
        "by the Ministry of Corporate Affairs (MCA) to any individual acting as a company director."
    ),
    "moa": (
        "Memorandum of Association (MOA) – the constitutional charter of a company defining its "
        "fundamental objectives, capital structure, and scope of legal operations."
    ),
    "aoa": (
        "Articles of Association (AOA) – the internal operational bylaws establishing rules for "
        "company management, board meetings, voting rights, and transfer of shares."
    ),
    "mca-21": (
        "MCA-21 – the comprehensive e-governance portal operated by the Ministry of Corporate "
        "Affairs for electronic corporate filings, company registrations, and public document access."
    ),
    "mca": (
        "Ministry of Corporate Affairs (MCA) – the Indian government ministry regulating the corporate "
        "sector through the Companies Act 2013 and related administrative statutes."
    ),
    "dsc": (
        "Digital Signature Certificate (DSC) – an encrypted electronic authentication key issued by "
        "a Licensed Certifying Authority used to sign digital documents and tax/MCA filings."
    ),
    "lei": (
        "Legal Entity Identifier (LEI) – a 20-character alphanumeric global reference code identifying "
        "distinct legal entities participating in domestic and international financial transactions."
    ),
    "udyam": (
        "Udyam Registration – the official online registration certificate with a 19-digit number "
        "issued by the Ministry of MSME to micro, small, and medium enterprises in India."
    ),
    "board resolution": (
        "Board Resolution – a formal recorded decision voted upon and enacted by a company's Board "
        "of Directors during a duly convened board meeting."
    ),

    # ═════════════════════════════════════════════════════════════════════════
    # ---- Healthcare & Insurance Terms (Item #22) ----
    # ═════════════════════════════════════════════════════════════════════════
    "tpa": (
        "Third Party Administrator (TPA) – an IRDAI-licensed specialized organization facilitating "
        "health insurance cashless hospitalization pre-authorisation and claim settlement services."
    ),
    "pre-auth": (
        "Pre-Authorisation (Pre-Auth) – prior written approval granted by an insurer or TPA agreeing "
        "to pay for scheduled or emergency medical hospitalization under cashless treatment norms."
    ),
    "co-pay": (
        "Co-payment (Co-Pay) – a cost-sharing arrangement where the policyholder agrees to pay a fixed "
        "percentage of each admissible claim amount out-of-pocket."
    ),
    "deductible": (
        "Deductible – the predetermined upfront amount a policyholder must pay toward covered medical "
        "expenses before the insurance company starts reimbursing claims."
    ),
    "room rent capping": (
        "Room Rent Capping – a health insurance policy clause capping daily hospital room charges "
        "(typically 1% of the sum insured for normal rooms and 2% for ICU admissions)."
    ),
    "portability": (
        "Portability – the statutory right of an insured individual under IRDAI guidelines to transfer "
        "their health policy to another insurer without losing accumulated waiting period credits."
    ),
    "moratorium": (
        "Moratorium Period – an 8-year continuous coverage period under IRDAI regulations after which "
        "an insurer cannot contest or repudiate a health claim on grounds of non-disclosure (except fraud)."
    ),
    "icd-10": (
        "ICD-10 (International Classification of Diseases, 10th Revision) – the globally standardized "
        "medical diagnostic coding system established by WHO and used on hospital discharge summaries."
    ),
    "cpt": (
        "Current Procedural Terminology (CPT) – standardized 5-digit medical billing codes specifying "
        "surgical, diagnostic, and therapeutic services rendered to a patient."
    ),
    "discharge summary": (
        "Discharge Summary – a comprehensive hospital clinical summary detailing admission diagnosis, "
        "investigations performed, surgical/medical treatments rendered, and post-discharge medications."
    ),

    # ═════════════════════════════════════════════════════════════════════════
    # ---- Additional Property, Banking & Tax Certificates ----
    # ═════════════════════════════════════════════════════════════════════════
    "noc": (
        "No Objection Certificate (NOC) – a legal certificate issued by an agency, "
        "society, or lender confirming they have no objection to a proposed transaction or title transfer."
    ),
    "allotment letter": (
        "Allotment Letter – an official letter issued by a builder or housing authority confirming "
        "allocation of a specific apartment, plot, or commercial unit to the buyer."
    ),
    "possession letter": (
        "Possession Letter – a formal document issued by a developer or seller handing over "
        "physical custody and key handover of a property to the purchaser."
    ),
    "sarfaesi": (
        "SARFAESI Act – Securitisation and Reconstruction of Financial Assets and Enforcement "
        "of Security Interest Act 2002, empowering banks to recover bad loans without court intervention."
    ),
    "drf": (
        "Dematerialisation Request Form (DRF) – standard requisition form submitted to convert "
        "physical paper share/debenture certificates into electronic holdings in a Demat account."
    ),
    "dis": (
        "Delivery Instruction Slip (DIS) – a physical or electronic slip (similar to a bank cheque) "
        "used by an investor to authorise debit and transfer of securities out of a Demat account."
    ),
    "form 16": (
        "Form 16 – an annual TDS certificate issued by an employer under Section 203 of the Income Tax Act "
        "summarizing total salary paid, exemptions, deductions, and tax deposited."
    ),
    "form 16a": (
        "Form 16A – a quarterly TDS certificate issued by deductors (banks, companies) for non-salary "
        "payments including fixed deposit interest, professional fees, or rent."
    ),
    "form 26as": (
        "Form 26AS – an annual consolidated tax statement generated by the Income Tax Department "
        "reflecting all TDS, TCS, advance tax, and refunds linked to your PAN."
    ),
    "ais": (
        "Annual Information Statement (AIS) – a comprehensive statement from the Income Tax Department "
        "capturing all financial transactions including stock trades, mutual funds, interest, and dividends."
    ),
    "tis": (
        "Taxpayer Information Summary (TIS) – a condensed summary of tax information derived from AIS, "
        "displaying processed values for each tax category to assist in income tax return filing."
    ),
}


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def explain_terms_in_label(label: str) -> list[tuple[str, str]]:
    """
    Scans a field label for known hard terms and returns a list of
    (term, explanation) pairs. Returns [] if no hard terms are found.

    The search is case-insensitive and matches whole words / known phrases.
    """
    label_lower = label.lower()
    found: list[tuple[str, str]] = []
    # Sort by length descending so longer phrases are matched before sub-words
    for term, explanation in sorted(TERM_GLOSSARY.items(), key=lambda kv: -len(kv[0])):
        pattern = re.compile(r"\b" + re.escape(term) + r"\b", re.IGNORECASE)
        if pattern.search(label_lower):
            found.append((term.upper(), explanation))
            # Remove matched chars so sub-terms are not double-matched
            label_lower = pattern.sub("", label_lower)
    return found


def explain_term(term: str) -> Optional[str]:
    """
    Direct glossary lookup for a single term.
    Returns the plain-English explanation, or None if not found.
    """
    return TERM_GLOSSARY.get(term.lower().strip())


# ---------------------------------------------------------------------------
# Core guidance builder
# ---------------------------------------------------------------------------

_MISSING_REASONS: dict[str, str] = {
    "person.full_name": "your full legal name as it appears on a government ID",
    "person.given_name": "your first/given name",
    "person.family_name": "your last name / surname",
    "date.birth": "your date of birth (DD/MM/YYYY)",
    "date.issue": "the date a document was issued (found on the document itself)",
    "date.expiry": "the expiry date of a document",
    "id.tax": "your PAN number (10-character ID on your PAN card)",
    "id.national": "your Aadhaar number (12 digits on your Aadhaar card)",
    "id.passport": "your passport number (printed on the data page of your passport)",
    "id.driving_licence": "your driving licence number (printed on the front of the licence)",
    "id.voter": "your EPIC / Voter ID number (on your voter identity card)",
    "contact.phone": "a 10-digit mobile number with country code",
    "contact.email": "a valid email address",
    "address.line1": "the first line of your current residential address",
    "address.line2": "the second line of your address (area, locality)",
    "address.city": "the city / town of your residence",
    "address.state": "the state of your residence",
    "address.postal": "your 6-digit PIN code",
    "address.country": "your country of residence",
    "money.amount": "a monetary amount in Indian Rupees",
    "bank.account_number": "your bank account number (printed on your passbook or cheque)",
    "bank.ifsc": "the 11-character IFSC code of your bank branch (on your cheque or passbook)",
    "bank.name": "the name of your bank",
    "bank.branch": "the name of the branch where you hold your account",
    "employer.name": "the name of your current or most recent employer",
    "employer.address": "the official address of your employer",
}


def _what_is_needed(semantic_type: Optional[str], label: str) -> str:
    """Returns a plain-English description of what value is expected for this field."""
    if semantic_type and semantic_type in _MISSING_REASONS:
        return _MISSING_REASONS[semantic_type]
    # Fallback: clean up the label and describe it generically
    clean_label = label.strip(" :–-").title()
    return f"the value for '{clean_label}'"


def build_field_guidance(
    label: str,
    action: str,
    reason: Optional[str],
    semantic_type: Optional[str] = None,
    normalized_value: Optional[str] = None,
) -> dict[str, str]:
    """
    Builds a guidance block for a single form field.

    Returns a dict with keys:
      - "summary"      : one-line user-facing explanation of what happened
      - "action_hint"  : what the user should do next (for needs_review fields)
      - "term_help"    : glossary definitions for hard terms in the label
                         (empty string if no hard terms found)

    This is embedded into fill_report.json for every field that is not "fill".
    """
    guidance: dict[str, str] = {
        "summary": "",
        "action_hint": "",
        "term_help": "",
    }

    # --- Term explanations ---
    term_matches = explain_terms_in_label(label)
    if term_matches:
        parts = [f"• {term}: {expl}" for term, expl in term_matches]
        guidance["term_help"] = "Term reference:\n" + "\n".join(parts)

    # --- Per-action summaries ---
    if action == "needs_review":
        needed = _what_is_needed(semantic_type, label)
        if reason and "missing" in reason.lower():
            guidance["summary"] = (
                f"This field ('{label.strip()}') could not be filled because "
                f"{needed} was not found in the information you provided."
            )
            guidance["action_hint"] = (
                f"Please supply {needed}. You can add it directly in your profile "
                f"or upload a document that contains it (e.g. Aadhaar, PAN card, "
                f"passport, bank passbook)."
            )
        elif reason and "junk" in reason.lower():
            guidance["summary"] = (
                f"The value extracted for '{label.strip()}' looked like form boilerplate "
                f"or a label, not real data, so it was rejected to prevent errors."
            )
            guidance["action_hint"] = (
                "Please manually verify and enter the correct value in your profile."
            )
        elif reason and "confidence" in reason.lower():
            guidance["summary"] = (
                f"The system found a possible value for '{label.strip()}' but was not "
                f"confident enough to fill it automatically."
            )
            guidance["action_hint"] = (
                "Please review the value in your profile and confirm it is correct."
            )
        else:
            guidance["summary"] = (
                f"'{label.strip()}' requires your attention: {reason or 'value could not be determined.'}"
            )
            guidance["action_hint"] = (
                "Please provide the correct value and resubmit."
            )

    elif action == "n_a":
        guidance["summary"] = (
            f"'{label.strip()}' was marked 'N/A' because "
            + (reason or "it does not apply based on the information provided.")
        )
        guidance["action_hint"] = (
            "If this field IS applicable to you, please add the relevant data "
            "to your profile and resubmit."
        )

    elif action == "protected":
        guidance["summary"] = (
            f"'{label.strip()}' is a protected field (signature, photograph, stamp, "
            f"or 'official use only' area). It has deliberately been left blank."
        )
        guidance["action_hint"] = (
            "This field must be completed by hand or by an authorised authority, "
            "not by an automated system."
        )

    elif action == "blank":
        guidance["summary"] = (
            f"'{label.strip()}' was left blank "
            + (reason or "because no data was available and it is not required.")
        )
        guidance["action_hint"] = ""

    return guidance


def build_human_readable_checklist(needs_review_items: list[dict]) -> str:
    """
    Generates a Markdown checklist of fields requiring user action.
    Suitable for display in the UI or emailing to the user.

    Args:
        needs_review_items: list of dicts from FillReport.needs_review,
                            each containing at minimum 'label', 'reason',
                            and optionally 'guidance'.
    Returns:
        A Markdown string.
    """
    if not needs_review_items:
        return "✅ All fields filled successfully — no action required."

    lines = [
        "## 📋 Action Required – Fields Needing Your Input",
        "",
        "The following fields could not be filled automatically. "
        "Please review each item and provide the missing information.",
        "",
    ]
    for i, item in enumerate(needs_review_items, start=1):
        label = item.get("label") or item.get("field_id", f"Field {i}")
        reason = item.get("reason", "Value missing.")
        guidance: dict = item.get("guidance", {})
        summary = guidance.get("summary", "")
        hint = guidance.get("action_hint", "")
        term_help = guidance.get("term_help", "")

        lines.append(f"### {i}. {label}")
        lines.append(f"**Why not filled:** {summary or reason}")
        if hint:
            lines.append(f"**What to do:** {hint}")
        if term_help:
            lines.append(f"\n{term_help}")
        lines.append("")

    return "\n".join(lines)
