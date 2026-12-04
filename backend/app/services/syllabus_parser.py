"""
CurricuLens Academic Syllabus Parser Service
Generalized Academic Document Structuring & Curriculum Intelligence Engine.

Transforms unstructured syllabus text from any university, programme, or academic scheme into:
- Document Metadata (University, Institution, Department, Programme, Degree Type, Regulation/Scheme Year, Academic Year, Semester, Total Subjects)
- Subject details (Code, Title, Semester, Credits, Hours, CIE/SEE Marks, Total Marks, Exam Type, Source Pages)
- Academic breakdown (Units / Modules / Chapters / Sections with flexible counts and titles)
- Topic hierarchy with source page traceability and preserved hyphenated technical terms (e.g., B-Trees)
- Categorized learning goals (Course Outcomes COs, Course Objectives, Program Outcomes POs, Program Specific Outcomes PSOs)
- Quality transparency score (Completeness rating, missing metadata, parsing notices, OCR requirements)
"""

import re
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Set

ROMAN_NUMERALS = {
    "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5,
    "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10,
    "XI": 11, "XII": 12,
    "1": 1, "2": 2, "3": 3, "4": 4, "5": 5,
    "6": 6, "7": 7, "8": 8, "9": 9, "10": 10,
    "11": 11, "12": 12,
}

# Standardized programme mapping (Name, Degree Type)
PROGRAMME_DEFINITIONS = [
    (r"\b(?:Master of Computer Applications|MCA)\b", "Master of Computer Applications (MCA)", "Postgraduate"),
    (r"\b(?:Bachelor of Computer Applications|BCA)\b", "Bachelor of Computer Applications (BCA)", "Undergraduate"),
    (r"\b(?:Bachelor of Technology|B\.?\s*Tech)\b", "Bachelor of Technology (B.Tech)", "Undergraduate"),
    (r"\b(?:Bachelor of Engineering|B\.E\.)\b", "Bachelor of Engineering (B.E.)", "Undergraduate"),
    (r"\b(?:Master of Technology|M\.?\s*Tech)\b", "Master of Technology (M.Tech)", "Postgraduate"),
    (r"\b(?:Master of Engineering|M\.E\.)\b", "Master of Engineering (M.E.)", "Postgraduate"),
    (r"\b(?:Master of Business Administration|MBA)\b", "Master of Business Administration (MBA)", "Postgraduate"),
    (r"\b(?:Bachelor of Business Administration|BBA)\b", "Bachelor of Business Administration (BBA)", "Undergraduate"),
    (r"\b(?:Bachelor of Science|B\.?\s*Sc)\b", "Bachelor of Science (B.Sc)", "Undergraduate"),
    (r"\b(?:Master of Science|M\.?\s*Sc)\b", "Master of Science (M.Sc)", "Postgraduate"),
    (r"\b(?:Doctor of Philosophy|Ph\.?\s*D)\b", "Doctor of Philosophy (Ph.D.)", "Doctorate"),
    (r"\bDiploma in [A-Za-z\s]+", "Diploma", "Diploma"),
]

# Branch / Specialization patterns
DISCIPLINE_PATTERNS = [
    (r"Computer Science\s*(?:and|&)\s*Engineering|CSE", "Computer Science & Engineering"),
    (r"Information Technology|IT", "Information Technology"),
    (r"Information Science\s*(?:and|&)\s*Engineering|ISE", "Information Science & Engineering"),
    (r"Artificial Intelligence\s*(?:and|&)\s*(?:Data Science|Machine Learning)|AI\s*&\s*DS|AIML", "Artificial Intelligence & Data Science"),
    (r"Electronics\s*(?:and|&)\s*Communication(?:\s*Engineering)?|ECE", "Electronics & Communication Engineering"),
    (r"Electrical\s*(?:and|&)\s*Electronics(?:\s*Engineering)?|EEE", "Electrical & Electronics Engineering"),
    (r"Mechanical Engineering|ME", "Mechanical Engineering"),
    (r"Civil Engineering|CE", "Civil Engineering"),
    (r"Data Science", "Data Science"),
    (r"Cyber\s*Security", "Cyber Security"),
]

# Stopwords that must never be treated as subject codes
INVALID_SUBJECT_CODES = {
    "PAGE", "PAGES", "TOTAL", "MARKS", "CREDIT", "CREDITS", "HOURS", "HOUR",
    "SEMESTER", "SCHEME", "TABLE", "INDEX", "TITLE", "SYLLABUS", "THEORY",
    "PRACTICAL", "PROJECT", "PAPER", "COURSE", "MODULE", "UNIT", "UTF", "UTF8",
    "HTML", "ASCII", "JAVA", "PYTHON", "DATE", "TIME", "NAME", "NOTE", "NOTES",
    "SLNO", "SNO", "EXAM", "SEE", "CIE", "MAX", "MIN", "LTPC", "CBCS", "NEP",
}


def roman_to_int(val: str) -> Optional[int]:
    """Converts a Roman numeral or digit string to an integer."""
    if not val:
        return None
    val_clean = val.strip().upper()
    return ROMAN_NUMERALS.get(val_clean, None)


def clean_text(text: str) -> str:
    """Normalizes soft-hyphens, unicode dashes, and extra whitespace."""
    if not text:
        return ""
    t = text.replace('\xad', '-').replace('\u00ad', '-')
    t = re.sub(r'[\u2010\u2011\u2012\u2013\u2014\u2015]', '-', t)
    return t


def is_noise_line(line: str) -> bool:
    """Identifies noise lines such as page numbers, running headers, and footers."""
    line_clean = line.strip()
    if not line_clean:
        return True

    # Standalone numbers, dates e.g. "17082026", "1", "1 of 4"
    if re.match(r"^(?:Page|PAGE)?\s*(?:Number:?)?\s*\d+\s*(?:of\s*\d+)?\.?$", line_clean, re.IGNORECASE):
        return True
    if re.match(r"^\s*\d+\s*$", line_clean):
        return True
    if re.match(r"^\s*\d{8}\s*$", line_clean):  # e.g. 17082026
        return True

    # Template headers and printer artifacts
    if re.match(r"^PG-(?:VTU|IPCC)[\w\s\(\)/\-]*\s*\d+$", line_clean, re.IGNORECASE):
        return True
    if re.search(r"Win2PDF|print to pdf printer|trial license|evaluation copy", line_clean, re.IGNORECASE):
        return True

    return False


