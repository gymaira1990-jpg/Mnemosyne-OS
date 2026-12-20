# Mnemosyne OS · Roadmap

> v9.1.4 | 2026-12-20 🔧 **公开产品树清理 + 安装/文档门禁**：环境专属运维件剥离、文档体检入 CI、离线干净安装演练（空库 24 表 → API → 40 演示卡 → 召回）、召回关键词打分提速（1.8s → 0.4s）；版本策略见 [docs/RELEASE-PLAN.md](docs/RELEASE-PLAN.md)

## 最近版本

| 版本 | 日期 | 内容 |
|---|---|---|
| [v9.1.4](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases/tag/v9.1.4) | 2026-12-20 | 公开产品树清理、文档门禁、干净安装演练、召回性能修复 |
| [v9.1.3](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases/tag/v9.1.3) | 2026-11-08 | 文档对齐：S 通道位置、评测数字重测、AGE 能力冻结 |
| [v9.1.2](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases/tag/v9.1.2) | 2026-11-08 | 召回打分修复：真实非卡片语料 recall@10 62% → 74% |
| [v9.1.1](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases/tag/v9.1.1) | 2026-11-08 | 里程碑：可度量 · 可求证 · 可预发布 |
| [v9.0.28](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases/tag/v9.0.28) | 2026-11-07 | 冲突检测器（先抓样本，再定规则） |
| [v9.0.20](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases/tag/v9.0.20) | 2026-11-07 | 多 Agent 身份卡（`GET /api/v1/agents`） |
| [v9.0.0](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases/tag/v9.0.0) | 2026-11-03 | 记忆操作系统：著录卡 · 四通道召回 · 服务端管家 |

更早的版本见 [CHANGELOG.md](CHANGELOG.md) 与 GitHub Releases。

## 下一步

- [ ] **评测补盲**：公开 demo 集与可复现真实语料评测；覆盖非卡片记忆
- [ ] **查询向量缓存**：跨进程缓存减少首次召回 embedding 往返
- [ ] **认证 / 多租户**：`scope`（private/shared/project）与租户隔离；目前为单租户
- [ ] **可选的日记作业示例**：在 `integrations/` 提供一个通用版日记生成/导出示例（当前仅文档契约）
- [ ] **容器化 / 一键部署**：在现有 `scripts/bootstrap.sh` 之外补齐容器部署示例
- [ ] **文档持续新鲜**：`scripts/docs_audit.py` 接入 CI；中英翻译状态定期更新

## 原则

1. 规则抽取优先，模型只做润色（结构化 0 LLM token）。
2. 可验证：档号、证据行、`sid` 指针必须可追回原文。
3. 只标记不删除：重复、归档、分层保留都可逆。
4. 诚实交付：负结果与已知边界照登，不粉饰。
5. 发布走门禁：本地测试 → 预发布 → 生产验证 → 维护者确认 → tag / Release。
