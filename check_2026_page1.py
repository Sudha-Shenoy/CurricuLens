import fitz

doc = fitz.open("test_data/1st sem mca 2026.pdf")
print("=== PAGE 1 OF 2026 ===")
print(doc[0].get_text())
doc.close()
