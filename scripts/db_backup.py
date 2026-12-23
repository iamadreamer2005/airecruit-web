#!/usr/bin/env python3
"""
Database backup and restore script for AIRecruit.

Usage:
    python scripts/db_backup.py backup [--output BACKUP_FILE]
    python scripts/db_backup.py restore --input BACKUP_FILE
    python scripts/db_backup.py list
"""

import os
import sys
import sqlite3
import argparse
import shutil
from datetime import datetime
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app import DB


def backup_database(output_path=None):
    """Create a backup of the database."""
    if not os.path.exists(DB):
        print(f"Error: Database {DB} does not exist.")
        return False

    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"airecruit_backup_{timestamp}.db"

    try:
        # Use SQLite's backup API for consistent backup
        source = sqlite3.connect(DB)
        dest = sqlite3.connect(output_path)
        source.backup(dest)
        source.close()
        dest.close()
        print(f"Backup created: {output_path}")
        return True
    except Exception as e:
        print(f"Error creating backup: {e}")
        return False


def restore_database(input_path):
    """Restore database from backup."""
    if not os.path.exists(input_path):
        print(f"Error: Backup file {input_path} does not exist.")
        return False

    # Create a backup of current database before restoring
    if os.path.exists(DB):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        current_backup = f"{DB}.pre_restore_{timestamp}"
        shutil.copy2(DB, current_backup)
        print(f"Current database backed up to: {current_backup}")

    try:
        # Restore using SQLite's backup API
        source = sqlite3.connect(input_path)
        dest = sqlite3.connect(DB)
        source.backup(dest)
        source.close()
        dest.close()
        print(f"Database restored from: {input_path}")
        return True
    except Exception as e:
        print(f"Error restoring database: {e}")
        return False


def list_backups():
    """List available backup files."""
    backups = list(Path(".").glob("airecruit_backup_*.db"))
    backups.extend(Path(".").glob("airecruit.db.pre_restore_*"))

    if not backups:
        print("No backup files found.")
        return

    print("Available backups:")
    for backup in sorted(backups, key=lambda p: p.stat().st_mtime, reverse=True):
        stat = backup.stat()
        size = stat.st_size
        mtime = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        print(f"  {backup.name} ({size} bytes, {mtime})")


def main():
    parser = argparse.ArgumentParser(description="AIRecruit database backup/restore")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # Backup command
    backup_parser = subparsers.add_parser("backup", help="Create a database backup")
    backup_parser.add_argument("--output", "-o", help="Output backup file path")

    # Restore command
    restore_parser = subparsers.add_parser("restore", help="Restore database from backup")
    restore_parser.add_argument("--input", "-i", required=True, help="Input backup file path")

    # List command
    subparsers.add_parser("list", help="List available backups")

    args = parser.parse_args()

    if args.command == "backup":
        success = backup_database(args.output)
        sys.exit(0 if success else 1)
    elif args.command == "restore":
        success = restore_database(args.input)
        sys.exit(0 if success else 1)
    elif args.command == "list":
        list_backups()
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()