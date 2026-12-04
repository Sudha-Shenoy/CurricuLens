"""
CurricuLens Stage 9: Integrated Curriculum Analytics Service
Consolidates persisted and computed analysis results across Stages 5-8:
  - Stage 5: Semantic Syllabus Comparison Engine
  - Stage 6: Curriculum Readiness Index (CRI)
  - Stage 7: Predictive Curriculum Risk Assessment (PCRA)
  - Stage 8: Bloom's Taxonomy Outcome Evaluation

Strictly preserves existing scoring algorithms, canonical subject mappings,
and academic integrity rules (never fabricates missing data or coerces
unanalyzed metrics to zero).
"""

import json
import re
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List

from app.services import comparison_store, cri_store, pcra_store, blooms_store
from app.services.document_store import get_document
from app.services.comparison_store import get_all_comparisons, invalidate_comparisons_for_doc
from app.services.syllabus_comparison import compare_syllabuses, align_subjects
from app.services.semantic_matcher import get_active_matching_metadata
from app.services.cri_store import (
    get_cri_analysis,
    save_cri_analysis,
    save_cri_comparison,
    invalidate_cri_for_doc,
)
from app.services.cri_service import (
    calculate_cri,
    compare_cri,
    DEFAULT_CRI_WEIGHTS,
    DIMENSION_METADATA,
)
from app.services.pcra_store import (
    get_pcra_analysis,
    save_pcra_analysis,
    save_pcra_comparison,
    invalidate_pcra_for_doc,
)
from app.services.pcra_service import (
    analyze_curriculum_risks,
    compare_curriculum_risks,
    RISK_CATEGORIES,
)
from app.services.blooms_store import (
    get_blooms_analysis,
    save_blooms_analysis,
    get_blooms_comparison,
    save_blooms_comparison,
    invalidate_blooms_for_doc,
)
from app.services.blooms_service import (
    analyze_blooms_taxonomy,
    compare_blooms_taxonomy,
    LEVEL_ORDER,
    BLOOMS_LEVELS,
)


class AnalyticsValidationError(Exception):
    """Raised when document validation fails for integrated analytics."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


# ---------------------------------------------------------------------------
# Internal Helpers: Safe Lookup of Existing Stored Results
# ---------------------------------------------------------------------------

def _derive_scheme_label(doc: Dict[str, Any], fallback: str) -> str:
    """Derives a clean scheme/regulation label from document metadata or filename."""
    struct = doc.get("structured_data") or {}
    meta = struct.get("metadata") or {}
    reg_year = meta.get("regulation_year")
    if reg_year and str(reg_year).strip().lower() not in ("not identified", "unknown", "none", ""):
        return f"{reg_year} Scheme"

    filename = doc.get("filename") or ""
    year_match = re.search(r"\b(19\d{2}|20\d{2})\b", filename)
    if year_match:
        return f"{year_match.group(1)} Scheme"

    return fallback


def _extract_document_summary(doc_id: str, doc: Dict[str, Any], fallback_label: str) -> Dict[str, Any]:
    """Extracts structural summary counts directly from a syllabus document."""
    struct = doc.get("structured_data")
    filename = doc.get("filename") or doc_id
    scheme_label = _derive_scheme_label(doc, fallback_label)

    if not struct:
        return {
            "doc_id": doc_id,
            "filename": filename,
            "scheme_label": scheme_label,
            "total_pages": doc.get("total_pages"),
            "is_structured": False,
            "metadata": {},
            "total_subjects": None,
            "total_units": None,
            "total_topics": None,
            "total_course_outcomes": None,
            "subjects": [],
        }

    subjects = struct.get("subjects", []) or []
    total_units = 0
    total_topics = 0
    total_cos = 0
    subject_inventory = []

    for sub in subjects:
        units = sub.get("units", []) or []
        cos = sub.get("course_outcomes", []) or []
        sub_topic_count = sum(len(u.get("topics", []) or []) for u in units)

        total_units += len(units)
        total_topics += sub_topic_count
        total_cos += len(cos)

        subject_inventory.append({
            "subject_code": sub.get("subject_code") or "N/A",
            "subject_title": sub.get("subject_title") or "Untitled Subject",
            "credits": sub.get("credits"),
            "unit_count": len(units),
            "topic_count": sub_topic_count,
            "co_count": len(cos),
            "source_page": sub.get("source_page"),
        })

    return {
        "doc_id": doc_id,
        "filename": filename,
        "scheme_label": scheme_label,
        "total_pages": doc.get("total_pages"),
        "is_structured": True,
        "metadata": struct.get("metadata", {}),
        "total_subjects": len(subjects),
        "total_units": total_units,
        "total_topics": total_topics,
        "total_course_outcomes": total_cos,
        "subjects": subject_inventory,
    }


def _find_stored_semantic_comparison(base_doc_id: str, target_doc_id: str) -> Optional[Dict[str, Any]]:
    """Finds the most recent stored Stage 5 comparison matching (base_doc_id, target_doc_id)."""
    matches = []
    for comp in get_all_comparisons():
        b_id = comp.get("base_document", {}).get("doc_id")
        t_id = comp.get("target_document", {}).get("doc_id")
        if b_id == base_doc_id and t_id == target_doc_id:
            matches.append(comp)
    if not matches:
        return None
    matches.sort(key=lambda c: c.get("created_at") or "", reverse=True)
    return matches[0]


def _safe_cache_values(cache: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Safely snapshots cache values even when concurrent worker threads mutate the cache."""
    for _ in range(5):
        try:
            return list(cache.values())
        except RuntimeError:
            continue
    return []


def _scan_comparison_dir(
    cache: Dict[str, Dict[str, Any]],
    directory,
    base_doc_id: str,
    target_doc_id: str,
    base_key: str,
    target_key: str,
    ts_field: str,
    nested_doc_id: bool = True,
) -> Optional[Dict[str, Any]]:
    """Scans in-memory cache and persisted comparison JSON files for a matching document pair."""
    if directory.exists():
        for json_file in list(directory.glob("comp_*.json")):
            cid = json_file.stem.replace("comp_", "", 1)
            if cid not in cache:
                try:
                    with open(json_file, "r", encoding="utf-8") as f:
                        cache[cid] = json.load(f)
                except Exception:
                    continue

    matches = []
    for comp in _safe_cache_values(cache):
        if nested_doc_id:
            b_id = (comp.get(base_key) or {}).get("doc_id")
            t_id = (comp.get(target_key) or {}).get("doc_id")
        else:
            b_id = comp.get(base_key)
            t_id = comp.get(target_key)
        if b_id == base_doc_id and t_id == target_doc_id:
            matches.append(comp)

    if not matches:
        return None
    matches.sort(key=lambda c: c.get(ts_field) or "", reverse=True)
    return matches[0]


