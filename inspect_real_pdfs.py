import fitz  # PyMuPDF
import sys

def inspect_pdf(pdf_path):
    print("=" * 80)
    print(f"INSPECTING: {pdf_path}")
    print("=" * 80)
    doc = fitz.open(pdf_path)
    print(f"Total Pages: {len(doc)}")
    
    for page_idx in range(len(doc)):
        page = doc[page_idx]
        text = page.get_text()
        first_few_lines = [l.strip() for l in text.splitlines() if l.strip()][:6]
        print(f"\n--- Page {page_idx + 1} (chars: {len(text)}) ---")
        print("Header snippet:")
        for line in first_few_lines:
            print(f"   | {line}")
            
    doc.close()

if __name__ == "__main__":
    inspect_pdf("test_data/1st sem mca 2024.pdf")
    inspect_pdf("test_data/1st sem mca 2026.pdf")
