"""
CurricuLens Stage 9: Integrated Curriculum Analytics API Routes
Provides consolidated overview and orchestration endpoints uniting Stages 5-8
without duplicating logic or altering module scoring formulas.
"""

from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.services.analytics_service import (
    get_integrated_analytics_overview,
    run_missing_integrated_analytics,
    AnalyticsValidationError,
)
from app.services.auth_guard import (
    require_authenticated_user,
    assert_doc_access,
)

router = APIRouter(
    prefix="/api/analytics",
    tags=["Integrated Curriculum Analytics (Stage 9)"],
    dependencies=[Depends(require_authenticated_user)],
)


class AnalyticsRunRequest(BaseModel):
    base_doc_id: str = Field(..., description="Document ID for the baseline syllabus (e.g. 2024 scheme)")
    target_doc_id: str = Field(..., description="Document ID for the target syllabus (e.g. 2026 scheme)")
    force_refresh: bool = Field(False, description="When true, forces re-evaluation across Stages 5-8")


@router.get(
    "/overview",
    summary="Retrieve consolidated Stage 5-8 curriculum analytics overview",
    description="Collects existing stored analysis results across Semantic Comparison, CRI, PCRA, and Bloom's Taxonomy.",
    status_code=status.HTTP_200_OK,
)
def get_analytics_overview_endpoint(
    base_doc_id: str = Query(..., description="Document ID for the baseline syllabus"),
    target_doc_id: str = Query(..., description="Document ID for the target syllabus"),
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Returns consolidated analytics strictly from existing stored Stage 5-8 records."""
    assert_doc_access(base_doc_id, current_user)
    assert_doc_access(target_doc_id, current_user)
    try:
        return get_integrated_analytics_overview(
            base_doc_id=base_doc_id,
            target_doc_id=target_doc_id,
        )
    except AnalyticsValidationError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve integrated analytics overview: {str(e)}",
        )


@router.post(
    "/analyze",
    summary="Run missing Stage 5-8 evaluations and return integrated overview",
    description="Executes only unanalyzed Stage 5-8 evaluations (or refreshes all if force_refresh=true) and returns the consolidated overview.",
    status_code=status.HTTP_200_OK,
)
def run_analytics_endpoint(
    payload: AnalyticsRunRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Orchestrates missing Stage 5-8 module evaluations and returns consolidated overview."""
    assert_doc_access(payload.base_doc_id, current_user)
    assert_doc_access(payload.target_doc_id, current_user)
    try:
        return run_missing_integrated_analytics(
            base_doc_id=payload.base_doc_id,
            target_doc_id=payload.target_doc_id,
            force_refresh=payload.force_refresh,
        )
    except AnalyticsValidationError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Integrated curriculum analytics execution failed: {str(e)}",
        )
