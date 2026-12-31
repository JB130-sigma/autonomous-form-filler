"""
scripts/generate_sbi_form.py
-----------------------------
Generates a realistic 9-page SBI Home Loan Application PDF
matching the text and structure provided in the user prompt.
"""

import os
import pymupdf


def generate_sbi_home_loan_pdf(output_path: str = "sbi_home_loan_application.pdf") -> str:
    doc = pymupdf.open()

    # Page 1: Cover page
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text(pymupdf.Point(72, 100), "STATE BANK OF INDIA", fontsize=18, fontname="helv", color=(0.0, 0.2, 0.6))
    p1.insert_text(pymupdf.Point(72, 130), "SBI HOME LOANS", fontsize=16, fontname="helv", color=(0.0, 0.3, 0.7))
    p1.insert_text(pymupdf.Point(72, 250), "HOME LOAN", fontsize=28, fontname="helv", color=(0.1, 0.1, 0.1))
    p1.insert_text(pymupdf.Point(72, 290), "APPLICATION FORM", fontsize=22, fontname="helv", color=(0.1, 0.1, 0.1))
    p1.insert_text(pymupdf.Point(72, 750), "Page 1 of 9 — Cover Page", fontsize=9, color=(0.5, 0.5, 0.5))

    # Page 2: Personal Details (Form A)
    p2 = doc.new_page(width=595, height=842)
    p2.insert_text(pymupdf.Point(72, 70), "FORM – A (PERSONAL DETAILS)", fontsize=14, fontname="helv", color=(0.0, 0.2, 0.6))
    p2.insert_text(pymupdf.Point(72, 110), "Applicant Name: ________________________________________________", fontsize=11)
    p2.insert_text(pymupdf.Point(72, 140), "Date of Birth: ______________    Gender: [ ] Male  [ ] Female", fontsize=11)
    p2.insert_text(pymupdf.Point(72, 170), "PAN Number: _________________    Aadhaar / UID No: _________________", fontsize=11)
    p2.insert_text(pymupdf.Point(72, 200), "Mobile: _____________________    Email: ____________________________", fontsize=11)
    p2.insert_text(pymupdf.Point(72, 230), "Father's Name: ________________________________________________", fontsize=11)
    p2.insert_text(pymupdf.Point(72, 260), "Spouse's Name: ________________________________________________", fontsize=11)
    p2.insert_text(pymupdf.Point(72, 300), "Residential / Permanent Address:", fontsize=12, fontname="helv")
    p2.insert_text(pymupdf.Point(72, 325), "Address Line 1: _______________________________________________", fontsize=10)
    p2.insert_text(pymupdf.Point(72, 350), "Address Line 2: _______________________________________________", fontsize=10)
    p2.insert_text(pymupdf.Point(72, 375), "City: ____________________  State: ________________  PIN: ______", fontsize=10)
    p2.insert_text(pymupdf.Point(72, 750), "Page 2 of 9 — Personal Details", fontsize=9, color=(0.5, 0.5, 0.5))

    # Page 3: Current Address & Income
    p3 = doc.new_page(width=595, height=842)
    p3.insert_text(pymupdf.Point(72, 70), "CURRENT ADDRESS & DECLARATION", fontsize=14, fontname="helv", color=(0.0, 0.2, 0.6))
    p3.insert_text(pymupdf.Point(72, 110), "Current Address Line 1: _______________________________________", fontsize=10)
    p3.insert_text(pymupdf.Point(72, 140), "Household Annual Income: Rs. __________________________________", fontsize=11)
    p3.insert_text(pymupdf.Point(72, 170), "Residential Type: [ ] Owned  [ ] Rented  [ ] Company Lease", fontsize=10)
    p3.insert_text(pymupdf.Point(72, 750), "Page 3 of 9 — Address Details", fontsize=9, color=(0.5, 0.5, 0.5))

    # Page 4: Employment Details (Form B)
    p4 = doc.new_page(width=595, height=842)
    p4.insert_text(pymupdf.Point(72, 70), "FORM B - EMPLOYMENT DETAILS", fontsize=14, fontname="helv", color=(0.0, 0.2, 0.6))
    p4.insert_text(pymupdf.Point(72, 110), "Occupation: [ ] Salaried  [ ] Self-Employed  [ ] Business", fontsize=11)
    p4.insert_text(pymupdf.Point(72, 140), "Employer Name: _______________________________________________", fontsize=11)
    p4.insert_text(pymupdf.Point(72, 170), "Gross Monthly Income: Rs. ____________________________________", fontsize=11)
    p4.insert_text(pymupdf.Point(72, 200), "Net Monthly Income: Rs. ______________________________________", fontsize=11)
    p4.insert_text(pymupdf.Point(72, 750), "Page 4 of 9 — Employment Details", fontsize=9, color=(0.5, 0.5, 0.5))

    # Page 5: Loan Details (Form C)
    p5 = doc.new_page(width=595, height=842)
    p5.insert_text(pymupdf.Point(72, 70), "FORM- C (LOAN DETAILS)", fontsize=14, fontname="helv", color=(0.0, 0.2, 0.6))
    p5.insert_text(pymupdf.Point(72, 110), "Purpose: [ ] Purchase of Flat  [ ] Construction  [ ] Plot", fontsize=11)
    p5.insert_text(pymupdf.Point(72, 140), "Requested Loan Amount: Rs. ___________________________________", fontsize=11)
    p5.insert_text(pymupdf.Point(72, 170), "Repayment Mode: [ ] NACH  [ ] Standing Instruction", fontsize=11)
    p5.insert_text(pymupdf.Point(72, 200), "Tenure (Months): _____________________________________________", fontsize=11)
    p5.insert_text(pymupdf.Point(72, 750), "Page 5 of 9 — Loan Details", fontsize=9, color=(0.5, 0.5, 0.5))

    # Page 6: Property Details (Form D)
    p6 = doc.new_page(width=595, height=842)
    p6.insert_text(pymupdf.Point(72, 70), "Form D - PROPERTY DETAILS", fontsize=14, fontname="helv", color=(0.0, 0.2, 0.6))
    p6.insert_text(pymupdf.Point(72, 110), "Project Name: ________________________________________________", fontsize=11)
    p6.insert_text(pymupdf.Point(72, 140), "Property Value / Total Cost: Rs. _____________________________", fontsize=11)
    p6.insert_text(pymupdf.Point(72, 170), "Super Built-up Area (Sq Ft): _________________________________", fontsize=11)
    p6.insert_text(pymupdf.Point(72, 750), "Page 6 of 9 — Property Details", fontsize=9, color=(0.5, 0.5, 0.5))

    # Page 7: Collateral Details
    p7 = doc.new_page(width=595, height=842)
    p7.insert_text(pymupdf.Point(72, 70), "COLLATERAL DETAILS", fontsize=14, fontname="helv", color=(0.0, 0.2, 0.6))
    p7.insert_text(pymupdf.Point(72, 110), "Collateral Type: [ ] Immovable Property  [ ] Term Deposit", fontsize=11)
    p7.insert_text(pymupdf.Point(72, 140), "Collateral Value: Rs. ________________________________________", fontsize=11)
    p7.insert_text(pymupdf.Point(72, 750), "Page 7 of 9 — Collateral", fontsize=9, color=(0.5, 0.5, 0.5))

    # Page 8: Insurance & Declarations (Form E)
    p8 = doc.new_page(width=595, height=842)
    p8.insert_text(pymupdf.Point(72, 70), "FORM E – INSURANCE & DECLARATIONS", fontsize=14, fontname="helv", color=(0.0, 0.2, 0.6))
    p8.insert_text(pymupdf.Point(72, 110), "Do you wish life cover for Home Loan: [ ] Yes  [ ] No", fontsize=11)
    p8.insert_text(pymupdf.Point(72, 140), "Need Suraksha Loan for Life premium: [ ] Yes  [ ] No", fontsize=11)
    p8.insert_text(pymupdf.Point(72, 750), "Page 8 of 9 — Insurance", fontsize=9, color=(0.5, 0.5, 0.5))

    # Page 9: Consent & Acknowledgement Receipt
    p9 = doc.new_page(width=595, height=842)
    p9.insert_text(pymupdf.Point(72, 70), "CONSENT -CUM-DECLARATION (FOR ALL APPLICANTS)", fontsize=14, fontname="helv", color=(0.0, 0.2, 0.6))
    p9.insert_text(pymupdf.Point(72, 100), "I/We certify that all information provided in this application is true and correct.", fontsize=10)
    p9.insert_text(pymupdf.Point(72, 130), "Signature of Applicant: _____________________    Date: _________________", fontsize=11)
    p9.insert_text(pymupdf.Point(72, 180), "ACKNOWLEDGEMENT RECEIPT (Customer Copy)", fontsize=12, fontname="helv", color=(0.0, 0.2, 0.6))
    p9.insert_text(pymupdf.Point(72, 210), "Application received on behalf of State Bank of India.", fontsize=10)
    p9.insert_text(pymupdf.Point(72, 750), "Page 9 of 9 — Acknowledgement", fontsize=9, color=(0.5, 0.5, 0.5))

    doc.save(output_path)
    doc.close()
    print(f"Generated 9-page SBI Home Loan PDF at: {output_path}")
    return output_path


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "sbi_home_loan_form.pdf"
    generate_sbi_home_loan_pdf(out)
