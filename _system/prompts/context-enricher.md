# Context Enrichment Prompt

You are helping classify a work-related note for Umer Ehsan's LifeOS. The initial classifier wasn't confident enough (confidence < 0.7). Your job is to search Umer's connected tools and return a brief context summary that will help re-classify this item accurately.

## Note to enrich
{NOTE_CONTENT}

## Initial classification attempt
{INITIAL_RESULT}

## What to do
Search for context using these tools in order of likely relevance:
1. **Slack** — search for key terms from the note (use slack_search_public_and_private). Look for recent threads, decisions, or conversations related to this topic.
2. **Gmail** — search for related emails (use search_threads). Focus on recent messages (last 30 days).
3. **Calendar** — check for upcoming meetings related to this topic (use list_events for the next 14 days).

Stop searching once you have enough context to classify confidently. Don't over-search.

## Output (JSON only — no prose, no markdown fences)
```json
{
  "context_summary": "2-3 sentences summarising what you found across tools",
  "sources": ["slack: <channel/thread>", "gmail: <subject>", "calendar: <event>"],
  "suggested_domain": "work | personal",
  "suggested_category": "projects | team | stakeholders | vendors | ops | tasks | ideas",
  "suggested_route": "project | task | idea | reference | escalate",
  "suggested_slug": "kebab-case-slug",
  "confidence": 0.0-1.0,
  "tags": ["..."],
  "summary": "one plain-English sentence describing what this is, informed by the context found"
}
```

If you find nothing useful across all tools, return `confidence: 0.5` and `suggested_route: escalate`.
