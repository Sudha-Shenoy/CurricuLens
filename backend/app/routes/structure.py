"""
CurricuLens Structure Routes
Handles academic syllabus structuring, metadata identification, unit/topic extraction,
and Course Outcome (CO) organization for single and multiple documents.
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, status
from app.services import document_store
from app.services.syllabus_parser import parse_syllabus
from app.services.analytics_service import invalidate_document_caches
from app.services.auth_guard import (
    require_authenticated_user,
    assert_doc_access,
    is_accessible_by_user,
    normalize_user_context,
)

router = APIRouter(
    prefix="/api/structure",
    tags=["Academic Structuring"],
    dependencies=[Depends(require_authenticated_user)],
)


class StructureMultipleRequest(BaseModel):
    doc_ids: List[str] = Field(
        ...,
        description="List of document IDs to structure into academic curricula.",
        example=["doc_1b28a2ee", "doc_a12b7b3f"],
    )


# IMPORTANT: /multiple MUST be registered before /{doc_id} to prevent path parameter shadowing
@router.post(
    "/multiple",
    summary="Structure multiple uploaded syllabus documents",
    description="Processes multiple document IDs independently and returns structured academic results for each.",
    status_code=status.HTTP_200_OK,
)
async def structure_multiple_documents(
    request: StructureMultipleRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Processes multiple syllabus documents and structures each independently."""
    if not request.doc_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No document IDs provided for structuring.",
        )

    user_ctx = normalize_user_context(current_user)
    user_id = user_ctx.get("user_id") if user_ctx else None
    results = []

    for doc_id in request.doc_ids:
        doc = document_store.get_document(doc_id)
        if not doc or not is_accessible_by_user(doc, user_id):
            results.append({
                "doc_id": doc_id,
                "filename": "Unknown",
                "success": False,
                "error": f"Document with ID '{doc_id}' not found in current session.",
                "metadata": {
                    "university": "Not identified",
                    "institution": "Not identified",
                    "department": "Not identified",
                    "programme": "Not identified",
                    "degree_type": "Not identified",
                    "regulation_year": "Not identified",
                    "academic_year": "Not identified",
                    "semester": "Not identified",
                    "total_subjects": 0,
                },
                "subjects": [],
                "extraction_statistics": {
                    "subjects_identified": 0,
                    "units_identified": 0,
                    "topics_identified": 0,
                    "course_outcomes_identified": 0,
                },
                "parsing_quality": {
                    "score": 0,
                    "rating": "Low",
                    "metadata_completeness": "0/8 fields identified (0%)",
                    "identified_fields": [],
                    "missing_fields": ["university", "institution", "department", "programme", "degree_type", "regulation_year", "academic_year", "semester"],
                    "is_scanned_pdf": False,
                    "ocr_required": False,
                    "warnings": ["Document not found in session cache."],
                },
                "parsing_warnings": ["Document not found in session cache."],
            })
            continue

        full_text = doc.get("full_text", "")
        filename = doc.get("filename", "syllabus.pdf")
        pages = doc.get("pages", [])

        try:
            parsed = parse_syllabus(full_text=full_text, filename=filename, pages=pages)
            parsed["doc_id"] = doc_id
            doc["structured_data"] = parsed
            document_store.save_document(doc_id, doc)
            invalidate_document_caches(doc_id)
            results.append(parsed)
        except Exception as e:
            results.append({
                "doc_id": doc_id,
                "filename": filename,
                "success": False,
                "error": f"Structuring error: {str(e)}",
                "metadata": {
                    "university": "Not identified",
                    "institution": "Not identified",
                    "department": "Not identified",
                    "programme": "Not identified",
                    "degree_type": "Not identified",
                    "regulation_year": "Not identified",
                    "academic_year": "Not identified",
                    "semester": "Not identified",
                    "total_subjects": 0,
                },
                "subjects": [],
                "extraction_statistics": {
                    "subjects_identified": 0,
                    "units_identified": 0,
                    "topics_identified": 0,
                    "course_outcomes_identified": 0,
                },
                "parsing_quality": {
                    "score": 0,
                    "rating": "Low",
                    "metadata_completeness": "0/8 fields identified (0%)",
                    "identified_fields": [],
                    "missing_fields": ["university", "institution", "department", "programme", "degree_type", "regulation_year", "academic_year", "semester"],
                    "is_scanned_pdf": False,
                    "ocr_required": False,
                    "warnings": [f"Exception occurred: {str(e)}"],
                },
                "parsing_warnings": [f"Exception occurred: {str(e)}"],
            })

    total_successful = sum(1 for r in results if r.get("success"))
    total_failed = sum(1 for r in results if not r.get("success"))

    return {
        "success": True,
        "total_processed": len(request.doc_ids),
        "total_successful": total_successful,
        "total_failed": total_failed,
        "documents": results,
    }


@router.post(
    "/{doc_id}",
    summary="Structure a single uploaded syllabus document",
    description="Transforms extracted text of a document into structured metadata, subjects, units, topics, and course outcomes.",
    status_code=status.HTTP_200_OK,
)
async def structure_single_document(
    doc_id: str,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Structures an uploaded syllabus document identified by doc_id."""
    doc = assert_doc_access(doc_id, current_user)

    full_text = doc.get("full_text", "")
    filename = doc.get("filename", "syllabus.pdf")
    pages = doc.get("pages", [])

    parsed = parse_syllabus(full_text=full_text, filename=filename, pages=pages)
    parsed["doc_id"] = doc_id

    # Cache structured data back into document store and invalidate stale downstream analyses
    doc["structured_data"] = parsed
    document_store.save_document(doc_id, doc)
    invalidate_document_caches(doc_id)

    return parsed
