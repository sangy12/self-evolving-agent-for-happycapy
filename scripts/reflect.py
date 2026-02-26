#!/usr/bin/env python3
"""Reflection engine for the self-evolving-agent system.

Analyzes diary entries for patterns, generates learned rules,
and updates AGENTS.md with new insights.

Usage:
    python reflect.py [workspace_path]
    python reflect.py --dry-run [workspace_path]
    python reflect.py --last 5 [workspace_path]
    python reflect.py --reprocess 2026-02-24-session-1.md [workspace_path]
"""

import sys
import re
import shutil
import argparse
from datetime import datetime
from pathlib import Path


# Pattern detection rules
HIGH_PATTERNS = [
    # Corrections: "use X not Y", "don't do X", "actually..."
    (r"(?:use|prefer|switch to)\s+(\S+)\s+(?:not|instead of|rather than)\s+(\S+)", "CORRECTION"),
    (r"(?:don'?t|never|stop|avoid)\s+(.+?)(?:\.|$)", "PROHIBITION"),
    (r"(?:actually|no,?\s+I meant|that'?s wrong|incorrect)", "CORRECTION"),
    (r"(?:always|must|should always)\s+(.+?)(?:\.|$)", "MANDATE"),
]

MEDIUM_PATTERNS = [
    # Approvals: "perfect", "exactly right"
    (r"(?:perfect|exactly right|that'?s? (?:correct|right|great|good))", "APPROVAL"),
    (r"(?:yes,?\s+(?:that|this) (?:is|works)|love (?:this|that|it))", "APPROVAL"),
    (r"(?:keep doing|continue|maintain)\s+(.+?)(?:\.|$)", "REINFORCE"),
]

LOW_PATTERNS = [
    # Observations: suggestions, considerations
    (r"(?:have you considered|what about|maybe|perhaps)\s+(.+?)(?:\.|$)", "SUGGESTION"),
    (r"(?:it would be nice|could you|might want to)\s+(.+?)(?:\.|$)", "SUGGESTION"),
]


def find_workspace(provided_path=None):
    """Resolve workspace path."""
    if provided_path:
        return Path(provided_path).resolve()
    return Path.cwd()


def get_processed_entries(workspace):
    """Read the processed.log to know which entries have been analyzed."""
    log_file = workspace / "memory" / "processed.log"
    if not log_file.exists():
        return set()
    return set(log_file.read_text(encoding="utf-8").strip().split("\n"))


def mark_processed(workspace, filenames):
    """Add filenames to processed.log."""
    log_file = workspace / "memory" / "processed.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    existing = get_processed_entries(workspace)
    all_entries = existing | set(filenames)
    log_file.write_text("\n".join(sorted(all_entries)) + "\n", encoding="utf-8")


def get_diary_entries(workspace, last_n=None, reprocess=None):
    """Get diary entries to analyze."""
    diary_dir = workspace / "memory" / "diary"
    if not diary_dir.exists():
        return []

    if reprocess:
        target = diary_dir / reprocess
        if target.exists():
            return [target]
        print(f"Entry not found: {reprocess}")
        return []

    entries = sorted(diary_dir.glob("*.md"))
    if last_n:
        entries = entries[-last_n:]
    return entries


def strip_template_noise(text):
    """Remove HTML comments, template placeholders, and non-user-facing sections."""
    # Remove HTML comments
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    # Remove [Fill in: ...] placeholders
    text = re.sub(r"\[Fill in:.*?\]", "", text)
    # Only keep lines under user-facing sections that contain correction signals
    # Skip sections like "Solutions Applied", "Decisions Made" which describe agent actions
    skip_sections = {
        "task summary", "decisions made", "challenges encountered",
        "solutions applied", "patterns observed", "session state snapshot",
    }
    lines = []
    current_section = ""
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("## "):
            current_section = stripped.lstrip("# ").strip().lower()
            continue
        if stripped.startswith("# "):
            continue
        if current_section in skip_sections:
            continue
        if stripped:
            lines.append(line)
    return "\n".join(lines)


