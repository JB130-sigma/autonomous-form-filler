# ⚙️ Engine Package Reference

> Complete reference for `backend/app/engine/` — the standalone 7-stage
> universal PDF form-filling pipeline.

---

## Overview

The engine package is a **self-contained, form-agnostic pipeline** that:
1. Automatically discovers every field in any PDF (comb, line, box, checkbox, etc.)
2. Maps those fields to a universal semantic ontology
3. Fills them from a typed user profile
4. Verifies the output against 8 quality checks
5. Emits a human-readable `fill_report.json`

It does **not** require the LangGraph agents or the form registry.
It is callable from the CLI, from tests, or programmatically.

---

## CLI Usage

```bash
cd backend
.venv\Scripts\python.exe -m app.engine.cli fill \
  --pdf blank_form.pdf \
  --profile user_profile.json \
  --out filled_form.pdf \
  [--sample]        # adds "SAMPLE – NOT FOR SUBMISSION" watermark
```

### Profile JSON Format

```json
{
  "people": [
    {
      "full_name": "Rajesh Kumar Sharma",
      "given_name": "Rajesh",
      "middle_name": "Kumar",
      "family_name": "Sharma",
      "date_of_birth": "15/08/1985",
      "gender": "Male",
      "pan": "ABCDE1234F",
      "aadhaar": "123456789012",
      "passport_number": "A1234567",
      "father_name": "Ramesh Sharma"
    }
  ],
  "addresses": [
    {
      "type": "permanent",
      "line1": "42 MG Road",
      "line2": "Koramangala",
      "city": "Bengaluru",
      "state": "Karnataka",
      "postal": "560034",
      "country": "India"
    }
  ],
  "contact": {
    "phone": "+919876543210",
    "email": "rajesh@example.com"
  },
  "employment": {
    "employer_name": "Infosys Limited",
    "designation": "Senior Engineer",
    "uan": "100123456789"
  },
  "financials": {
    "monthly_income": 85000,
    "annual_income": 1020000,
    "bank_account_number": "12345678901234",
    "ifsc": "SBIN0001234",
    "bank_name": "State Bank of India"
  },
  "raw_kv": {
    "father_name": "Ramesh Chandra Sharma",
    "mother_name": "Sunita Sharma"
  }
}
```

---

## Stage 0 — Triage (`triage.py`)

**Purpose:** Classify every page to choose the right fill strategy.

```python
from app.engine.triage import triage_pdf, PageType

results = triage_pdf("blank_form.pdf")
# results: list[PageTriage], one per page

# PageTriage fields:
# .page_index: int
# .page_type: PageType  →  ACROFORM | FLAT_VECTOR | SCANNED_IMAGE
# .rotation: int        →  0, 90, 180, 270
# .cropbox_offset: tuple[float, float]  →  (dx, dy)
# .has_rtl: bool        →  True if Arabic/Hebrew text detected
# .is_multi_column: bool
# .has_watermark: bool
```

**Page types:**
- `ACROFORM` — has interactive form fields → fill via widget API, then flatten
- `FLAT_VECTOR` — text + drawn rects/lines → geometry-based overlay
- `SCANNED_IMAGE` — image-only page → OCR + vision-based field detection

---

## Stage 1 — Field Discovery (`field_detector.py`)

**Purpose:** Find every fillable area in the PDF and build `FormSchema`.

```python
from app.engine.field_detector import detect_fields, FormSchema

schema: FormSchema = detect_fields("blank_form.pdf")
# Cached by SHA-256 fingerprint — same form is analyzed once

# FormSchema fields:
# .form_fingerprint: str   →  SHA-256 of page text + geometry
# .fields: list[FieldDefinition]
# .annotated_png_paths: list[str]  →  one PNG per page with field IDs overlaid
```

### Detected Field Types