def _find_stored_cri_comparison(base_doc_id: str, target_doc_id: str) -> Optional[Dict[str, Any]]:
    return _scan_comparison_dir(
        cri_store._CRI_COMPARISON_CACHE,
        cri_store.CRI_DIR,
        base_doc_id,
        target_doc_id,
        "base_doc",
        "target_doc",
        "compared_at",
        nested_doc_id=True,
    )


def _find_stored_pcra_comparison(base_doc_id: str, target_doc_id: str) -> Optional[Dict[str, Any]]:
    return _scan_comparison_dir(
        pcra_store._PCRA_COMP_CACHE,
        pcra_store.PCRA_DIR,
        base_doc_id,
        target_doc_id,
        "base_doc",
        "target_doc",
        "compared_at",
        nested_doc_id=True,
    )


def _find_stored_blooms_comparison(base_doc_id: str, target_doc_id: str) -> Optional[Dict[str, Any]]:
    direct = get_blooms_comparison(f"{base_doc_id}_{target_doc_id}")
    if direct:
        return direct
    return _scan_comparison_dir(
        blooms_store._BLOOMS_COMP_CACHE,
        blooms_store.BLOOMS_DIR,
        base_doc_id,
        target_doc_id,
        "base_doc_id",
        "target_doc_id",
        "created_at",
        nested_doc_id=False,
    )


# ---------------------------------------------------------------------------
# Stage Builders (Pure Aggregation of Existing Outputs)
# ---------------------------------------------------------------------------

