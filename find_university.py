import fitz
import re

for path in ["test_data/1st sem mca 2024.pdf", "test_data/1st sem mca 2026.pdf"]:
    doc = fitz.open(path)
    print(f"\nSearching university in {path}...")
    found = []
    for i in range(len(doc)):
        txt = doc[i].get_text()
        m = re.findall(r'(?:Visvesvaraya\s*Technological\s*University|VTU|[A-Z][a-zA-Z\s]+University)', txt)
        if m:
            found.extend(m)
    print("Matches:", set(found[:10]))
    doc.close()
