#!/usr/bin/env python3
"""scripts/deploy_doctor.py — 部署前体检（Windows 控制面）

检查「现在能不能安全地往 staging / 生产推」：
  1. 仓库干净（部署必须对应一个提交）
  2. .venv 的 Python 是 3.12（与 CI/生产一致）
  3. deploy/prod-manifest.json 可解析、deploy 非空、known_diff 有 why+until
  4. GZ 可达（ssh + 生产端点 + staging 目录）
  5. 生产与 staging 的当前状态（只读）
  6. 可选：HEAD 已推送到 origin/main（--require-pushed）
  7. 可选：HEAD 的 CI 已绿（--require-ci）

用法：
  python3 scripts/deploy_doctor.py                 # staging 前体检
  python3 scripts/deploy_doctor.py --require-pushed --require-ci   # 生产前体检
退出码：0 全过；1 有致命项失败
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_SLUG = "gymaira1990-jpg/Mnemosyne-OS"
PROXY = "http://127.0.0.1:7897"
PROXY_KEYS = ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY",
              "all_proxy", "ALL_PROXY")

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(("✅ " if ok else "❌ ") + name + (f" ｜ {detail}" if detail else ""))


def run(cmd: list[str], timeout: int = 20, env: dict | None = None) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, env=env)
        out = ((p.stdout or b"") + (b"\n" + p.stderr if p.stderr else b"")).decode("utf-8", "replace")
        return p.returncode, out.replace("\x00", "").strip()
    except FileNotFoundError:
        return 127, f"命令不存在: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, f"超时({timeout}s)"
    except Exception as exc:  # noqa: BLE001
        return 1, f"{type(exc).__name__}: {exc}"


def no_proxy_env() -> dict:
    env = dict(os.environ)
    for k in PROXY_KEYS:
        env.pop(k, None)
    return env


def proxy_env() -> dict:
    env = no_proxy_env()
    env["http_proxy"] = PROXY
    env["https_proxy"] = PROXY
    return env


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--require-pushed", action="store_true", help="HEAD 必须已在 origin/main")
    ap.add_argument("--require-ci", action="store_true", help="HEAD 的 CI 必须成功")
    args = ap.parse_args()

    # 1. 仓库干净
    rc, out = run(["git", "-C", str(ROOT), "status", "--porcelain"])
    check("工作区干净", rc == 0 and not out, out.splitlines()[0] if out else "")

    # 2. Python 3.12
    venv_py = ROOT / ".venv" / "Scripts" / "python.exe"
    if not venv_py.exists():
        check("venv 存在", False, str(venv_py))
    else:
        rc, out = run([str(venv_py), "-c", "import sys;print(f'{sys.version_info.major}.{sys.version_info.minor}')"])
        check("venv Python = 3.12", rc == 0 and out.strip() == "3.12", out.strip())

    # 3. 清单
    manifest = ROOT / "deploy" / "prod-manifest.json"
    try:
        m = json.loads(manifest.read_text(encoding="utf-8"))
        ok = bool(m.get("deploy"))
        bad = [k for k in ("prod_only", "known_diff")
               for it in m.get(k, []) if not it.get("why")]
        bad += [it for it in m.get("known_diff", []) if not it.get("until")]
        check("部署清单有效", ok and not bad, f"deploy={len(m.get('deploy', []))} 条" if not bad else f"问题条目 {len(bad)}")
    except Exception as exc:  # noqa: BLE001
        check("部署清单有效", False, str(exc))

    # 4. GZ
    rc, out = run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "gz",
                   "curl -s --noproxy '*' -m 5 http://127.0.0.1:8010/api/v1/echo"], timeout=30,
                  env=no_proxy_env())
    check("GZ 生产端点可达", rc == 0 and '"status":"ok"' in out, out[:120])

    rc, out = run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "gz",
                   "test -d /opt/mnemosyne-staging && echo yes"], timeout=20, env=no_proxy_env())
    check("GZ staging 目录存在", rc == 0 and out.strip() == "yes", out[:120])

    rc, out = run(["ssh", "-o", "BatchMode=yes", "gz",
                   "cat /opt/mnemosyne-staging/DEPLOYED_SHA 2>/dev/null || echo NONE"],
                  timeout=20, env=no_proxy_env())
    stage_sha = out.strip() if rc == 0 else "?"
    _, head = run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"])
    print(f"ℹ️  HEAD={head} ｜ staging 验过={stage_sha}")

    # 5. 可选：已推送
    if args.require_pushed:
        rc, out = run(["git", "-C", str(ROOT), "fetch", "origin", "main", "--quiet"],
                      timeout=60, env=proxy_env())
        if rc != 0:
            check("HEAD 已推送", False, f"fetch 失败: {out[:120]}")
        else:
            rc, out = run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", "HEAD", "origin/main"])
            check("HEAD 已推送", rc == 0, "未推送的本地提交" if rc != 0 else "")

    # 6. 可选：CI 绿（gh 的 --commit 只认完整 SHA，短 SHA 会返回空）
    if args.require_ci:
        _, full_sha = run(["git", "-C", str(ROOT), "rev-parse", "HEAD"])
        rc, out = run(["gh", "run", "list", "-R", REPO_SLUG, "--commit", full_sha.strip(),
                       "--limit", "1", "--json", "name,status,conclusion"], timeout=45, env=proxy_env())
        try:
            runs = json.loads(out) if rc == 0 else []
        except json.JSONDecodeError:
            runs = []
        if not runs:
            check("HEAD CI 绿", False, "未找到该 commit 的 CI 运行")
        else:
            r = runs[0]
            check("HEAD CI 绿", r.get("conclusion") == "success",
                  f"{r.get('name')} / {r.get('status')} / {r.get('conclusion')}")

    # 7. 磁盘
    try:
        free = shutil.disk_usage(str(ROOT)).free / 1024**3
        check("磁盘可用 >5G", free > 5, f"{free:.0f}G")
    except OSError as exc:
        check("磁盘可用", False, str(exc))

    fails = [n for n, ok, _ in results if not ok]
    print()
    if fails:
        print(f"❌ 体检失败 {len(fails)} 项：{', '.join(fails)}")
        return 1
    print(f"✅ 体检通过（{len(results)} 项）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
