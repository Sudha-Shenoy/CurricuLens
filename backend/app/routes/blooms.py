"""
CurricuLens Bloom's Taxonomy Outcome Evaluation API Routes (Stage 8)
Provides endpoints for analyzing, comparing, retrieving, and reviewing
Course Outcomes classified across the six cognitive levels of Revised Bloom's Taxonomy.
"""

from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Body, status
from pydantic import BaseModel, Field

from app.services.blooms_service import (
    analyze_blooms_taxonomy,
    compare_blooms_taxonomy,
    BLOOMS_LEVELS,
    LEVEL_ORDER,
    QUALITY_BANDS,
)
from app.services.blooms_store import (
    save_blooms_analysis,
    get_blooms_analysis,
    save_blooms_comparison,
    get_blooms_comparison,
    update_co_review_status,
    get_all_blooms_analyses,
)
from app.services.document_store import get_document
from app.services.auth_guard import (
    require_authenticated_user,
    assert_doc_access,
    assert_record_access,
    assert_safe_identifier,
    is_accessible_by_user,
    normalize_user_context,
    resolve_derived_owner,
)

router = APIRouter(
    prefix="/api/blooms",
    tags=["Bloom's Taxonomy Outcome Evaluation (Stage 8)"],
    dependencies=[Depends(require_authenticated_user)],
)


class BloomsAnalyzeRequest(BaseModel):
    doc_id: str = Field(..., description="Document ID of the structured syllabus to evaluate")


class BloomsCompareRequest(BaseModel):
    base_doc_id: str = Field(..., description="Document ID for the baseline syllabus (e.g. 2024 scheme)")
    target_doc_id: str = Field(..., description="Document ID for the target syllabus (e.g. 2026 scheme)")
    base_label: Optional[str] = Field("Baseline Syllabus", description="Human-readable label for baseline")
    target_label: Optional[str] = Field("Target Syllabus", description="Human-readable label for target")


class BloomsReviewUpdateRequest(BaseModel):
    status: str = Field(..., description="Review status: 'Verified', 'Needs Faculty Review', 'Under Review', 'Disputed'")
    notes: Optional[str] = Field(None, description="Optional explanatory notes from faculty reviewer")
    overridden_level: Optional[str] = Field(None, description="Optional faculty overridden Bloom's level (e.g. 'Apply', 'Create')")
    subject_code: Optional[str] = Field(None, description="Subject code of the outcome to uniquely disambiguate")


@router.get("/framework")
def get_blooms_framework():
    """
    Returns Revised Bloom's Taxonomy framework metadata, cognitive levels,
    color mappings, quality rubrics, and academic advisory notice.
    """
    levels_list = [BLOOMS_LEVELS[lvl] for lvl in LEVEL_ORDER]
    return {
        "success": True,
        "taxonomy": "Revised Bloom's Taxonomy (Anderson & Krathwohl, 2001)",
        "levels": levels_list,
        "level_order": LEVEL_ORDER,
        "quality_bands": QUALITY_BANDS,
        "academic_disclaimer": (
            "CurricuLens Bloom's outcome classification is an AI-assisted analytical recommendation engine. "
            "Evaluations do not constitute statutory accreditation judgment (e.g. NBA/NAAC) and should be "
            "reviewed and ratified by departmental faculty committees."
        ),
    }


