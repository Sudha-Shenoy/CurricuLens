"""
CurricuLens Predictive Curriculum Risk Assessment (PCRA) API Routes
Provides endpoints for calculating, retrieving, comparing, and managing curriculum risk assessments.
"""

from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Body, status
from pydantic import BaseModel, Field

from app.services.pcra_service import (
    analyze_curriculum_risks,
    compare_curriculum_risks,
    RISK_CATEGORIES,
    SEVERITY_BANDS,
    REVIEW_STATUSES,
    PCRA_CONFIG,
)
from app.services.pcra_store import (
    save_pcra_analysis,
    get_pcra_analysis,
    save_pcra_comparison,
    get_pcra_comparison,
    update_risk_status,
    get_all_pcra_analyses,
)
from app.services.document_store import get_document
from app.services.cri_store import get_cri_analysis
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
    prefix="/api/pcra",
    tags=["Predictive Curriculum Risk Assessment (PCRA)"],
    dependencies=[Depends(require_authenticated_user)],
)


class PCRAAnalyzeRequest(BaseModel):
    doc_id: str = Field(..., description="Document ID of the structured syllabus to analyze")


class PCRACompareRequest(BaseModel):
    base_doc_id: str = Field(..., description="Document ID for the baseline syllabus (e.g. 2024 scheme)")
    target_doc_id: str = Field(..., description="Document ID for the target syllabus (e.g. 2026 scheme)")
    base_label: Optional[str] = Field("Baseline Syllabus", description="Human-readable label for baseline")
    target_label: Optional[str] = Field("Target Syllabus", description="Human-readable label for target")


class RiskStatusUpdateRequest(BaseModel):
    status: str = Field(..., description="Review status: 'Open', 'Under Review', 'Resolved', 'Accepted Risk'")
    notes: Optional[str] = Field(None, description="Optional explanatory notes from faculty reviewer")


@router.get("/framework")
def get_pcra_framework():
    """
    Returns PCRA framework metadata: risk categories, severity bands,
    review statuses, and scoring formulas.
    """
    categories_list = []
    for cat_id, meta in RISK_CATEGORIES.items():
        categories_list.append({
            "category_id": cat_id,
            "name": meta["name"],
            "description": meta["description"],
        })

    return {
        "success": True,
        "categories": categories_list,
        "severity_bands": SEVERITY_BANDS,
        "review_statuses": REVIEW_STATUSES,
        "scoring_formula": "Risk Score = Likelihood (1-5) * Impact (1-5) * 4",
        "config": PCRA_CONFIG,
    }


