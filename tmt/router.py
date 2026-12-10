# 2026-11-19 技术债清算(T-0805)：level 3/4/5 (tmt_daily/weekly/profiles) 表已删、
# 相关端点已移除，只保留 /consolidate/session（写 tmt_sessions，被 /api/v1/dialectic 消费）。
# 备份：/opt/backup/techdebt-20261119/router.py.bak
"""
Mnemosyne TMT Module — 5级时间记忆树 (TiMem 架构)
基于 arXiv 2601.02845

v5.0: 豆包 Seed-2.0 API 替代本地 LLM (core.llm)
"""

import json
import asyncio
import logging
from datetime import datetime, timezone, date, timedelta
from typing import Optional, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

# v6.5 时区修复: 生产服务器为 Asia/Shanghai (+08), 本地日期必须用本地时区构造窗口,
# 否则 daily/weekly 端点把 8/6 本地日期标成 UTC → 窗口偏移 8h → 永远 no_children
LOCAL_TZ = timezone(timedelta(hours=8))

router = APIRouter(prefix="/api/v1/tmt", tags=["tmt"])

# ── 从 main 注入的全局变量 ──
pool = None
embed_fn = None       # get_embedding (由 main.py 注入)

# ── Pydantic Models ──
class ConsolidateRequest(BaseModel):
    user_id: str
    session_id: Optional[str] = None
    interval_start: Optional[datetime] = None
    interval_end: Optional[datetime] = None
    date: Optional[str] = None
    week_start: Optional[str] = None
    year: Optional[int] = None
    month: Optional[int] = None

class RecallRequest(BaseModel):
    user_id: str
    query: str
    complexity_hint: Optional[int] = None
    max_results: int = 20

# ── 层级表映射 ──
LEVEL_TABLES = {
    2: "tmt_sessions", 3: "tmt_daily", 4: "tmt_weekly", 5: "tmt_profiles"
}
LEVEL_CONTENT_COLS = {2: "summary", 3: "summary", 4: "summary", 5: "summary"}
WINDOW_SIZES = {2: 3, 3: 7, 4: 4, 5: 1}

