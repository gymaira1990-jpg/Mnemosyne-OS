#!/usr/bin/env bash
# Minimal local verification for a fresh install:
#   bash scripts/verify.sh            # syntax + health endpoint (BASE_URL, default http://127.0.0.1:8010)
#   bash scripts/verify.sh --local    # syntax only (offline)
set -u

BASE_URL="${BASE_URL:-http://127.0.0.1:8010}"
MODE="${1:-full}"
FAIL=0
PASS=0
ok()  { printf '  OK    %-20s %s\n' "$1" "${2:-}"; PASS=$((PASS+1)); }
bad() { printf '  FAIL  %-20s %s\n' "$1" "${2:-}"; FAIL=$((FAIL+1)); }

echo "== Mnemosyne OS verify ($(date '+%Y-%m-%d %H:%M')) =="

if python3 -c "
import ast, pathlib, sys
bad = []
for p in [pathlib.Path('main.py')] + sorted(pathlib.Path('api').glob('*.py')):
    try:
        ast.parse(p.read_text(encoding='utf-8'))
    except SyntaxError as e:
        bad.append(f'{p}: {e}')
print('\n'.join(bad))
sys.exit(1 if bad else 0)
" >/tmp/_syn.out 2>&1; then
  ok "syntax" "main.py + api/*.py"
else
  bad "syntax" "$(head -2 /tmp/_syn.out)"
fi

[ "$MODE" = "--local" ] && { echo "== pass $PASS / fail $FAIL =="; exit $((FAIL>0)); }

OUT=$(curl -s -m 10 "${BASE_URL}/api/v1/echo" 2>/dev/null || true)
if [ -n "$OUT" ]; then
  ok "service" "${BASE_URL}/api/v1/echo → ${OUT:0:80}"
else
  bad "service" "cannot reach ${BASE_URL}/api/v1/echo"
fi

echo "== pass $PASS / fail $FAIL =="
[ "$FAIL" -eq 0 ]
