import json
import pymupdf
from pathlib import Path
from backend.app.services.pdf_service import extract_pdf_data
from backend.app.services.syllabus_parser import parse_syllabus

def run_all_generalization_tests():
    print("=" * 80)
    print("CURRICULENS STAGE 4.1 COMPREHENSIVE GENERALIZATION TEST SUITE")
    print("=" * 80)

    # --------------------------------------------------------------------------
    # 1. VTU MCA 2024 Regression Test
    # --------------------------------------------------------------------------
    print("\n[TEST 1] VTU MCA 2024 Regression Check...")
    p24 = Path("test_data/1st sem mca 2024.pdf")
    doc24 = pymupdf.open(p24)
    pages24 = [{"page_number": i + 1, "text": doc24[i].get_text("text")} for i in range(len(doc24))]
    full_text24 = "\n\n".join([p["text"] for p in pages24])
    res24 = parse_syllabus(full_text=full_text24, filename=p24.name, pages=pages24)

    assert res24["success"] is True
    assert len(res24["subjects"]) == 6, f"Expected 6 subjects, got {len(res24['subjects'])}"
    assert [s["subject_code"] for s in res24["subjects"]] == ['MMC101', 'MMC102', 'MMC103', 'MMC104', 'MMC105', 'MMCL106']
    assert res24["extraction_statistics"]["units_identified"] == 27
    assert res24["extraction_statistics"]["course_outcomes_identified"] == 25
    assert res24["metadata"]["regulation_year"] == "2024"
    assert res24["metadata"]["semester"] == 1
    assert "Master of Computer Applications" in res24["metadata"]["programme"]
    assert res24["metadata"]["degree_type"] == "Postgraduate"
    assert res24["parsing_quality"]["rating"] == "High"
    print("  -> PASS: VTU MCA 2024 (6 subjects, 27 units, 25 COs, Scheme 2024, Postgraduate).")

    # --------------------------------------------------------------------------
    # 2. VTU MCA 2026 Regression Test
    # --------------------------------------------------------------------------
    print("\n[TEST 2] VTU MCA 2026 Regression Check...")
    p26 = Path("test_data/1st sem mca 2026.pdf")
    doc26 = pymupdf.open(p26)
    pages26 = [{"page_number": i + 1, "text": doc26[i].get_text("text")} for i in range(len(doc26))]
    full_text26 = "\n\n".join([p["text"] for p in pages26])
    res26 = parse_syllabus(full_text=full_text26, filename=p26.name, pages=pages26)

    assert res26["success"] is True
    assert len(res26["subjects"]) == 7, f"Expected 7 subjects, got {len(res26['subjects'])}"
    assert [s["subject_code"] for s in res26["subjects"]] == ['1MMC102', '1MMC103', '1MMC104', '1MMC105', '1MMC106', '1MMCL107', '1MMCL108']
    assert res26["extraction_statistics"]["units_identified"] == 29
    assert res26["extraction_statistics"]["course_outcomes_identified"] == 32
    assert res26["metadata"]["regulation_year"] == "2026"
    assert res26["metadata"]["semester"] == 1
    assert "Visvesvaraya Technological University" in res26["metadata"]["university"]
    assert "Master of Computer Applications" in res26["metadata"]["programme"]
    assert res26["metadata"]["degree_type"] == "Postgraduate"
    assert res26["parsing_quality"]["rating"] == "High"
    print("  -> PASS: VTU MCA 2026 (7 subjects, 29 units, 32 COs, Scheme 2026, VTU, Postgraduate).")

    # --------------------------------------------------------------------------
    # 3. B.Tech Computer Science (Anna University, Regulation 2021, Semester 5)
    # --------------------------------------------------------------------------
    print("\n[TEST 3] B.Tech Anna University Curriculum Parsing...")
    pbtech = Path("test_data/btech_cse_anna_univ_r2021.pdf")
    doc_bt = pymupdf.open(pbtech)
    pages_bt = [{"page_number": i + 1, "text": doc_bt[i].get_text("text")} for i in range(len(doc_bt))]
    full_text_bt = "\n\n".join([p["text"] for p in pages_bt])
    res_bt = parse_syllabus(full_text=full_text_bt, filename=pbtech.name, pages=pages_bt)

    assert res_bt["success"] is True
    assert res_bt["metadata"]["university"] == "Anna University"
    assert "College of Engineering" in res_bt["metadata"]["institution"]
    assert "Computer Science" in res_bt["metadata"]["department"]
    assert "Bachelor of Technology" in res_bt["metadata"]["programme"]
    assert res_bt["metadata"]["degree_type"] == "Undergraduate"
    assert res_bt["metadata"]["regulation_year"] == "2021"
    assert res_bt["metadata"]["academic_year"] == "2024-2025"
    assert res_bt["metadata"]["semester"] == 5
    assert len(res_bt["subjects"]) == 2
    assert [s["subject_code"] for s in res_bt["subjects"]] == ["CS8501", "CS8591"]
    assert res_bt["extraction_statistics"]["units_identified"] == 10
    assert res_bt["extraction_statistics"]["course_outcomes_identified"] == 10
    # Check Course Objectives extracted
    total_objs = sum(len(s.get("course_objectives", [])) for s in res_bt["subjects"])
    assert total_objs == 7, f"Expected 7 Course Objectives, got {total_objs}"
    assert res_bt["parsing_quality"]["rating"] == "High"
    print(f"  -> PASS: Anna University B.Tech (2 subjects, 10 units, 10 COs, 7 Objectives, Semester V, UG).")

    # --------------------------------------------------------------------------
    # 4. BCA 4-Unit Syllabus (University of Mumbai, CBCS 2024, Semester 3)
    # --------------------------------------------------------------------------
    print("\n[TEST 4] BCA Mumbai University 4-Unit Structure Parsing...")
    pbca = Path("test_data/bca_mumbai_univ_cbcs_2024.pdf")
    doc_bca = pymupdf.open(pbca)
    pages_bca = [{"page_number": i + 1, "text": doc_bca[i].get_text("text")} for i in range(len(doc_bca))]
    full_text_bca = "\n\n".join([p["text"] for p in pages_bca])
    res_bca = parse_syllabus(full_text=full_text_bca, filename=pbca.name, pages=pages_bca)

    assert res_bca["success"] is True
    assert res_bca["metadata"]["university"] == "University of Mumbai"
    assert "Computer Applications" in res_bca["metadata"]["department"]
    assert "Bachelor of Computer Applications" in res_bca["metadata"]["programme"]
    assert res_bca["metadata"]["degree_type"] == "Undergraduate"
    assert res_bca["metadata"]["regulation_year"] == "2024"
    assert res_bca["metadata"]["academic_year"] == "2024-2025"
    assert res_bca["metadata"]["semester"] == 3
    assert len(res_bca["subjects"]) == 1
    assert res_bca["subjects"][0]["subject_code"] == "BCA-301"
    assert len(res_bca["subjects"][0]["units"]) == 4, f"Expected exactly 4 units, got {len(res_bca['subjects'][0]['units'])}"
    assert len(res_bca["subjects"][0]["course_outcomes"]) == 4
    assert res_bca["parsing_quality"]["rating"] == "High"
    print("  -> PASS: Mumbai University BCA (4 units dynamically parsed, 4 COs, Semester III, CBCS 2024, UG).")

    # --------------------------------------------------------------------------
    # 5. Scanned PDF (OCR Requirement & Zero Hallucination)
    # --------------------------------------------------------------------------
    print("\n[TEST 5] Scanned PDF Graceful OCR Requirement Reporting...")
    pscan = Path("test_data/scanned_sample.pdf")
    data_scan = open(pscan, "rb").read()
    ext_scan = extract_pdf_data(data_scan, pscan.name)
    assert ext_scan["ocr_required"] is True
    
    res_scan = parse_syllabus(ext_scan["full_text"], pscan.name, ext_scan["pages"])
    assert res_scan["success"] is False
    assert res_scan["parsing_quality"]["ocr_required"] is True
    assert res_scan["parsing_quality"]["is_scanned_pdf"] is True
    assert res_scan["parsing_quality"]["score"] == 0
    assert len(res_scan["subjects"]) == 0
    print("  -> PASS: Scanned PDF correctly flagged with ocr_required=True and 0 fabricated subjects.")

    print("\n" + "=" * 80)
    print("ALL 5 GENERALIZATION AND REGRESSION TEST SUITES PASSED SUCCESSFULLY!")
    print("=" * 80)

if __name__ == "__main__":
    run_all_generalization_tests()