def get_line_context(text, start, end, max_chars=120):
    """Extract clean context around a match."""
    # Find the line containing the match
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end == -1:
        line_end = len(text)
    line = text[line_start:line_end].strip()
    if len(line) > max_chars:
        line = line[:max_chars] + "..."
    return line


def detect_patterns(text):
    """Detect patterns in diary entry text. Returns list of (level, type, match, context)."""
    cleaned = strip_template_noise(text)
    findings = []

    for pattern, ptype in HIGH_PATTERNS:
        for match in re.finditer(pattern, cleaned, re.IGNORECASE | re.MULTILINE):
            context = get_line_context(cleaned, match.start(), match.end())
            findings.append(("HIGH", ptype, match.group(0), context))

    for pattern, ptype in MEDIUM_PATTERNS:
        for match in re.finditer(pattern, cleaned, re.IGNORECASE | re.MULTILINE):
            context = get_line_context(cleaned, match.start(), match.end())
            findings.append(("MEDIUM", ptype, match.group(0), context))

    for pattern, ptype in LOW_PATTERNS:
        for match in re.finditer(pattern, cleaned, re.IGNORECASE | re.MULTILINE):
            context = get_line_context(cleaned, match.start(), match.end())
            findings.append(("LOW", ptype, match.group(0), context))

    return findings


def clean_rule_text(text):
    """Clean up rule text: remove quotes, markdown bullets, trailing punctuation."""
    text = text.strip()
    # Remove leading markdown bullet
    text = re.sub(r"^-\s+", "", text)
    # Remove "User said", "User corrected:", "User noted:", "User mentioned:" prefixes
    text = re.sub(r"^User\s+(?:said|corrected|noted|mentioned)[:\s]+", "", text, flags=re.IGNORECASE)
    # Remove surrounding quotes
    text = text.strip('"\'')
    # Remove trailing quote if unbalanced
    text = re.sub(r'["\']$', "", text)
    # Capitalize first letter
    if text:
        text = text[0].upper() + text[1:]
    return text


def generate_rules(all_findings):
    """Convert findings into imperative one-line rules."""
    rules = []
    seen_contexts = set()

    # First pass: collect all findings, prefer longer matches over short ones
    # Skip standalone short matches (e.g., "actually") when a longer match exists on same line
    short_matches = {"actually", "incorrect", "no, i meant"}

    for level, ptype, match_text, context in all_findings:
        if level == "LOW":
            continue  # Only generate rules from HIGH and MEDIUM

        # Skip standalone short keyword matches - they add no value as rules
        if match_text.strip().lower() in short_matches:
            continue

        # Dedup by context line (same line = same rule)
        ctx_normalized = context.strip().lower()
        if ctx_normalized in seen_contexts:
            continue
        seen_contexts.add(ctx_normalized)

        # Generate clean rule text from context
        rule_text = clean_rule_text(context)
        if len(rule_text) < 5:
            continue  # Skip trivially short rules

        # Format rule based on pattern type
        if ptype == "CORRECTION":
            rule = f"[CORRECTION] {rule_text}"
        elif ptype == "PROHIBITION":
            rule = f"[AVOID] {rule_text}"
        elif ptype == "MANDATE":
            rule = f"[ALWAYS] {rule_text}"
        elif ptype == "APPROVAL":
            rule = f"[KEEP] {rule_text}"
        elif ptype == "REINFORCE":
            rule = f"[KEEP] {rule_text}"
        else:
            rule = f"[{ptype}] {rule_text}"

        rules.append((level, rule))

    return rules


def backup_agents_md(workspace):
    """Create a timestamped backup of AGENTS.md."""
    agents_file = workspace / "AGENTS.md"
    if not agents_file.exists():
        return None

    backup_dir = workspace / "memory" / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = backup_dir / f"AGENTS-{timestamp}.md"
    shutil.copy2(agents_file, backup_path)
    return backup_path