def _build_stage5_section(comp: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Formats existing Stage 5 Semantic Comparison records for the integrated overview."""
    if not comp:
        return {
            "available": False,
            "status": "not_analyzed",
            "message": "Semantic Syllabus Comparison has not been executed for this document pair.",
        }

    stats = comp.get("comparison_statistics", {}) or {}
    unchanged = stats.get("unchanged_topics", 0)
    modified = stats.get("modified_topics", 0)
    added = stats.get("added_topics", 0)
    removed = stats.get("removed_topics", 0)
    needs_review = stats.get("needs_review_topics", 0)
    total_topics_analyzed = stats.get("total_topics_analyzed", unchanged + modified + added + removed + needs_review)
    total_changed = modified + added + removed + needs_review

    aligned_summary = []
    for sub in comp.get("subject_comparisons", []) or []:
        if sub.get("alignment_status") == "aligned":
            topics = sub.get("topic_comparisons", []) or []
            aligned_summary.append({
                "canonical_subject_id": sub.get("canonical_subject_id"),
                "base_subject_code": sub.get("base_subject_code"),
                "target_subject_code": sub.get("target_subject_code"),
                "base_subject_title": sub.get("base_subject_title"),
                "target_subject_title": sub.get("target_subject_title"),
                "alignment_method": sub.get("alignment_method"),
                "alignment_confidence": sub.get("alignment_confidence"),
                "title_similarity": sub.get("title_similarity"),
                "total_topics_analyzed": sub.get("total_topics_analyzed", len(topics)),
                "unchanged_topics": sum(1 for t in topics if t.get("classification") == "unchanged"),
                "modified_topics": sum(1 for t in topics if t.get("classification") == "modified"),
                "added_topics": sum(1 for t in topics if t.get("classification") == "added"),
                "removed_topics": sum(1 for t in topics if t.get("classification") == "removed"),
                "needs_review_topics": sum(1 for t in topics if t.get("classification") == "needs_review"),
                "units_moved": sum(1 for t in topics if t.get("unit_moved")),
            })

    return {
        "available": True,
        "status": "complete",
        "comparison_id": comp.get("comparison_id"),
        "created_at": comp.get("created_at"),
        "matching_engine": comp.get("matching_engine") or get_active_matching_metadata(
            (comp.get("config") or {}).get("model_name", "all-MiniLM-L6-v2")
        ),
        "statistics": {
            "total_base_subjects": stats.get("total_base_subjects"),
            "total_target_subjects": stats.get("total_target_subjects"),
            "aligned_subjects_count": stats.get("aligned_subjects_count", len(aligned_summary)),
            "added_subjects_count": stats.get("added_subjects_count", stats.get("subjects_added", 0)),
            "removed_subjects_count": stats.get("removed_subjects_count", stats.get("subjects_removed", 0)),
            "ambiguous_subjects_count": stats.get("ambiguous_subjects_count", 0),
            "aligned_topics_analyzed": stats.get("aligned_topics_analyzed"),
            "total_topics_analyzed": total_topics_analyzed,
            "total_changed_topics": total_changed,
            "unchanged_topics": unchanged,
            "modified_topics": modified,
            "added_topics": added,
            "removed_topics": removed,
            "needs_review_topics": needs_review,
            "topics_with_unit_movement": stats.get("topics_with_unit_movement", 0),
            "manually_reviewed_count": stats.get("manually_reviewed_count", 0),
        },
        "topic_distribution_chart": [
            {"category": "Unchanged", "count": unchanged, "color": "#10b981"},
            {"category": "Modified", "count": modified, "color": "#f59e0b"},
            {"category": "Added", "count": added, "color": "#2563eb"},
            {"category": "Removed", "count": removed, "color": "#ef4444"},
            {"category": "Needs Review", "count": needs_review, "color": "#8b5cf6"},
        ],
        "aligned_subjects": aligned_summary,
        "newly_introduced_subjects": comp.get("added_subjects", []),
        "phased_out_subjects": comp.get("removed_subjects", []),
        "ambiguous_subjects": comp.get("ambiguous_subjects", []),
    }


def _build_stage6_section(
    base_cri: Optional[Dict[str, Any]],
    target_cri: Optional[Dict[str, Any]],
    cri_comp: Optional[Dict[str, Any]],
    base_label: str,
    target_label: str,
) -> Dict[str, Any]:
    """Formats existing Stage 6 CRI evaluations and comparative deltas."""
    base_avail = base_cri is not None
    target_avail = target_cri is not None

    if not base_avail and not target_avail:
        return {
            "available": False,
            "base_available": False,
            "target_available": False,
            "comparison_available": False,
            "status": "not_analyzed",
            "message": "Curriculum Readiness Index (CRI) has not been evaluated for either syllabus.",
        }

    # If both single CRI evaluations are persisted but comparison record wasn't separately saved,
    # derive pure score deltas directly from the two stored CRI records without modifying stores.
    effective_comp = cri_comp
    if base_avail and target_avail and effective_comp is None:
        effective_comp = compare_cri(
            base_cri=base_cri,
            target_cri=target_cri,
            base_label=base_label,
            target_label=target_label,
        )

    dimensions_comparison = []
    for dim_id in DEFAULT_CRI_WEIGHTS.keys():
        meta = DIMENSION_METADATA.get(dim_id, {})
        b_dim = (base_cri or {}).get("dimensions", {}).get(dim_id, {})
        t_dim = (target_cri or {}).get("dimensions", {}).get(dim_id, {})
        b_score = b_dim.get("score") if base_avail else None
        t_score = t_dim.get("score") if target_avail else None
        delta = round(t_score - b_score, 2) if (b_score is not None and t_score is not None) else None

        dimensions_comparison.append({
            "dimension_id": dim_id,
            "name": b_dim.get("name") or t_dim.get("name") or meta.get("name", dim_id),
            "nominal_weight": meta.get("weight"),
            "base_score": b_score,
            "base_band": b_dim.get("band") if base_avail else None,
            "base_status": b_dim.get("status") if base_avail else "not_analyzed",
            "target_score": t_score,
            "target_band": t_dim.get("band") if target_avail else None,
            "target_status": t_dim.get("status") if target_avail else "not_analyzed",
            "delta": delta,
        })

    def _summarize_cri(cri: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not cri:
            return None
        summary = cri.get("summary", {}) or {}
        return {
            "analysis_id": cri.get("analysis_id"),
            "cri_score": cri.get("cri_score"),
            "band": cri.get("band"),
            "band_color": cri.get("band_color"),
            "band_description": cri.get("band_description"),
            "evidence_coverage": cri.get("evidence_coverage"),
            "strengths": summary.get("strengths", []),
            "gaps": summary.get("gaps", []),
            "recommendations": summary.get("recommendations", []),
        }

    s6_status = "complete" if (base_avail and target_avail) else "partial"
    s6_msg = None
    if s6_status == "partial":
        missing_side = "Target" if not target_avail else "Baseline"
        s6_msg = f"Curriculum Readiness Index evaluated for one syllabus only; {missing_side} CRI evaluation is missing."

    return {
        "available": True,
        "base_available": base_avail,
        "target_available": target_avail,
        "comparison_available": effective_comp is not None,
        "status": s6_status,
        "message": s6_msg,
        "comparison_id": (cri_comp or {}).get("comparison_id"),
        "baseline": _summarize_cri(base_cri),
        "target": _summarize_cri(target_cri),
        "overall_delta": effective_comp.get("overall_delta") if effective_comp else None,
        "overall_trend": effective_comp.get("overall_trend") if effective_comp else None,
        "dimensions_comparison": dimensions_comparison,
        "improvements": effective_comp.get("improvements", []) if effective_comp else [],
        "regressions": effective_comp.get("regressions", []) if effective_comp else [],
        "academic_disclaimer": (
            "CRI evaluates syllabus structural completeness and pedagogical indicators using documented "
            "rubric weights. It is an analytical decision-support aid and does not constitute formal NBA/NAAC accreditation."
        ),
    }


def _summarize_pcra_single(pcra: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not pcra:
        return None
    risks = pcra.get("risks", []) or []
    confirmed_risks = [r for r in risks if not r.get("is_insufficient_evidence")]
    unconfirmed_risks = [r for r in risks if r.get("is_insufficient_evidence")]

    sev_counts = pcra.get("severity_counts") or {
        k: sum(1 for r in risks if (r.get("severity") or "").lower() == k)
        for k in ("critical", "high", "medium", "low")
    }
    confirmed_sev_counts = {
        k: sum(1 for r in confirmed_risks if (r.get("severity") or "").lower() == k)
        for k in ("critical", "high", "medium", "low")
    }

    return {
        "analysis_id": pcra.get("analysis_id"),
        "total_risks": len(risks),
        "confirmed_risks": len(confirmed_risks),
        "unconfirmed_findings_count": len(unconfirmed_risks),
        "total_risk_points": sum(r.get("risk_score", 0) for r in risks),
        "confirmed_risk_points": sum(r.get("risk_score", 0) for r in confirmed_risks),
        "unconfirmed_finding_points": sum(r.get("risk_score", 0) for r in unconfirmed_risks),
        "severity_counts": sev_counts,
        "confirmed_severity_counts": confirmed_sev_counts,
        "high_and_critical_count": (sev_counts.get("critical", 0) + sev_counts.get("high", 0)),
        "confirmed_high_and_critical_count": (
            confirmed_sev_counts.get("critical", 0) + confirmed_sev_counts.get("high", 0)
        ),
        "category_counts": pcra.get("category_counts", {}),
        "status_counts": pcra.get("status_counts", {}),
        "summary": pcra.get("summary", {}),
    }


def _build_stage7_section(
    base_pcra: Optional[Dict[str, Any]],
    target_pcra: Optional[Dict[str, Any]],
    pcra_comp: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Formats existing Stage 7 PCRA risk registers and lifecycle comparisons."""
    base_avail = base_pcra is not None
    target_avail = target_pcra is not None
    comp_avail = pcra_comp is not None

    if not base_avail and not target_avail and not comp_avail:
        return {
            "available": False,
            "base_available": False,
            "target_available": False,
            "comparison_available": False,
            "status": "not_analyzed",
            "message": "Predictive Curriculum Risk Assessment (PCRA) has not been executed.",
        }

    base_summary = _summarize_pcra_single(base_pcra)
    target_summary = _summarize_pcra_single(target_pcra)

    # Severity distribution for charting
    severity_distribution = []
    for sev_key, sev_label in [("critical", "Critical"), ("high", "High"), ("medium", "Medium"), ("low", "Low")]:
        b_cnt = (base_summary or {}).get("severity_counts", {}).get(sev_key) if base_avail else None
        t_conf = (target_summary or {}).get("confirmed_severity_counts", {}).get(sev_key) if target_avail else None
        t_obs = (target_summary or {}).get("severity_counts", {}).get(sev_key) if target_avail else None
        severity_distribution.append({
            "severity": sev_label,
            "baseline": b_cnt,
            "target_confirmed": t_conf,
            "target_observed": t_obs,
        })

    # Category distribution
    category_distribution = []
    for cat_id, meta in RISK_CATEGORIES.items():
        b_cat = (base_summary or {}).get("category_counts", {}).get(cat_id) if base_avail else None
        t_cat = (target_summary or {}).get("category_counts", {}).get(cat_id) if target_avail else None
        category_distribution.append({
            "category_id": cat_id,
            "category_name": meta.get("name", cat_id),
            "baseline": b_cat,
            "target": t_cat,
        })

    # Top priority risks (prefer target risks first, supplemented with top baseline risks)
    top_priority_risks = []
    if target_avail:
        sorted_target = sorted(
            target_pcra.get("risks", []),
            key=lambda r: (r.get("risk_score", 0), r.get("evidence_confidence", 0)),
            reverse=True,
        )
        for r in sorted_target[:6]:
            top_priority_risks.append({
                "version": "Target",
                "risk_id": r.get("risk_id"),
                "rule_id": r.get("rule_id"),
                "title": r.get("title"),
                "category_name": r.get("category_name"),
                "severity": r.get("severity"),
                "risk_score": r.get("risk_score"),
                "affected_entity": r.get("affected_entity"),
                "source_pages": r.get("source_pages", []),
                "description": r.get("description"),
                "supporting_evidence": (r.get("supporting_evidence") or [])[:2],
                "is_insufficient_evidence": r.get("is_insufficient_evidence", False),
                "review_status": r.get("review_status", "Open"),
            })

    if base_avail:
        sorted_base = sorted(
            base_pcra.get("risks", []),
            key=lambda r: (r.get("risk_score", 0), r.get("evidence_confidence", 0)),
            reverse=True,
        )
        for r in sorted_base[:5]:
            top_priority_risks.append({
                "version": "Baseline",
                "risk_id": r.get("risk_id"),
                "rule_id": r.get("rule_id"),
                "title": r.get("title"),
                "category_name": r.get("category_name"),
                "severity": r.get("severity"),
                "risk_score": r.get("risk_score"),
                "affected_entity": r.get("affected_entity"),
                "source_pages": r.get("source_pages", []),
                "description": r.get("description"),
                "supporting_evidence": (r.get("supporting_evidence") or [])[:2],
                "is_insufficient_evidence": r.get("is_insufficient_evidence", False),
                "review_status": r.get("review_status", "Open"),
            })

    comparison_block = None
    if pcra_comp:
        rec = pcra_comp.get("reconciliation_summary", {}) or {}
        rec_base = rec.get("baseline", {}) or {}
        rec_target = rec.get("target", {}) or {}
        comparison_block = {
            "comparison_id": pcra_comp.get("comparison_id"),
            "compared_at": pcra_comp.get("compared_at"),
            "risk_reduction_pct": pcra_comp.get("risk_reduction_pct"),
            "confirmed_risk_reduction_pct": pcra_comp.get("confirmed_risk_reduction_pct"),
            "observed_risk_reduction_pct": pcra_comp.get("observed_risk_reduction_pct"),
            "matched_risk_reduction_pct": pcra_comp.get("matched_risk_reduction_pct"),
            "retained_severity_change_pct": pcra_comp.get("retained_severity_change_pct", pcra_comp.get("matched_risk_reduction_pct")),
            "matched_assessable_base_points": pcra_comp.get("matched_assessable_base_points"),
            "matched_assessable_target_points": pcra_comp.get("matched_assessable_target_points"),
            "matched_assessable_reduction_pct": pcra_comp.get("matched_assessable_reduction_pct"),
            "persistent_match_pct_baseline": pcra_comp.get("persistent_match_pct_baseline"),
            "persistent_match_pct_target": pcra_comp.get("persistent_match_pct_target"),
            "persistent_match_points_pct_target": pcra_comp.get("persistent_match_points_pct_target"),
            "overall_trend": pcra_comp.get("overall_trend"),
            "trend_label": pcra_comp.get("trend_label"),
            "is_mathematically_reconciled": pcra_comp.get("is_mathematically_reconciled"),
            "resolved_risks_count": pcra_comp.get("resolved_risks_count", rec_base.get("resolved_with_evidence")),
            "resolved_points": rec_base.get("resolved_points"),
            "persistent_risks_count": pcra_comp.get("persistent_risks_count", rec_base.get("persistent")),
            "persistent_points": rec_base.get("persistent_points"),
            "newly_detected_risks_count": pcra_comp.get("newly_detected_risks_count", rec_target.get("newly_detected")),
            "newly_detected_points": rec_target.get("newly_detected_points"),
            "no_longer_assessable_count": pcra_comp.get("no_longer_assessable_count", rec_base.get("no_longer_assessable")),
            "no_longer_assessable_points": rec_base.get("no_longer_assessable_points"),
            "unconfirmed_findings_count": pcra_comp.get("unconfirmed_findings_count", rec_target.get("unconfirmed_review_findings")),
            "unconfirmed_review_points": rec_target.get("unconfirmed_review_points"),
            "reduced_in_severity_count": rec_base.get("reduced_in_severity", 0),
            "increased_in_severity_count": rec_target.get("increased_in_severity", 0),
            "reconciliation_summary": rec,
        }

    status_val = "complete" if (base_avail and target_avail and comp_avail) else "partial"
    s7_msg = None
    if status_val == "partial":
        missing_parts = []
        if not base_avail:
            missing_parts.append("Baseline risk scan")
        if not target_avail:
            missing_parts.append("Target risk scan")
        if not comp_avail:
            missing_parts.append("Cross-version risk lifecycle comparison")
        s7_msg = "Missing PCRA component(s): " + ", ".join(missing_parts) + "."

    return {
        "available": True,
        "base_available": base_avail,
        "target_available": target_avail,
        "comparison_available": comp_avail,
        "status": status_val,
        "message": s7_msg,
        "baseline": base_summary,
        "target": target_summary,
        "comparison": comparison_block,
        "severity_distribution": severity_distribution,
        "category_distribution": category_distribution,
        "top_priority_risks": top_priority_risks,
        "academic_disclaimer": (
            "PCRA detects structural and pedagogical risk signals from syllabus documentation using deterministic "
            "rule-based heuristics. Findings require departmental faculty review and do not constitute formal audit conclusions."
        ),
    }


def _summarize_blooms_single(blooms: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not blooms:
        return None
    rev_sum = blooms.get("review_summary", {}) or {}
    needs_review_total = (
        rev_sum.get("Needs Faculty Review", 0)
        + rev_sum.get("Under Review", 0)
        + rev_sum.get("Disputed", 0)
    )
    return {
        "analysis_id": blooms.get("analysis_id"),
        "total_outcomes": blooms.get("total_outcomes"),
        "total_subjects": blooms.get("total_subjects"),
        "average_cognitive_level": blooms.get("average_cognitive_level"),
        "average_quality_score": blooms.get("average_quality_score"),
        "lots_count": blooms.get("lots_count"),
        "lots_percentage": blooms.get("lots_percentage"),
        "hots_count": blooms.get("hots_count"),
        "hots_percentage": blooms.get("hots_percentage"),
        "distribution": blooms.get("distribution", {}),
        "review_summary": rev_sum,
        "outcomes_requiring_faculty_review": needs_review_total,
        "subject_summaries": blooms.get("subject_summaries", []),
        "source_comparison_summary": blooms.get("source_comparison_summary", {}),
        "cognitive_profile_heuristics": blooms.get("cognitive_profile_heuristics", {}),
    }


def _build_stage8_section(
    base_blooms: Optional[Dict[str, Any]],
    target_blooms: Optional[Dict[str, Any]],
    blooms_comp: Optional[Dict[str, Any]],
    base_label: str,
    target_label: str,
) -> Dict[str, Any]:
    """Formats existing Stage 8 Bloom's Taxonomy classifications and comparison shifts."""
    base_avail = base_blooms is not None
    target_avail = target_blooms is not None

    if not base_avail and not target_avail:
        return {
            "available": False,
            "base_available": False,
            "target_available": False,
            "comparison_available": False,
            "status": "not_analyzed",
            "message": "Bloom's Taxonomy Learning Outcome Evaluation has not been executed for either syllabus.",
        }

    effective_comp = blooms_comp
    if base_avail and target_avail and effective_comp is None:
        effective_comp = compare_blooms_taxonomy(
            base_analysis=base_blooms,
            target_analysis=target_blooms,
            base_label=base_label,
            target_label=target_label,
        )

    level_distribution_chart = []
    for lvl in LEVEL_ORDER:
        meta = BLOOMS_LEVELS[lvl]
        b_entry = ((base_blooms or {}).get("distribution") or {}).get(lvl, {}) if base_avail else {}
        t_entry = ((target_blooms or {}).get("distribution") or {}).get(lvl, {}) if target_avail else {}
        b_cnt = b_entry.get("count") if base_avail else None
        t_cnt = t_entry.get("count") if target_avail else None
        b_pct = b_entry.get("percentage") if base_avail else None
        t_pct = t_entry.get("percentage") if target_avail else None
        level_distribution_chart.append({
            "level_name": lvl,
            "level_label": f"L{meta['level']} {lvl}",
            "level_number": meta["level"],
            "tier": meta["tier"],
            "color": meta["color"],
            "baseline_count": b_cnt,
            "baseline_pct": b_pct,
            "target_count": t_cnt,
            "target_pct": t_pct,
            "delta_count": (t_cnt - b_cnt) if (b_cnt is not None and t_cnt is not None) else None,
            "delta_pct": round(t_pct - b_pct, 1) if (b_pct is not None and t_pct is not None) else None,
        })

    s8_status = "complete" if (base_avail and target_avail) else "partial"
    s8_msg = None
    if s8_status == "partial":
        missing_side = "Target" if not target_avail else "Baseline"
        s8_msg = f"Bloom's Taxonomy evaluated for one syllabus only; {missing_side} syllabus evaluation is missing."

    return {
        "available": True,
        "base_available": base_avail,
        "target_available": target_avail,
        "comparison_available": effective_comp is not None,
        "status": s8_status,
        "message": s8_msg,
        "comparison_id": (blooms_comp or {}).get("comparison_id"),
        "baseline": _summarize_blooms_single(base_blooms),
        "target": _summarize_blooms_single(target_blooms),
        "level_comparisons": level_distribution_chart,
        "hots_shift_percentage": effective_comp.get("hots_shift_percentage") if effective_comp else None,
        "avg_level_shift": effective_comp.get("avg_level_shift") if effective_comp else None,
        "quality_shift": effective_comp.get("quality_shift") if effective_comp else None,
        "aligned_subjects_comparison": effective_comp.get("aligned_subjects_comparison", []) if effective_comp else [],
        "structural_accounting": effective_comp.get("structural_accounting") if effective_comp else None,
        "trend_summary": effective_comp.get("trend_summary") if effective_comp else None,
        "academic_disclaimer": (
            (base_blooms or target_blooms or {}).get("academic_disclaimer")
            or "This evaluation is generated by CurricuLens AI-assisted outcome analysis based on Revised Bloom's Taxonomy "
               "and serves as an advisory recommendation for faculty curriculum committees."
        ),
    }


def _build_kpis(
    base_doc_sum: Dict[str, Any],
    target_doc_sum: Dict[str, Any],
    stage5: Dict[str, Any],
    stage6: Dict[str, Any],
    stage7: Dict[str, Any],
    stage8: Dict[str, Any],
) -> Dict[str, Any]:
    """Assembles the 8 consolidated KPI cards strictly from actual stored/computed results."""
    b_subj = base_doc_sum.get("total_subjects")
    t_subj = target_doc_sum.get("total_subjects")

    b_cos = base_doc_sum.get("total_course_outcomes")
    t_cos = target_doc_sum.get("total_course_outcomes")

    b_topics = base_doc_sum.get("total_topics")
    t_topics = target_doc_sum.get("total_topics")

    # 4. Semantic Topic Changes
    s5_avail = stage5.get("available", False)
    s5_stats = stage5.get("statistics", {}) if s5_avail else {}

    # 5. Curriculum Readiness Index
    s6_base = stage6.get("baseline") or {}
    s6_target = stage6.get("target") or {}

    # 6 & 7. PCRA Risks
    s7_base = stage7.get("baseline") or {}
    s7_target = stage7.get("target") or {}
    s7_comp = stage7.get("comparison") or {}

    b_risks = s7_base.get("total_risks") if stage7.get("base_available") else None
    t_confirmed_risks = s7_target.get("confirmed_risks") if stage7.get("target_available") else None
    t_observed_risks = s7_target.get("total_risks") if stage7.get("target_available") else None

    b_hc = s7_base.get("high_and_critical_count") if stage7.get("base_available") else None
    t_hc_confirmed = s7_target.get("confirmed_high_and_critical_count") if stage7.get("target_available") else None
    t_hc_observed = s7_target.get("high_and_critical_count") if stage7.get("target_available") else None

    # 8. HOTS Percentage
    s8_base = stage8.get("baseline") or {}
    s8_target = stage8.get("target") or {}

    return {
        "total_subjects": {
            "available": b_subj is not None and t_subj is not None,
            "base": b_subj,
            "target": t_subj,
            "delta": (t_subj - b_subj) if (b_subj is not None and t_subj is not None) else None,
        },
        "total_course_outcomes": {
            "available": b_cos is not None and t_cos is not None,
            "base": b_cos,
            "target": t_cos,
            "delta": (t_cos - b_cos) if (b_cos is not None and t_cos is not None) else None,
        },
        "total_topics": {
            "available": b_topics is not None and t_topics is not None,
            "base": b_topics,
            "target": t_topics,
            "delta": (t_topics - b_topics) if (b_topics is not None and t_topics is not None) else None,
        },
        "semantic_topic_changes": {
            "available": s5_avail,
            "total_topics_analyzed": s5_stats.get("total_topics_analyzed") if s5_avail else None,
            "total_changed": s5_stats.get("total_changed_topics") if s5_avail else None,
            "unchanged": s5_stats.get("unchanged_topics") if s5_avail else None,
            "modified": s5_stats.get("modified_topics") if s5_avail else None,
            "added": s5_stats.get("added_topics") if s5_avail else None,
            "removed": s5_stats.get("removed_topics") if s5_avail else None,
            "needs_review": s5_stats.get("needs_review_topics") if s5_avail else None,
        },
        "curriculum_readiness_index": {
            "available": stage6.get("available", False),
            "base_available": stage6.get("base_available", False),
            "target_available": stage6.get("target_available", False),
            "base_score": s6_base.get("cri_score"),
            "base_band": s6_base.get("band"),
            "target_score": s6_target.get("cri_score"),
            "target_band": s6_target.get("band"),
            "delta": stage6.get("overall_delta"),
            "trend": stage6.get("overall_trend"),
        },
        "total_identified_risks": {
            "available": stage7.get("available", False),
            "base_available": stage7.get("base_available", False),
            "target_available": stage7.get("target_available", False),
            "comparison_available": stage7.get("comparison_available", False),
            "base_count": b_risks,
            "base_points": s7_base.get("total_risk_points"),
            "target_confirmed_count": t_confirmed_risks,
            "target_observed_count": t_observed_risks,
            "target_confirmed_points": s7_target.get("confirmed_risk_points"),
            "target_observed_points": s7_target.get("total_risk_points"),
            "delta_confirmed": (
                t_confirmed_risks - b_risks
                if (b_risks is not None and t_confirmed_risks is not None)
                else None
            ),
            "reduction_pct": s7_comp.get("risk_reduction_pct") if s7_comp else None,
            "resolved_count": s7_comp.get("resolved_risks_count") if s7_comp else None,
        },
        "high_and_critical_risks": {
            "available": stage7.get("available", False),
            "base_available": stage7.get("base_available", False),
            "target_available": stage7.get("target_available", False),
            "base_critical": (s7_base.get("severity_counts") or {}).get("critical") if stage7.get("base_available") else None,
            "base_high": (s7_base.get("severity_counts") or {}).get("high") if stage7.get("base_available") else None,
            "base_total": b_hc,
            "target_critical": (s7_target.get("confirmed_severity_counts") or {}).get("critical") if stage7.get("target_available") else None,
            "target_high": (s7_target.get("confirmed_severity_counts") or {}).get("high") if stage7.get("target_available") else None,
            "target_total": t_hc_confirmed,
            "target_observed_total": t_hc_observed,
            "delta": (
                t_hc_confirmed - b_hc
                if (b_hc is not None and t_hc_confirmed is not None)
                else None
            ),
        },
        "hots_percentage": {
            "available": stage8.get("available", False),
            "base_available": stage8.get("base_available", False),
            "target_available": stage8.get("target_available", False),
            "base_pct": s8_base.get("hots_percentage"),
            "base_hots_count": s8_base.get("hots_count"),
            "base_total_cos": s8_base.get("total_outcomes"),
            "target_pct": s8_target.get("hots_percentage"),
            "target_hots_count": s8_target.get("hots_count"),
            "target_total_cos": s8_target.get("total_outcomes"),
            "delta_pct": stage8.get("hots_shift_percentage"),
        },
    }


def _build_evolution_summary(
    base_doc_sum: Dict[str, Any],
    target_doc_sum: Dict[str, Any],
    stage5: Dict[str, Any],
    stage6: Dict[str, Any],
    stage7: Dict[str, Any],
    stage8: Dict[str, Any],
) -> Dict[str, Any]:
    """Builds an evidence-grounded Curriculum Evolution comparison summary."""
    highlights = []
    missing_modules = []

    b_name = base_doc_sum.get("scheme_label") or base_doc_sum.get("filename")
    t_name = target_doc_sum.get("scheme_label") or target_doc_sum.get("filename")

    # Structural comparison
    if base_doc_sum.get("is_structured") and target_doc_sum.get("is_structured"):
        b_s, t_s = base_doc_sum["total_subjects"], target_doc_sum["total_subjects"]
        b_c, t_c = base_doc_sum["total_course_outcomes"], target_doc_sum["total_course_outcomes"]
        b_t, t_t = base_doc_sum["total_topics"], target_doc_sum["total_topics"]
        highlights.append({
            "area": "Curriculum Scope & Granularity",
            "module": "Academic Structure",
            "metric": f"{b_s} → {t_s} Subjects | {b_c} → {t_c} COs | {b_t} → {t_t} Topics",
            "evidence": (
                f"Subject inventory shifted by {t_s - b_s:+d} courses, Course Outcomes expanded by {t_c - b_c:+d} "
                f"outcomes, and extracted topic coverage changed by {t_t - b_t:+d} topics from {b_name} to {t_name}."
            ),
        })

    # Semantic Comparison
    if stage5.get("available"):
        st = stage5["statistics"]
        added_names = ", ".join(s.get("subject_code", "") for s in stage5.get("newly_introduced_subjects", []))
        removed_names = ", ".join(s.get("subject_code", "") for s in stage5.get("phased_out_subjects", []))
        highlights.append({
            "area": "Semantic Syllabus Evolution",
            "module": "Semantic Syllabus Comparison",
            "metric": (
                f"{st['aligned_subjects_count']} Aligned | +{st['added_subjects_count']} Added | "
                f"-{st['removed_subjects_count']} Phased Out"
            ),
            "evidence": (
                f"Across {st['total_topics_analyzed']} analyzed topic entries: {st['unchanged_topics']} unchanged, "
                f"{st['modified_topics']} modified, {st['added_topics']} added, {st['removed_topics']} removed, "
                f"and {st['needs_review_topics']} flagged for review."
                + (f" Newly introduced: {added_names}." if added_names else "")
                + (f" Phased out: {removed_names}." if removed_names else "")
            ),
        })
    else:
        missing_modules.append("Semantic Syllabus Comparison (comparison not yet executed)")

    # Curriculum Readiness Index (CRI)
    if stage6.get("base_available") and stage6.get("target_available"):
        b_sc = stage6["baseline"]["cri_score"]
        t_sc = stage6["target"]["cri_score"]
        delta = stage6.get("overall_delta")
        imp = stage6.get("improvements") or []
        reg = stage6.get("regressions") or []
        ev_parts = [f"Overall CRI changed from {b_sc} ({stage6['baseline']['band']}) to {t_sc} ({stage6['target']['band']}), delta {delta:+.2f} pts."]
        if imp:
            ev_parts.append(f"Notable improvements: {'; '.join(imp[:3])}.")
        if reg:
            ev_parts.append(f"Dimensions showing decline: {'; '.join(reg[:2])}.")
        highlights.append({
            "area": "Curriculum Readiness Index",
            "module": "Curriculum Readiness Index (CRI)",
            "metric": f"{b_sc} → {t_sc} ({delta:+.2f} pts)",
            "evidence": " ".join(ev_parts),
        })
    else:
        missing_modules.append(stage6.get("message") or "Curriculum Readiness Index (CRI)")

    # Predictive Curriculum Risk Assessment (PCRA)
    if stage7.get("comparison_available") and stage7.get("comparison"):
        comp = stage7["comparison"]
        b_cnt = stage7["baseline"]["total_risks"]
        b_pts = stage7["baseline"]["total_risk_points"]
        t_cnt = stage7["target"]["confirmed_risks"]
        t_pts = stage7["target"]["confirmed_risk_points"]
        red_pct = float(comp.get("risk_reduction_pct") or 0.0)
        chg_str = "0.0%" if abs(red_pct) < 1e-9 else f"{-red_pct:+.1f}%"
        res_pts = comp.get("resolved_points", 0)
        pers_pts = comp.get("persistent_points", 0)
        nla_pts = comp.get("no_longer_assessable_points", 0)
        new_pts = comp.get("newly_detected_points", 0)
        highlights.append({
            "area": "Predictive Risk Trajectory",
            "module": "Predictive Curriculum Risk Assessment (PCRA)",
            "metric": f"{b_cnt} ({b_pts} pts) → {t_cnt} Confirmed ({t_pts} pts) | {chg_str} gross pts",
            "evidence": (
                f"{comp['resolved_risks_count']} baseline risks ({res_pts} pts) resolved with evidence, "
                f"{comp['persistent_risks_count']} ({pers_pts} pts) persistent across schemes, "
                f"{comp['no_longer_assessable_count']} ({nla_pts} pts) no longer assessable due to phased-out courses "
                f"(excluded from evidenced remediation), and {comp['newly_detected_risks_count']} ({new_pts} pts) newly detected confirmed risks."
                + (
                    f" ({comp['unconfirmed_findings_count']} additional unconfirmed observation under review.)"
                    if comp.get("unconfirmed_findings_count") else ""
                )
            ),
        })
    else:
        missing_modules.append(stage7.get("message") or "Predictive Curriculum Risk Assessment Comparison")

    # Bloom's Taxonomy Evaluation
    if stage8.get("base_available") and stage8.get("target_available"):
        b_h = stage8["baseline"]["hots_percentage"]
        t_h = stage8["target"]["hots_percentage"]
        h_shift = stage8.get("hots_shift_percentage")
        b_avg = stage8["baseline"]["average_cognitive_level"]
        t_avg = stage8["target"]["average_cognitive_level"]
        highlights.append({
            "area": "Cognitive Depth (Bloom's Taxonomy)",
            "module": "Bloom's Taxonomy Evaluation",
            "metric": f"{b_h}% → {t_h}% HOTS ({h_shift:+.1f}% pts) | Avg L{b_avg} → L{t_avg}",
            "evidence": stage8.get("trend_summary") or (
                f"Higher-Order Thinking Skills (L3–L6) shifted from {b_h}% to {t_h}%, and average cognitive "
                f"level moved from L{b_avg} to L{t_avg}."
            ),
        })
    else:
        missing_modules.append(stage8.get("message") or "Bloom's Taxonomy Evaluation")

    return {
        "highlights": highlights,
        "missing_modules": missing_modules,
        "interpretation_caveat": (
            "Methodological Note: Quantitative changes in topic volume, Course Outcomes, Curriculum Readiness scores, "
            "risk counts, or HOTS proportions summarize documented syllabus text and structural completeness. "
            "An increase in any numerical score does not automatically prove superior teaching quality, assessment rigor, "
            "or student attainment without independent faculty and accreditation validation."
        ),
    }


# ---------------------------------------------------------------------------
# Public Entrypoints
# ---------------------------------------------------------------------------

def get_integrated_analytics_overview(
    base_doc_id: str,
    target_doc_id: str,
) -> Dict[str, Any]:
    """
    Collects existing stored analysis results across Stages 5-8 for the selected
    baseline and target syllabus documents without fabricating missing metrics.
    """
    if not base_doc_id or not target_doc_id:
        raise AnalyticsValidationError("Both base_doc_id and target_doc_id are required.", status_code=400)

    if base_doc_id == target_doc_id:
        raise AnalyticsValidationError(
            "Baseline and Target document IDs must refer to two distinct syllabi.",
            status_code=400,
        )

    base_doc = get_document(base_doc_id)
    if not base_doc:
        raise AnalyticsValidationError(f"Baseline syllabus document '{base_doc_id}' not found.", status_code=404)

    target_doc = get_document(target_doc_id)
    if not target_doc:
        raise AnalyticsValidationError(f"Target syllabus document '{target_doc_id}' not found.", status_code=404)

    base_summary = _extract_document_summary(base_doc_id, base_doc, "Baseline Syllabus")
    target_summary = _extract_document_summary(target_doc_id, target_doc, "Target Syllabus")

    base_label = base_summary["scheme_label"]
    target_label = target_summary["scheme_label"]

    # Retrieve persisted results from existing stores
    sem_comp = _find_stored_semantic_comparison(base_doc_id, target_doc_id)

    base_cri = get_cri_analysis(base_doc_id)
    target_cri = get_cri_analysis(target_doc_id)
    cri_comp = _find_stored_cri_comparison(base_doc_id, target_doc_id)

    base_pcra = get_pcra_analysis(base_doc_id)
    target_pcra = get_pcra_analysis(target_doc_id)
    pcra_comp = _find_stored_pcra_comparison(base_doc_id, target_doc_id)

    base_blooms = get_blooms_analysis(base_doc_id)
    target_blooms = get_blooms_analysis(target_doc_id)
    blooms_comp = _find_stored_blooms_comparison(base_doc_id, target_doc_id)

    stage5 = _build_stage5_section(sem_comp)
    stage6 = _build_stage6_section(base_cri, target_cri, cri_comp, base_label, target_label)
    stage7 = _build_stage7_section(base_pcra, target_pcra, pcra_comp)
    stage8 = _build_stage8_section(base_blooms, target_blooms, blooms_comp, base_label, target_label)

    availability = {
        "stage5_semantic_comparison": stage5["status"],
        "stage6_cri": stage6["status"],
        "stage7_pcra": stage7["status"],
        "stage8_blooms": stage8["status"],
    }

    statuses = list(availability.values())
    if all(s == "complete" for s in statuses):
        overall_status = "complete"
    elif any(s in ("complete", "partial") for s in statuses):
        overall_status = "partial"
    else:
        overall_status = "not_analyzed"

    kpis = _build_kpis(base_summary, target_summary, stage5, stage6, stage7, stage8)
    evolution = _build_evolution_summary(base_summary, target_summary, stage5, stage6, stage7, stage8)

    return {
        "success": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": overall_status,
        "data_availability": availability,
        "documents": {
            "baseline": base_summary,
            "target": target_summary,
        },
        "kpis": kpis,
        "stage5_semantic_comparison": stage5,
        "stage6_cri": stage6,
        "stage7_pcra": stage7,
        "stage8_blooms": stage8,
        "curriculum_evolution": evolution,
    }


def invalidate_document_caches(doc_id: str) -> None:
    """Invalidates all derived analytical caches whenever a document's structured content changes."""
    invalidate_comparisons_for_doc(doc_id)
    invalidate_cri_for_doc(doc_id)
    invalidate_pcra_for_doc(doc_id)
    invalidate_blooms_for_doc(doc_id)


def run_missing_integrated_analytics(
    base_doc_id: str,
    target_doc_id: str,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """
    Executes only missing Stage 5-8 evaluations (or all if force_refresh=True),
    persists results into the existing module stores, and returns the consolidated overview.
    """
    if not base_doc_id or not target_doc_id:
        raise AnalyticsValidationError("Both base_doc_id and target_doc_id are required.", status_code=400)

    if base_doc_id == target_doc_id:
        raise AnalyticsValidationError(
            "Baseline and Target document IDs must refer to two distinct syllabi.",
            status_code=400,
        )

    base_doc = get_document(base_doc_id)
    if not base_doc:
        raise AnalyticsValidationError(f"Baseline syllabus document '{base_doc_id}' not found.", status_code=404)

    target_doc = get_document(target_doc_id)
    if not target_doc:
        raise AnalyticsValidationError(f"Target syllabus document '{target_doc_id}' not found.", status_code=404)

    base_struct = base_doc.get("structured_data")
    target_struct = target_doc.get("structured_data")
    if not base_struct or not target_struct:
        raise AnalyticsValidationError(
            "Both baseline and target syllabus documents must be structured before running integrated analytics.",
            status_code=400,
        )

    base_label = _derive_scheme_label(base_doc, "Baseline Syllabus")
    target_label = _derive_scheme_label(target_doc, "Target Syllabus")
    base_owner = base_doc.get("owner_user_id")
    target_owner = target_doc.get("owner_user_id")
    pair_owner = base_owner or target_owner

    # Stage 5: Semantic Comparison
    if force_refresh:
        invalidate_comparisons_for_doc(base_doc_id, target_doc_id)
    if force_refresh or not _find_stored_semantic_comparison(base_doc_id, target_doc_id):
        sem_res = compare_syllabuses(base_doc_id=base_doc_id, target_doc_id=target_doc_id)
        if pair_owner and isinstance(sem_res, dict) and sem_res.get("comparison_id"):
            sem_res["owner_user_id"] = pair_owner
            comparison_store.save_comparison(sem_res["comparison_id"], sem_res)

    # Stage 6: CRI
    if force_refresh:
        invalidate_cri_for_doc(base_doc_id, target_doc_id)
    base_cri = None if force_refresh else get_cri_analysis(base_doc_id)
    if not base_cri:
        base_cri = calculate_cri(base_struct, doc_id=base_doc_id)
        if base_owner:
            base_cri["owner_user_id"] = base_owner
        save_cri_analysis(base_cri["analysis_id"], base_cri)
        save_cri_analysis(base_doc_id, base_cri)

    target_cri = None if force_refresh else get_cri_analysis(target_doc_id)
    if not target_cri:
        target_cri = calculate_cri(target_struct, doc_id=target_doc_id)
        if target_owner:
            target_cri["owner_user_id"] = target_owner
        save_cri_analysis(target_cri["analysis_id"], target_cri)
        save_cri_analysis(target_doc_id, target_cri)

    if force_refresh or not _find_stored_cri_comparison(base_doc_id, target_doc_id):
        cri_comp = compare_cri(base_cri, target_cri, base_label=base_label, target_label=target_label)
        if pair_owner:
            cri_comp["owner_user_id"] = pair_owner
        save_cri_comparison(cri_comp["comparison_id"], cri_comp)

    # Stage 7: PCRA
    if force_refresh:
        invalidate_pcra_for_doc(base_doc_id, target_doc_id)
    base_pcra = None if force_refresh else get_pcra_analysis(base_doc_id)
    if not base_pcra:
        base_pcra = analyze_curriculum_risks(base_struct, doc_id=base_doc_id, cri_analysis=base_cri)
        if base_owner:
            base_pcra["owner_user_id"] = base_owner
        save_pcra_analysis(base_pcra["analysis_id"], base_pcra)
        save_pcra_analysis(base_doc_id, base_pcra)

    target_pcra = None if force_refresh else get_pcra_analysis(target_doc_id)
    if not target_pcra:
        target_pcra = analyze_curriculum_risks(target_struct, doc_id=target_doc_id, cri_analysis=target_cri)
        if target_owner:
            target_pcra["owner_user_id"] = target_owner
        save_pcra_analysis(target_pcra["analysis_id"], target_pcra)
        save_pcra_analysis(target_doc_id, target_pcra)

    if force_refresh or not _find_stored_pcra_comparison(base_doc_id, target_doc_id):
        sub_map = None
        phased_out = None
        try:
            aligned, removed, _, _ = align_subjects(
                base_struct.get("subjects", []),
                target_struct.get("subjects", []),
            )
            sub_map = {
                a["base_subject"]["subject_code"]: a["target_subject"]["subject_code"]
                for a in aligned
            }
            phased_out = {r["subject_code"] for r in removed}
        except Exception:
            sub_map = None
            phased_out = None

        pcra_comp = compare_curriculum_risks(
            base_pcra=base_pcra,
            target_pcra=target_pcra,
            base_label=base_label,
            target_label=target_label,
            subject_alignment_map=sub_map,
            phased_out_subjects=phased_out,
        )
        if pair_owner:
            pcra_comp["owner_user_id"] = pair_owner
        save_pcra_comparison(pcra_comp["comparison_id"], pcra_comp)

    # Stage 8: Bloom's Taxonomy
    if force_refresh:
        invalidate_blooms_for_doc(base_doc_id, target_doc_id)
    base_blooms = None if force_refresh else get_blooms_analysis(base_doc_id)
    if not base_blooms:
        base_blooms = analyze_blooms_taxonomy(base_struct, doc_id=base_doc_id)
        if base_owner:
            base_blooms["owner_user_id"] = base_owner
        save_blooms_analysis(base_blooms["analysis_id"], base_blooms)
        save_blooms_analysis(base_doc_id, base_blooms)

    target_blooms = None if force_refresh else get_blooms_analysis(target_doc_id)
    if not target_blooms:
        target_blooms = analyze_blooms_taxonomy(target_struct, doc_id=target_doc_id)
        if target_owner:
            target_blooms["owner_user_id"] = target_owner
        save_blooms_analysis(target_blooms["analysis_id"], target_blooms)
        save_blooms_analysis(target_doc_id, target_blooms)

    if force_refresh or not _find_stored_blooms_comparison(base_doc_id, target_doc_id):
        blooms_comp = compare_blooms_taxonomy(
            base_analysis=base_blooms,
            target_analysis=target_blooms,
            base_label=base_label,
            target_label=target_label,
        )
        if pair_owner:
            blooms_comp["owner_user_id"] = pair_owner
        save_blooms_comparison(blooms_comp["comparison_id"], blooms_comp)
        save_blooms_comparison(f"{base_doc_id}_{target_doc_id}", blooms_comp)

    return get_integrated_analytics_overview(base_doc_id=base_doc_id, target_doc_id=target_doc_id)
