# 📋 Form Registry Reference

> All 24 registered forms across 12 domains.
> Adding a new form: edit **only** `form_registry.py` — no agent code changes needed.

---

## Complexity Tiers

| Tier | Description | Examples |
|------|-------------|---------|
| 1 | Simple KYC / standard identity forms | Aadhaar, CKYC, PAN |
| 2 | Multi-section with financial data | Home Loan, Personal Loan, Health Insurance |
| 3 | Structured legal/vehicle/property | Form 20 (RTO), Property Registration |
| 4 | Complex multi-doc / corporate forms | Business Loan, CKYC Corporate, GST |

---

## Domain: Government

### 1. AADHAAR_ENROLMENT_UPDATE
**Display:** Aadhaar Enrolment / Correction / Update Form (UIDAI)
**Tier:** 1 | **Domain:** Government

**Required Documents:**
| Doc | Why |
|-----|-----|
| POI (Proof of Identity) | Legally mandatory under UIDAI regulations to verify name and photograph |
| POA (Proof of Address) | Required to verify and record residential address |
| DOB Proof | Required to establish verified date of birth |
| POR (Proof of Relationship) | Mandatory when using Head of Family (HoF) verification or for minors |
| Photograph / Biometric | Live facial photo + biometric scan taken at the UIDAI enrolment centre |

**Key Fields:** resident_type, enrolment_type, aadhaar_number, applicant_name, gender, dob, care_of, house_no, street, landmark, area_locality, village_town_city, post_office, district, state, pincode, mobile, email, poi_document_name, poa_document_name, hof_name, hof_aadhaar

**Aliases:** "aadhaar enrolment", "aadhaar update", "uidai enrolment", "aadhar form", "aadhaar correction"

---

### 2. PASSPORT_APPLICATION
**Display:** Passport Application Form (MEA / PSK)
**Tier:** 2 | **Domain:** Government

**Required Documents:** Aadhaar (identity + address), Birth Certificate / Class 10 Marksheet (DOB proof), Old Passport (if renewal)

**Key Fields:** applicant_name, father_name, mother_name, date_of_birth, gender, place_of_birth, nationality, aadhaar_number, present_address, permanent_address, mobile, email, emergency_contact, passport_type, ecr_category

---

### 3. VOTER_REGISTRATION
**Display:** Form 6 – Voter Registration / Enrolment (ECI)
**Tier:** 1 | **Domain:** Government

**Required Documents:** Aadhaar or any POI, POA (utility bill / bank statement), Photograph

**Key Fields:** applicant_name, date_of_birth, gender, father_husband_name, present_address, permanent_address, mobile, aadhaar_number, constituency

---

## Domain: Banking / KYC

### 4. CKYC
**Display:** Central KYC (CKYC) Registration Form
**Tier:** 1 | **Domain:** Banking

**Required Documents:** Aadhaar (POI + POA), PAN (tax identification), Photograph, Bank account proof (cancelled cheque / passbook)

**Key Fields:** applicant_name, date_of_birth, gender, father_name, pan_number, aadhaar_number, address, city, state, pincode, mobile, email, bank_account_number, ifsc, occupation

---

### 5. CKYC_CORPORATE
**Display:** Central KYC (CKYC) Corporate Registration Form
**Tier:** 4 | **Domain:** Banking

**Required Documents:** Certificate of Incorporation, PAN, GST Certificate, Board Resolution, Authorised Signatory ID proof

**Key Fields:** entity_name, cin, pan_number, gstin, registered_address, business_type, authorised_signatory_name, director_names

---

### 6. PAN_APPLICATION
**Display:** Form 49A – PAN Card Application (NSDL)
**Tier:** 1 | **Domain:** Government / Tax

**Required Documents:** Aadhaar or Voter ID (POI), POA, DOB proof, Photograph

**Key Fields:** applicant_name, father_name, date_of_birth, gender, aadhaar_number, address, city, state, pincode, mobile, email, source_of_income

---

## Domain: Loans

### 7. HOME_LOAN_APPLICATION
**Display:** Home Loan Application Form
**Tier:** 2 | **Domain:** Loan

**Required Documents:** Aadhaar, PAN, Salary Slips (last 3 months), Bank Statements (6 months), Property Documents (Agreement to Sell / Sale Deed), Form 16 / ITR

**Key Fields:** applicant_name, co_applicant_name, date_of_birth, pan_number, aadhaar_number, residential_status, address, mobile, email, employer_name, designation, monthly_salary, annual_income, bank_account_number, ifsc, loan_amount_requested, property_address, property_value, repayment_mode

---

### 8. PERSONAL_LOAN_APPLICATION
**Display:** Personal Loan Application Form
**Tier:** 2 | **Domain:** Loan

**Required Documents:** Aadhaar, PAN, Salary Slips (last 3 months), Bank Statements (3 months)

