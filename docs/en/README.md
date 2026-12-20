# Docs — English edition

> These are English editions of selected Chinese docs in `docs/`. The Chinese files are the source of
> truth; if they disagree, the Chinese one wins. New content lands in Chinese first, English follows.

| Document | What it covers | Status |
|---|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Module layout, four retrieval channels, merged scoring weights, ask-when-unsure loop | current |
| [API.md](API.md) | Endpoint quick reference + v9.1.3 error contract | current |
| [STAGING.md](STAGING.md) | Pre-release environment: why, isolation, flow, pass criteria | current |

## Translation status

| Chinese doc | English edition |
|---|---|
| `docs/README.md` (index) | this file |
| `docs/ARCHITECTURE.md` | [ARCHITECTURE.md](ARCHITECTURE.md) |
| `docs/API.md` | [API.md](API.md) |
| `docs/STAGING.md` | [STAGING.md](STAGING.md) |
| `docs/INSTALL` / `README_CN.md` | project root `INSTALL.md` / `README.md` |
| `docs/ENV.md`, `docs/INTEGRATION.md`, `docs/AGENT-USAGE.md`, `docs/CARD-SPEC.md`, `docs/VERIFICATION.md`, `docs/WHITEPAPER.md`, `docs/PALACE-ARCHITECTURE` | not translated yet (Chinese only) |

Chinese index: [../README.md](../README.md).

## Fastest path to a running instance

```bash
git clone https://github.com/gymaira1990-jpg/Mnemosyne-OS.git && cd Mnemosyne-OS
# 1. PostgreSQL 16 + pgvector, then create a database
psql -d mnemosyne -f docs/schema.sql
# 2. Python deps
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# 3. Keys (see docs/ENV.md)
cp .env.template .env && $EDITOR .env
# 4. Run
.venv/bin/python3 main.py     # → http://127.0.0.1:8010
curl -s localhost:8010/api/v1/capabilities
```

If you plan to keep it running, run a staging instance on a different port and database first, prove
isolation with a probe row, smoke-test it, and only then point production at it.
