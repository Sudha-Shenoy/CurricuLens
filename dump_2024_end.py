import fitz

def dump_pages(pdf_path, name, pages_to_dump):
    print("=" * 80)
    print(f"DUMPING {name}: {pdf_path}")
    print("=" * 80)
    doc = fitz.open(pdf_path)
    for p in pages_to_dump:
        if 0 <= p < len(doc):
            print(f"\n--- PAGE {p+1} ---")
            print(doc[p].get_text())
    doc.close()

if __name__ == "__main__":
    # Let's inspect pages 16 to 23 of 2024
    dump_pages("test_data/1st sem mca 2024.pdf", "2024 (Pages 16-23)", list(range(15, 23)))
