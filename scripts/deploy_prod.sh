#!/usr/bin/env bash
# deploy_prod.sh —— 生产部署（唯一入口，2026-11-08 建）
#
# 为什么必须有这个脚本：
#   以前生产部署是「手动 scp + sudo install」，结果 2026-11-08 自检发现——
#   覆盖了 5 个文件却**没留回滚点**（生产 git 还停在旧快照，也没有单独备份）。
#   手动部署的问题不是慢，是**每一次都可能漏一步，而你事后无法证明没漏**。
#
# 铁律（脚本强制，不靠记性）：
#   1. 工作区干净（部署必须对应一个可追溯的 commit）
#   2. **该 commit 必须已经在 staging 验过**（比对 /opt/mnemosyne-staging/DEPLOYED_SHA）
#   3. 部署前先备份被覆盖的文件 + 打生产 git 快照
#   4. 部署后：健康检查 → 生产冒烟 → prod-diff 必须 0 漂移
#   任何一步失败 → 非 0 退出，并打印回滚命令
#
# 用法：
#   bash scripts/deploy_prod.sh              # 完整流程
#   bash scripts/deploy_prod.sh --dry-run    # 只读核对：清单/漂移，不动生产
#   bash scripts/deploy_prod.sh --skip-staging-check   # 紧急情况（会明确警告并记录）
set -euo pipefail

REPO="${REPO:-$HOME/mnemosyne-dev}"
HOST="${HOST:-gz}"
PROD_DIR="${PROD_DIR:-/opt/mnemosyne}"
STAGING_SHA_FILE="${STAGING_SHA_FILE:-/opt/mnemosyne-staging/DEPLOYED_SHA}"
SKIP_STAGING=0
DRY_RUN=0
case "${1:-}" in
  --dry-run) DRY_RUN=1 ;;
  --skip-staging-check) SKIP_STAGING=1 ;;
esac
# 🔴 2026-11-08（DSH 审计 D-8）：光有 `--skip-staging-check` 一个参数太容易顺手跳过预发布
#   （习惯性跳过 = 预发布环节消失）。改成必须同时设环境变量，两道门。
if [[ "$SKIP_STAGING" -eq 1 && "${I_KNOW_SKIP_STAGING:-}" != "yes" ]]; then
  echo "❌ --skip-staging-check 必须同时设置 I_KNOW_SKIP_STAGING=yes"
  echo "   用法：I_KNOW_SKIP_STAGING=yes bash scripts/deploy_prod.sh --skip-staging-check"
  exit 1
fi

cd "$REPO"
TS="$(date +%Y%m%d-%H%M%S)"

echo "── 1/6 前置检查 ──"
if [[ -n "$(git status --porcelain)" ]]; then
  echo "❌ 工作区不干净：生产部署必须对应一个提交"
  git status --short | head -5
  exit 1
fi
HEAD_SHA="$(git rev-parse --short HEAD)"
echo "   版本: $HEAD_SHA（$(git log -1 --format=%s)）"

STAGING_SHA="$(ssh "$HOST" "cat $STAGING_SHA_FILE 2>/dev/null || echo NONE" | tr -d '[:space:]')"
echo "   预发布验过的版本: $STAGING_SHA"
if [[ $SKIP_STAGING -eq 0 && $DRY_RUN -eq 0 && "$STAGING_SHA" != "$HEAD_SHA" ]]; then
  echo "❌ 这个提交没在预发布验过（staging=$STAGING_SHA，当前=$HEAD_SHA）"
  echo "   先跑：bash scripts/deploy_staging.sh"
  exit 1
fi
[[ $SKIP_STAGING -eq 1 ]] && echo "   ⚠️ 已跳过 staging 校验（手动指定，需自负风险）"

if [[ $DRY_RUN -eq 1 ]]; then
  echo "── DRY RUN：只读核对（不动生产）──"
  set +e
  python3 scripts/prod_diff.py | tail -12
  DIFF_RC=${PIPESTATUS[0]}
  set -e
  echo "   HEAD: $(git rev-parse --short HEAD) ｜ 工作区干净 ｜ staging=$STAGING_SHA ｜ prod_diff_rc=$DIFF_RC"
  echo "   判据：prod_diff_rc=0 才可部署；非 0 先按 manifest 处置（回流或登记）"
  exit 0
fi

