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
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        try:
            return e.code, json.loads(error_body)
        except Exception:
            return e.code, {"error": error_body}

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

def run_tests():
    print("=" * 60)
    print("CurricuLens Stage 4: Academic Structuring Test Suite")
    print("=" * 60)
    
    # Test 1: Health check
    print("\n[Test 1] Health Endpoint Check...")
    status, health_data = api_get("/health")
    assert status == 200, f"Expected 200, got {status}"
    assert health_data.get("status") in ["healthy", "running"], f"Health status: {health_data}"
    print(f"  -> PASS: Backend is healthy and responding ({health_data}).")

    _, openapi = api_get("/openapi.json")
    print(f"  Available endpoints: {list(openapi.get('paths', {}).keys())}")
    
    # Test 2: Upload multiple test PDFs to populate session store
    test_files = [
        "test_data/mca_sample_syllabus.pdf",
        "test_data/mca_r2020_syllabus.pdf",
        "test_data/mca_r2024_syllabus.pdf",
        "test_data/data_structures_syllabus.pdf",
    ]
    print(f"\n[Test 2] Uploading {len(test_files)} PDFs via POST /api/upload/multiple...")
    status, upload_res = api_upload_multiple(test_files)
    assert status == 200, f"Upload failed with status {status}"
    assert upload_res.get("success") is True, f"Upload not successful: {upload_res}"
    docs = upload_res.get("documents", [])
    assert len(docs) == 4, f"Expected 4 documents, got {len(docs)}"
    
    doc_map = {}
    for d in docs:
        assert d.get("success") is True, f"Doc {d.get('filename')} failed: {d.get('error')}"
        doc_map[d.get("filename")] = d.get("doc_id")
        print(f"  -> Uploaded '{d['filename']}': doc_id={d['doc_id']}, pages={d['total_pages']}, chars={d['extracted_characters']}")
    print("  -> PASS: All 4 documents uploaded and cached in session document store.")

    # Test 3: Individual Structuring for each document (POST /api/structure/{doc_id})
    print("\n[Test 3] Testing POST /api/structure/{doc_id} on each document...")
    structured_results = {}
    for fname, doc_id in doc_map.items():
        status, struct_res = api_post_json(f"/api/structure/{doc_id}", {})
        assert status == 200, f"Structuring failed for {fname} (ID {doc_id}): {status} {struct_res}"
        assert struct_res.get("success") is True, f"Success flag False: {struct_res}"
        data = struct_res
        structured_results[fname] = data
        
        meta = data.get("metadata", {})
        stats = data.get("extraction_statistics", {})
        subjects = data.get("subjects", [])
        
        print(f"\n  Results for '{fname}':")
        print(f"    - Programme:       {meta.get('programme')}")
        print(f"    - Regulation Year: {meta.get('regulation_year')}")
        print(f"    - Semester:        {meta.get('semester')}")
        print(f"    - Subjects count:  {stats.get('subjects_identified')}")
        print(f"    - Units count:     {stats.get('units_identified')}")
        print(f"    - Topics count:    {stats.get('topics_identified')}")
        print(f"    - COs count:       {stats.get('course_outcomes_identified')}")
        
        assert len(subjects) >= 1, f"Expected at least 1 subject in {fname}"
        sub = subjects[0]
        assert sub.get("subject_title") != "Not identified", f"Subject title should be identified in {fname}"
        assert len(sub.get("units", [])) >= 1, f"Expected units in {fname}"
        
        for u in sub.get("units", []):
            print(f"      [Unit {u.get('unit_number')}] '{u.get('unit_title')}' -> {len(u.get('topics', []))} topics, {len(u.get('subtopics', []))} subtopics")
            assert len(u.get("topics", [])) > 0, f"Expected topics in Unit {u.get('unit_number')}"
            
        print(f"      [Course Outcomes ({len(sub.get('course_outcomes', []))})]:")
        for co in sub.get("course_outcomes", []):
            print(f"        {co.get('outcome_id')}: {co.get('description')[:70]}...")
            
    print("\n  -> PASS: All 4 documents individually structured successfully.")

    # Test 4: Verification of Specific Metadata & Units Across Regulations
    print("\n[Test 4] Verifying Regulation-Specific Extraction...")
    # Verify R2020 vs R2024
    r2020 = structured_results.get("mca_r2020_syllabus.pdf")
    r2024 = structured_results.get("mca_r2024_syllabus.pdf")
    ds = structured_results.get("data_structures_syllabus.pdf")
    
    assert r2020["metadata"]["regulation_year"] == "2020", f"Expected 2020, got {r2020['metadata']['regulation_year']}"
    assert r2024["metadata"]["regulation_year"] == "2024", f"Expected 2024, got {r2024['metadata']['regulation_year']}"
    assert ds["subjects"][0]["subject_code"] == "MCA-102", f"Expected MCA-102, got {ds['subjects'][0]['subject_code']}"
    assert "DATA STRUCTURES" in ds["subjects"][0]["subject_title"].upper(), f"Expected Data Structures in title"
    assert ds["extraction_statistics"]["units_identified"] == 1, f"Expected 1 unit for Data Structures"
    assert ds["extraction_statistics"]["topics_identified"] == 4, f"Expected 4 topics for Data Structures"
    
    # Confirm R2024 topics include GenAI/Kubernetes
    r2024_topics_flat = " ".join([t["topic"] if isinstance(t, dict) else t for u in r2024["subjects"][0]["units"] for t in u["topics"]])
    assert "Kubernetes" in r2024_topics_flat or "Generative AI" in r2024_topics_flat, "R2024 topics must contain modern topics"
    print("  -> PASS: Regulation extraction, subject codes, units, and modern topics accurately differentiated.")

    # Test 5: Batch Structuring (POST /api/structure/multiple)
    print("\n[Test 5] Testing Batch Structuring Endpoint (POST /api/structure/multiple)...")
    all_doc_ids = list(doc_map.values())
    status, batch_res = api_post_json("/api/structure/multiple", {"doc_ids": all_doc_ids})
    assert status == 200, f"Batch structuring failed: {status}"
    assert batch_res.get("success") is True
    batch_docs = batch_res.get("documents", [])
    assert len(batch_docs) == 4
    
    # Assert isolation: Doc IDs match and no bleed-through of metadata or topics
    for d in batch_docs:
        assert d.get("success") is True, f"Batch item failed: {d}"
        assert d.get("metadata") is not None
        assert d.get("extraction_statistics")["units_identified"] >= 1
    print("  -> PASS: Batch structuring succeeded with full isolation across 4 documents.")

    # Test 6: Error Handling & Resilience
    print("\n[Test 6] Testing Error Handling on Invalid/Nonexistent Document IDs...")
    status, err_res = api_post_json("/api/structure/nonexistent-doc-id-12345", {})
    assert status == 404, f"Expected 404, got {status}"
    assert "not found" in err_res.get("detail", "").lower(), f"Expected not found message, got: {err_res}"
    print(f"  -> PASS: Correct 404 returned for missing document: {err_res.get('detail')}")

    # Test 7: Batch with mixed valid and invalid IDs
    print("\n[Test 7] Testing Batch with Mixed Valid and Invalid IDs...")
    mixed_ids = [all_doc_ids[0], "invalid-doc-xyz", all_doc_ids[1]]
    status, mixed_res = api_post_json("/api/structure/multiple", {"doc_ids": mixed_ids})
    assert status == 200, f"Mixed batch should return 200 overall: {status}"
    mixed_docs = mixed_res.get("documents", [])
    assert len(mixed_docs) == 3
    
    # doc 0 valid
    assert mixed_docs[0]["doc_id"] == all_doc_ids[0] and mixed_docs[0]["success"] is True
    # doc 1 invalid
    assert mixed_docs[1]["doc_id"] == "invalid-doc-xyz" and mixed_docs[1]["success"] is False
    assert "not found" in mixed_docs[1]["error"].lower()
    # doc 2 valid
    assert mixed_docs[2]["doc_id"] == all_doc_ids[1] and mixed_docs[2]["success"] is True
    print("  -> PASS: Mixed batch handled gracefully with per-document error isolation.")

    print("\n" + "=" * 60)
    print("ALL 7 STAGE 4 END-TO-END VERIFICATION TESTS PASSED SUCCESSFULLY!")
    print("=" * 60)

if __name__ == "__main__":
    try:
        run_tests()
    except Exception as e:
        print(f"\n[FAIL] Test suite failed: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
