import asyncio
import hashlib
import json
import logging
import os
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models.bill import BillRecord
from app.models.db_models import AiInsightCacheORM
from app.rate_limit import limiter
from app.services.summary import ANALYSIS_EXCLUDED, compute_summary

# AI 缓存过期天数（0 表示永不过期）
_AI_CACHE_TTL_DAYS = int(os.getenv("AI_CACHE_TTL_DAYS", "30"))

logger = logging.getLogger(__name__)

# 默认用户背景。生产环境通过 AI_USER_CONTEXT 覆盖,适配不同身份
_DEFAULT_USER_CONTEXT = "中国大学生,主要收入是父母生活费 + 偶尔兼职"

# AI 缓存防膨胀:超过上限时按 created_at 删除最老条目
# 200 条 ≈ 200 * (prompt + content) ≈ <5MB,本地 SQLite 完全够用
_AI_CACHE_MAX_ROWS = int(os.getenv("AI_CACHE_MAX_ROWS", "200"))

router = APIRouter()

# 模块级客户端缓存——复用连接池，避免每次请求重建
_ai_client = None
_ai_client_lock = asyncio.Lock()


async def _get_ai_client():
    global _ai_client
    if _ai_client is not None:
        return _ai_client

    async with _ai_client_lock:
        # 双重检查：拿到锁后另一个协程可能已经初始化完毕
        if _ai_client is not None:
            return _ai_client

        from openai import AsyncOpenAI

        api_key = (
            os.getenv("AI_API_KEY")
            or os.getenv("DEEPSEEK_API_KEY")
            or os.getenv("ALIYUN_API_KEY")
            or os.getenv("OPENAI_API_KEY")
        )
        if not api_key:
            raise HTTPException(status_code=503, detail="未配置 AI API Key，请在 .env 中设置 AI_API_KEY")

        import httpx as _httpx
        _ai_client = AsyncOpenAI(
            api_key=api_key,
            base_url=os.getenv("AI_BASE_URL", "https://api.deepseek.com/v1"),
            timeout=_httpx.Timeout(connect=5.0, read=120.0, write=30.0, pool=5.0),
        )
    return _ai_client


# 单月账单一般 < 1000 条,5000 已经是双月余量;再大就是异常调用,拒掉防 token 爆表
_MAX_RECORDS_PER_REQ = 5000


class AnalysisRequest(BaseModel):
    records: list[BillRecord] = Field(..., max_length=_MAX_RECORDS_PER_REQ)
    budget: float | None = Field(default=None, ge=0, le=1_000_000)
    previous_month_records: list[BillRecord] | None = Field(
        default=None, max_length=_MAX_RECORDS_PER_REQ
    )


def _to_dicts(records: list[BillRecord]) -> list[dict]:
    return [r.model_dump(mode="json") for r in records]


def _enrich_for_prompt(records: list[dict]) -> dict:
    expenses = [r for r in records if r.get("income_or_expense") == "支出"]
    days = {str(r["transaction_time"])[:10] for r in expenses if r.get("transaction_time")}
    n_days = len(days) or 1
    total = sum(float(r.get("amount", 0)) for r in expenses)
    largest = max(expenses, key=lambda r: float(r.get("amount", 0)), default=None)
    return {
        "n_days": n_days,
        "daily_avg": round(total / n_days, 2),
        "largest": (
            {
                "amount": round(float(largest.get("amount", 0)), 2),
                "counterparty": largest.get("counterparty") or "",
                "product": largest.get("product") or "",
            }
            if largest else None
        ),
    }


def _top_transactions_by_category(
    records: list[dict], top_categories: int = 5, per_category: int = 3
) -> dict:
    by_cat: dict = {}
    for r in records:
        if r.get("income_or_expense") != "支出":
            continue
        cat = r.get("category") or r.get("ai_category") or "未分类"
        by_cat.setdefault(cat, []).append(r)
    sorted_cats = sorted(
        by_cat.items(),
        key=lambda kv: -sum(float(x.get("amount", 0)) for x in kv[1]),
    )[:top_categories]
    return {
        cat: [
            {
                "amount": round(float(r.get("amount", 0)), 2),
                "counterparty": r.get("counterparty") or "",
                "product": r.get("product") or "",
            }
            for r in sorted(items, key=lambda x: -float(x.get("amount", 0)))[:per_category]
        ]
        for cat, items in sorted_cats
    }


def _filter_for_analysis(records: list[dict]) -> list[dict]:
    return [
        r for r in records
        if (r.get("category") or r.get("ai_category") or "") not in ANALYSIS_EXCLUDED
    ]


