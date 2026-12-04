import sys
sys.path.insert(0, "backend")
import fitz
import json
from app.services.syllabus_parser import parse_syllabus

def verify_file(pdf_path, label):
    print("\n" + "=" * 80)
    print(f"VERIFYING {label}: {pdf_path}")
    print("=" * 80)
    doc = fitz.open(pdf_path)
    pages = [{"page_number": i + 1, "text": doc[i].get_text()} for i in range(len(doc))]
    full_text = "\n".join([p["text"] for p in pages])
    doc.close()
    
    res = parse_syllabus(full_text=full_text, filename=pdf_path, pages=pages)
    print("Success:", res["success"])
    print("Metadata:", json.dumps(res["metadata"], indent=2))
    print("Statistics:", json.dumps(res["extraction_statistics"], indent=2))
    print(f"Subjects ({len(res['subjects'])}):")
    for s in res["subjects"]:
        print(f"  [{s['subject_code']}] {s['subject_title']} (Pages {s['source_page']}-{s['source_page_end']})")
        print(f"      Credits={s['credits']}, CIE={s['cie_marks']}, SEE={s['see_marks']}, Total={s['total_marks']}, Exam={s['examination_type']}")
        print(f"      Units={len(s['units'])}, COs={len(s['course_outcomes'])}")
        for u in s["units"]:
            sample_topics = [t["topic"] if isinstance(t, dict) else t for t in u["topics"][:3]]
            print(f"        Unit {u['unit_number']} (p.{u['source_page']}): {u['unit_title']} -> {len(u['topics'])} topics: {sample_topics}")
        for co in s["course_outcomes"][:2]:
            print(f"        {co['outcome_id']} (p.{co['source_page']}): {co['description'][:60]}...")
            
    print("Warnings:", res["parsing_warnings"])

if __name__ == "__main__":
    verify_file("test_data/1st sem mca 2024.pdf", "2024 University Syllabus")
    verify_file("test_data/1st sem mca 2026.pdf", "2026 University Syllabus")
    verify_file("test_data/data_structures_syllabus.pdf", "Data Structures Synthetic")
    verify_file("test_data/mca_sample_syllabus.pdf", "MCA Sample Synthetic")