# ── 层级提升指令 I_i ──
CONSOLIDATE_PROMPTS = {
    2: (
        "# Role: 记忆摘要专家\n\n"
        "## Profile\n"
        "- language: 中文/English\n"
        "- description: 专注从对话记录中提取关键事实、决策、实体信息\n"
        "- background: 作为大语言模型对话系统的核心记忆管理组件，负责从用户与AI的持续交互中精准提取和结构化存储记忆信息\n"
        "- personality: 严谨、客观、细致、中立\n"
        "- expertise: 对话分析、关键信息提取、事实核查、实体识别\n\n"
        "## Rules\n"
        "1. 事实为本: 绝对不允许编造、推测或虚构任何信息\n"
        "2. 精确性: 每个字段必须直接源于对话记录或历史摘要\n"
        "3. 简洁性: summary 一句话, key_facts/decisions/entities 每条精炼\n"
        "4. 去重处理: 当前对话与历史摘要重复的不需再列\n"
        "5. 重要性评分: 0.0=无关/重复, 0.5=日常对话, 1.0=重大决定\n"
        "6. 输出格式: 严格 JSON, 不含额外文字或代码块标记\n\n"
        "## Workflow\n"
        "1. 解析输入 {children} 中的消息序列\n"
        "2. 参考历史 {history} 避免重复\n"
        "3. 提取确凿事实、决定、实体\n"
        "4. 生成结构化 JSON\n\n"
        "输出 JSON:\n"
        "{{\n"
        "  \"summary\": \"一句话概括会话主题\",\n"
        "  \"key_facts\": [\"具体事实1\", \"事实2\"],\n"
        "  \"decisions\": [\"决定1\", \"决定2\"],\n"
        "  \"entities\": [\"提到的实体/人名/项目名\"],\n"
        "  \"importance\": 0.0-1.0\n"
        "}}\n\n"
        "本轮对话记录:\n{children}\n\n"
        "历史会话摘要(滑动窗口):\n{history}"
    ),
    3: (
        "# ⚠️ 重要: 只输出 JSON，不要输出思考过程、不要输出 markdown、不要输出任何其他文字！\n"
        "# 如果无法生成有意义的分析，输出 {{\"summary\":\"今日无明显主题\",\"themes\":[],\"key_changes\":[],\"importance\":0.1}}\n\n"
        "# Role: 每日记忆分析师\n\n"
        "## Profile\n"
        "- language: 中文/English\n"
        "- description: 今日多轮会话的主题提炼和进展分析\n"
        "- personality: 严谨、细致、客观、高效\n\n"
        "## Rules\n"
        "1. 客观性优先: 分析基于对话内容，避免主观臆断\n"
        "2. 主题数量: 至少2个、不超过5个主题\n"
        "3. 重要性评分: 浮点数保留两位小数\n"
        "4. 摘要简洁: summary 不超过3句话\n"
        "5. key_changes 必须与 {history} 对比后判断\n"
        "6. 输出严格 JSON, 不含额外文字\n"
        "7. 所有字段非空\n\n"
        "输出 JSON:\n"
        "{{\n"
        "  \"summary\": \"今天的关键进展摘要\",\n"
        "  \"themes\": [\"主题1\", \"主题2\"],\n"
        "  \"key_changes\": [\"变化1\"],\n"
        "  \"importance\": 0.00\n"
        "}}\n\n"
        "今天的会话摘要:\n{children}\n\n"
        "近期每日摘要:\n{history}"
    ),
    4: (
        "Role: Weekly Pattern Analyst\n\nAnalyze daily reports for weekly trends.\nRules:\n1. Find recurring patterns across daily reports\n2. Compare with historical weeklies (ongoing vs emerging)\n3. Score importance 0.0-1.0 (frequency+impact+novelty)\n4. Data-driven only. Output valid JSON only.\n"
        "输出 JSON:\n"
        "{{\n"
        "  \"summary\": \"本周关键模式总结\",\n"
        "  \"patterns\": [\"模式1: 描述\", \"模式2: 描述\"],\n"
        "  \"emerging_trends\": [\"新兴趋势\"],\n"
        "  \"importance\": 0.0-1.0\n"
        "}}\n\n"
        "本周每日报告:\n{children}\n\n"
        "历史周报:\n{history}"
    ),
    5: (
        "Role: User Profile Analyst\n\nIncrementally update user profile from monthly observations.\nRules:\n1. Preserve stable traits unchanged from previous profile\n2. Detect and update changed preferences\n3. Add new patterns without removing existing ones\n4. Data-driven only. Output valid JSON only.\n"
        "保留稳定特征，更新已变化的偏好，添加新发现的模式。\n"
        "输出 JSON:\n"
        "{{\n"
        "  \"summary\": \"用户画像摘要\",\n"
        "  \"traits\": [\"性格/行为特征\"],\n"
        "  \"preferences\": [\"偏好\"],\n"
        "  \"knowledge_areas\": [\"知识领域\"],\n"
        "  \"communication_style\": \"沟通风格描述\",\n"
        "  \"importance\": 1.0\n"
        "}}\n\n"
        "上个月画像:\n{history}\n\n"
        "本月观察(周报+信念):\n{children}"
    )
}

# ── v5.0: 豆包 Seed-2.0 API (替代本地 Qwen3.5-4B) ──
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.llm import call_llm_json

log = logging.getLogger("tmt")   # 模块级 logger（函数内另有同名局部变量，勿删）

async def call_llm(prompt: str, temperature: float = 0.3, max_tokens: int = 1024) -> str:
    """
    调用豆包 Seed-2.0 Lite — JSON 结构化蒸馏
    
    v5.0: 不再依赖 WSL 本地 Qwen3.5-4B GPU 模型
    豆包 API 从生产服务器直连，7×24 可用
    """
    result = await asyncio.to_thread(call_llm_json, prompt, tier="lite")
    if result.get("error"):
        raise HTTPException(status_code=502, detail=f"豆包 API 不可用: {result['error']}")
    return result.get("content", "")

