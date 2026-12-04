"""
CurricuLens Upload Routes
Handles multipart PDF upload and extraction endpoints for single and multiple files.
"""

import uuid
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status
from app.services.pdf_service import (
    extract_pdf_data,
    MAX_FILE_SIZE_BYTES,
    InvalidPDFError,
    EmptyPDFError,
    CorruptedPDFError,
    PasswordProtectedPDFError,
    PDFSizeLimitExceededError,
)
from app.services import document_store
from app.services.auth_guard import (
    require_authenticated_user,
    assert_doc_access,
    is_accessible_by_user,
    normalize_user_context,
)

router = APIRouter(
    prefix="/api",
    tags=["Document Processing"],
    dependencies=[Depends(require_authenticated_user)],
)

MAX_BATCH_FILES = 10
MAX_BATCH_TOTAL_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB total limit for batch


@router.post(
    "/upload",
    summary="Upload and extract single syllabus PDF",
    description="Accepts a multipart PDF document, validates size and format, and extracts page-level text using PyMuPDF.",
    status_code=status.HTTP_200_OK,
)
async def upload_pdf(
    file: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Preserved endpoint for single-file upload compatibility."""
    doc_id = f"doc_{uuid.uuid4().hex[:8]}"
    filename = file.filename or "uploaded_document.pdf"

    # 1. Validate file extension
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format. Only PDF documents (.pdf) are supported.",
        )

    # 2. Read file in chunks to enforce size limit safely without excessive memory usage
    chunk_size = 1024 * 1024  # 1MB chunks
    file_bytes = bytearray()

    try:
        while True:
            chunk = await file.read(chunk_size)
            if not chunk:
                break
            file_bytes.extend(chunk)
            if len(file_bytes) > MAX_FILE_SIZE_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File exceeds maximum allowable limit of 15 MB. Uploaded size is {len(file_bytes) / (1024 * 1024):.2f} MB.",
                )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error reading uploaded file: {str(e)}",
        )
    finally:
        await file.close()

    raw_bytes = bytes(file_bytes)

    # 3. Check for empty file
    if len(raw_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty (0 bytes).",
        )

    # 4. Extract and parse PDF data
    try:
        user_ctx = normalize_user_context(current_user)
        result = extract_pdf_data(raw_bytes, filename)
        result["doc_id"] = doc_id
        result["file_size_bytes"] = len(raw_bytes)
        if user_ctx:
            result["owner_user_id"] = user_ctx["user_id"]
        document_store.save_uploaded_pdf(doc_id, raw_bytes)
        document_store.save_document(doc_id, result)
        return result
    except InvalidPDFError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except EmptyPDFError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except PasswordProtectedPDFError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except CorruptedPDFError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except PDFSizeLimitExceededError as e:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An unexpected error occurred during PDF text extraction: {str(e)}",
        )


@router.post(
    "/upload/multiple",
    summary="Upload and extract multiple syllabus PDFs",
    description="Accepts multiple PDF documents in one session, extracts text independently, and preserves individual results.",
    status_code=status.HTTP_200_OK,
)
async def upload_multiple_pdfs(
    files: List[UploadFile] = File(...),
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Multiple PDF upload endpoint.
    Processes each file independently so partial successes are preserved.
    """
    if not files or len(files) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No files provided in the upload request.",
        )

    if len(files) > MAX_BATCH_FILES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Batch limit exceeded. A maximum of {MAX_BATCH_FILES} files can be uploaded at once.",
        )

    documents = []
    total_batch_size = 0
    chunk_size = 1024 * 1024  # 1MB

    for uploaded_file in files:
        doc_id = f"doc_{uuid.uuid4().hex[:8]}"
        filename = uploaded_file.filename or "uploaded_document.pdf"
        file_bytes = bytearray()

        try:
            # Check extension first
            if not filename.lower().endswith(".pdf"):
                documents.append({
                    "doc_id": doc_id,
                    "filename": filename,
                    "success": False,
                    "error": "Invalid file format. Only PDF documents (.pdf) are supported.",
                    "total_pages": 0,
                    "extracted_characters": 0,
                    "pages": [],
                    "full_text": "",
                    "ocr_required": False,
                    "warning": None,
                    "file_size_bytes": 0,
                })
                continue

            # Read stream
            is_oversized = False
            while True:
                chunk = await uploaded_file.read(chunk_size)
                if not chunk:
                    break
                file_bytes.extend(chunk)
                total_batch_size += len(chunk)

                if len(file_bytes) > MAX_FILE_SIZE_BYTES:
                    is_oversized = True
                    break

                if total_batch_size > MAX_BATCH_TOTAL_SIZE_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"Total batch upload size exceeds maximum allowable limit of {MAX_BATCH_TOTAL_SIZE_BYTES / (1024 * 1024):.0f} MB.",
                    )

            if is_oversized:
                documents.append({
                    "doc_id": doc_id,
                    "filename": filename,
                    "success": False,
                    "error": f"File exceeds maximum allowable limit of 15 MB. Uploaded size is {len(file_bytes) / (1024 * 1024):.2f} MB.",
                    "total_pages": 0,
                    "extracted_characters": 0,
                    "pages": [],
                    "full_text": "",
                    "ocr_required": False,
                    "warning": None,
                    "file_size_bytes": len(file_bytes),
                })
                continue

            raw_bytes = bytes(file_bytes)
            if len(raw_bytes) == 0:
                documents.append({
                    "doc_id": doc_id,
                    "filename": filename,
                    "success": False,
                    "error": "The uploaded file is empty (0 bytes).",
                    "total_pages": 0,
                    "extracted_characters": 0,
                    "pages": [],
                    "full_text": "",
                    "ocr_required": False,
                    "warning": None,
                    "file_size_bytes": 0,
                })
                continue

            # Extract via PyMuPDF
            try:
                user_ctx = normalize_user_context(current_user)
                extracted = extract_pdf_data(raw_bytes, filename)
                extracted["doc_id"] = doc_id
                extracted["file_size_bytes"] = len(raw_bytes)
                if user_ctx:
                    extracted["owner_user_id"] = user_ctx["user_id"]
                document_store.save_uploaded_pdf(doc_id, raw_bytes)
                document_store.save_document(doc_id, extracted)
                documents.append(extracted)
            except (
                InvalidPDFError,
                EmptyPDFError,
                PasswordProtectedPDFError,
                CorruptedPDFError,
                PDFSizeLimitExceededError,
            ) as e:
                documents.append({
                    "doc_id": doc_id,
                    "filename": filename,
                    "success": False,
                    "error": str(e),
                    "total_pages": 0,
                    "extracted_characters": 0,
                    "pages": [],
                    "full_text": "",
                    "ocr_required": False,
                    "warning": None,
                    "file_size_bytes": len(raw_bytes),
                })
            except Exception as e:
                documents.append({
                    "doc_id": doc_id,
                    "filename": filename,
                    "success": False,
                    "error": f"Extraction error: {str(e)}",
                    "total_pages": 0,
                    "extracted_characters": 0,
                    "pages": [],
                    "full_text": "",
                    "ocr_required": False,
                    "warning": None,
                    "file_size_bytes": len(raw_bytes),
                })

        finally:
            await uploaded_file.close()

    total_successful = sum(1 for d in documents if d.get("success"))
    total_failed = sum(1 for d in documents if not d.get("success"))

    return {
        "success": True,
        "total_uploaded": len(files),
        "total_successful": total_successful,
        "total_failed": total_failed,
        "documents": documents,
    }


