<p align="center">
  <img src="https://img.shields.io/badge/version-9.1.4-brightgreen?style=flat-square" alt="version">
  <img src="https://img.shields.io/github/actions/workflow/status/gymaira1990-jpg/Mnemosyne-OS/test.yml?style=flat-square&label=CI" alt="CI">
  <img src="https://img.shields.io/badge/license-MITNC--1.0-red?style=flat-square" alt="license">
  <img src="https://img.shields.io/badge/python-3.11+-blue?style=flat-square" alt="python">
  <img src="https://img.shields.io/badge/DB-PostgreSQL%2016%20%2B%20pgvector-336791?style=flat-square" alt="postgres">
  <img src="https://img.shields.io/badge/agent-Hermes%20native-8A2BE2?style=flat-square" alt="hermes">
</p>

<h1 align="center">🏛️ Mnemosyne OS</h1>
<h3 align="center">A memory operating system for AI agents</h3>

<p align="center">
  <i>Not a vector store. Not a RAG pipeline.<br>
  Every conversation becomes a cataloged card — with an archive number, entities,<br>
  evidence, and a pointer back to the original transcript. Plus a diary pipeline you can schedule on a server.</i>
</p>

<p align="center">
  <b>🏔️ v9.1.4 · Patch — cleaner product tree, gated docs, clean-room install smoke</b><br>
  <sub>
  <b>Cleaner tree</b>: environment-specific tooling separated; docs describe a reproducible 40-card / 16-question demo baseline<br>
  <b>Gated</b>: docs audit in CI + offline clean-room install smoke (schema → API → demo cards → recall)<br>
  <b>Faster recall</b>: keyword scoring computed in Python — 1.8s → 0.4s on a 45k-memory corpus
  </sub>
</p>

<p align="center">
  <img src="docs/poster.png" alt="Mnemosyne OS architecture" width="640">
</p>

<p align="center">
  <a href="#what-it-solves">What it solves</a> ·
  <a href="#the-seven-capabilities">Capabilities</a> ·
  <a href="#the-diary">The diary</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#operations">Operations</a> ·
  <a href="#measured">Measured</a> ·
  <a href="#vs-rag">vs. RAG</a> ·
  <a href="README_CN.md">🇨🇳 中文</a>
</p>

---

| | |
|---|---|
| **Demo set** | 40 catalog cards · 16 eval questions — snapshot 2026-12-20 (reproduce with `make demo && make eval`) |
| **Recall** | 4 channels fused **server-side in one call** (E/C/T/S) · 94% recall@10 on the demo card set; 38% → 74% with S on a real non-card corpus (first-party) |
| **Trace** | archive no → card → `sid` → original transcript |
| **Butler** | polish / dedupe / diary / gap-sweep — server-side, 7×24 |
| **Diary** | one entry a day, written from real cards only — quiet days included |
| **Stack** | PostgreSQL 16 · pgvector 1024d HNSW · FastAPI |
| **Agent** | Hermes memory provider (11 tools) + 15-tool MCP server + REST API + Python SDK |

---

## What it solves

Long-running agents forget, or worse, remember badly. Five problems that show up in the first month of daily use:

| Problem | What usually happens | What Mnemosyne does |
|---|---|---|
| **Transcripts too long, summaries too lossy** | Blow the context window, or lose the detail you needed | Each meaningful turn becomes a **catalog card**: ≤20-char title, ≤200-char abstract, entity line, evidence line, `sid=` pointer |
| **"I know we discussed this"** | One vector search returns something adjacent but wrong | **Four channels** (exact / keyword / time / semantic) fused with per-channel rank decay, each hit labeled with its channel |
| **Answers cannot be verified** | You can't tell a real memory from a hallucination | Every card carries **evidence** (issue / commit / path / URL); `trace` walks back to the original message |
| **Nothing survives without a human curating it** | The library rots the week you stop maintaining it | **Butler on the server**: polish, dedupe, diary, missed-card sweep — independent of your laptop |
| **Duplicates crowd the top-k** | Two generations of one memory eat two slots | **Dedupe marks, never deletes**; duplicates are down-weighted, one flag removes the mark |

---

## The seven capabilities

### 1. Memory with a shape

