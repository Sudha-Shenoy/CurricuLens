import fitz

doc = fitz.open("test_data/1st sem mca 2026.pdf")
print("=== 1MMC105 Page 9 & 10 ===")
print("PAGE 9:")
print(doc[8].get_text())
print("\nPAGE 10:")
print(doc[9].get_text())

print("\n=== 1MMC106 Page 15 & 16 ===")
print("PAGE 15:")
print(doc[14].get_text())
print("\nPAGE 16:")
print(doc[15].get_text())
doc.close()
