#!/usr/bin/env python3
"""
LifeOS Inbox Classifier v2
Two-stage classification:
  Stage 1: Fast Haiku pass — emits domain/category/route/confidence
  Stage 2: Context enrichment via Slack/Gmail/Calendar — only for work items
           where confidence < 0.7

Taxonomy:
  work/    projects | team | stakeholders | vendors | ops | tasks | ideas
  personal/ home | family | finance | projects | tasks | ideas
"""
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

VAULT = Path.home() / "Library/CloudStorage/GoogleDrive-umer.ehsan@news.co.uk/My Drive/LifeOS"
INBOX           = VAULT / "_inbox"
CLASSIFIER_PROMPT  = (VAULT / "_system/prompts/inbox-classifier.md").read_text()
ENRICHER_PROMPT    = (VAULT / "_system/prompts/context-enricher.md").read_text()
REVIEW_QUEUE    = VAULT / "_system/review-queue.md"
CATEGORIES_FILE = VAULT / "_system/categories.json"
PROJECT_TEMPLATE = (VAULT / "_system/templates/proposed-plan.md").read_text()

ENRICHMENT_THRESHOLD = 0.7  # only enrich work items below this

# ── category registry ─────────────────────────────────────────────────────────

def load_categories():
    if CATEGORIES_FILE.exists():
        return json.loads(CATEGORIES_FILE.read_text())
    return {"work": {}, "personal": {}, "dynamic": {}}

def record_category(domain, category, slug):
    cats = load_categories()
    key = f"{domain}/{category}"
    cats.setdefault("dynamic", {})
    if category not in ["projects","team","stakeholders","vendors","ops","tasks","ideas",
                         "home","family","finance"]:
        cats["dynamic"][key] = cats["dynamic"].get(key, 0) + 1
        # Flag for review if a new category accumulates 3+ items
        if cats["dynamic"][key] == 3:
            append_review_queue(
                slug=f"new-category-{key.replace('/','-')}",
                summary=f"New category '{key}' now has 3+ items — consider formalising it",
                reason="dynamic-category-threshold",
                source_file="system"
            )
    CATEGORIES_FILE.write_text(json.dumps(cats, indent=2))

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

def slugify(text, max_len=40):
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text[:max_len] or "item"

def run_claude(prompt, model="claude-haiku-4-5-20251001", tools=None):
    """Run claude CLI, optionally with tool access for enrichment."""
    cmd = ["claude", "-p", prompt, "--model", model, "--output-format", "text"]
    if tools:
        cmd += ["--allowedTools"] + tools
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    output = result.stdout.strip()
    output = re.sub(r"^```json\s*", "", output)
    output = re.sub(r"\s*```$", "", output)
    return output

def parse_json(text):
    # Find first { ... } block in case model adds surrounding text
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        return json.loads(match.group())
    return json.loads(text)

def append_review_queue(slug, summary, reason, source_file):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    content = REVIEW_QUEUE.read_text() if REVIEW_QUEUE.exists() else \
        "# Review Queue\n\n| Date | File | Reason | Summary | Your call |\n|---|---|---|---|---|\n"
    row = f"| {ts} | {source_file} | {reason} | {summary} | _(triage me)_ |\n"
    REVIEW_QUEUE.write_text(content + row)

# ── stage 1: fast classify ────────────────────────────────────────────────────

def classify_fast(raw_content):
    prompt = f"""{CLASSIFIER_PROMPT}

---
NOTE TO CLASSIFY:
{raw_content}
---

Respond with ONLY valid JSON, no markdown fences, no commentary."""
    output = run_claude(prompt, model="claude-haiku-4-5-20251001")
    return parse_json(output)

# ── stage 2: context enrichment ───────────────────────────────────────────────

def enrich_with_context(raw_content, initial_result):
    prompt = ENRICHER_PROMPT \
        .replace("{NOTE_CONTENT}", raw_content) \
        .replace("{INITIAL_RESULT}", json.dumps(initial_result, indent=2))

    # Give enricher access to Slack, Gmail, Calendar tools
    enrichment_tools = [
        "mcp__f4f6c8f4-1aff-449f-8c55-937a734a664b__slack_search_public_and_private",
        "mcp__40a917ff-2408-4089-9f1a-8b2b9a6025c4__search_threads",
        "mcp__2e5a25ea-50a9-4726-8bf1-8b4268f753c7__list_events",
    ]
    output = run_claude(
        prompt,
        model="claude-haiku-4-5-20251001",
        tools=enrichment_tools
    )
    enriched = parse_json(output)
    # Map enricher output back to classifier schema
    return {
        "domain":   initial_result.get("domain", "work"),
        "category": enriched.get("suggested_category", initial_result.get("category")),
        "route":    enriched.get("suggested_route", "escalate"),
        "slug":     enriched.get("suggested_slug", initial_result.get("slug")),
        "confidence": enriched.get("confidence", 0.5),
        "tags":     enriched.get("tags", []),
        "summary":  enriched.get("summary", initial_result.get("summary", "")),
        "context_summary": enriched.get("context_summary", ""),
        "sources":  enriched.get("sources", []),
        "enrichment_needed": False,
    }

# ── routing ───────────────────────────────────────────────────────────────────

def dest_dir(domain, category, route):
    """Return the vault Path for a given domain/category/route."""
    base = VAULT / domain / category
    if route == "project":
        return VAULT / domain / "projects"
    return base