def _build_prompt(req: AnalysisRequest) -> str:
    all_records = _to_dicts(req.records)
    full_summary = compute_summary(all_records)

    # 只分析非排除类别的记录
    analysis_records = _filter_for_analysis(all_records)
    summary = compute_summary(analysis_records)
    extra = _enrich_for_prompt(analysis_records)
    top_txns = _top_transactions_by_category(analysis_records)

    excluded_total = round(full_summary["total_expense"] - summary["total_expense"], 2)
    excluded_note = (
        f"（另有「亲情卡消费」「群收款」共 {excluded_total} 元已计入账单总额，但不在以下分析范围内）"
        if excluded_total > 0 else ""
    )

    user_ctx = os.getenv("AI_USER_CONTEXT", _DEFAULT_USER_CONTEXT).strip()
    lines = [
        "你是一个直接、有洞察的个人财务顾问。基于以下真实数据给出可执行建议。",
        "",
        "【用户背景】",
        f"- {user_ctx}",
        "",
        "【本月概况】",
        f"总收入 {full_summary['total_income']} 元，总支出 {full_summary['total_expense']} 元，净额 {full_summary['net']} 元",
        f"可分析支出 {summary['total_expense']} 元，覆盖 {extra['n_days']} 天，日均 {extra['daily_avg']} 元",
    ]
    if excluded_note:
        lines.append(excluded_note)

    if extra["largest"]:
        L = extra["largest"]
        desc = " - ".join(filter(None, [L["counterparty"], L["product"]])) or "无描述"
        lines.append(f"最大单笔支出：{L['amount']} 元（{desc}）")

    lines += ["", "【各类别支出（降序，已排除亲情卡/群收款）】"]
    denom = summary["total_expense"] or 1
    for cat, amt in summary["by_category"].items():
        pct = round(amt / denom * 100, 1)
        lines.append(f"- {cat}：{amt} 元（{pct}%）")

    lines += ["", "【Top 类别下的大额交易】"]
    for cat, items in top_txns.items():
        lines.append(f"- {cat}:")
        for it in items:
            desc = " - ".join(filter(None, [it["counterparty"], it["product"]])) or "无描述"
            lines.append(f"    · {it['amount']} 元 | {desc}")

    if req.budget:
        used_pct = round(full_summary["total_expense"] / req.budget * 100, 1) if req.budget > 0 else 0
        lines += ["", f"【预算】{req.budget} 元，已用 {used_pct}%（按账单总支出计）"]

    if req.previous_month_records:
        prev_all = compute_summary(_to_dicts(req.previous_month_records))
        prev = compute_summary(_filter_for_analysis(_to_dicts(req.previous_month_records)))
        if prev["total_expense"] > 0:
            delta = (summary["total_expense"] - prev["total_expense"]) / prev["total_expense"] * 100
            sign = "+" if delta >= 0 else ""
            lines += ["", f"【环比（可分析支出）】上月 {prev['total_expense']} 元，本月 {sign}{delta:.1f}%"]
        if prev_all["total_expense"] > 0:
            delta_all = (full_summary["total_expense"] - prev_all["total_expense"]) / prev_all["total_expense"] * 100
            sign_all = "+" if delta_all >= 0 else ""
            lines.append(f"【环比（账单总支出）】上月 {prev_all['total_expense']} 元，本月 {sign_all}{delta_all:.1f}%")

    lines += [
        "",
        "---",
        "请输出 ≤3 条具体行动建议。每条要求：",
        "1) 指向具体类别或具体商家/商品；",
        "2) 给出可量化的削减金额或调整方向；",
        "3) 每条不超过 2 句话，不要客套，不要泛泛而谈。",
    ]
    return "\n".join(lines)


def _trim_ai_cache(session: Session) -> None:
    """超出 _AI_CACHE_MAX_ROWS 时,按 created_at 删除最老的几行。

    出错只 log 不抛——清理失败不应该影响主流程返回的洞察。
    """
    try:
        total = session.execute(
            select(func.count(AiInsightCacheORM.cache_key))
        ).scalar_one()
        if total <= _AI_CACHE_MAX_ROWS:
            return
        excess = total - _AI_CACHE_MAX_ROWS
        # 找出最老的 excess 个 key,一次性删除
        oldest = session.execute(
            select(AiInsightCacheORM.cache_key)
            .order_by(AiInsightCacheORM.created_at.asc())
            .limit(excess)
        ).scalars().all()
        if oldest:
            session.execute(
                delete(AiInsightCacheORM).where(AiInsightCacheORM.cache_key.in_(oldest))
            )
            session.commit()
    except Exception:
        logger.exception("AI 缓存清理失败")
        session.rollback()