```
[Result card] No: K·DEMO·2026-0001
Title: Production nginx terminates TLS on 443
Abstract: nginx terminates TLS on 443 and proxies to 127.0.0.1:8010. Demo row.
Entities: 127.0.0.1
Evidence: docs/CARD-SPEC.md · evals/demo_cards.jsonl
Tags: OPS demo
Source: sid=demo-0001
```

Producing this structure costs **zero LLM tokens** — every field is extracted by rules:
archive number from the sequence allocator, entities by eight regex classes (issue id / commit hash /
version / path / URL / number-with-unit / date / project name), evidence by grading persistence
(issue > commit > repo file > URL > absolute path; `/tmp`, `/cache`, `/scratch` are rejected).

A model only improves the **wording** afterwards, and is forbidden from touching the archive number,
evidence or entity lines. The card is a legal document, not a summary.

### 2. Find it back — four channels in one server call (E/C/T/S)

| Channel | Mechanism | Weight | Runs on |
|---|---|---|---|
| **E** exact | archive no / issue id / commit hash / path — anchored at line start first, full-text fallback | 100 | server |
| **C** keyword | multi-term OR, scored by coverage (hits ÷ terms, denominator capped at 3) | 60 | server |
| **T** time | hits inside a recent window, filtered by topic keywords | 45 | server |
| **S** semantic | 1024-d pgvector HNSW | 40 | server (on by default) |

> **Straight answer**: `/api/v1/memory-os/recall` returns all **four channels in one call** (E/C/T/S), fused and
> scored server-side. Pass `semantic: false` to compare without S — on a real non-card corpus that drops
> recall@10 from **74% to 38%**, which is exactly why S is on by default.

Within each channel, score decays by rank (`K/(K+rank)`, K=10). This matters: flattening a channel into a
single score destroys the ordering the ranking itself produced — we learned that the hard way (§Negative results).

### 3. Two-hop trace

`archive no → card → sid → original conversation`. The vector index is an approximation; the archive number is not.
Anything you can name, you can get back verbatim.

### 4. A butler that runs without you

| Job | When | What it does | Guardrail |
|---|---|---|---|
| Polish | daily 03:20 | Rewrites title + abstract | Never touches archive no / evidence / entities; 20 / 200 char hard caps; idempotent |
| Dedupe | weekly | Mechanical pass (0 tokens, same session + title trigram ≥ 0.8) then model pass for cross-session synonyms | **Marks only**; never deletes or merges |
| Diary | daily 04:30 | Writes the day's entry from real cards | Quiet days get a quiet entry — invented events are forbidden |
| Gap sweep | session start | Reconciles sessions against cards, backfills the difference | Only closed sessions; idempotent |

All four are plain Python jobs on cron. No queue, no worker fleet, no state machine to babysit.

### 5. Tiered retention

Hot / warm / cold with per-tier decay, plus a cold archive that keeps full content recoverable.
Nothing is deleted — it moves, and the move is reversible.

### 6. Palace taxonomy

Memories are also placed in a 7-wing × 20-room tree with library-style call numbers, so **number = position**.
The archive number is not decoration: it is how a human, or an agent, refers to a memory without searching first.

### 7. Agent-native, model-agnostic

Hermes memory provider (11 tools) + 15-tool MCP server, REST API, Python SDK.
Any OpenAI-compatible endpoint: swap `EMBED_MODEL` / `LLM_MODEL_LITE` / `LLM_MODEL_PRO` — no code changes.
Changing the embedding model requires a full re-index; a self-retrieval gate (≥90% top-1) checks it.

---

## The diary

<p align="center">
  <img src="docs/screenshots/diary-guide.png" alt="The diary — UI overview and how it works" width="920">
</p>

Most memory systems stop at retrieval. This one also keeps a **diary** — and it is the part people actually
open every morning.

What it is:

- **One entry per day**, 100–180 characters, first person, written from that day's *real* cards only.
  If nothing happened, the entry says so. Inventing events is forbidden in the prompt and checked in review.
- **Three views**: `Diary` (the daily entries) · `Heart` (feelings worth keeping) · `Stream` (the session log:
  what was worked on, how many tool calls, how it ended).