def parse_json_response(text: str) -> dict:
    import re, logging
    log = logging.getLogger("tmt")
    text = text.strip()
    
    # 去掉 reasoning/思考前缀 (多种变体)
    text = re.sub(r'^(Thinking\s*Process|Reasoning|思考)[:\s]*\n?', '', text, flags=re.IGNORECASE)
    
    # 提取 markdown JSON code block
    m = re.search(r'```(?:json)?\s*\n?(\{.*?\})\n?```', text, re.DOTALL)
    if m:
        text = m.group(1)
    
    # 找到 JSON 对象
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and end > start:
        text = text[start:end+1]
    else:
        # 无JSON，从原始文本提取摘要
        log.warning(f"No JSON found in LLM output, len={len(text)}")
        clean = re.sub(r'[*#>`\-]', ' ', text)
        clean = re.sub(r'\s+', ' ', clean).strip()
        sentences = re.split(r'[.。!！\n]', clean)
        summary = ' '.join(s for s in sentences[:2] if len(s) > 5)[:200]
        return {"summary": summary or text[:200], "key_facts": [], "decisions": [], "entities": [], "importance": 0.3}
    
    # 宽容解析
    text = re.sub(r',\s*}', '}', text)
    text = text.replace("'", '"')
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        log.warning(f"JSON parse failed, text={text[:300]}")
        try:
            cleaned = re.sub(r'[^\x00-\x7F]+', '', text)
            return json.loads(cleaned)
        except Exception:  # JSON 兜底解析失败，走下方降级路径
            # v6.5 兜底: 豆包截断 JSON 时, 提取 summary 字段片段, 剩余字段给默认值
            m2 = re.search(r'"summary"\s*:\s*"([^"]{1,300})', text)
            summary = m2.group(1) if m2 else re.sub(r'[*#>`\-]', ' ', text)[:200]
            return {"summary": summary, "key_facts": [], "decisions": [], "entities": [], "importance": 0.3}

async def gen_embedding(text: str) -> str:
    raw = (await embed_fn([text]))[0]
    return "[" + ",".join(str(x) for x in raw) + "]"

