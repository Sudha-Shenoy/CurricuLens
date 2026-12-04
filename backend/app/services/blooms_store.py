"""
CurricuLens Bloom's Taxonomy Store Service
Manages persistence, caching, and faculty review updates for
Course Outcome Bloom's classifications and version comparisons.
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
)

BLOOMS_DIR = get_subdir("blooms")

_BLOOMS_CACHE: Dict[str, Dict[str, Any]] = {}
_BLOOMS_COMP_CACHE: Dict[str, Dict[str, Any]] = {}


def reload_storage_paths() -> None:
    """Refreshes BLOOMS_DIR and clears in-memory Bloom's caches."""
    global BLOOMS_DIR
    with get_store_lock("blooms"):
        BLOOMS_DIR = get_subdir("blooms")
        _BLOOMS_CACHE.clear()
        _BLOOMS_COMP_CACHE.clear()


def clear_memory_cache() -> None:
    """Clears only in-memory Bloom's caches without deleting disk records."""
    with get_store_lock("blooms"):
        _BLOOMS_CACHE.clear()
        _BLOOMS_COMP_CACHE.clear()


def _get_file_path(analysis_id: str) -> Optional[Path]:
    """Returns traversal-safe filesystem path for a cached Bloom's analysis JSON."""
    if not is_valid_identifier(analysis_id):
        return None
    return safe_resolve_child(BLOOMS_DIR, f"{analysis_id}.json")


def _get_comp_file_path(comp_id: str) -> Optional[Path]:
    """Returns traversal-safe filesystem path for a cached Bloom's comparison JSON."""
    if not is_valid_identifier(comp_id):
        return None
    return safe_resolve_child(BLOOMS_DIR, f"comp_{comp_id}.json")


def save_blooms_analysis(analysis_id: str, data: Dict[str, Any]) -> None:
    """Saves Bloom's analysis atomically to in-memory cache and disk."""
    if not analysis_id or not is_valid_identifier(analysis_id):
        return
    with get_store_lock("blooms"):
        _BLOOMS_CACHE[analysis_id] = data
        file_path = _get_file_path(analysis_id)
        if not file_path:
            return
        try:
            atomic_write_json(file_path, data)
        except Exception as e:
            print(f"[BloomsStore] Warning: Failed to persist analysis {analysis_id} to disk: {e}")


