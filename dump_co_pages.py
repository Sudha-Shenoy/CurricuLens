import fitz

doc = fitz.open("test_data/1st sem mca 2024.pdf")
for p in [4, 9, 12, 15, 17, 21]:
    print(f"\n==================== PAGE {p} ====================")
    print(doc[p-1].get_text())
doc.close()
