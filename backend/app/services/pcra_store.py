"""
CurricuLens Predictive Curriculum Risk Assessment (PCRA) Store Service
Manages persistence of PCRA evaluations, risk registers, and comparative risk analyses.
Supports in-memory caching, review status updates, and disk-based JSON persistence.
"""

from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List

from app.services.storage_utils import (
    get_subdir,
    get_store_lock,
    is_valid_identifier,
    safe_resolve_child,
    atomic_write_json,
    safe_read_json,
    safe_cache_values,
)

PCRA_DIR = get_subdir("pcra")

_PCRA_CACHE: Dict[str, Dict[str, Any]] = {}
_PCRA_COMP_CACHE: Dict[str, Dict[str, Any]] = {}


def reload_storage_paths() -> None:
    """Refreshes PCRA_DIR and clears in-memory PCRA caches."""
    global PCRA_DIR
    with get_store_lock("pcra"):
        PCRA_DIR = get_subdir("pcra")
        _PCRA_CACHE.clear()
        _PCRA_COMP_CACHE.clear()


def clear_memory_cache() -> None:
    """Clears only in-memory PCRA caches without deleting disk records."""
    with get_store_lock("pcra"):
        _PCRA_CACHE.clear()
        _PCRA_COMP_CACHE.clear()


def _get_file_path(analysis_id: str) -> Optional[Path]:
    """Returns traversal-safe filesystem path for a cached PCRA analysis JSON."""
    if not is_valid_identifier(analysis_id):
        return None
    return safe_resolve_child(PCRA_DIR, f"{analysis_id}.json")


def _get_comp_file_path(comp_id: str) -> Optional[Path]:
    """Returns traversal-safe filesystem path for a cached PCRA comparison JSON."""
    if not is_valid_identifier(comp_id):
        return None
    return safe_resolve_child(PCRA_DIR, f"comp_{comp_id}.json")


def save_pcra_analysis(analysis_id: str, data: Dict[str, Any]) -> None:
    """Saves PCRA analysis atomically to in-memory cache and disk."""
    if not analysis_id or not is_valid_identifier(analysis_id):
        return
    with get_store_lock("pcra"):
        _PCRA_CACHE[analysis_id] = data
        file_path = _get_file_path(analysis_id)
        if not file_path:
            return
        try:
            atomic_write_json(file_path, data)
        except Exception as e:
            print(f"[PCRAStore] Warning: Failed to persist PCRA analysis {analysis_id} to disk: {e}")


