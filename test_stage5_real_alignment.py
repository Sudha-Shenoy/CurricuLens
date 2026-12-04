import sys
sys.path.insert(0, 'backend')
import json
from app.services import pdf_service, syllabus_parser, document_store
from app.services.syllabus_comparison import compare_syllabuses

print("Loading and parsing VTU MCA 2024 and 2026 syllabus PDFs...")

with open('test_data/1st sem mca 2024.pdf', 'rb') as f:
    pdf1 = pdf_service.extract_pdf_data(f.read(), '1st sem mca 2024.pdf')
struct1 = syllabus_parser.parse_syllabus(pdf1['full_text'], '1st sem mca 2024.pdf', pdf1['pages'])
doc1 = {
    "doc_id": "doc_2024_test",
    "filename": "1st sem mca 2024.pdf",
    "total_pages": pdf1["total_pages"],
    "total_characters": pdf1.get("extracted_characters", 0),
    "structured_data": struct1,
}
document_store.save_document("doc_2024_test", doc1)

with open('test_data/1st sem mca 2026.pdf', 'rb') as f:
    pdf2 = pdf_service.extract_pdf_data(f.read(), '1st sem mca 2026.pdf')
struct2 = syllabus_parser.parse_syllabus(pdf2['full_text'], '1st sem mca 2026.pdf', pdf2['pages'])
doc2 = {
    "doc_id": "doc_2026_test",
    "filename": "1st sem mca 2026.pdf",
    "total_pages": pdf2["total_pages"],
    "total_characters": pdf2.get("extracted_characters", 0),
    "structured_data": struct2,
}
document_store.save_document("doc_2026_test", doc2)

print(f"Base doc ID: {doc1['doc_id']} ({len(struct1['subjects'])} subjects)")
print(f"Target doc ID: {doc2['doc_id']} ({len(struct2['subjects'])} subjects)")

print("\nRunning compare_syllabuses...")
comparison = compare_syllabuses(doc1['doc_id'], doc2['doc_id'])

print(f"Comparison ID: {comparison['comparison_id']}")
stats = comparison['comparison_statistics']
print("\n=== COMPARISON STATISTICS ===")
for k, v in stats.items():
    print(f"  {k}: {v}")

print(f"\nTotal subject comparisons in output: {len(comparison['subject_comparisons'])}")
print(f"Total topics in all_topic_comparisons: {len(comparison['all_topic_comparisons'])}")

# Check aligned subjects
print("\n=== ALIGNED SUBJECTS ===")
for pair in comparison['aligned_subjects']:
    b = pair['base_subject']
    t = pair['target_subject']
    print(f"  {b['subject_code']} ({b['subject_title']}) -> {t['subject_code']} ({t['subject_title']})")
    print(f"    Method: {pair.get('alignment_method')}, Confidence: {pair.get('alignment_confidence')}, TitleSim: {pair.get('title_similarity')}")

# Check ambiguous subjects
print("\n=== AMBIGUOUS SUBJECT CANDIDATES ===")
for amb in comparison['ambiguous_subjects']:
    b = amb['base_subject']
    t = amb['target_subject']
    print(f"  {b['subject_code']} ({b['subject_title']}) -> {t['subject_code']} ({t['subject_title']})")
    print(f"    Confidence: {amb.get('alignment_confidence')}, TitleSim: {amb.get('title_similarity')}, Reason: {amb.get('reason')}")

# Check phased out subjects
print("\n=== PHASED OUT (REMOVED) SUBJECTS ===")
for rem in comparison['removed_subjects']:
    print(f"  {rem['subject_code']} - {rem['subject_title']} ({rem['total_topics']} topics)")

# Check newly introduced subjects
print("\n=== NEWLY INTRODUCED (ADDED) SUBJECTS ===")
for add in comparison['added_subjects']:
    print(f"  {add['subject_code']} - {add['subject_title']} ({add['total_topics']} topics)")

# Verify no coincidental match between MMC102 and 1MMC102
for pair in comparison['aligned_subjects']:
    b_code = pair['base_subject']['subject_code']
    t_code = pair['target_subject']['subject_code']
    assert not (b_code == 'MMC102' and '102' in t_code), "ERROR: MMC102 incorrectly aligned with 1MMC102!"

print("\nAll assertions passed successfully!")
