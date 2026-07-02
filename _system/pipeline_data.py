#!/usr/bin/env python3
"""
LifeOS Pipeline Data Generator
Reads vault files and outputs pipeline-data.json for the visualization.
"""
import json
import re
from pathlib import Path
from datetime import datetime, timezone

VAULT = Path.home() / "Library/CloudStorage/GoogleDrive-umer.ehsan@news.co.uk/My Drive/LifeOS"
OUT = VAULT / "pipeline-data.json"

STAGES = [
    {"id": "inbox",     "label": "Inbox",       "icon": "📥", "color": "#00e5ff"},
    {"id": "classify",  "label": "Classifying",  "icon": "🧠", "color": "#7c4dff"},
    {"id": "tasks",     "label": "Tasks",        "icon": "✅", "color": "#00b0ff"},
    {"id": "research",  "label": "Researching",  "icon": "🔬", "color": "#ff9800"},
    {"id": "plan",      "label": "Plan Ready",   "icon": "📋", "color": "#ff5252"},
    {"id": "gate",      "label": "Human Gate",   "icon": "🔑", "color": "#ff4081"},
    {"id": "execute",   "label": "Executing",    "icon": "⚙️",  "color": "#69f0ae"},
    {"id": "done",      "label": "Done",         "icon": "🚀", "color": "#b9f6ca"},
    {"id": "escalated", "label": "Escalated",    "icon": "⚠️",  "color": "#ffd740"},
]

def read_fm(text):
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

def classify_file(path, fm):
    """Return stage id for a file based on its path and frontmatter."""
    rel = str(path.relative_to(VAULT))
    status = fm.get("status", "")
    name = path.name

    # Inbox
    if rel.startswith("_inbox/"):
        if status == "new":
            return "inbox"
        return "classify"

    # Escalated
    if "review-queue" in rel:
        return "escalated"

    # Project files
    if name == "proposed-plan.md":
        if status in ("complete",):
            return "done"
        if status in ("queued", "executing"):
            return "execute"
        if status in ("ratified",):
            return "gate"
        if status in ("plan-ready", "draft", "researched-pending"):
            return "plan"

    if name == "brain-dump.md":
        if status in ("researching", "researched-pending"):
            return "research"
        if status in ("capturing",):
            return "research"

    # Tasks / ideas / references
    if status in ("open",):
        return "tasks"
    if status in ("parked",):
        return "tasks"

    return None

def make_item(path, fm, body):
    rel = str(path.relative_to(VAULT))
    summary = fm.get("summary", "")
    if not summary:
        # Try first non-empty line of body
        for line in body.splitlines():
            line = line.strip().lstrip("#").strip()
            if line and not line.startswith(">") and len(line) > 3:
                summary = line[:80]
                break
    slug = fm.get("slug", path.stem)
    domain = fm.get("domain", "")
    category = fm.get("category", "")
    return {
        "slug": slug,
        "summary": summary or slug,
        "domain": domain,
        "category": category,
        "path": rel,
        "status": fm.get("status", ""),
    }

def build():
    stage_map = {s["id"]: [] for s in STAGES}

    for md in VAULT.rglob("*.md"):
        # Skip hidden, templates, system prompts
        parts = md.parts
        if any(p.startswith(".") for p in parts):
            continue
        rel = str(md.relative_to(VAULT))
        if rel.startswith("_system/prompts") or rel.startswith("_system/templates"):
            continue
        if md.name in ("dashboard.md", "kanban.md", "README.md", "weekly-review.md"):
            continue

        try:
            text = md.read_text(encoding="utf-8")
        except Exception:
            continue

        fm, body = read_fm(text)
        stage = classify_file(md, fm)
        if stage and stage in stage_map:
            stage_map[stage].append(make_item(md, fm, body))

    # Build output
    stages_out = []
    for s in STAGES:
        items = stage_map[s["id"]]
        stages_out.append({**s, "items": items, "count": len(items)})

    total = sum(s["count"] for s in stages_out)
    data = {
        "updated": datetime.now(timezone.utc).astimezone().isoformat(),
        "total": total,
        "stages": stages_out,
    }
    OUT.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    print(f"Written {OUT} ({total} items across {len(STAGES)} stages)")

if __name__ == "__main__":
    build()
