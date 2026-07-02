---
date: {{date:YYYY-MM-DD}}
week: {{date:YYYY-[W]WW}}
type: weekly-review
---

# Weekly Review — {{date:DD MMMM YYYY}}

> 15 minutes. Replace your memory with a system.

---

## 🔴 Overdue — act on these first

```tasks
not done
due before today
```

---

## 📅 Due this week

```tasks
not done
due this week
```

---

## 💼 Work — open tasks

```tasks
not done
path includes work
```

---

## 🏠 Personal — open tasks

```tasks
not done
path includes personal
```

---

## 📋 Awaiting your approval (human gate)

```dataview
TABLE summary AS "Summary", category AS "Category", file.mtime AS "Updated"
FROM "work" OR "personal"
WHERE status = "plan-ready" OR status = "draft"
SORT file.mtime DESC
```

---

## 💡 Parked ideas — worth revisiting?

```dataview
LIST summary
FROM "work/ideas" OR "personal/ideas" OR "personal/finance"
WHERE status = "parked"
SORT captured ASC
LIMIT 5
```

---

## 🔁 Upcoming recurring items

```tasks
not done
is recurring
due before in 2 weeks
```

---

## 📝 Reflection (fill in)

**What went well this week?**
-

**What didn't get done? Why?**
-

**What do the kids need next week?**
-

**Any house/reno decisions outstanding?**
-

**One thing to do differently next week:**
-
