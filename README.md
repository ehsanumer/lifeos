# LifeOS — From Inbox to Shipped

Your idea-to-completion pipeline. One human checkpoint per item; everything else is agents.

## How it flows

1. **Capture** → drop *anything* (email, WhatsApp/Telegram, voice memo, typed note, link) into `_inbox/`. No structure required — just dump it.
2. **Classify** (runs automatically, ~every 15 min, cheap model) → reads each inbox note, decides what it is, files it:
   - `project_shaped` → `potential_projects/<slug>/`
   - `decision_needed` → `ideas/<slug>.md` (queued for research)
   - `recurring_reminder` → `gtd/recurring/<slug>.md` (+ scheduled reminder)
   - `gtd_action` → `gtd/<context>.md`
   - `idea_park` → `ideas/<slug>.md`
   - `reference` → `reference/<slug>.md`
   - `escalate` (low confidence) → `_system/review-queue.md` for you to triage
3. **Process** → for project/decision items, a research agent investigates (web, YouTube, GitHub, Reddit, etc.) and drafts `proposed-plan.md` from the template in `_system/templates/`.
4. **Human gate (the only checkpoint)** → you open `proposed-plan.md`, edit/approve/reject. Approving = changing `status: draft` → `status: ratified` and running `/promote-project <slug>`.
5. **Execute** → a PM agent reads the ratified plan, spins up exactly the workers that item needs (research / build / test / compare-options / reminder-scheduler / review-critic), and runs the work.
6. **Final confirm** → when execution completes, you get a short summary to confirm you're happy (or send back for adjustment).

## Folder map
- `_inbox/` — raw capture, untouched until classified
- `potential_projects/<slug>/` — project scaffolds: brain-dump, proposed-plan, research/, sources/
- `ideas/` — parked thoughts and decisions awaiting research/choice
- `gtd/` — simple action items by context; `gtd/recurring/` for recurring/reminder items
- `reference/` — retained info, no action needed
- `areas/` — ongoing life domains (house, kids, finance, etc.) — living notes, not projects
- `_system/` — prompts, templates, review queue — the plumbing

## Weekly rhythm
A digest is generated each week summarising: open decisions awaiting you, escalated items in the review queue, upcoming recurring/reminder items (school, kids, seasonal), and stalled projects. ~15 minutes, replace memory recall with a reliable pull mechanism.

## Status
🟡 Scaffold created. Next: wire up capture channel(s), the classifier cron job, and the digest schedule.
