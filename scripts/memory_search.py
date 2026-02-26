#!/usr/bin/env python3
"""Memory search across all self-evolving-agent memory files.

Searches SESSION-STATE.md, AGENTS.md, USER.md, MEMORY.md, SOUL.md,
and all diary entries using grep-based matching.

Usage:
    python memory_search.py "query" [workspace_path]
"""

import sys
import os
import subprocess
import argparse
from pathlib import Path


def find_workspace(provided_path=None):
    """Resolve workspace path."""
    if provided_path:
        return Path(provided_path).resolve()
    return Path.cwd()


def search_file(query, filepath, case_insensitive=True):
    """Search a single file for query, return list of (line_num, line_text)."""
    if not filepath.exists():
        return []
    try:
        flags = ["-n"]
        if case_insensitive:
            flags.append("-i")
        result = subprocess.run(
            ["grep"] + flags + [query, str(filepath)],
            capture_output=True, text=True, timeout=10
        )
        matches = []
        for line in result.stdout.strip().split("\n"):
            if not line:
                continue
            parts = line.split(":", 1)
            if len(parts) == 2:
                matches.append((int(parts[0]), parts[1].strip()))
        return matches
    except (subprocess.TimeoutExpired, ValueError):
        return []


def search_directory(query, dirpath, case_insensitive=True):
    """Search all .md files in a directory recursively."""
    if not dirpath.exists():
        return {}
    results = {}
    try:
        flags = ["-rn", "--include=*.md"]
        if case_insensitive:
            flags.append("-i")
        result = subprocess.run(
            ["grep"] + flags + [query, str(dirpath)],
            capture_output=True, text=True, timeout=30
        )
        for line in result.stdout.strip().split("\n"):
            if not line:
                continue
            parts = line.split(":", 2)
            if len(parts) >= 3:
                fpath = parts[0]
                try:
                    line_num = int(parts[1])
                except ValueError:
                    continue
                text = parts[2].strip()
                if fpath not in results:
                    results[fpath] = []
                results[fpath].append((line_num, text))
    except subprocess.TimeoutExpired:
        pass
    return results


def rank_results(all_results, query):
    """Sort results: exact matches first, then partial matches."""
    query_lower = query.lower()
    exact = []
    partial = []
    for filepath, matches in all_results.items():
        for line_num, text in matches:
            entry = {"file": filepath, "line": line_num, "text": text}
            if query_lower in text.lower():
                if query_lower == text.lower().strip():
                    exact.insert(0, entry)
                else:
                    exact.append(entry)
            else:
                partial.append(entry)
    return exact + partial


def main():
    parser = argparse.ArgumentParser(description="Search memory files")
    parser.add_argument("query", help="Search query string")
    parser.add_argument("workspace", nargs="?", default=None,
                        help="Workspace path (default: current directory)")
    parser.add_argument("-c", "--context", type=int, default=0,
                        help="Lines of context around matches")
    parser.add_argument("--limit", type=int, default=20,
                        help="Max results to show (default: 20)")
    args = parser.parse_args()

    if not args.query.strip():
        print("ERROR: Search query cannot be empty.")
        sys.exit(1)

    workspace = find_workspace(args.workspace)

    # Core memory files
    core_files = [
        "SESSION-STATE.md",
        "AGENTS.md",
        "USER.md",
        "SOUL.md",
        "MEMORY.md",
    ]

    all_results = {}

    # Search core files
    for fname in core_files:
        fpath = workspace / fname
        matches = search_file(args.query, fpath)
        if matches:
            all_results[str(fpath)] = matches

    # Search diary directory
    diary_dir = workspace / "memory" / "diary"
    if diary_dir.exists():
        dir_results = search_directory(args.query, diary_dir)
        all_results.update(dir_results)

    # Search MEMORY.md in memory/ root if separate
    memory_root = workspace / "memory"
    if memory_root.exists():
        for md_file in memory_root.glob("*.md"):
            matches = search_file(args.query, md_file)
            if matches:
                all_results[str(md_file)] = matches

    if not all_results:
        print(f"No results found for: \"{args.query}\"")
        print(f"Searched in: {workspace}")
        sys.exit(0)

    # Rank and display
    ranked = rank_results(all_results, args.query)
    total = len(ranked)
    shown = min(total, args.limit)

    print(f"Found {total} match(es) for \"{args.query}\"")
    print(f"{'=' * 60}")

    for i, entry in enumerate(ranked[:shown]):
        rel_path = os.path.relpath(entry["file"], workspace)
        print(f"\n  {rel_path}:{entry['line']}")
        print(f"    {entry['text']}")

    if total > shown:
        print(f"\n... and {total - shown} more results (use --limit to show more)")

    print()


if __name__ == "__main__":
    main()
