import fitz
import re

def test_subject_parsing(pdf_path, name, subject_ranges):
    print("\n" + "=" * 80)
    print(f"TESTING SUBJECT PARSING FOR {name}")
    print("=" * 80)
    doc = fitz.open(pdf_path)
    
    for code, start_page, end_page in subject_ranges:
        print(f"\n--- {code} (Pages {start_page} to {end_page}) ---")
        
        # Combine text for this subject
        subject_pages = []
        for p in range(start_page - 1, end_page):
            raw_p_text = doc[p].get_text()
            # Clean soft hyphens
            p_text = raw_p_text.replace('\xad', '-').replace('\u00ad', '-')
            subject_pages.append((p + 1, p_text))
            
        first_page_num, first_page_text = subject_pages[0]
        
        # 1. Subject Title
        # Look around "Course Code"
        lines = [l.strip() for l in first_page_text.splitlines() if l.strip()]
        title = None
        for i, l in enumerate(lines):
            if re.match(r'^Course Code\b', l, re.IGNORECASE):
                # The title is usually in the preceding lines
                candidates = lines[max(0, i-4):i]
                filtered = [c for c in candidates if not re.search(r'template|Semester|\b\d+\b|^PG-', c, re.IGNORECASE)]
                if filtered:
                    title = filtered[-1]
                break
        print(f"Title: {title}")
        
        # 2. Key Attributes
        full_sub_text = "\n".join([pt for _, pt in subject_pages])
        
        # Credits
        credits_m = re.search(r'Credits\s*[:\n\r]*\s*0?(\d+)', full_sub_text, re.IGNORECASE)
        credits = credits_m.group(1) if credits_m else None
        
        # CIE & SEE
        cie_m = re.search(r'CIE Marks\s*[:\n\r]*\s*(\d+)', full_sub_text, re.IGNORECASE)
        see_m = re.search(r'SEE Marks\s*[:\n\r]*\s*(\d+)', full_sub_text, re.IGNORECASE)
        total_m = re.search(r'Total Marks\s*[:\n\r]*\s*(\d+)', full_sub_text, re.IGNORECASE)
        cie = cie_m.group(1) if cie_m else None
        see = see_m.group(1) if see_m else None
        total_marks = total_m.group(1) if total_m else None
        
        # Teaching hours
        hours_m = re.search(r'Teaching Hours/Week[^\n\r]*[:\n\r]*\s*([0-9:]+)', full_sub_text, re.IGNORECASE)
        teaching_hours = hours_m.group(1) if hours_m else None
        
        # Exam type
        exam_m = re.search(r'Examination type\s*(?:\(SEE\))?[:\n\r]*\s*([A-Za-z]+)', full_sub_text, re.IGNORECASE)
        exam_type = exam_m.group(1) if exam_m else ("Practical" if "LAB" in code or "Laboratory" in (title or "") else "Theory")
        
        print(f"Credits: {credits} | CIE: {cie} | SEE: {see} | Total Marks: {total_marks} | Hours: {teaching_hours} | Exam Type: {exam_type}")
        
        # 3. Modules / Units
        # Let's see what modules exist across the subject pages
        module_matches = []
        for p_num, p_text in subject_pages:
            for m in re.finditer(r'(?:^|\n)\s*(?:Module|Unit)\s*[-:]?\s*([1-5IVX]+)\b([^\n]*)', p_text, re.IGNORECASE):
                mod_num = m.group(1).strip()
                mod_heading = m.group(2).strip()
                module_matches.append((p_num, mod_num, mod_heading))
        print(f"Modules found: {module_matches}")
        
        # 4. Course Outcomes
        cos_found = []
        for p_num, p_text in subject_pages:
            # Pattern A: CO1: ...
            for m in re.finditer(r'^[ \t]*(CO\s*[-–.]?\s*\d+)[ \t]*[:\-–.][ \t]*([^\n\r]+)', p_text, re.MULTILINE | re.IGNORECASE):
                cos_found.append((p_num, m.group(1).upper().replace(" ", ""), m.group(2).strip()))
            # Pattern B: Table rows: CO1 \n Description \n Blooms (as in 2024 page 4, 9, etc.)
            p_lines = [l.strip() for l in p_text.splitlines() if l.strip()]
            for idx, pl in enumerate(p_lines):
                if re.match(r'^CO[1-6]$', pl, re.IGNORECASE):
                    # Description might be on the next line or on the same line
                    co_id = pl.upper()
                    if idx + 1 < len(p_lines):
                        next_line = p_lines[idx + 1]
                        # Verify it's not a blooms level or another CO
                        if not re.match(r'^(?:L\d|CO\d|PO\d|Sl\.)', next_line, re.IGNORECASE):
                            # Collect multi-line description until blooms level e.g. L2/L3/L4/L5
                            desc_parts = [next_line]
                            for offset in range(2, 5):
                                if idx + offset < len(p_lines):
                                    line_k = p_lines[idx + offset]
                                    if re.match(r'^(?:L[1-6]|CO\d|PO\d|Mapping|Sl\.)', line_k, re.IGNORECASE):
                                        break
                                    desc_parts.append(line_k)
                            cos_found.append((p_num, co_id, " ".join(desc_parts)))
                            
        # Dedup COs by co_id
        unique_cos = {}
        for p_num, co_id, desc in cos_found:
            if co_id not in unique_cos:
                unique_cos[co_id] = (p_num, desc)
        print(f"Unique COs ({len(unique_cos)}): {[(cid, p, d[:40]) for cid, (p, d) in unique_cos.items()]}")

    doc.close()

test_subject_parsing("test_data/1st sem mca 2024.pdf", "2024", [
    ("MMC101", 1, 6),
    ("MMC102", 7, 9),
    ("MMC103", 10, 12),
    ("MMC104", 13, 15),
    ("MMC105", 16, 17),
    ("MMCL106", 18, 22),
])

test_subject_parsing("test_data/1st sem mca 2026.pdf", "2026", [
    ("1MMC102", 1, 2),
    ("1MMC103", 3, 5),
    ("1MMC104", 6, 8),
    ("1MMC105", 9, 14),
    ("1MMC106", 15, 18),
    ("1MMCL107", 19, 24),
    ("1MMCL108", 25, 30),
])
