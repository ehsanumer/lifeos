---
cssclasses: [dashboard]
---

# LifeOS Dashboard

> Your live view of everything in the pipeline. All sections update automatically.

---

## 🔴 Overdue — do these now

```tasks
not done
due before today
short mode
```

---

## 📅 Due this week

```tasks
not done
due this week
group by due
short mode
```

---

## 🔔 Needs your attention

### Pending review (human gate)
```dataview
TABLE summary AS "Summary", category AS "Category", file.mtime AS "Last updated"
FROM "work" OR "personal"
WHERE status = "plan-ready" OR status = "draft" OR status = "ratified"
SORT file.mtime ASC
```

### Escalated — low confidence items to triage
```dataview
TABLE file.mtime AS "Flagged"
FROM "_system"
WHERE file.name = "review-queue"
```

---

## 💼 Work

### Open tasks
```tasks
not done
path includes work
group by path
short mode
```

### Active projects
```dataview
TABLE status AS "Stage", summary AS "Summary", file.mtime AS "Updated"
FROM "work/projects"
WHERE file.name = "proposed-plan"
SORT file.mtime DESC
```

---

## 🏠 Personal

### Open tasks
```tasks
not done
path includes personal
group by path
short mode
```

### Active projects
```dataview
TABLE status AS "Stage", summary AS "Summary"
FROM "personal/projects" OR "personal/home"
WHERE file.name = "proposed-plan"
SORT file.mtime DESC
```

---

## 💡 Parked ideas
```dataview
TABLE summary AS "Idea", domain AS "Domain", tags AS "Tags", captured AS "Captured"
FROM "work/ideas" OR "personal/ideas" OR "personal/finance"
WHERE status = "parked"
SORT captured DESC
LIMIT 10
```

---

## 🔁 Recurring tasks due soon
```tasks
not done
is recurring
due before in 2 weeks
short mode
```

---

## 📥 Inbox (unclassified)
```dataview
TABLE source AS "Source", file.mtime AS "Arrived"
FROM "_inbox"
WHERE status = "new"
SORT file.mtime DESC
```

---

## ✅ Recently completed
```tasks
done
done after 7 days ago
short mode
```

---

*💡 Tip: Add a due date to any task anywhere in the vault using the 📅 emoji: `- [ ] Task name 📅 2026-07-01`*
*Recurring tasks: `- [ ] Task name 🔁 every week 📅 2026-06-30`*