def update_agents_md(workspace, rules):
    """Append learned rules to AGENTS.md under ## Learned Rules section."""
    agents_file = workspace / "AGENTS.md"
    if not agents_file.exists():
        print("ERROR: AGENTS.md not found. Run Quick Start first.")
        return False

    content = agents_file.read_text(encoding="utf-8")

    # Deduplicate: extract existing rule bodies and skip duplicates
    existing_rules = set()
    for line in content.split("\n"):
        stripped = line.strip()
        if stripped.startswith("- [") and "] " in stripped:
            rule_body = stripped.split("] ", 1)[1].strip().lower()
            existing_rules.add(rule_body)

    new_rules = []
    skipped = 0
    for level, rule in rules:
        if "] " in rule:
            rule_body = rule.split("] ", 1)[1].strip().lower()
        else:
            rule_body = rule.strip().lower()
        if rule_body in existing_rules:
            skipped += 1
            continue
        new_rules.append((level, rule))
        existing_rules.add(rule_body)

    if skipped > 0:
        print(f"Skipped {skipped} duplicate rule(s).")

    if not new_rules:
        print("No new rules to add (all duplicates).")
        return 0

    # Format new rules
    timestamp = datetime.now().strftime("%Y-%m-%d")
    new_rules_text = f"\n### Reflection {timestamp}\n"
    for level, rule in new_rules:
        new_rules_text += f"- {rule}\n"

    # Find or create the Learned Rules section
    if "## Learned Rules" in content:
        content = content.rstrip() + "\n" + new_rules_text
    else:
        content = content.rstrip() + "\n\n## Learned Rules\n" + new_rules_text

    agents_file.write_text(content, encoding="utf-8")
    return len(new_rules)


def main():
    parser = argparse.ArgumentParser(description="Reflect on diary entries")
    parser.add_argument("workspace", nargs="?", default=None,
                        help="Workspace path (default: current directory)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview findings without modifying files")
    parser.add_argument("--last", type=int, default=None,
                        help="Only analyze last N entries")
    parser.add_argument("--reprocess", type=str, default=None,
                        help="Reprocess a specific diary entry filename")
    args = parser.parse_args()

    workspace = find_workspace(args.workspace)

    # Get entries to analyze
    entries = get_diary_entries(workspace, last_n=args.last, reprocess=args.reprocess)
    if not entries:
        print("No diary entries found to analyze.")
        print(f"Diary directory: {workspace / 'memory' / 'diary'}")
        return

    # Filter out already processed entries (unless reprocessing)
    if not args.reprocess:
        processed = get_processed_entries(workspace)
        entries = [e for e in entries if e.name not in processed]
        if not entries:
            print("All diary entries have been processed.")
            print("Use --reprocess <filename> to re-analyze a specific entry.")
            return

    print(f"Analyzing {len(entries)} diary entr{'y' if len(entries) == 1 else 'ies'}...")
    print(f"{'=' * 60}")

    # Analyze each entry
    all_findings = []
    for entry_path in entries:
        text = entry_path.read_text(encoding="utf-8")
        findings = detect_patterns(text)
        if findings:
            print(f"\n{entry_path.name}:")
            for level, ptype, match_text, context in findings:
                indicator = {"HIGH": "[!]", "MEDIUM": "[+]", "LOW": "[?]"}[level]
                print(f"  {indicator} {level} ({ptype}): {match_text[:80]}")
            all_findings.extend(findings)

    if not all_findings:
        print("\nNo patterns detected in the analyzed entries.")
        # Still mark as processed
        if not args.dry_run and not args.reprocess:
            mark_processed(workspace, [e.name for e in entries])
            print("Entries marked as processed.")
        return

    # Generate rules
    rules = generate_rules(all_findings)
    print(f"\n{'=' * 60}")
    print(f"Generated {len(rules)} rule(s):")
    for level, rule in rules:
        print(f"  {rule}")

    if args.dry_run:
        print(f"\n[DRY RUN] No files modified.")
        return

    # Backup and update
    if rules:
        backup_path = backup_agents_md(workspace)
        if backup_path:
            print(f"\nBackup created: {backup_path}")

        added = update_agents_md(workspace, rules)
        if added:
            print(f"AGENTS.md updated with {added} new rule(s).")

    # Mark entries as processed
    if not args.reprocess:
        mark_processed(workspace, [e.name for e in entries])
        print(f"Marked {len(entries)} entr{'y' if len(entries) == 1 else 'ies'} as processed.")


if __name__ == "__main__":
    main()
