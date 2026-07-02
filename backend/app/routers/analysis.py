import asyncio
import hashlib
import json
import logging
import os
import re
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.dependencies import get_current_user
from app.models.db_models import AiInsightCacheORM, UserORM
from app.rate_limit import limiter
from app.services import storage
from app.services.summary import ANALYSIS_EXCLUDED, compute_summary

# AI 缓存过期天数（0 表示永不过期）
_AI_CACHE_TTL_DAYS = int(os.getenv("AI_CACHE_TTL_DAYS", "30"))

logger = logging.getLogger(__name__)

# 默认用户背景。生产环境通过 AI_USER_CONTEXT 覆盖,适配不同身份
_DEFAULT_USER_CONTEXT = "个人用户,关注日常收支管理、预算控制和消费结构优化"

# AI 缓存防膨胀:超过上限时按 created_at 删除最老条目
# 200 条 ≈ 200 * (prompt + content) ≈ <5MB,本地 SQLite 完全够用
_AI_CACHE_MAX_ROWS = int(os.getenv("AI_CACHE_MAX_ROWS", "200"))

_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")

router = APIRouter()

# 模块级客户端缓存——复用连接池，避免每次请求重建
_ai_client = None
_ai_client_lock = asyncio.Lock()


async def _get_ai_client():
    global _ai_client
    if _ai_client is not None:
        return _ai_client

    async with _ai_client_lock:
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


class AnalysisRequest(BaseModel):
    month: str
    budget: float | None = Field(default=None, ge=0, le=1_000_000)
    previous_month: str | None = None

    @field_validator("month", "previous_month", mode="before")
    @classmethod
    def _check_month(cls, v):
        if v is not None and not _MONTH_RE.match(str(v)):
            raise ValueError("月份格式应为 YYYY-MM")
        return v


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
        cat = r.get("ai_category") or r.get("category") or "未分类"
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
        if (r.get("ai_category") or r.get("category") or "") not in ANALYSIS_EXCLUDED
    ]


def _build_prompt(
    records: list[dict],
    budget: float | None,
    prev_records: list[dict] | None,
) -> str:
    full_summary = compute_summary(records)
    analysis_records = _filter_for_analysis(records)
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

    if budget:
        used_pct = round(full_summary["total_expense"] / budget * 100, 1) if budget > 0 else 0
        lines += ["", f"【预算】{budget} 元，已用 {used_pct}%（按账单总支出计）"]

    if prev_records:
        prev_all = compute_summary(prev_records)
        prev = compute_summary(_filter_for_analysis(prev_records))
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


def _trim_ai_cache(session: Session, user_id: int) -> None:
    """当前用户 AI 缓存超出上限时，按 created_at 删除最老的条目。

    按用户计数，避免多用户场景下 A 的写入触发 B 的缓存被清理。
    出错只 log 不抛——清理失败不影响主流程。
    """
    try:
        total = session.execute(
            select(func.count(AiInsightCacheORM.cache_key))
            .where(AiInsightCacheORM.user_id == user_id)
        ).scalar_one()
        if total <= _AI_CACHE_MAX_ROWS:
            return
        excess = total - _AI_CACHE_MAX_ROWS
        # 子查询直接删除，不用先 SELECT 再 DELETE
        oldest_subq = (
            select(AiInsightCacheORM.cache_key)
            .where(AiInsightCacheORM.user_id == user_id)
            .order_by(AiInsightCacheORM.created_at.asc())
            .limit(excess)
            .scalar_subquery()
        )
        session.execute(
            delete(AiInsightCacheORM).where(AiInsightCacheORM.cache_key.in_(oldest_subq))
        )
        session.commit()
    except Exception:
        logger.exception("AI 缓存清理失败 user_id=%d", user_id)
        session.rollback()


def _data_cache_key(
    model: str,
    month: str,
    budget: float | None,
    previous_month: str | None,
    user_ctx: str,
    user_id: int,
) -> str:
    payload = json.dumps(
        {
            "model": model,
            "user_ctx": user_ctx,
            "month": month,
            "budget": budget,
            "previous_month": previous_month,
            "user_id": user_id,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@router.post("/ai-insights")
@limiter.limit("10/minute")
async def ai_insights(
    request: Request,
    req: AnalysisRequest,
    session: Session = Depends(get_session),
    current_user: UserORM = Depends(get_current_user),
):
    model_name = os.getenv("AI_MODEL", "deepseek-chat")
    user_ctx = os.getenv("AI_USER_CONTEXT", _DEFAULT_USER_CONTEXT).strip()
    key = _data_cache_key(model_name, req.month, req.budget, req.previous_month, user_ctx, current_user.id)

    # 命中缓存（需检查 TTL）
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

    records = storage.query_by_month(session, req.month, current_user.id)
    if not records:
        raise HTTPException(status_code=404, detail=f"月份 {req.month} 无账单数据")

    prev_records = storage.query_by_month(session, req.previous_month, current_user.id) if req.previous_month else None

    prompt = _build_prompt(records, req.budget, prev_records)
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
            if completed and collected:
                content = "".join(collected).strip()
                if content:
                    try:
                        session.merge(AiInsightCacheORM(
                            cache_key=key, model=model_name, content=content,
                            month=req.month, user_id=current_user.id,
                        ))
                        session.commit()
                        _trim_ai_cache(session, current_user.id)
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
