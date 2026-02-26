#!/usr/bin/env python3
"""Health check for the self-evolving-agent memory system.

Reports memory stats, staleness, and structure validation.

Usage:
    python health_check.py [workspace_path]
"""

import sys
import os
import argparse
from datetime import datetime, timedelta
from pathlib import Path


def find_workspace(provided_path=None):
    """Resolve workspace path."""
    if provided_path:
        return Path(provided_path).resolve()
    return Path.cwd()


def check_file_exists(workspace, filename):
    """Check if a file exists and return its info."""
    filepath = workspace / filename
    if filepath.exists():
        stat = filepath.stat()
        mtime = datetime.fromtimestamp(stat.st_mtime)
        size = stat.st_size
        return True, mtime, size
    return False, None, None


def count_diary_entries(workspace):
    """Count total diary entries."""
    diary_dir = workspace / "memory" / "diary"
    if not diary_dir.exists():
        return 0
    return len(list(diary_dir.glob("*.md")))


def count_processed_entries(workspace):
    """Count processed diary entries."""
    log_file = workspace / "memory" / "processed.log"
    if not log_file.exists():
        return 0
    content = log_file.read_text(encoding="utf-8").strip()
    if not content:
        return 0
    return len(content.split("\n"))


def count_learned_rules(workspace):
    """Count learned rules in AGENTS.md."""
    agents_file = workspace / "AGENTS.md"
    if not agents_file.exists():
        return 0
    content = agents_file.read_text(encoding="utf-8")
    # Count lines starting with "- [" after "## Learned Rules"
    in_section = False
    count = 0
    for line in content.split("\n"):
        if "## Learned Rules" in line:
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if in_section and line.strip().startswith("- ["):
            count += 1
    return count


def format_age(mtime):
    """Format file age as human-readable string."""
    delta = datetime.now() - mtime
    if delta < timedelta(hours=1):
        return f"{int(delta.total_seconds() / 60)} minutes ago"
    elif delta < timedelta(days=1):
        return f"{int(delta.total_seconds() / 3600)} hours ago"
    else:
        return f"{delta.days} days ago"


def format_size(size):
    """Format size in bytes to human-readable."""
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    else:
        return f"{size / (1024 * 1024):.1f} MB"


def main():
    parser = argparse.ArgumentParser(description="Memory system health check")
    parser.add_argument("workspace", nargs="?", default=None,
                        help="Workspace path (default: current directory)")
    args = parser.parse_args()

    workspace = find_workspace(args.workspace)

    print("Self-Evolving Agent - Health Check")
    print("=" * 50)
    print(f"Workspace: {workspace}")
    print()

    # Check core files
    core_files = [
        ("AGENTS.md", "Operating rules"),
        ("USER.md", "User context"),
        ("SOUL.md", "Agent identity"),
        ("SESSION-STATE.md", "Working memory"),
        ("MEMORY.md", "Long-term memory"),
    ]

    print("Core Files:")
    warnings = 0
    for filename, desc in core_files:
        exists, mtime, size = check_file_exists(workspace, filename)
        if exists:
            age = format_age(mtime)
            sz = format_size(size)
            status = "OK"
            # Warn if SESSION-STATE is stale
            if filename == "SESSION-STATE.md":
                delta = datetime.now() - mtime
                if delta > timedelta(hours=24):
                    status = "STALE"
                    warnings += 1
            print(f"  [{'OK' if status == 'OK' else '!!'}] {filename:<22} {sz:>8}  ({age})")
        else:
            print(f"  [--] {filename:<22} NOT FOUND")
            if filename in ("AGENTS.md", "SESSION-STATE.md"):
                warnings += 1

    # Check memory directory
    print()
    print("Memory System:")

    diary_count = count_diary_entries(workspace)
    processed_count = count_processed_entries(workspace)
    unprocessed = diary_count - processed_count
    rules_count = count_learned_rules(workspace)

    print(f"  Diary entries:     {diary_count}")
    print(f"  Processed:         {processed_count}")
    print(f"  Unprocessed:       {unprocessed}")
    print(f"  Learned rules:     {rules_count}")

    if unprocessed > 5:
        print(f"  [!!] {unprocessed} unprocessed entries - run reflect.py")
        warnings += 1

    # Check directory structure
    print()
    print("Directory Structure:")
    dirs_to_check = [
        ("memory/", "Memory root"),
        ("memory/diary/", "Diary entries"),
        ("memory/backups/", "AGENTS.md backups"),
    ]

    for dirpath, desc in dirs_to_check:
        full_path = workspace / dirpath
        if full_path.exists():
            items = len(list(full_path.iterdir()))
            print(f"  [OK] {dirpath:<22} ({items} items)")
        else:
            print(f"  [--] {dirpath:<22} NOT FOUND")

    # Calculate total memory size
    print()
    total_size = 0
    for f in core_files:
        fpath = workspace / f[0]
        if fpath.exists():
            total_size += fpath.stat().st_size
    memory_dir = workspace / "memory"
    if memory_dir.exists():
        for root, dirs, files in os.walk(memory_dir):
            for f in files:
                total_size += (Path(root) / f).stat().st_size

    print(f"Total memory size: {format_size(total_size)}")

    # Summary
    print()
    print("=" * 50)
    if warnings == 0:
        print("Status: HEALTHY")
    else:
        print(f"Status: {warnings} WARNING(S)")
        if not (workspace / "AGENTS.md").exists():
            print("  -> Run Quick Start to initialize workspace")
        if unprocessed > 5:
            print("  -> Run reflect.py to process diary entries")

    print()


if __name__ == "__main__":
    main()