@router.post("/analyze")
def analyze_pcra_endpoint(
    payload: PCRAAnalyzeRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Executes Predictive Curriculum Risk Assessment (PCRA) on a syllabus document.
    """
    doc = assert_doc_access(payload.doc_id, current_user, require_structured=True)
    structured_data = doc["structured_data"]

    try:
        cri_data = get_cri_analysis(payload.doc_id)
        analysis = analyze_curriculum_risks(
            structured_data=structured_data,
            doc_id=payload.doc_id,
            cri_analysis=cri_data,
        )
        derived_owner = resolve_derived_owner(current_user, doc)
        if derived_owner:
            analysis["owner_user_id"] = derived_owner

        save_pcra_analysis(analysis["analysis_id"], analysis)
        save_pcra_analysis(payload.doc_id, analysis)

        return {
            "success": True,
            "analysis_id": analysis["analysis_id"],
            "doc_id": payload.doc_id,
            "analysis": analysis,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"PCRA risk evaluation failed: {str(e)}",
        )


@router.post("/compare")
def compare_pcra_endpoint(
    payload: PCRACompareRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Compares curriculum risks across two syllabus versions (Baseline vs Target).
    """
    base_doc = assert_doc_access(payload.base_doc_id, current_user, require_structured=True)
    target_doc = assert_doc_access(payload.target_doc_id, current_user, require_structured=True)

    try:
        # Always evaluate fresh PCRA analysis to guarantee latest rules and thresholds apply
        base_cri = get_cri_analysis(payload.base_doc_id)
        base_pcra = analyze_curriculum_risks(
            structured_data=base_doc["structured_data"],
            doc_id=payload.base_doc_id,
            cri_analysis=base_cri,
        )
        base_owner = resolve_derived_owner(current_user, base_doc)
        if base_owner:
            base_pcra["owner_user_id"] = base_owner
        save_pcra_analysis(base_pcra["analysis_id"], base_pcra)
        save_pcra_analysis(payload.base_doc_id, base_pcra)

        target_cri = get_cri_analysis(payload.target_doc_id)
        target_pcra = analyze_curriculum_risks(
            structured_data=target_doc["structured_data"],
            doc_id=payload.target_doc_id,
            cri_analysis=target_cri,
        )
        target_owner = resolve_derived_owner(current_user, target_doc)
        if target_owner:
            target_pcra["owner_user_id"] = target_owner
        save_pcra_analysis(target_pcra["analysis_id"], target_pcra)
        save_pcra_analysis(payload.target_doc_id, target_pcra)

        # Retrieve dynamic canonical subject alignment if available
        sub_map = None
        phased_out = None
        try:
            from app.services.syllabus_comparison import align_subjects
            aligned, removed, added, _ = align_subjects(
                base_doc["structured_data"].get("subjects", []),
                target_doc["structured_data"].get("subjects", []),
            )
            sub_map = {
                a["base_subject"]["subject_code"]: a["target_subject"]["subject_code"]
                for a in aligned
            }
            phased_out = {r["subject_code"] for r in removed}
        except Exception:
            sub_map = None
            phased_out = None

        comparison = compare_curriculum_risks(
            base_pcra=base_pcra,
            target_pcra=target_pcra,
            base_label=payload.base_label or "Baseline Syllabus",
            target_label=payload.target_label or "Target Syllabus",
            subject_alignment_map=sub_map,
            phased_out_subjects=phased_out,
        )

        pair_owner = resolve_derived_owner(current_user, base_doc, target_doc)
        if pair_owner:
            comparison["owner_user_id"] = pair_owner

        save_pcra_comparison(comparison["comparison_id"], comparison)

        return {
            "success": True,
            "comparison_id": comparison["comparison_id"],
            "comparison": comparison,
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"PCRA comparative risk evaluation failed: {str(e)}",
        )


@router.patch("/{id_or_doc_id}/risks/{risk_id}/status")
def update_risk_status_endpoint(
    id_or_doc_id: str,
    risk_id: str,
    payload: RiskStatusUpdateRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Updates the review status and notes for a specific risk record.
    Supported statuses: 'Open', 'Under Review', 'Resolved', 'Accepted Risk'
    """
    assert_safe_identifier(id_or_doc_id, label="PCRA identifier")
    existing_pcra = get_pcra_analysis(id_or_doc_id)
    if existing_pcra:
        assert_record_access(existing_pcra, current_user)
    linked_doc = get_document(id_or_doc_id)
    if linked_doc:
        assert_record_access(linked_doc, current_user)

    updated_analysis = update_risk_status(
        analysis_or_doc_id=id_or_doc_id,
        risk_id=risk_id,
        new_status=payload.status,
        user_notes=payload.notes,
    )

    if not updated_analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Risk record '{risk_id}' not found in analysis '{id_or_doc_id}'.",
        )

    return {
        "success": True,
        "risk_id": risk_id,
        "status": payload.status,
        "analysis": updated_analysis,
    }


@router.get("/list")
def list_pcra_analyses(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Lists all accessible saved PCRA analyses."""
    user_ctx = normalize_user_context(current_user)
    user_id = user_ctx.get("user_id") if user_ctx else None
    analyses = [a for a in get_all_pcra_analyses() if is_accessible_by_user(a, user_id)]
    return {
        "success": True,
        "count": len(analyses),
        "analyses": analyses,
    }


@router.get("/{id_or_doc_id}")
def get_pcra_analysis_endpoint(
    id_or_doc_id: str,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Retrieves a PCRA analysis by analysis_id or doc_id.
    If not analyzed yet but document exists in document_store, runs PCRA on-the-fly.
    """
    assert_safe_identifier(id_or_doc_id, label="PCRA identifier")
    cached = get_pcra_analysis(id_or_doc_id)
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

    # Check if it's an uploaded document ID
    doc = get_document(id_or_doc_id)
    if doc:
        assert_record_access(doc, current_user)
    if doc and doc.get("structured_data"):
        try:
            cri_data = get_cri_analysis(id_or_doc_id)
            analysis = analyze_curriculum_risks(
                structured_data=doc["structured_data"],
                doc_id=id_or_doc_id,
                cri_analysis=cri_data,
            )
            derived_owner = resolve_derived_owner(current_user, doc)
            if derived_owner:
                analysis["owner_user_id"] = derived_owner
            save_pcra_analysis(analysis["analysis_id"], analysis)
            save_pcra_analysis(id_or_doc_id, analysis)
            return {
                "success": True,
                "analysis": analysis,
            }
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to auto-evaluate PCRA for document '{id_or_doc_id}': {str(e)}",
            )

    # Check if it's a comparison ID
    comp = get_pcra_comparison(id_or_doc_id)
    if comp:
        assert_record_access(comp, current_user)
        return {
            "success": True,
            "comparison": comp,
        }

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"PCRA analysis or document with ID '{id_or_doc_id}' not found.",
    )