- **Served as one endpoint**: `GET /api/v1/memory-os/diary` returns `{diary[], sessions[], feel[], counts}` —
  the front end is a single static HTML file that fetches `data.json` and renders. No build step, no framework.

Why put it on the server instead of in the client:

> A diary that only exists while your laptop is open is not a diary, it is a session log.
> The job runs at 04:30 on the server. Days you never opened the laptop still get an entry —
> and that entry is honest about nothing having happened.

Wiring it up:

```cron
# Example only — the diary job script is NOT shipped in this repo (see docs/DIARY-PIPELINE.md)
30 4 * * * cd /opt/mnemosyne && set -a && . .env && set +a \
  && ./venv/bin/python3 your_diary_job.py >> $HOME/logs/diary.log 2>&1
```

The API endpoint `GET /api/v1/memory-os/diary` is included; the generation job is your own script following
the contract in [docs/DIARY-PIPELINE.md](docs/DIARY-PIPELINE.md).

---

## Architecture

```
                    ┌──────────────────────────────┐
   agent / user ───▶│  FastAPI · 8.x + 9.0 routers │
                    └───────────┬──────────────────┘
        ┌───────────────────────┼─────────────────────────┐
        ▼                       ▼                         ▼
 ┌─────────────┐        ┌──────────────┐          ┌───────────────┐
 │   Recall    │        │    Cards     │          │    Butler     │
 │ E · C · T · S│◀─────▶│ archive no   │◀────────▶│ polish        │
 │ fuse + decay│        │ entities     │          │ dedupe        │
 └──────┬──────┘        │ evidence     │          │ diary         │
        │               │ sid ─────────┼──▶ transcript store (SQLite ↔ PG)
        │               └──────┬───────┘          └───────────────┘
        ▼                      ▼
  pgvector 1024d HNSW   PostgreSQL 16 · taxonomy (7×20) · entity graph
```

| Layer | Responsibility | Key endpoints |
|---|---|---|
| 9.0 memory OS | recall / exact / keywords / trace / stats / diary / health | `/api/v1/memory-os/*` |
| 8.x palace | taxonomy, summon, refine, lifecycle | `/api/v1/palace/*` |
| Memory CRUD | write, read, feedback, tiers, metrics | `/api/v1/memories/*`, `/api/v1/metrics` |
| Knowledge | wiki snapshots, skills, TMT consolidation | `/api/v1/wiki`, `/api/v1/skills/*`, `/api/v1/tmt/*` |
| Storage | PG 16 + pgvector (vectors) + entity tables + transcript mirror | — |

**Write path**: turn ends → rules extract structure → card inserted with vector of the *index text*
(title + tags, not the whole abstract — a 28-char index beat a 538-char one by 20 points in our own A/B) →
transcript mirrored for trace.

**Read path**: query → route decides which channel(s) matter → channels run in parallel → fusion by
channel weight × rank decay → duplicates down-weighted → top-k.

---

## Three ways to run it

| Shape | What you get | Start here |
|---|---|---|
| **A · API only** | REST API + Python SDK, bound to localhost | [INSTALL.md](INSTALL.md) |
| **B · API + your own pages** | adds a diary page and/or a search page (LAN) | [docs/PAGES-AND-PORTS.md](docs/PAGES-AND-PORTS.md) |
| **C · Private site on the internet** | the same, but behind a passkey login wall | [docs/DEPLOY-PRIVATE.md](docs/DEPLOY-PRIVATE.md) · [docs/SECRETS-AND-PASSKEY.md](docs/SECRETS-AND-PASSKEY.md) |

The diary is a scheduled job, not a manual chore — it keeps running while your laptop is off:
[docs/DIARY-PIPELINE.md](docs/DIARY-PIPELINE.md).

---

## What's not included

- **Diary generation / export / render jobs** (a daily diary script and related jobs) are application-specific
  and not shipped here. The API contract and scheduling guide are in [docs/DIARY-PIPELINE.md](docs/DIARY-PIPELINE.md).
- **No real user data or private corpora.** The demo corpus in `evals/` is synthetic.
- **No bundled UI.** The repository is API + reference integrations; pages are examples only.
- **No authentication / multi-tenant layer yet** (single-tenant `user_id=default`; see ROADMAP).

