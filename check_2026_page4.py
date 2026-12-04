import fitz

doc = fitz.open("test_data/1st sem mca 2026.pdf")
print("=== PAGE 4 OF 2026 ===")
print(doc[3].get_text())
doc.close()
