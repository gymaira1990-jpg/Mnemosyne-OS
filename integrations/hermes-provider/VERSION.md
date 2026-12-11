# Mnemosyne Memory Provider

版本: 7.9.0 | 状态: Windows 迁移适配 | 日期: 2026-12-11
架构: Hermes ABC MemoryProvider 插件 (v1.1.0 演进)

## 版本历史

| 7.9.0 | 2026-12-11 | 适配 Memory OS 9.1.3：①搜索分类字段改 category_filter ②sync_turn 默认关闭（整场归档负责写） ③内置 MEMORY 镜像默认关闭 ④移除已删除的 TMT 工具（recall/tree/tiered） ⑤系统块改指向 MCP 工具 |

| 7.8.2 | 2026-09-12 | 与仓库同版本发布(本版 provider 代码无变更, 仅版本对齐) |

| 版本 | 日期 | 核心变更 |
|------|------|---------|
| 7.8.0 | 2026-08-18 | 版本号同步 + AGENTS.md 更新 |
| 7.7.0 | 2026-08-11 | 同步 Hermes 运行版本: palace_summon 工具 + v7 全套能力 |
| 1.1.0 | 2026-07-29 | 写过滤(低价值跳过) + 首轮冷启动 + 格式优化 |
| 1.0.0 | 2026-07-06 | 初始: 10工具 + sync_turn + prefetch + 写队列 + 熔断器 |

## 工具矩阵 (11 tools)

| 工具 | 状态 |
|------|:---:|
| mnemosyne_palace_summon | ✅ v7 三通道召唤 |
| mnemosyne_search | ✅ |
| mnemosyne_remember | ✅ |
| mnemosyne_recall | ✅ |
| mnemosyne_dialectic | ✅ |
| mnemosyne_hot_memories | ✅ |
| mnemosyne_tree | ✅ |
| mnemosyne_tiered_read | ✅ |
| mnemosyne_conflicts | ✅ |
| mnemosyne_wiki | ✅ |
| mnemosyne_media | ✅ |

## 依赖

- Mnemosyne OS 服务 v5.5.1+（推荐 v7.x）
- Hermes v0.19.0+
