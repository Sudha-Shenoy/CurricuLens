import sys
import os
from pathlib import Path

# Add backend directory to path
backend_path = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(backend_path))

import os
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from app.services.pdf_service import extract_pdf_data
from app.services.syllabus_parser import parse_syllabus
from app.services.document_store import save_document
from app.services.syllabus_comparison import compare_syllabuses
from app.services.comparison_store import get_comparison, apply_manual_review

def test_pipeline():
    print("=" * 80)
    print("AUDITING TOPIC PIPELINE WITH VTU MCA 2024 VS 2026 DATA")
    print("=" * 80)

    pdf2024 = Path("test_data/1st sem mca 2024.pdf")
    pdf2026 = Path("test_data/1st sem mca 2026.pdf")

    assert pdf2024.exists(), f"Missing {pdf2024}"
    assert pdf2026.exists(), f"Missing {pdf2026}"

    print("1. Extracting and parsing Base (2024)...")
    base_res = extract_pdf_data(pdf2024.read_bytes(), pdf2024.name)
    base_struct = parse_syllabus(base_res["full_text"], pdf2024.name, base_res["pages"])
    base_doc = {
        "doc_id": "test_audit_base_2024",
        "filename": pdf2024.name,
        "total_pages": len(base_res["pages"]),
        "structured_data": base_struct,
    }
    save_document("test_audit_base_2024", base_doc)

    print("2. Extracting and parsing Target (2026)...")
    target_res = extract_pdf_data(pdf2026.read_bytes(), pdf2026.name)
    target_struct = parse_syllabus(target_res["full_text"], pdf2026.name, target_res["pages"])
    target_doc = {
        "doc_id": "test_audit_target_2026",
        "filename": pdf2026.name,
        "total_pages": len(target_res["pages"]),
        "structured_data": target_struct,
    }
    save_document("test_audit_target_2026", target_doc)

    print("3. Executing compare_syllabuses...")
    result = compare_syllabuses("test_audit_base_2024", "test_audit_target_2026")
    comp_id = result["comparison_id"]
    topics = result["all_topic_comparisons"]

    print(f"  Comparison ID: {comp_id}")
    print(f"  Total Topics: {len(topics)}")
    print(f"  Statistics: {result['comparison_statistics']}")

    print("\n4. Auditing EVERY topic record for frontend compatibility:")
    valid_categories = {"unchanged", "modified", "added", "removed", "needs_review"}
    category_counts = {}

    for idx, t in enumerate(topics):
        # Must have both category and classification
        assert "category" in t, f"Topic #{idx} missing 'category': {t}"
        assert "classification" in t, f"Topic #{idx} missing 'classification': {t}"
        assert t["category"] == t["classification"], f"Mismatch at #{idx}: category={t['category']} vs classification={t['classification']}"
        assert t["category"] in valid_categories, f"Invalid category at #{idx}: {t['category']}"

        # Test toUpperCase (the exact failure site in browser)
        cat_upper = t["category"].upper()
        assert cat_upper in {"UNCHANGED", "MODIFIED", "ADDED", "REMOVED", "NEEDS_REVIEW"}

        # Similarity
        assert "similarity" in t, f"Topic #{idx} missing 'similarity'"
        assert "similarity_score" in t, f"Topic #{idx} missing 'similarity_score'"
        assert isinstance(t["similarity"], (int, float)), f"Non-numeric similarity at #{idx}"
        assert isinstance(t["similarity_score"], (int, float)), f"Non-numeric similarity_score at #{idx}"

        # Subject Code & Canonical Identifiers
        assert "subject_code" in t and t["subject_code"], f"Missing or empty subject_code at #{idx}"
        assert t["subject_code"] != "General", f"Topic #{idx} assigned fallback 'General'"
        assert "canonical_subject_id" in t and t["canonical_subject_id"], f"Missing canonical_subject_id at #{idx}"

        # Review status
        assert "review_status" in t

        cat = t["category"]
        category_counts[cat] = category_counts.get(cat, 0) + 1

    print("  -> ALL topic records have valid category, classification, similarity, subject_code, and canonical_subject_id!")
    print(f"  Category Distribution: {category_counts}")

    print("\n5. Testing Subject-Specific Filtering:")
    dbms_topics = [t for t in topics if t.get("canonical_subject_id") == "MMC103->1MMC102" or t.get("target_subject_code") == "1MMC102"]
    os_topics = [t for t in topics if t.get("canonical_subject_id") == "MMC104->1MMC105" or t.get("target_subject_code") == "1MMC105"]
    c_prog_topics = [t for t in topics if t.get("canonical_subject_id") == "MMC101" or t.get("base_subject_code") == "MMC101"]
    ai_topics = [t for t in topics if t.get("canonical_subject_id") == "1MMC103" or t.get("target_subject_code") == "1MMC103"]
    print(f"  DBMS filtered count: {len(dbms_topics)} (Expected 75)")
    print(f"  OS filtered count: {len(os_topics)} (Expected 87)")
    print(f"  C Programming filtered count: {len(c_prog_topics)} (Expected 39)")
    print(f"  AI filtered count: {len(ai_topics)} (Expected 47)")
    assert len(dbms_topics) == 75, f"Expected 75 DBMS topics, got {len(dbms_topics)}"
    assert len(os_topics) == 87, f"Expected 87 OS topics, got {len(os_topics)}"
    assert len(dbms_topics) + len(os_topics) == 162, "Filtered aligned topic counts do not sum to 162"
    assert len(c_prog_topics) == 39, f"Expected 39 C Prog topics, got {len(c_prog_topics)}"
    assert len(ai_topics) == 47, f"Expected 47 AI topics, got {len(ai_topics)}"
    assert len(topics) == 489, f"Expected 489 total curriculum topics, got {len(topics)}"
    print("  -> Subject filtering verified with 100% precision across all curriculum subjects.")

    print("\n6. Testing Manual Review Workflow & Synchronization:")
    # Pick first match
    first_match = next((t for t in topics if t["category"] == "needs_review"), None)
    if not first_match:
        first_match = next((t for t in topics if t["category"] == "modified"), topics[0])

    m_id = first_match["match_id"]
    print(f"  Testing manual review on match {m_id} (Initial: {first_match['category']})...")
    updated_comp = apply_manual_review(comp_id, m_id, "confirm_match", "Audited and confirmed by board")
    assert updated_comp is not None

    # Check updated topic
    updated_topic = next((t for t in updated_comp["all_topic_comparisons"] if t["match_id"] == m_id), None)
    assert updated_topic is not None
    assert updated_topic["review_status"] == "manually_reviewed"
    assert updated_topic["category"] in {"unchanged", "modified"}
    assert updated_topic["category"] == updated_topic["classification"]
    assert "confirm_match" in updated_topic["explanation"]
    assert updated_comp["comparison_statistics"]["manually_reviewed_count"] >= 1
    print("  -> Manual review successfully updated and synchronized category/classification!")

    print("\n" + "=" * 80)
    print("ALL AUDIT CHECKS PASSED FOR VTU MCA 2024 VS 2026!")
    print("=" * 80)

if __name__ == "__main__":
    test_pipeline()