def scaffold_project(slug, domain, category, summary, raw_body, source_file, context=""):
    project_dir = VAULT / domain / "projects" / slug
    (project_dir / "research").mkdir(parents=True, exist_ok=True)
    (project_dir / "sources").mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).astimezone().isoformat()

    brain_dump = project_dir / "brain-dump.md"
    brain_dump.write_text(
        f"---\nstatus: capturing\nslug: {slug}\ndomain: {domain}\ncategory: {category}\ncreated: {ts}\n---\n\n"
        f"# Brain Dump: {slug}\n\n"
        f"> Original capture from {source_file}\n\n"
        f"{raw_body}\n"
        + (f"\n## Context from tools\n{context}\n" if context else "")
    )
    plan = project_dir / "proposed-plan.md"
    plan.write_text(
        f"---\nstatus: draft\nslug: {slug}\ndomain: {domain}\ncategory: {category}\ncreated: {ts}\n---\n\n"
        f"# Proposed Plan: {slug}\n\n"
        f"*Awaiting research pass — change brain-dump.md status to `researched-pending` to trigger.*\n\n"
        f"**Summary:** {summary}\n"
    )
    return project_dir

def route_item(result, raw_body, source_file):
    domain   = result.get("domain", "personal")
    category = result.get("category", "tasks")
    route    = result.get("route", "escalate")
    slug     = result.get("slug", slugify(raw_body[:40]))
    tags     = result.get("tags", [])
    summary  = result.get("summary", "")
    context  = result.get("context_summary", "")
    sources  = result.get("sources", [])
    ts = datetime.now(timezone.utc).astimezone().isoformat()

    record_category(domain, category, slug)

    if route == "escalate":
        append_review_queue(slug, summary or raw_body[:80],
                            f"confidence={result.get('confidence','?')}", source_file)
        print(f"  -> [escalate] → review-queue.md")
        return

    fm = {
        "status":   "open" if route == "task" else route,
        "slug":     slug,
        "domain":   domain,
        "category": category,
        "tags":     ", ".join(tags),
        "captured": ts,
        "source":   source_file,
    }
    if summary:
        fm["summary"] = summary
    if context:
        fm["context"] = context[:200]
    if sources:
        fm["sources"] = " | ".join(sources)

    if route == "project":
        project_dir = scaffold_project(slug, domain, category, summary,
                                       raw_body, source_file, context)
        print(f"  -> [project] scaffolded: {domain}/projects/{slug}/")

    elif route in ("task", "idea", "reference"):
        # For task: use domain/category/slug.md
        # For idea:  use domain/ideas/slug.md
        # For reference: use domain/category/slug.md
        if route == "idea":
            target_dir = VAULT / domain / "ideas"
        else:
            target_dir = VAULT / domain / category
        target_dir.mkdir(parents=True, exist_ok=True)
        dest = target_dir / f"{slug}.md"
        dest.write_text(write_frontmatter(fm, f"# {slug}\n\n{raw_body}\n"))
        print(f"  -> [{route}] filed: {domain}/{category if route != 'idea' else 'ideas'}/{slug}.md")

# ── main ──────────────────────────────────────────────────────────────────────

def process_file(path):
    text = path.read_text()
    fm, body = read_frontmatter(text)
    if fm.get("status", "new") != "new":
        return

    print(f"\nClassifying: {path.name}")
    raw_content = body.strip() or text.strip()

    # Stage 1: fast classify
    try:
        result = classify_fast(raw_content)
    except Exception as e:
        print(f"  ! classifier error: {e} — escalating")
        append_review_queue(path.stem, raw_content[:80], f"classifier-error: {e}", path.name)
        fm["status"] = "escalated"
        path.write_text(write_frontmatter(fm, body))
        return

    print(f"  stage1: domain={result.get('domain')} category={result.get('category')} "
          f"route={result.get('route')} confidence={result.get('confidence')}")

    # Stage 2: context enrichment (work + low confidence only)
    if result.get("enrichment_needed") and \
       result.get("domain") == "work" and \
       result.get("confidence", 1.0) < ENRICHMENT_THRESHOLD:
        print(f"  -> enriching with Slack/Gmail/Calendar context...")
        try:
            enriched = enrich_with_context(raw_content, result)
            result = enriched
            print(f"  stage2: category={result.get('category')} route={result.get('route')} "
                  f"confidence={result.get('confidence')}")
        except Exception as e:
            print(f"  ! enrichment unavailable ({e}) — routing on stage1 result")
            # Don't escalate — just route on what we have; only escalate if truly unsure
            if result.get("confidence", 0) < 0.5:
                result["route"] = "escalate"

    route_item(result, raw_content, path.name)

    # Mark inbox file as processed
    fm["status"] = "classified"
    fm["routed_to"] = f"{result.get('domain')}/{result.get('category')}/{result.get('route')}"
    fm["slug"] = result.get("slug", path.stem)
    path.write_text(write_frontmatter(fm, body))

def main():
    new_files = [f for f in sorted(INBOX.glob("*.md"))
                 if read_frontmatter(f.read_text())[0].get("status", "new") == "new"]

    if not new_files:
        print("No new inbox items to classify.")
        return

    print(f"Found {len(new_files)} new item(s) to classify...")
    for f in new_files:
        process_file(f)
    print("\nDone.")

if __name__ == "__main__":
    main()
