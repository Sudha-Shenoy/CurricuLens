import json
import mimetypes
import os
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

def api_structure_single(doc_id):
    req = urllib.request.Request(
        f"{BASE_URL}/api/structure/{doc_id}",
        data=b"",
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req) as resp:
        return resp.status, json.loads(resp.read().decode())

def run_e2e_generalization():
    print("=" * 80)
    print("CURRICULENS STAGE 4.1 END-TO-END REST API VERIFICATION SUITE")
    print("=" * 80)

    # 1. Upload Diverse Syllabi Batch
    batch_paths = [
        "test_data/btech_cse_anna_univ_r2021.pdf",
        "test_data/bca_mumbai_univ_cbcs_2024.pdf",
        "test_data/scanned_sample.pdf"
    ]
    status, upload_res = api_upload_multiple(batch_paths)
    assert status == 200 and upload_res.get("success") is True
    docs = upload_res.get("documents", [])
    assert len(docs) == 3
    print("\n[Step 1] Uploaded 3 diverse test documents successfully.")
    
    btech_doc = next(d for d in docs if "btech" in d["filename"])
    bca_doc = next(d for d in docs if "bca" in d["filename"])
    scan_doc = next(d for d in docs if "scanned" in d["filename"])

    # 2. Test B.Tech Structuring
    print("\n[Step 2] Structuring Anna University B.Tech via API...")
    status, btech_struct = api_structure_single(btech_doc["doc_id"])
    assert status == 200 and btech_struct["success"] is True
    assert btech_struct["metadata"]["university"] == "Anna University"
    assert "Computer Science" in btech_struct["metadata"]["programme"]
    assert btech_struct["metadata"]["degree_type"] == "Undergraduate"
    assert btech_struct["metadata"]["regulation_year"] == "2021"
    assert btech_struct["metadata"]["semester"] == 5
    assert len(btech_struct["subjects"]) == 2
    assert [s["subject_code"] for s in btech_struct["subjects"]] == ["CS8501", "CS8591"]
    assert btech_struct["extraction_statistics"]["units_identified"] == 10
    assert btech_struct["extraction_statistics"]["course_outcomes_identified"] == 10
    assert btech_struct["parsing_quality"]["rating"] == "High"
    print("  -> PASS: B.Tech Anna University correctly structured via POST /api/structure/{doc_id}")

    # 3. Test BCA Structuring
    print("\n[Step 3] Structuring Mumbai University BCA via API...")
    status, bca_struct = api_structure_single(bca_doc["doc_id"])
    assert status == 200 and bca_struct["success"] is True
    assert bca_struct["metadata"]["university"] == "University of Mumbai"
    assert "Bachelor of Computer Applications" in bca_struct["metadata"]["programme"]
    assert bca_struct["metadata"]["degree_type"] == "Undergraduate"
    assert bca_struct["metadata"]["regulation_year"] == "2024"
    assert bca_struct["metadata"]["semester"] == 3
    assert len(bca_struct["subjects"]) == 1
    assert bca_struct["subjects"][0]["subject_code"] == "BCA-301"
    assert len(bca_struct["subjects"][0]["units"]) == 4
    assert len(bca_struct["subjects"][0]["course_outcomes"]) == 4
    assert bca_struct["parsing_quality"]["rating"] == "High"
    print("  -> PASS: BCA Mumbai University correctly structured via POST /api/structure/{doc_id}")

    # 4. Test Scanned Sample Structuring
    print("\n[Step 4] Structuring Scanned Image-Only Document via API...")
    status, scan_struct = api_structure_single(scan_doc["doc_id"])
    assert status == 200
    assert scan_struct["success"] is False
    assert scan_struct["parsing_quality"]["ocr_required"] is True
    assert scan_struct["parsing_quality"]["is_scanned_pdf"] is True
    assert len(scan_struct["subjects"]) == 0
    print("  -> PASS: Scanned document gracefully reported with ocr_required=True without fabricating subjects.")

    # 5. Test Batch Structuring Endpoint (POST /api/structure/multiple)
    print("\n[Step 5] Testing Batch Structuring Endpoint (POST /api/structure/multiple)...")
    status, batch_res = api_post_json("/api/structure/multiple", {
        "doc_ids": [btech_doc["doc_id"], bca_doc["doc_id"]]
    })
    assert status == 200 and batch_res.get("success") is True
    assert batch_res.get("total_processed") == 2
    assert batch_res.get("total_successful") == 2
    print("  -> PASS: Batch structuring processed multiple diverse syllabi independently.")

    print("\n" + "=" * 80)
    print("ALL STAGE 4.1 END-TO-END REST API TESTS PASSED!")
    print("=" * 80)

if __name__ == "__main__":
    run_e2e_generalization()
