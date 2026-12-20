import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_docs_audit_passes():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "docs_audit.py"), "--repo", str(ROOT)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, (r.stdout or "") + (r.stderr or "")
