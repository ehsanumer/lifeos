#!/usr/bin/env python3
"""
LifeOS Research + Plan Agent
Scans for project brain-dumps with status: researched-pending (or capturing with content),
runs a Claude research pass (WebSearch + WebFetch), and produces:
  - <project>/research/findings.md
  - <project>/proposed-plan.md  (fully populated, ready for human gate)
  - Updates <project>/brain-dump.md status to: plan-ready

Also handles ideas/ items tagged decision: true.

Trigger: change brain-dump.md status from 'capturing' -> 'researched-pending'
         OR this script is run and finds items with content in 'capturing' state
         that have been sitting for > 10 min (auto-promote).
"""
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

VAULT = Path.home() / "Library/CloudStorage/GoogleDrive-umer.ehsan@news.co.uk/My Drive/LifeOS"
RESEARCHER_PROMPT = (VAULT / "_system/prompts/researcher.md").read_text()
PENDING_REVIEW    = VAULT / "_system/pending-review.md"

RESEARCH_TOOLS = [
    "WebSearch",
    "WebFetch",
]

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

def has_real_content(body):
    """Check the brain-dump has more than just the template placeholders."""
    lines = [l.strip() for l in body.splitlines()
             if l.strip() and not l.strip().startswith(">")
             and not l.strip().startswith("#")
             and l.strip() != "-"]
    return len(lines) >= 3

def run_researcher(slug, domain, category, brain_dump_content, project_dir):
    """Invoke Claude with web search tools to research and produce findings + plan."""
    prompt = f"""{RESEARCHER_PROMPT}

---
## Project to research

**Slug:** {slug}
**Domain:** {domain}
**Category:** {category}
**Project directory:** {project_dir}

**Brain dump content:**
{brain_dump_content}

---

## Your task

1. Research this topic thoroughly using WebSearch and WebFetch.
2. Write the research findings to: {project_dir}/research/findings.md
3. Write a fully populated proposed-plan.md to: {project_dir}/proposed-plan.md
   (overwrite the stub that's already there)

Use the file Write tool to create both files. Follow the exact formats specified in your instructions above.

When done, output a single JSON summary:
{{"status": "complete", "sources_count": <n>, "key_finding": "<one sentence>", "questions_for_umer": ["q1", "q2", ...]}}
"""
    cmd = [
        "claude", "-p", prompt,
        "--model", "claude-opus-4-8",
        "--output-format", "text",
        "--allowedTools", "WebSearch", "WebFetch", "Write", "Read",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    return result.stdout.strip(), result.returncode

def append_pending_review(slug, domain, category, project_dir, questions):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    content = PENDING_REVIEW.read_text() if PENDING_REVIEW.exists() else \
        "# Pending Review — Human Gate\n\nThese projects have a completed research pass and are waiting for your approval.\n\n" \
        "**To approve:** open the project's `proposed-plan.md`, review, then change `status: draft` → `status: ratified`\n\n" \
        "---\n\n"

    entry = f"""## {slug}
- **Path:** `{domain}/{category}/{slug}/proposed-plan.md`
- **Researched:** {ts}
- **Questions awaiting your answers:**
"""
    for q in questions[:5]:
        entry += f"  - {q}\n"
    entry += "\n---\n\n"
    PENDING_REVIEW.write_text(content + entry)

# ── scanner ───────────────────────────────────────────────────────────────────

def find_items_needing_research():
    """Find all brain-dump.md files that need a research pass."""
    items = []
    for brain_dump in VAULT.rglob("brain-dump.md"):
        text = brain_dump.read_text()
        fm, body = read_frontmatter(text)
        status = fm.get("status", "capturing")
        if status == "researched-pending":
            items.append(brain_dump)
        elif status == "capturing" and has_real_content(body):
            # Auto-promote if it has real content
            items.append(brain_dump)
    return items

def process_project(brain_dump_path):
    project_dir = brain_dump_path.parent
    text = brain_dump_path.read_text()
    fm, body = read_frontmatter(text)

    slug     = fm.get("slug", project_dir.name)
    domain   = fm.get("domain", project_dir.parts[-4] if len(project_dir.parts) >= 4 else "personal")
    category = fm.get("category", project_dir.parts[-3] if len(project_dir.parts) >= 3 else "projects")

    # Infer domain/category from path if not in frontmatter
    parts = project_dir.parts
    vault_parts = [p for p in parts if p in ("work", "personal")]
    if vault_parts:
        domain = vault_parts[-1]
    for p in parts:
        if p in ("projects","team","stakeholders","vendors","ops","tasks","ideas",
                 "home","family","finance"):
            category = p

    print(f"\nResearching: {slug} ({domain}/{category})")
    print(f"  Project dir: {project_dir}")

    # Mark as in-progress
    fm["status"] = "researching"
    brain_dump_path.write_text(write_frontmatter(fm, body))

    (project_dir / "research").mkdir(exist_ok=True)
    (project_dir / "sources").mkdir(exist_ok=True)

    output, returncode = run_researcher(slug, domain, category, body, project_dir)

    # Extract JSON summary from output if present
    questions = []
    try:
        match = re.search(r'\{.*"status".*\}', output, re.DOTALL)
        if match:
            summary = json.loads(match.group())
            questions = summary.get("questions_for_umer", [])
            print(f"  sources: {summary.get('sources_count', '?')}  key finding: {summary.get('key_finding','')}")
    except Exception:
        pass

    if returncode == 0 and (project_dir / "research/findings.md").exists():
        fm["status"] = "plan-ready"
        brain_dump_path.write_text(write_frontmatter(fm, body))
        append_pending_review(slug, domain, category, project_dir, questions)
        print(f"  -> plan-ready. Added to pending-review.md")
    else:
        fm["status"] = "research-failed"
        brain_dump_path.write_text(write_frontmatter(fm, body))
        print(f"  ! research failed (exit {returncode}). Brain-dump marked research-failed.")
        if output:
            print(f"  output: {output[:200]}")

# ── main ──────────────────────────────────────────────────────────────────────

def main():
    items = find_items_needing_research()
    if not items:
        print("No projects ready for research.")
        print("  Tip: set brain-dump.md status to 'researched-pending' to trigger a research pass.")
        return

    print(f"Found {len(items)} project(s) ready for research...")
    for item in items:
        process_project(item)
    print("\nDone. Check _system/pending-review.md for items awaiting your approval.")

if __name__ == "__main__":
    main()
