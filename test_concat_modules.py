import fitz
import re

doc = fitz.open("test_data/1st sem mca 2026.pdf")

# Test 1MMC105 (Pages 9 to 14)
pages_9_14 = []
for p in range(8, 14):
    pages_9_14.append((p + 1, doc[p].get_text().replace('\xad', '-')))

# Let's concatenate with page marker e.g. \n<<<PAGE_X>>>\n
concat_text = ""
for p_num, p_txt in pages_9_14:
    concat_text += f"\n<<<PAGE_{p_num}>>>\n" + p_txt

# Now find all Module headers in concat_text
print("=== MODULES FOUND IN 1MMC105 ===")
for m in re.finditer(r'(?:^|\n)\s*(?:Module|Unit)\s*[-:]?\s*([1-5IVX]+)\b', concat_text, re.IGNORECASE):
    # Find page
    preceding = concat_text[:m.start()]
    page_match = re.findall(r'<<<PAGE_(\d+)>>>', preceding)
    page_no = int(page_match[-1]) if page_match else 9
    print(f"Module {m.group(1)} starts at char {m.start()} on Page {page_no}")
    # print snippet
    snippet = concat_text[m.start():m.start()+150].replace('\n', ' ')
    print(f"   Snippet: {snippet}")

# Test 1MMC106 (Pages 15 to 18)
pages_15_18 = []
for p in range(14, 18):
    pages_15_18.append((p + 1, doc[p].get_text().replace('\xad', '-')))

concat_text_106 = ""
for p_num, p_txt in pages_15_18:
    concat_text_106 += f"\n<<<PAGE_{p_num}>>>\n" + p_txt

print("\n=== MODULES FOUND IN 1MMC106 ===")
for m in re.finditer(r'(?:^|\n)\s*(?:Module|Unit)\s*[-:]?\s*([1-5IVX]+)\b', concat_text_106, re.IGNORECASE):
    preceding = concat_text_106[:m.start()]
    page_match = re.findall(r'<<<PAGE_(\d+)>>>', preceding)
    page_no = int(page_match[-1]) if page_match else 15
    print(f"Module {m.group(1)} starts at char {m.start()} on Page {page_no}")
    snippet = concat_text_106[m.start():m.start()+150].replace('\n', ' ')
    print(f"   Snippet: {snippet}")

doc.close()
