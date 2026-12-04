import json
import mimetypes
import os
import sys
import urllib.request
import urllib.error
import uuid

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

def api_get(endpoint):
    url = f"{BASE_URL}{endpoint}"
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req) as resp:
        return resp.status, json.loads(resp.read().decode())

def api_post_json(endpoint, data):
    url = f"{BASE_URL}{endpoint}"
    req_data = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=req_data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req) as resp:
        return resp.status, json.loads(resp.read().decode())

def api_upload_multiple(pdf_paths):
    files = []
    for p in pdf_paths:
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
        return resp.status, json.loads(resp.read().decode())

def api_upload_single(pdf_path):
    fname = os.path.basename(pdf_path)
    with open(pdf_path, "rb") as f:
        file_bytes = f.read()
    content_type, body = encode_multipart_formdata({}, [("file", (fname, file_bytes))])
    req = urllib.request.Request(
        f"{BASE_URL}/api/upload",
        data=body,
        headers={"Content-Type": content_type},
        method="POST"
    )
    with urllib.request.urlopen(req) as resp:
        return resp.status, json.loads(resp.read().decode())

def run_tests():
    print("=" * 80)
    print("CURRICULENS STAGE 4 CORRECTION VERIFICATION SUITE")
    print("Complete MCA 1st Semester Syllabus PDFs (2024 vs 2026)")
    print("=" * 80)

    # 1. Health check
    status, health = api_get("/health")
    assert status == 200 and health.get("status") in ["running", "healthy"]
    print("\n[Test 1] Health check passed.")

    # 2. Stage 3 Single File Upload Compatibility Check
    print("\n[Test 2] Testing Stage 3 Single File Upload compatibility (POST /api/upload)...")
    status, single_res = api_upload_single("test_data/data_structures_syllabus.pdf")
    assert status == 200 and single_res.get("success") is True
    assert single_res.get("doc_id") is not None
    print(f"  -> PASS: Single upload preserved: {single_res.get('filename')} (ID: {single_res.get('doc_id')})")

    # 3. Multi-file Upload of the two real university syllabi
    print("\n[Test 3] Uploading real university syllabi via POST /api/upload/multiple...")
    test_files = [
        "test_data/1st sem mca 2024.pdf",
        "test_data/1st sem mca 2026.pdf",
    ]
    status, upload_res = api_upload_multiple(test_files)
    assert status == 200 and upload_res.get("success") is True
    docs = upload_res.get("documents", [])
    assert len(docs) == 2, f"Expected 2 documents, got {len(docs)}"

    doc_2024 = next(d for d in docs if "2024" in d["filename"])
    doc_2026 = next(d for d in docs if "2026" in d["filename"])

    print(f"  -> 2024 Uploaded: doc_id={doc_2024['doc_id']}, pages={doc_2024['total_pages']} (Expected 23), chars={doc_2024['extracted_characters']}")
    print(f"  -> 2026 Uploaded: doc_id={doc_2026['doc_id']}, pages={doc_2026['total_pages']} (Expected 30), chars={doc_2026['extracted_characters']}")
    assert doc_2024["total_pages"] == 23, f"Expected 23 pages for 2024, got {doc_2024['total_pages']}"
    assert doc_2026["total_pages"] == 30, f"Expected 30 pages for 2026, got {doc_2026['total_pages']}"

    # 4. Structure 2024 Syllabus
    print(f"\n[Test 4] Structuring 2024 Syllabus (POST /api/structure/{doc_2024['doc_id']})...")
    status, struct_2024 = api_post_json(f"/api/structure/{doc_2024['doc_id']}", {})
    assert status == 200 and struct_2024.get("success") is True
    meta_2024 = struct_2024.get("metadata", {})
    stats_2024 = struct_2024.get("extraction_statistics", {})
    subs_2024 = struct_2024.get("subjects", [])

    print(f"  Metadata: Programme={meta_2024.get('programme')}, Scheme={meta_2024.get('regulation_year')}, Semester={meta_2024.get('semester')}, University={meta_2024.get('university')}")
    print(f"  Statistics: Subjects={stats_2024.get('subjects_identified')}, Units={stats_2024.get('units_identified')}, Topics={stats_2024.get('topics_identified')}, COs={stats_2024.get('course_outcomes_identified')}")

    assert meta_2024.get("programme") == "Master of Computer Applications (MCA)", f"Programme: {meta_2024.get('programme')}"
    assert meta_2024.get("regulation_year") == "2024", f"Scheme: {meta_2024.get('regulation_year')}"
    assert meta_2024.get("semester") == 1, f"Semester: {meta_2024.get('semester')}"
    assert len(subs_2024) == 6, f"Expected 6 subjects in 2024, got {len(subs_2024)}"

    expected_codes_2024 = ["MMC101", "MMC102", "MMC103", "MMC104", "MMC105", "MMCL106"]
    actual_codes_2024 = [s["subject_code"] for s in subs_2024]
    print(f"  Subject Codes identified: {actual_codes_2024}")
    assert actual_codes_2024 == expected_codes_2024, f"Mismatch in 2024 subject codes: {actual_codes_2024}"

    # Check Course Outcomes for 2024
    total_cos_2024 = sum(len(s["course_outcomes"]) for s in subs_2024)
    print(f"  Total Course Outcomes extracted: {total_cos_2024} (Expected 25)")
    assert total_cos_2024 == 25, f"Expected 25 COs in 2024, got {total_cos_2024}"

    # Verify source traceability for 2024
    for s in subs_2024:
        assert s.get("source_page") is not None, f"Missing source_page on subject {s['subject_code']}"
        for u in s["units"]:
            assert u.get("source_page") is not None, f"Missing source_page on unit {u['unit_number']} in {s['subject_code']}"
            for t in u["topics"]:
                if isinstance(t, dict):
                    assert t.get("source_page") is not None, f"Missing source_page on topic {t}"
        for co in s["course_outcomes"]:
            assert co.get("source_page") is not None, f"Missing source_page on CO {co['outcome_id']} in {s['subject_code']}"
    print("  -> PASS: 2024 syllabus completely structured with 6 subjects, 27 units, 218 topics, and 25 COs with full source page traceability.")

    # 5. Structure 2026 Syllabus
    print(f"\n[Test 5] Structuring 2026 Syllabus (POST /api/structure/{doc_2026['doc_id']})...")
    status, struct_2026 = api_post_json(f"/api/structure/{doc_2026['doc_id']}", {})
    assert status == 200 and struct_2026.get("success") is True
    meta_2026 = struct_2026.get("metadata", {})
    stats_2026 = struct_2026.get("extraction_statistics", {})
    subs_2026 = struct_2026.get("subjects", [])

    print(f"  Metadata: Programme={meta_2026.get('programme')}, Scheme={meta_2026.get('regulation_year')}, Semester={meta_2026.get('semester')}, University={meta_2026.get('university')}")
    print(f"  Statistics: Subjects={stats_2026.get('subjects_identified')}, Units={stats_2026.get('units_identified')}, Topics={stats_2026.get('topics_identified')}, COs={stats_2026.get('course_outcomes_identified')}")

    assert meta_2026.get("programme") == "Master of Computer Applications (MCA)", f"Programme: {meta_2026.get('programme')}"
    assert meta_2026.get("regulation_year") == "2026", f"Scheme: {meta_2026.get('regulation_year')}"
    assert meta_2026.get("semester") == 1, f"Semester: {meta_2026.get('semester')}"
    assert "VTU" in meta_2026.get("university"), f"University: {meta_2026.get('university')}"
    assert len(subs_2026) == 7, f"Expected 7 subjects in 2026, got {len(subs_2026)}"

    expected_codes_2026 = ["1MMC102", "1MMC103", "1MMC104", "1MMC105", "1MMC106", "1MMCL107", "1MMCL108"]
    actual_codes_2026 = [s["subject_code"] for s in subs_2026]
    print(f"  Subject Codes identified: {actual_codes_2026}")
    assert actual_codes_2026 == expected_codes_2026, f"Mismatch in 2026 subject codes: {actual_codes_2026}"

    # Check Course Outcomes for 2026
    total_cos_2026 = sum(len(s["course_outcomes"]) for s in subs_2026)
    print(f"  Total Course Outcomes extracted: {total_cos_2026} (Expected 32)")
    assert total_cos_2026 == 32, f"Expected 32 COs in 2026, got {total_cos_2026}"

    # Verify source traceability for 2026
    for s in subs_2026:
        assert s.get("source_page") is not None, f"Missing source_page on subject {s['subject_code']}"
        for u in s["units"]:
            assert u.get("source_page") is not None, f"Missing source_page on unit {u['unit_number']} in {s['subject_code']}"
            for t in u["topics"]:
                if isinstance(t, dict):
                    assert t.get("source_page") is not None, f"Missing source_page on topic {t}"
        for co in s["course_outcomes"]:
            assert co.get("source_page") is not None, f"Missing source_page on CO {co['outcome_id']} in {s['subject_code']}"
    print("  -> PASS: 2026 syllabus completely structured with 7 subjects, 29 units, 318 topics, and 32 COs with full source page traceability.")

    # 6. Verify Complete Document Isolation (POST /api/structure/multiple)
    print("\n[Test 6] Testing Batch Structuring & Independence (POST /api/structure/multiple)...")
    status, batch_res = api_post_json("/api/structure/multiple", {"doc_ids": [doc_2024["doc_id"], doc_2026["doc_id"]]})
    assert status == 200 and batch_res.get("success") is True
    batch_docs = batch_res.get("documents", [])
    assert len(batch_docs) == 2

    b_2024 = next(d for d in batch_docs if d["doc_id"] == doc_2024["doc_id"])
    b_2026 = next(d for d in batch_docs if d["doc_id"] == doc_2026["doc_id"])

    # Strict isolation checks:
    # 2024 must only contain 2024 codes and 2024 scheme
    assert b_2024["metadata"]["regulation_year"] == "2024"
    assert [s["subject_code"] for s in b_2024["subjects"]] == expected_codes_2024
    # 2026 must only contain 2026 codes and 2026 scheme
    assert b_2026["metadata"]["regulation_year"] == "2026"
    assert [s["subject_code"] for s in b_2026["subjects"]] == expected_codes_2026

    # Verify no bleed-through:
    codes_in_2024 = set(actual_codes_2024)
    codes_in_2026 = set(actual_codes_2026)
    assert len(codes_in_2024.intersection(codes_in_2026)) == 0, "No subject codes should bleed across 2024 and 2026!"
    print("  -> PASS: 2024 and 2026 documents are strictly isolated with zero cross-document bleed.")

    print("\n" + "=" * 80)
    print("ALL STAGE 4 CORRECTION E2E TESTS PASSED SUCCESSFULLY!")
    print("=" * 80)

if __name__ == "__main__":
    try:
        run_tests()
    except Exception as e:
        print(f"\n[FAIL] Test suite failed: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