def get_pcra_analysis(analysis_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves a PCRA analysis by analysis_id or doc_id."""
    if not analysis_id or not is_valid_identifier(analysis_id):
        return None

    with get_store_lock("pcra"):
        if analysis_id in _PCRA_CACHE:
            return _PCRA_CACHE[analysis_id]

        file_path = _get_file_path(analysis_id)
        if file_path and file_path.exists():
            data = safe_read_json(file_path, store_label="PCRAStore")
            if isinstance(data, dict):
                _PCRA_CACHE[analysis_id] = data
                return data
    return None


def save_pcra_comparison(comp_id: str, data: Dict[str, Any]) -> None:
    """Saves PCRA comparative risk analysis atomically to cache and disk."""
    if not comp_id or not is_valid_identifier(comp_id):
        return
    with get_store_lock("pcra"):
        _PCRA_COMP_CACHE[comp_id] = data
        file_path = _get_comp_file_path(comp_id)
        if not file_path:
            return
        try:
            atomic_write_json(file_path, data)
        except Exception as e:
            print(f"[PCRAStore] Warning: Failed to persist PCRA comparison {comp_id} to disk: {e}")


def get_pcra_comparison(comp_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves a PCRA comparison by comp_id."""
    if not comp_id or not is_valid_identifier(comp_id):
        return None

    with get_store_lock("pcra"):
        if comp_id in _PCRA_COMP_CACHE:
            return _PCRA_COMP_CACHE[comp_id]

        file_path = _get_comp_file_path(comp_id)
        if file_path and file_path.exists():
            data = safe_read_json(file_path, store_label="PCRAStore")
            if isinstance(data, dict):
                _PCRA_COMP_CACHE[comp_id] = data
                return data
    return None


def update_risk_status(
    analysis_or_doc_id: str,
    risk_id: str,
    new_status: str,
    user_notes: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Updates the review status and notes for a specific risk record within an analysis.
    Supported statuses: 'Open', 'Under Review', 'Resolved', 'Accepted Risk'
    """
    analysis = get_pcra_analysis(analysis_or_doc_id)
    if not analysis:
        return None

    valid_statuses = {"Open", "Under Review", "Resolved", "Accepted Risk"}
    normalized_status = next((s for s in valid_statuses if s.lower() == new_status.lower()), None)
    if not normalized_status:
        normalized_status = new_status

    risk_found = False
    for risk in analysis.get("risks", []):
        if risk.get("risk_id") == risk_id:
            risk["review_status"] = normalized_status
            if user_notes is not None:
                risk["review_notes"] = user_notes
            risk["status_updated_at"] = datetime.now(timezone.utc).isoformat()
            risk_found = True
            break

    if not risk_found:
        return None

    # Recalculate summary review status counts
    status_counts = {"open": 0, "under_review": 0, "resolved": 0, "accepted_risk": 0}
    for r in analysis.get("risks", []):
        st = r.get("review_status", "Open").lower().replace(" ", "_")
        if st in status_counts:
            status_counts[st] += 1
        else:
            status_counts["open"] += 1

    if "summary" in analysis:
        analysis["summary"]["status_counts"] = status_counts

    # Persist updated analysis
    save_pcra_analysis(analysis["analysis_id"], analysis)
    if analysis.get("doc_id"):
        save_pcra_analysis(analysis["doc_id"], analysis)

    return analysis


def get_all_pcra_analyses() -> List[Dict[str, Any]]:
    """Retrieves all saved PCRA analyses."""
    with get_store_lock("pcra"):
        if PCRA_DIR.exists():
            for json_file in list(PCRA_DIR.glob("*.json")):
                if json_file.stem.startswith("comp_"):
                    continue
                aid = json_file.stem
                if aid not in _PCRA_CACHE and is_valid_identifier(aid):
                    data = safe_read_json(json_file, store_label="PCRAStore")
                    if isinstance(data, dict):
                        _PCRA_CACHE[aid] = data
        return safe_cache_values(_PCRA_CACHE)


def _delete_pcra_entry(path: Path, key: str, cache: Dict[str, Dict[str, Any]]) -> None:
    cache.pop(key, None)
    if path.exists():
        try:
            path.unlink()
        except Exception:
            pass


def invalidate_pcra_for_doc(doc_id: str, target_doc_id: Optional[str] = None) -> None:
    """Removes cached/persisted PCRA single-doc and comparison entries for doc_id (or an exact pair)."""
    if not doc_id:
        return
    if not target_doc_id:
        existing = get_pcra_analysis(doc_id)
        if existing and existing.get("analysis_id"):
            _delete_pcra_entry(_get_file_path(existing["analysis_id"]), existing["analysis_id"], _PCRA_CACHE)
        _delete_pcra_entry(_get_file_path(doc_id), doc_id, _PCRA_CACHE)

    if PCRA_DIR.exists():
        for json_file in list(PCRA_DIR.glob("comp_*.json")):
            cid = json_file.stem.replace("comp_", "", 1)
            data = get_pcra_comparison(cid)
            if not data:
                continue
            b_id = (data.get("base_doc") or {}).get("doc_id")
            t_id = (data.get("target_doc") or {}).get("doc_id")
            match = (b_id == doc_id and t_id == target_doc_id) if target_doc_id else (b_id == doc_id or t_id == doc_id)
            if match:
                _delete_pcra_entry(json_file, cid, _PCRA_COMP_CACHE)
