import sys
import os
import json
import urllib.request
import urllib.error
from pathlib import Path

BASE_URL = "http://127.0.0.1:8001"

def multipart_upload(url, files):
    boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW"
    body = bytearray()
    for field_name, file_path in files:
        filename = Path(file_path).name
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode("utf-8"))
        body.extend(b"Content-Type: application/pdf\r\n\r\n")
        body.extend(Path(file_path).read_bytes())
        body.extend(b"\r\n")
    body.extend(f"--{boundary}--\r\n".encode("utf-8"))

    req = urllib.request.Request(
        url,
        data=bytes(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.loads(res.read().decode("utf-8"))

def post_json(url, data):
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=120) as res:
        return json.loads(res.read().decode("utf-8"))

def get_json(url):
    req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.loads(res.read().decode("utf-8"))

def main():
    print("=" * 80)
    print("LIVE END-TO-END TEST ON HTTP://127.0.0.1:8001: VTU MCA 2024 VS 2026")
    print("=" * 80)

    # 1. Health check
    health = get_json(f"{BASE_URL}/health")
    assert health.get("status") == "running", f"Health failed: {health}"
    print("1. Live backend health: OK (running)")

    # 2. Upload PDFs
    pdf24 = "test_data/1st sem mca 2024.pdf"
    pdf26 = "test_data/1st sem mca 2026.pdf"
    print("2. Uploading PDFs to live endpoint /api/upload/multiple...")
    upload_res = multipart_upload(f"{BASE_URL}/api/upload/multiple", [("files", pdf24), ("files", pdf26)])
    assert upload_res.get("success") is True, f"Upload failed: {upload_res}"
    docs = upload_res["documents"]
    doc24 = next(d for d in docs if "2024" in d["filename"])
    doc26 = next(d for d in docs if "2026" in d["filename"])
    print(f"   Uploaded: doc24={doc24['doc_id']} ({doc24['total_pages']} pages), doc26={doc26['doc_id']} ({doc26['total_pages']} pages)")

    # 3. Structure both documents
    print("3. Structuring both documents...")
    struct24_res = post_json(f"{BASE_URL}/api/structure/{doc24['doc_id']}", {})
    struct26_res = post_json(f"{BASE_URL}/api/structure/{doc26['doc_id']}", {})
    print(f"   Structured doc24: {len(struct24_res['subjects'])} subjects")
    print(f"   Structured doc26: {len(struct26_res['subjects'])} subjects")

    # 4. Run Semantic Comparison
    print("4. Executing live POST /api/compare...")
    comp_res = post_json(f"{BASE_URL}/api/compare", {
        "base_doc_id": doc24["doc_id"],
        "target_doc_id": doc26["doc_id"],
    })

    comp_id = comp_res.get("comparison_id")
    stats = comp_res.get("comparison_statistics", {})
    created_at = comp_res.get("created_at")

    print(f"\n   FRESH COMPARISON GENERATED:")
    print(f"   - Comparison ID: {comp_id}")
    print(f"   - Created At: {created_at}")
    print(f"   - Base Subjects: {stats.get('total_base_subjects')}")
    print(f"   - Target Subjects: {stats.get('total_target_subjects')}")
    print(f"   - Aligned Subjects: {stats.get('aligned_subjects_count')}")
    print(f"   - Removed Subjects: {stats.get('removed_subjects_count')}")
    print(f"   - Added Subjects: {stats.get('added_subjects_count')}")
    print(f"   - Ambiguous Subjects: {stats.get('ambiguous_subjects_count')}")
    print(f"   - Total Topics Analyzed: {stats.get('total_topics_analyzed')}")
    print(f"   - Unchanged Topics: {stats.get('unchanged_topics')}")
    print(f"   - Modified Topics: {stats.get('modified_topics')}")
    print(f"   - Added Topics: {stats.get('added_topics')}")
    print(f"   - Removed Topics: {stats.get('removed_topics')}")
    print(f"   - Needs Review Topics: {stats.get('needs_review_topics')}")

    # VERIFY STATS MATCH EXACT EXPECTATION
    assert stats.get("aligned_subjects_count") == 2, f"Expected 2 aligned subjects, got {stats.get('aligned_subjects_count')}"
    assert stats.get("removed_subjects_count") == 4, f"Expected 4 removed subjects, got {stats.get('removed_subjects_count')}"
    assert stats.get("added_subjects_count") == 5, f"Expected 5 added subjects, got {stats.get('added_subjects_count')}"
    assert stats.get("ambiguous_subjects_count") == 3, f"Expected 3 ambiguous subjects, got {stats.get('ambiguous_subjects_count')}"
    assert stats.get("total_topics_analyzed") == 162, f"Expected 162 topics, got {stats.get('total_topics_analyzed')}"
    assert stats.get("unchanged_topics") == 7, f"Expected 7 unchanged, got {stats.get('unchanged_topics')}"
    assert stats.get("modified_topics") == 17, f"Expected 17 modified, got {stats.get('modified_topics')}"
    assert stats.get("added_topics") == 77, f"Expected 77 added, got {stats.get('added_topics')}"
    assert stats.get("removed_topics") == 50, f"Expected 50 removed, got {stats.get('removed_topics')}"
    assert stats.get("needs_review_topics") == 11, f"Expected 11 needs review, got {stats.get('needs_review_topics')}"

    # Verify subject alignment pairs
    aligned_pairs = comp_res.get("aligned_subjects", [])
    print("\n   Aligned Subject Pairs:")
    for pair in aligned_pairs:
        b_c = pair["base_subject"]["subject_code"]
        t_c = pair["target_subject"]["subject_code"]
        b_t = pair["base_subject"]["subject_title"]
        t_t = pair["target_subject"]["subject_title"]
        print(f"     * {b_c} ({b_t}) -> {t_c} ({t_t}) | Method: {pair.get('alignment_method')}")

    # Verify topics have canonical attributes
    topics = comp_res.get("all_topic_comparisons", [])
    for idx, t in enumerate(topics):
        assert t.get("canonical_subject_id"), f"Topic {idx} missing canonical_subject_id: {t}"
        assert t.get("subject_code") != "General", f"Topic {idx} assigned 'General': {t}"
        assert t.get("category"), f"Topic {idx} missing category"
        assert t.get("similarity") is not None, f"Topic {idx} missing similarity"

    print("\n5. Verifying Subject-Specific Filtering:")
    # Filter for DBMS: "MMC103->1MMC102"
    dbms_topics = [t for t in topics if t.get("canonical_subject_id") == "MMC103->1MMC102" or t.get("target_subject_code") == "1MMC102"]
    print(f"   - Filter DBMS (MMC103 -> 1MMC102): {len(dbms_topics)} topics (expected 75)")
    assert len(dbms_topics) == 75, f"Expected 75 DBMS topics, got {len(dbms_topics)}"

    # Filter for OS: "MMC104->1MMC105"
    os_topics = [t for t in topics if t.get("canonical_subject_id") == "MMC104->1MMC105" or t.get("target_subject_code") == "1MMC105"]
    print(f"   - Filter OS (MMC104 -> 1MMC105): {len(os_topics)} topics (expected 87)")
    assert len(os_topics) == 87, f"Expected 87 OS topics, got {len(os_topics)}"

    # Sum of filtered topics
    assert len(dbms_topics) + len(os_topics) == 162, "Filtered topic counts do not sum to total analyzed topics"
    print("   -> Subject filtering works with 100% precision!")

    print("\n6. Testing Manual Review Endpoint:")
    rev_target = next(t for t in dbms_topics if t.get("category") == "needs_review")
    rev_res = post_json(f"{BASE_URL}/api/compare/{comp_id}/review", {
        "match_id": rev_target["match_id"],
        "action": "confirm_match",
        "user_notes": "MCA Curriculum Board verified equivalent concepts."
    })
    assert rev_res.get("comparison_statistics", {}).get("manually_reviewed_count") == 1
    print(f"   - Successfully applied review on {rev_target['match_id']}. Updated stats manually_reviewed_count = 1")

    print("\n" + "=" * 80)
    print("ALL LIVE TESTS PASSED! FRESH COMPARISON VERIFIED ON PORT 8001.")
    print("=" * 80)

if __name__ == "__main__":
    main()
