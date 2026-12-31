"""
app/engine/canonical_profile.py
-------------------------------
Stage 3: Canonical Profile (Typed, Sourced, Validated).
Holds normalized profile data independent of any form:
- people[], addresses[], employment[], financials[], assets[], documents[]
- Value metadata: source (file+page, user, inferred), confidence, verified_at, authority_level
- Conflict resolution: Government ID (4) > Official Statement (3) > User Typed (2) > Inferred (1)
"""

from __future__ import annotations

import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class ProfileValue(BaseModel):
    value: Any
    source: str = "user_input"
    confidence: float = 1.0
    verified_at: str = Field(default_factory=lambda: datetime.datetime.now().isoformat())
    authority_level: int = 2  # 1=Inferred, 2=User Typed, 3=Official Doc, 4=Govt ID


class Person(BaseModel):
    full_name: Optional[str] = None
    given_name: Optional[str] = None
    family_name: Optional[str] = None
    father_name: Optional[str] = None
    mother_name: Optional[str] = None
    gender: Optional[str] = None
    dob: Optional[str] = None
    tax_id: Optional[str] = None
    national_id: Optional[str] = None
    passport_no: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None


class Address(BaseModel):
    line: Optional[str] = None
    city: Optional[str] = None
    region: Optional[str] = None  # state / province
    postal: Optional[str] = None  # pincode / zip
    country: Optional[str] = "India"
    address_type: str = "permanent"  # permanent | current | office


class Employment(BaseModel):
    employer_name: Optional[str] = None
    designation: Optional[str] = None
    monthly_income: Optional[float] = None
    annual_income: Optional[float] = None


class Financials(BaseModel):
    bank_account_number: Optional[str] = None
    ifsc: Optional[str] = None
    iban: Optional[str] = None
    bank_name: Optional[str] = None
    branch_name: Optional[str] = None
    requested_loan_amount: Optional[float] = None
    property_value: Optional[float] = None


class Asset(BaseModel):
    asset_type: str = "vehicle"  # vehicle | property
    make: Optional[str] = None
    model: Optional[str] = None
    chassis_number: Optional[str] = None
    engine_number: Optional[str] = None
    fuel_type: Optional[str] = None
    seating_capacity: Optional[str] = None
    color: Optional[str] = None
    valuation: Optional[float] = None