def is_valid_subject_code(code: str) -> bool:
    """
    Validates whether a candidate string is a plausible academic subject code.
    Rejects ISBNs, ISSNs, dates, phone numbers, page counters, and common noise.
    """
    if not code:
        return False
    c = code.strip().upper()

    # Reject if length out of standard range (3 to 15 characters)
    if len(c) < 3 or len(c) > 15:
        return False

    # Guardrail 1: Strictly reject ISBN-10, ISBN-13, and ISSN
    if re.match(r"^(?:978|979|ISBN|ISSN)", c, re.IGNORECASE):
        return False
    digits_only = re.sub(r"\D", "", c)
    if len(digits_only) in (10, 13) and c.startswith(("978", "979", "0", "1", "8", "9")):
        return False

    # Guardrail 2: Reject pure numbers or date stamps (e.g. 17082026, 2024-05)
    if c.isdigit():
        return False
    if re.match(r"^\d{4}[-/]\d{2}(?:[-/]\d{2})?$", c):
        return False

    # Guardrail 3: Reject reserved words and generic headers
    c_no_punct = re.sub(r"[^A-Z0-9]", "", c)
    if c_no_punct in INVALID_SUBJECT_CODES or c in INVALID_SUBJECT_CODES:
        return False

    # Must contain at least one digit and at least one letter (standard academic code)
    has_letter = bool(re.search(r"[A-Z]", c))
    has_digit = bool(re.search(r"\d", c))
    if not (has_letter and has_digit):
        return False

    return True


def extract_university(full_text: str) -> str:
    """
    Detects university name using prominent Indian and international patterns,
    followed by general linguistic heuristics.
    """
    # 1. Direct patterns for prominent state, central, and technological universities
    specific_universities = [
        (r"\bVTU\b|Visvesvaraya Technological University", "Visvesvaraya Technological University (VTU)"),
        (r"\bAnna University\b", "Anna University"),
        (r"\bUniversity of Mumbai\b|\bMumbai University\b", "University of Mumbai"),
        (r"\bSavitribai Phule Pune University\b|\bPune University\b", "Savitribai Phule Pune University"),
        (r"\bDelhi Technological University\b|\bDTU\b", "Delhi Technological University"),
        (r"\bUniversity of Delhi\b|\bDelhi University\b", "University of Delhi"),
        (r"\bJawaharlal Nehru Technological University\b|\bJNTU[A-Z]?\b", "Jawaharlal Nehru Technological University"),
        (r"\bDr\.\s*A\.?P\.?J\.?\s*Abdul Kalam Technical University\b|\bAKTU\b|\bUPTU\b", "Dr. A.P.J. Abdul Kalam Technical University (AKTU)"),
        (r"\bMaulana Abul Kalam Azad University of Technology\b|\bMAKAUT\b|\bWBUT\b", "Maulana Abul Kalam Azad University of Technology (MAKAUT)"),
        (r"\bOsmania University\b", "Osmania University"),
        (r"\bUniversity of Madras\b|\bMadras University\b", "University of Madras"),
        (r"\bUniversity of Calicut\b|\bCalicut University\b", "University of Calicut"),
        (r"\bBangalore University\b", "Bangalore University"),
        (r"\bGujarat Technological University\b|\bGTU\b", "Gujarat Technological University"),
        (r"\bAPJ Abdul Kalam Technological University\b|\bKTU\b", "APJ Abdul Kalam Technological University (KTU)"),
        (r"\bIndian Institute of Technology\s*([A-Za-z]+)?|\bIIT\s*([A-Za-z]+)?", "Indian Institute of Technology"),
        (r"\bNational Institute of Technology\s*([A-Za-z]+)?|\bNIT\s*([A-Za-z]+)?", "National Institute of Technology"),
        (r"\bBirla Institute of Technology\s*(?:and Science)?|\bBITS\s*Pilani\b", "Birla Institute of Technology and Science"),
    ]

    for pat, uni_name in specific_universities:
        if re.search(pat, full_text, re.IGNORECASE):
            return uni_name

    # 2. Generalized regex for "University of <Name>" or "<Name> University"
    header_chunk = full_text[:3500]
    
    m_uni_of = re.search(r"\b(University\s+of\s+[A-Za-z\s&–\.\-]{3,40})\b", header_chunk)
    if m_uni_of:
        cand = m_uni_of.group(1).strip()
        if not re.search(r"examination|regulations?|library|press|syllabus|department", cand, re.IGNORECASE):
            return cand

    m_named_uni = re.search(r"\b([A-Z][A-Za-z\s&–\.\-]{3,45}\s+(?:Technological\s+)?University)\b", header_chunk)
    if m_named_uni:
        cand = m_named_uni.group(1).strip()
        if not re.search(r"examination|regulations?|library|press|syllabus|department", cand, re.IGNORECASE):
            return cand

    return "Not identified"


def extract_institution(full_text: str) -> str:
    """Detects college or autonomous institution name if present."""
    header_chunk = full_text[:3500]
    patterns = [
        r"(?:^|\n)\s*([A-Za-z0-9\t &–\.\-]{0,40}\s*College\s+of\s+Engineering[^\n\r]*)",
        r"(?:^|\n)\s*([A-Za-z0-9\t &–\.\-]{0,40}\s*Institute\s+of\s+Technology[^\n\r]*)",
        r"(?:^|\n)\s*([A-Za-z0-9\t &–\.\-]{2,40}\s*Engineering\s+College[^\n\r]*)",
    ]
    for pat in patterns:
        m = re.search(pat, header_chunk, re.IGNORECASE)
        if m:
            cand = m.group(1).strip()
            # Clean leading punctuation or noise
            cand = re.sub(r"^[^A-Za-z]+", "", cand).strip()
            if len(cand) > 8 and not cand.startswith("National Institute of Technology"):
                return cand
    return "Not identified"


def extract_department(full_text: str) -> str:
    """Detects department or academic school name."""
    header_chunk = full_text[:4000]
    m = re.search(
        r"\b(?:Department\s+of|Dept\.\s+of|School\s+of)\s+([A-Za-z0-9\t &–,/\-]+?(?:Engineering|Technology|Applications|Computer\s+Studies|Science(?:s)?|Management)[A-Za-z\s&–]*)",
        header_chunk,
        re.IGNORECASE,
    )
    if m:
        dept_name = m.group(0).strip().split("\n")[0].strip()
        dept_clean = re.sub(r"\s+", " ", dept_name)
        return dept_clean
    return "Not identified"


def extract_programme(full_text: str, filename: str) -> Tuple[str, str]:
    """
    Identifies academic programme name and degree type (UG/PG) from filename and text.
    Returns (programme_name, degree_type).
    """
    # 1. Filename inspection
    for pattern, name, deg_type in PROGRAMME_DEFINITIONS:
        if re.search(pattern, filename, re.IGNORECASE):
            # Check for discipline specialization in filename or text
            disc = _detect_discipline(filename + " " + full_text[:2000])
            full_prog = f"{name} in {disc}" if (disc and "Technology" in name) else name
            return full_prog, deg_type

    # 2. Text inspection in header chunk (first 4000 characters)
    header_chunk = full_text[:4000]
    for pattern, name, deg_type in PROGRAMME_DEFINITIONS:
        if re.search(pattern, header_chunk, re.IGNORECASE):
            disc = _detect_discipline(header_chunk)
            full_prog = f"{name} in {disc}" if (disc and "Technology" in name) else name
            return full_prog, deg_type

    # 3. Course code prefix hints (e.g., MMC/MCA -> MCA, BCS/CS -> B.Tech CSE)
    if re.search(r"\b(?:1?MMC\d{3}|MCA[-\s]?\d{3})\b", full_text):
        return "Master of Computer Applications (MCA)", "Postgraduate"
    if re.search(r"\b(?:BCA[-\s]?\d{3})\b", full_text):
        return "Bachelor of Computer Applications (BCA)", "Undergraduate"
    if re.search(r"\b(?:CS\d{4}|IT\d{4}|21CS\d{2})\b", full_text):
        return "Bachelor of Technology (B.Tech)", "Undergraduate"

    return "Not identified", "Not identified"