**Key Fields:** applicant_name, date_of_birth, pan_number, aadhaar_number, address, mobile, email, employer_name, monthly_salary, loan_amount, purpose_of_loan, repayment_tenure

---

### 9. BUSINESS_LOAN_APPLICATION
**Display:** Business / MSME Loan Application Form
**Tier:** 4 | **Domain:** Loan

**Required Documents:** Aadhaar (proprietor), PAN (business + proprietor), Business Registration / Udyam Certificate, Bank Statements (12 months), ITR (last 2 years), Financial Statements (P&L, Balance Sheet), DPR (Detailed Project Report), Property documents (if collateral)

**Key Fields:** business_name, proprietor_name, pan_number, aadhaar_number, gstin, udyam_number, business_address, business_type, years_in_operation, annual_turnover, loan_amount, purpose, collateral_details

---

### 10. MUDRA_LOAN_APPLICATION
**Display:** Pradhan Mantri MUDRA Yojana Loan Application
**Tier:** 2 | **Domain:** Loan

**Required Documents:** Aadhaar, PAN, Business registration proof, Bank statement (6 months), Project report, Caste certificate (if applicable for SC/ST)

**Key Fields:** applicant_name, date_of_birth, gender, caste_category, pan_number, aadhaar_number, business_name, business_type, loan_amount, mudra_category (Shishu/Kishor/Tarun)

---

## Domain: Insurance

### 11. HEALTH_INSURANCE_CLAIM
**Display:** Health Insurance Reimbursement Claim Form
**Tier:** 2 | **Domain:** Insurance

**Required Documents:** Policy document, Hospital discharge summary, Original hospital bills, Prescription / Treatment records, Aadhaar, PAN, Bank account details (for reimbursement)

**Key Fields:** policy_number, insured_name, date_of_birth, aadhaar_number, admission_date, discharge_date, hospital_name, diagnosis, total_hospital_bill, claim_amount, bank_account_number, ifsc

---

### 12. LIFE_INSURANCE_PROPOSAL
**Display:** Life Insurance Proposal Form
**Tier:** 2 | **Domain:** Insurance

**Required Documents:** Aadhaar, PAN, Photograph, Medical reports (if applicable), Income proof

**Key Fields:** proposer_name, date_of_birth, gender, pan_number, aadhaar_number, nominee_name, nominee_relation, sum_assured, premium_amount, payment_mode, medical_history

---

### 13. VEHICLE_INSURANCE
**Display:** Motor / Vehicle Insurance Proposal Form
**Tier:** 2 | **Domain:** Insurance

**Required Documents:** Vehicle RC, Previous insurance policy, Aadhaar, PAN, Driving Licence

**Key Fields:** vehicle_registration_number, chassis_number, engine_number, make, model, year_of_manufacture, owner_name, aadhaar_number, pan_number, previous_policy_number, sum_insured, fuel_type

---

## Domain: Vehicle

### 14. RTO_FORM_20
**Display:** Form 20 – Application for Registration of Motor Vehicle
**Tier:** 3 | **Domain:** Vehicle

**Required Documents:** Form 21 (Sale Certificate), Form 22 (Road Worthiness), Insurance Certificate, PAN, Aadhaar, Driving Licence, Address Proof

**Key Fields:** owner_name, address, mobile, pan_number, aadhaar_number, maker_name, model, fuel_type, chassis_number, engine_number, purchase_price, invoice_date, seating_capacity, vehicle_condition, ownership_type, insurance_company, insurance_policy_number

**Aliases:** "form 20", "rto form 20", "motor vehicle registration", "vehicle registration form"

---

## Domain: HR / Employee Benefits

### 15. EMPLOYEE_PF_WITHDRAWAL
**Display:** Form 19 – PF Final Settlement / Withdrawal
**Tier:** 1 | **Domain:** HR

**Required Documents:** UAN card, Aadhaar, PAN, Bank account proof (cancelled cheque / passbook), Form 15G/H (if applicable for TDS exemption)

**Key Fields:** member_name, uan, pf_account_number, date_of_birth, date_of_joining, date_of_leaving, reason_for_leaving, bank_account_number, ifsc, pan_number

---

### 16. EMPLOYEE_PF_ADVANCE
**Display:** Form 31 – PF Advance / Partial Withdrawal
**Tier:** 1 | **Domain:** HR

**Required Documents:** UAN card, Aadhaar, PAN, Purpose-specific documents (e.g. hospital bills for medical advance, flat agreement for housing advance)

**Key Fields:** member_name, uan, pf_account_number, purpose_of_advance, advance_amount, bank_account_number, ifsc

---

### 17. EMPLOYEE_GRATUITY
**Display:** Form I – Gratuity Application
**Tier:** 1 | **Domain:** HR

**Required Documents:** Service record / appointment letter, Aadhaar, PAN, Bank account proof

**Key Fields:** applicant_name, employee_id, date_of_joining, date_of_leaving, reason_for_leaving, years_of_service, department, bank_account_number, ifsc, pan_number

