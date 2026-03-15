#!/usr/bin/env python3
"""
KenHut OS — Database Backup Utility
Creates timestamped SQLite backups using the safe online backup API.

Usage:
    python3 scripts/backup.py                  # Backup to backups/ directory
    python3 scripts/backup.py --dest /path/to  # Backup to custom directory
    python3 scripts/backup.py --list           # List existing backups
    python3 scripts/backup.py --prune 30       # Remove backups older than 30 days
"""
import sys, os, sqlite3, argparse, shutil
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import Config


def backup(dest_dir: str = None) -> str:
    """Create a timestamped backup of the database."""
    dest_dir = dest_dir or str(Path(Config.DATABASE_PATH).parent.parent / 'backups')
    os.makedirs(dest_dir, exist_ok=True)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = os.path.join(dest_dir, f'kenhutos_{timestamp}.db')

    src = sqlite3.connect(Config.DATABASE_PATH)
    dst = sqlite3.connect(backup_path)
    src.backup(dst)   # SQLite online backup — safe while DB is in use
    src.close()
    dst.close()

    size = os.path.getsize(backup_path)
    print(f"✓ Backup created: {backup_path} ({size/1024:.1f} KB)")
    return backup_path


def list_backups(dest_dir: str = None):
    """List all existing backups."""
    dest_dir = dest_dir or str(Path(Config.DATABASE_PATH).parent.parent / 'backups')
    if not os.path.isdir(dest_dir):
        print("No backups directory found.")
        return

    backups = sorted(Path(dest_dir).glob('kenhutos_*.db'))
    if not backups:
        print("No backups found.")
        return

    print(f"Found {len(backups)} backup(s) in {dest_dir}:")
    for b in backups:
        size = b.stat().st_size
        mtime = datetime.fromtimestamp(b.stat().st_mtime)
        print(f"  {b.name}  {size/1024:.1f} KB  {mtime.strftime('%Y-%m-%d %H:%M')}")


def prune(days: int = 30, dest_dir: str = None):
    """Remove backups older than N days."""
    dest_dir = dest_dir or str(Path(Config.DATABASE_PATH).parent.parent / 'backups')
    cutoff = datetime.now() - timedelta(days=days)
    removed = 0
    for b in Path(dest_dir).glob('kenhutos_*.db'):
        if datetime.fromtimestamp(b.stat().st_mtime) < cutoff:
            b.unlink()
            print(f"  Removed: {b.name}")
            removed += 1
    print(f"Pruned {removed} backup(s) older than {days} days")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='KenHut OS Backup Utility')
    parser.add_argument('--dest', help='Backup destination directory')
    parser.add_argument('--list', action='store_true', help='List backups')
    parser.add_argument('--prune', type=int, metavar='DAYS',
                        help='Remove backups older than N days')
    args = parser.parse_args()

    if args.list:
        list_backups(args.dest)
    elif args.prune:
        prune(args.prune, args.dest)
    else:
        backup(args.dest)