def _detect_discipline(text: str) -> Optional[str]:
    """Detects branch or specialization discipline."""
    for pattern, name in DISCIPLINE_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return name
    return None


def extract_regulation_year(full_text: str, filename: str) -> str:
    """Identifies curriculum regulation, scheme, or revision year."""
    # 1. Explicit scheme/regulation keywords in text
    patterns = [
        r"Scheme\s*[:\n\r\-]*\s*(20\d\d)",
        r"\bR-?(20\d\d)\b",
        r"(?:Regulation|Regulations|Curriculum|CBCS|Syllabus)\s*[:\-–]?\s*(20\d\d)",
        r"Effective\s+from\s+(?:the\s+)?(?:Academic\s+Year\s+)?(20\d\d)",
        r"Batch\s*(?:of)?\s*(20\d\d)",
    ]
    for pat in patterns:
        m = re.search(pat, full_text, re.IGNORECASE)
        if m:
            return m.group(1)

    # 2. Look for 4-digit year in filename
    m = re.search(r"\b(20\d\d)\b", filename)
    if m:
        return m.group(1)

    return "Not identified"


def extract_academic_year(full_text: str) -> str:
    """Detects academic year span (e.g. 2024-2025, 2023-24)."""
    header_chunk = full_text[:4000]
    m = re.search(r"\b(?:Academic\s+Year|AY|A\.Y\.)\s*[:\-–]?\s*(20\d\d\s*[-–/]\s*(?:20\d\d|\d\d))\b", header_chunk, re.IGNORECASE)
    if m:
        return re.sub(r"\s+", "", m.group(1))
    
    m_span = re.search(r"\b(20\d\d\s*[-–]\s*(?:20\d\d|\d\d))\b", header_chunk)
    if m_span:
        span = re.sub(r"\s+", "", m_span.group(1))
        # Ensure it's not a range like 2024-2028 (which is batch/duration)
        parts = re.split(r"[-–]", span)
        if len(parts) == 2:
            try:
                y1 = int(parts[0])
                y2 = int(parts[1]) if len(parts[1]) == 4 else (int(parts[0][:2] + parts[1]))
                if y2 - y1 == 1:
                    return f"{y1}-{y2}"
            except ValueError:
                pass

    return "Not identified"


def extract_semester(full_text: str) -> Optional[int]:
    """
    Identifies semester number if present in text.
    Returns None if no semester is identifiable (does NOT default to 1).
    """
    # 1. Explicit "Semester: IV" or "Semester 4" or "Semester\n1"
    m = re.search(r"Semester\s*[-:\n\r]*\s*([IVXLCDM\d]+)\b", full_text, re.IGNORECASE)
    if m:
        val = roman_to_int(m.group(1))
        if val is not None and 1 <= val <= 10:
            return val

    # 2. Textual ordinals: "1st sem", "First Semester", etc.
    ordinals = [
        (r"\b(?:1st|first)\s*sem(?:ester)?\b", 1),
        (r"\b(?:2nd|second)\s*sem(?:ester)?\b", 2),
        (r"\b(?:3rd|third)\s*sem(?:ester)?\b", 3),
        (r"\b(?:4th|fourth)\s*sem(?:ester)?\b", 4),
        (r"\b(?:5th|fifth)\s*sem(?:ester)?\b", 5),
        (r"\b(?:6th|sixth)\s*sem(?:ester)?\b", 6),
        (r"\b(?:7th|seventh)\s*sem(?:ester)?\b", 7),
        (r"\b(?:8th|eighth)\s*sem(?:ester)?\b", 8),
    ]
    for pat, sem_num in ordinals:
        if re.search(pat, full_text, re.IGNORECASE):
            return sem_num

    return None


def find_page_number_at_offset(text_with_markers: str, char_pos: int, default_page: int) -> int:
    """Finds the source page number for a given character offset in text containing <<<PAGE_X>>> markers."""
    preceding = text_with_markers[:char_pos]
    matches = re.findall(r"<<<PAGE_(\d+)>>>", preceding)
    if matches:
        return int(matches[-1])
    return default_page


