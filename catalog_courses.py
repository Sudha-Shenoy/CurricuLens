import fitz
import re

def full_catalog(pdf_path, name):
    print("=" * 80)
    print(f"CATALOG OF {name}: {pdf_path}")
    print("=" * 80)
    doc = fitz.open(pdf_path)
    
    # We want to find every subject/course
    # Pattern in VTU PDFs:
    # Look for "Course Code" or similar
    subjects = []
    
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        # Find all occurrences of Course Code
        # Let's see how each course starts
        # Usually:
        # Semester- I
        # <Subject Title>
        # Course Code: <Code>
        # or table with Course Code
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        for idx, line in enumerate(lines):
            if re.search(r'^Course Code\b', line, re.IGNORECASE):
                # Look around for code and title
                code = "Unknown"
                if idx + 1 < len(lines):
                    code = lines[idx + 1]
                # Title is often 1 or 2 lines before "Course Code"
                title_candidates = lines[max(0, idx-3):idx]
                print(f"Page {page_num + 1}: Found Course Code marker. Next line: '{code}', Preceding lines: {title_candidates}")
                
    doc.close()

if __name__ == "__main__":
    full_catalog("test_data/1st sem mca 2024.pdf", "2024 Scheme")
    full_catalog("test_data/1st sem mca 2026.pdf", "2026 Scheme")
