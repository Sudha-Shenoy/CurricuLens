"""
CurricuLens Stage 10: Comprehensive PDF Report Generation & Export API Routes
"""

from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.services.report_service import (
    generate_comprehensive_pdf_report,
    get_report_file_path,
    get_report_metadata,
    list_generated_reports,
    ReportGenerationError,
)
from app.services.auth_guard import (
    require_authenticated_user,
    assert_doc_access,
    assert_record_access,
    normalize_user_context,
)

router = APIRouter(
    prefix="/api/reports",
    tags=["PDF Report Generation (Stage 10)"],
    dependencies=[Depends(require_authenticated_user)],
)


class ReportGenerateRequest(BaseModel):
    base_doc_id: str = Field(..., description="Document ID for baseline syllabus")
    target_doc_id: str = Field(..., description="Document ID for target syllabus")
    include_stage5: bool = Field(True, description="Include Stage 5 Semantic Syllabus Comparison")
    include_stage6: bool = Field(True, description="Include Stage 6 Curriculum Readiness Index (CRI)")
    include_stage7: bool = Field(True, description="Include Stage 7 Predictive Curriculum Risk Assessment (PCRA)")
    include_stage8: bool = Field(True, description="Include Stage 8 Bloom's Taxonomy Evaluation")
    include_stage9: bool = Field(True, description="Include Stage 9 Integrated Analytics Synthesis")
    report_title: Optional[str] = Field(None, description="Optional custom academic report title")
    institution_name: Optional[str] = Field(None, description="Optional institution name for cover page")
    department_name: Optional[str] = Field(None, description="Optional department name for cover page")
    prepared_by: Optional[str] = Field(None, description="Optional committee or author attribution")
    auto_analyze_missing: bool = Field(False, description="When true, executes unanalyzed Stage 5-8 modules before exporting")


@router.post(
    "/generate",
    summary="Generate a comprehensive academic PDF report",
    description="Builds a polished ReportLab PDF report from stored Stage 5-9 analysis records and returns downloadable report metadata.",
    status_code=status.HTTP_200_OK,
)
def generate_report_endpoint(
    payload: ReportGenerateRequest,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Generates a unique downloadable PDF report on disk and returns report metadata."""
    assert_doc_access(payload.base_doc_id, current_user)
    assert_doc_access(payload.target_doc_id, current_user)
    user_ctx = normalize_user_context(current_user)
    owner_user_id = user_ctx.get("user_id") if user_ctx else None

    try:
        return generate_comprehensive_pdf_report(
            base_doc_id=payload.base_doc_id,
            target_doc_id=payload.target_doc_id,
            include_stage5=payload.include_stage5,
            include_stage6=payload.include_stage6,
            include_stage7=payload.include_stage7,
            include_stage8=payload.include_stage8,
            include_stage9=payload.include_stage9,
            report_title=payload.report_title,
            institution_name=payload.institution_name,
            department_name=payload.department_name,
            prepared_by=payload.prepared_by,
            auto_analyze_missing=payload.auto_analyze_missing,
            owner_user_id=owner_user_id,
        )
    except ReportGenerationError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate PDF curriculum report: {str(e)}",
        )


@router.get(
    "/download/{report_id_or_filename}",
    summary="Download generated PDF report",
    description="Streams the genuine generated PDF binary with application/pdf Content-Type.",
)
def download_report_endpoint(
    report_id_or_filename: str,
    current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Downloads a generated PDF report by report_id or filename after ownership & traversal checks."""
    pdf_path = get_report_file_path(report_id_or_filename)
    if not pdf_path or not pdf_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report '{report_id_or_filename}' not found.",
        )

    meta = get_report_metadata(report_id_or_filename) or get_report_metadata(pdf_path.name)
    if meta:
        assert_record_access(meta, current_user, not_found_detail=f"Report '{report_id_or_filename}' not found.")

    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=pdf_path.name,
        headers={
            "Content-Disposition": f'attachment; filename="{pdf_path.name}"',
            "Cache-Control": "no-store",
        },
    )


@router.get(
    "/list",
    summary="List previously generated PDF reports",
    description="Returns metadata for all generated PDF reports currently available on disk.",
)
def list_reports_endpoint(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    user_ctx = normalize_user_context(current_user)
    owner_user_id = user_ctx.get("user_id") if user_ctx else None
    reports = list_generated_reports(owner_user_id=owner_user_id)
    return {
        "success": True,
        "total": len(reports),
        "reports": reports,
    }
