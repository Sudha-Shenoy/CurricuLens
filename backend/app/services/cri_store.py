"""
CurricuLens Curriculum Readiness Index (CRI) Store Service
Manages persistence of CRI evaluation results and CRI comparison analyses.
Supports in-memory caching and disk-based session persistence.
"""

from pathlib import Path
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

CRI_DIR = get_subdir("cri")

_CRI_CACHE: Dict[str, Dict[str, Any]] = {}
_CRI_COMPARISON_CACHE: Dict[str, Dict[str, Any]] = {}


def reload_storage_paths() -> None:
    """Refreshes CRI_DIR and clears in-memory CRI caches."""
    global CRI_DIR
    with get_store_lock("cri"):
        CRI_DIR = get_subdir("cri")
        _CRI_CACHE.clear()
        _CRI_COMPARISON_CACHE.clear()


def clear_memory_cache() -> None:
    """Clears only in-memory CRI caches without deleting disk records."""
    with get_store_lock("cri"):
        _CRI_CACHE.clear()
        _CRI_COMPARISON_CACHE.clear()


def _get_file_path(analysis_id: str) -> Optional[Path]:
    """Returns traversal-safe filesystem path for a cached CRI analysis JSON."""
    if not is_valid_identifier(analysis_id):
        return None
    return safe_resolve_child(CRI_DIR, f"{analysis_id}.json")


def _get_comp_file_path(comp_id: str) -> Optional[Path]:
    """Returns traversal-safe filesystem path for a cached CRI comparison JSON."""
    if not is_valid_identifier(comp_id):
        return None
    return safe_resolve_child(CRI_DIR, f"comp_{comp_id}.json")


def save_cri_analysis(analysis_id: str, data: Dict[str, Any]) -> None:
    """Saves CRI analysis atomically to cache and disk."""
    if not analysis_id or not is_valid_identifier(analysis_id):
        return
    with get_store_lock("cri"):
        _CRI_CACHE[analysis_id] = data
        file_path = _get_file_path(analysis_id)
        if not file_path:
            return
        try:
            atomic_write_json(file_path, data)
        except Exception as e:
            print(f"[CRIStore] Warning: Failed to persist CRI analysis {analysis_id} to disk: {e}")


def get_cri_analysis(analysis_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves a CRI analysis by analysis_id or doc_id."""
    if not analysis_id or not is_valid_identifier(analysis_id):
        return None

    with get_store_lock("cri"):
        if analysis_id in _CRI_CACHE:
            return _CRI_CACHE[analysis_id]

        file_path = _get_file_path(analysis_id)
        if file_path and file_path.exists():
            data = safe_read_json(file_path, store_label="CRIStore")
            if isinstance(data, dict):
                _CRI_CACHE[analysis_id] = data
                return data
    return None


def save_cri_comparison(comp_id: str, data: Dict[str, Any]) -> None:
    """Saves CRI comparison result atomically to cache and disk."""
    if not comp_id or not is_valid_identifier(comp_id):
        return
    with get_store_lock("cri"):
        _CRI_COMPARISON_CACHE[comp_id] = data
        file_path = _get_comp_file_path(comp_id)
        if not file_path:
            return
        try:
            atomic_write_json(file_path, data)
        except Exception as e:
            print(f"[CRIStore] Warning: Failed to persist CRI comparison {comp_id} to disk: {e}")


def get_cri_comparison(comp_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves a CRI comparison by comp_id."""
    if not comp_id or not is_valid_identifier(comp_id):
        return None

    with get_store_lock("cri"):
        if comp_id in _CRI_COMPARISON_CACHE:
            return _CRI_COMPARISON_CACHE[comp_id]

        file_path = _get_comp_file_path(comp_id)
        if file_path and file_path.exists():
            data = safe_read_json(file_path, store_label="CRIStore")
            if isinstance(data, dict):
                _CRI_COMPARISON_CACHE[comp_id] = data
                return data
    return None


def get_all_cri_analyses() -> List[Dict[str, Any]]:
    """Retrieves all saved CRI analyses."""
    with get_store_lock("cri"):
        if CRI_DIR.exists():
            for json_file in list(CRI_DIR.glob("*.json")):
                if json_file.stem.startswith("comp_"):
                    continue
                aid = json_file.stem
                if aid not in _CRI_CACHE and is_valid_identifier(aid):
                    data = safe_read_json(json_file, store_label="CRIStore")
                    if isinstance(data, dict):
                        _CRI_CACHE[aid] = data
        return safe_cache_values(_CRI_CACHE)


def _delete_cri_entry(path: Path, key: str, cache: Dict[str, Dict[str, Any]]) -> None:
    cache.pop(key, None)
    if path.exists():
        try:
            path.unlink()
        except Exception:
            pass


def invalidate_cri_for_doc(doc_id: str, target_doc_id: Optional[str] = None) -> None:
    """Removes cached/persisted CRI single-doc and comparison entries for doc_id (or an exact pair)."""
    if not doc_id:
        return
    if not target_doc_id:
        existing = get_cri_analysis(doc_id)
        if existing and existing.get("analysis_id"):
            _delete_cri_entry(_get_file_path(existing["analysis_id"]), existing["analysis_id"], _CRI_CACHE)
        _delete_cri_entry(_get_file_path(doc_id), doc_id, _CRI_CACHE)

    if CRI_DIR.exists():
        for json_file in list(CRI_DIR.glob("comp_*.json")):
            cid = json_file.stem.replace("comp_", "", 1)
            data = get_cri_comparison(cid)
            if not data:
                continue
            b_id = (data.get("baseline") or {}).get("doc_id")
            t_id = (data.get("target") or {}).get("doc_id")
            match = (b_id == doc_id and t_id == target_doc_id) if target_doc_id else (b_id == doc_id or t_id == doc_id)
            if match:
                _delete_cri_entry(json_file, cid, _CRI_COMPARISON_CACHE)
