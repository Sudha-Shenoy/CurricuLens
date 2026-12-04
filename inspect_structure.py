import fitz
import re

def analyze_doc(pdf_path, name):
    print("\n" + "#" * 80)
    print(f"ANALYSIS OF {name}: {pdf_path}")
    print("#" * 80)
    doc = fitz.open(pdf_path)
    print(f"Page count: {len(doc)}")
    
    # Let's inspect page texts to identify:
    # 1. Title/Cover page (if any)
    # 2. Scheme table / syllabus breakdown
    # 3. Subject boundaries
    # 4. Units/Modules format
    # 5. Course outcomes format
    
    for i, page in enumerate(doc):
        text = page.get_text()
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        
        # Look for subject indicators
        # In VTU / Indian university syllabi, look for "Course Code", "Subject Code", etc.
        course_codes = re.findall(r'(?:Course Code|Subject Code)\s*[:\n\r]*\s*([A-Za-z0-9]+)', text, re.IGNORECASE)
        modules = re.findall(r'(?:Module|Unit)\s*[-:]?\s*([0-9IVXLCDM]+)', text, re.IGNORECASE)
        cos = re.findall(r'(?:CO\s*[-–.]?\s*\d+|Course Outcome)', text, re.IGNORECASE)
        
        print(f"Page {i+1}: length={len(text)} | Course Codes found: {course_codes} | Modules: {modules[:5]} | COs: {len(cos)}")
        # Print first 5 non-empty lines
        for l in lines[:5]:
            print(f"   | {l}")

analyze_doc("test_data/1st sem mca 2024.pdf", "2024 Scheme")
analyze_doc("test_data/1st sem mca 2026.pdf", "2026 Scheme")
