import os
import json
import urllib.request
import urllib.error


def test_upload(filepath):
    boundary = '----WebKitFormBoundary7MA4YWxkTrZu0gW'
    filename = os.path.basename(filepath)

    with open(filepath, 'rb') as f:
        file_bytes = f.read()

    headers = {
        'Content-Type': f'multipart/form-data; boundary={boundary}',
        'Origin': 'http://localhost:5174',
    }

    body = (
        f'--{boundary}\r\n'
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f'Content-Type: application/pdf\r\n\r\n'
    ).encode('utf-8') + file_bytes + f'\r\n--{boundary}--\r\n'.encode('utf-8')

    req = urllib.request.Request(
        'http://127.0.0.1:8000/api/upload',
        data=body,
        headers=headers,
        method='POST',
    )

    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode())
        print(f"File: {filename}")
        print(f"Status: {resp.status}")
        print(f"Total Pages: {data.get('total_pages')}")
        print(f"Characters: {data.get('extracted_characters')}")
        print(f"OCR Required: {data.get('ocr_required')}")
        print(f"Warning: {data.get('warning')}")
        print(f"First Page Snippet:\n{data.get('pages', [{}])[0].get('text', '')[:120]}...\n")


print("=== VERIFYING REAL SYLLABUS PDF UPLOAD ===")
test_upload('test_data/mca_sample_syllabus.pdf')

print("=== VERIFYING SCANNED IMAGE-ONLY PDF UPLOAD ===")
test_upload('test_data/scanned_sample.pdf')
