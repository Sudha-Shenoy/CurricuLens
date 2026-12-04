"""
CurricuLens Stage 10: Comprehensive PDF Report Generation Service
Generates publication-grade academic PDF reports using ReportLab from actual
persisted Stage 5-9 analysis records and document store metadata.

Strictly enforces academic integrity:
- Never fabricates missing analysis values or coerces missing data to zero.
- Respects selective module inclusion flags (include_stage5 .. include_stage9).
- Dynamically constructs ReportLab vector charts from actual stored records.
- Preserves source page references, methodology disclosures, and statutory disclaimers.
"""

import json
import uuid
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List
from xml.sax.saxutils import escape as xml_escape

import pymupdf  # PyMuPDF - used to verify generated page count cleanly
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    KeepTogether,
    HRFlowable,
)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfgen import canvas
from reportlab.graphics.shapes import Drawing, Rect, String, Line
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.legends import Legend

from app.services.analytics_service import (
    get_integrated_analytics_overview,
    run_missing_integrated_analytics,
    AnalyticsValidationError,
)
from app.services.document_store import get_document
from app.services.semantic_matcher import get_active_matching_metadata
from app.services.storage_utils import (
    get_subdir,
    get_store_lock,
    is_valid_identifier,
    safe_resolve_child,
    atomic_write_json,
    safe_read_json,
)

REPORTS_DIR = get_subdir("reports")
REPORT_META_INDEX = REPORTS_DIR / "_reports_index.json"


def reload_storage_paths() -> None:
    """Refreshes REPORTS_DIR and REPORT_META_INDEX from current CURRICULENS_DATA_DIR."""
    global REPORTS_DIR, REPORT_META_INDEX
    with get_store_lock("reports"):
        REPORTS_DIR = get_subdir("reports")
        REPORT_META_INDEX = REPORTS_DIR / "_reports_index.json"

# Palette aligned with CurricuLens visual identity (Navy, Blue, Indigo, Slate)
COLOR_NAVY = colors.HexColor("#0F172A")
COLOR_INDIGO = colors.HexColor("#4F46E5")
COLOR_BLUE = colors.HexColor("#2563EB")
COLOR_LIGHT_BLUE = colors.HexColor("#EFF6FF")
COLOR_BORDER = colors.HexColor("#CBD5E1")
COLOR_BG_ALT = colors.HexColor("#F8FAFC")
COLOR_TEXT = colors.HexColor("#1E293B")
COLOR_MUTED = colors.HexColor("#64748B")
COLOR_GREEN = colors.HexColor("#059669")
COLOR_LIGHT_GREEN = colors.HexColor("#ECFDF5")
COLOR_AMBER = colors.HexColor("#D97706")
COLOR_LIGHT_AMBER = colors.HexColor("#FFFBEB")
COLOR_RED = colors.HexColor("#DC2626")
COLOR_LIGHT_RED = colors.HexColor("#FEF2F2")


class ReportGenerationError(Exception):
    """Raised for validation or generation errors in PDF reporting."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


class _ReportDocTemplate(SimpleDocTemplate):
    """Custom SimpleDocTemplate that registers H1 chapters with real page numbers in TableOfContents."""

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name == "H1":
            text = " ".join(flowable.getPlainText().split())
            if text:
                self.notify("TOCEntry", (0, text, self.page))


class _NumberedReportCanvas(canvas.Canvas):
    """Two-pass ReportLab canvas adding crisp running headers, footers, and Page X of Y."""

    def __init__(self, *args, **kwargs):
        self._report_title = kwargs.pop("report_title", "CurricuLens Evaluation Report")
        self._generated_label = kwargs.pop("generated_label", "")
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(num_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, page_count: int):
        page_num = self._pageNumber
        width, height = A4
        if page_num == 1:
            # Clean minimal footer on Cover Page
            self.saveState()
            self.setStrokeColor(COLOR_BORDER)
            self.setLineWidth(0.5)
            self.line(48, 42, width - 48, 42)
            self.setFont("Helvetica", 8)
            self.setFillColor(COLOR_MUTED)
            self.drawString(48, 28, "CurricuLens • AI-Powered Curriculum Intelligence & Syllabus Evaluation System")
            self.drawRightString(width - 48, 28, f"Page 1 of {page_count}")
            self.restoreState()
            return

        self.saveState()
        # Running Header
        self.setFont("Helvetica-Bold", 8.5)
        self.setFillColor(COLOR_INDIGO)
        self.drawString(48, height - 34, "CurricuLens Analytics Report")
        self.setFont("Helvetica", 8)
        self.setFillColor(COLOR_MUTED)
        short_title = (self._report_title[:62] + "...") if len(self._report_title) > 65 else self._report_title
        self.drawRightString(width - 48, height - 34, short_title)
        self.setStrokeColor(COLOR_BORDER)
        self.setLineWidth(0.5)
        self.line(48, height - 40, width - 48, height - 40)

        # Running Footer
        self.line(48, 42, width - 48, 42)
        self.setFont("Helvetica", 8)
        self.setFillColor(COLOR_MUTED)
        self.drawString(48, 28, f"Advisory Decision-Support Document • Generated {self._generated_label}")
        self.drawRightString(width - 48, 28, f"Page {page_num} of {page_count}")
        self.restoreState()


def _safe_text(val: Any, default: str = "Not Available") -> str:
    """Safely XML-escapes arbitrary text for ReportLab Paragraph."""
    if val is None:
        return xml_escape(default)
    return xml_escape(str(val))


def _build_styles() -> Dict[str, ParagraphStyle]:
    """Builds typography stylesheet consistent across the PDF report."""
    base = getSampleStyleSheet()
    return {
        "cover_brand": ParagraphStyle(
            "CoverBrand", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=14, textColor=COLOR_INDIGO, spaceAfter=4
        ),
        "cover_sys": ParagraphStyle(
            "CoverSys", parent=base["Normal"], fontName="Helvetica", fontSize=10.5, textColor=COLOR_MUTED, spaceAfter=18
        ),
        "cover_title": ParagraphStyle(
            "CoverTitle", parent=base["Title"], fontName="Helvetica-Bold", fontSize=24, leading=30, textColor=COLOR_NAVY, alignment=TA_LEFT, spaceAfter=12
        ),
        "cover_sub": ParagraphStyle(
            "CoverSub", parent=base["Normal"], fontName="Helvetica", fontSize=11.5, leading=16, textColor=COLOR_TEXT, spaceAfter=20
        ),
        "h1": ParagraphStyle(
            "H1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=15, leading=20, textColor=COLOR_NAVY, spaceBefore=10, spaceAfter=6
        ),
        "h1_notoc": ParagraphStyle(
            "H1NoToc", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=15, leading=20, textColor=COLOR_NAVY, spaceBefore=10, spaceAfter=6
        ),
        "h2": ParagraphStyle(
            "H2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=COLOR_INDIGO, spaceBefore=10, spaceAfter=5
        ),
        "body": ParagraphStyle(
            "Body", parent=base["Normal"], fontName="Helvetica", fontSize=9.5, leading=14, textColor=COLOR_TEXT, alignment=TA_JUSTIFY, spaceAfter=6
        ),
        "body_left": ParagraphStyle(
            "BodyLeft", parent=base["Normal"], fontName="Helvetica", fontSize=9.5, leading=13.5, textColor=COLOR_TEXT, alignment=TA_LEFT, spaceAfter=5
        ),
        "bullet": ParagraphStyle(
            "Bullet", parent=base["Normal"], fontName="Helvetica", fontSize=9.3, leading=13.5, textColor=COLOR_TEXT, leftIndent=14, firstLineIndent=-8, spaceAfter=4
        ),
        "tbl_hdr": ParagraphStyle(
            "TblHdr", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=colors.white
        ),
        "tbl_cell": ParagraphStyle(
            "TblCell", parent=base["Normal"], fontName="Helvetica", fontSize=8.3, leading=11, textColor=COLOR_TEXT
        ),
        "tbl_cell_bold": ParagraphStyle(
            "TblCellBold", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8.3, leading=11, textColor=COLOR_NAVY
        ),
        "callout": ParagraphStyle(
            "Callout", parent=base["Normal"], fontName="Helvetica", fontSize=8.6, leading=12.5, textColor=COLOR_TEXT
        ),
        "caption": ParagraphStyle(
            "Caption", parent=base["Normal"], fontName="Helvetica-Oblique", fontSize=8, leading=11, textColor=COLOR_MUTED, alignment=TA_CENTER, spaceAfter=8
        ),
    }


def _styled_table(rows: List[List[Any]], col_widths: List[float], styles: Dict[str, ParagraphStyle], header_bg=COLOR_NAVY) -> Table:
    """Builds a wrapped, overflow-safe Platypus Table with repeating headers."""
    formatted_rows = []
    for r_idx, row in enumerate(rows):
        new_row = []
        for cell in row:
            if isinstance(cell, Paragraph):
                new_row.append(cell)
            else:
                st = styles["tbl_hdr"] if r_idx == 0 else styles["tbl_cell"]
                new_row.append(Paragraph(_safe_text(cell, "—"), st))
        formatted_rows.append(new_row)

    tbl = Table(formatted_rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), header_bg),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COLOR_BG_ALT]),
            ("GRID", (0, 0), (-1, -1), 0.45, COLOR_BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ])
    )
    return tbl


def _callout_box(title: str, body: str, styles: Dict[str, ParagraphStyle], bg=COLOR_LIGHT_BLUE, border=COLOR_BLUE, title_color=COLOR_BLUE) -> Table:
    """Renders a clean highlighted academic notice or missing-analysis box."""
    content = Paragraph(
        f"<font color='{title_color.hexval()}'><b>{_safe_text(title)}</b></font><br/>{_safe_text(body)}",
        styles["callout"],
    )
    tbl = Table([[content]], colWidths=[499])
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg),
            ("BOX", (0, 0), (-1, -1), 0.8, border),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ])
    )
    return tbl


def _section_heading(num_str: str, title: str, styles: Dict[str, ParagraphStyle], add_to_toc: bool = True) -> List[Any]:
    heading_style = styles["h1"] if add_to_toc else styles["h1_notoc"]
    return [
        Paragraph(f"{_safe_text(num_str)} {_safe_text(title)}".strip(), heading_style),
        HRFlowable(width="100%", thickness=1.0, color=COLOR_INDIGO, spaceBefore=0, spaceAfter=8),
    ]


def _make_bar_chart(
    categories: List[str],
    series_data: List[List[float]],
    series_names: List[str],
    series_colors: List[Any],
    y_max: Optional[float] = None,
    width: int = 475,
    height: int = 185,
) -> Drawing:
    """Generates a clean vector VerticalBarChart inside a ReportLab Drawing."""
    d = Drawing(width, height)
    bc = VerticalBarChart()
    bc.x = 45
    bc.y = 38
    bc.width = width - 70
    bc.height = height - 72
    bc.data = series_data
    bc.categoryAxis.categoryNames = categories
    bc.categoryAxis.labels.boxAnchor = "n"
    bc.categoryAxis.labels.dy = -4
    bc.categoryAxis.labels.fontName = "Helvetica"
    bc.categoryAxis.labels.fontSize = 7.5
    bc.categoryAxis.labels.fillColor = COLOR_TEXT
    bc.strokeColor = COLOR_BORDER

    flat_vals = [v for s in series_data for v in s if v is not None]
    max_v = max(flat_vals) if flat_vals else 10
    if y_max is not None:
        bc.valueAxis.valueMax = y_max
    else:
        bc.valueAxis.valueMax = max(5, round(max_v * 1.2 + 0.5))
    bc.valueAxis.valueMin = 0
    bc.valueAxis.labels.fontName = "Helvetica"
    bc.valueAxis.labels.fontSize = 7.5
    bc.valueAxis.labels.fillColor = COLOR_MUTED
    bc.valueAxis.gridStrokeColor = colors.HexColor("#E2E8F0")
    bc.valueAxis.visibleGrid = True
    bc.groupSpacing = 12
    bc.barSpacing = 2.5

    for i, col in enumerate(series_colors):
        if i < len(series_data):
            bc.bars[i].fillColor = col
            bc.bars[i].strokeColor = col

    d.add(bc)

    # Legend at top
    if series_names:
        leg = Legend()
        leg.x = 50
        leg.y = height - 10
        leg.fontName = "Helvetica"
        leg.fontSize = 8
        leg.dx = 8
        leg.dy = 8
        leg.deltax = 135
        leg.dxTextSpace = 6
        leg.alignment = "right"
        leg.columnMaximum = 1
        leg.colorNamePairs = [
            (series_colors[i], series_names[i])
            for i in range(min(len(series_names), len(series_colors)))
        ]
        d.add(leg)

    return d


def _load_report_index() -> List[Dict[str, Any]]:
    with get_store_lock("reports"):
        data = safe_read_json(REPORT_META_INDEX, store_label="ReportService")
        return data if isinstance(data, list) else []


def _save_report_metadata(meta: Dict[str, Any]) -> None:
    with get_store_lock("reports"):
        items = _load_report_index()
        items.insert(0, meta)
        items = items[:100]
        try:
            atomic_write_json(REPORT_META_INDEX, items)
        except Exception as e:
            print(f"[ReportService] Warning: Failed to persist report metadata index: {e}")


def list_generated_reports(owner_user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Lists generated reports whose PDF files still exist on disk (optionally scoped by owner)."""
    items = _load_report_index()
    valid = []
    for item in items:
        fname = item.get("filename")
        if not fname:
            continue
        candidate = safe_resolve_child(REPORTS_DIR, fname)
        if not candidate or not candidate.exists():
            continue
        rec_owner = item.get("owner_user_id")
        if owner_user_id is not None and rec_owner is not None and rec_owner != owner_user_id:
            continue
        valid.append(item)
    return valid