---

## Quick Start

> **Handing this repo to an AI agent?** Give it [`DEPLOY-FOR-AI.md`](DEPLOY-FOR-AI.md) — step-by-step commands,
> a pass criterion per step, and the boundaries. Then one command does the work: `bash scripts/bootstrap.sh`.

**Prerequisites** — PostgreSQL 16+ with `pgvector ≥ 0.7` (no Apache AGE needed since v7.8),
Python 3.11+, 8 GB RAM, one OpenAI-compatible LLM + embedding endpoint.

```bash
git clone https://github.com/gymaira1990-jpg/Mnemosyne-OS.git && cd Mnemosyne-OS

# 1. Database (superuser once, for CREATE EXTENSION)
sudo -u postgres createdb mnemosyne
sudo -u postgres psql -d mnemosyne -f docs/schema.sql

# 2. Configure
cp .env.template .env
#    ARK_API_KEY / DEEPSEEK_API_KEY (or any OpenAI-compatible)
#    EMBED_MODEL, LLM_MODEL_LITE, LLM_MODEL_PRO, PGHOST/PGUSER/PGPASSWORD/PGDATABASE

# 3. Install & run
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python3 main.py                      # → http://127.0.0.1:8010

# 4. Verify
curl -s http://127.0.0.1:8010/api/v1/memory-os/health
# → {"status":"ok","router":"memory-os","endpoints":5}
```

**Two search paths — know which one you want:**

- `POST /api/v1/memories/search` — searches your **raw memories** (vector + keyword). Works the moment you store something.
- `POST /api/v1/memory-os/recall` — searches the **catalog cards** (`tome_cards`). A fresh install has no cards yet, so it returns `candidates: []` — that is expected, not a failure. Build cards with `integrations/card-builder/` or load the demo set with `python3 scripts/seed_demo.py --cards evals/demo_cards.jsonl --user demo` (or keep using `memories/search`).

**Hermes users**: the provider lives in `integrations/hermes-provider/` (11 tools); the MCP bridge in `integrations/hermes-mcp/` exposes 15 tools. See [docs/INTEGRATION.md](docs/INTEGRATION.md).

**Something not working? Let the repo tell you what's missing:**

```bash
python3 scripts/doctor.py      # checks Python, deps, .env, PostgreSQL, pgvector, schema, model keys, port
```

It prints one line per check and the exact command to fix each failure, so you don't have to guess.

```bash
python3 scripts/seed_demo.py   # optional: write 5 demo memories and run a real search
```

`seed_demo` writes real embeddings, tags every row with `metadata.demo=true`, and `--clean` removes them.

Full walkthrough (permissions, model backends, macOS/Windows, FAQ): [INSTALL.md](INSTALL.md).

---

---

## Use it your way

| Your situation | What to do |
|---|---|
| **Already running Hermes** | Install the provider from `integrations/hermes-provider/` (11 tools) or the MCP bridge from `integrations/hermes-mcp/` (15 tools). See [docs/INTEGRATION.md](docs/INTEGRATION.md). |
| **Your own agent framework** | Call the REST API (`POST /api/v1/memory-os/recall`, `GET /api/v1/memory-os/trace/{no}`) or import the SDK: `from integrations.sdk import MnemosyneHermesMemory`. |
| **Just want a searchable local store** | You only need 4 tables (`memories`, `entities`, `memory_entities`, `sessions`) and the `/memory-os/*` router. Skip the palace tree, TMT, wiki, skills — they are optional layers. |
| **Want the full thing** | Everything in this repo: catalog cards + palace taxonomy + butler + diary. |

## Make it yours