| Type | Description | Fill Rule |
|------|-------------|-----------|
| `comb` | Equal-width small boxes in a row | One character per cell, centered |
| `line` | Underline or rule | Text placed just above the baseline |
| `box` | Single large rectangle | Left-padded, word-wrapped |
| `checkbox` | Small square | X or ✓ drawn inside the rect |
| `radio_group` | Group of circles/squares with option labels | Fill dot inside matched option |
| `table_cell` | Cell in a grid | Addressed by (row, column header) |
| `date_split` | DD / MM / YYYY cells | Each part in its cell |
| `protected` | Signature, photo, stamp, official use | Never filled |

### FieldDefinition

```python
class FieldDefinition(BaseModel):
    id: str                          # e.g. "field_p0_042"
    page: int
    label_text: str                  # nearest associated label
    section: Optional[str]
    field_type: str                  # comb | line | box | checkbox | ...
    geometry: tuple[float,float,float,float]  # x0, y0, x1, y1
    capacity_width: float
    max_chars: Optional[int]
    semantic_type: Optional[str]     # from semantic_typer
    confidence: float
    required: bool
    fallback_policy: str             # "N/A" | "dash" | "blank"
    is_protected: bool
    cells: list[tuple]               # for comb fields
    options: list[FieldOption]       # for checkbox/radio
    conditional_on: Optional[str]    # e.g. "nri_status == yes"
    repeat_group: Optional[str]
```

---

## Stage 2 — Semantic Typing (`semantic_typer.py`)

**Purpose:** Map every discovered field to a universal semantic type.

```python
from app.engine.semantic_typer import infer_semantic_type

sem_type, confidence = infer_semantic_type(
    label_text="Date of Birth",
    section="Personal Details",
    field_type="date_split",
)
# → ("date.birth", 0.95)
```

### Semantic Type Ontology (partial)

| Category | Types |
|----------|-------|
| Person | `person.full_name`, `person.given_name`, `person.family_name`, `person.father_name`, `person.gender` |
| Date | `date.birth`, `date.issue`, `date.expiry`, `date.signing`, `date.joining` |
| ID | `id.national` (Aadhaar), `id.tax` (PAN), `id.passport`, `id.driving_licence`, `id.voter`, `id.uan` |
| Contact | `contact.phone`, `contact.email` |
| Address | `address.line1`, `address.line2`, `address.city`, `address.state`, `address.postal`, `address.country` |
| Money | `money.amount`, `money.currency`, `money.words` |
| Bank | `bank.account_number`, `bank.ifsc`, `bank.name`, `bank.branch` |
| Employer | `employer.name`, `employer.address`, `employer.uan` |
| Boolean | `yes_no`, `enum` |
| Other | `free_text`, `signature`, `place.signing`, `quantity.area`, `percentage` |

---

## Stage 3 — Canonical Profile (`canonical_profile.py`)

**Purpose:** A single typed, sourced, conflict-resolved user data store.

```python
from app.engine.canonical_profile import CanonicalProfile

profile = CanonicalProfile.from_json("user_profile.json")

# Get a value by semantic type
name = profile.get_semantic_value("person.full_name")
pan  = profile.get_semantic_value("id.tax")
dob  = profile.get_semantic_value("date.birth")
```

### Authority Hierarchy (conflict resolution)

| Priority | Source | Authority Score |
|----------|--------|----------------|
| 1 (highest) | Government-issued ID (Aadhaar, Passport) | 4 |
| 2 | Official statement (salary slip, bank statement) | 3 |
| 3 | User-entered data | 2 |
| 4 (lowest) | Inferred / extracted | 1 |

When two sources disagree, the higher-authority source wins. Conflicts are logged
to `warnings` in the fill report.

---

## Stage 4 — Validators (`validators.py`)

**Purpose:** Country-aware pluggable validators for every semantic type.