echo "── 2/6 备份当前生产文件 + 打快照 ──"
ssh "$HOST" "set -e
  cd $PROD_DIR
  sudo mkdir -p .backup-$TS
  sudo chown -R ubuntu:ubuntu .backup-$TS   # 目录归 ubuntu，否则后面写子目录会 permission denied（实测踩过）
  # 🔴 排除 .backup-*：这些备份目录本身在生产 git 里，不过滤会把「备份的备份」再复制一遍
  #   （2026-11-08 实测：400 个文件里大量嵌套旧备份，真正的回滚点被稀释）
  # 🔴 2026-11-08 修（DSH 审计 P1-8，已核实）：原来这里是「| head -400」，
  #   超过 400 个文件就**静默截断**——回滚点不完整而脚本还报成功。现改为全量并报数量。
  N=\$(git ls-files | grep -v '^\.backup-' | wc -l)
  echo \"   回滚点覆盖 \$N 个文件\"
  for f in \$(git ls-files | grep -v '^\.backup-'); do
    if [ -f \"\$f\" ]; then mkdir -p .backup-$TS/\$(dirname \$f); cp -p \"\$f\" .backup-$TS/\$f 2>/dev/null || true; fi
  done
  # 提交者身份走中性地址：这里写真实邮箱会把内部域名带进公开仓库（CI 隐私门禁会红）
  git add -A && git -c user.name=deploy -c user.email=deploy@localhost \
      commit -q -m 'snapshot(prod): 部署前 $HEAD_SHA / $TS' || echo '   （无需新快照）'
  echo \"   备份: .backup-$TS\""

echo "── 3/6 上传并覆盖代码（只发部署清单里的文件）──"
# 🔴 2026-11-08 实测：全量 tar 铺开会把开发脚本（release.py/privacy_scan.py 等 8 个）
#   也铺到生产上 —— 生产该只放运行需要的文件，不该是仓库镜像。
#   修法：按 deploy/prod-manifest.json 的 deploy 清单打包（git archive 支持 pathspec）。
mapfile -t DEPLOY_FILES < <(python3 - <<'PY'
import sys
sys.stdout.reconfigure(newline="\n")   # Windows 默认 \r\n 会污染 pathspec
import fnmatch, json, subprocess
m = json.load(open("deploy/prod-manifest.json"))
tracked = subprocess.run(["git", "ls-files"], capture_output=True, text=True).stdout.split()
picks = [f for f in tracked
         if any(fnmatch.fnmatch(f, pat) for pat in m["deploy"])]
print("\n".join(sorted(picks)))
PY
)
for i in "${!DEPLOY_FILES[@]}"; do DEPLOY_FILES[$i]=${DEPLOY_FILES[$i]%$'\r'}; done
echo "   待打包 ${#DEPLOY_FILES[@]} 个文件（清单 $(python3 -c 'import json;print(len(json.load(open("deploy/prod-manifest.json"))["deploy"]))') 条）"
# 直接管道到远端：不落本地 /tmp —— Windows 的原生 git 会把 `/tmp/x` 写成 `C:\tmp\x`（实测）
git archive --format=tar.gz HEAD -- "${DEPLOY_FILES[@]}" | ssh "$HOST" "cat > /tmp/mne-prod.tar.gz"
ssh "$HOST" "set -e
  sudo tar -xzf /tmp/mne-prod.tar.gz -C $PROD_DIR
  sudo chown -R ubuntu:ubuntu $PROD_DIR
  cd $PROD_DIR && ./venv/bin/python3 -m py_compile main.py palace.py
  echo '   语法 OK'"

echo "── 4/6 重启并等就绪 ──"
ssh "$HOST" "set -e
  sudo systemctl restart mnemosyne
  for i in \$(seq 1 20); do
    if curl -sf -m 3 http://127.0.0.1:8010/api/v1/capabilities >/dev/null; then echo '   生产: active'; exit 0; fi
    sleep 1
  done
  echo '❌ 生产未起来 —— 立即回滚：cd $PROD_DIR && sudo cp -a .backup-$TS/. . && sudo systemctl restart mnemosyne'
  exit 1"

echo "── 5/6 生产冒烟（库=mnemosyne，GZ 本机执行，不依赖隧道）──"
ssh "$HOST" "cd $PROD_DIR && MEMOS_DB_LOCAL=1 MEMOS_DB=mnemosyne ./venv/bin/python3 scripts/prod_smoke.py http://127.0.0.1:8010"

echo "── 6/6 部署指纹核对 ──"
python3 scripts/prod_diff.py | tail -1
# 部署后再打一次快照：让生产树回到干净，并让「跑的是哪个 commit」有仓库内锚点
ssh "$HOST" "cd $PROD_DIR && git add -A && git -c user.name=deploy -c user.email=deploy@localhost \
    commit -q -m 'snapshot(prod): 部署后 $HEAD_SHA / $TS' 2>/dev/null || echo '   （部署后无新变化）'"

cat <<EOF

✅ 生产部署完成：$HEAD_SHA
   备份: $PROD_DIR/.backup-$TS
   回滚: ssh $HOST "cd $PROD_DIR && sudo cp -a .backup-$TS/. . && sudo systemctl restart mnemosyne"
   ⚠️ 归档/发布（tag + Release）**不在这里做**：等阶段目标全绿 + 主人确认。
EOF
