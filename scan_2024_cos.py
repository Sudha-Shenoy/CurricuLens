import fitz
import re

doc = fitz.open("test_data/1st sem mca 2024.pdf")
print("=== SCANNING 2024 FOR COURSE OUTCOMES ===")
for p_no in range(len(doc)):
    text = doc[p_no].get_text()
    if re.search(r'Course\s*outcome|CO\d|At the end of the course', text, re.IGNORECASE):
        print(f"\n--- Page {p_no + 1} ---")
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        for l in lines:
            if re.search(r'Course\s*outcome|CO\d|At the end|able to', l, re.IGNORECASE):
                print(f"   MATCH: {l}")
doc.close()
