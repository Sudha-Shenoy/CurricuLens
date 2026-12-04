import fitz

doc = fitz.open("test_data/1st sem mca 2024.pdf")
page = doc[0]
text_default = page.get_text("text")
blocks = page.get_text("blocks")

print("=== DEFAULT TEXT (First 300 chars) ===")
print(text_default[:300])

print("\n=== BLOCKS COUNT ===", len(blocks))
for b in blocks[:5]:
    # (x0, y0, x1, y1, text, block_no, block_type)
    print(f"Block {b[5]} (type={b[6]}): bbox=({b[0]:.1f}, {b[1]:.1f}, {b[2]:.1f}, {b[3]:.1f}) -> {repr(b[4][:50])}")

doc.close()
