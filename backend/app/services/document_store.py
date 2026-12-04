"""
CurricuLens Document Store Service
Provides in-memory session persistence backed by atomic JSON file storage and
raw uploaded PDF archival under the configurable persistent data directory.
"""

from pathlib import Path
from typing import Dict, Any, Optional, List

from app.services.storage_utils import (
    get_subdir,
    get_store_lock,
    is_valid_identifier,
    safe_resolve_child,
    atomic_write_json,
    atomic_write_bytes,
    safe_read_json,
    safe_cache_values,
)

SESSIONS_DIR = get_subdir("sessions")
UPLOADS_DIR = get_subdir("uploads")

_DOCUMENT_CACHE: Dict[str, Dict[str, Any]] = {}


def reload_storage_paths() -> None:
    """Refreshes storage directories and clears in-memory document cache."""
    global SESSIONS_DIR, UPLOADS_DIR
    with get_store_lock("documents"):
        SESSIONS_DIR = get_subdir("sessions")
        UPLOADS_DIR = get_subdir("uploads")
        _DOCUMENT_CACHE.clear()


def clear_memory_cache() -> None:
    """Clears only in-memory document cache without deleting disk records."""
    with get_store_lock("documents"):
        _DOCUMENT_CACHE.clear()


def _get_file_path(doc_id: str) -> Optional[Path]:
    """Returns traversal-safe filesystem path for a cached document JSON."""
    if not is_valid_identifier(doc_id):
        return None
    return safe_resolve_child(SESSIONS_DIR, f"{doc_id}.json")


def save_uploaded_pdf(doc_id: str, raw_bytes: bytes) -> Optional[Path]:
    """Persists raw uploaded PDF bytes safely inside UPLOADS_DIR."""
    if not is_valid_identifier(doc_id) or not raw_bytes:
        return None
    target_path = safe_resolve_child(UPLOADS_DIR, f"{doc_id}.pdf")
    if not target_path:
        return None
    atomic_write_bytes(target_path, raw_bytes)
    return target_path


def get_uploaded_pdf_path(doc_id: str) -> Optional[Path]:
    """Returns verified uploaded raw PDF path inside UPLOADS_DIR if present."""
    if not is_valid_identifier(doc_id):
        return None
    candidate = safe_resolve_child(UPLOADS_DIR, f"{doc_id}.pdf")
    if candidate and candidate.exists():
        return candidate
    return None


def save_document(doc_id: str, doc_data: Dict[str, Any]) -> None:
    """Saves document data atomically to in-memory cache and disk."""
    if not doc_id or not is_valid_identifier(doc_id):
        return
    with get_store_lock("documents"):
        _DOCUMENT_CACHE[doc_id] = doc_data
        file_path = _get_file_path(doc_id)
        if not file_path:
            return
        try:
            atomic_write_json(file_path, doc_data)
        except Exception as e:
            print(f"[DocumentStore] Warning: Failed to persist document {doc_id} to disk: {e}")


def get_document(doc_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves document data by doc_id from cache or disk."""
    if not doc_id or not is_valid_identifier(doc_id):
        return None

    with get_store_lock("documents"):
        if doc_id in _DOCUMENT_CACHE:
            return _DOCUMENT_CACHE[doc_id]

        file_path = _get_file_path(doc_id)
        if file_path and file_path.exists():
            data = safe_read_json(file_path, store_label="DocumentStore")
            if isinstance(data, dict):
                _DOCUMENT_CACHE[doc_id] = data
                return data
    return None


def get_all_documents() -> List[Dict[str, Any]]:
    """Retrieves all documents currently in the store."""
    with get_store_lock("documents"):
        if SESSIONS_DIR.exists():
            for json_file in list(SESSIONS_DIR.glob("*.json")):
                doc_id = json_file.stem
                if doc_id not in _DOCUMENT_CACHE and is_valid_identifier(doc_id):
                    data = safe_read_json(json_file, store_label="DocumentStore")
                    if isinstance(data, dict):
                        _DOCUMENT_CACHE[doc_id] = data
        return safe_cache_values(_DOCUMENT_CACHE)


def delete_document(doc_id: str) -> bool:
    """Removes a document from cache and disk (including archived PDF if present)."""
    if not is_valid_identifier(doc_id):
        return False
    with get_store_lock("documents"):
        removed = _DOCUMENT_CACHE.pop(doc_id, None) is not None
        file_path = _get_file_path(doc_id)
        if file_path and file_path.exists():
            try:
                file_path.unlink()
                removed = True
            except Exception:
                pass
        pdf_path = get_uploaded_pdf_path(doc_id)
        if pdf_path and pdf_path.exists():
            try:
                pdf_path.unlink()
            except Exception:
                pass
        return removed


def clear_all_documents() -> None:
    """Clears all session documents."""
    with get_store_lock("documents"):
        _DOCUMENT_CACHE.clear()
        if SESSIONS_DIR.exists():
            for json_file in list(SESSIONS_DIR.glob("*.json")):
                try:
                    json_file.unlink()
                except Exception:
                    pass