def get_report_metadata(report_id_or_filename: str) -> Optional[Dict[str, Any]]:
    """Returns metadata entry matching report_id or filename, if tracked."""
    if not is_valid_identifier(report_id_or_filename):
        return None
    for item in _load_report_index():
        if item.get("report_id") == report_id_or_filename or item.get("filename") == report_id_or_filename:
            return item
    return None


def get_report_file_path(report_id_or_filename: str) -> Optional[Path]:
    """Resolves a generated PDF path strictly within REPORTS_DIR without allowing path traversal."""
    if not report_id_or_filename or not is_valid_identifier(report_id_or_filename):
        return None
    root_dir = REPORTS_DIR.resolve()
    direct = safe_resolve_child(root_dir, report_id_or_filename)
    if direct and direct.exists() and direct.suffix.lower() == ".pdf":
        return direct

    for item in _load_report_index():
        if item.get("report_id") == report_id_or_filename:
            candidate = safe_resolve_child(root_dir, item.get("filename", ""))
            if candidate and candidate.exists() and candidate.suffix.lower() == ".pdf":
                return candidate
    return None


# ---------------------------------------------------------------------------
# Main PDF Report Builder
# ---------------------------------------------------------------------------

def generate_comprehensive_pdf_report(
    base_doc_id: str,
    target_doc_id: str,
    include_stage5: bool = True,
    include_stage6: bool = True,
    include_stage7: bool = True,
    include_stage8: bool = True,
    include_stage9: bool = True,
    report_title: Optional[str] = None,
    institution_name: Optional[str] = None,
    department_name: Optional[str] = None,
    prepared_by: Optional[str] = None,
    auto_analyze_missing: bool = False,
    owner_user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generates a comprehensive academic PDF report combining selected Stages 5-9
    from actual stored CurricuLens analysis results.
    """
    if not any([include_stage5, include_stage6, include_stage7, include_stage8, include_stage9]):
        raise ReportGenerationError("At least one analytical module must be selected for report generation.", status_code=400)

    try:
        if auto_analyze_missing:
            overview = run_missing_integrated_analytics(base_doc_id=base_doc_id, target_doc_id=target_doc_id)
        else:
            overview = get_integrated_analytics_overview(base_doc_id=base_doc_id, target_doc_id=target_doc_id)
    except AnalyticsValidationError as e:
        raise ReportGenerationError(str(e), status_code=e.status_code)

    base_raw_doc = get_document(base_doc_id) or {}
    target_raw_doc = get_document(target_doc_id) or {}

    base_meta = overview["documents"]["baseline"]
    target_meta = overview["documents"]["target"]
    kpis = overview["kpis"]
    s5 = overview["stage5_semantic_comparison"]
    s6 = overview["stage6_cri"]
    s7 = overview["stage7_pcra"]
    s8 = overview["stage8_blooms"]
    evolution = overview["curriculum_evolution"]
    avail = overview["data_availability"]

    matching_engine = (s5.get("matching_engine") if isinstance(s5, dict) else None) or get_active_matching_metadata()
    neural_used = bool(matching_engine.get("neural_embeddings_used"))

    def _fmt_point_change_from_reduction(reduction_val: Any) -> str:
        if reduction_val is None:
            return "N/A"
        val = float(reduction_val)
        if abs(val) < 1e-9:
            return "0.0%"
        return f"{-val:+.1f}%"

    now_utc = datetime.now(timezone.utc)
    ts_slug = now_utc.strftime("%Y%m%d_%H%M%S")
    short_uid = uuid.uuid4().hex[:6]
    report_id = f"rep_{ts_slug}_{short_uid}"
    pdf_filename = f"CurricuLens_Report_{ts_slug}_{short_uid}.pdf"
    pdf_path = REPORTS_DIR / pdf_filename

    effective_title = (report_title or "").strip() or "Comprehensive Curriculum Intelligence & Cross-Version Evaluation Report"
    generated_display = now_utc.strftime("%d %b %Y, %H:%M UTC")

    styles = _build_styles()
    story: List[Any] = []

    sections_included = {
        "stage5": include_stage5,
        "stage6": include_stage6,
        "stage7": include_stage7,
        "stage8": include_stage8,
        "stage9": include_stage9,
    }

    missing_analyses: List[str] = []
    if include_stage5 and not s5.get("available"):
        missing_analyses.append("Semantic Syllabus Comparison (Not Analyzed)")
    if include_stage6 and avail.get("stage6_cri") != "complete":
        missing_analyses.append(f"Curriculum Readiness Index ({avail.get('stage6_cri', 'unknown').replace('_', ' ').title()})")
    if include_stage7 and avail.get("stage7_pcra") != "complete":
        missing_analyses.append(f"Predictive Curriculum Risk Assessment ({avail.get('stage7_pcra', 'unknown').replace('_', ' ').title()})")
    if include_stage8 and avail.get("stage8_blooms") != "complete":
        missing_analyses.append(f"Bloom's Taxonomy Evaluation ({avail.get('stage8_blooms', 'unknown').replace('_', ' ').title()})")

    # =========================================================================
    # 1. COVER PAGE
    # =========================================================================
    # Vector logo badge + branding header
    logo = Drawing(499, 44)
    logo.add(Rect(0, 8, 30, 30, rx=6, ry=6, fillColor=COLOR_INDIGO, strokeColor=COLOR_INDIGO))
    logo.add(String(8, 19, "CL", fontName="Helvetica-Bold", fontSize=12, fillColor=colors.white))
    logo.add(String(40, 24, "CurricuLens", fontName="Helvetica-Bold", fontSize=15, fillColor=COLOR_NAVY))
    logo.add(String(40, 10, "AI-Powered Curriculum Intelligence & Syllabus Evaluation System", fontName="Helvetica", fontSize=9.5, fillColor=COLOR_MUTED))
    story.append(logo)
    story.append(HRFlowable(width="100%", thickness=2.0, color=COLOR_INDIGO, spaceBefore=6, spaceAfter=28))

    story.append(Paragraph(_safe_text(effective_title), styles["cover_title"]))
    story.append(
        Paragraph(
            f"Comparative Academic Audit of <b>{_safe_text(base_meta['filename'])}</b> ({_safe_text(base_meta['scheme_label'])}) "
            f"versus <b>{_safe_text(target_meta['filename'])}</b> ({_safe_text(target_meta['scheme_label'])}).",
            styles["cover_sub"],
        )
    )
    story.append(Spacer(1, 14))

    cover_rows = [
        ["Report Metadata", "Details"],
        ["Baseline Syllabus (v1)", f"{base_meta['filename']} ({base_meta['scheme_label']}, ID: {base_doc_id})"],
        ["Target Syllabus (v2)", f"{target_meta['filename']} ({target_meta['scheme_label']}, ID: {target_doc_id})"],
        ["Report Identifier", report_id],
        ["Generation Date", generated_display],
        ["Included Modules", ", ".join([
            name for flag, name in [
                (include_stage5, "Semantic Syllabus Comparison"),
                (include_stage6, "Curriculum Readiness Index"),
                (include_stage7, "Predictive Risk Assessment"),
                (include_stage8, "Bloom's Taxonomy Evaluation"),
                (include_stage9, "Integrated Curriculum Analytics"),
            ] if flag
        ])],
    ]
    if institution_name:
        cover_rows.append(["Institution", institution_name.strip()])
    if department_name:
        cover_rows.append(["Department / School", department_name.strip()])
    if prepared_by:
        cover_rows.append(["Prepared For / By", prepared_by.strip()])

    story.append(_styled_table(cover_rows, [155, 344], styles, header_bg=COLOR_INDIGO))
    story.append(Spacer(1, 22))

    # Data Availability Snapshot on Cover
    avail_rows = [
        ["Analytical Module", "Included in Report", "Stored Analysis Status"],
        ["Semantic Syllabus Comparison", "Yes" if include_stage5 else "Excluded", avail.get("stage5_semantic_comparison", "unknown").replace("_", " ").title()],
        ["Curriculum Readiness Index (CRI)", "Yes" if include_stage6 else "Excluded", avail.get("stage6_cri", "unknown").replace("_", " ").title()],
        ["Predictive Curriculum Risk Assessment (PCRA)", "Yes" if include_stage7 else "Excluded", avail.get("stage7_pcra", "unknown").replace("_", " ").title()],
        ["Bloom's Taxonomy Evaluation", "Yes" if include_stage8 else "Excluded", avail.get("stage8_blooms", "unknown").replace("_", " ").title()],
        ["Integrated Curriculum Analytics", "Yes" if include_stage9 else "Excluded", overview.get("overall_status", "unknown").replace("_", " ").title()],
    ]
    story.append(_styled_table(avail_rows, [235, 114, 150], styles, header_bg=COLOR_NAVY))
    story.append(Spacer(1, 24))
    story.append(
        _callout_box(
            "Academic Integrity & Decision-Support Notice",
            "All quantitative metrics, topic alignments, readiness indices, curriculum risks, and Bloom's cognitive classifications in this report are retrieved from CurricuLens stored evaluations. Outputs represent analytical decision-support recommendations for Board of Studies and faculty review, and do not constitute official VTU, NBA, or NAAC accreditation rulings.",
            styles,
        )
    )
    story.append(PageBreak())

    # =========================================================================
    # TABLE OF CONTENTS (Dynamic multi-pass page numbers) & 1. EXECUTIVE SUMMARY
    # =========================================================================
    story.extend(_section_heading("", "Table of Contents", styles, add_to_toc=False))
    toc = TableOfContents()
    toc.dotsMinLevel = 1
    toc.levelStyles = [
        ParagraphStyle(
            name="TOCHeading0",
            fontName="Helvetica-Bold",
            fontSize=9.3,
            leading=14,
            textColor=COLOR_NAVY,
            leftIndent=2,
            firstLineIndent=0,
            spaceBefore=1,
            spaceAfter=1,
        ),
    ]
    toc.tableStyle = TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, COLOR_BG_ALT]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, COLOR_BORDER),
        ("BOX", (0, 0), (-1, -1), 0.6, COLOR_BORDER),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
    ])
    story.append(toc)
    story.append(Spacer(1, 16))

    # Reset dynamic section counter starting at 1 for Executive Summary (after Cover Page)
    cur_sec = 1
    story.extend(_section_heading(f"{cur_sec}.", "Executive Summary", styles))
    story.append(
        Paragraph(
            f"This report presents an automated, evidence-traceable curriculum comparison between baseline syllabus "
            f"<b>{_safe_text(base_meta['filename'])}</b> ({_safe_text(base_meta['scheme_label'])}) and target syllabus "
            f"<b>{_safe_text(target_meta['filename'])}</b> ({_safe_text(target_meta['scheme_label'])}). "
            f"The evaluation synthesizes academic structure, semantic topic evolution, curriculum readiness, structural risk profiles, "
            f"and Revised Bloom's Taxonomy learning outcome rigor to assist faculty committees during curriculum revision.",
            styles["body"],
        )
    )

    if missing_analyses:
        story.append(
            _callout_box(
                "Partial Analysis Notice",
                "The following selected modules do not yet have complete stored analysis records for this document pair: "
                + "; ".join(missing_analyses)
                + ". Unanalyzed metrics are explicitly reported as unavailable rather than fabricated.",
                styles,
                bg=COLOR_LIGHT_AMBER,
                border=COLOR_AMBER,
                title_color=COLOR_AMBER,
            )
        )
        story.append(Spacer(1, 8))

    exec_bullets = []
    if base_meta.get("is_structured") and target_meta.get("is_structured"):
        exec_bullets.append(
            f"<b>Structural Scope:</b> Subjects evolved from {base_meta['total_subjects']} to {target_meta['total_subjects']} "
            f"({target_meta['total_subjects'] - base_meta['total_subjects']:+d}), Course Outcomes from {base_meta['total_course_outcomes']} to "
            f"{target_meta['total_course_outcomes']} ({target_meta['total_course_outcomes'] - base_meta['total_course_outcomes']:+d}), "
            f"and extracted topics from {base_meta['total_topics']} to {target_meta['total_topics']} ({target_meta['total_topics'] - base_meta['total_topics']:+d})."
        )
    if include_stage5 and s5.get("available"):
        st5 = s5["statistics"]
        exec_bullets.append(
            f"<b>Semantic Evolution:</b> {st5['aligned_subjects_count']} canonical subject pairs aligned, "
            f"{st5['added_subjects_count']} newly introduced subjects, and {st5['removed_subjects_count']} phased-out subjects across "
            f"{st5['total_topics_analyzed']} analyzed topic records ({st5['unchanged_topics']} unchanged, {st5['modified_topics']} modified, "
            f"{st5['added_topics']} added, {st5['removed_topics']} removed, {st5['needs_review_topics']} needing manual review)."
        )
    if include_stage6 and s6.get("base_available") and s6.get("target_available"):
        exec_bullets.append(
            f"<b>Curriculum Readiness (CRI):</b> Overall CRI shifted from {s6['baseline']['cri_score']} ({s6['baseline']['band']}) "
            f"to {s6['target']['cri_score']} ({s6['target']['band']}), a change of {s6['overall_delta']:+.2f} points."
        )
    if include_stage7 and s7.get("comparison_available"):
        c7 = s7["comparison"]
        unconf_cnt = s7["target"].get("unconfirmed_findings_count", 0)
        unconf_pts = s7["target"].get("unconfirmed_review_points", 0)
        if unconf_cnt == 0:
            target_risk_phrase = (
                f"{s7['target']['confirmed_risks']} confirmed target risks, "
                f"{s7['target']['confirmed_risk_points']} points, and 0 unconfirmed findings"
            )
        else:
            target_risk_phrase = (
                f"{s7['target']['confirmed_risks']} confirmed target risks ({s7['target']['confirmed_risk_points']} pts) "
                f"and {unconf_cnt} unconfirmed finding(s) ({unconf_pts} pts; "
                f"{s7['target']['total_risks']} observed / {s7['target']['total_risk_points']} pts total)"
            )
        gross_chg_str = _fmt_point_change_from_reduction(c7.get("risk_reduction_pct", 0.0))
        exec_bullets.append(
            f"<b>Predictive Risk Posture (PCRA):</b> Baseline identified {s7['baseline']['total_risks']} risks "
            f"({s7['baseline']['total_risk_points']} pts) versus {target_risk_phrase} "
            f"({gross_chg_str} gross confirmed risk-point change). Baseline breakdown: "
            f"{c7['resolved_risks_count']} ({c7.get('resolved_points', 0)} pts) resolved with evidence, "
            f"{c7['persistent_risks_count']} ({c7.get('persistent_points', 0)} pts) persistent across schemes, "
            f"and {c7['no_longer_assessable_count']} ({c7.get('no_longer_assessable_points', 0)} pts) no longer assessable "
            f"due to phased-out courses (not counted as evidenced remediation), with "
            f"{c7['newly_detected_risks_count']} ({c7.get('newly_detected_points', 0)} pts) newly detected confirmed target risks."
        )
    if include_stage8 and s8.get("base_available") and s8.get("target_available"):
        exec_bullets.append(
            f"<b>Cognitive Rigor (Bloom's Taxonomy):</b> Higher-Order Thinking Skills (HOTS, L3–L6) shifted from "
            f"{s8['baseline']['hots_percentage']}% to {s8['target']['hots_percentage']}% ({s8['hots_shift_percentage']:+.1f}% pts), "
            f"and average cognitive level moved from L{s8['baseline']['average_cognitive_level']} to L{s8['target']['average_cognitive_level']}."
        )

    for b in exec_bullets:
        story.append(Paragraph(f"• &nbsp; {b}", styles["bullet"]))

    # =========================================================================
    # 3. DOCUMENT INVENTORY
    # =========================================================================
    cur_sec += 1
    story.append(Spacer(1, 10))
    story.extend(_section_heading(f"{cur_sec}.", "Document Inventory & Structural Comparison", styles))

    def _fmt_num(val):
        return str(val) if val is not None else "Not Structured"

    def _fmt_delta(a, b):
        if a is None or b is None:
            return "N/A"
        d = b - a
        return f"+{d}" if d > 0 else str(d)

    inv_rows = [
        ["Inventory Metric", f"Baseline ({base_meta['scheme_label']})", f"Target ({target_meta['scheme_label']})", "Difference"],
        ["Filename", base_meta["filename"], target_meta["filename"], "—"],
        ["Total PDF Pages", _fmt_num(base_meta.get("total_pages")), _fmt_num(target_meta.get("total_pages")), _fmt_delta(base_meta.get("total_pages"), target_meta.get("total_pages"))],
        ["Subjects Identified", _fmt_num(base_meta.get("total_subjects")), _fmt_num(target_meta.get("total_subjects")), _fmt_delta(base_meta.get("total_subjects"), target_meta.get("total_subjects"))],
        ["Academic Units", _fmt_num(base_meta.get("total_units")), _fmt_num(target_meta.get("total_units")), _fmt_delta(base_meta.get("total_units"), target_meta.get("total_units"))],
        ["Extracted Topics", _fmt_num(base_meta.get("total_topics")), _fmt_num(target_meta.get("total_topics")), _fmt_delta(base_meta.get("total_topics"), target_meta.get("total_topics"))],
        ["Course Outcomes (COs)", _fmt_num(base_meta.get("total_course_outcomes")), _fmt_num(target_meta.get("total_course_outcomes")), _fmt_delta(base_meta.get("total_course_outcomes"), target_meta.get("total_course_outcomes"))],
    ]
    story.append(_styled_table(inv_rows, [145, 135, 135, 84], styles))
    story.append(Spacer(1, 10))

    # Subject lists for Baseline and Target
    for ver_title, meta_obj in [("Baseline Subject Inventory", base_meta), ("Target Subject Inventory", target_meta)]:
        subs = meta_obj.get("subjects") or []
        if subs:
            story.append(Paragraph(f"{ver_title} ({meta_obj['filename']})", styles["h2"]))
            s_rows = [["Code", "Subject Title", "Credits", "Units", "Topics", "COs", "Page"]]
            for s in subs:
                s_rows.append([
                    s.get("subject_code", "N/A"),
                    s.get("subject_title", "Untitled"),
                    s.get("credits") or "—",
                    str(s.get("unit_count", 0)),
                    str(s.get("topic_count", 0)),
                    str(s.get("co_count", 0)),
                    f"p. {s.get('source_page')}" if s.get("source_page") else "—",
                ])
            story.append(_styled_table(s_rows, [65, 224, 45, 40, 45, 40, 40], styles, header_bg=COLOR_INDIGO))
            story.append(Spacer(1, 8))

    # =========================================================================
    # SEMANTIC SYLLABUS COMPARISON
    # =========================================================================
    if include_stage5:
        cur_sec += 1
        story.append(PageBreak())
        story.extend(_section_heading(f"{cur_sec}.", "Semantic Syllabus Comparison", styles))
        if not s5.get("available"):
            story.append(_callout_box("Semantic Comparison Not Generated", s5.get("message") or "Run Semantic Syllabus Comparison to populate this section.", styles, bg=COLOR_LIGHT_AMBER, border=COLOR_AMBER, title_color=COLOR_AMBER))
        else:
            st5 = s5["statistics"]
            sim_metric_label = "cosine" if neural_used else "lexical-semantic"
            s5_rows = [
                ["Comparison Dimension", "Value", "Description"],
                ["Aligned Subjects", str(st5["aligned_subjects_count"]), "Matched canonical subject pairs across baseline and target"],
                ["Newly Introduced Subjects", str(st5["added_subjects_count"]), "Courses present only in the target syllabus"],
                ["Phased-Out Subjects", str(st5["removed_subjects_count"]), "Baseline courses discontinued in the target syllabus"],
                ["Ambiguous Subject Candidates", str(st5["ambiguous_subjects_count"]), "Candidate pairs flagged for committee disambiguation"],
                ["Total Topic Records Analyzed", str(st5["total_topics_analyzed"]), "All aligned, added, and removed topic comparisons"],
                ["Unchanged Topics", str(st5["unchanged_topics"]), f"High {sim_metric_label} similarity (>= 0.82 threshold)"],
                ["Modified Topics", str(st5["modified_topics"]), "Substantially revised wording or scope (0.60 – 0.82)"],
                ["Added Topics", str(st5["added_topics"]), "Newly introduced topics across aligned and new courses"],
                ["Removed Topics", str(st5["removed_topics"]), "Discontinued topics across aligned and phased-out courses"],
                ["Topics Requiring Manual Review", str(st5["needs_review_topics"]), "Borderline similarity (0.45 – 0.60) requiring review"],
            ]
            story.append(_styled_table(s5_rows, [175, 70, 254], styles))
            story.append(Spacer(1, 10))

            # Vector Bar Chart: Topic Distribution
            chart5 = _make_bar_chart(
                categories=["Unchanged", "Modified", "Added", "Removed", "Needs Review"],
                series_data=[[st5["unchanged_topics"], st5["modified_topics"], st5["added_topics"], st5["removed_topics"], st5["needs_review_topics"]]],
                series_names=["Topic Count"],
                series_colors=[COLOR_BLUE],
            )
            story.append(KeepTogether([chart5, Paragraph(f"Figure {cur_sec}.1: Distribution of semantic topic classifications.", styles["caption"])]))

            # Canonical Aligned Subjects Table
            aligned_list = s5.get("aligned_subjects") or []
            if aligned_list:
                story.append(Paragraph("Canonical Subject Alignment Summary", styles["h2"]))
                a_rows = [["Base -> Target", "Subject Title", "Method", "Conf.", "Topic Breakdown"]]
                for p in aligned_list:
                    a_rows.append([
                        f"{p.get('base_subject_code')} -> {p.get('target_subject_code')}",
                        p.get("target_subject_title") or p.get("base_subject_title") or "—",
                        p.get("alignment_method", "—"),
                        f"{round((p.get('alignment_confidence') or 0) * 100)}%" if p.get("alignment_confidence") is not None else "—",
                        f"{p['unchanged_topics']} unch, {p['modified_topics']} mod, +{p['added_topics']} add, -{p['removed_topics']} rem, {p['needs_review_topics']} rev",
                    ])
                story.append(_styled_table(a_rows, [95, 135, 95, 42, 132], styles, header_bg=COLOR_INDIGO))
                story.append(Spacer(1, 8))

            # Newly Introduced & Phased-out Lists
            added_subs = s5.get("newly_introduced_subjects") or []
            if added_subs:
                story.append(Paragraph("Newly Introduced Subjects in Target Syllabus", styles["h2"]))
                add_rows = [["Code", "Subject Title", "Credits", "Topics", "Page"]]
                for sub in added_subs:
                    add_rows.append([sub.get("subject_code"), sub.get("subject_title"), sub.get("credits") or "—", str(sub.get("total_topics", 0)), f"p. {sub.get('source_page')}" if sub.get("source_page") else "—"])
                story.append(_styled_table(add_rows, [75, 274, 50, 50, 50], styles))
                story.append(Spacer(1, 6))

            rem_subs = s5.get("phased_out_subjects") or []
            if rem_subs:
                story.append(Paragraph("Phased-Out Subjects from Baseline Syllabus", styles["h2"]))
                rem_rows = [["Code", "Subject Title", "Credits", "Topics", "Page"]]
                for sub in rem_subs:
                    rem_rows.append([sub.get("subject_code"), sub.get("subject_title"), sub.get("credits") or "—", str(sub.get("total_topics", 0)), f"p. {sub.get('source_page')}" if sub.get("source_page") else "—"])
                story.append(_styled_table(rem_rows, [75, 274, 50, 50, 50], styles))

    # =========================================================================
    # CURRICULUM READINESS INDEX (CRI)
    # =========================================================================
    if include_stage6:
        cur_sec += 1
        story.append(PageBreak())
        story.extend(_section_heading(f"{cur_sec}.", "Curriculum Readiness Index (CRI)", styles))
        if not s6.get("available"):
            story.append(_callout_box("Curriculum Readiness Index Not Generated", s6.get("message") or "Evaluate CRI for the selected documents to populate this section.", styles, bg=COLOR_LIGHT_AMBER, border=COLOR_AMBER, title_color=COLOR_AMBER))
        else:
            b6 = s6.get("baseline")
            t6 = s6.get("target")
            cri_head_rows = [
                ["Readiness Summary Metric", f"Baseline ({base_meta['scheme_label']})", f"Target ({target_meta['scheme_label']})", "Delta"],
                [
                    "Overall CRI Score (/100)",
                    f"{b6['cri_score']} ({b6['band']})" if b6 else "Not Analyzed",
                    f"{t6['cri_score']} ({t6['band']})" if t6 else "Not Analyzed",
                    f"{s6['overall_delta']:+.2f} pts" if s6.get("overall_delta") is not None else "N/A",
                ],
                [
                    "Evidence Coverage",
                    f"{b6['evidence_coverage']}%" if b6 else "Not Analyzed",
                    f"{t6['evidence_coverage']}%" if t6 else "Not Analyzed",
                    "—",
                ],
            ]
            story.append(_styled_table(cri_head_rows, [155, 130, 130, 84], styles))
            story.append(Spacer(1, 5))

            # 6-Dimension Comparison Table
            dims = s6.get("dimensions_comparison") or []
            d_rows = [["CRI Dimension", "Weight", "Baseline", "Target", "Delta"]]
            cat_labels, b_vals, t_vals = [], [], []
            for d in dims:
                w_str = f"{round((d.get('nominal_weight') or 0) * 100)}%"
                b_str = f"{d['base_score']} ({d['base_band']})" if d.get("base_score") is not None else "Not Analyzed"
                t_str = f"{d['target_score']} ({d['target_band']})" if d.get("target_score") is not None else "Not Analyzed"
                dl_str = f"{d['delta']:+.2f}" if d.get("delta") is not None else "N/A"
                d_rows.append([d["name"], w_str, b_str, t_str, dl_str])
                short_dim = d["name"].replace("Structural Completeness", "Structure").replace("Learning Outcome Coverage", "Outcomes").replace("Topic Coverage and Distribution", "Topics").replace("Theory-Practical Balance", "Theory/Lab").replace("Curriculum Progression and Coherence", "Progression").replace("Assessment Alignment", "Assessment")
                cat_labels.append(short_dim)
                b_vals.append(d["base_score"] if d.get("base_score") is not None else 0)
                t_vals.append(d["target_score"] if d.get("target_score") is not None else 0)

            story.append(_styled_table(d_rows, [165, 48, 118, 118, 50], styles, header_bg=COLOR_INDIGO))
            story.append(Spacer(1, 5))

            # Bar Chart for 6 CRI Dimensions
            series_d, series_n, series_c = [], [], []
            if s6.get("base_available"):
                series_d.append(b_vals)
                series_n.append(base_meta["scheme_label"])
                series_c.append(colors.HexColor("#94A3B8"))
            if s6.get("target_available"):
                series_d.append(t_vals)
                series_n.append(target_meta["scheme_label"])
                series_c.append(COLOR_BLUE)
            if series_d:
                chart6 = _make_bar_chart(cat_labels, series_d, series_n, series_c, y_max=110, height=145)
                story.append(KeepTogether([chart6, Paragraph(f"Figure {cur_sec}.1: Six-dimension Curriculum Readiness Index comparison (0–100 scale).", styles["caption"])]))

            # Strengths & Gaps — explicitly attributed to the evaluated syllabus version(s)
            active_cri = t6 or b6
            active_scope = (
                f"{target_meta['scheme_label']} Target Syllabus"
                if t6
                else f"{base_meta['scheme_label']} Baseline Syllabus"
            )
            if active_cri:
                if active_cri.get("strengths"):
                    story.append(Paragraph(f"Identified Curriculum Readiness Strengths ({active_scope})", styles["h2"]))
                    for st_item in active_cri["strengths"][:5]:
                        story.append(Paragraph(f"• &nbsp; {_safe_text(st_item)}", styles["bullet"]))
                    if b6 and t6 and base_meta.get("total_subjects") is not None:
                        story.append(
                            Paragraph(
                                f"• &nbsp; Baseline ({_safe_text(base_meta['scheme_label'])}) Reference: Overall CRI {b6['cri_score']} ({_safe_text(b6['band'])}) "
                                f"across {base_meta['total_subjects']}/{base_meta['total_subjects']} subjects, {base_meta.get('total_course_outcomes', 0)} COs, and {base_meta.get('total_topics', 0)} topics.",
                                styles["bullet"],
                            )
                        )
                if active_cri.get("gaps"):
                    pos_markers = (
                        "all major structural elements",
                        "strong bloom",
                        "comprehensive, well-balanced",
                        "balanced balance",
                        "strong curricular",
                        "clear assessment scheme",
                    )
                    genuine_gaps = [g for g in active_cri["gaps"] if not any(pm in str(g).lower() for pm in pos_markers)]
                    if genuine_gaps:
                        story.append(Paragraph(f"Areas Requiring Attention ({active_scope})", styles["h2"]))
                        for gap_item in genuine_gaps[:5]:
                            story.append(Paragraph(f"• &nbsp; {_safe_text(gap_item)}", styles["bullet"]))
                    else:
                        story.append(Paragraph(f"Additional Observations ({active_scope})", styles["h2"]))
                        for obs_item in active_cri["gaps"][:5]:
                            story.append(Paragraph(f"• &nbsp; {_safe_text(obs_item)}", styles["bullet"]))

            story.append(Spacer(1, 4))
            story.append(_callout_box("CRI Methodology & Academic Disclaimer", s6.get("academic_disclaimer") or "CRI weights structural, outcome, topic, lab, progression, and assessment completeness for decision support.", styles))

    # =========================================================================
    # PREDICTIVE CURRICULUM RISK ASSESSMENT (PCRA)
    # =========================================================================
    if include_stage7:
        cur_sec += 1
        story.append(PageBreak())
        story.extend(_section_heading(f"{cur_sec}.", "Predictive Curriculum Risk Assessment (PCRA)", styles))
        if not s7.get("available"):
            story.append(_callout_box("Predictive Curriculum Risk Assessment Not Generated", s7.get("message") or "Run PCRA evaluation to populate this section.", styles, bg=COLOR_LIGHT_AMBER, border=COLOR_AMBER, title_color=COLOR_AMBER))
        else:
            b7 = s7.get("baseline")
            t7 = s7.get("target")
            c7 = s7.get("comparison")

            # Severity Table
            sev_rows = [["Severity Band", f"Baseline ({base_meta['scheme_label']})", f"Target Confirmed ({target_meta['scheme_label']})", "Target Observed (Incl. Review)"]]
            sev_cats, sev_b_vals, sev_t_vals = [], [], []
            for item in s7.get("severity_distribution", []):
                sev_rows.append([
                    item["severity"],
                    str(item["baseline"]) if item["baseline"] is not None else "Not Analyzed",
                    str(item["target_confirmed"]) if item["target_confirmed"] is not None else "Not Analyzed",
                    str(item["target_observed"]) if item["target_observed"] is not None else "Not Analyzed",
                ])
                sev_cats.append(item["severity"])
                sev_b_vals.append(item["baseline"] if item["baseline"] is not None else 0)
                sev_t_vals.append(item["target_confirmed"] if item["target_confirmed"] is not None else 0)

            sev_rows.append([
                "Total Risks (Risk Points)",
                f"{b7['total_risks']} ({b7['total_risk_points']} pts)" if b7 else "Not Analyzed",
                f"{t7['confirmed_risks']} ({t7['confirmed_risk_points']} pts)" if t7 else "Not Analyzed",
                f"{t7['total_risks']} ({t7['total_risk_points']} pts)" if t7 else "Not Analyzed",
            ])
            story.append(_styled_table(sev_rows, [130, 120, 124, 125], styles))
            story.append(Spacer(1, 5))

            # Chart: Risk Severity Distribution
            s7_d, s7_n, s7_c = [], [], []
            if s7.get("base_available"):
                s7_d.append(sev_b_vals)
                s7_n.append(f"{base_meta['scheme_label']} Risks")
                s7_c.append(colors.HexColor("#94A3B8"))
            if s7.get("target_available"):
                s7_d.append(sev_t_vals)
                s7_n.append(f"{target_meta['scheme_label']} (Confirmed)")
                s7_c.append(COLOR_RED)
            if s7_d:
                chart7 = _make_bar_chart(sev_cats, s7_d, s7_n, s7_c, height=145)
                story.append(KeepTogether([chart7, Paragraph(f"Figure {cur_sec}.1: Curriculum risk counts by severity band.", styles["caption"])]))

            # Risk Categories Table
            cat_rows = [["PCRA Risk Category", "Baseline Count", "Target Count"]]
            for cat in s7.get("category_distribution", []):
                cat_rows.append([
                    cat["category_name"],
                    str(cat["baseline"]) if cat["baseline"] is not None else "Not Analyzed",
                    str(cat["target"]) if cat["target"] is not None else "Not Analyzed",
                ])
            story.append(_styled_table(cat_rows, [279, 110, 110], styles, header_bg=COLOR_INDIGO))
            story.append(Spacer(1, 5))

            # Lifecycle Comparison Table
            if c7:
                story.append(Paragraph("Multi-Version Risk Lifecycle Reconciliation", styles["h2"]))
                retained_delta = c7.get("retained_severity_change_pct", c7.get("matched_risk_reduction_pct", 0))
                assessable_chg_str = _fmt_point_change_from_reduction(c7.get("matched_assessable_reduction_pct", 0))
                retained_chg_str = _fmt_point_change_from_reduction(retained_delta)
                gross_chg_str = _fmt_point_change_from_reduction(c7.get("risk_reduction_pct", 0))
                lc_rows = [
                    ["Lifecycle Classification / Metric", "Risk Count / Rate", "Risk Points / Change", "Interpretation & Scope"],
                    ["Resolved with Evidence", str(c7["resolved_risks_count"]), f"{c7.get('resolved_points', 0)} pts", "Baseline deficiencies remediated with verified evidence in aligned target courses or scheme rules"],
                    ["Persistent Across Schemes", str(c7["persistent_risks_count"]), f"{c7.get('persistent_points', 0)} pts", "Retained risks present at identical severity across baseline and target"],
                    ["No Longer Assessable (Phased-Out Courses)", str(c7["no_longer_assessable_count"]), f"{c7.get('no_longer_assessable_points', 0)} pts", "Linked to discontinued baseline courses; excluded from evidenced remediation"],
                    ["Newly Detected (Confirmed)", str(c7["newly_detected_risks_count"]), f"{c7.get('newly_detected_points', 0)} pts", "New confirmed risks introduced in target syllabus"],
                    ["Unconfirmed Review Findings", str(c7.get("unconfirmed_findings_count", 0)), f"{c7.get('unconfirmed_review_points', 0)} pts", "Insufficient-evidence flags held separately for faculty review"],
                    [
                        "Persistent Risk Retention Rate",
                        f"Base: {c7['persistent_risks_count']}/{b7['total_risks']} ({c7.get('persistent_match_pct_baseline', 0)}%)",
                        f"Target: {c7['persistent_risks_count']}/{t7['confirmed_risks']} ({c7.get('persistent_match_pct_target', 0)}%)",
                        f"Share of risks carried unchanged from baseline ({c7.get('persistent_match_pct_baseline', 0)}%) and present in target ({c7.get('persistent_match_pct_target', 0)}%)",
                    ],
                    [
                        "Assessable-Scope Risk-Point Change",
                        assessable_chg_str,
                        f"{c7.get('matched_assessable_base_points', 0)} -> {c7.get('matched_assessable_target_points', 0)} pts",
                        f"Point change across {c7['resolved_risks_count'] + c7['persistent_risks_count']} assessable baseline findings (resolved + persistent; excludes phased-out courses)",
                    ],
                    [
                        "Retained Severity Change",
                        retained_chg_str,
                        f"{c7.get('persistent_points', 0)} -> {c7.get('persistent_points', 0)} pts",
                        "Severity change measured solely within persistent retained risks",
                    ],
                    [
                        "Gross Confirmed Risk-Point Change",
                        gross_chg_str,
                        f"{b7['total_risk_points']} -> {t7['confirmed_risk_points']} pts",
                        f"{c7.get('trend_label') or '—'} (reflects both evidenced remediation and unassessable phased-out baseline courses)",
                    ],
                ]
                story.append(_styled_table(lc_rows, [145, 80, 82, 192], styles))
                story.append(Spacer(1, 6))
            else:
                story.append(_callout_box("Cross-Version Risk Lifecycle Pending", "Single-document risk records are shown above; cross-version lifecycle comparison has not yet been generated.", styles, bg=COLOR_LIGHT_AMBER, border=COLOR_AMBER, title_color=COLOR_AMBER))
                story.append(Spacer(1, 6))

            # Priority Risk Register with Evidence, Subject, Pages & Recommendations
            all_risk_rows = [["Ver.", "Severity", "Subject / Entity", "Finding, Evidence & Pages", "Status"]]
            # Pull detailed risks directly from stored PCRA analyses so recommendations are included
            from app.services.pcra_store import get_pcra_analysis
            target_pcra_full = get_pcra_analysis(target_doc_id)
            base_pcra_full = get_pcra_analysis(base_doc_id)
            combined_risks = []
            if target_pcra_full:
                for r in sorted(target_pcra_full.get("risks", []), key=lambda x: x.get("risk_score", 0), reverse=True)[:8]:
                    combined_risks.append(("Target", r))
            if base_pcra_full:
                for r in sorted(base_pcra_full.get("risks", []), key=lambda x: x.get("risk_score", 0), reverse=True)[:8]:
                    combined_risks.append(("Base", r))

            for ver_lbl, r in combined_risks:
                pages_txt = f"p. {', '.join(map(str, r.get('source_pages', [])))}" if r.get("source_pages") else "N/A"
                ev_txt = (r.get("supporting_evidence") or [r.get("description", "")])[0]
                rec_txt = r.get("recommendation") or "Faculty review recommended."
                flag_note = " [UNCONFIRMED — Requires Faculty Review]" if r.get("is_insufficient_evidence") else ""
                detail_para = Paragraph(
                    f"<b>{_safe_text(r.get('title'))}</b>{xml_escape(flag_note)}<br/>"
                    f"<i>Evidence ({_safe_text(pages_txt)}):</i> {_safe_text(ev_txt)}<br/>"
                    f"<i>Recommendation:</i> {_safe_text(rec_txt)}",
                    styles["tbl_cell"],
                )
                all_risk_rows.append([
                    ver_lbl,
                    f"{r.get('severity')} ({r.get('risk_score')})",
                    r.get("affected_entity", "—"),
                    detail_para,
                    r.get("review_status", "Open"),
                ])

            if len(all_risk_rows) > 1:
                story.append(Paragraph("Priority Risk Register (Confirmed vs Unconfirmed Review Findings)", styles["h2"]))
                story.append(_styled_table(all_risk_rows, [38, 66, 95, 242, 58], styles, header_bg=COLOR_NAVY))
                story.append(Spacer(1, 8))

            story.append(_callout_box("PCRA Prototype & Validation Disclaimer", s7.get("academic_disclaimer") or "PCRA findings are deterministic heuristic alerts requiring faculty validation.", styles))

    # =========================================================================
    # BLOOM'S TAXONOMY EVALUATION
    # =========================================================================
    if include_stage8:
        cur_sec += 1
        story.append(PageBreak())
        story.extend(_section_heading(f"{cur_sec}.", "Bloom's Taxonomy Outcome Evaluation", styles))
        if not s8.get("available"):
            story.append(_callout_box("Bloom's Taxonomy Evaluation Not Generated", s8.get("message") or "Run Bloom's Taxonomy evaluation to populate this section.", styles, bg=COLOR_LIGHT_AMBER, border=COLOR_AMBER, title_color=COLOR_AMBER))
        else:
            b8 = s8.get("baseline")
            t8 = s8.get("target")
            b8_rows = [
                ["Cognitive Indicator", f"Baseline ({base_meta['scheme_label']})", f"Target ({target_meta['scheme_label']})", "Shift / Delta"],
                ["Course Outcomes Evaluated", str(b8["total_outcomes"]) if b8 else "Not Analyzed", str(t8["total_outcomes"]) if t8 else "Not Analyzed", _fmt_delta(b8["total_outcomes"] if b8 else None, t8["total_outcomes"] if t8 else None)],
                ["LOTS Share (L1–L2)", f"{b8['lots_percentage']}% ({b8['lots_count']} COs)" if b8 else "Not Analyzed", f"{t8['lots_percentage']}% ({t8['lots_count']} COs)" if t8 else "Not Analyzed", f"{-s8['hots_shift_percentage']:+.1f}% pts" if s8.get("hots_shift_percentage") is not None else "N/A"],
                ["HOTS Share (L3–L6)", f"{b8['hots_percentage']}% ({b8['hots_count']} COs)" if b8 else "Not Analyzed", f"{t8['hots_percentage']}% ({t8['hots_count']} COs)" if t8 else "Not Analyzed", f"{s8['hots_shift_percentage']:+.1f}% pts" if s8.get("hots_shift_percentage") is not None else "N/A"],
                ["Average Cognitive Level (1–6)", f"L{b8['average_cognitive_level']}" if b8 else "Not Analyzed", f"L{t8['average_cognitive_level']}" if t8 else "Not Analyzed", f"{s8['avg_level_shift']:+.2f}" if s8.get("avg_level_shift") is not None else "N/A"],
                ["Average Outcome Quality (/100)", str(b8["average_quality_score"]) if b8 else "Not Analyzed", str(t8["average_quality_score"]) if t8 else "Not Analyzed", f"{s8['quality_shift']:+.1f}" if s8.get("quality_shift") is not None else "N/A"],
                ["Outcomes Requiring Faculty Review", str(b8["outcomes_requiring_faculty_review"]) if b8 else "Not Analyzed", str(t8["outcomes_requiring_faculty_review"]) if t8 else "Not Analyzed", _fmt_delta(b8["outcomes_requiring_faculty_review"] if b8 else None, t8["outcomes_requiring_faculty_review"] if t8 else None)],
            ]
            story.append(_styled_table(b8_rows, [160, 120, 120, 99], styles))
            story.append(Spacer(1, 10))

            # 6-Level Distribution Table & Bar Chart
            lvl_rows = [["Level", "Tier", f"Baseline ({base_meta['scheme_label']})", f"Target ({target_meta['scheme_label']})", "Delta (% pts)"]]
            lvl_cats, lvl_b_pcts, lvl_t_pcts = [], [], []
            for lv in s8.get("level_comparisons", []):
                lvl_rows.append([
                    lv["level_label"],
                    lv["tier"],
                    f"{lv['baseline_count']} ({lv['baseline_pct']}%)" if lv["baseline_count"] is not None else "Not Analyzed",
                    f"{lv['target_count']} ({lv['target_pct']}%)" if lv["target_count"] is not None else "Not Analyzed",
                    f"{lv['delta_pct']:+.1f}%" if lv["delta_pct"] is not None else "N/A",
                ])
                lvl_cats.append(lv["level_label"])
                lvl_b_pcts.append(lv["baseline_pct"] if lv["baseline_pct"] is not None else 0)
                lvl_t_pcts.append(lv["target_pct"] if lv["target_pct"] is not None else 0)

            story.append(_styled_table(lvl_rows, [120, 55, 118, 118, 88], styles, header_bg=COLOR_INDIGO))
            story.append(Spacer(1, 10))

            s8_d, s8_n, s8_c = [], [], []
            if s8.get("base_available"):
                s8_d.append(lvl_b_pcts)
                s8_n.append(f"{base_meta['scheme_label']} (%)")
                s8_c.append(colors.HexColor("#94A3B8"))
            if s8.get("target_available"):
                s8_d.append(lvl_t_pcts)
                s8_n.append(f"{target_meta['scheme_label']} (%)")
                s8_c.append(COLOR_INDIGO)
            if s8_d:
                chart8 = _make_bar_chart(lvl_cats, s8_d, s8_n, s8_c)
                story.append(KeepTogether([chart8, Paragraph(f"Figure {cur_sec}.1: Percentage of Course Outcomes across Revised Bloom's Taxonomy levels (L1–L6).", styles["caption"])]))

            # Aligned Subjects Cognitive Evolution
            aligned_cog = s8.get("aligned_subjects_comparison") or []
            if aligned_cog:
                story.append(Paragraph("Aligned-Subject Cognitive Evolution (Canonical Crosswalk)", styles["h2"]))
                ac_rows = [["Canonical Subject", "Course Codes", "COs (Base -> Target)", "HOTS % Shift", "Observation"]]
                for ac in aligned_cog:
                    ac_rows.append([
                        ac.get("canonical_subject"),
                        f"{ac.get('baseline_subject_code')} -> {ac.get('target_subject_code')}",
                        f"{ac.get('baseline_outcomes_count')} -> {ac.get('target_outcomes_count')}",
                        f"{ac.get('baseline_hots_pct')}% -> {ac.get('target_hots_pct')}% ({ac.get('hots_delta_pct'):+.1f}%)",
                        ac.get("evolution_summary"),
                    ])
                story.append(_styled_table(ac_rows, [110, 82, 72, 95, 140], styles))
                story.append(Spacer(1, 8))

            # Subject-Wise Bloom's Summary Tables (Baseline & Target)
            for ver_lbl, ver_block in [
                (f"Baseline Subject-Wise Bloom's Summary ({base_meta['scheme_label']})", b8),
                (f"Target Subject-Wise Bloom's Summary ({target_meta['scheme_label']})", t8),
            ]:
                subj_sums = (ver_block or {}).get("subject_summaries") or []
                if subj_sums:
                    story.append(Paragraph(ver_lbl, styles["h2"]))
                    ss_rows = [["Code", "Subject Title", "COs", "L1-L6 (R/U/Ap/An/Ev/Cr)", "LOTS / HOTS", "Avg Lvl", "Conf / Review"]]
                    for ss in subj_sums:
                        ld = ss.get("level_distribution") or {}
                        lv_str = f"{ld.get('Remember', 0)}/{ld.get('Understand', 0)}/{ld.get('Apply', 0)}/{ld.get('Analyze', 0)}/{ld.get('Evaluate', 0)}/{ld.get('Create', 0)}"
                        lots_pct = ss.get("lots_percentage")
                        if lots_pct is None and ss.get("total_outcomes", 0) > 0:
                            lots_pct = round(ss.get("lots_count", 0) / ss["total_outcomes"] * 100.0, 1)
                        ss_rows.append([
                            ss.get("subject_code", "—"),
                            ss.get("subject_title", "Untitled"),
                            str(ss.get("total_outcomes", 0)),
                            lv_str,
                            f"{lots_pct if lots_pct is not None else 0}% / {ss.get('hots_percentage', 0)}%",
                            f"L{ss.get('average_cognitive_level', '—')}",
                            f"{ss.get('average_confidence', '—')} ({ss.get('needs_review_count', 0)} rev)",
                        ])
                    tot_cos = ver_block.get("total_outcomes", 0)
                    b_d = ver_block.get("distribution") or {}
                    tot_lv = "/".join(str((b_d.get(k) or {}).get("count", 0)) for k in ["Remember", "Understand", "Apply", "Analyze", "Evaluate", "Create"])
                    ss_rows.append([
                        "TOTAL",
                        "All Subjects Combined",
                        str(tot_cos),
                        tot_lv,
                        f"{ver_block.get('lots_percentage', 0)}% / {ver_block.get('hots_percentage', 0)}%",
                        f"L{ver_block.get('average_cognitive_level', '—')}",
                        f"{ver_block.get('outcomes_requiring_faculty_review', 0)} review",
                    ])
                    story.append(_styled_table(ss_rows, [64, 136, 30, 88, 66, 44, 71], styles, header_bg=COLOR_INDIGO))
                    story.append(Spacer(1, 8))

            # Source-Declared vs. CurricuLens Bloom's Reconciliation
            story.append(Paragraph("Source-Declared vs. CurricuLens Bloom's Reconciliation", styles["h2"]))
            src_cmp_rows = [["Syllabus Version", "Source-Declared Levels", "Match vs. Differ", "CurricuLens Method Applied"]]
            for v_lbl, v_blk in [(f"Baseline ({base_meta['scheme_label']})", b8), (f"Target ({target_meta['scheme_label']})", t8)]:
                if not v_blk:
                    src_cmp_rows.append([v_lbl, "Not Analyzed", "—", "Not Analyzed"])
                    continue
                scs = v_blk.get("source_comparison_summary") or {}
                d_cnt = scs.get("declared_count", 0)
                nd_cnt = scs.get("not_declared_count", v_blk.get("total_outcomes", 0))
                m_cnt = scs.get("matched_count", 0)
                df_cnt = scs.get("differing_count", 0)
                tot_co_cnt = v_blk.get("total_outcomes", 0)
                if d_cnt > 0:
                    src_cmp_rows.append([
                        v_lbl,
                        f"{d_cnt}/{tot_co_cnt} COs declare L1-L6 ({nd_cnt} undeclared)",
                        f"{m_cnt} Match, {df_cnt} Differ (Faculty Review)",
                        f"Independent NLP eval across all {tot_co_cnt} COs; discrepancies preserved below",
                    ])
                else:
                    src_cmp_rows.append([
                        v_lbl,
                        f"0/{tot_co_cnt} Not Declared in Source PDF",
                        "N/A (No Source Tags)",
                        f"Evaluated independently across all {tot_co_cnt} COs via CurricuLens",
                    ])
            story.append(_styled_table(src_cmp_rows, [110, 125, 115, 149], styles, header_bg=COLOR_INDIGO))
            story.append(Spacer(1, 8))

            # Explicit listing of source-declared vs generated discrepancies for faculty review
            all_diffs = []
            for v_tag, v_blk in [(base_meta["scheme_label"], b8), (target_meta["scheme_label"], t8)]:
                for df_item in ((v_blk or {}).get("source_comparison_summary") or {}).get("differences") or []:
                    all_diffs.append((v_tag, df_item))
            if all_diffs:
                story.append(Paragraph("Source-Declared vs. CurricuLens Discrepancies Requiring Faculty Review", styles["h2"]))
                diff_rows = [["Ver.", "Code", "CO", "Course Outcome Statement", "Source Declared", "CurricuLens Class."]]
                for v_tag, df_item in all_diffs:
                    diff_rows.append([
                        v_tag.replace(" Scheme", ""),
                        df_item.get("subject_code", "—"),
                        df_item.get("outcome_id", "—"),
                        df_item.get("original_statement", ""),
                        df_item.get("source_blooms_label", "—"),
                        df_item.get("generated_level", "—"),
                    ])
                story.append(_styled_table(diff_rows, [38, 52, 28, 221, 80, 80], styles))
                story.append(Spacer(1, 8))

            story.append(_callout_box("Bloom's Classification Methodology & Academic Disclaimer", s8.get("academic_disclaimer") or "Classifications use contextual verb-object evaluation and require faculty confirmation.", styles))

    # =========================================================================
    # INTEGRATED CURRICULUM ANALYTICS SYNTHESIS
    # =========================================================================
    if include_stage9:
        cur_sec += 1
        story.append(PageBreak())
        story.extend(_section_heading(f"{cur_sec}.", "Integrated Curriculum Analytics Synthesis", styles))

        kpi_rows = [["Consolidated KPI", "Baseline", "Target", "Change / Status"]]
        kpi_rows.append([
            "1. Total Subjects",
            _fmt_num(kpis["total_subjects"]["base"]),
            _fmt_num(kpis["total_subjects"]["target"]),
            _fmt_delta(kpis["total_subjects"]["base"], kpis["total_subjects"]["target"]),
        ])
        kpi_rows.append([
            "2. Total Course Outcomes",
            _fmt_num(kpis["total_course_outcomes"]["base"]),
            _fmt_num(kpis["total_course_outcomes"]["target"]),
            _fmt_delta(kpis["total_course_outcomes"]["base"], kpis["total_course_outcomes"]["target"]),
        ])
        kpi_rows.append([
            "3. Total Extracted Topics",
            _fmt_num(kpis["total_topics"]["base"]),
            _fmt_num(kpis["total_topics"]["target"]),
            _fmt_delta(kpis["total_topics"]["base"], kpis["total_topics"]["target"]),
        ])
        k_s5 = kpis["semantic_topic_changes"]
        kpi_rows.append([
            "4. Semantic Topic Changes",
            "—",
            f"{k_s5['total_changed']} / {k_s5['total_topics_analyzed']}" if k_s5["available"] else "Not Analyzed",
            f"+{k_s5['added']} added, -{k_s5['removed']} rem" if k_s5["available"] else "Analysis Required",
        ])
        k_s6 = kpis["curriculum_readiness_index"]
        kpi_rows.append([
            "5. Curriculum Readiness Index (CRI)",
            f"{k_s6['base_score']}" if k_s6.get("base_score") is not None else "Not Analyzed",
            f"{k_s6['target_score']}" if k_s6.get("target_score") is not None else "Not Analyzed",
            f"{k_s6['delta']:+.2f} pts" if k_s6.get("delta") is not None else "Partial / Not Analyzed",
        ])
        k_s7 = kpis["total_identified_risks"]
        kpi_rows.append([
            "6. Total Identified Risks (PCRA)",
            f"{k_s7['base_count']} ({k_s7['base_points']} pts)" if k_s7.get("base_count") is not None else "Not Analyzed",
            f"{k_s7['target_confirmed_count']} conf / {k_s7['target_observed_count']} obs" if k_s7.get("target_confirmed_count") is not None else "Not Analyzed",
            f"{_fmt_point_change_from_reduction(k_s7['reduction_pct'])} gross pts" if k_s7.get("reduction_pct") is not None else "Partial / Not Analyzed",
        ])
        k_hc = kpis["high_and_critical_risks"]
        kpi_rows.append([
            "7. High & Critical Risks (PCRA)",
            f"{k_hc['base_total']}" if k_hc.get("base_total") is not None else "Not Analyzed",
            f"{k_hc['target_total']}" if k_hc.get("target_total") is not None else "Not Analyzed",
            f"{k_hc['delta']:+d}" if k_hc.get("delta") is not None else "Partial / Not Analyzed",
        ])
        k_h8 = kpis["hots_percentage"]
        kpi_rows.append([
            "8. HOTS Percentage (Bloom's Taxonomy)",
            f"{k_h8['base_pct']}%" if k_h8.get("base_pct") is not None else "Not Analyzed",
            f"{k_h8['target_pct']}%" if k_h8.get("target_pct") is not None else "Not Analyzed",
            f"{k_h8['delta_pct']:+.1f}% pts" if k_h8.get("delta_pct") is not None else "Partial / Not Analyzed",
        ])

        story.append(_styled_table(kpi_rows, [175, 105, 115, 104], styles))
        story.append(Spacer(1, 10))

        # Evolution Highlights
        story.append(Paragraph("Cross-Module Curriculum Evolution Findings", styles["h2"]))
        for h in evolution.get("highlights", []):
            story.append(Paragraph(f"• &nbsp; <b>{_safe_text(h['area'])} ({_safe_text(h['module'])} — {_safe_text(h['metric'])}):</b> {_safe_text(h['evidence'])}", styles["bullet"]))

        if evolution.get("missing_modules"):
            story.append(Spacer(1, 6))
            cleaned_missing = [str(m).rstrip(".") for m in evolution["missing_modules"]]
            story.append(_callout_box("Incomplete Module Coverage", "Unanalyzed modules excluded from cross-module synthesis: " + ", ".join(cleaned_missing) + ".", styles, bg=COLOR_LIGHT_AMBER, border=COLOR_AMBER, title_color=COLOR_AMBER))

    # =========================================================================
    # 9. CONCLUSION AND RECOMMENDATIONS
    # =========================================================================
    cur_sec += 1
    story.append(Spacer(1, 12))
    story.extend(_section_heading(f"{cur_sec}.", "Conclusion and Recommendations", styles))
    story.append(
        Paragraph(
            f"Comparing <b>{_safe_text(base_meta['filename'])}</b> against <b>{_safe_text(target_meta['filename'])}</b> reveals measurable shifts "
            f"in curriculum structure, topic scope, readiness indicators, risk exposure, and cognitive framing. "
            f"However, higher numerical scores across readiness or Bloom's metrics reflect documented syllabus structure and phrasing; "
            f"<b>an increase in any quantitative score does not automatically prove superior educational quality or classroom attainment</b>.",
            styles["body"],
        )
    )

    recs = []
    if include_stage5 and s5.get("available") and s5["statistics"].get("needs_review_topics", 0) > 0:
        recs.append(f"<b>Resolve Semantic Review Queue:</b> {s5['statistics']['needs_review_topics']} topic pairs fell in the borderline similarity band (0.45–0.60) and should be confirmed or reclassified by subject-matter faculty.")
    if include_stage6 and s6.get("available"):
        raw_gaps = (s6.get("target") or s6.get("baseline") or {}).get("gaps", [])
        actionable_gaps = [
            g.strip().rstrip(".")
            for g in raw_gaps
            if not any(pos in g.lower() for pos in ("strong", "comprehensive", "well-balanced", "clear assessment scheme"))
        ]
        if actionable_gaps:
            recs.append(f"<b>Address Readiness Gaps:</b> Prioritize dimensional gaps flagged in CRI evaluation: {'; '.join(actionable_gaps[:2])}.")
    if include_stage7 and s7.get("available"):
        if s7.get("target") and s7["target"].get("unconfirmed_findings_count", 0) > 0:
            recs.append(f"<b>Audit Unconfirmed Risk Signals:</b> Review the {s7['target']['unconfirmed_findings_count']} unconfirmed risk alert(s) marked with insufficient evidence before finalizing course packs.")
        if s7.get("comparison") and s7["comparison"].get("persistent_risks_count", 0) > 0:
            recs.append(f"<b>Remediate Persistent Risks:</b> {s7['comparison']['persistent_risks_count']} curriculum risk(s) carried over unchanged from baseline to target and warrant targeted syllabus revision.")
    if include_stage8 and s8.get("available"):
        t_rev = (s8.get("target") or s8.get("baseline") or {}).get("outcomes_requiring_faculty_review", 0)
        b_src_diffs = (((s8.get("baseline") or {}).get("source_comparison_summary") or {}).get("differing_count", 0))
        if t_rev > 0 or b_src_diffs > 0:
            recs.append(f"<b>Verify Course Outcome Cognitive Classifications:</b> {t_rev} target Course Outcomes require ambiguity/confidence review, and {b_src_diffs} baseline Course Outcomes differ between source-declared Bloom's tags and CurricuLens linguistic classification requiring faculty confirmation.")
    if not recs:
        recs.append("<b>Complete Missing Evaluations:</b> Generate all analytical modules before convening final Board of Studies curriculum ratification.")

    for rc in recs:
        story.append(Paragraph(f"• &nbsp; {rc}", styles["bullet"]))

    # =========================================================================
    # 10. METHODOLOGY AND LIMITATIONS
    # =========================================================================
    cur_sec += 1
    story.append(Spacer(1, 10))
    story.extend(_section_heading(f"{cur_sec}.", "Methodology and Limitations", styles))
    disclosure_txt = str(matching_engine.get("disclosure") or "")
    if disclosure_txt:
        disclosure_txt = disclosure_txt[0].lower() + disclosure_txt[1:]
    meth_points = [
        f"<b>Semantic Syllabus Comparison:</b> Uses canonical subject alignment (code normalization + academic title, unit/topic, and CO content similarity gating) followed by {_safe_text(disclosure_txt)} with thresholds: Unchanged (>= 0.82), Modified (0.60–0.82), Needs Review (0.45–0.60).",
        "<b>Curriculum Readiness Index (CRI):</b> Weighted composite score (0–100) across 6 dimensions with dynamic weight renormalization when an assessment dimension is non-assessable.",
        "<b>Predictive Curriculum Risk Assessment (PCRA):</b> Deterministic rule-based vulnerability scanner scoring findings via Likelihood (1–5) × Impact (1–5) × 4 (Critical 80–100, High 60–79, Medium 35–59, Low 4–34), separating confirmed risks from insufficient-evidence alerts and distinguishing persistent risk retention ratios from assessable-scope vs. gross risk reduction.",
        "<b>Bloom's Taxonomy Evaluation:</b> Contextual action-verb and object-phrase classification across Revised Bloom's Levels L1–L6, splitting LOTS (L1–L2) vs HOTS (L3–L6), flagging ambiguous/compound COs, and separating source-declared Bloom's tags (where explicitly printed in the PDF) from independent CurricuLens classifications.",
        "<b>Measured Counts vs Heuristic Assessments:</b> Subject, unit, topic, and CO counts are directly measured from parsed syllabus text, whereas CRI scores, PCRA risk severity, Bloom's cognitive levels, and semantic similarity classifications are analytical heuristics subject to parsing quality and PDF layout.",
        "<b>Statutory & Accreditation Disclaimer:</b> CurricuLens outputs are advisory decision-support analytics for internal academic review. They do <b>not</b> constitute official VTU, NBA, or NAAC accreditation decisions.",
    ]
    for mp in meth_points:
        story.append(Paragraph(f"• &nbsp; {mp}", styles["bullet"]))

    # =========================================================================
    # 11. APPENDIX
    # =========================================================================
    cur_sec += 1
    story.append(PageBreak())
    story.extend(_section_heading(f"{cur_sec}.", "Appendix — Metadata, Formulas & Source Traceability", styles))

    b_struct_meta = base_meta.get("metadata", {}) or {}
    t_struct_meta = target_meta.get("metadata", {}) or {}
    app_meta_rows = [
        ["Metadata Field", f"Baseline ({base_doc_id})", f"Target ({target_doc_id})"],
        ["University / Institution", b_struct_meta.get("university", "Not identified"), t_struct_meta.get("university", "Not identified")],
        ["Programme / Degree", b_struct_meta.get("programme", "Not identified"), t_struct_meta.get("programme", "Not identified")],
        ["Regulation / Academic Year", f"{b_struct_meta.get('regulation_year', '—')} / {b_struct_meta.get('academic_year', '—')}", f"{t_struct_meta.get('regulation_year', '—')} / {t_struct_meta.get('academic_year', '—')}"],
        ["Semester", b_struct_meta.get("semester", "Not identified"), t_struct_meta.get("semester", "Not identified")],
        ["Extraction Quality Rating", str((base_raw_doc.get("structured_data") or {}).get("parsing_quality", {}).get("rating", "—")), str((target_raw_doc.get("structured_data") or {}).get("parsing_quality", {}).get("rating", "—"))],
    ]
    story.append(_styled_table(app_meta_rows, [145, 177, 177], styles, header_bg=COLOR_INDIGO))
    story.append(Spacer(1, 10))

    formula_rows = [
        ["Module", "Calculation Summary / Key Thresholds"],
        ["Semantic Syllabus Comparison", f"{matching_engine.get('method_label', 'Semantic similarity')}; Unchanged >= 0.82, Modified >= 0.60, Needs Review >= 0.45."],
        ["Curriculum Readiness Index (CRI)", "Weighted average of assessable dimensions (20% Structure, 20% Outcomes, 20% Topics, 15% Theory-Lab, 15% Progression, 10% Assessment)."],
        ["Predictive Risk Assessment (PCRA)", "Risk Score = Likelihood (1-5) * Impact (1-5) * 4; Gross Point Change % = (Target Confirmed Points - Base Points) / Base Points * 100."],
        ["Bloom's Taxonomy Evaluation", "LOTS = L1 (Remember) + L2 (Understand); HOTS = L3 (Apply) + L4 (Analyze) + L5 (Evaluate) + L6 (Create)."],
    ]
    story.append(_styled_table(formula_rows, [120, 379], styles))
    story.append(Spacer(1, 10))

    # Source Page Traceability Summary
    trace_rows = [["Version", "Subject Code & Title", "PDF Source Page"]]
    for v_lbl, m_obj in [("Baseline", base_meta), ("Target", target_meta)]:
        for s in m_obj.get("subjects", []) or []:
            trace_rows.append([
                v_lbl,
                f"{s.get('subject_code')} — {s.get('subject_title')}",
                f"Page {s.get('source_page')}" if s.get("source_page") else "Unmapped",
            ])
    if len(trace_rows) > 1:
        story.append(Paragraph("Source Page Reference Index", styles["h2"]))
        story.append(_styled_table(trace_rows, [70, 349, 80], styles))
        story.append(Spacer(1, 8))

    story.append(Paragraph(f"Report Generation Timestamp: {generated_display} • Report ID: {report_id}", styles["caption"]))

    # Build PDF file with multiBuild so TableOfContents renders exact page numbers
    doc = _ReportDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=48,
        rightMargin=48,
        topMargin=54,
        bottomMargin=52,
        title=effective_title,
        author="CurricuLens",
        subject="Comprehensive Curriculum Evaluation Report",
    )
    doc.multiBuild(
        story,
        canvasmaker=lambda *args, **kwargs: _NumberedReportCanvas(
            *args,
            report_title=effective_title,
            generated_label=generated_display,
            **kwargs,
        ),
    )

    # Verify PDF page count and integrity via PyMuPDF
    file_size = pdf_path.stat().st_size
    with pymupdf.open(str(pdf_path)) as pdf_doc:
        page_count = pdf_doc.page_count

    metadata = {
        "success": True,
        "report_id": report_id,
        "filename": pdf_filename,
        "download_url": f"/api/reports/download/{pdf_filename}",
        "report_title": effective_title,
        "institution_name": institution_name,
        "department_name": department_name,
        "prepared_by": prepared_by,
        "base_doc_id": base_doc_id,
        "target_doc_id": target_doc_id,
        "base_filename": base_meta["filename"],
        "target_filename": target_meta["filename"],
        "generated_at": now_utc.isoformat(),
        "file_size_bytes": file_size,
        "page_count": page_count,
        "sections_included": sections_included,
        "data_availability": avail,
        "missing_analyses": missing_analyses,
        "owner_user_id": owner_user_id,
    }
    _save_report_metadata(metadata)
    return metadata