def get_blooms_analysis(analysis_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves a Bloom's analysis by analysis_id or doc_id."""
    if not analysis_id or not is_valid_identifier(analysis_id):
        return None

    with get_store_lock("blooms"):
        if analysis_id in _BLOOMS_CACHE:
            return _BLOOMS_CACHE[analysis_id]

        file_path = _get_file_path(analysis_id)
        if file_path and file_path.exists():
            data = safe_read_json(file_path, store_label="BloomsStore")
            if isinstance(data, dict):
                _BLOOMS_CACHE[analysis_id] = data
                return data
    return None


def save_blooms_comparison(comp_id: str, data: Dict[str, Any]) -> None:
    """Saves Bloom's comparative analysis atomically to cache and disk."""
    if not comp_id or not is_valid_identifier(comp_id):
        return
    with get_store_lock("blooms"):
        _BLOOMS_COMP_CACHE[comp_id] = data
        file_path = _get_comp_file_path(comp_id)
        if not file_path:
            return
        try:
            atomic_write_json(file_path, data)
        except Exception as e:
            print(f"[BloomsStore] Warning: Failed to persist comparison {comp_id} to disk: {e}")


def get_blooms_comparison(comp_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves a cached Bloom's comparison by comparison ID."""
    if not comp_id or not is_valid_identifier(comp_id):
        return None

    with get_store_lock("blooms"):
        if comp_id in _BLOOMS_COMP_CACHE:
            return _BLOOMS_COMP_CACHE[comp_id]

        file_path = _get_comp_file_path(comp_id)
        if file_path and file_path.exists():
            data = safe_read_json(file_path, store_label="BloomsStore")
            if isinstance(data, dict):
                _BLOOMS_COMP_CACHE[comp_id] = data
                return data
    return None


def update_co_review_status(
    id_or_doc_id: str,
    outcome_id: str,
    subject_code: str,
    status: str,
    notes: Optional[str] = None,
    overridden_level: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Updates review status, explanatory faculty notes, and optional overridden level
    for a specific Course Outcome record.
    """
    analysis = get_blooms_analysis(id_or_doc_id)
    if not analysis:
        return None

    updated = False
    now_str = datetime.now(timezone.utc).isoformat()

    outcomes = analysis.get("evaluated_outcomes", [])
    for co in outcomes:
        target_co_id = co.get("outcome_id")
        target_subj = co.get("subject_code")
        if target_co_id == outcome_id and (not subject_code or target_subj == subject_code):
            co["review_status"] = status
            if notes is not None:
                co["review_notes"] = notes
            if overridden_level:
                co["faculty_overridden_level"] = overridden_level
                co["effective_blooms_level"] = overridden_level
            co["reviewed_at"] = now_str
            updated = True
            break

    if updated:
        # Recompute summary statistics dynamically
        review_counts = {"Verified": 0, "Needs Faculty Review": 0, "Under Review": 0, "Disputed": 0}
        for co in outcomes:
            st = co.get("review_status", "Needs Faculty Review")
            if st in review_counts:
                review_counts[st] += 1
            else:
                review_counts[st] = 1
        analysis["review_summary"] = review_counts
        analysis["updated_at"] = now_str

        # Re-save to cache and disk
        save_blooms_analysis(analysis.get("analysis_id", id_or_doc_id), analysis)
        save_blooms_analysis(analysis.get("doc_id", id_or_doc_id), analysis)
        return analysis

    return None


def get_all_blooms_analyses() -> List[Dict[str, Any]]:
    """Returns a list of all persisted Bloom's analyses with summary metadata."""
    results = []
    seen_ids = set()

    for file_path in BLOOMS_DIR.glob("*.json"):
        if file_path.name.startswith("comp_"):
            continue
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                aid = data.get("analysis_id")
                if aid and aid not in seen_ids:
                    seen_ids.add(aid)
                    results.append({
                        "analysis_id": aid,
                        "doc_id": data.get("doc_id"),
                        "total_outcomes": data.get("total_outcomes", 0),
                        "created_at": data.get("created_at"),
                        "distribution": data.get("distribution", {}),
                    })
        except Exception:
            continue

    return results


def _delete_blooms_entry(path: Path, key: str, cache: Dict[str, Dict[str, Any]]) -> None:
    cache.pop(key, None)
    if path.exists():
        try:
            path.unlink()
        except Exception:
            pass


def invalidate_blooms_for_doc(doc_id: str, target_doc_id: Optional[str] = None) -> None:
    """Removes cached/persisted Bloom's single-doc and comparison entries for doc_id (or an exact pair)."""
    if not doc_id:
        return
    if not target_doc_id:
        existing = get_blooms_analysis(doc_id)
        if existing and existing.get("analysis_id"):
            _delete_blooms_entry(_get_file_path(existing["analysis_id"]), existing["analysis_id"], _BLOOMS_CACHE)
        _delete_blooms_entry(_get_file_path(doc_id), doc_id, _BLOOMS_CACHE)

    if BLOOMS_DIR.exists():
        for json_file in list(BLOOMS_DIR.glob("comp_*.json")):
            cid = json_file.stem.replace("comp_", "", 1)
            data = get_blooms_comparison(cid)
            if not data:
                continue
            b_id = data.get("baseline_doc_id")
            t_id = data.get("target_doc_id")
            match = (b_id == doc_id and t_id == target_doc_id) if target_doc_id else (b_id == doc_id or t_id == doc_id)
            if match:
                _delete_blooms_entry(json_file, cid, _BLOOMS_COMP_CACHE)
        if target_doc_id:
            pair_key = f"{doc_id}_{target_doc_id}"
            _delete_blooms_entry(_get_comp_file_path(pair_key), pair_key, _BLOOMS_COMP_CACHE)