def extract_topics_from_text(raw_text: str, default_page: int, text_with_markers: str, base_offset: int) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Splits syllabus text into individual topics with source page tracking.
    Applies a uniform rule across syllabus versions: strips page markers, textbook
    citation blocks, and hour counts before splitting atomic topics, and rejoins
    line-wrap hyphenation (e.g. 'Validation- Based' -> 'Validation-Based') while
    preserving genuine compound hyphenated terms ('B-Trees', 'Client-Server').
    """
    # Strip page markers cleanly without introducing artificial double spaces across page wraps
    cleaned = re.sub(r"\s*<<<PAGE_\d+>>>\s*", " ", raw_text)
    cleaned = re.sub(r"@#@#@", " ", cleaned)
    cleaned = re.sub(r"\b\d{8}\b", " ", cleaned)  # e.g. 17082026
    cleaned = re.sub(r"Number\s+of\s+Hours\s*:\s*\d+", " ", cleaned, flags=re.IGNORECASE)
    # Remove full TextBook citation clauses cleanly (even when Sections/pp. contain periods)
    cleaned = re.sub(
        r"\bText\s*Book\s*[-–\s\d]*:[\s\S]*?(?=(?:\bText\s*Book\b|\bReference\s*Book|\bSuggested\s*Learning|$))",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\(\s*(?:Sections?|pp\.?|Chapter)\s*[^)]*\)", " ", cleaned, flags=re.IGNORECASE)

    # Rejoin PDF soft line-wrap hyphenations and space-separated compound adjectives (e.g. "Log  Based" -> "Log-Based")
    cleaned = re.sub(r"\bValidation-\s+Based\b", "Validation-Based", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b(Three|ER-to|Multi|Non|Sub|Client|First|Real|Single|Command|Column|Line)-\s+([A-Za-z])", r"\1-\2", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b([A-Za-z]{2,20})\s{2,}(Based|Driven|Oriented|Dimensional|Specific)\b", r"\1-\2", cleaned)
    cleaned = re.sub(r"([a-z\)])\.([A-Z])", r"\1. \2", cleaned)

    # Protect commas inside balanced parenthetical lists so enumerations like "(Supervised, Unsupervised)" stay intact
    cleaned = re.sub(
        r"\(([^()]{1,140})\)",
        lambda m: "(" + m.group(1).replace(",", "\uFFF0") + ")",
        cleaned,
    )
    # Separate a closed parenthetical list from an immediately following Title-Case heading across PDF line breaks
    cleaned = re.sub(r"\)\s+(?=[A-Z][a-z]{2,})", "). ", cleaned)

    # Split uniformly by commas, semicolons, colons, spaced dashes, attached topic dashes ("Concept- Transaction"),
    # sentence boundaries (". " followed by Capital), and 2+ space column gaps in unpunctuated modules
    raw_parts = re.split(
        r"[,;:]|\s+[-–—]\s+|(?<=[a-z\)])[-–—]\s+(?=[A-Z])|\.\s+(?=[A-Z])|\s{2,}",
        cleaned,
    )
    topics = []
    subtopics = []
    seen = set()

    for part in raw_parts:
        p_clean = part.replace("\uFFF0", ",")
        p_clean = re.sub(r"\s+", " ", p_clean).strip(" .,-–—")
        # Strip leftover leading coordinating conjunctions produced by comma-list splits ("and Decrease..." -> "Decrease...")
        p_clean = re.sub(r"^(?:and|or)\s+", "", p_clean, flags=re.IGNORECASE).strip()
        if len(p_clean) < 3:
            continue
        if re.match(
            r"^(?:\d+[\.\-–\d]*|pp\.?\s*\d+.*|Chapters?\b.*|Text\s*books?\b.*|References?\b.*|Sections?\b.*|Modules?\b.*|Units?\b.*|Exotica\)?)$",
            p_clean,
            re.IGNORECASE,
        ):
            continue
        if is_noise_line(p_clean):
            continue
        norm_key = p_clean.lower()
        if norm_key in seen:
            continue
        seen.add(norm_key)

        # Find approximate position in text_with_markers to get exact source page
        t_pos = raw_text.find(p_clean[:25])
        if t_pos != -1:
            p_num = find_page_number_at_offset(text_with_markers, base_offset + t_pos, default_page)
        else:
            p_num = default_page

        if len(p_clean) > 160:
            subtopics.append(p_clean)
        else:
            topics.append({
                "topic": p_clean,
                "source_page": p_num,
            })

    return topics, subtopics


def parse_subject_units(
    sub_pages: List[Dict[str, Any]],
    code: str,
    title: str,
    credits: int,
    all_sub_text: str,
    warnings: List[str],
) -> List[Dict[str, Any]]:
    """
    Extracts units/modules/chapters, topics, and subtopics for a subject.
    Supports arbitrary unit counts (3, 4, 5, 6, 8+) and terminology (Unit, Module, Chapter, Section, Part, Block).
    Gracefully handles practical/lab experiment breakdowns and unnumbered continuous sections.
    """
    is_lab = ("LAB" in code or "Laboratory" in title or (credits <= 2 and "Experiments" in all_sub_text))
    units = []

    # Build concatenated subject text with page markers
    concat_text = ""
    for p in sub_pages:
        concat_text += f"\n<<<PAGE_{p['page_number']}>>>\n" + clean_text(p["text"])

    if not is_lab:
        # Generalized match for Unit / Module / Block / Paper
        # Supports numbers 1 to 20, Roman numerals I to XII, or letters A to E
        module_matches = []
        pattern = r"(?:^|\n)\s*(?:Module|Unit|Block|Paper)\s*[-:]?\s*([0-9IVXLCDM]+|[A-E])\b"

        for match in re.finditer(pattern, concat_text, re.IGNORECASE):
            m_num_raw = match.group(1).strip()
            m_num = roman_to_int(m_num_raw)
            if m_num is None:
                if m_num_raw.isdigit():
                    m_num = int(m_num_raw)
                elif len(m_num_raw) == 1 and m_num_raw.isalpha():
                    m_num = ord(m_num_raw.upper()) - ord('A') + 1

            if m_num is not None and 1 <= m_num <= 20:
                module_matches.append((m_num, match.start(), match.end()))

        # Deduplicate modules: keep the first occurrence of each unit number
        seen_mods = set()
        unique_modules = []
        for m_num, m_start, m_end in module_matches:
            if m_num not in seen_mods:
                seen_mods.add(m_num)
                unique_modules.append((m_num, m_start, m_end))

        unique_modules.sort(key=lambda x: x[0])

        # Generalized Missing Unit Recovery:
        # If consecutive units 1..4 exist (or fewer units than standard, e.g. exactly 4),
        # but an unnumbered distinct syllabus section appears after unit 4 before Textbooks/References,
        # recover it as Unit 5.
        if unique_modules and len(unique_modules) == 4:
            _, m4_start, m4_end = unique_modules[3]
            post_last_text = concat_text[m4_end:]
            end_boundary = re.search(
                r"(?:^|\n)\s*(?:Text\s*books?(?!\s*[-–\d])\s*:|Reference\s*books?(?!\s*[-–\d])\s*:|Suggested\s*Learning|Assessment\s*Details|Continuous\s*Internal|PRACTICAL\s*COMPONENTS|Course\s*outcomes)",
                post_last_text,
                re.IGNORECASE,
            )
            search_window = post_last_text[:end_boundary.start()] if end_boundary else post_last_text[:2000]

            # Check for candidate section heading like "Artificial Intelligence Applications: Introduction..."
            for m in re.finditer(r"(?:^|\n)[ \t]*([A-Z][A-Za-z0-9\s/&–\-]{5,60}):\s*([A-Za-z])", search_window):
                cand_title = m.group(1).strip()
                # Skip Module 4's own title (start < 100) and reference book mentions
                if m.start() > 100 and not re.search(r"Chapter|Book|Text\s*book|Reference|Author|Edition|Publish|McGraw|Pearson|Question|Module|Unit", cand_title, re.IGNORECASE):
                    cand_pos = m4_end + m.start()
                    unique_modules.append((5, cand_pos, cand_pos))
                    warnings.append(
                        f"Unit 5 heading inferred from syllabus section '{cand_title}' on page {find_page_number_at_offset(concat_text, cand_pos, sub_pages[0]['page_number'])}."
                    )
                    unique_modules.sort(key=lambda x: x[0])
                    break

        if unique_modules:
            for idx, (m_num, m_start, m_end) in enumerate(unique_modules):
                m_page = find_page_number_at_offset(concat_text, m_start, sub_pages[0]["page_number"])
                # Block extends until next module or until non-syllabus sections
                if idx + 1 < len(unique_modules):
                    block_end = unique_modules[idx + 1][1]
                else:
                    end_m = re.search(
                        r"(?:^|\n)\s*(?:Text\s*books?(?!\s*[-–\d])\s*:|Reference\s*books?(?!\s*[-–\d])\s*:|Suggested\s*Learning|Assessment\s*(?:Details|Structure)|Continuous\s*Internal|PRACTICAL\s*COMPONENTS|List\s*of\s*experiments|Course\s*outcomes|Sl\.\s*\n*\s*NO\b)",
                        concat_text[m_end:],
                        re.IGNORECASE,
                    )
                    block_end = (m_end + end_m.start()) if end_m else len(concat_text)

                mod_raw_text = concat_text[m_end:block_end].strip()

                # Filter noise lines while preserving single spaces across wrapped PDF page joins
                lines = [l.strip() for l in mod_raw_text.splitlines() if l.strip()]
                filtered_lines = []
                for l in lines:
                    if l == "@#@#@":
                        continue
                    if re.match(r"^(?:Module|Unit|Chapter|Section|Part)\s*[-:]?\s*[0-9IVXLCDM]+\b", l, re.IGNORECASE):
                        break
                    if re.match(r"^(?:Text\s*books?|References?\s*books?|Suggested\s*Learning|Assessment|Continuous\s*Internal|Course\s*outcome|Sl\.\s*No|Mapping\s*of|PRACTICAL\s*COMPONENTS)", l, re.IGNORECASE):
                        break
                    if not is_noise_line(l):
                        filtered_lines.append(l)

                mod_text = " ".join(filtered_lines)

                # Extract unit title (supporting comma-separated compound module headings up to 95 chars)
                unit_title = f"Unit {m_num}"
                t_match = re.match(r"^([A-Za-z0-9\s,&/–\-]{3,95}):\s*(.*)", mod_text)
                if t_match:
                    unit_title = t_match.group(1).strip()
                    content = t_match.group(2).strip()
                else:
                    content = mod_text

                # Parse topics
                topics, subtopics = extract_topics_from_text(
                    content, m_page, concat_text, m_end
                )

                units.append({
                    "unit_number": m_num,
                    "unit_title": unit_title,
                    "source_page": m_page,
                    "topics": topics,
                    "subtopics": subtopics[:6],
                })
        else:
            # Fallback for documents without explicit Unit/Module numbers
            m_top = re.search(r"(?:Topics|Focus|Contents|Syllabus)[:\-–]\s*([^\n\r]+)", all_sub_text, re.IGNORECASE)
            text_to_extract = m_top.group(1).strip() if m_top else all_sub_text
            topics, subtopics = extract_topics_from_text(
                text_to_extract, sub_pages[0]["page_number"], concat_text, 0
            )
            units.append({
                "unit_number": 1,
                "unit_title": "Core Curriculum Topics",
                "source_page": sub_pages[0]["page_number"],
                "topics": topics,
                "subtopics": subtopics[:6],
            })
    else:
        # Laboratory Course: Extract top-level experiments scoped strictly inside Experiments/PART-A/PART-B
        exp_start = re.search(
            r"(?:PART\s*[-–]\s*A|List\s+of\s+experiments|Sl\.?\s*NO\s*\n*\s*Experiments)",
            concat_text,
            re.IGNORECASE,
        )
        base_pos = exp_start.start() if exp_start else 0
        scoped = concat_text[base_pos:]
        exp_end = re.search(
            r"(?:^|\n)\s*(?:Text\s*books?\s*:|Reference\s*books?[^\n]*:|Course\s*outcomes?|Assessment\s*(?:Details|Structure)|Web\s*links\s+and\s+Video)",
            scoped,
            re.IGNORECASE,
        )
        scoped = scoped[:exp_end.start()] if exp_end else scoped

        part_b_match = re.search(r"(?:^|\n)\s*PART\s*[-–]\s*B[ \t]*(?=\n|$)", scoped, re.IGNORECASE)
        has_explicit_part_b = bool(part_b_match)
        part_b_pos = part_b_match.start() if part_b_match else len(scoped)

        exps_part_a = []
        exps_part_b = []
        seen_exps = set()

        for m in re.finditer(r"(?:^|\n)\s*(\d{1,2})(?:\.)?\s*\n?\s*([A-Z][^\n]+)", scoped):
            exp_num = int(m.group(1))
            if not (1 <= exp_num <= 15):
                continue
            exp_title = m.group(2).strip()
            if len(exp_title) < 12:
                continue
            # Exclude exam rubric notes, schema entity lines, and textbook citations using word boundaries
            if re.match(r"^(?:Note|Part|The\s+laboratory|Both\s+PART|Students\s+have)", exp_title, re.IGNORECASE):
                continue
            if re.search(r"^(?:BRANCH|STUDENT|BOOK|AUTHOR|ENROLL|COURSE|TEXT|Query|Queries|Execute)\b", exp_title):
                continue
            if re.search(r"\b(?:Text\s*books?|Reference\s*books?|McGraw|Pearson|Universities\s+Press)\b", exp_title, re.IGNORECASE):
                continue
            if exp_title in seen_exps:
                continue
            seen_exps.add(exp_title)

            p_num = find_page_number_at_offset(concat_text, base_pos + m.start(), sub_pages[0]["page_number"])
            item = (p_num, exp_num, exp_title)
            if has_explicit_part_b and m.start() >= part_b_pos:
                exps_part_b.append(item)
            else:
                exps_part_a.append(item)

        if exps_part_a or exps_part_b:
            if has_explicit_part_b:
                part_a_exps, part_b_exps = exps_part_a, exps_part_b
            else:
                half = max(1, len(exps_part_a) // 2)
                part_a_exps, part_b_exps = exps_part_a[:half], exps_part_a[half:]

            units.append({
                "unit_number": 1,
                "unit_title": "Part A: Core Laboratory Experiments",
                "source_page": part_a_exps[0][0] if part_a_exps else sub_pages[0]["page_number"],
                "topics": [{"topic": f"Exp {e[1]}: {e[2][:70]}", "source_page": e[0]} for e in part_a_exps],
                "subtopics": [e[2] for e in part_a_exps],
            })
            units.append({
                "unit_number": 2,
                "unit_title": "Part B: Advanced Applications & Mini-Projects",
                "source_page": part_b_exps[0][0] if part_b_exps else sub_pages[0]["page_number"] + 1,
                "topics": [{"topic": f"Exp {e[1]}: {e[2][:70]}", "source_page": e[0]} for e in part_b_exps],
                "subtopics": [e[2] for e in part_b_exps],
            })
        else:
            units.append({
                "unit_number": 1,
                "unit_title": "Laboratory Exercises and Technical Practice",
                "source_page": sub_pages[0]["page_number"],
                "topics": [{"topic": "Practical Program Design & Implementation", "source_page": sub_pages[0]["page_number"]}],
                "subtopics": [],
            })

    return units


def parse_subject_course_outcomes(sub_pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Extracts Course Outcomes (COs) with complete verbatim multi-line wording and source page numbers.
    Joins wrapped PDF continuation lines and filters out Bloom's taxonomy annotations (L1..L6).
    """
    cos = []
    seen_cos = set()

    stop_pat = re.compile(
        r"^(?:CO\s*[-–.]?\s*\d+\s*[:\-–.]|CO[1-8]$|Module\s*[-:]?\s*\d|Unit\s*[-:]?\s*\d|Note\s*:|PART\s*[-–]\s*[AB]\b|Mapping\s+of|Assessment\s+(?:Details|Structure)|Continuous\s+Internal|Suggested\s+Learning|Course\s+outcomes?|Sl\.\s*No|Description|Blooms|PO\d|PSO\d|L[1-6]$)",
        re.IGNORECASE,
    )

    for p in sub_pages:
        p_num = p["page_number"]
        p_txt = clean_text(p["text"])
        lines = [l.strip() for l in p_txt.splitlines()]

        idx = 0
        while idx < len(lines):
            l = lines[idx]
            if not l:
                idx += 1
                continue

            # Pattern 1: Inline CO e.g. "CO1: Apply..." with wrapped continuation lines
            m1 = re.match(r"^(CO\s*[-–.]?\s*\d+)\s*[:\-–.]\s*(.+)$", l, re.IGNORECASE)
            if m1:
                co_id = re.sub(r"[-\s.]", "", m1.group(1)).upper()
                parts = [m1.group(2).strip()]
                j = idx + 1
                while j < len(lines) and j < idx + 6:
                    nl = lines[j].strip()
                    if not nl or stop_pat.match(nl):
                        break
                    parts.append(nl)
                    j += 1
                desc = re.sub(r"\s+", " ", " ".join(parts)).strip()
                desc = re.sub(r"\b(real|decision|problem|client|open|shell|object)-\s+([a-z])", r"\1-\2", desc, flags=re.IGNORECASE)
                src_bl_m = re.search(r"(?:^|\s)\[?(L[1-6])\]?\s*$", desc, re.IGNORECASE)
                src_bl = src_bl_m.group(1).upper() if src_bl_m else None
                desc = re.sub(r"\s*\[?L[1-6]\]?\s*$", "", desc, flags=re.IGNORECASE).strip()
                if co_id not in seen_cos and len(desc) > 8:
                    seen_cos.add(co_id)
                    cos.append({
                        "outcome_id": co_id,
                        "description": desc,
                        "source_page": p_num,
                        "source_blooms_level": src_bl,
                    })
                idx = j
                continue

            # Pattern 2: Tabular CO e.g. "CO1 \n Demonstrate knowledge... \n L5"
            if re.match(r"^CO[1-8]$", l, re.IGNORECASE):
                co_id = l.upper()
                if co_id not in seen_cos:
                    desc_parts = []
                    src_bl = None
                    for offset in range(1, 12):
                        if idx + offset < len(lines):
                            next_l = lines[idx + offset].strip()
                            if not next_l:
                                continue
                            bl_line_m = re.match(r"^(L[1-6])\b", next_l, re.IGNORECASE)
                            if bl_line_m:
                                src_bl = bl_line_m.group(1).upper()
                                break
                            if re.match(r"^(?:CO[1-8]|PO[1-9]|PSO\d|Sl\.|Mapping|Blooms|Assessment)", next_l, re.IGNORECASE):
                                break
                            desc_parts.append(next_l)
                    desc_str = re.sub(r"\s+", " ", " ".join(desc_parts)).strip()
                    if src_bl is None:
                        inline_bl_m = re.search(r"(?:^|\s)\[?(L[1-6])\]?\s*$", desc_str, re.IGNORECASE)
                        if inline_bl_m:
                            src_bl = inline_bl_m.group(1).upper()
                    desc_str = re.sub(r"\s*\[?L[1-6]\]?\s*$", "", desc_str, flags=re.IGNORECASE).strip()
                    if desc_str and len(desc_str) > 8:
                        seen_cos.add(co_id)
                        cos.append({
                            "outcome_id": co_id,
                            "description": desc_str,
                            "source_page": p_num,
                            "source_blooms_level": src_bl,
                        })
                idx += 1
                continue

            idx += 1

        # Pattern 3: Unnumbered Course Outcomes under "Course outcomes:" header
        if not cos and re.search(r"Course\s+outcomes?", p_txt, re.IGNORECASE):
            co_match = re.search(
                r"Course\s+outcomes?[^\n:]*:\s*\n+(?:At\s+the\s+end\s+of\s+the\s+course[^\n]*\n+)?([\s\S]+?)(?:Assessment\s+Details|Continuous\s+Internal|Suggested\s+Learning|$)",
                p_txt,
                re.IGNORECASE,
            )
            if co_match:
                raw_items = [item.strip() for item in co_match.group(1).splitlines() if item.strip()]
                filtered_items = [
                    it for it in raw_items
                    if len(it) > 15 and not re.match(r"^(?:Sl\.|Blooms|PO\d|PSO\d|Level|L[1-6])", it, re.IGNORECASE)
                ]
                for c_idx, it in enumerate(filtered_items):
                    co_id = f"CO{c_idx + 1}"
                    src_bl_m = re.search(r"(?:^|\s)\[?(L[1-6])\]?\s*$", it, re.IGNORECASE)
                    src_bl = src_bl_m.group(1).upper() if src_bl_m else None
                    it_clean = re.sub(r"\s*\[?L[1-6]\]?\s*$", "", it, flags=re.IGNORECASE).strip()
                    if co_id not in seen_cos:
                        seen_cos.add(co_id)
                        cos.append({
                            "outcome_id": co_id,
                            "description": it_clean,
                            "source_page": p_num,
                            "source_blooms_level": src_bl,
                        })

    # Sort COs numerically (CO1, CO2, CO3...)
    cos.sort(key=lambda x: int(re.search(r"\d+", x["outcome_id"]).group(0)) if re.search(r"\d+", x["outcome_id"]) else 99)
    return cos


