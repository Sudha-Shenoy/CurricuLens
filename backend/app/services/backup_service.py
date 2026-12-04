"""
CurricuLens Persistent Data Backup & Recovery Service
Provides timestamped data backups with manifest checksums and validated restoration
into the configured persistent storage directory (`CURRICULENS_DATA_DIR`).
Never deletes prior backups and never exports live session tokens or .env secrets.
"""

import hashlib
import json
import os
import tempfile
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional, List

import pymupdf

from app.services import (
    auth_service,
    blooms_store,
    comparison_store,
    cri_store,
    document_store,
    pcra_store,
    report_service,
)
from app.services.storage_utils import atomic_write_bytes, atomic_write_json, get_data_root

_SENSITIVE_FILENAMES = {"sessions.json", ".env"}
_DATA_SUBDIRS = ("sessions", "uploads", "comparisons", "cri", "pcra", "blooms", "reports", "auth")


class BackupValidationError(Exception):
    """Raised when backup archive or manifest validation fails."""


def reload_all_storage_paths() -> None:
    """Reloads persistent directory bindings across all store modules from CURRICULENS_DATA_DIR."""
    auth_service.reload_storage_paths()
    document_store.reload_storage_paths()
    comparison_store.reload_storage_paths()
    cri_store.reload_storage_paths()
    pcra_store.reload_storage_paths()
    blooms_store.reload_storage_paths()
    report_service.reload_storage_paths()


def clear_all_memory_caches() -> None:
    """Clears in-memory store caches so subsequent reads load from disk."""
    document_store.clear_memory_cache()
    comparison_store.clear_memory_cache()
    cri_store.clear_memory_cache()
    pcra_store.clear_memory_cache()
    blooms_store.clear_memory_cache()


def _validate_file_content(file_path: Path) -> str:
    """Validates JSON or PDF integrity and returns validation status."""
    suffix = file_path.suffix.lower()
    if suffix == ".json":
        with open(file_path, "r", encoding="utf-8") as f:
            json.load(f)
        return "valid_json"
    if suffix == ".pdf":
        raw_head = file_path.read_bytes()[:5]
        if raw_head != b"%PDF-":
            raise BackupValidationError(f"Invalid PDF header in {file_path.name}")
        with pymupdf.open(str(file_path)) as doc:
            if doc.page_count < 1:
                raise BackupValidationError(f"PDF has zero pages: {file_path.name}")
        return "valid_pdf"
    return "binary_ok"


def create_data_backup(
    output_dir: Optional[Path] = None,
    data_dir: Optional[Path] = None,
    include_users: bool = False,
) -> Dict[str, Any]:
    """
    Creates a timestamped ZIP backup and JSON manifest of persistent CurricuLens data.
    Active session tokens (`sessions.json`) and `.env` secrets are always excluded.
    """
    source_root = (Path(data_dir).expanduser().resolve() if data_dir else get_data_root())
    if output_dir is None:
        repo_root = Path(__file__).resolve().parent.parent.parent.parent
        dest_dir = (repo_root / "backups").resolve()
    else:
        dest_dir = Path(output_dir).expanduser().resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)

    now_utc = datetime.now(timezone.utc)
    ts = now_utc.strftime("%Y%m%d_%H%M%S")
    suffix = uuid.uuid4().hex[:6]
    backup_id = f"CurricuLens_Data_Backup_{ts}_{suffix}"
    archive_path = dest_dir / f"{backup_id}.zip"
    manifest_path = dest_dir / f"{backup_id}_manifest.json"

    included_files: List[Dict[str, Any]] = []
    excluded_entries: List[Dict[str, str]] = []

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for subdir_name in _DATA_SUBDIRS:
            subdir = source_root / subdir_name
            if not subdir.exists():
                continue
            for root_walk, _, files in os.walk(subdir):
                for fname in sorted(files):
                    fpath = Path(root_walk) / fname
                    rel_str = str(fpath.relative_to(source_root)).replace("\\", "/")

                    if fname in _SENSITIVE_FILENAMES or fname.endswith(".env") or fname.endswith(".tmp"):
                        excluded_entries.append({"path": rel_str, "reason": "excluded_sensitive_or_temp"})
                        continue
                    if subdir_name == "auth" and not include_users:
                        excluded_entries.append({"path": rel_str, "reason": "excluded_auth_data"})
                        continue

                    try:
                        status_label = _validate_file_content(fpath)
                    except Exception as exc:
                        excluded_entries.append({"path": rel_str, "reason": f"skipped_invalid:{exc}"})
                        continue

                    raw_bytes = fpath.read_bytes()
                    sha256 = hashlib.sha256(raw_bytes).hexdigest()
                    zf.write(fpath, arcname=rel_str)
                    included_files.append({
                        "path": rel_str,
                        "size_bytes": len(raw_bytes),
                        "sha256": sha256,
                        "validation": status_label,
                    })

    manifest = {
        "backup_id": backup_id,
        "backup_type": "persistent_data",
        "created_at_utc": now_utc.isoformat(),
        "source_data_dir": str(source_root),
        "archive_filename": archive_path.name,
        "archive_size_bytes": archive_path.stat().st_size,
        "total_included_files": len(included_files),
        "total_excluded_entries": len(excluded_entries),
        "excluded_entries": excluded_entries,
        "included_files": included_files,
    }
    atomic_write_json(manifest_path, manifest)

    return {
        "success": True,
        "backup_id": backup_id,
        "archive_path": str(archive_path),
        "manifest_path": str(manifest_path),
        "total_included_files": len(included_files),
        "archive_size_bytes": archive_path.stat().st_size,
    }