def _data_cache_key(model: str, req: AnalysisRequest) -> str:
    """Cache key derived from input data, not the rendered prompt.

    Prompt wording tweaks (copy changes, new instructions) won't bust the
    cache; only actual data changes (different records, budget, prev month,
    model, or user context) will.
    """
    def _fp(r: BillRecord) -> list:
        d = r.model_dump(mode="json")
        return [
            str(d.get("transaction_time") or "")[:10],
            str(d.get("amount") or ""),
            d.get("income_or_expense") or "",
            d.get("category") or d.get("ai_category") or "",
            d.get("counterparty") or "",
            d.get("product") or "",
        ]

    payload = json.dumps(
        {
            "model": model,
            "user_ctx": os.getenv("AI_USER_CONTEXT", _DEFAULT_USER_CONTEXT).strip(),
            "records": sorted(_fp(r) for r in req.records),
            "budget": req.budget,
            "prev": sorted(_fp(r) for r in req.previous_month_records) if req.previous_month_records else [],
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@router.post("/ai-insights")
@limiter.limit("5/minute")
async def ai_insights(
    request: Request,
    req: AnalysisRequest,
    session: Session = Depends(get_session),
):
    """SSE 流式返回 AI 洞察。

    数据格式遵循 Server-Sent Events:
      data: {"delta": "片段"}\\n\\n        # 增量 token
      data: {"done": true}\\n\\n            # 正常结束
      data: {"error": "原因"}\\n\\n         # 错误结束

    缓存:相同数据输入(records/budget/prev_month/model/user_ctx)直接返回历史回复，prompt 措辞改动不影响命中。
    """
    model_name = os.getenv("AI_MODEL", "deepseek-chat")
    key = _data_cache_key(model_name, req)
    prompt = _build_prompt(req)

    # 命中缓存（需检查 TTL）:作为一个 delta 推回去,前端 UI 不用区分
    cached = session.get(AiInsightCacheORM, key)
    if cached is not None and _AI_CACHE_TTL_DAYS > 0:
        age = datetime.now(UTC) - cached.created_at.replace(tzinfo=UTC)
        if age > timedelta(days=_AI_CACHE_TTL_DAYS):
            session.delete(cached)
            session.commit()
            cached = None
    if cached is not None:
        async def cached_stream():
            yield f"data: {json.dumps({'delta': cached.content, 'cached': True}, ensure_ascii=False)}\n\n"
            yield "data: {\"done\": true}\n\n"
        return StreamingResponse(
            cached_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "Connection": "keep-alive",
            },
        )

    client = await _get_ai_client()
    from openai import APIConnectionError, APIStatusError, APITimeoutError

    async def event_stream():
        collected: list[str] = []
        completed = False
        try:
            stream = await client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                stream=True,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    collected.append(delta)
                    yield f"data: {json.dumps({'delta': delta}, ensure_ascii=False)}\n\n"
            yield "data: {\"done\": true}\n\n"
            completed = True
        except APITimeoutError:
            logger.warning("AI 模型响应超时")
            yield f"data: {json.dumps({'error': 'AI 模型响应超时，请稍后重试'}, ensure_ascii=False)}\n\n"
        except APIConnectionError:
            logger.warning("无法连接 AI 服务", exc_info=True)
            yield f"data: {json.dumps({'error': '无法连接 AI 服务'}, ensure_ascii=False)}\n\n"
        except APIStatusError as e:
            logger.warning("AI 服务返回错误 status=%s msg=%s", e.status_code, e.message)
            yield f"data: {json.dumps({'error': f'AI 服务错误 {e.status_code}'}, ensure_ascii=False)}\n\n"
        except Exception:
            logger.exception("AI 调用未知异常")
            yield f"data: {json.dumps({'error': 'AI 调用失败'}, ensure_ascii=False)}\n\n"
        finally:
            # 只有完整成功才落缓存;失败/中断不污染缓存
            if completed and collected:
                content = "".join(collected).strip()
                if content:
                    try:
                        session.merge(AiInsightCacheORM(
                            cache_key=key, model=model_name, content=content
                        ))
                        session.commit()
                        _trim_ai_cache(session)
                    except Exception:
                        logger.exception("AI 洞察缓存写入失败 key=%s", key[:8])
                        session.rollback()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