def parse_subject_course_objectives(sub_pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Extracts Course Objectives (distinct from Course Outcomes)."""
    objectives = []
    seen_objs = set()

    for p in sub_pages:
        p_num = p["page_number"]
        p_txt = clean_text(p["text"])

        # Look for Course Objectives block
        obj_match = re.search(
            r"Course\s+Objectives?[^\n:]*:\s*\n+([\s\S]+?)(?:Course\s+Outcomes?|Teaching\s+Hours|Module|Unit|Credits|$)",
            p_txt,
            re.IGNORECASE,
        )
        if obj_match:
            raw_lines = [l.strip() for l in obj_match.group(1).splitlines() if l.strip()]
            for l in raw_lines:
                # e.g. "1. Understand the fundamental..." or "• To learn..."
                cleaned = re.sub(r"^(?:[0-9]+[\.\)]|[-•*])\s*", "", l).strip()
                if len(cleaned) > 15 and not is_noise_line(cleaned):
                    obj_id = f"OBJ{len(objectives) + 1}"
                    if cleaned not in seen_objs:
                        seen_objs.add(cleaned)
                        objectives.append({
                            "objective_id": obj_id,
                            "description": cleaned,
                            "source_page": p_num,
                        })

    return objectives


def parse_subject_program_outcomes(sub_pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Extracts Program Outcomes (POs / PSOs) if defined within the course section."""
    pos = []
    seen_pos = set()

    for p in sub_pages:
        p_num = p["page_number"]
        p_txt = clean_text(p["text"])

        for m in re.finditer(r"^[ \t]*(P(?:S)?O\s*[-–.]?\s*\d+)[ \t]*[:\-–.][ \t]*([^\n\r]+)", p_txt, re.MULTILINE | re.IGNORECASE):
            po_id = re.sub(r"[-\s.]", "", m.group(1)).upper()
            desc = m.group(2).strip()
            if po_id not in seen_pos and len(desc) > 8:
                seen_pos.add(po_id)
                pos.append({
                    "outcome_id": po_id,
                    "description": desc,
                    "source_page": p_num,
                })

    return pos


def calculate_parsing_quality(
    metadata: Dict[str, Any],
    subjects: List[Dict[str, Any]],
    warnings: List[str],
    is_scanned: bool = False,
) -> Dict[str, Any]:
    """
    Computes an objective, transparent extraction quality assessment report.
    Returns completeness score (0-100), rating, missing fields, and diagnostic warnings.
    """
    if is_scanned:
        return {
            "score": 0,
            "rating": "Low",
            "metadata_completeness": "0/8 fields identified (0%)",
            "identified_fields": [],
            "missing_fields": ["university", "programme", "regulation_year", "semester", "subjects", "units", "topics", "outcomes"],
            "is_scanned_pdf": True,
            "ocr_required": True,
            "warnings": ["Document appears to be an image-only scanned PDF. OCR is required to extract text."],
        }

    # Evaluate 8 primary metadata fields
    fields_to_check = [
        ("university", metadata.get("university")),
        ("institution", metadata.get("institution")),
        ("department", metadata.get("department")),
        ("programme", metadata.get("programme")),
        ("degree_type", metadata.get("degree_type")),
        ("regulation_year", metadata.get("regulation_year")),
        ("academic_year", metadata.get("academic_year")),
        ("semester", metadata.get("semester")),
    ]

    identified = [k for k, v in fields_to_check if v and v != "Not identified" and v != "Unknown"]
    missing = [k for k, v in fields_to_check if not v or v in ("Not identified", "Unknown")]

    # Weighting:
    # Metadata: 35 points (pro-rated by identified fields)
    # Subjects identified: 25 points
    # Units with topics: 25 points
    # Course outcomes identified: 15 points
    score = 0
    score += int((len(identified) / len(fields_to_check)) * 35)

    if subjects:
        score += 25
        # Check units & topics coverage
        subjects_with_units = sum(1 for s in subjects if s.get("units") and len(s["units"]) > 0)
        units_with_topics = sum(1 for s in subjects for u in s.get("units", []) if u.get("topics") and len(u["topics"]) > 0)
        total_units = sum(len(s.get("units", [])) for s in subjects)

        if total_units > 0 and (units_with_topics / total_units) >= 0.75:
            score += 25
        elif total_units > 0:
            score += 15

        # Check outcomes coverage
        has_cos = any(s.get("course_outcomes") for s in subjects)
        if has_cos:
            score += 15

    score = min(100, score)

    if score >= 80:
        rating = "High"
    elif score >= 50:
        rating = "Medium"
    else:
        rating = "Low"

    pct = int((len(identified) / len(fields_to_check)) * 100)

    return {
        "score": score,
        "rating": rating,
        "metadata_completeness": f"{len(identified)}/{len(fields_to_check)} fields identified ({pct}%)",
        "identified_fields": identified,
        "missing_fields": missing,
        "is_scanned_pdf": False,
        "ocr_required": False,
        "warnings": warnings,
    }


def parse_syllabus(
    full_text: str,
    filename: str = "syllabus.pdf",
    pages: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Main entry point for academic syllabus structuring.
    Parses document metadata, subject boundaries, units, topics, and course outcomes.
    Supports both complete university syllabi (multi-subject) and single-subject course files.
    """
    warnings: List[str] = []

    # Handle scanned or empty documents
    if not full_text or not full_text.strip():
        quality = calculate_parsing_quality({}, [], ["The document contains no extracted text to parse."], is_scanned=True)
        return {
            "success": False,
            "filename": filename,
            "error": "The document contains no extracted text to parse.",
            "metadata": {
                "university": "Not identified",
                "institution": "Not identified",
                "department": "Not identified",
                "programme": "Not identified",
                "degree_type": "Not identified",
                "regulation_year": "Not identified",
                "academic_year": "Not identified",
                "semester": "Not identified",
                "total_subjects": 0,
            },
            "subjects": [],
            "extraction_statistics": {
                "subjects_identified": 0,
                "units_identified": 0,
                "topics_identified": 0,
                "course_outcomes_identified": 0,
            },
            "parsing_quality": quality,
            "parsing_warnings": quality["warnings"],
        }

    # Normalize pages representation
    if not pages:
        pages = [{"page_number": 1, "text": full_text}]

    clean_full_text = clean_text(full_text)

    # 1. Document-Level Metadata
    university = extract_university(clean_full_text)
    institution = extract_institution(clean_full_text)
    department = extract_department(clean_full_text)
    programme, degree_type = extract_programme(clean_full_text, filename)
    regulation_year = extract_regulation_year(clean_full_text, filename)
    academic_year = extract_academic_year(clean_full_text)
    semester = extract_semester(clean_full_text)

    # 2. Identify Subject Boundaries using Multi-Signal Detection
    subject_starts: List[Tuple[int, str]] = []

    for p in pages:
        p_num = p["page_number"]
        p_text = clean_text(p["text"])

        # Signal A: Explicit "Course Code" / "Subject Code" / "Paper Code"
        m = re.search(r"(?:Course|Subject|Paper|Sub)\s*(?:Code|No\.?|ID)[:\n\r\s]*([0-9A-Za-z\-]+)", p_text, re.IGNORECASE)
        if m:
            code_cand = m.group(1).strip()
            if is_valid_subject_code(code_cand):
                if not subject_starts or subject_starts[-1][0] != p_num:
                    subject_starts.append((p_num, code_cand))
                continue

        # Signal B: CODE: TITLE pattern at page header (e.g. "MCA-102: ADVANCED DATA STRUCTURES", "CS8501: THEORY OF COMPUTATION")
        m_alt = re.search(r"\b([A-Z]{2,4}[-\s]?\d{3,4}[A-Z]?)\s*[:\-–]\s*([A-Za-z0-9\s&,]{4,60})", p_text)
        if m_alt:
            code_alt = m_alt.group(1).strip()
            if is_valid_subject_code(code_alt):
                if not subject_starts or subject_starts[-1][0] != p_num:
                    subject_starts.append((p_num, code_alt))
                continue

        # Signal C: Model curriculum code pattern (e.g., PCC-CS501, 21CS54, 18MCA11)
        m_model = re.search(r"\b((?:PCC|ESC|HSMC|OEC|PEC)-[A-Z]{2,4}-\d{3}|\d{2}[A-Z]{2,4}\d{2,3})\b", p_text)
        if m_model:
            code_model = m_model.group(1).strip()
            if is_valid_subject_code(code_model):
                if not subject_starts or subject_starts[-1][0] != p_num:
                    subject_starts.append((p_num, code_model))
                continue

    if not subject_starts:
        # Single-subject document fallback
        subject_ranges = [(1, len(pages), "COURSE-1")]
    else:
        subject_ranges = []
        for i, (p_start, code) in enumerate(subject_starts):
            p_end = subject_starts[i+1][0] - 1 if i + 1 < len(subject_starts) else len(pages)
            subject_ranges.append((p_start, p_end, code))

    subjects = []

    # 3. Process each subject independently
    for p_start, p_end, code in subject_ranges:
        sub_pages = [p for p in pages if p_start <= p["page_number"] <= p_end]
        first_page_text = clean_text(sub_pages[0]["text"])
        all_sub_text = clean_text("\n\n".join([p["text"] for p in sub_pages]))

        # Subject Title Extraction
        title = None
        lines = [l.strip() for l in first_page_text.splitlines() if l.strip()]
        for idx, line in enumerate(lines):
            if re.match(r"^(?:Course|Subject|Paper|Sub)\s*(?:Code|No\.?|ID)", line, re.IGNORECASE):
                candidates = lines[max(0, idx-4):idx]
                filtered = [c for c in candidates if not re.search(r"template|Semester|\b\d+\b|^PG-|^\s*$", c, re.IGNORECASE)]
                if filtered:
                    title = filtered[-1]
                break

        if not title:
            # Check pattern: CODE: TITLE e.g. "MCA-102: ADVANCED DATA STRUCTURES"
            m_code_title = re.search(rf"\b{re.escape(code)}\s*[:\-–]\s*([^\n\r]+)", first_page_text, re.IGNORECASE)
            if m_code_title:
                title = m_code_title.group(1).strip()
            else:
                m = re.search(r"(?:Course|Subject|Paper)\s*Title\s*[:\-–]?\s*([^\n\r]+)", all_sub_text, re.IGNORECASE)
                if m:
                    title = m.group(1).strip()
                else:
                    m = re.search(r"([A-Za-z0-9\s&,\(\)\-]{4,65})\s*\n+(?:Course|Subject|Paper)\s*Code", first_page_text, re.IGNORECASE)
                    if m:
                        title = m.group(1).strip()

        if not title or title.upper() == code.upper():
            clean_fname = re.sub(r"[-_]", " ", Path(filename).stem).title()
            title = clean_fname if len(subject_ranges) == 1 else f"Subject {code}"

        # Clean title prefix
        title = re.sub(r"^(?:Semester[-\s]*[IVX\d]+\s*)+", "", title, flags=re.IGNORECASE).strip()

        # Subject Attributes (Credits, Marks, Teaching Hours, Exam Type)
        credits_m = re.search(r"(?:Credits|Credit)\s*[:\n\r]*\s*0?(\d+)", all_sub_text, re.IGNORECASE)
        credits = int(credits_m.group(1)) if credits_m else (4 if "IPCC" in all_sub_text else 3)

        cie_m = re.search(r"CIE\s*Marks\s*[:\n\r]*\s*(\d+)", all_sub_text, re.IGNORECASE)
        see_m = re.search(r"SEE\s*Marks\s*[:\n\r]*\s*(\d+)", all_sub_text, re.IGNORECASE)
        tot_m = re.search(r"Total\s*Marks\s*[:\n\r]*\s*(\d+)", all_sub_text, re.IGNORECASE)

        cie = int(cie_m.group(1)) if cie_m else 50
        see = int(see_m.group(1)) if see_m else 50
        total_marks = int(tot_m.group(1)) if tot_m else (cie + see)

        hours_m = re.search(r"(?:Teaching\s*Hours/Week|Hours/Week|LTPC?)[^\n\r]*[:\n\r]*\s*([0-9:]+)", all_sub_text, re.IGNORECASE)
        teaching_hours = hours_m.group(1).strip() if hours_m else "3:0:0"

        exam_m = re.search(r"Examination\s*type\s*(?:\(SEE\))?[:\n\r]*\s*([A-Za-z]+)", all_sub_text, re.IGNORECASE)
        if exam_m:
            examination_type = exam_m.group(1).strip()
        elif "LAB" in code or "Laboratory" in title:
            examination_type = "Practical"
        elif "IPCC" in all_sub_text:
            examination_type = "Integrated (Theory + Practical)"
        else:
            examination_type = "Theory"

        # Units & Topics
        units = parse_subject_units(sub_pages, code, title, credits, all_sub_text, warnings)

        # Categorized Learning Outcomes
        course_outcomes = parse_subject_course_outcomes(sub_pages)
        course_objectives = parse_subject_course_objectives(sub_pages)
        program_outcomes = parse_subject_program_outcomes(sub_pages)

        subjects.append({
            "subject_code": code,
            "subject_title": title,
            "semester": semester if semester is not None else "Not identified",
            "credits": str(credits),
            "teaching_hours": teaching_hours,
            "cie_marks": str(cie),
            "see_marks": str(see),
            "total_marks": str(total_marks),
            "examination_type": examination_type,
            "source_page": p_start,
            "source_page_end": p_end,
            "units": units,
            "course_outcomes": course_outcomes,
            "course_objectives": course_objectives,
            "program_outcomes": program_outcomes,
        })

    total_units = sum(len(s["units"]) for s in subjects)
    total_topics = sum(len(u["topics"]) for s in subjects for u in s["units"])
    total_cos = sum(len(s["course_outcomes"]) for s in subjects)

    metadata = {
        "university": university,
        "institution": institution,
        "department": department,
        "programme": programme,
        "degree_type": degree_type,
        "regulation_year": regulation_year,
        "academic_year": academic_year,
        "semester": semester if semester is not None else "Not identified",
        "total_subjects": len(subjects),
    }

    quality_assessment = calculate_parsing_quality(metadata, subjects, warnings)

    return {
        "success": True,
        "filename": filename,
        "metadata": metadata,
        "subjects": subjects,
        "extraction_statistics": {
            "subjects_identified": len(subjects),
            "units_identified": total_units,
            "topics_identified": total_topics,
            "course_outcomes_identified": total_cos,
        },
        "parsing_quality": quality_assessment,
        "parsing_warnings": quality_assessment["warnings"],
    }
