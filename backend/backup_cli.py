"""
CurricuLens Persistent Data Backup & Restore CLI
Usage:
  Create backup:
    python backup_cli.py backup [--data-dir <path>] [--output-dir <path>] [--include-users]
  Restore backup:
    python backup_cli.py restore <archive.zip> [--target-dir <path>] [--manifest <manifest.json>]
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.services.backup_service import create_data_backup, restore_data_backup


def main() -> int:
    parser = argparse.ArgumentParser(description="CurricuLens persistent data backup and restore CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_bak = sub.add_parser("backup", help="Create a timestamped data backup ZIP + manifest")
    p_bak.add_argument("--data-dir", type=Path, default=None, help="Source data root (defaults to CURRICULENS_DATA_DIR or backend/data)")
    p_bak.add_argument("--output-dir", type=Path, default=None, help="Backup archive destination directory")
    p_bak.add_argument("--include-users", action="store_true", help="Include auth/users.json (sessions/tokens remain excluded)")

    p_res = sub.add_parser("restore", help="Validate and restore a backup ZIP safely")
    p_res.add_argument("archive", type=Path, help="Path to backup .zip archive")
    p_res.add_argument("--target-dir", type=Path, default=None, help="Target persistent data directory")
    p_res.add_argument("--manifest", type=Path, default=None, help="Optional explicit manifest JSON path")

    args = parser.parse_args()
    if args.command == "backup":
        res = create_data_backup(
            output_dir=args.output_dir,
            data_dir=args.data_dir,
            include_users=args.include_users,
        )
    else:
        res = restore_data_backup(
            archive_path=args.archive,
            target_data_dir=args.target_dir,
            manifest_path=args.manifest,
        )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

