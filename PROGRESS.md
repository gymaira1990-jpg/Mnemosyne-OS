# Project status

## 当前版本: 9.1.4 — 里程碑：可度量 · 可求证 · 可预发布

This file records the **reproducible** status of the repository. Historical notes live in
[CHANGELOG.md](CHANGELOG.md); roadmap items live in [ROADMAP.md](ROADMAP.md).

## Verified by anyone (no private data required)

| Surface | What to expect | How to reproduce |
|---|---|---|
| Unit tests | Full pytest suite passes (DB-backed tests require PostgreSQL + pgvector) | `pytest tests/ -q` |
| Demo corpus | 40 catalog cards + 16 eval questions | `make demo` then `make eval-semantic` |
| Recall quality | Demo card set: 94% recall@10; real non-card corpus: 38% → 74% with S enabled | see [docs/VERIFICATION.md](docs/VERIFICATION.md) |
| Schema | 24 tables + pgvector extension | `psql -d mnemosyne -f docs/schema.sql` |
| Health | `/api/v1/echo` returns `{"status":"ok", ...}` | `curl http://127.0.0.1:8010/api/v1/echo` |
| Install self-check | Python / deps / `.env` / PG / pgvector / schema / keys / port | `python3 scripts/doctor.py` |

## Quality gates in this repository

- CI (`.github/workflows/test.yml`): lint + pytest on Python 3.11 / 3.12 with a real PostgreSQL + pgvector service.
- Privacy gate (`.github/workflows/privacy.yml`): no credentials, private IPs, personal paths or private domains in tracked files.
- Version consistency: `python3 scripts/release_checks.py version-consistency`.
- Release policy: see [docs/RELEASE-PLAN.md](docs/RELEASE-PLAN.md) and [CHANGELOG.md](CHANGELOG.md).

## Known limits

- Single-tenant deployment (`user_id=default`); auth / multi-tenant are roadmap items.
- The diary generation job is a scheduled script that is **not** shipped in this repository; the data contract is documented in [docs/DIARY-PIPELINE.md](docs/DIARY-PIPELINE.md).
- Embedding quality depends on the configured model; changing `EMBED_MODEL` requires re-indexing.

> Environment-specific deployment configuration lives outside the public repository. Public releases are built from a verified product tree.
