"""
scripts/generate_specimen_docs.py
----------------------------------
Generates the 5 specimen supporting documents provided by the user:
  1. Aadhaar Card
  2. PAN Card
  3. Salary Slip
  4. Bank Statement
  5. Agreement to Sell (Property)
Both as individual PDFs and as a unified multi-page PDF.
"""

import os
import pymupdf


def generate_specimen_docs(output_dir: str = "specimen_docs") -> dict[str, str]:
    os.makedirs(output_dir, exist_ok=True)

    # 1. Aadhaar Card
    doc_aadhaar = pymupdf.open()
    p = doc_aadhaar.new_page(width=595, height=842)
    p.insert_text(pymupdf.Point(72, 60), "SPECIMEN - FOR TESTING ONLY", fontsize=10, color=(0.5, 0.5, 0.5))
    p.insert_text(pymupdf.Point(72, 80), "NOT A VALID GOVERNMENT DOCUMENT", fontsize=10, color=(0.5, 0.5, 0.5))
    p.insert_text(pymupdf.Point(72, 120), "AADHAAR CARD (SPECIMEN)", fontsize=16, fontname="helv", color=(0.0, 0.4, 0.2))
    p.insert_text(pymupdf.Point(72, 170), "Name: Rohan Kumar Verma", fontsize=12)
    p.insert_text(pymupdf.Point(72, 200), "Date of Birth: 14/06/1990", fontsize=12)
    p.insert_text(pymupdf.Point(72, 230), "Gender: Male", fontsize=12)
    p.insert_text(pymupdf.Point(72, 260), "Aadhaar No.: 1234 5678 9012", fontsize=14, fontname="helv")
    p.insert_text(pymupdf.Point(72, 300), "Address:", fontsize=12, fontname="helv")
    p.insert_text(pymupdf.Point(72, 325), "Flat No. 302, Shreeji Residency, Near Vadodara Central Mall, Gotri Road", fontsize=10)
    p.insert_text(pymupdf.Point(72, 345), "Vadodara, Vadodara, Gujarat - 390021", fontsize=10)
    p.insert_text(pymupdf.Point(72, 780), "Unique Identification Authority of India (SPECIMEN FORMAT ONLY)", fontsize=8, color=(0.5, 0.5, 0.5))
    aadhaar_path = os.path.join(output_dir, "doc_aadhaar.pdf")
    doc_aadhaar.save(aadhaar_path)
    doc_aadhaar.close()

    # 2. PAN Card
    doc_pan = pymupdf.open()
    p = doc_pan.new_page(width=595, height=842)
    p.insert_text(pymupdf.Point(72, 60), "SPECIMEN - FOR TESTING ONLY", fontsize=10, color=(0.5, 0.5, 0.5))
    p.insert_text(pymupdf.Point(72, 80), "NOT A VALID GOVERNMENT DOCUMENT", fontsize=10, color=(0.5, 0.5, 0.5))
    p.insert_text(pymupdf.Point(72, 120), "PERMANENT ACCOUNT NUMBER CARD (SPECIMEN)", fontsize=16, fontname="helv", color=(0.6, 0.1, 0.1))
    p.insert_text(pymupdf.Point(72, 170), "Permanent Account Number: ABCDE1234F", fontsize=14, fontname="helv")
    p.insert_text(pymupdf.Point(72, 200), "Name: Rohan Kumar Verma", fontsize=12)
    p.insert_text(pymupdf.Point(72, 230), "Father's Name: Suresh Chandra Verma", fontsize=12)
    p.insert_text(pymupdf.Point(72, 260), "Date of Birth: 14/06/1990", fontsize=12)
    p.insert_text(pymupdf.Point(72, 780), "Income Tax Department (SPECIMEN FORMAT ONLY)", fontsize=8, color=(0.5, 0.5, 0.5))
    pan_path = os.path.join(output_dir, "doc_pan.pdf")
    doc_pan.save(pan_path)
    doc_pan.close()

    # 3. Salary Slip
    doc_sal = pymupdf.open()
    p = doc_sal.new_page(width=595, height=842)
    p.insert_text(pymupdf.Point(72, 60), "SPECIMEN - FOR TESTING ONLY", fontsize=10, color=(0.5, 0.5, 0.5))
    p.insert_text(pymupdf.Point(72, 80), "NOT A VALID GOVERNMENT DOCUMENT", fontsize=10, color=(0.5, 0.5, 0.5))
    p.insert_text(pymupdf.Point(72, 120), "SALARY SLIP (SPECIMEN)", fontsize=16, fontname="helv", color=(0.1, 0.2, 0.5))
    p.insert_text(pymupdf.Point(72, 150), "Nexbridge Software Solutions Pvt. Ltd.", fontsize=13, fontname="helv")
    p.insert_text(pymupdf.Point(72, 170), "Pay Slip for the month of: September 2026", fontsize=10)
    p.insert_text(pymupdf.Point(72, 210), "Employee Name: Rohan Kumar Verma", fontsize=11)
    p.insert_text(pymupdf.Point(72, 230), "Employee ID: NSS-2291", fontsize=11)
    p.insert_text(pymupdf.Point(72, 250), "Designation: Senior Software Engineer", fontsize=11)
    p.insert_text(pymupdf.Point(72, 270), "PAN: ABCDE1234F", fontsize=11)
    p.insert_text(pymupdf.Point(72, 310), "Basic Salary: Rs. 58,000", fontsize=11)
    p.insert_text(pymupdf.Point(72, 330), "HRA: Rs. 23,200", fontsize=11)
    p.insert_text(pymupdf.Point(72, 350), "Special Allowance: Rs. 13,800", fontsize=11)
    p.insert_text(pymupdf.Point(72, 380), "Gross Monthly Income: Rs. 95,000", fontsize=12, fontname="helv")
    p.insert_text(pymupdf.Point(72, 400), "Net Monthly Income: Rs. 82,400", fontsize=12, fontname="helv")
    sal_path = os.path.join(output_dir, "doc_salary_slip.pdf")
    doc_sal.save(sal_path)
    doc_sal.close()

    # 4. Bank Statement
    doc_bank = pymupdf.open()
    p = doc_bank.new_page(width=595, height=842)
    p.insert_text(pymupdf.Point(72, 60), "SPECIMEN - FOR TESTING ONLY", fontsize=10, color=(0.5, 0.5, 0.5))
    p.insert_text(pymupdf.Point(72, 80), "NOT A VALID GOVERNMENT DOCUMENT", fontsize=10, color=(0.5, 0.5, 0.5))
    p.insert_text(pymupdf.Point(72, 120), "BANK STATEMENT - SUMMARY (SPECIMEN)", fontsize=16, fontname="helv", color=(0.1, 0.3, 0.5))
    p.insert_text(pymupdf.Point(72, 160), "Account Holder Name: Rohan Kumar Verma", fontsize=11)
    p.insert_text(pymupdf.Point(72, 185), "Bank Name: Union National Bank", fontsize=11)
    p.insert_text(pymupdf.Point(72, 210), "Branch: Vadodara - Gotri Branch", fontsize=11)
    p.insert_text(pymupdf.Point(72, 235), "IFSC Code: UNBK0001234", fontsize=11, fontname="helv")
    p.insert_text(pymupdf.Point(72, 260), "Account Number: 0123456789012", fontsize=11, fontname="helv")
    p.insert_text(pymupdf.Point(72, 285), "Statement Period: 01 Jun 2026 - 31 Aug 2026", fontsize=10)
    p.insert_text(pymupdf.Point(72, 320), "Closing Balance: Rs. 1,90,550", fontsize=11)
    bank_path = os.path.join(output_dir, "doc_bank_statement.pdf")
    doc_bank.save(bank_path)
    doc_bank.close()

    # 5. Agreement to Sell
    doc_prop = pymupdf.open()
    p = doc_prop.new_page(width=595, height=842)
    p.insert_text(pymupdf.Point(72, 60), "SPECIMEN - FOR TESTING ONLY", fontsize=10, color=(0.5, 0.5, 0.5))
    p.insert_text(pymupdf.Point(72, 80), "NOT A VALID GOVERNMENT DOCUMENT", fontsize=10, color=(0.5, 0.5, 0.5))
    p.insert_text(pymupdf.Point(72, 120), "AGREEMENT TO SELL - PROPERTY (SPECIMEN)", fontsize=16, fontname="helv", color=(0.3, 0.2, 0.1))
    p.insert_text(pymupdf.Point(72, 160), "Purchaser (Applicant): Rohan Kumar Verma", fontsize=11)
    p.insert_text(pymupdf.Point(72, 185), "Seller: Amit Prakash Deshmukh", fontsize=11)
    p.insert_text(pymupdf.Point(72, 210), "Property Address:", fontsize=11, fontname="helv")
    p.insert_text(pymupdf.Point(72, 230), "Plot No. 47, Sunshine Enclave, Waghodia Road, Vadodara, Gujarat - 390019", fontsize=10)
    p.insert_text(pymupdf.Point(72, 265), "Agreed Property Value: Rs. 62,00,000", fontsize=12, fontname="helv")
    p.insert_text(pymupdf.Point(72, 290), "Date of Agreement: 05/09/2026", fontsize=11)
    p.insert_text(pymupdf.Point(72, 315), "Property Type: Residential Apartment (RERA Approved)", fontsize=11)
    p.insert_text(pymupdf.Point(72, 340), "Built-up Area: 1,180 sq. ft.", fontsize=11)
    prop_path = os.path.join(output_dir, "doc_property_agreement.pdf")
    doc_prop.save(prop_path)
    doc_prop.close()

    # Unified 5-page PDF
    unified = pymupdf.open()
    for pth in [aadhaar_path, pan_path, sal_path, bank_path, prop_path]:
        d = pymupdf.open(pth)
        unified.insert_pdf(d)
        d.close()
    unified_path = os.path.join(output_dir, "all_supporting_docs.pdf")
    unified.save(unified_path)
    unified.close()

    print(f"Generated 5 specimen docs + unified PDF in: {output_dir}")
    return {
        "aadhaar": aadhaar_path,
        "pan": pan_path,
        "salary_slip": sal_path,
        "bank_statement": bank_path,
        "property_doc": prop_path,
        "all": unified_path,
    }


if __name__ == "__main__":
    generate_specimen_docs()
