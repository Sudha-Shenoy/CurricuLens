"""
CurricuLens Comparison Store Service
Manages persistence of semantic syllabus comparison results.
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

COMPARISONS_DIR = get_subdir("comparisons")

_COMPARISON_CACHE: Dict[str, Dict[str, Any]] = {}


def reload_storage_paths() -> None:
    """Refreshes COMPARISONS_DIR and clears in-memory comparison cache."""
    global COMPARISONS_DIR
    with get_store_lock("comparisons"):
        COMPARISONS_DIR = get_subdir("comparisons")
        _COMPARISON_CACHE.clear()


def clear_memory_cache() -> None:
    """Clears only in-memory comparison cache without deleting disk records."""
    with get_store_lock("comparisons"):
        _COMPARISON_CACHE.clear()


def _get_file_path(comp_id: str) -> Optional[Path]:
    """Returns traversal-safe filesystem path for a cached comparison JSON."""
    if not is_valid_identifier(comp_id):
        return None
    return safe_resolve_child(COMPARISONS_DIR, f"{comp_id}.json")


def save_comparison(comp_id: str, comp_data: Dict[str, Any]) -> None:
    """Saves comparison result atomically to cache and disk."""
    if not comp_id or not is_valid_identifier(comp_id):
        return
    with get_store_lock("comparisons"):
        _COMPARISON_CACHE[comp_id] = comp_data
        file_path = _get_file_path(comp_id)
        if not file_path:
            return
        try:
            atomic_write_json(file_path, comp_data)
        except Exception as e:
            print(f"[ComparisonStore] Warning: Failed to persist comparison {comp_id} to disk: {e}")


def get_comparison(comp_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves a comparison result by comp_id."""
    if not comp_id or not is_valid_identifier(comp_id):
        return None

    with get_store_lock("comparisons"):
        if comp_id in _COMPARISON_CACHE:
            return _COMPARISON_CACHE[comp_id]

        file_path = _get_file_path(comp_id)
        if file_path and file_path.exists():
            data = safe_read_json(file_path, store_label="ComparisonStore")
            if isinstance(data, dict):
                _COMPARISON_CACHE[comp_id] = data
                return data
    return None


def get_all_comparisons() -> List[Dict[str, Any]]:
    """Retrieves all comparisons currently saved."""
    with get_store_lock("comparisons"):
        if COMPARISONS_DIR.exists():
            for json_file in list(COMPARISONS_DIR.glob("*.json")):
                cid = json_file.stem
                if cid not in _COMPARISON_CACHE and is_valid_identifier(cid):
                    data = safe_read_json(json_file, store_label="ComparisonStore")
                    if isinstance(data, dict):
                        _COMPARISON_CACHE[cid] = data
        return safe_cache_values(_COMPARISON_CACHE)


def delete_comparison(comp_id: str) -> bool:
    """Deletes a comparison from cache and disk."""
    if not is_valid_identifier(comp_id):
        return False
    with get_store_lock("comparisons"):
        removed = _COMPARISON_CACHE.pop(comp_id, None) is not None
        file_path = _get_file_path(comp_id)
        if file_path and file_path.exists():
            try:
                file_path.unlink()
                removed = True
            except Exception:
                pass
        return removed


def invalidate_comparisons_for_doc(doc_id: str, target_doc_id: Optional[str] = None) -> int:
    """Invalidates cached/persisted semantic comparisons referencing doc_id (or an exact pair)."""
    if not doc_id:
        return 0
    to_delete = []
    for comp in get_all_comparisons():
        b_id = (comp.get("base_document") or {}).get("doc_id")
        t_id = (comp.get("target_document") or {}).get("doc_id")
        cid = comp.get("comparison_id")
        if not cid:
            continue
        if target_doc_id:
            if b_id == doc_id and t_id == target_doc_id:
                to_delete.append(cid)
        elif b_id == doc_id or t_id == doc_id:
            to_delete.append(cid)
    return sum(1 for cid in to_delete if delete_comparison(cid))


def apply_manual_review(
    comp_id: str,
    match_id: str,
    action: str,
    user_notes: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Applies manual review decisions on a comparison result.
    Actions supported:
    - 'confirm_match': Confirms a suggested match (reclassifies 'needs_review' -> 'modified' or 'unchanged')
    - 'reject_match': Rejects match (splits matched pair into 1 'removed' topic and 1 'added' topic)
    - 'mark_added': Reclassifies topic as newly added
    - 'mark_removed': Reclassifies topic as removed
    - 'mark_unchanged': Manually forces unchanged classification
    - 'mark_modified': Manually forces modified classification
    """
    comp = get_comparison(comp_id)
    if not comp:
        return None

    updated = False
    subjects = comp.get("subject_comparisons", [])

    for sub in subjects:
        for topic_item in sub.get("topic_comparisons", []):
            if topic_item.get("match_id") == match_id:
                prev_class = topic_item.get("classification")
                topic_item["review_status"] = "manually_reviewed"
                topic_item["user_action"] = action
                if user_notes:
                    topic_item["user_notes"] = user_notes

                if action == "confirm_match":
                    sim = topic_item.get("similarity_score", 0.0)
                    topic_item["classification"] = "unchanged" if sim >= 0.80 else "modified"
                    topic_item["category"] = topic_item["classification"]
                    topic_item["explanation"] += f" [User confirmed match ({action}).]"
                elif action == "reject_match":
                    topic_item["classification"] = "removed"
                    topic_item["category"] = "removed"
                    topic_item["target_topic"] = None
                    topic_item["target_unit"] = None
                    topic_item["target_page"] = None
                    topic_item["similarity_score"] = 0.0
                    topic_item["similarity"] = 0.0
                    topic_item["explanation"] = f"User rejected match: Base topic marked removed. [Notes: {user_notes or 'None'}]"
                elif action in ("mark_added", "mark_removed", "mark_unchanged", "mark_modified"):
                    target_class = action.replace("mark_", "")
                    topic_item["classification"] = target_class
                    topic_item["category"] = target_class
                    topic_item["explanation"] += f" [User override: marked as {target_class}.]"

                updated = True
                break
        if updated:
            break

    if updated:
        # Recompute overall statistics dynamically
        all_topics = [
            t for s in comp.get("subject_comparisons", [])
            for t in s.get("topic_comparisons", [])
        ]
        comp["all_topic_comparisons"] = all_topics
        comp["comparison_statistics"]["unchanged_topics"] = sum(1 for t in all_topics if (t.get("classification") == "unchanged" or t.get("category") == "unchanged"))
        comp["comparison_statistics"]["modified_topics"] = sum(1 for t in all_topics if (t.get("classification") == "modified" or t.get("category") == "modified"))
        comp["comparison_statistics"]["added_topics"] = sum(1 for t in all_topics if (t.get("classification") == "added" or t.get("category") == "added"))
        comp["comparison_statistics"]["removed_topics"] = sum(1 for t in all_topics if (t.get("classification") == "removed" or t.get("category") == "removed"))
        comp["comparison_statistics"]["needs_review_topics"] = sum(1 for t in all_topics if (t.get("classification") == "needs_review" or t.get("category") == "needs_review"))
        comp["comparison_statistics"]["manually_reviewed_count"] = sum(1 for t in all_topics if t.get("review_status") == "manually_reviewed")

        save_comparison(comp_id, comp)
        return comp

    return None