```python
from app.engine.validators import (
    validate_aadhaar,
    validate_pan,
    validate_ifsc,
    validate_phone,
    validate_iban,
    validate_us_ssn,
    validate_uk_nino,
    validate_vin,
    validate_email,
    is_junk_or_boilerplate,
)

result = validate_aadhaar("1234 5678 9012")
# ValidationResult:
# .is_valid: True
# .normalized_value: "123456789012"
# .error: None

result = validate_pan("ABCDE1234F")
# .is_valid: True
# .normalized_value: "ABCDE1234F"

is_junk, reason = is_junk_or_boilerplate("Name", form_labels=["Name", "DOB"])
# → (True, "Value matches a known form label")
```

### Registered Validators

| Validator | Algorithm | Country |
|-----------|-----------|---------|
| Aadhaar | Verhoeff checksum + 12-digit length | India |
| PAN | Regex `[A-Z]{5}[0-9]{4}[A-Z]` | India |
| IFSC | 4-letter bank code + 0 + 6 alphanumeric | India |
| IBAN | Mod-97 check (ISO 13616) | International |
| Phone (E.164) | `+[1-9][0-9]{7,14}` | International |
| US SSN | Format `XXX-XX-XXXX`, area code rules | USA |
| UK NINO | Format `[A-CEGHJ-PR-TW-Z]{2}[0-9]{6}[A-D]` | UK |
| VIN | 17-character WMI+VDS+VIS | International |
| Email | RFC 5322 simplified regex | International |

---

## Stage 4 — Normalizers (`normalizers.py`)

**Purpose:** Pure, unit-tested transformers that convert raw values into
exactly the string to be written on the form.

```python
from app.engine.normalizers import (
    normalize_name,
    normalize_date,
    normalize_amount,
    normalize_text,
    calculate_field_fit,
    match_option_choice,
)

normalize_name("rajesh kumar sharma", target_format="full", uppercase=True)
# → "RAJESH KUMAR SHARMA"

normalize_name("Sharma, Rajesh Kumar", target_format="surname_first")
# → "SHARMA RAJESH KUMAR"

normalize_date("15-08-1985", comb_mode=False)
# → "15/08/1985"

normalize_date("1985-08-15", comb_mode=True)  # for comb fields (digits only)
# → "15081985"

normalize_amount("1,23,456.78", style="indian", decimals=0)
# → "123457"

normalize_amount("$1,234.56", style="western", decimals=2)
# → "1234.56"

match_option_choice("Male", ["Male", "Female", "Other"])
# → "Male"

match_option_choice("MALE", ["Male", "Female", "Other"])
# → "Male"  (case-insensitive)

match_option_choice("female", ["Male", "Female", "Other"])
# → "Female"  (exact-first avoids "male" matching inside "female")

fitted_val, font_size = calculate_field_fit(
    "RAJESH KUMAR SHARMA KRISHNAMURTHY",
    field_width=120.0,
    base_font_size=9.0,
    min_font_size=6.0,
)
# Returns abbreviated/fitted value and chosen font size
```

---

## Stage 5 — Mapper (`mapper.py`)

**Purpose:** Produce the complete `MappingPlan` connecting schema fields to profile values.

```python
from app.engine.mapper import map_schema_to_profile, MappingPlan

plan: MappingPlan = map_schema_to_profile(schema, profile)
# plan.fields: list[MappedField]
# plan.needs_review_count: int
# plan.filled_count: int
```

### Action Decisions

| Condition | Action |
|-----------|--------|
| Field is protected | `"protected"` |
| Field is checkbox/radio, option matched | `"tick"` |
| Field is checkbox/radio, no match | `"n_a"` or `"blank"` |
| Value found and valid | `"fill"` |
| Value is junk/boilerplate | `"needs_review"` |
| Value missing, field required | `"needs_review"` |
| Value missing, field optional | `"n_a"` or `"blank"` |

---

## Stage 5 — Renderer (`renderer.py`)

**Purpose:** Physically write values onto the PDF.

```python
from app.engine.renderer import render_plan

render_plan(
    input_pdf_path="blank_form.pdf",
    plan=plan,                        # MappingPlan from mapper
    output_pdf_path="filled_form.pdf",
    sample_mode=False,                # True adds watermark
)
```

