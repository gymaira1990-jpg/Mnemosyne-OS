# Diary pipeline: make "one entry a day" run by itself

> Goal: the server writes one diary entry per day and serves it — even when your laptop is off.
> Prerequisite: a working deployment per [`INSTALL.md`](../INSTALL.md) where
> `GET /api/v1/memory-os/diary` returns data.
> Access-control / passkey setup: see [`DEPLOY-PRIVATE.md`](DEPLOY-PRIVATE.md).

> ⚠️ **Important boundary:** the diary generation job and the export/render scripts are
> **not shipped in this repository**. They are application-specific jobs that depend on your corpus and
> scheduling. This document provides the **data contract, scheduling shape, and failure handling** so you
> can implement your own. What *is* runnable here: `integrations/card-builder/` (turns conversations into
> cards), `scripts/seed_demo.py --cards` (loads demo cards), `scripts/eval_recall.py` (recall evals).

## 1. Data flow

```
1. Conversations → stored memories (result cards)
        ↓
2. Daily at a fixed time: read yesterday's result cards → LLM writes 100–180 chars → stored as a memory
        ↓  (diary card: content starts with "[每日日记] 日期：YYYY-MM-DD")
3. Export: diary / feelings / session log → data.json for a front end
        ↓
4. Render: data.json + session skeleton → static HTML (or let the front end fetch data.json)
```

**There is one source of truth: the PostgreSQL memory cards.** Do not keep a second Markdown copy as truth —
when the two drift, rendering the stale one silently replaces the complete one.

## 2. Schedule (times can change; order must not)

| Time | Job | Depends on | If it fails |
|---|---|---|---|
| 03:20 | Card polish (optional) | — | Quality drops slightly |
| **04:30** | **Write yesterday's diary** | Yesterday's result cards stored | No entry for yesterday; re-run next day |
| **05:10** | **Export data.json** | 04:30 finished | Front end shows stale data |
| **05:25** | **Render page** | 05:10 finished | Site keeps the previous version (silent, stale) |

Add to `crontab -e`. Example with **placeholder script names** — replace them with your own jobs and path
(`/opt/mnemosyne` is just a conventional install directory):

```cron
30 4 * * * cd /opt/mnemosyne && set -a && . .env && set +a && ./venv/bin/python3 your_diary_job.py >> $HOME/logs/diary.log 2>&1
10 5 * * * cd /opt/mnemosyne && ./venv/bin/python3 your_export_job.py >> $HOME/logs/export.log 2>&1
25 5 * * * bash /opt/mnemosyne/your_render.sh >> $HOME/logs/render.log 2>&1
```

> **Log paths must be writable by the cron user.** Redirecting to `/var/log/` as a normal user makes the
> shell fail before running the job, and cron does not report it. If nothing happens, check whether the log
> file was created.

## 3. Three design rules

1. **Write something even on days with no conversation** — a short "quiet day" entry is fine, but never
   invent events that did not happen.
2. **Idempotency keys on the date inside the card, not `created_at`** — backfills would otherwise mark
   every day as already written. Check `content LIKE '[每日日记] 日期：' || $1 || '%'` (keep the trailing `%`).
3. **Hard gate on rendering** — if the rendered output is unexpectedly small (e.g. `<300KB`), keep the
   previous live version instead of replacing it. Prefer stale over broken.

## 4. Render skeleton (example; renderer is yours)

```bash
#!/bin/bash
set -euo pipefail
APP=/opt/mnemosyne
OUT=/tmp/book_$$.html
cd "$APP"
DIARY_DAYS_JSON=/var/www/private/diary/data.json \
python3 your_render.py --out "$OUT"

SIZE=$(stat -c%s "$OUT")
if [ "$SIZE" -lt 300000 ]; then
  echo "output only $SIZE bytes — refusing to replace live version"; rm -f "$OUT"; exit 1
fi
install -o www-data -g www-data -m 644 "$OUT" /var/www/private/diary/index.html
rm -f "$OUT"
```

Pass inputs through environment variables (`DIARY_DAYS_JSON`, `DIARY_FONTS`, optional `DIARY_STATE_DB`).
Hard-coding `$HOME` paths causes silent wrong-source rendering on servers.

## 5. Self-check

```bash
# 1) Did the diary card get written? (count > 0)
psql -d mnemosyne -c "select count(*) from memories where content like '[每日日记] 日期：%' and not is_deleted;"

# 2) Do the job logs have today's lines?
ls -l $HOME/logs/{diary,export,render}.log

# 3) Is the served file fresh?
ls -l /var/www/private/diary/index.html
```

## 6. One-line summary

**Schedule on the server, source of truth in the database, fallback is "stale beats broken".**
