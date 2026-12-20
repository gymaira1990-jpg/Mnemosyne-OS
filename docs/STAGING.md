# Staging environment (general guide)

A staging instance is a second, isolated copy of the service used to validate a build **before** it touches
production. Every project should have one: testing only on a laptop or only on production is not a gate.

## Why it matters

Local tests can pass while production still breaks on differences that exist only in a real environment:

| Difference | Typical failure |
|---|---|
| Real database and real data | A migration or table is missing; tests silently skip |
| Real dependencies and versions | A schema dump fails to import on the target PostgreSQL version |
| Real credentials and configuration | A missing key disables one recall channel without failing startup |
| Real process model | Wrong port, wrong host, multi-worker contention |

Staging makes these fail **before** users see them.

## Recommended layout

| Dimension | Production | Staging |
|---|---|---|
| Directory | `/opt/mnemosyne` | `/opt/mnemosyne-staging` |
| Port | `127.0.0.1:8010` | `127.0.0.1:8020` |
| Database | `mnemosyne` | `mnemosyne_staging` (clone of production) |
| Service | `mnemosyne` | `mnemosyne-staging` |
| Exposure | private / tunnel only | never public |
| Virtualenv | independent | independent (do not share dependencies) |
| Secrets | production keys | same key set with `PGDATABASE` / `MNEMOSYNE_PORT` overrides |

## Process

1. Develop locally; run `make test` / `make lint`.
2. Deploy the exact commit to staging (not a working tree) and run the smoke test:
   ```bash
   MEMOS_DB_LOCAL=1 MEMOS_DB=mnemosyne_staging python3 scripts/prod_smoke.py http://127.0.0.1:8020
   ```
3. Verify the staging database is isolated from production (a test write must appear in staging only).
4. Confirm the service reports the expected version via `GET /api/v1/capabilities`.
5. Deploy to production only after staging passes; repeat the smoke test against production.

## Criteria for "staging passed"

| # | Criterion | Command |
|---|---|---|
| 1 | Full test suite has 0 failures (DB tests must not silently skip) | `make test` |
| 2 | Smoke test 6/6 against the staging database | `scripts/prod_smoke.py` |
| 3 | Isolation: writes to staging do not appear in production | SQL check on both databases |
| 4 | Service version matches the deployed commit | `GET /api/v1/capabilities` |

## Known limits

- Staging data is a snapshot; later production changes are not present until re-cloned.
- On a single host, staging shares CPU/RAM/disk with production; do not use it for load tests.
- Staging and production share external model keys, so smoke runs cost a small amount of API usage.
- Keep the final promotion to production a human decision; do not auto-deploy.