@router.post("/analyze")
def analyze_blooms_endpoint(
    payload: BloomsAnalyzeRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Executes Bloom's Taxonomy classification and quality evaluation on all Course Outcomes
    extracted from the specified syllabus document.
    """
    doc = assert_doc_access(payload.doc_id, current_user, require_structured=True)
    structured_data = doc["structured_data"]

    try:
        analysis = analyze_blooms_taxonomy(
            structured_data=structured_data,
            doc_id=payload.doc_id,
        )
        derived_owner = resolve_derived_owner(current_user, doc)
        if derived_owner:
            analysis["owner_user_id"] = derived_owner

        save_blooms_analysis(analysis["analysis_id"], analysis)
        save_blooms_analysis(payload.doc_id, analysis)

        return {
            "success": True,
            "analysis_id": analysis["analysis_id"],
            "doc_id": payload.doc_id,
            "analysis": analysis,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Bloom's taxonomy evaluation failed: {str(e)}",
        )


@router.post("/compare")
def compare_blooms_endpoint(
    payload: BloomsCompareRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Compares Course Outcome Bloom's cognitive distributions across two syllabus versions.
    Reuses Stage 5 canonical subject alignment to contrast aligned courses without false cross-talk.
    """
    base_doc = assert_doc_access(payload.base_doc_id, current_user, require_structured=True)
    target_doc = assert_doc_access(payload.target_doc_id, current_user, require_structured=True)
    base_struct = base_doc["structured_data"]
    target_struct = target_doc["structured_data"]

    try:
        # Load or generate baseline Bloom's analysis
        base_analysis = get_blooms_analysis(payload.base_doc_id)
        if not base_analysis:
            base_analysis = analyze_blooms_taxonomy(base_struct, doc_id=payload.base_doc_id)
            base_owner = resolve_derived_owner(current_user, base_doc)
            if base_owner:
                base_analysis["owner_user_id"] = base_owner
            save_blooms_analysis(payload.base_doc_id, base_analysis)
            save_blooms_analysis(base_analysis["analysis_id"], base_analysis)

        # Load or generate target Bloom's analysis
        target_analysis = get_blooms_analysis(payload.target_doc_id)
        if not target_analysis:
            target_analysis = analyze_blooms_taxonomy(target_struct, doc_id=payload.target_doc_id)
            target_owner = resolve_derived_owner(current_user, target_doc)
            if target_owner:
                target_analysis["owner_user_id"] = target_owner
            save_blooms_analysis(payload.target_doc_id, target_analysis)
            save_blooms_analysis(target_analysis["analysis_id"], target_analysis)

        comparison = compare_blooms_taxonomy(
            base_analysis=base_analysis,
            target_analysis=target_analysis,
            base_label=payload.base_label or "Baseline Syllabus",
            target_label=payload.target_label or "Target Syllabus",
        )
        pair_owner = resolve_derived_owner(current_user, base_doc, target_doc)
        if pair_owner:
            comparison["owner_user_id"] = pair_owner

        save_blooms_comparison(comparison["comparison_id"], comparison)
        comp_key = f"{payload.base_doc_id}_{payload.target_doc_id}"
        save_blooms_comparison(comp_key, comparison)

        return {
            "success": True,
            "comparison_id": comparison["comparison_id"],
            "base_doc_id": payload.base_doc_id,
            "target_doc_id": payload.target_doc_id,
            "comparison": comparison,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Comparative Bloom's evaluation failed: {str(e)}",
        )


@router.get("/analysis/{id_or_doc_id}")
def get_blooms_analysis_endpoint(
    id_or_doc_id: str,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Retrieves an existing Bloom's evaluation by analysis_id or doc_id.
    Automatically generates evaluation if document exists but is not yet analyzed.
    """
    assert_safe_identifier(id_or_doc_id, label="Bloom's identifier")
    cached = get_blooms_analysis(id_or_doc_id)
    if cached:
        assert_record_access(cached, current_user)
        if cached.get("doc_id"):
            linked = get_document(cached["doc_id"])
            if linked:
                assert_record_access(linked, current_user)
        return {"success": True, "analysis": cached}

    doc = get_document(id_or_doc_id)
    if doc:
        assert_record_access(doc, current_user)
    if doc and doc.get("structured_data"):
        try:
            analysis = analyze_blooms_taxonomy(doc["structured_data"], doc_id=id_or_doc_id)
            derived_owner = resolve_derived_owner(current_user, doc)
            if derived_owner:
                analysis["owner_user_id"] = derived_owner
            save_blooms_analysis(analysis["analysis_id"], analysis)
            save_blooms_analysis(id_or_doc_id, analysis)
            return {"success": True, "analysis": analysis}
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"On-demand Bloom's evaluation failed: {str(e)}",
            )

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Bloom's analysis for '{id_or_doc_id}' not found.",
    )


@router.get("/comparison/{comp_id}")
def get_blooms_comparison_endpoint(
    comp_id: str,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Retrieves a cached comparative Bloom's evaluation by comparison ID.
    """
    assert_safe_identifier(comp_id, label="Bloom's comparison ID")
    comp = get_blooms_comparison(comp_id)
    assert_record_access(
        comp,
        current_user,
        not_found_detail=f"Bloom's comparison '{comp_id}' not found.",
    )
    return {"success": True, "comparison": comp}


@router.get("/list")
def list_blooms_analyses_endpoint(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """
    Lists all saved Bloom's analyses accessible to the authenticated user.
    """
    user_ctx = normalize_user_context(current_user)
    user_id = user_ctx.get("user_id") if user_ctx else None
    analyses = []
    for item in get_all_blooms_analyses():
        doc_id = item.get("doc_id")
        doc = get_document(doc_id) if doc_id else None
        if doc and not is_accessible_by_user(doc, user_id):
            continue
        analyses.append(item)
    return {
        "success": True,
        "analyses": analyses,
    }


@router.patch("/review/{id_or_doc_id}/{outcome_id}")
def update_blooms_co_review_endpoint(
    id_or_doc_id: str,
    outcome_id: str,
    payload: BloomsReviewUpdateRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Updates the review status, faculty notes, and optional overridden Bloom's level
    for a specific Course Outcome.
    """
    assert_safe_identifier(id_or_doc_id, label="Bloom's identifier")
    existing = get_blooms_analysis(id_or_doc_id)
    if existing:
        assert_record_access(existing, current_user)
    linked_doc = get_document(id_or_doc_id)
    if linked_doc:
        assert_record_access(linked_doc, current_user)
    valid_statuses = {"Verified", "Needs Faculty Review", "Under Review", "Disputed"}
    if payload.status not in valid_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid review status '{payload.status}'. Allowed: {sorted(valid_statuses)}",
        )

    if payload.overridden_level and payload.overridden_level not in BLOOMS_LEVELS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid overridden Bloom's level '{payload.overridden_level}'. Allowed: {LEVEL_ORDER}",
        )

    updated = update_co_review_status(
        id_or_doc_id=id_or_doc_id,
        outcome_id=outcome_id,
        subject_code=payload.subject_code or "",
        status=payload.status,
        notes=payload.notes,
        overridden_level=payload.overridden_level,
    )

    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Course Outcome '{outcome_id}' in analysis '{id_or_doc_id}' could not be updated.",
        )

    return {
        "success": True,
        "message": f"Course Outcome '{outcome_id}' review status updated to '{payload.status}'.",
        "analysis": updated,
    }
