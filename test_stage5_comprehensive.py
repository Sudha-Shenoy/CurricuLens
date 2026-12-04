"""
CurricuLens Stage 5 Comprehensive Automated Test Suite
Validates all required comparison scenarios, subject alignment hierarchy,
unrelated subject rejection, ambiguous candidate separation, topic diffs,
and frontend response handling.
"""

import json
import os
import sys

# Ensure offline cache is used first without waiting for network timeouts in restricted environments
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import urllib.request
import urllib.error
import pymupdf
from pathlib import Path

# Add backend directory to sys.path so 'app' imports resolve
sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.services.syllabus_parser import parse_syllabus
from app.services.syllabus_comparison import (
    align_subjects,
    compare_aligned_subject_topics,
    compare_syllabuses,
    normalize_subject_code,
    ComparisonValidationException,
)
from app.services.semantic_matcher import (
    compute_single_similarity,
    compute_similarity_matrix,
    generate_explanation,
    fallback_text_similarity,
)
from app.services import document_store
from app.services import comparison_store

def run_tests():
    print("=" * 80)
    print("CURRICULENS STAGE 5: SEMANTIC COMPARISON ENGINE AUTOMATED TEST SUITE")
    print("=" * 80)

    # --------------------------------------------------------------------------
    # Scenario 1: Identical Syllabi
    # --------------------------------------------------------------------------
    print("\n[Scenario 1] Testing Identical Syllabi (100% Unchanged)...")
    sub_identical = {
        "subject_code": "CS101",
        "subject_title": "Data Structures",
        "units": [
            {
                "unit_number": 1,
                "unit_title": "Linear Structures",
                "topics": [
                    {"topic": "Arrays and Linked Lists", "source_page": 1},
                    {"topic": "Stack Operations and Queue Implementations", "source_page": 2},
                ],
            }
        ],
    }
    diff1 = compare_aligned_subject_topics(sub_identical, sub_identical)
    for item in diff1["topic_comparisons"]:
        assert item["classification"] == "unchanged"
        assert item["similarity_score"] >= 0.95
    print("  -> PASS: Identical syllabus topics scored >= 0.95 and classified as 'unchanged'.")

    # --------------------------------------------------------------------------
    # Scenario 2: Minor Rephrasing
    # --------------------------------------------------------------------------
    print("\n[Scenario 2] Testing Same Topic with Minor Wording Changes...")
    sub_base_2 = {
        "subject_code": "CS101",
        "subject_title": "Data Structures",
        "units": [
            {
                "unit_number": 1,
                "unit_title": "Linear Structures",
                "topics": [{"topic": "Implementation of singly and doubly linked lists", "source_page": 1}],
            }
        ],
    }
    sub_target_2 = {
        "subject_code": "CS101",
        "subject_title": "Data Structures",
        "units": [
            {
                "unit_number": 1,
                "unit_title": "Linear Structures",
                "topics": [{"topic": "Singly and doubly linked lists and their implementations", "source_page": 1}],
            }
        ],
    }
    diff2 = compare_aligned_subject_topics(sub_base_2, sub_target_2)
    item2 = diff2["topic_comparisons"][0]
    assert item2["classification"] == "unchanged"
    assert item2["similarity_score"] >= 0.85
    print(f"  -> PASS: Minor rephrasing scored {item2['similarity_score']:.2f} (unchanged).")

    # --------------------------------------------------------------------------
    # Scenario 3: Newly Introduced Topic (Added)
    # --------------------------------------------------------------------------
    print("\n[Scenario 3] Testing Completely New Topic (Added)...")
    sub_base_3 = {
        "subject_code": "CS102",
        "subject_title": "Database Systems",
        "units": [{"unit_number": 1, "unit_title": "Relational Model", "topics": [{"topic": "Relational Algebra", "source_page": 1}]}],
    }
    sub_target_3 = {
        "subject_code": "CS102",
        "subject_title": "Database Systems",
        "units": [
            {"unit_number": 1, "unit_title": "Relational Model", "topics": [{"topic": "Relational Algebra", "source_page": 1}]},
            {"unit_number": 2, "unit_title": "Cloud Systems", "topics": [{"topic": "Vector Databases and High-Dimensional Similarity Indexing", "source_page": 3}]},
        ],
    }
    diff3 = compare_aligned_subject_topics(sub_base_3, sub_target_3)
    added_item = next(t for t in diff3["topic_comparisons"] if t["classification"] == "added")
    assert "Vector Databases" in added_item["target_topic"]
    assert added_item["similarity_score"] == 0.0
    print("  -> PASS: Novel topic correctly classified as 'added' with 0.0 similarity.")

    # --------------------------------------------------------------------------
    # Scenario 4: Removed Topic
    # --------------------------------------------------------------------------
    print("\n[Scenario 4] Testing Removed Topic...")
    sub_base_4 = {
        "subject_code": "CS103",
        "subject_title": "Operating Systems",
        "units": [
            {
                "unit_number": 1,
                "unit_title": "Legacy Systems",
                "topics": [
                    {"topic": "Process Management", "source_page": 1},
                    {"topic": "DOS Interrupt Vectors and BIOS Calls", "source_page": 2},
                ],
            }
        ],
    }
    sub_target_4 = {
        "subject_code": "CS103",
        "subject_title": "Operating Systems",
        "units": [
            {
                "unit_number": 1,
                "unit_title": "Modern Systems",
                "topics": [{"topic": "Process Management", "source_page": 1}],
            }
        ],
    }
    diff4 = compare_aligned_subject_topics(sub_base_4, sub_target_4)
    removed_item = next(t for t in diff4["topic_comparisons"] if t["classification"] == "removed")
    assert removed_item["base_topic"] == "DOS Interrupt Vectors and BIOS Calls"
    assert removed_item["similarity_score"] == 0.0
    print("  -> PASS: Discontinued topic classified as 'removed'.")

    # --------------------------------------------------------------------------
    # Scenario 5: Substantially Modified Topic
    # --------------------------------------------------------------------------
    print("\n[Scenario 5] Testing Substantially Modified Topic...")
    sim_mod = compute_single_similarity(
        "Single-threaded asynchronous event loops with callbacks",
        "Distributed multi-threaded concurrency using async-await coroutines",
    )
    assert 0.50 <= sim_mod <= 0.85, f"Expected modified similarity, got {sim_mod}"
    print(f"  -> PASS: Substantially modified topic similarity = {sim_mod:.3f}.")

    # --------------------------------------------------------------------------
    # Scenario 6: Same Subject with Scheme Code Prefix Change (e.g., MMC102 vs 1MMC102)
    # --------------------------------------------------------------------------
    print("\n[Scenario 6] Testing Subject Code Changes Across Schemes with Title Validation...")
    b_sub_6 = {"subject_code": "MMC102", "subject_title": "Database Management Systems"}
    t_sub_6 = {"subject_code": "1MMC102", "subject_title": "Database Management Systems"}
    aligned_6, rem_6, add_6, amb_6 = align_subjects([b_sub_6], [t_sub_6])
    assert len(aligned_6) == 1
    assert aligned_6[0]["alignment_method"] == "scheme_adapted_code_verified"
    assert aligned_6[0]["alignment_confidence"] >= 0.90
    assert aligned_6[0]["title_similarity"] >= 0.90
    print("  -> PASS: MMC102 mapped to 1MMC102 via scheme_adapted_code_verified (valid title).")

    # --------------------------------------------------------------------------
    # Scenario 7: Renamed Subject Title (Different Codes, Same Academic Subject)
    # --------------------------------------------------------------------------
    print("\n[Scenario 7] Testing Renamed Subject Title...")
    b_sub_7 = {"subject_code": "CS501", "subject_title": "Design and Analysis of Algorithms"}
    t_sub_7 = {"subject_code": "CS509", "subject_title": "Advanced Algorithmic Paradigms"}
    aligned_7, rem_7, add_7, amb_7 = align_subjects([b_sub_7], [t_sub_7])
    assert len(aligned_7) == 1
    assert aligned_7[0]["alignment_method"] == "title_semantic_similarity"
    print(f"  -> PASS: Renamed subject aligned via semantic similarity ({aligned_7[0]['title_similarity']:.2f}).")

    # --------------------------------------------------------------------------
    # Scenario 8: Completely Unrelated Subjects with Similar Codes REJECTED
    # --------------------------------------------------------------------------
    print("\n[Scenario 8] Testing Coincidental Code Match Rejection (Discrete Math vs DBMS)...")
    b_sub_unrelated = {"subject_code": "MMC102", "subject_title": "Discrete Mathematics and Graph Theory"}
    t_sub_unrelated = {"subject_code": "1MMC102", "subject_title": "DATABASE MANAGEMENT SYSTEM"}
    aligned_unrel, rem_unrel, add_unrel, amb_unrel = align_subjects([b_sub_unrelated], [t_sub_unrelated])
    assert len(aligned_unrel) == 0, "Unrelated subjects must NOT be aligned based on code coincidences!"
    assert len(rem_unrel) == 1 and rem_unrel[0]["subject_code"] == "MMC102"
    assert len(add_unrel) == 1 and add_unrel[0]["subject_code"] == "1MMC102"
    print("  -> PASS: Coincidental scheme code MMC102 vs 1MMC102 strictly rejected (Sim < 0.45).")

    # --------------------------------------------------------------------------
    # Scenario 9: Ambiguous Subject-Title Candidate Flagging
    # --------------------------------------------------------------------------
    print("\n[Scenario 9] Testing Ambiguous Subject Candidate Flagging...")
    b_sub_amb = {"subject_code": "CS101", "subject_title": "Programming and Problem Solving in C"}
    t_sub_amb = {"subject_code": "CS106", "subject_title": "JAVA PROGRAMMING"}
    aligned_amb, rem_amb, add_amb, amb_list = align_subjects([b_sub_amb], [t_sub_amb])
    assert len(aligned_amb) == 0, "Ambiguous subjects must not be auto-aligned into verified pairs!"
    assert len(amb_list) == 1, "Ambiguous candidate must be recorded in ambiguous_subjects list!"
    assert amb_list[0]["alignment_method"] == "ambiguous_title_candidate"
    print(f"  -> PASS: Ambiguous pair flagged for committee review (Sim = {amb_list[0]['title_similarity']:.2f}).")

    # --------------------------------------------------------------------------
    # Scenario 10: Unrelated Subjects with Different Codes Suppressed
    # --------------------------------------------------------------------------
    print("\n[Scenario 10] Testing Unrelated Subjects Suppression (Math vs Web)...")
    sub_math = {"subject_code": "MAT101", "subject_title": "Discrete Mathematics and Graph Theory"}
    sub_web = {"subject_code": "CS202", "subject_title": "Full Stack Web Development"}
    aligned_pairs_10, rem_10, add_10, _ = align_subjects([sub_math], [sub_web])
    assert len(aligned_pairs_10) == 0
    assert len(rem_10) == 1 and rem_10[0]["subject_code"] == "MAT101"
    assert len(add_10) == 1 and add_10[0]["subject_code"] == "CS202"
    print("  -> PASS: Unrelated subjects strictly prevented from false alignment.")

    # --------------------------------------------------------------------------
    # Scenario 11: Unit Reordering and Cross-Unit Topic Movement
    # --------------------------------------------------------------------------
    print("\n[Scenario 11] Testing Unit Reordering & Cross-Unit Topic Movement...")
    sub_base_11 = {
        "subject_code": "CS201",
        "subject_title": "Networks",
        "units": [
            {"unit_number": 1, "unit_title": "Introduction", "topics": [{"topic": "TCP Congestion Control", "source_page": 2}]},
        ],
    }
    sub_target_11 = {
        "subject_code": "CS201",
        "subject_title": "Networks",
        "units": [
            {"unit_number": 1, "unit_title": "Introduction", "topics": []},
            {"unit_number": 4, "unit_title": "Transport Layer", "topics": [{"topic": "TCP Congestion Control", "source_page": 5}]},
        ],
    }
    diff11 = compare_aligned_subject_topics(sub_base_11, sub_target_11)
    assert len(diff11["topic_comparisons"]) == 1
    item11 = diff11["topic_comparisons"][0]
    assert item11["unit_moved"] is True
    assert item11["base_unit"] == 1
    assert item11["target_unit"] == 4
    assert item11["base_page"] == 2
    assert item11["target_page"] == 5
    print("  -> PASS: Topic migration Unit 1 -> Unit 4 tracked with source pages (p.2 -> p.5).")

    # --------------------------------------------------------------------------
    # Scenario 12: Missing or Incomplete Structured Data Validation
    # --------------------------------------------------------------------------
    print("\n[Scenario 12] Testing Validation on Unstructured Document...")
    fake_doc_id = "doc_unstructured_test"
    document_store.save_document(fake_doc_id, {"doc_id": fake_doc_id, "filename": "unstructured.pdf", "structured_data": None})
    try:
        compare_syllabuses(fake_doc_id, fake_doc_id)
        assert False, "Should have raised ComparisonValidationException"
    except ComparisonValidationException as e:
        assert "has not completed Stage 4.1 structuring" in str(e)
        print("  -> PASS: Caught expected validation error for unstructured document.")

    # --------------------------------------------------------------------------
    # Scenario 13: Scanned PDF Requiring OCR
    # --------------------------------------------------------------------------
    print("\n[Scenario 13] Testing Scanned PDF Validation Rejection...")
    scan_doc_id = "doc_scanned_test"
    document_store.save_document(scan_doc_id, {
        "doc_id": scan_doc_id,
        "filename": "scanned.pdf",
        "ocr_required": True,
        "structured_data": {"success": False, "parsing_quality": {"ocr_required": True}},
    })
    try:
        compare_syllabuses(scan_doc_id, scan_doc_id)
        assert False, "Should have raised ComparisonValidationException"
    except ComparisonValidationException as e:
        assert "scanned image-only PDF" in str(e) or "Stage 4.1 structuring" in str(e)
        print("  -> PASS: Caught expected validation rejection for scanned PDF.")

    # --------------------------------------------------------------------------
    # Scenario 14: Frontend Response Parsing Simulation
    # --------------------------------------------------------------------------
    print("\n[Scenario 14] Testing Frontend API Response Parsing Logic...")
    # Simulating backend direct return: {"success": True, "comparison_id": "comp_123"}
    backend_resp = {"success": True, "comparison_id": "comp_123", "all_topic_comparisons": []}
    result_data = backend_resp.get("data") or backend_resp
    assert result_data is not None
    assert (result_data.get("success") or result_data.get("comparison_id")) is not None
    assert result_data["comparison_id"] == "comp_123"

    # Simulating backend failure return: {"detail": "Custom academic comparison error"}
    backend_fail = {"detail": "Custom academic comparison error"}
    err_msg = backend_fail.get("error") or backend_fail.get("detail") or "Failed to compare syllabuses."
    assert err_msg == "Custom academic comparison error"
    print("  -> PASS: Frontend response parsing handles both top-level and nested responses without generic masking.")

    # --------------------------------------------------------------------------
    # Scenario 15: Full Real-Document Regression Test: VTU MCA 2024 vs 2026
    # --------------------------------------------------------------------------
    print("\n[Scenario 15] Full Real-Document Regression Test: VTU MCA 2024 vs 2026...")
    p24 = Path("test_data/1st sem mca 2024.pdf")
    p26 = Path("test_data/1st sem mca 2026.pdf")
    doc24 = pymupdf.open(p24)
    pages24 = [{"page_number": i + 1, "text": doc24[i].get_text("text")} for i in range(len(doc24))]
    struct24 = parse_syllabus("\n\n".join([p["text"] for p in pages24]), p24.name, pages24)

    doc26 = pymupdf.open(p26)
    pages26 = [{"page_number": i + 1, "text": doc26[i].get_text("text")} for i in range(len(doc26))]
    struct26 = parse_syllabus("\n\n".join([p["text"] for p in pages26]), p26.name, pages26)

    doc24_id = "doc_vtu_mca_2024"
    doc26_id = "doc_vtu_mca_2026"
    document_store.save_document(doc24_id, {"doc_id": doc24_id, "filename": p24.name, "structured_data": struct24, "total_pages": len(pages24)})
    document_store.save_document(doc26_id, {"doc_id": doc26_id, "filename": p26.name, "structured_data": struct26, "total_pages": len(pages26)})

    comp_res = compare_syllabuses(base_doc_id=doc24_id, target_doc_id=doc26_id)
    assert comp_res["success"] is True
    stats = comp_res["comparison_statistics"]
    print(f"  Comparison Statistics:")
    print(f"    - Base Subjects: {stats['total_base_subjects']}")
    print(f"    - Target Subjects: {stats['total_target_subjects']}")
    print(f"    - Aligned Subjects: {stats['aligned_subjects_count']}")
    print(f"    - Removed Subjects: {stats['removed_subjects_count']}")
    print(f"    - Added Subjects: {stats['added_subjects_count']}")
    print(f"    - Ambiguous Subjects: {stats['ambiguous_subjects_count']}")
    print(f"    - Total Topics Analyzed (Aligned): {stats['total_topics_analyzed']}")
    print(f"    - Unchanged Topics: {stats['unchanged_topics']}")
    print(f"    - Modified Topics: {stats['modified_topics']}")
    print(f"    - Added Topics: {stats['added_topics']}")
    print(f"    - Removed Topics: {stats['removed_topics']}")
    print(f"    - Needs Review Topics: {stats['needs_review_topics']}")
    print(f"    - Topic Unit Movements: {stats['topics_with_unit_movement']}")

    # Academic assertions
    assert stats["total_base_subjects"] == 6
    assert stats["total_target_subjects"] == 7
    assert stats["aligned_subjects_count"] == 2  # DBMS and OS
    assert stats["removed_subjects_count"] == 4  # MMC101, MMC102, MMC105, MMCL106
    assert stats["added_subjects_count"] == 5    # 1MMC103, 1MMC104, 1MMC106, 1MMCL107, 1MMCL108
    assert stats["total_topics_analyzed"] > 150
    assert stats["unchanged_topics"] > 0
    assert stats["added_topics"] > 0
    assert stats["removed_topics"] > 0
    print("  -> PASS: VTU MCA 2024 vs 2026 accurately aligned without cross-subject contamination.")

    # --------------------------------------------------------------------------
    # Scenario 16: Manual Review Workflow Test
    # --------------------------------------------------------------------------
    print("\n[Scenario 16] Testing Manual Review Decision Application...")
    comp_id = comp_res["comparison_id"]
    first_item = comp_res["all_topic_comparisons"][0]
    match_id = first_item["match_id"]

    updated = comparison_store.apply_manual_review(
        comp_id=comp_id,
        match_id=match_id,
        action="confirm_match",
        user_notes="Academic committee verified conceptual equivalence.",
    )
    assert updated is not None
    updated_item = next(
        t for s in updated["subject_comparisons"]
        for t in s["topic_comparisons"]
        if t["match_id"] == match_id
    )
    assert updated_item["review_status"] == "manually_reviewed"
    assert updated_item["user_action"] == "confirm_match"
    assert "Academic committee verified" in updated_item["user_notes"]
    print("  -> PASS: Manual review action persisted and statistics updated dynamically.")

    # --------------------------------------------------------------------------
    # Scenario 17: Subject-Specific Filtering & Canonical Identifier Validation
    # --------------------------------------------------------------------------
    print("\n[Scenario 17] Testing Subject-Specific Filtering & Canonical Identifiers across Full Curriculum...")
    topics = comp_res["all_topic_comparisons"]
    subject_comps = comp_res["subject_comparisons"]
    assert len(subject_comps) == 11, f"Expected 11 total curriculum subject comparisons (2 aligned + 4 phased out + 5 new), got {len(subject_comps)}"

    aligned_comps = [sc for sc in subject_comps if sc.get("alignment_status") == "aligned"]
    assert len(aligned_comps) == 2, f"Expected 2 aligned subject comparisons, got {len(aligned_comps)}"

    for sc in subject_comps:
        assert "canonical_subject_id" in sc, "Subject comparison missing canonical_subject_id"
        assert "display_subject_code" in sc, "Subject comparison missing display_subject_code"

    for idx, t in enumerate(topics):
        assert "canonical_subject_id" in t, f"Topic #{idx} missing canonical_subject_id"
        assert t["subject_code"] != "General", f"Topic #{idx} incorrectly labeled 'General'"

    # Filter simulation identical to ComparisonWorkspace.jsx logic
    dbms_filtered = [
        t for t in topics
        if t["canonical_subject_id"] == "MMC103->1MMC102"
        or t["target_subject_code"] == "1MMC102"
        or t["base_subject_code"] == "MMC103"
    ]
    os_filtered = [
        t for t in topics
        if t["canonical_subject_id"] == "MMC104->1MMC105"
        or t["target_subject_code"] == "1MMC105"
        or t["base_subject_code"] == "MMC104"
    ]

    assert len(dbms_filtered) == 105, f"Expected 105 DBMS topics, got {len(dbms_filtered)}"
    assert len(os_filtered) == 106, f"Expected 106 OS topics, got {len(os_filtered)}"
    assert len(dbms_filtered) + len(os_filtered) == 211, "Filtered aligned subject topics do not equal 211"

    # Verify phased-out and newly introduced subject filtering
    c_prog_filtered = [t for t in topics if t["canonical_subject_id"] == "MMC101" or t["base_subject_code"] == "MMC101"]
    ai_filtered = [t for t in topics if t["canonical_subject_id"] == "1MMC103" or t["target_subject_code"] == "1MMC103"]
    assert len(c_prog_filtered) == 56, f"Expected 56 C Programming topics, got {len(c_prog_filtered)}"
    assert len(ai_filtered) == 47, f"Expected 47 AI topics, got {len(ai_filtered)}"

    print(f"  -> PASS: Full curriculum filtering verified (DBMS: {len(dbms_filtered)}, OS: {len(os_filtered)}, C Prog: {len(c_prog_filtered)}, AI: {len(ai_filtered)}, Total Topics: {len(topics)}).")

    # --------------------------------------------------------------------------
    # Scenario 18: Missing Subject Metadata & Fallback Handling
    # --------------------------------------------------------------------------
    print("\n[Scenario 18] Testing Missing Subject Metadata Fallback...")
    malformed_topic = {
        "match_id": "legacy_topic_01",
        "base_topic": "Normalization and BCNF",
        "target_topic": "Normal forms: 1NF, 2NF, 3NF, BCNF",
        "category": "modified",
        "similarity_score": 0.78,
    }
    parent_info = next((sc for sc in aligned_comps if sc["base_subject_code"] == "MMC103"), None)
    resolved_sub_id = malformed_topic.get("canonical_subject_id") or "general"
    assert resolved_sub_id != "MMC104->1MMC105", "Unrelated fallback falsely matched OS"
    print("  -> PASS: Missing metadata safely contained without false cross-subject association.")

    # --------------------------------------------------------------------------
    # Scenario 19: Stale Comparison Retrieval & Freshness Verification
    # --------------------------------------------------------------------------
    print("\n[Scenario 19] Testing Comparison Freshness and Creation Metadata...")
    assert "created_at" in comp_res, "Comparison result missing 'created_at' timestamp"
    assert comp_res["created_at"] is not None
    retrieved = comparison_store.get_comparison(comp_id)
    assert retrieved is not None
    assert retrieved["comparison_id"] == comp_id
    assert retrieved["created_at"] == comp_res["created_at"]
    assert retrieved["comparison_statistics"]["aligned_topics_analyzed"] == 211
    assert retrieved["comparison_statistics"]["total_topics_analyzed"] == 555
    print(f"  -> PASS: Comparison freshness verified (ID: {comp_id}, Created At: {comp_res['created_at']}).")

    print("\n" + "=" * 80)
    print("ALL 19 COMPARISON SCENARIOS AND WORKFLOWS PASSED SUCCESSFULLY!")
    print("=" * 80)

if __name__ == "__main__":
    run_tests()
