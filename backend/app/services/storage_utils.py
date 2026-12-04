"""
CurricuLens Persistent Storage & Path Security Utilities
Provides configurable storage root resolution (CURRICULENS_DATA_DIR),
thread-safe atomic file writes, safe JSON reads, identifier validation,
and directory-traversal-safe path containment helpers.
"""

import json
import os
import re
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from app.config import resolve_data_dir

_VALID_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,127}$")
_LOCKS_GUARD = threading.Lock()
_STORE_LOCKS: Dict[str, threading.RLock] = {}


def get_data_root() -> Path:
    """Returns the resolved persistent storage root directory and ensures it exists."""
    return resolve_data_dir()


def get_subdir(name: str) -> Path:
    """Returns a subdirectory inside the configured persistent data root."""
    subdir = (get_data_root() / name).resolve()
    subdir.mkdir(parents=True, exist_ok=True)
    return subdir


def get_store_lock(name: str) -> threading.RLock:
    """Returns a reusable reentrant lock for thread-safe store mutations."""
    with _LOCKS_GUARD:
        lock = _STORE_LOCKS.get(name)
        if lock is None:
            lock = threading.RLock()
            _STORE_LOCKS[name] = lock
        return lock


def is_valid_identifier(value: Optional[str]) -> bool:
    """Checks that an external ID/filename token contains no traversal or path separators."""
    if not value or not isinstance(value, str):
        return False
    if ".." in value or "/" in value or "\\" in value or "\x00" in value:
        return False
    return bool(_VALID_ID_PATTERN.match(value))


def safe_resolve_child(directory: Path, filename: str) -> Optional[Path]:
    """Resolves a direct child path strictly inside directory; returns None on traversal attempts."""
    if not filename or not is_valid_identifier(filename):
        return None
    try:
        dir_resolved = directory.resolve()
        candidate = (dir_resolved / filename).resolve()
        if candidate.parent != dir_resolved:
            return None
        if not candidate.is_relative_to(dir_resolved):
            return None
        return candidate
    except Exception:
        return None


def atomic_write_bytes(path: Path, raw_bytes: bytes) -> None:
    """Atomically writes binary content to disk via temp file + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = get_store_lock(f"file:{path.resolve()}")
    tmp_path = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    with lock:
        try:
            with open(tmp_path, "wb") as f:
                f.write(raw_bytes)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, path)
        finally:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except Exception:
                    pass


def atomic_write_json(path: Path, data: Any, indent: int = 2) -> None:
    """Atomically serializes JSON data to disk via temp file + fsync + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = get_store_lock(f"file:{path.resolve()}")
    tmp_path = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    with lock:
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=indent)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, path)
        finally:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except Exception:
                    pass


def safe_read_json(path: Path, store_label: str = "Storage") -> Optional[Any]:
    """Safely reads a JSON file from disk, returning None if missing or corrupted."""
    if not path.exists():
        return None
    lock = get_store_lock(f"file:{path.resolve()}")
    with lock:
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            print(f"[{store_label}] Warning: Could not read JSON record {path.name}.")
            return None


def safe_cache_values(cache: Dict[str, Any]) -> list:
    """Snapshots dictionary values safely under concurrent thread writes."""
    for _ in range(5):
        try:
            return list(cache.values())
        except RuntimeError:
            continue
    return []