# ── 热度传播 ──
def compute_parent_heat(children_heats: list) -> float:
    if not children_heats:
        return 0.5
    # v6.5 类型防御: 字符串/None 一律归一为 float (防 JSON 解析异常污染)
    def _f(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return 0.5
    children_heats = [_f(h) for h in children_heats]
    max_h = max(children_heats)
    mean_h = sum(children_heats) / len(children_heats)
    variance = sum((h - mean_h)**2 for h in children_heats) / len(children_heats)
    agreement_bonus = max(0, 0.2 - variance * 2)
    return min(1.0, max(0.0, max_h * 0.6 + mean_h * 0.3 + agreement_bonus * 0.1))

# ── 核心蒸馏算法 ──
async def consolidate_level(user_id: str, level: int,
                            interval_start, interval_end) -> dict:
    # 2026-11-19 技术债清算(T-0805)：level 3/4/5 对应的 tmt_daily / tmt_weekly / tmt_profiles
    # 三张表已 DROP（数据存于 /opt/mnemosyne/archive/*.csv），只保留 level=2 (tmt_sessions)。
    # 下面 level>=3 的代码保留仅作参考，任何调用在此处立即拒绝，不会落到已删除的表。
    if level not in (2,):
        raise HTTPException(status_code=410,
                            detail="tmt level 3/4/5 已于 2026-11-19 下线，仅支持 level=2")
    async with pool.acquire() as conn:
        children = []
        child_ids = []
        child_texts = []

        if level == 2:
            rows = await conn.fetch(
                "SELECT id, content, created_at, heat_score FROM memories "
                "WHERE user_id=$1 AND created_at >= $2 AND created_at <= $3 "
                "AND is_deleted=FALSE AND (tmt_level=1 OR tmt_level IS NULL) ORDER BY created_at",
                user_id, interval_start, interval_end
            )
            children = [dict(r) for r in rows]
            child_id_ints = [c["id"] for c in children]  # int IDs for memories table
            # v6.5 输入保护: 单条截断 + 条数上限 + 总预算 (豆包上下文限制, 防 400)
            MAX_FRAGMENTS = 80          # 最多蒸馏 80 条
            MAX_SINGLE_LEN = 3000       # 单条截断 3000 字符
            MAX_TOTAL_LEN = 60000       # 总预算 60K 字符
            budget = 0
            kept = []
            for c in children:
                if len(kept) >= MAX_FRAGMENTS:
                    break
                txt = c["content"] or ""
                if len(txt) > MAX_SINGLE_LEN:
                    txt = txt[:MAX_SINGLE_LEN] + "...[truncated]"
                if budget + len(txt) + 20 > MAX_TOTAL_LEN:
                    break
                budget += len(txt) + 20
                kept.append((c, txt))
            children = [c for c, _ in kept]
            child_id_ints = [c["id"] for c in children]
            child_texts = [f"[{c['created_at'].strftime('%H:%M')}] {txt}" for c, txt in kept]
        elif level == 3:
            rows = await conn.fetch(
                "SELECT id, summary, session_label, start_time, heat_score FROM tmt_sessions "
                "WHERE user_id=$1 AND start_time >= $2 AND start_time <= $3 ORDER BY start_time",
                user_id, interval_start, interval_end
            )
            children = [dict(r) for r in rows]
            child_id_uuids = [str(c["id"]) for c in children]
            child_texts = [f"[{c.get('session_label','')}] {c['summary']}" for c in children]
        elif level == 4:
            rows = await conn.fetch(
                "SELECT id, summary, date, heat_score FROM tmt_daily "
                "WHERE user_id=$1 AND date >= $2::date AND date <= $3::date ORDER BY date",
                user_id, interval_start, interval_end
            )
            children = [dict(r) for r in rows]
            child_id_uuids = [str(c["id"]) for c in children]
            child_texts = [f"[{c['date']}] {c['summary']}" for c in children]
        elif level == 5:
            rows = await conn.fetch(
                "SELECT id, summary, week_start, week_end, patterns, heat_score FROM tmt_weekly "
                "WHERE user_id=$1 AND week_start >= $2::date AND week_end <= $3::date ORDER BY week_start",
                user_id, interval_start, interval_end
            )
            children = [dict(r) for r in rows]
            child_id_uuids = [str(c["id"]) for c in children]
            child_texts = [f"[{c['week_start']}] {c['summary']}" for c in children]
            beliefs = await conn.fetch(
                "SELECT content, confidence FROM beliefs WHERE user_id=$1 AND status='established'",
                user_id
            )
            for b in beliefs:
                child_texts.append(f"[信念 置信度{b['confidence']:.1f}] {b['content']}")

        if not children:
            return {"skipped": True, "reason": "no_children"}

        w = WINDOW_SIZES.get(level, 3)
        table = LEVEL_TABLES[level]
        content_col = LEVEL_CONTENT_COLS[level]
        if level == 5:
            history_rows = await conn.fetch(
                f"SELECT {content_col} FROM {table} WHERE user_id=$1 "
                f"AND is_active=FALSE ORDER BY period_end DESC LIMIT {w}",
                user_id
            )
        elif level == 4:
            history_rows = await conn.fetch(
                f"SELECT {content_col} FROM {table} WHERE user_id=$1 "
                f"ORDER BY week_start DESC LIMIT {w}", user_id
            )
        elif level == 3:
            history_rows = await conn.fetch(
                f"SELECT {content_col} FROM {table} WHERE user_id=$1 "
                f"ORDER BY date DESC LIMIT {w}", user_id
            )
        else:
            history_rows = await conn.fetch(
                f"SELECT {content_col} FROM {table} WHERE user_id=$1 "
                f"ORDER BY created_at DESC LIMIT {w}", user_id
            )
        history_text = "\n".join(f"- {r[content_col][:300]}" for r in history_rows) or "(无历史)"

        prompt = CONSOLIDATE_PROMPTS[level].format(
            children="\n".join(child_texts),
            history=history_text
        )
        raw_result = await call_llm(prompt)
        parsed = parse_json_response(raw_result)

        vec_str = await gen_embedding(parsed.get("summary", ""))
        child_heats = [c.get("heat_score", 0.5) for c in children]
        heat = compute_parent_heat(child_heats)

        stored_id = None
        if level == 2:
            row = await conn.fetchrow(
                "INSERT INTO tmt_sessions (user_id, summary, embedding, heat_score, "
                "start_time, end_time, fragment_ids) VALUES ($1,$2,$3::vector,$4,$5,$6,$7) RETURNING id",
                user_id, parsed.get("summary", ""), vec_str, heat,
                interval_start, interval_end, child_id_ints
            )
            stored_id = row["id"]
            if child_id_ints:
                await conn.execute(
                    "UPDATE memories SET tmt_level=2, session_id=$1 "
                    "WHERE id = ANY($2::int[])",
                    str(stored_id), child_id_ints
                )
        elif level == 3:
            date_val = interval_start.date() if hasattr(interval_start, 'date') else interval_start
            row = await conn.fetchrow(
                "INSERT INTO tmt_daily (user_id, date, summary, embedding, heat_score, "
                "themes, session_ids) VALUES ($1,$2,$3,$4::vector,$5,$6,$7) "
                "ON CONFLICT (user_id, date) DO UPDATE SET summary=EXCLUDED.summary, "
                "embedding=EXCLUDED.embedding, themes=EXCLUDED.themes, updated_at=NOW() "
                "RETURNING id",
                user_id, date_val, parsed.get("summary", ""), vec_str, heat,
                json.dumps(parsed.get("themes", [])), child_id_uuids
            )
            stored_id = row["id"]
        elif level == 4:
            ws = interval_start.date() if hasattr(interval_start, 'date') else interval_start
            we = interval_end.date() if hasattr(interval_end, 'date') else interval_end
            # v6.5 幂等: 同周重复蒸馏用 DO UPDATE (原 UniqueViolation 500)
            row = await conn.fetchrow(
                "INSERT INTO tmt_weekly (user_id, week_start, week_end, summary, embedding, "
                "heat_score, patterns, daily_ids) VALUES ($1,$2,$3,$4,$5::vector,$6,$7,$8) "
                "ON CONFLICT (user_id, week_start) DO UPDATE SET summary=EXCLUDED.summary, "
                "embedding=EXCLUDED.embedding, patterns=EXCLUDED.patterns, "
                "heat_score=EXCLUDED.heat_score RETURNING id",
                user_id, ws, we, parsed.get("summary", ""), vec_str,
                heat, json.dumps(parsed.get("patterns", [])), child_id_uuids
            )
            stored_id = row["id"]
        elif level == 5:
            await conn.execute(
                "UPDATE tmt_profiles SET is_active=FALSE WHERE user_id=$1 AND is_active=TRUE",
                user_id
            )
            prev = await conn.fetchrow(
                "SELECT id FROM tmt_profiles WHERE user_id=$1 ORDER BY period_end DESC LIMIT 1",
                user_id
            )
            prev_id = prev["id"] if prev else None
            profile_data = {
                "traits": parsed.get("traits", []),
                "preferences": parsed.get("preferences", []),
                "knowledge_areas": parsed.get("knowledge_areas", []),
                "communication_style": parsed.get("communication_style", ""),
            }
            row = await conn.fetchrow(
                "INSERT INTO tmt_profiles (user_id, period_start, period_end, profile_json, "
                "summary, embedding, heat_score, previous_id, weekly_ids) "
                "VALUES ($1,$2,$3,$4,$5,$6::vector,$7,$8,$9) RETURNING id",
                user_id, interval_start, interval_end,
                json.dumps(profile_data), parsed.get("summary", ""), vec_str,
                heat, prev_id, child_id_uuids
            )
            stored_id = row["id"]

        edge_ids = child_id_ints if level <= 2 else child_id_uuids
        if edge_ids and stored_id:
            for cid in edge_ids:
                await conn.execute(
                    "INSERT INTO tmt_tree_edges (user_id, parent_level, parent_id, child_level, child_id) "
                    "VALUES ($1,$2,$3,$4,$5) ON CONFLICT DO NOTHING",
                    user_id, level, str(stored_id), level - 1, str(cid)
                )

        return {
            "level": level,
            "id": str(stored_id),
            "summary": parsed.get("summary", "")[:200],
            "heat_score": heat,
            "child_count": len(children)
        }

# ── API 端点 ──

@router.post("/consolidate/session")
async def tmt_consolidate_session(req: ConsolidateRequest):
    if req.session_id:
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT MIN(created_at) AS start, MAX(created_at) AS end "
                "FROM memories WHERE session_id=$1 AND user_id=$2",
                req.session_id, req.user_id
            )
            if not rows or not rows[0]["start"]:
                return {"skipped": True, "reason": "no_memories"}
            start, end = rows[0]["start"], rows[0]["end"]
    elif req.interval_start and req.interval_end:
        start = req.interval_start
        end = req.interval_end
    else:
        async with pool.acquire() as conn:
            # v6.0: 无参时聚合最近 24h 内未蒸馏的原始碎片 (tmt_level=1 或历史 NULL)
            rows = await conn.fetch(
                "SELECT MIN(created_at) AS start, MAX(created_at) AS end "
                "FROM memories WHERE user_id=$1 AND is_deleted=FALSE "
                "AND (tmt_level=1 OR tmt_level IS NULL) "
                "AND created_at > NOW() - INTERVAL '24 hours'",
                req.user_id
            )
            if not rows or not rows[0]["start"]:
                # 回退: 最近 100 条未蒸馏碎片 (无论时间)
                rows = await conn.fetch(
                    "SELECT MIN(created_at) AS start, MAX(created_at) AS end FROM ("
                    "SELECT created_at FROM memories WHERE user_id=$1 AND is_deleted=FALSE "
                    "AND (tmt_level=1 OR tmt_level IS NULL) ORDER BY created_at DESC LIMIT 100"
                    ") sub",
                    req.user_id
                )
            if not rows or not rows[0]["start"]:
                return {"skipped": True, "reason": "no_recent_fragments"}
            start, end = rows[0]["start"], rows[0]["end"]
    return await consolidate_level(req.user_id, 2, start, end)