| What you want to change | Where | Watch out |
|---|---|---|
| Model / provider | `.env`: `EMBED_MODEL`, `LLM_MODEL_LITE`, `LLM_MODEL_PRO` | Changing the **embedding** model invalidates every vector — re-index everything, then run the self-retrieval gate |
| Add a recall channel | `api/memory_os.py` (`_multi_kw` / `_semantic`) + weight table in `core/ranking.py` | Your channel **must return `id`** — returning archive numbers only caused one card to be counted twice and dropped recall from 90% to 70% |
| Change the card format | `integrations/card-builder/build_cards.py` + line regexes in `docs/CARD-SPEC.md` | Archive number, evidence and entity lines are a **contract** for trace; don't let a model rewrite them |
| Add a butler job | new file in `jobs/`, plain Python + cron | Must be idempotent and carry a daily cap — this is the single biggest cost risk |
| Replace the UI | No UI is bundled — build a static page that fetches `data.json` or `/api/v1/*` (see [docs/PAGES-AND-PORTS.md](docs/PAGES-AND-PORTS.md)) | Keep the JSON shape or change both sides |
| Change the diary's voice | Your own diary job (not shipped) — see [docs/DIARY-PIPELINE.md](docs/DIARY-PIPELINE.md) | Keep the "don't invent events" rule; it is load-bearing |
| Add auth / multi-tenant | Not built (single-tenant, `user_id=default`) — see ROADMAP | Don't fake it with a token check; the data model has no tenant column yet |

## Deploy shapes

| Shape | Storage | Good for |
|---|---|---|
| **Single node, PostgreSQL** (standard) | PG 16 + pgvector | most self-hosted setups |
| **Edge–cloud** | local SQLite buffer ↔ PG primary | laptops that go offline; buffers writes, flushes on reconnect |
| **Postgres only, no palace** | 4 core tables | smallest footprint — cards, four-channel recall, trace |

All three run the same `main.py`; the difference is which tables and env vars you configure.


## Operations

| Env var | Default | What it does |
|---|---|---|
| `EMBED_MODEL` | — | embedding model id |
| `LLM_MODEL_LITE` / `LLM_MODEL_PRO` | — | cheap / strong chat models |
| `MEMOS_MODEL` | `deepseek-flash` | model used by the butler jobs |
| `MEMOS_POLISH_DAILY_CAP` | `300` | hard daily ceiling for polish (cost guard) |
| `MEMOS_STEWARD` | `1` | set `0` to stop all butler jobs |
| `MEMOS_DEDUPE_SIM` / `MEMOS_DEDUPE_RULE_SIM` | `0.6` / `0.8` | dedupe thresholds |

**Cost shape**: structure extraction is 0 tokens; daily maintenance is one cheap model at low temperature.
Polish is capped per day, dedupe runs weekly, and both skip work that is already marked done.

**Failure handling**: a bad key trips a circuit breaker after 3 consecutive API failures (exit code 2);
malformed model output is retried by halving the batch and only stops after 10 consecutive failures —
because one weird JSON response should not halt a backfill.

---

## Measured

Reproducible demo measurements (synthetic corpus; no private data needed):

| Metric | Value |
|---|---|
| Demo set | **40 catalog cards · 16 eval questions** — snapshot: 2026-12-20 |
| Recall@10 — demo card set | **94%** (12 positive + 4 negative; `make demo && make eval-semantic`) |
| Recall@10 — real non-card corpus | **38% → 74%** with semantic channel on (first-party measurement; harness in repo, labelled private corpus not published) |
| Recall latency | 100–400 ms warm (four channels, fused) |
| Card format | Archive number + entities + evidence line + `sid` pointer; zero-LLM rule extraction |

> **Scope of "Catalog cards"**: only cards carrying a `K·…` archive number (result cards).
> `tome_cards` also holds report / Q&A / import cards — comparing raw table rows against this number is
> an apples-to-oranges mistake, not a discrepancy. Verification SQL is in [docs/VERIFICATION.md](docs/VERIFICATION.md).

The eval *harness* ships (`scripts/eval_recall.py`, `evals/`), so the demo numbers above are reproducible
with `make demo && make eval-semantic`. Real-corpus labels are first-party only (they point at private
memories), which is why the demo corpus is the public, reproducible baseline.

---

## Negative results (kept on purpose)

We publish the regressions, not just the wins:

| What we tried | Result |
|---|---|
| Whole-abstract embeddings (538 chars) | **worse** than a 28-char index — 20 points of recall@10 lost |
| Merging channel results by archive number | **broke recall** (70%): the semantic channel returns no archive number, so one card became two entries and scores stopped adding up |
| Dedupe that deletes | **rejected**: a mechanical rule misjudged two different cards from one turn — so dedupe only marks and down-weights now |
| Attribute a recall drop to "more data" | **wrong**; it was the merge key. Attribution needs code evidence, not a plausible story |

