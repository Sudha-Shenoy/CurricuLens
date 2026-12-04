import fitz
import re

doc = fitz.open("test_data/1st sem mca 2026.pdf")
print("=== SCANNING 2026 FOR COURSES, MODULES, AND COs ===")

for p_no in range(len(doc)):
    text = doc[p_no].get_text()
    
    # Check for course code
    codes = re.findall(r'Course Code\s*[:\n\r]*\s*([0-9A-Za-z]+)', text, re.IGNORECASE)
    modules = re.findall(r'(?:Module|Unit)\s*[-:]?\s*([0-9IVXLCDM]+)', text, re.IGNORECASE)
    cos = re.findall(r'CO\s*(\d+)[:\s\-–.]*([^\n\r]+)', text, re.IGNORECASE)
    
    if codes or modules or cos:
        print(f"Page {p_no + 1}: Course Codes: {codes} | Modules: {modules} | COs: {len(cos)}")
        if codes:
            # print first 10 lines of page
            lines = [l.strip() for l in text.splitlines() if l.strip()][:10]
            print("   Top lines:", lines)
        if cos:
            print("   CO sample:", cos[:2])

doc.close()
