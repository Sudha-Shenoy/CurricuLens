import os
import json
import pymupdf  # PyMuPDF
import urllib.request
import urllib.error

os.makedirs('test_data', exist_ok=True)

# 1. Create distinct realistic test PDFs with different page counts
# Document 1: MCA R2020 Syllabus (2 Pages)
doc1 = pymupdf.open()
p1 = doc1.new_page()
p1.insert_text((50, 70), "MCA R2020 CURRICULUM - CLOUD COMPUTING (LEGACY)\nCourse Code: MCA-301-R2020\nUnits: 5 Units\nFocus: Traditional Virtualization, Xen, KVM, Monolithic Cloud", fontsize=11)
p2 = doc1.new_page()
p2.insert_text((50, 70), "MCA R2020 UNIT 5: CLOUD DEPLOYMENT MODELS\nPrivate Cloud, Public Cloud, Hybrid Cloud deployment strategies.\nEvaluation: 70% Theory, 30% Lab.", fontsize=11)
doc1.save('test_data/mca_r2020_syllabus.pdf')
doc1.close()

# Document 2: MCA R2024 Syllabus (4 Pages)
doc2 = pymupdf.open()
for i in range(1, 5):
    p = doc2.new_page()
    p.insert_text((50, 70), f"MCA R2024 CURRICULUM - CLOUD NATIVE & AI ENGINEERING (REVISED)\nRegulation: 2024 Revised\nModule {i}: Advanced Kubernetes, Istio Service Mesh, GenAI Orchestration, MLOps.\nPage Number: {i} of 4.", fontsize=11)
doc2.save('test_data/mca_r2024_syllabus.pdf')
doc2.close()

# Document 3: MCA Data Structures (1 Page)
doc3 = pymupdf.open()
p = doc3.new_page()
p.insert_text((50, 70), "MCA-102: ADVANCED DATA STRUCTURES & ALGORITHMS\nPage Count: 1 Page\nTopics: B-Trees, Red-Black Trees, Graph Neural Networks, Disjoint Set Union.", fontsize=11)
doc3.save('test_data/data_structures_syllabus.pdf')
doc3.close()

# Document 4: Invalid File (.txt)
with open('test_data/invalid_sample.txt', 'w') as f:
    f.write('This is not a PDF file.')

# Document 5: Corrupted PDF
with open('test_data/corrupted_sample.pdf', 'wb') as f:
    f.write(b'%PDF-1.4\nGARBAGE_BYTES_NO_HEADER_OR_TRAILER')

print("Generated test files in test_data/:")
print("- mca_r2020_syllabus.pdf (2 pages)")
print("- mca_r2024_syllabus.pdf (4 pages)")
print("- data_structures_syllabus.pdf (1 page)")
print("- invalid_sample.txt (invalid text file)")
print("- corrupted_sample.pdf (corrupted PDF)")


def post_multipart(url, filepaths):
    boundary = '----WebKitFormBoundaryMultiTest98765'
    body = bytearray()

    for fp in filepaths:
        fname = os.path.basename(fp)
        with open(fp, 'rb') as f:
            content = f.read()

        mime = 'application/pdf' if fname.endswith('.pdf') else 'text/plain'
        header = (
            f'--{boundary}\r\n'
            f'Content-Disposition: form-data; name="files"; filename="{fname}"\r\n'
            f'Content-Type: {mime}\r\n\r\n'
        ).encode('utf-8')
        body.extend(header)
        body.extend(content)
        body.extend(b'\r\n')

    body.extend(f'--{boundary}--\r\n'.encode('utf-8'))

    req = urllib.request.Request(url, data=bytes(body), method='POST')
    req.add_header('Content-Type', f'multipart/form-data; boundary={boundary}')
    req.add_header('Origin', 'http://localhost:5174')

    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


BASE_URL = 'http://127.0.0.1:8000'
UPLOAD_MULTIPLE_URL = f'{BASE_URL}/api/upload/multiple'
UPLOAD_SINGLE_URL = f'{BASE_URL}/api/upload'

print('\n========================================================')
print('STAGE 3 ENHANCEMENT: EXECUTING MULTI-PDF TEST SUITE')
print('========================================================')

# Test 0: Verify Preservation of Existing Single-PDF Endpoint
print('\n[Test 0]: Preservation of Single-PDF POST /api/upload')
boundary_single = '----SingleTestBoundary123'
with open('test_data/mca_r2020_syllabus.pdf', 'rb') as f:
    single_bytes = f.read()
single_body = (
    f'--{boundary_single}\r\n'
    f'Content-Disposition: form-data; name="file"; filename="mca_r2020_syllabus.pdf"\r\n'
    f'Content-Type: application/pdf\r\n\r\n'
).encode('utf-8') + single_bytes + f'\r\n--{boundary_single}--\r\n'.encode('utf-8')

