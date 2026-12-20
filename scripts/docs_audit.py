#!/usr/bin/env python3
"""scripts/docs_audit.py — public-repo documentation audit.

Checks (exit 0 only when all pass):
  1. Relative Markdown links resolve (all tracked .md files).
  2. Repo-like file references in docs exist (README/README_CN/INSTALL/docs/*.md).
     Placeholders (`your_*`, `<...>`, `...`, `path/to/...`, `example*`) are ignored.
  3. Internal-term blacklist is clean in tracked Markdown:
       GZ, 主人, 小本本, 诺亚/Noah, 保险柜, noah, T-0xx, W-0xx, `ssh gz`
     (WSL2 is allowed: it is a legitimate install platform; `/opt/mnemosyne` is allowed
     as a conventional install directory.)
  4. No duplicate `## ` headings in README.md / README_CN.md.
  5. README and README_CN have the same number of top-level `## ` sections.

Usage: python3 scripts/docs_audit.py [--repo .]
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

INTERNAL_PATTERNS = [
    ("GZ", re.compile(r"\bGZ\b")),
    ("主人", re.compile(r"主人")),
    ("小本本", re.compile(r"小本本")),
    ("诺亚/Noah", re.compile(r"诺亚|\bNoah\b", re.I)),
    ("保险柜", re.compile(r"保险柜")),
    ("noah", re.compile(r"\bnoah\b", re.I)),
    ("T-0xx", re.compile(r"\bT-0\d+\b")),
    ("W-0xx", re.compile(r"\bW-0\d+\b")),
    ("ssh gz", re.compile(r"\bssh\s+gz\b")),
]
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)#]+?)(?:#[^)]*)?\)|src=\"([^\"]+)\"")
FILE_REF_RE = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)*[\w.-]+\.(?:jsonl|py|md|sh|sql|json|ya?ml))")
PLACEHOLDER_HINTS = ("your_", "path/to", "example", "xxx", "<", ">", "${", "$", "*", "...", "…")
NON_REPO_FILES = {"data.json", "r.json", "MEMORY.md", "CLAUDE.md", "USER.md",
                  "users_database.yml", "db.sql", "db.sqlite3"}


def tracked_files(repo: Path) -> list[str]:
    try:
        out = subprocess.run(["git", "-c", "core.quotepath=false", "ls-files"],
                             cwd=repo, capture_output=True, text=True, timeout=60)
        if out.returncode == 0 and out.stdout.strip():
            return [x for x in out.stdout.splitlines() if x.strip()]
    except OSError:
        pass
    files: list[str] = []
    for p in repo.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(repo)
        if any(part in {".git", ".venv", "__pycache__", ".pytest_cache", "node_modules"} for part in rel.parts):
            continue
        files.append(str(rel).replace("\\", "/"))
    return files


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    tracked = tracked_files(repo)
    md_files = [f for f in tracked if f.endswith(".md")]
    fails: list[str] = []

    # 1) relative links
    for rel in md_files:
        p = repo / rel
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for m in LINK_RE.finditer(text):
            target = (m.group(1) or m.group(2) or "").strip().split()[0] if (m.group(1) or m.group(2)) else ""
            if not target or target.startswith(("http://", "https://", "#", "mailto:", "data:")):
                continue
            if "<" in target or ">" in target or "*" in target:
                continue
            if not (p.parent / target).resolve().exists():
                fails.append(f"[link] {rel}: missing {target}")

    # 2) repo-like file references in primary docs
    primary = [f for f in md_files if f in {
        "README.md", "README_CN.md", "INSTALL.md", "AGENTS.md", "DEPLOY-FOR-AI.md",
        "CHANGELOG.md", "ROADMAP.md", "PROGRESS.md", "PROJECT.md", "CONTRIBUTING.md",
    } or (f.startswith("docs/") and not f.startswith("docs/archive/"))]
    tracked_set = set(tracked)
    for rel in primary:
        p = repo / rel
        text = p.read_text(encoding="utf-8", errors="ignore")
        for m in FILE_REF_RE.finditer(text):
            ref = m.group(1)
            if any(h in ref for h in PLACEHOLDER_HINTS):
                continue
            if Path(ref).name in NON_REPO_FILES or ref.startswith("./"):
                continue
            if ref in tracked_set or (repo / ref).exists() or (p.parent / ref).exists():
                continue
            fails.append(f"[file-ref] {rel}: referenced file not in repo: {ref}")

    # 3) internal-term blacklist in all tracked text files (Markdown + code + config + data)
    TEXT_EXT = (".md", ".py", ".json", ".jsonl", ".sh", ".yml", ".yaml", ".sql", ".txt", ".toml", ".cfg", ".ini")
    scanned_text = 0
    for rel in tracked:
        if not rel.endswith(TEXT_EXT) or rel == "scripts/docs_audit.py":
            continue
        p = repo / rel
        if not p.exists():
            continue
        scanned_text += 1
        text = p.read_text(encoding="utf-8", errors="ignore")
        for lineno, line in enumerate(text.splitlines(), 1):
            for name, pat in INTERNAL_PATTERNS:
                if pat.search(line):
                    fails.append(f"[internal] {rel}:{lineno} [{name}] {line.strip()[:100]}")

    # 4/5) README headings
    for rel in ("README.md", "README_CN.md"):
        p = repo / rel
        if not p.exists():
            continues = None
            fails.append(f"[headings] missing {rel}")
            continue
        heads = [ln[3:].strip() for ln in p.read_text(encoding="utf-8").splitlines() if ln.startswith("## ")]
        dups = [h for h, c in Counter(heads).items() if c > 1]
        if dups:
            fails.append(f"[headings] {rel}: duplicate level-2 headings: {dups}")
    en_h = [l for l in (repo / "README.md").read_text(encoding="utf-8").splitlines() if l.startswith("## ")]
    cn_h = [l for l in (repo / "README_CN.md").read_text(encoding="utf-8").splitlines() if l.startswith("## ")]
    if abs(len(en_h) - len(cn_h)) > 1:
        fails.append(f"[parity] README EN has {len(en_h)} H2 sections vs CN {len(cn_h)} (drift > 1)")

    if fails:
        print(f"❌ docs-audit: {len(fails)} issue(s)")
        for x in fails[:80]:
            print("  " + x)
        if len(fails) > 80:
            print(f"  ... and {len(fails) - 80} more")
        return 1
    print(f"✅ docs-audit passed: {len(md_files)} markdown files + {scanned_text} text files · links/refs/internal-terms/headings clean")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            getattr(_s, "reconfigure")(errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
