"""
CurricuLens Comparison Routes
Provides REST API endpoints for semantic syllabus version comparison,
comparison retrieval, and manual academic review actions.
"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, status

from app.services.syllabus_comparison import (
    compare_syllabuses,
    ComparisonValidationException,
    DEFAULT_MODEL_NAME,
    DEFAULT_UNCHANGED_THRESHOLD,
    DEFAULT_MODIFIED_THRESHOLD,
    DEFAULT_REVIEW_THRESHOLD,
)
from app.services import comparison_store
from app.services.auth_guard import (
    require_authenticated_user,
    assert_doc_access,
    assert_pair_record_access,
    assert_safe_identifier,
    is_accessible_by_user,
    normalize_user_context,
    resolve_derived_owner,
)

router = APIRouter(
    prefix="/api/compare",
    tags=["Semantic Curriculum Comparison"],
    dependencies=[Depends(require_authenticated_user)],
)


class CompareRequest(BaseModel):
    base_doc_id: str = Field(
        ...,
        description="ID of baseline syllabus document (v1 / Previous Scheme)",
        example="doc_eed616ca",
    )
    target_doc_id: str = Field(
        ...,
        description="ID of revised syllabus document (v2 / Current Scheme)",
        example="doc_e56e787e",
    )
    model_name: Optional[str] = Field(
        DEFAULT_MODEL_NAME,
        description="Name of the Sentence Transformers embedding model to use",
        example="all-MiniLM-L6-v2",
    )
    unchanged_threshold: Optional[float] = Field(
        DEFAULT_UNCHANGED_THRESHOLD,
        ge=0.0,
        le=1.0,
        description="Cosine similarity threshold for unchanged topics",
        example=0.82,
    )
    modified_threshold: Optional[float] = Field(
        DEFAULT_MODIFIED_THRESHOLD,
        ge=0.0,
        le=1.0,
        description="Cosine similarity threshold for modified topics",
        example=0.60,
    )
    review_threshold: Optional[float] = Field(
        DEFAULT_REVIEW_THRESHOLD,
        ge=0.0,
        le=1.0,
        description="Cosine similarity threshold for topics requiring manual review",
        example=0.45,
    )


class ReviewActionRequest(BaseModel):
    match_id: str = Field(
        ...,
        description="Unique ID of the topic match item to review",
        example="match_3f8a9b1c",
    )
    action: str = Field(
        ...,
        description="Review action: 'confirm_match', 'reject_match', 'mark_added', 'mark_removed', 'mark_unchanged', 'mark_modified'",
        example="confirm_match",
    )
    user_notes: Optional[str] = Field(
        None,
        description="Optional explanatory notes from curriculum reviewer",
        example="Confirmed equivalent topic despite differing nomenclature.",
    )


@router.post(
    "",
    summary="Compare two academic syllabus documents",
    description="Performs dense semantic matching between Base (v1) and Target (v2) syllabus documents.",
    status_code=status.HTTP_200_OK,
)
def run_comparison(
    request: CompareRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Executes semantic curriculum comparison between base and target syllabi."""
    if request.unchanged_threshold <= request.modified_threshold:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unchanged threshold must be strictly greater than modified threshold.",
        )
    if request.modified_threshold <= request.review_threshold:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Modified threshold must be strictly greater than review threshold.",
        )

    base_doc = assert_doc_access(request.base_doc_id, current_user)
    target_doc = assert_doc_access(request.target_doc_id, current_user)

    try:
        result = compare_syllabuses(
            base_doc_id=request.base_doc_id,
            target_doc_id=request.target_doc_id,
            model_name=request.model_name or DEFAULT_MODEL_NAME,
            unchanged_threshold=request.unchanged_threshold or DEFAULT_UNCHANGED_THRESHOLD,
            modified_threshold=request.modified_threshold or DEFAULT_MODIFIED_THRESHOLD,
            review_threshold=request.review_threshold or DEFAULT_REVIEW_THRESHOLD,
        )
        derived_owner = resolve_derived_owner(current_user, base_doc, target_doc)
        if derived_owner and result.get("comparison_id"):
            result["owner_user_id"] = derived_owner
            comparison_store.save_comparison(result["comparison_id"], result)
        return result
    except ComparisonValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An unexpected error occurred during syllabus comparison: {str(e)}",
        )


@router.get(
    "",
    summary="List all recent comparison results",
    description="Retrieves a list of all persisted syllabus comparisons in the session.",
    status_code=status.HTTP_200_OK,
)
def list_comparisons(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Returns all accessible comparisons in current session."""
    user_ctx = normalize_user_context(current_user)
    user_id = user_ctx.get("user_id") if user_ctx else None
    comparisons = comparison_store.get_all_comparisons()
    summaries = []
    for c in comparisons:
        if not is_accessible_by_user(c, user_id):
            continue
        summaries.append({
            "comparison_id": c.get("comparison_id"),
            "created_at": c.get("created_at"),
            "base_filename": c.get("base_document", {}).get("filename"),
            "target_filename": c.get("target_document", {}).get("filename"),
            "statistics": c.get("comparison_statistics", {}),
        })
    return {
        "success": True,
        "total": len(summaries),
        "comparisons": summaries,
    }


@router.get(
    "/{comparison_id}",
    summary="Retrieve comparison result by ID",
    description="Fetches a persisted syllabus comparison result including topic diffs and statistics.",
    status_code=status.HTTP_200_OK,
)
def get_comparison_by_id(
    comparison_id: str,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Retrieves comparison result identified by comparison_id."""
    assert_safe_identifier(comparison_id, label="comparison ID")
    comp = comparison_store.get_comparison(comparison_id)
    base_id = (comp or {}).get("base_document", {}).get("doc_id")
    target_id = (comp or {}).get("target_document", {}).get("doc_id")
    return assert_pair_record_access(
        comp,
        current_user,
        base_id,
        target_id,
        not_found_detail=f"Comparison result with ID '{comparison_id}' not found.",
    )


@router.post(
    "/{comparison_id}/review",
    summary="Apply manual review decision on an ambiguous topic match",
    description="Allows a curriculum reviewer to confirm or reject a suggested match or manually reclassify a topic.",
    status_code=status.HTTP_200_OK,
)
def submit_manual_review(
    comparison_id: str,
    request: ReviewActionRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Applies human review decision to an ambiguous or disputed match."""
    assert_safe_identifier(comparison_id, label="comparison ID")
    existing_comp = comparison_store.get_comparison(comparison_id)
    base_id = (existing_comp or {}).get("base_document", {}).get("doc_id")
    target_id = (existing_comp or {}).get("target_document", {}).get("doc_id")
    assert_pair_record_access(
        existing_comp,
        current_user,
        base_id,
        target_id,
        not_found_detail=f"Comparison ID '{comparison_id}' not found.",
    )
    valid_actions = {
        "confirm_match",
        "reject_match",
        "mark_added",
        "mark_removed",
        "mark_unchanged",
        "mark_modified",
    }
    if request.action not in valid_actions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid review action '{request.action}'. Supported actions are: {sorted(list(valid_actions))}",
        )

    updated_comp = comparison_store.apply_manual_review(
        comp_id=comparison_id,
        match_id=request.match_id,
        action=request.action,
        user_notes=request.user_notes,
    )

    if not updated_comp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Comparison ID '{comparison_id}' or topic match ID '{request.match_id}' not found.",
        )

    return {
        "success": True,
        "comparison_id": comparison_id,
        "match_id": request.match_id,
        "action_applied": request.action,
        "updated_statistics": updated_comp.get("comparison_statistics"),
        "comparison": updated_comp,
    }