req_s = urllib.request.Request(UPLOAD_SINGLE_URL, data=single_body, method='POST')
req_s.add_header('Content-Type', f'multipart/form-data; boundary={boundary_single}')
req_s.add_header('Origin', 'http://localhost:5174')
with urllib.request.urlopen(req_s) as resp_s:
    res_s = json.loads(resp_s.read().decode())
    print(f'Single Endpoint Status: {resp_s.status}, Success: {res_s["success"]}, Doc ID: {res_s.get("doc_id")}')
    assert resp_s.status == 200
    assert res_s['total_pages'] == 2
    assert 'doc_id' in res_s

# Test 1: Upload One PDF on Multiple Endpoint
print('\n[Test 1]: Upload 1 PDF on /api/upload/multiple')
st1, r1 = post_multipart(UPLOAD_MULTIPLE_URL, ['test_data/mca_r2020_syllabus.pdf'])
print(f'Status: {st1}, Total Uploaded: {r1["total_uploaded"]}, Successful: {r1["total_successful"]}')
assert st1 == 200
assert r1['total_uploaded'] == 1
assert r1['total_successful'] == 1
doc1_res = r1['documents'][0]
assert doc1_res['filename'] == 'mca_r2020_syllabus.pdf'
assert doc1_res['total_pages'] == 2
assert 'R2020 CURRICULUM' in doc1_res['full_text']
print(f'-> Document ID: {doc1_res["doc_id"]} | Correct text matched!')

# Test 2: Upload Two PDFs Together
print('\n[Test 2]: Upload 2 PDFs Together (R2020 vs R2024)')
st2, r2 = post_multipart(UPLOAD_MULTIPLE_URL, [
    'test_data/mca_r2020_syllabus.pdf',
    'test_data/mca_r2024_syllabus.pdf',
])
print(f'Status: {st2}, Total Uploaded: {r2["total_uploaded"]}, Successful: {r2["total_successful"]}')
assert st2 == 200
assert r2['total_uploaded'] == 2
assert r2['total_successful'] == 2
doc_a = r2['documents'][0]
doc_b = r2['documents'][1]
assert doc_a['doc_id'] != doc_b['doc_id'], 'Document IDs must be unique'
print(f'-> Doc A: {doc_a["filename"]} (ID: {doc_a["doc_id"]}, {doc_a["total_pages"]} pages)')
print(f'-> Doc B: {doc_b["filename"]} (ID: {doc_b["doc_id"]}, {doc_b["total_pages"]} pages)')

# Test 3 & 4: Upload Three PDFs with Different Page Counts (2 pages, 4 pages, 1 page)
print('\n[Test 3 & 4]: Upload 3 PDFs with Different Page Counts')
st3, r3 = post_multipart(UPLOAD_MULTIPLE_URL, [
    'test_data/mca_r2020_syllabus.pdf',       # 2 pages
    'test_data/mca_r2024_syllabus.pdf',       # 4 pages
    'test_data/data_structures_syllabus.pdf', # 1 page
])
print(f'Status: {st3}, Uploaded: {r3["total_uploaded"]}, Successful: {r3["total_successful"]}')
assert st3 == 200
assert r3['total_uploaded'] == 3
assert r3['total_successful'] == 3
page_counts = [d['total_pages'] for d in r3['documents']]
print(f'-> Verified Page Counts across documents: {page_counts}')
assert page_counts == [2, 4, 1]

# Test 5: Upload Mixture of Valid and Invalid PDFs
print('\n[Test 5]: Upload Mixture of Valid and Invalid PDFs (Partial Success Handling)')
st5, r5 = post_multipart(UPLOAD_MULTIPLE_URL, [
    'test_data/mca_r2024_syllabus.pdf', # Valid PDF (4 pages)
    'test_data/invalid_sample.txt',     # Invalid (.txt)
    'test_data/corrupted_sample.pdf',   # Corrupted PDF
])
print(f'Status: {st5}, Uploaded: {r5["total_uploaded"]}, Successful: {r5["total_successful"]}, Failed: {r5["total_failed"]}')
assert st5 == 200
assert r5['total_successful'] == 1
assert r5['total_failed'] == 2
# Validate individual document error isolation
docs5 = r5['documents']
assert docs5[0]['success'] is True
assert docs5[0]['filename'] == 'mca_r2024_syllabus.pdf'
assert docs5[1]['success'] is False
assert 'Invalid file format' in docs5[1]['error']
assert docs5[2]['success'] is False
assert 'Failed to parse' in docs5[2]['error'] or 'Corrupted' in docs5[2]['error'] or 'structure' in docs5[2]['error']
print('-> Error isolation verified: Valid document extracted successfully while invalid & corrupted files failed gracefully with specific reasons.')

# Test 8: Confirm Text Belongs to Correct Document
print('\n[Test 8]: Text-to-Document Association Verification')
assert 'MCA R2020' in doc_a['full_text'] and 'MCA R2024' not in doc_a['full_text']
assert 'MCA R2024' in doc_b['full_text'] and 'MCA R2020' not in doc_b['full_text']
print('-> Confirmed: Each document’s text strictly isolated to its respective doc_id.')

print('\n========================================================')
print('ALL MULTI-PDF TEST CASES EXECUTED & PASSED PERFECTLY!')
print('========================================================')
