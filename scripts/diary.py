#!/usr/bin/env python3
"""Diary entry creator for the self-evolving-agent system.

Creates a structured diary entry for the current session, capturing
task summaries, decisions, preferences, challenges, and patterns.

Usage:
    python diary.py [workspace_path]
"""

import sys
import argparse
from datetime import datetime
from pathlib import Path


def find_workspace(provided_path=None):
    """Resolve workspace path."""
    if provided_path:
        return Path(provided_path).resolve()
    return Path.cwd()


def get_session_number(diary_dir, today_str):
    """Find the next session number for today."""
    existing = list(diary_dir.glob(f"{today_str}-session-*.md"))
    if not existing:
        return 1
    numbers = []
    for f in existing:
        try:
            n = int(f.stem.split("-session-")[1])
            numbers.append(n)
        except (IndexError, ValueError):
            continue
    return max(numbers, default=0) + 1


def read_session_state(workspace):
    """Read SESSION-STATE.md for current context."""
    state_file = workspace / "SESSION-STATE.md"
    if state_file.exists():
        return state_file.read_text(encoding="utf-8")
    return ""


def create_diary_entry(workspace):
    """Create a new diary entry."""
    diary_dir = workspace / "memory" / "diary"
    diary_dir.mkdir(parents=True, exist_ok=True)

    today = datetime.now()
    today_str = today.strftime("%Y-%m-%d")
    session_num = get_session_number(diary_dir, today_str)
    filename = f"{today_str}-session-{session_num}.md"
    filepath = diary_dir / filename

    # Read current session state for context
    session_state = read_session_state(workspace)
    state_section = ""
    if session_state:
        # Extract key lines from session state (first 10 non-empty lines)
        lines = [l.strip() for l in session_state.split("\n") if l.strip()]
        preview = "\n".join(f"  - {l}" for l in lines[:10])
        state_section = f"""
## Session State Snapshot
{preview}
"""

    entry = f"""# Session Diary: {today_str} (Session {session_num})

**Date**: {today.strftime("%Y-%m-%d %H:%M")}
**Session**: {session_num}

## Task Summary
<!-- What was the main task or goal of this session? -->
[Fill in: Brief description of what was worked on]

## Decisions Made
<!-- Key decisions and their reasoning -->
- [Fill in: Decision 1 and why]

## User Preferences Discovered
<!-- Preferences expressed by the user during this session -->
- [Fill in: Any preferences about tools, styles, approaches]

## Challenges Encountered
<!-- Problems, errors, or obstacles -->
- [Fill in: Challenges and how they were addressed]

## Solutions Applied
<!-- What worked, what didn't -->
- [Fill in: Successful approaches and techniques]

## Patterns Observed
<!-- Recurring themes, repeated requests, or behavioral patterns -->
- [Fill in: Any patterns worth noting for future sessions]

## Corrections Received
<!-- User corrections: "use X not Y", "actually...", "no, I meant..." -->
- [Fill in: Any corrections from the user]
{state_section}"""

    filepath.write_text(entry, encoding="utf-8")
    return filepath, filename


def main():
    parser = argparse.ArgumentParser(description="Create a diary entry")
    parser.add_argument("workspace", nargs="?", default=None,
                        help="Workspace path (default: current directory)")
    args = parser.parse_args()

    workspace = find_workspace(args.workspace)

    # Verify workspace has been initialized
    agents_file = workspace / "AGENTS.md"
    if not agents_file.exists():
        print("WARNING: AGENTS.md not found. Run Quick Start first:")
        print("  cp ~/.claude/skills/self-evolving-agent/assets/*.md ./")
        print("  mkdir -p memory/diary memory/backups")
        print()

    filepath, filename = create_diary_entry(workspace)
    print(f"Diary entry created: {filepath}")
    print(f"Edit the entry to fill in session-specific details.")
    print(f"Then run reflect.py when ready to distill patterns into rules.")


if __name__ == "__main__":
    main()