---

### 18. MEDICAL_REIMBURSEMENT
**Display:** Employee Medical Reimbursement Form
**Tier:** 2 | **Domain:** Medical / HR

**Required Documents:** Hospital discharge summary, Original bills and receipts, Doctor's prescription, Employee ID, Bank account details

**Key Fields:** employee_name, employee_id, department, patient_name, relation_to_employee, admission_date, discharge_date, hospital_name, diagnosis, total_bill_amount, amount_claimed, bank_account_number, ifsc

---

## Domain: Insurance Claims (Death)

### 19. DEATH_CLAIM_SETTLEMENT
**Display:** Life Insurance Death Claim Form
**Tier:** 3 | **Domain:** Insurance

**Required Documents:** Death Certificate, Policy document, Claimant's Aadhaar + PAN, Bank account proof, Post-mortem report (if applicable), Hospital records (if illness)

**Key Fields:** policy_number, insured_name, date_of_death, cause_of_death, claimant_name, claimant_relation, claimant_aadhaar, claimant_pan, bank_account_number, ifsc, sum_assured

---

## Domain: Tax

### 20. INCOME_TAX_RETURN (ITR-1)
**Display:** ITR-1 (SAHAJ) – Income Tax Return for Salaried Individuals
**Tier:** 2 | **Domain:** Tax

**Required Documents:** Form 16, Form 26AS, Bank statements, Aadhaar, PAN, Investment proofs (80C, 80D, HRA receipts)

**Key Fields:** pan_number, aadhaar_number, assessment_year, full_name, date_of_birth, mobile, email, employer_name, gross_salary, deductions_80c, deductions_80d, total_income, tax_payable, bank_account_number, ifsc

---

### 21. GST_REGISTRATION
**Display:** GST New Registration Application (Form REG-01)
**Tier:** 4 | **Domain:** Tax

**Required Documents:** PAN, Aadhaar, Business registration proof, Bank account proof, Electricity bill (premises), Digital signature

**Key Fields:** legal_business_name, pan_number, aadhaar_number, email, mobile, business_type, principal_place_of_business, state, district, pincode, bank_account_number, ifsc, hsn_codes, constitution_of_business

---

## Domain: MSME / Business

### 22. UDYAM_REGISTRATION
**Display:** Udyam Registration – MSME Registration (Ministry of MSME)
**Tier:** 1 | **Domain:** Trade / MSME

**Required Documents:** Aadhaar (proprietor / partner / director), PAN, GSTIN (if applicable), Bank account details

**Key Fields:** enterprise_name, type_of_organisation, pan_number, aadhaar_number, mobile, email, official_address, state, district, pincode, bank_account_number, ifsc, major_activity (Manufacturing / Services), nic_code, investment_in_plant_machinery, annual_turnover

---

## Domain: Property / Legal

### 23. PROPERTY_REGISTRATION
**Display:** Property / Sale Deed Registration Form
**Tier:** 3 | **Domain:** Property / Legal

**Required Documents:** Sale Deed / Agreement, Encumbrance Certificate, Khata / Patta, Latest property tax receipt, Aadhaar (buyer + seller), PAN (buyer + seller), Passport-size photographs

**Key Fields:** seller_name, buyer_name, property_address, survey_number, area_sq_ft, sale_amount, stamp_duty_paid, registration_fee, seller_pan, buyer_pan, seller_aadhaar, buyer_aadhaar, witness_names

---

### 24. WILL_REGISTRATION
**Display:** Will Registration Form
**Tier:** 3 | **Domain:** Legal

**Required Documents:** Testator's Aadhaar, PAN, Passport-size photograph, Two witness Aadhaar copies, Draft Will document

**Key Fields:** testator_name, date_of_birth, aadhaar_number, address, witness_1_name, witness_1_aadhaar, witness_2_name, witness_2_aadhaar, beneficiary_names, property_bequeathed

---

## Adding a New Form

1. Open `backend/app/registry/form_registry.py`
2. Add a new entry to the `REGISTRY` dict:

```python
"YOUR_FORM_KEY": {
    "form_type":    "YOUR_FORM_KEY",
    "display_name": "Human-Readable Form Name",
    "tier":         1,         # 1-4
    "domain":       "Banking", # or Government, Insurance, etc.
    "required_docs": [
        {
            "doc_type":     "aadhaar",
            "display_name": "Aadhaar Card",
            "reason":       "WHY this doc is needed — be specific, cite regulations.",
        },
    ],
    "key_fields": ["applicant_name", "pan_number", ...],
    "reasoning_checks": [
        "Plain-language check that validate_agent will apply.",
    ],
    "aliases": [
        "form name variant 1", "form name variant 2",
    ],
},
```

3. Run tests: `.venv\Scripts\python.exe -m pytest -v`

> ⚠️ **No agent files need editing.** The orchestrator, document_guidance_agent, and
> form_type_agent all read from the registry dynamically.
