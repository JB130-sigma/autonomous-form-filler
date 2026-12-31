"""
tests/integration/test_universal_any_form.py
--------------------------------------------
End-to-end verification that the agent pipeline handles completely arbitrary,
unregistered forms (Claude-style universal extraction + semantic mapping + PDF fill)
without hallucinating missing values or misrouting unknown forms as CKYC.
"""

from __future__ import annotations

import os
import pymupdf

from app.agents.extract_agent import extract_agent
from app.agents.form_type_agent import form_type_agent
from app.agents.map_agent import map_agent
from app.graph.state import initial_state
from app.services.pdf_service import generate_filled_pdf


def test_completely_unknown_form_routes_extracts_maps_and_fills(tmp_path):
    # 1. Create a brand-new, completely unregistered form PDF
    form_pdf = str(tmp_path / "robotics_fellowship_application.pdf")
    doc = pymupdf.open()
    page = doc.new_page()
    lines = [
        "National Robotics Innovation Fellowship 2026",
        "",
        "Candidate Name: ____________________________",
        "Father Name: _______________________________",
        "University Roll Number: ____________________",
        "Course Name: _______________________________",
        "CGPA Score: ________________________________",
        "Bank Account No: ___________________________",
        "IFSC Code: _________________________________",
    ]
    y = 72
    for ln in lines:
        page.insert_text((60, y), ln, fontsize=11)
        y += 28
    doc.save(form_pdf)
    doc.close()

    # 2. form_type_agent MUST NOT falsely classify this as CKYC
    state = dict(initial_state("uni-test-1", form_pdf))
    ft_upd = form_type_agent(state)
    state.update(ft_upd)
    assert state["form_type"] == "UNKNOWN"
    assert state["schema_source"] == "inferred"

    # 3. Supporting document with arbitrary custom key-value data
    supp_pdf = str(tmp_path / "academic_record.pdf")
    sdoc = pymupdf.open()
    sp = sdoc.new_page()
    sp.insert_text((60, 72), "University Record")
    sdoc.save(supp_pdf)
    sdoc.close()

    state["supplied_docs"] = [{"path": supp_pdf, "doc_type": "other", "total_pages": 1, "pages_processed": [0]}]
    state["current_doc_index"] = 0
    state["cumulative_fields"] = {
        "_ocr_0_page_0": {
            "raw_text": (
                "Candidate Name: Aarav Kulkarni\n"
                "Father Name: Mahesh Kulkarni\n"
                "Roll Number: 2026ROB042\n"
                "Course Name: M.Tech Robotics\n"
                "CGPA: 9.25\n"
                "Account Number: 5010099887766\n"
                "IFSC: HDFC0001234\n"
            )
        }
    }

    ex_upd = extract_agent(state)
    state.update(ex_upd)
    cum = state["cumulative_fields"]
    assert cum.get("candidate_name") == "Aarav Kulkarni"
    assert cum.get("father_name") == "Mahesh Kulkarni"
    assert cum.get("roll_number") == "2026ROB042"
    assert cum.get("course_name") == "M.Tech Robotics"
    assert cum.get("cgpa") == "9.25"
    assert cum.get("account_number") == "5010099887766"
    assert cum.get("ifsc") == "HDFC0001234"

    # 4. map_agent discovers real printed PDF labels and maps them semantically
    state["form_schema"] = {"key_fields": ["candidate_name", "father_name", "university_roll_number", "course_name", "bank_account_no", "ifsc_code"]}
    map_upd = map_agent(state)
    mapped = map_upd["mapped_fields"]
    assert mapped["candidate_name"] == "Aarav Kulkarni"
    assert mapped["father_name"] == "Mahesh Kulkarni"
    assert mapped["father_name"] != mapped["candidate_name"]
    assert mapped["course_name"] == "M.Tech Robotics"
    assert mapped["bank_account_no"] == "5010099887766"
    assert mapped["ifsc_code"] == "HDFC0001234"

    # 5. generate_filled_pdf writes the values cleanly into the unknown PDF
    out_pdf = str(tmp_path / "robotics_fellowship_filled.pdf")
    generate_filled_pdf(form_pdf, mapped, out_pdf)
    assert os.path.exists(out_pdf)
    filled = pymupdf.open(out_pdf)
    text_out = "\n".join(p.get_text() for p in filled)
    filled.close()
    assert "Aarav Kulkarni" in text_out
    assert "M.Tech Robotics" in text_out
    assert "HDFC0001234" in text_out
