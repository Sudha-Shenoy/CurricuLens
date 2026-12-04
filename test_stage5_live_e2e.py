"""
CurricuLens Stage 5 Live Integration Script
Executes full real-world pipeline against the live FastAPI backend:
1. Uploads '1st sem mca 2024.pdf' and '1st sem mca 2026.pdf' via POST /api/upload/multiple
2. Structures both documents via POST /api/structure/{doc_id}
3. Executes semantic comparison via POST /api/compare
4. Tests human review decision via POST /api/compare/{comparison_id}/review
5. Validates retrieval via GET /api/compare/{comparison_id}
6. Prints and returns verified metrics
"""

import os
import sys
import json
import mimetypes
import uuid
import urllib.request
import urllib.error
from pathlib import Path

BASE_URL = "http://127.0.0.1:8000"

def encode_multipart_formdata(fields, files):
    boundary = uuid.uuid4().hex
    body = []
    for key, value in fields.items():
        body.append(f"--{boundary}".encode())
        body.append(f'Content-Disposition: form-data; name="{key}"'.encode())
        body.append(b"")
        body.append(str(value).encode())
    for key, (filename, file_bytes) in files:
        body.append(f"--{boundary}".encode())
        body.append(f'Content-Disposition: form-data; name="{key}"; filename="{filename}"'.encode())
        mime_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        body.append(f"Content-Type: {mime_type}".encode())
        body.append(b"")
        body.append(file_bytes)
    body.append(f"--{boundary}--".encode())
    body.append(b"")
    content_type = f"multipart/form-data; boundary={boundary}"
    return content_type, b"\r\n".join(body)

def upload_multiple(file_paths):
    files = []
    for p in file_paths:
        fname = os.path.basename(p)
        with open(p, "rb") as f:
            files.append(("files", (fname, f.read())))
    
    content_type, body = encode_multipart_formdata({}, files)
    req = urllib.request.Request(
        f"{BASE_URL}/api/upload/multiple",
        data=body,
        headers={"Content-Type": content_type},
        method="POST"
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode())

def structure_doc(doc_id):
    url = f"{BASE_URL}/api/structure/{doc_id}"
    req = urllib.request.Request(url, data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))

def compare_syllabuses(base_doc_id, target_doc_id, config=None):
    url = f"{BASE_URL}/api/compare"
    payload = {
        "base_doc_id": base_doc_id,
        "target_doc_id": target_doc_id,
        "model_name": config.get("model_name", "all-MiniLM-L6-v2") if config else "all-MiniLM-L6-v2",
        "unchanged_threshold": config.get("unchanged_threshold", 0.82) if config else 0.82,
        "modified_threshold": config.get("modified_threshold", 0.60) if config else 0.60,
        "review_threshold": config.get("review_threshold", 0.45) if config else 0.45,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))

def submit_review(comparison_id, match_id, action, user_notes=""):
    url = f"{BASE_URL}/api/compare/{comparison_id}/review"
    payload = {
        "match_id": match_id,
        "action": action,
        "user_notes": user_notes,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))

def get_comparison(comparison_id):
    url = f"{BASE_URL}/api/compare/{comparison_id}"
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))

def main():
    print("=" * 80)
    print("CURRICULENS STAGE 5 LIVE INTEGRATION VERIFICATION")
    print("=" * 80)

    p24 = "test_data/1st sem mca 2024.pdf"
    p26 = "test_data/1st sem mca 2026.pdf"

    print("\n1. Uploading both VTU MCA Syllabi to FastAPI backend...")
    up_res = upload_multiple([p24, p26])
    print(f"  Upload response: {up_res.get('total_successful')} successful uploads.")
    assert up_res.get("total_successful") == 2

    docs = up_res["documents"]
    base_doc = next(d for d in docs if "2024" in d["filename"])
    target_doc = next(d for d in docs if "2026" in d["filename"])
    base_id = base_doc["doc_id"]
    target_id = target_doc["doc_id"]
    print(f"  Base doc_id (2024): {base_id}")
    print(f"  Target doc_id (2026): {target_id}")

    print("\n2. Structuring both documents via POST /api/structure/{doc_id}...")
    s_base = structure_doc(base_id)
    print(f"  Base structured: {s_base.get('subjects_identified')} subjects, {s_base.get('units_identified')} units, {s_base.get('topics_identified')} topics.")
    s_target = structure_doc(target_id)
    print(f"  Target structured: {s_target.get('subjects_identified')} subjects, {s_target.get('units_identified')} units, {s_target.get('topics_identified')} topics.")

    print("\n3. Executing Semantic Comparison via POST /api/compare...")
    comp_res = compare_syllabuses(base_id, target_id)
    assert comp_res.get("success") is True
    comp_id = comp_res["comparison_id"]
    stats = comp_res["comparison_statistics"]
    print(f"  Comparison ID: {comp_id}")
    print(f"  Subjects Compared: {stats['total_subjects_compared']}")
    print(f"  Aligned Subjects Count: {stats['aligned_subjects_count']}")
    print(f"  Total Topics Analyzed: {stats['total_topics_analyzed']}")
    print(f"  Unchanged Topics: {stats['unchanged_topics']}")
    print(f"  Modified Topics: {stats['modified_topics']}")
    print(f"  Added Topics: {stats['added_topics']}")
    print(f"  Removed Topics: {stats['removed_topics']}")
    print(f"  Needs Review Topics: {stats['needs_review_topics']}")
    print(f"  Topics with Unit Movement: {stats['topics_with_unit_movement']}")

    print("\n4. Testing Review Endpoint via POST /api/compare/{comp_id}/review...")
    first_topic = comp_res["all_topic_comparisons"][0]
    match_id = first_topic["match_id"]
    rev_res = submit_review(comp_id, match_id, "confirm_match", "Live API verified by MCA committee")
    assert rev_res.get("success") is True
    print(f"  Review successfully applied to match #{match_id}.")

    print("\n5. Testing GET /api/compare/{comp_id} retrieval from disk...")
    get_res = get_comparison(comp_id)
    assert get_res.get("success") is True
    assert get_res["comparison_id"] == comp_id
    print("  Comparison successfully retrieved from persistence.")

    print("\n" + "=" * 80)
    print("LIVE INTEGRATION VERIFIED WITH 100% SUCCESS!")
    print("=" * 80)

if __name__ == "__main__":
    main()