def restore_data_backup(
    archive_path: Path,
    target_data_dir: Optional[Path] = None,
    manifest_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Safely validates and restores a CurricuLens data backup archive into target_data_dir.
    Validates every extracted JSON, PDF, and optional SHA-256 manifest entry in a staging
    directory before modifying target_data_dir.
    """
    src_archive = Path(archive_path).expanduser().resolve()
    if not src_archive.exists():
        raise BackupValidationError(f"Backup archive not found: {src_archive}")

    dest_root = (
        Path(target_data_dir).expanduser().resolve()
        if target_data_dir
        else get_data_root()
    )

    # Locate manifest if not explicitly provided
    expected_hashes: Dict[str, str] = {}
    resolved_manifest = manifest_path
    if resolved_manifest is None:
        sibling = src_archive.with_name(f"{src_archive.stem}_manifest.json")
        if sibling.exists():
            resolved_manifest = sibling
    if resolved_manifest is not None and Path(resolved_manifest).exists():
        mdata = json.loads(Path(resolved_manifest).read_text(encoding="utf-8"))
        for entry in mdata.get("included_files", []):
            expected_hashes[entry["path"]] = entry["sha256"]

    validated_files: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        stage_root = Path(tmpdir).resolve()
        with zipfile.ZipFile(src_archive, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                member_rel = Path(info.filename)
                if member_rel.is_absolute() or ".." in member_rel.parts:
                    raise BackupValidationError(f"Unsafe archive entry rejected: {info.filename}")
                staged_file = (stage_root / member_rel).resolve()
                if not staged_file.is_relative_to(stage_root):
                    raise BackupValidationError(f"Zip-slip traversal rejected: {info.filename}")
                staged_file.parent.mkdir(parents=True, exist_ok=True)
                staged_file.write_bytes(zf.read(info.filename))

                norm_rel = str(member_rel).replace("\\", "/")
                if norm_rel in expected_hashes:
                    actual_sha = hashlib.sha256(staged_file.read_bytes()).hexdigest()
                    if actual_sha != expected_hashes[norm_rel]:
                        raise BackupValidationError(f"Checksum mismatch for {norm_rel}")

                val_status = _validate_file_content(staged_file)
                validated_files.append({
                    "rel_path": member_rel,
                    "norm_rel": norm_rel,
                    "staged_file": staged_file,
                    "validation": val_status,
                })

        # Commit validated files atomically after all validations pass
        dest_root.mkdir(parents=True, exist_ok=True)
        for item in validated_files:
            dest_file = (dest_root / item["rel_path"]).resolve()
            if not dest_file.is_relative_to(dest_root):
                raise BackupValidationError(f"Unsafe destination path rejected: {item['norm_rel']}")
            atomic_write_bytes(dest_file, item["staged_file"].read_bytes())

    clear_all_memory_caches()

    json_count = sum(1 for v in validated_files if v["validation"] == "valid_json")
    pdf_count = sum(1 for v in validated_files if v["validation"] == "valid_pdf")

    return {
        "success": True,
        "archive_restored": str(src_archive),
        "target_data_dir": str(dest_root),
        "restored_files": len(validated_files),
        "validated_json_files": json_count,
        "validated_pdf_files": pdf_count,
        "checksum_verified": bool(expected_hashes),
    }

