#!/usr/bin/env bash
# Clean-room install smoke test (works offline; uses a deterministic embedding stub).
# Prerequisites:
#   - Python 3.11+ with requirements.txt installed
#   - an EMPTY PostgreSQL database PGDATABASE reachable via libpq env vars
#     (PGHOST / PGPORT / PGUSER / PGPASSWORD / PGDATABASE)
#
# What it does:
#   1. imports docs/schema.sql and checks the expected table count
#   2. starts the offline embedding stub + the API server on 127.0.0.1:$MNEMOSYNE_PORT
#   3. seeds the 40 demo cards into user_id=demo
#   4. calls /api/v1/echo and /api/v1/memory-os/recall and checks candidates are returned
#
# Usage:
#   PGHOST=127.0.0.1 PGUSER=postgres PGPASSWORD=<your-password> PGDATABASE=mnemosyne_smoke \
#     bash scripts/smoke_install.sh
set -euo pipefail
cd "$(dirname "$0")/.." || exit 1

PY=${PY:-python3}
PORT=${MNEMOSYNE_PORT:-8030}
MOCK_PORT=${MOCK_EMBED_PORT:-19999}
: "${PGDATABASE:?set PGDATABASE to an empty database name}"

export MODEL_BACKEND=openai
export OPENAI_API_KEY=mock
export OPENAI_BASE_URL="http://127.0.0.1:${MOCK_PORT}/v1"
export EMBED_MODEL=mock-embed
export EMBED_DIM=1024
export EMBED_DISK_CACHE=0
export MNEMOSYNE_HOST=127.0.0.1
export MNEMOSYNE_PORT="$PORT"

log() { printf '\n── %s\n' "$*"; }

log "1/4 import schema into ${PGDATABASE}"
psql -v ON_ERROR_STOP=1 -q -f docs/schema.sql
TABLES=$(psql -tAc "select count(*) from information_schema.tables where table_schema='public' and table_type='BASE TABLE'" | tr -d '[:space:]')
echo "    tables=${TABLES}"
if [ "${TABLES:-0}" -lt 24 ]; then
  echo "❌ expected >=24 tables, got ${TABLES:-0}" >&2
  exit 1
fi

log "2/4 start embedding stub + API"
"$PY" scripts/dev_mock_embedding.py --port "$MOCK_PORT" >/tmp/mne_smoke_mock.log 2>&1 &
MOCK_PID=$!
"$PY" main.py >/tmp/mne_smoke_api.log 2>&1 &
API_PID=$!
cleanup() {
  kill "$API_PID" "$MOCK_PID" 2>/dev/null || true
  wait "$API_PID" "$MOCK_PID" 2>/dev/null || true
}
trap cleanup EXIT

READY=0
for _ in $(seq 1 60); do
  if curl -sf "http://127.0.0.1:${PORT}/api/v1/echo" >/dev/null 2>&1; then READY=1; break; fi
  sleep 0.5
done
if [ "$READY" != "1" ]; then
  echo "❌ API did not become ready on port ${PORT}" >&2
  tail -40 /tmp/mne_smoke_api.log >&2 || true
  exit 1
fi

log "3/4 seed demo cards (offline embeddings)"
"$PY" scripts/seed_demo.py --cards evals/demo_cards.jsonl --user demo

log "4/4 query API"
"$PY" - "$PORT" <<'PYEOF'
import json, sys, urllib.request
port = sys.argv[1]
base = f"http://127.0.0.1:{port}"

def post(path, body):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(base + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, json.loads(r.read())

st, cap = post("/api/v1/memory-os/recall", {"query": "nginx TLS 443", "limit": 5, "user_id": "demo", "semantic": False})
assert st == 200 and isinstance(cap.get("candidates"), list), (st, str(cap)[:200])
print("    recall status=200 candidates=", len(cap["candidates"]))
st, d = post("/api/v1/memories/search",
             {"query": "nginx TLS", "limit": 3, "user_id": "demo", "top_k": 3})
assert st == 200, (st, str(d)[:200])
print("    search status=200")
PYEOF

echo ""
echo "SMOKE_INSTALL_OK"
