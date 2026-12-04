"""
CurricuLens Curriculum Readiness Index (CRI) API Routes
Provides endpoints for calculating, retrieving, comparing, and inspecting CRI evaluations.
"""

from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from pydantic import BaseModel, Field

from app.services.cri_service import (
    calculate_cri,
    compare_cri,
    DEFAULT_CRI_WEIGHTS,
    DIMENSION_METADATA,
    INTERPRETATION_BANDS,
    BLOOMS_TAXONOMY_KEYWORDS,
)
from app.services.cri_store import (
    save_cri_analysis,
    get_cri_analysis,
    save_cri_comparison,
    get_cri_comparison,
    get_all_cri_analyses,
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
    prefix="/api/cri",
    tags=["Curriculum Readiness Index (CRI)"],
    dependencies=[Depends(require_authenticated_user)],
)


class CRIAnalyzeRequest(BaseModel):
    doc_id: str = Field(..., description="Document ID of the structured syllabus to analyze")
    weights: Optional[Dict[str, float]] = Field(None, description="Optional custom dimension weights")


class CRICompareRequest(BaseModel):
    base_doc_id: str = Field(..., description="Document ID for the baseline syllabus (e.g. 2024 scheme)")
    target_doc_id: str = Field(..., description="Document ID for the target syllabus (e.g. 2026 scheme)")
    weights: Optional[Dict[str, float]] = Field(None, description="Optional custom dimension weights")
    base_label: Optional[str] = Field("Baseline Syllabus", description="Human-readable label for baseline")
    target_label: Optional[str] = Field("Target Syllabus", description="Human-readable label for target")


@router.get("/framework")
def get_cri_framework():
    """
    Returns framework metadata: dimensions, default weights,
    interpretation bands, and Bloom's taxonomy definitions.
    """
    dimensions_list = []
    for dim_id, meta in DIMENSION_METADATA.items():
        dimensions_list.append({
            "dimension_id": dim_id,
            "name": meta["name"],
            "weight": meta["weight"],
            "description": meta["description"],
        })

    blooms_list = []
    for level, data in BLOOMS_TAXONOMY_KEYWORDS.items():
        blooms_list.append({
            "level_number": level,
            "level_name": data["level"],
            "sample_verbs": data["verbs"][:6],
        })

    return {
        "success": True,
        "default_weights": DEFAULT_CRI_WEIGHTS,
        "dimensions": dimensions_list,
        "interpretation_bands": INTERPRETATION_BANDS,
        "blooms_taxonomy": blooms_list,
    }


@router.post("/analyze")
def analyze_cri_endpoint(
    payload: CRIAnalyzeRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Computes Curriculum Readiness Index (CRI) for a syllabus document.
    """
    doc = assert_doc_access(payload.doc_id, current_user, require_structured=True)
    structured_data = doc["structured_data"]

    try:
        analysis = calculate_cri(
            structured_data=structured_data,
            custom_weights=payload.weights,
            doc_id=payload.doc_id,
        )
        derived_owner = resolve_derived_owner(current_user, doc)
        if derived_owner:
            analysis["owner_user_id"] = derived_owner

        # Cache under both analysis_id and doc_id for fast lookup
        save_cri_analysis(analysis["analysis_id"], analysis)
        save_cri_analysis(payload.doc_id, analysis)

        return {
            "success": True,
            "analysis_id": analysis["analysis_id"],
            "doc_id": payload.doc_id,
            "analysis": analysis,
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"CRI evaluation failed: {str(e)}",
        )


@router.post("/compare")
def compare_cri_endpoint(
    payload: CRICompareRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Compares two syllabus versions across all 6 CRI dimensions.
    """
    base_doc = assert_doc_access(payload.base_doc_id, current_user, require_structured=True)
    target_doc = assert_doc_access(payload.target_doc_id, current_user, require_structured=True)

    try:
        # Check or compute base CRI
        base_analysis = get_cri_analysis(payload.base_doc_id)
        if not base_analysis:
            base_analysis = calculate_cri(
                structured_data=base_doc["structured_data"],
                custom_weights=payload.weights,
                doc_id=payload.base_doc_id,
            )
            base_owner = resolve_derived_owner(current_user, base_doc)
            if base_owner:
                base_analysis["owner_user_id"] = base_owner
            save_cri_analysis(payload.base_doc_id, base_analysis)

        # Check or compute target CRI
        target_analysis = get_cri_analysis(payload.target_doc_id)
        if not target_analysis:
            target_analysis = calculate_cri(
                structured_data=target_doc["structured_data"],
                custom_weights=payload.weights,
                doc_id=payload.target_doc_id,
            )
            target_owner = resolve_derived_owner(current_user, target_doc)
            if target_owner:
                target_analysis["owner_user_id"] = target_owner
            save_cri_analysis(payload.target_doc_id, target_analysis)

        comparison = compare_cri(
            base_cri=base_analysis,
            target_cri=target_analysis,
            base_label=payload.base_label or "Baseline Syllabus",
            target_label=payload.target_label or "Target Syllabus",
        )
        pair_owner = resolve_derived_owner(current_user, base_doc, target_doc)
        if pair_owner:
            comparison["owner_user_id"] = pair_owner

        save_cri_comparison(comparison["comparison_id"], comparison)

        return {
            "success": True,
            "comparison_id": comparison["comparison_id"],
            "comparison": comparison,
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"CRI comparative evaluation failed: {str(e)}",
        )


@router.get("/list")
def list_cri_analyses(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Returns all accessible saved CRI analyses."""
    user_ctx = normalize_user_context(current_user)
    user_id = user_ctx.get("user_id") if user_ctx else None
    analyses = [a for a in get_all_cri_analyses() if is_accessible_by_user(a, user_id)]
    return {
        "success": True,
        "count": len(analyses),
        "analyses": analyses,
    }


@router.get("/{id_or_doc_id}")
def get_cri_analysis_endpoint(
    id_or_doc_id: str,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Retrieves a CRI analysis by analysis_id or doc_id.
    If not analyzed yet but document exists in document_store, analyzes it on-the-fly.
    """
    assert_safe_identifier(id_or_doc_id, label="CRI identifier")
    cached = get_cri_analysis(id_or_doc_id)
    if cached:
        assert_record_access(cached, current_user)
        if cached.get("doc_id"):
            linked = get_document(cached["doc_id"])
            if linked:
                assert_record_access(linked, current_user)
        return {
            "success": True,
            "analysis": cached,
        }

    # If not cached as CRI, check if it's an uploaded document ID
    doc = get_document(id_or_doc_id)
    if doc:
        assert_record_access(doc, current_user)
    if doc and doc.get("structured_data"):
        try:
            analysis = calculate_cri(
                structured_data=doc["structured_data"],
                doc_id=id_or_doc_id,
            )
            derived_owner = resolve_derived_owner(current_user, doc)
            if derived_owner:
                analysis["owner_user_id"] = derived_owner
            save_cri_analysis(analysis["analysis_id"], analysis)
            save_cri_analysis(id_or_doc_id, analysis)
            return {
                "success": True,
                "analysis": analysis,
            }
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to auto-evaluate CRI for document '{id_or_doc_id}': {str(e)}",
            )

    # Check if it's a comparison ID
    comp = get_cri_comparison(id_or_doc_id)
    if comp:
        assert_record_access(comp, current_user)
        return {
            "success": True,
            "comparison": comp,
        }

    raise HTTPException(
        status_code=404,
        detail=f"CRI analysis or document with ID '{id_or_doc_id}' not found.",
    )