class CanonicalProfile(BaseModel):
    primary_person: Person = Field(default_factory=Person)
    addresses: list[Address] = Field(default_factory=list)
    employment: Employment = Field(default_factory=Employment)
    financials: Financials = Field(default_factory=Financials)
    assets: list[Asset] = Field(default_factory=list)
    raw_kv: dict[str, ProfileValue] = Field(default_factory=dict)
    conflicts: dict[str, list[ProfileValue]] = Field(default_factory=dict)

    def get_semantic_value(self, semantic_type: str) -> Optional[Any]:
        """Lookup normalized value corresponding to a semantic concept."""
        if not semantic_type:
            return None

        sem_lower = semantic_type.lower().strip()

        # 1. Direct or alias search in raw_kv
        kv_aliases: dict[str, list[str]] = {
            "person.full_name": ["applicant_name", "full_name", "owner_name", "name"],
            "person.father_name": ["father_name", "care_of"],
            "person.spouse_name": ["spouse_name"],
            "person.gender": ["gender", "sex"],
            "person.marital_status": ["marital_status"],
            "person.residential_status": ["residential_status"],
            "person.age": ["age", "applicant_age"],
            "date.birth": ["dob", "date_of_birth"],
            "date.agreement": ["agreement_date", "invoice_date"],
            "id.tax": ["pan_number", "pan"],
            "id.national": ["aadhaar_number", "aadhaar"],
            "id.ifsc": ["ifsc_code", "ifsc"],
            "id.bank_account": ["bank_account_number", "account_number"],
            "contact.phone": ["mobile", "mobile_number", "phone"],
            "contact.email": ["email", "email_id"],
            "address.line1": ["address_line1", "address", "permanent_address"],
            "address.line2": ["address_line2"],
            "address.line3": ["address_line3"],
            "address.line": ["address", "permanent_address", "residential_address", "property_address"],
            "address.city": ["city", "district"],
            "address.district": ["district", "city"],
            "address.region": ["state", "state_name"],
            "address.postal": ["pincode", "pin_code", "pin"],
            "address.country": ["country"],
            "address.residential_type": ["residential_type"],
            "employment.employer_name": ["employer_name", "company_name"],
            "employment.designation": ["designation", "occupation"],
            "employment.occupation": ["occupation", "employment_type", "designation"],
            "financials.bank_name": ["bank_name"],
            "financials.branch_name": ["branch_name"],
            "financials.gross_monthly_income": ["gross_monthly_income", "monthly_salary"],
            "financials.net_monthly_income": ["net_monthly_income"],
            "financials.annual_income": ["annual_income", "household_annual_income"],
            "financials.requested_loan_amount": ["requested_loan_amount", "requested_amount", "loan_amount"],
            "financials.property_value": ["property_value"],
            "financials.tenure_months": ["tenure_months", "tenure"],
            "financials.loan_purpose": ["loan_purpose", "purpose"],
            "financials.repayment_mode": ["repayment_mode"],
            "financials.collateral_type": ["collateral_type"],
            "property.project_name": ["project_name"],
            "property.type": ["property_type"],
            "property.seller_name": ["seller_name"],
            "quantity.area": ["built_up_area", "super_built_up_area"],
            "vehicle.ownership_type": ["ownership_type"],
            "vehicle.condition": ["vehicle_condition"],
        }
        for alias in kv_aliases.get(sem_lower, []):
            if alias in self.raw_kv and self.raw_kv[alias].value is not None:
                return self.raw_kv[alias].value

        for k, pv in self.raw_kv.items():
            k_clean = k.lower().strip().replace("_", " ")
            s_clean = sem_lower.replace("_", " ")
            if k_clean == s_clean or k_clean.replace("person.", "") == s_clean:
                return pv.value

        # 2. Check structured object attributes
        p = self.primary_person
        if sem_lower in ("person.full_name", "full_name", "applicant_name", "name", "name of applicant"):
            return p.full_name or (f"{p.given_name} {p.family_name}".strip() if p.given_name else None)
        elif sem_lower in ("person.given_name", "first_name", "given_name"):
            return p.given_name or (p.full_name.split()[0] if p.full_name else None)
        elif sem_lower in ("person.middle_name", "middle_name"):
            parts = p.full_name.split() if p.full_name else []
            return " ".join(parts[1:-1]) if len(parts) > 2 else None
        elif sem_lower in ("person.family_name", "last_name", "surname"):
            return p.family_name or (p.full_name.split()[-1] if p.full_name and len(p.full_name.split()) > 1 else None)
        elif sem_lower in ("person.father_name", "father_name", "father's name", "care_of"):
            return p.father_name
        elif sem_lower in ("person.gender", "gender", "sex"):
            return p.gender
        elif sem_lower in ("date.birth", "dob", "date_of_birth"):
            return p.dob
        elif sem_lower in ("id.tax", "pan", "pan_number"):
            return p.tax_id
        elif sem_lower in ("id.national", "aadhaar", "aadhaar_number"):
            return p.national_id
        elif sem_lower in ("id.passport", "passport", "passport_no"):
            return p.passport_no
        elif sem_lower in ("contact.phone", "phone", "mobile", "contact_no"):
            return p.phone
        elif sem_lower in ("contact.email", "email", "e-mail"):
            return p.email

        # Addresses (with parsed line1/line2/line3 fallback)
        if self.addresses:
            addr = self.addresses[0]
            if sem_lower in ("address.line", "address", "permanent_address", "residential_address"):
                return addr.line
            elif sem_lower in ("address.line1", "address.line2", "address.line3") and addr.line:
                from app.engine.address_parser import parse_indian_address, split_address_lines
                parsed = parse_indian_address(addr.line)
                lines = split_address_lines(parsed, max_lines=3, max_line_len=41)
                idx = {"address.line1": 0, "address.line2": 1, "address.line3": 2}[sem_lower]
                # Avoid repeating parts of address_line1 in address_line2 when line1 already covers it
                if sem_lower == "address.line2" and "address_line1" in self.raw_kv:
                    l1_val = str(self.raw_kv["address_line1"].value).lower()
                    if lines[1] and lines[1].lower() in l1_val:
                        return None
                return lines[idx] or (addr.line if idx == 0 else None)
            elif sem_lower in ("address.city", "city", "address.district", "district"):
                return addr.city
            elif sem_lower in ("address.region", "state", "region"):
                return addr.region
            elif sem_lower in ("address.postal", "pincode", "postal_code", "zip"):
                return addr.postal
            elif sem_lower in ("address.country", "country"):
                return addr.country

        # Employment & Financials
        e = self.employment
        if sem_lower in ("employment.employer_name", "employer_name"):
            return e.employer_name
        elif sem_lower in ("employment.designation", "designation", "employment.occupation"):
            return e.designation
        elif sem_lower in ("financials.annual_income", "annual_income") and e.annual_income is not None:
            return e.annual_income
        elif sem_lower in ("financials.gross_monthly_income", "gross_monthly_income") and e.monthly_income is not None:
            return e.monthly_income

        f = self.financials
        if sem_lower in ("financials.ifsc", "id.ifsc", "ifsc", "ifsc_code"):
            return f.ifsc
        elif sem_lower in ("financials.bank_account", "id.bank_account", "bank_account_number", "account_number"):
            return f.bank_account_number
        elif sem_lower in ("financials.bank_name", "bank_name"):
            return f.bank_name
        elif sem_lower in ("financials.branch_name", "branch_name"):
            return f.branch_name
        elif sem_lower in ("financials.requested_loan_amount", "requested_loan_amount"):
            return f.requested_loan_amount
        elif sem_lower in ("financials.property_value", "property_value"):
            return f.property_value
        elif sem_lower in ("money.amount", "amount", "salary", "loan_amount"):
            return f.requested_loan_amount or f.property_value
        elif sem_lower in ("id.registration", "chassis_number", "engine_number"):
            if self.assets:
                return self.assets[0].chassis_number or self.assets[0].engine_number

        return None

    def set_value(self, key: str, val: Any, source: str = "user", confidence: float = 1.0, authority: int = 2):
        """Sets a value with conflict tracking and resolution by authority level."""
        if val is None or str(val).strip() == "":
            return

        new_pv = ProfileValue(
            value=val,
            source=source,
            confidence=confidence,
            authority_level=authority,
        )

        if key in self.raw_kv:
            existing = self.raw_kv[key]
            if str(existing.value).strip().lower() != str(val).strip().lower():
                self.conflicts.setdefault(key, [existing]).append(new_pv)
            # Only overwrite if new authority >= existing authority
            if authority < existing.authority_level:
                return

        self.raw_kv[key] = new_pv

        # Sync to structured fields if applicable
        if key in ("applicant_name", "full_name", "person.full_name"):
            self.primary_person.full_name = str(val).strip()
        elif key in ("pan", "pan_number", "id.tax"):
            self.primary_person.tax_id = str(val).strip().upper()
        elif key in ("aadhaar", "aadhaar_number", "id.national"):
            self.primary_person.national_id = str(val).strip()
        elif key in ("dob", "date_of_birth", "date.birth"):
            self.primary_person.dob = str(val).strip()
        elif key in ("gender", "sex", "person.gender"):
            self.primary_person.gender = str(val).strip().capitalize()
        elif key in ("father_name", "person.father_name"):
            self.primary_person.father_name = str(val).strip()
        elif key in ("mobile", "mobile_number", "phone", "contact.phone"):
            self.primary_person.phone = str(val).strip()
        elif key in ("email", "contact.email"):
            self.primary_person.email = str(val).strip()
        elif key in ("address", "permanent_address", "address.line"):
            if not self.addresses:
                self.addresses.append(Address(line=str(val).strip()))
            else:
                self.addresses[0].line = str(val).strip()
        elif key in ("pincode", "pin_code", "postal_code", "pin", "address.postal"):
            if not self.addresses:
                self.addresses.append(Address(postal=str(val).strip()))
            else:
                self.addresses[0].postal = str(val).strip()
        elif key in ("city", "district", "address.city"):
            if not self.addresses:
                self.addresses.append(Address(city=str(val).strip()))
            else:
                self.addresses[0].city = str(val).strip()
        elif key in ("state", "address.region"):
            if not self.addresses:
                self.addresses.append(Address(region=str(val).strip()))
            else:
                self.addresses[0].region = str(val).strip()
        elif key in ("employer_name",):
            self.employment.employer_name = str(val).strip()
        elif key in ("designation",):
            self.employment.designation = str(val).strip()
        elif key in ("ifsc", "ifsc_code"):
            self.financials.ifsc = str(val).strip().upper()
        elif key in ("bank_account_number", "account_number"):
            self.financials.bank_account_number = str(val).strip()
        elif key in ("bank_name",):
            self.financials.bank_name = str(val).strip()
        elif key in ("branch_name",):
            self.financials.branch_name = str(val).strip()
        elif key in ("chassis_number", "chassis_no"):
            if not self.assets:
                self.assets.append(Asset(chassis_number=str(val).strip()))
            else:
                self.assets[0].chassis_number = str(val).strip()
        elif key in ("engine_number", "engine_no"):
            if not self.assets:
                self.assets.append(Asset(engine_number=str(val).strip()))
            else:
                self.assets[0].engine_number = str(val).strip()