@router.get(
    "/documents",
    summary="List persisted syllabus documents",
    description="Returns metadata summaries for all accessible syllabus documents in the session store.",
    status_code=status.HTTP_200_OK,
)
def list_stored_documents(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Lists stored document summaries scoped to the authenticated user."""
    user_ctx = normalize_user_context(current_user)
    user_id = user_ctx.get("user_id") if user_ctx else None
    docs = document_store.get_all_documents()
    summaries = []
    for d in docs:
        if not isinstance(d, dict) or not d.get("doc_id"):
            continue
        if not is_accessible_by_user(d, user_id):
            continue
        summaries.append({
            "doc_id": d.get("doc_id"),
            "filename": d.get("filename"),
            "total_pages": d.get("total_pages"),
            "success": d.get("success", True),
            "is_structured": bool(d.get("structured_data")),
        })
    return {"success": True, "total": len(summaries), "documents": summaries}


@router.get(
    "/documents/{doc_id}",
    summary="Retrieve a stored syllabus document by ID",
    description="Returns the full extracted and structured syllabus document record for session restoration.",
    status_code=status.HTTP_200_OK,
)
def get_stored_document(
    doc_id: str,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Retrieves a complete stored syllabus document by doc_id after ownership verification."""
    doc = assert_doc_access(doc_id, current_user)
    res = dict(doc)
    res.setdefault("success", True)
    return res