---

## vs. RAG

| | Typical RAG | Mnemosyne OS |
|---|---|---|
| Unit of memory | a chunk of text | **a card** with archive no, entities, evidence |
| Retrieval | one vector search | **four channels fused**, channel shown per hit |
| Verification | none | `trace` back to the original message |
| Duplicates | pile up | **marked and down-weighted**, never deleted |
| Maintenance | manual | **butler runs on the server** |
| Time awareness | none | time channel + tiered retention |
| Cost to structure | LLM per chunk | **rules: 0 tokens**; the model only improves wording |
| Human-facing record | none | **a daily diary written from real cards** |

---

## Documentation

| | |
|---|---|
| [INSTALL.md](INSTALL.md) | Installation (Linux / macOS / WSL2), model backends, FAQ |
| [AGENTS.md](AGENTS.md) | Manual for AI agents: API surface, env vars, Hermes/MCP |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · **[English edition](docs/en/)** | Internals: layers, fusion, storage |
| [docs/CARD-SPEC.md](docs/CARD-SPEC.md) | **Card Spec v1**: 7-line structure, archive numbers, evidence ranks, embedding rules |
| [docs/VERIFICATION.md](docs/VERIFICATION.md) | **Verify it yourself**: `make demo && make eval` · four measured groups (demo 94% / real corpus 38%→74%) and the two traps |
| [evals/](evals/) | 40 demo cards + 16 questions (12 positive + 4 negatives) + raw outputs (reproducible) |
| [integrations/card-builder/](integrations/card-builder/) | Reference implementation: dialogue → card (stdlib only) · [`evals/`](evals/) recall cases |
| [docs/API.md](docs/API.md) · [docs/ENV.md](docs/ENV.md) | REST reference · every environment variable |
| [docs/en/STAGING.md](docs/en/STAGING.md) | Pre-release environment: why it's mandatory, isolation proof, deploy flow |
| [docs/WHITEPAPER.md](docs/WHITEPAPER.md) · [docs/palace-architecture.md](docs/palace-architecture.md) | Design philosophy |
| [docs/design/](docs/design/) · [docs/adr/](docs/adr/) | Design docs · architecture decision records |
| [ROADMAP.md](ROADMAP.md) · [CHANGELOG.md](CHANGELOG.md) | Where it is going · what changed |

## License

[MITNC-1.0](LICENSE) — MIT, with one carve-out: **no Claude, no Anthropic**. Everyone else may use, modify and ship this work exactly as before. Anthropic PBC, its affiliates, and its crawlers / models / training pipelines (Claude, Claude Code, ClaudeBot, …) are granted no rights of any kind, and text and data mining is expressly reserved (EU DSM Art. 4(3)).

The tool is not banned: an individual developer may still use any AI assistant they choose on this work — only Anthropic the company is excluded. Releases up to and including v9.1.4 were published under plain MIT and remain MIT for those releases.

## Version History

| Version | Date | Highlights |
|---|---|---|
| [v9.1.4](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases/tag/v9.1.4) | 2026-12-20 | Public product cleanup, docs audit + install smoke gates, faster recall |
| [v9.1.3](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases/tag/v9.1.3) | 2026-11-08 | Docs alignment: where S runs, reproducible eval numbers, graph layer frozen |
| [v9.1.2](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases/tag/v9.1.2) | 2026-11-08 | Recall scoring fixes: real non-card corpus 62% → 74% |
| [v9.1.1](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases/tag/v9.1.1) | 2026-11-08 | Milestone: measurable · answerable · pre-releasable |
| [v9.0.28](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases/tag/v9.0.28) | 2026-11-07 | Numeric conflict detector (samples first, rules later) |

Older releases → [GitHub Releases](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases)

[Full changelog →](CHANGELOG.md)

---

---

<p align="center">
  <i>"Memory isn't for storing. It's for living."</i><br><br>
  🐾 <b>G-CAT</b> & <b>Hermes Agent</b> · MITNC-1.0 · 2026
</p>
