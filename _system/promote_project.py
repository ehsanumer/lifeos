#!/usr/bin/env python3
"""
LifeOS /promote-project
Usage: python3 promote_project.py <slug>
   or: python3 promote_project.py --scan   (find all ratified plans and promote them)

Checks that proposed-plan.md has status: ratified, then hands off to the PM agent
which reads the plan, provisions the right workers, executes them, and writes a
completion summary back to the project directory.
"""
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

VAULT = Path.home() / "Library/CloudStorage/GoogleDrive-umer.ehsan@news.co.uk/My Drive/LifeOS"
PM_PROMPT = (VAULT / "_system/prompts/pm-agent.md").read_text()
COMPLETED_LOG = VAULT / "_system/completed.md"

# ── helpers ───────────────────────────────────────────────────────────────────

def read_frontmatter(text):
    fm = {}
    if not text.startswith("---"):
        return fm, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return fm, text
    for line in parts[1].strip().splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            fm[k.strip()] = v.strip()
    return fm, parts[2].strip()

def write_frontmatter(fm, body):
    lines = "\n".join(f"{k}: {v}" for k, v in fm.items())
    return f"---\n{lines}\n---\n\n{body}\n"

def find_project(slug):
    """Find a project directory by slug anywhere in the vault."""
    for plan in VAULT.rglob("proposed-plan.md"):
        text = plan.read_text()
        fm, _ = read_frontmatter(text)
        if fm.get("slug") == slug or plan.parent.name == slug:
            return plan.parent, plan
    return None, None

def find_all_ratified():
    """Find all proposed-plan.md files with status: ratified."""
    results = []
    for plan in VAULT.rglob("proposed-plan.md"):
        text = plan.read_text()
        fm, _ = read_frontmatter(text)
        if fm.get("status") == "ratified":
            results.append((plan.parent, plan, fm.get("slug", plan.parent.name)))
    return results

def log_completed(slug, project_dir, status):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    content = COMPLETED_LOG.read_text() if COMPLETED_LOG.exists() else \
        "# Completed Projects\n\n| Date | Slug | Path | Status |\n|---|---|---|---|\n"
    row = f"| {ts} | {slug} | {project_dir} | {status} |\n"
    COMPLETED_LOG.write_text(content + row)

# ── PM agent execution ────────────────────────────────────────────────────────

def queue_for_execution(slug, project_dir, plan_content):
    """Write an execution-queue entry so the lifeos-executor scheduled task picks it up."""
    queue_file = VAULT / "_system/execution-queue.md"
    ts = datetime.now(timezone.utc).astimezone().isoformat()
    content = queue_file.read_text() if queue_file.exists() else \
        "# Execution Queue\n\nItems ratified and awaiting PM agent execution.\n\n"
    entry = f"""## {slug}
- **queued:** {ts}
- **project_dir:** {project_dir}
- **status:** queued

"""
    queue_file.write_text(content + entry)
    print(f"  -> Queued for execution. The lifeos-executor scheduled task will pick this up.")
    print(f"     You'll find the completion summary at: {project_dir}/completion-summary.md")
    return True

# ── promote ───────────────────────────────────────────────────────────────────

def promote(slug, project_dir, plan_path):
    text = plan_path.read_text()
    fm, body = read_frontmatter(text)

    if fm.get("status") != "ratified":
        print(f"  ✗ proposed-plan.md status is '{fm.get('status')}', not 'ratified'.")
        print(f"    Open {plan_path} and change status: draft → status: ratified to approve.")
        return False

    print(f"\nPromoting: {slug}")
    print(f"  Path: {project_dir}")

    # Mark as in-execution
    fm["status"] = "executing"
    fm["execution_started"] = datetime.now(timezone.utc).astimezone().isoformat()
    plan_path.write_text(write_frontmatter(fm, body))

    queued = queue_for_execution(slug, project_dir, body)

    if queued:
        fm["status"] = "queued"
        fm["queued"] = datetime.now(timezone.utc).astimezone().isoformat()
        plan_path.write_text(write_frontmatter(fm, body))
        return True
    return False

# ── main ──────────────────────────────────────────────────────────────────────

def main():
    args = sys.argv[1:]

    if not args or "--help" in args:
        print("Usage:")
        print("  python3 promote_project.py <slug>    — promote a specific project")
        print("  python3 promote_project.py --scan    — promote all ratified plans")
        print("  python3 promote_project.py --list    — list projects awaiting ratification")
        return

    if "--list" in args:
        print("Projects pending ratification:")
        for plan in VAULT.rglob("proposed-plan.md"):
            text = plan.read_text()
            fm, _ = read_frontmatter(text)
            if fm.get("status") in ("draft", "researched-pending"):
                slug = fm.get("slug", plan.parent.name)
                print(f"  {slug:40s}  status={fm.get('status')}  path={plan}")
        return

    if "--scan" in args:
        ratified = find_all_ratified()
        if not ratified:
            print("No ratified plans found. Approve a plan by setting status: ratified in proposed-plan.md")
            return
        print(f"Found {len(ratified)} ratified plan(s)...")
        for project_dir, plan_path, slug in ratified:
            promote(slug, project_dir, plan_path)
        return

    # Single slug
    slug = args[0]
    project_dir, plan_path = find_project(slug)
    if not project_dir:
        print(f"Project '{slug}' not found in vault.")
        print("Use --list to see available projects.")
        return
    promote(slug, project_dir, plan_path)

if __name__ == "__main__":
    main()
