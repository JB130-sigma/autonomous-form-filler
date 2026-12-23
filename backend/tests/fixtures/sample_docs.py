"""
tests/fixtures/sample_docs.py
------------------------------
Realistic sample OCR texts representing standard Indian documents and target forms
for isolated agent tests and end-to-end integration tests.
"""

SAMPLE_AADHAAR_TEXT_BILINGUAL = """
भारत सरकार
GOVERNMENT OF INDIA
मेरा आधार, मेरी पहचान

राजेश शर्मा
Rajesh Sharma
जन्म तिथि / DOB: 15/08/1985
पुरुष / MALE

1234 5678 9012
1234 5678 9012

पता:
मकान नं 42, सिविल लाइन्स,
जयपुर, राजस्थान - 302001
Address:
House No 42, Civil Lines,
Jaipur, Rajasthan - 302001
"""

SAMPLE_PAN_TEXT = """
INCOME TAX DEPARTMENT
GOVT. OF INDIA

PERMANENT ACCOUNT NUMBER CARD
ABCDE1234F

NAME:
RAJESH SHARMA

FATHER'S NAME:
RAMESH SHARMA

DATE OF BIRTH:
15/08/1985
"""

SAMPLE_DISCHARGE_SUMMARY_TEXT = """
APOLLO HOSPITALS JAIPUR
DEPARTMENT OF GENERAL SURGERY
PATIENT DISCHARGE SUMMARY

Patient Name: Rajesh Sharma
Age / Gender: 39 Yrs / Male
IPD No: IPD-2024-9981
Date of Admission: 10/01/2024
Date of Discharge: 14/01/2024

Diagnosis: Acute Appendicitis
Procedure Done: Laparoscopic Appendectomy
Doctor in Charge: Dr. A. K. Verma, MS, MCh

Total Hospital Bill Amount: INR 45,000.00
Amount Claimed: INR 45,000.00
Hospital Registration No: H-302001-99
"""

SAMPLE_HOSPITAL_BILL_INVALID_DATES = """
CITY CARE HOSPITAL
INVOICE & DISCHARGE SLIP

Patient: Rajesh Sharma
Admission Date: 15/02/2024
Discharge Date: 10/02/2024
Total Amount: INR 50,000.00
Claim Amount: INR 75,000.00
"""

SAMPLE_UNKNOWN_FORM_SOLAR = """
MINISTRY OF NEW AND RENEWABLE ENERGY
PM SURYA GHAR MUFT BIJLI YOJANA
APPLICATION FORM FOR ROOFTOP SOLAR SUBSIDY

Applicant Name: Rajesh Sharma
Electricity Consumer Number: 1009823412
Discom Name: JVVNL Rajasthan
Sanctioned Load (kW): 5 kW
Proposed Solar Plant Capacity (kW): 3 kW
Bank Account Number: 987654321012
Bank IFSC Code: SBIN0001234
Site Address: House No 42, Civil Lines, Jaipur 302001

Documents Enclosed:
1. Latest Electricity Bill (mandatory for consumer number and load verification)
2. Bank Passbook / Cancelled Cheque (for direct subsidy transfer)
3. Aadhaar Card / ID Proof (for identity verification)
4. Rooftop Ownership Proof / Property Tax Receipt (to verify installation right)
"""
