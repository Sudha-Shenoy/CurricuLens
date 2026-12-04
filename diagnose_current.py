import fitz
import json
import sys
sys.path.insert(0, "backend")
from app.services.syllabus_parser import parse_syllabus

def test_current_parser(pdf_path, name):
    print("=" * 80)
    print(f"CURRENT PARSER OUTPUT FOR {name}: {pdf_path}")
    print("=" * 80)
    doc = fitz.open(pdf_path)
    pages = [{"page_number": i + 1, "text": doc[i].get_text()} for i in range(len(doc))]
    full_text = "\n".join([p["text"] for p in pages])
    doc.close()
    
    result = parse_syllabus(full_text=full_text, filename=pdf_path, pages=pages)
    print(f"Success: {result.get('success')}")
    print(f"Metadata: {json.dumps(result.get('metadata'), indent=2)}")
    print(f"Extraction Statistics: {json.dumps(result.get('extraction_statistics'), indent=2)}")
    print(f"Subjects Identified: {len(result.get('subjects', []))}")
    for i, s in enumerate(result.get('subjects', [])):
        print(f"Subject {i+1}: Code={s.get('subject_code')}, Title={s.get('subject_title')}, Credits={s.get('credits')}, Marks={s.get('total_marks')}")
        print(f"  Units count: {len(s.get('units', []))}")
        for u in s.get('units', []):
            print(f"    Unit {u.get('unit_number')}: {u.get('unit_title')} ({len(u.get('topics', []))} topics, {len(u.get('subtopics', []))} subtopics)")
        print(f"  Course Outcomes count: {len(s.get('course_outcomes', []))}")
        for co in s.get('course_outcomes', [])[:3]:
            print(f"    {co.get('outcome_id')}: {co.get('description')[:60]}...")
    print(f"Warnings: {result.get('parsing_warnings')}")

if __name__ == "__main__":
    test_current_parser("test_data/1st sem mca 2024.pdf", "2024 Scheme")
    test_current_parser("test_data/1st sem mca 2026.pdf", "2026 Scheme")