### Rendering Rules

| Field Type | Rendering Method |
|------------|----------------|
| AcroForm widget | PyMuPDF widget API → then flatten |
| Comb | Character centered in each cell rect |
| Line | Text baseline just above the line |
| Box | Left-padded, word-wrapped within rect |
| Checkbox | Vector X mark inside the rect |
| Radio | Filled dot inside the matched option circle |
| Protected | Nothing drawn |

Text color: configurable (default `#0000FF` — blue).
Font: Unicode font covering Latin, Devanagari, Arabic, CJK.

---

## Stage 6 — Verifier (`verifier.py`)

**Purpose:** 8-point quality assurance after filling.

```python
from app.engine.verifier import verify_filled_pdf, FillReport

report: FillReport = verify_filled_pdf(
    output_pdf_path="filled_form.pdf",
    plan=plan,
    report_output_path="fill_report.json",  # optional
)
```

### 8 Verification Checks

| # | Check | Failure Action |
|---|-------|---------------|
| 1 | **Geometry** | Every drawn item inside its field rect | FAILED |
| 2 | **Capacity** | Text width ≤ field width at chosen font size | WARNING |
| 3 | **Format** | Written value re-validates against semantic type | FAILED |
| 4 | **Label Leakage** | Value ≠ any form label, header, boilerplate | FAILED |
| 5 | **Round-Trip** | Text re-extracted from PDF equals written value | WARNING |
| 6 | **Coverage** | Every non-protected field is filled, N/A'd, or reported | FAILED |
| 7 | **Consistency** | Cross-field rules pass | FAILED |
| 8 | **Visual QA** | Vision model confirms placement (planned) | — |

---

## Stage 7 — Guidance (`guidance.py`)

**Purpose:** Human-readable explanations for every unfilled or problematic field.

```python
from app.engine.guidance import (
    build_field_guidance,
    explain_terms_in_label,
    build_human_readable_checklist,
    explain_term,
)

# Get explanations for hard terms in a field label
terms = explain_terms_in_label("IFSC Code / UAN Number")
# → [("IFSC", "Indian Financial System Code — 11-char..."),
#    ("UAN",  "Universal Account Number — 12-digit...")]

# Build guidance block for a needs_review field
guidance = build_field_guidance(
    label="UAN Number",
    action="needs_review",
    reason="Required field 'UAN Number' is missing from user data.",
    semantic_type="id.uan",
)
# guidance["summary"]     → "This field ('UAN Number') could not be filled because..."
# guidance["action_hint"] → "Please supply your UAN number. Find it on your..."
# guidance["term_help"]   → "Term reference:\n• UAN: Universal Account Number..."

# Generate Markdown checklist for UI
checklist_md = build_human_readable_checklist(report.needs_review)
# → "## 📋 Action Required – Fields Needing Your Input\n..."

# Direct term lookup
explain_term("cibil")
# → "Credit score from TransUnion CIBIL — a number (300–900)..."
```

### Glossary Coverage (80+ terms)

**Indian financial/tax:** PAN, TAN, UAN, PF, EPF, ESIC, GSTIN, CIBIL, CIN, DIN
**Banking:** IFSC, MICR, RTGS, NEFT, IMPS, UPI, NRE, NRO
**Identity:** Aadhaar, UID, Enrolment ID, HoF, Non-ECR, ECR
**Property:** RERA, OC, CC, Khata, EC, Patta, RTC
**Finance:** LTV, EMI, DSCR, DPR, NOC, CKYC
**Medical:** UHID, ABHA, PMJAY, TLC, ESR, BMI
**HR/Tax:** CTC, TDS, Form 16, Form 26AS, ITR, NPS, PRAN, Gratuity
**Visa/Passport:** MRZ, DOE, DOI, POI, POA, POR, DOR
**Legal:** LOI, MOU, SPA, POA, Affidavit, Apostille, Indemnity
