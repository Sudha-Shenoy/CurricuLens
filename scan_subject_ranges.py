import fitz
import re

def inspect_all_subjects(pdf_path, name):
    print("\n" + "=" * 80)
    print(f"DEEP SUBJECT SCAN: {name} ({pdf_path})")
    print("=" * 80)
    doc = fitz.open(pdf_path)
    
    # Let's locate each subject header page and text
    subject_pages = []
    for p_no in range(len(doc)):
        text = doc[p_no].get_text()
        # Clean soft hyphens
        cleaned = text.replace('\xad', '-')
        
        # Look for Course Code
        m = re.search(r'Course Code\s*[:\n\r]*\s*([0-9A-Za-z]+)', cleaned, re.IGNORECASE)
        if m:
            code = m.group(1).strip()
            subject_pages.append((p_no, code))
            
    print(f"Total Subjects found: {len(subject_pages)}")
    for i, (p_no, code) in enumerate(subject_pages):
        end_page = subject_pages[i+1][0] if i+1 < len(subject_pages) else len(doc)
        print(f"  [{code}] Pages {p_no + 1} to {end_page}")
        
    doc.close()

inspect_all_subjects("test_data/1st sem mca 2024.pdf", "2024")
inspect_all_subjects("test_data/1st sem mca 2026.pdf", "2026")