def _flatten_profile_dict(data: dict[str, Any]) -> dict[str, Any]:
    """Flatten nested golden-style profile dicts (applicant, address, employment, loan, property, bank, vehicle) safely."""
    flat: dict[str, Any] = {}
    for k, v in data.items():
        if str(k).startswith("_"):
            continue
        if isinstance(v, dict):
            if k == "address" and ("permanent" in v or "current" in v):
                perm = v.get("permanent") or {}
                if isinstance(perm, dict):
                    parts = [perm.get("line1", ""), perm.get("line2", ""), perm.get("city", ""), perm.get("state", ""), perm.get("pin", "")]
                    flat["address"] = ", ".join(str(p).strip() for p in parts if str(p).strip())
                    if perm.get("line1"):
                        flat["address_line1"] = perm["line1"]
                    if perm.get("line2"):
                        flat["address_line2"] = perm["line2"]
                    if perm.get("city"):
                        flat["city"] = perm["city"]
                    if perm.get("district"):
                        flat["district"] = perm["district"]
                    if perm.get("state"):
                        flat["state"] = perm["state"]
                    if perm.get("pin"):
                        flat["pincode"] = perm["pin"]
            elif k == "address":
                parts = [v.get("house", ""), v.get("building", ""), v.get("locality", ""), v.get("city", ""), v.get("state", ""), v.get("pin", "")]
                flat["address"] = ", ".join(str(p).strip() for p in parts if str(p).strip())
                for sk, sv in v.items():
                    if sv is not None and not isinstance(sv, dict):
                        flat[sk] = sv
            else:
                for sk, sv in v.items():
                    if str(sk).startswith("_"):
                        continue
                    if isinstance(sv, dict):
                        flat.update(_flatten_profile_dict({sk: sv}))
                    elif sv is not None:
                        flat.setdefault(sk, sv)
        else:
            flat[k] = v
    if "tenure_years" in flat and "tenure_months" not in flat:
        try:
            flat["tenure_months"] = int(flat["tenure_years"]) * 12
        except Exception:
            pass
    return flat


def build_canonical_profile_from_dict(data: dict[str, Any]) -> CanonicalProfile:
    """Builds a CanonicalProfile instance from flat or nested dictionary input."""
    profile = CanonicalProfile()
    flat = _flatten_profile_dict(data)
    for k, v in flat.items():
        if v is not None and str(v).strip():
            authority = 2  # user default
            if k in ("pan_number", "aadhaar_number", "passport"):
                authority = 4
            profile.set_value(k, v, source="input_data", confidence=1.0, authority=authority)
    return profile
