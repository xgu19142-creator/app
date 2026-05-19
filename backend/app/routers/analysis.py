from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import os

from app.models.bill import BillRecord

router = APIRouter()

# 模块级客户端缓存——复用连接池，避免每次请求重建
_ai_client = None


def _get_ai_client():
    global _ai_client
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

    _ai_client = AsyncOpenAI(
        api_key=api_key,
        base_url=os.getenv("AI_BASE_URL", "https://api.deepseek.com/v1"),
        timeout=60.0,
    )
    return _ai_client


class AnalysisRequest(BaseModel):
    records: List[BillRecord]
    budget: Optional[float] = None
    previous_month_records: Optional[List[BillRecord]] = None


class AnalysisResponse(BaseModel):
    summary: dict
    ai_insights: Optional[str] = None


def _to_dicts(records: List[BillRecord]) -> List[dict]:
    return [r.model_dump(mode="json") for r in records]


def _compute_summary(records: List[dict]) -> dict:
    expense = sum(float(r.get("amount", 0)) for r in records if r.get("income_or_expense") == "支出")
    income = sum(float(r.get("amount", 0)) for r in records if r.get("income_or_expense") == "收入")

    by_category: dict = {}
    for r in records:
        if r.get("income_or_expense") != "支出":
            continue
        cat = r.get("category") or r.get("ai_category") or "未分类"
        by_category[cat] = by_category.get(cat, 0) + float(r.get("amount", 0))

    dates = sorted(
        str(r["transaction_time"])[:10]
        for r in records
        if r.get("transaction_time")
    )

    return {
        "total_expense": round(expense, 2),
        "total_income": round(income, 2),
        "net": round(income - expense, 2),
        "by_category": {k: round(v, 2) for k, v in sorted(by_category.items(), key=lambda x: -x[1])},
        "record_count": len(records),
        "date_range_start": dates[0] if dates else None,
        "date_range_end": dates[-1] if dates else None,
    }


def _enrich_for_prompt(records: List[dict]) -> dict:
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
    records: List[dict], top_categories: int = 5, per_category: int = 3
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


@router.post("/summary", response_model=AnalysisResponse)
async def get_summary(req: AnalysisRequest):
    summary = _compute_summary(_to_dicts(req.records))
    return AnalysisResponse(summary=summary)


# 这些类别只做统计，不纳入 AI 分析
_ANALYSIS_EXCLUDED: set = {"亲情卡消费", "群收款"}


def _filter_for_analysis(records: List[dict]) -> List[dict]:
    return [
        r for r in records
        if (r.get("category") or r.get("ai_category") or "") not in _ANALYSIS_EXCLUDED
    ]


@router.post("/ai-insights")
async def ai_insights(req: AnalysisRequest):
    client = _get_ai_client()

    all_records = _to_dicts(req.records)
    full_summary = _compute_summary(all_records)

    # 只分析非排除类别的记录
    analysis_records = _filter_for_analysis(all_records)
    summary = _compute_summary(analysis_records)
    extra = _enrich_for_prompt(analysis_records)
    top_txns = _top_transactions_by_category(analysis_records)

    # 计算被排除类别的总额，用于在 prompt 里注明
    excluded_total = round(full_summary["total_expense"] - summary["total_expense"], 2)
    excluded_note = (
        f"（另有「亲情卡消费」「群收款」共 {excluded_total} 元已计入账单总额，但不在以下分析范围内）"
        if excluded_total > 0 else ""
    )

    prompt_lines = [
        "你是一个直接、有洞察的个人财务顾问。基于以下真实数据给出可执行建议。",
        "",
        "【用户背景】",
        "- 中国大学生，主要收入是父母生活费 + 偶尔兼职",
        "",
        "【本月概况】",
        f"总收入 {full_summary['total_income']} 元，总支出 {full_summary['total_expense']} 元，净额 {full_summary['net']} 元",
        f"可分析支出 {summary['total_expense']} 元，覆盖 {extra['n_days']} 天，日均 {extra['daily_avg']} 元",
    ]
    if excluded_note:
        prompt_lines.append(excluded_note)

    if extra["largest"]:
        L = extra["largest"]
        desc = " - ".join(filter(None, [L["counterparty"], L["product"]])) or "无描述"
        prompt_lines.append(f"最大单笔支出：{L['amount']} 元（{desc}）")

    prompt_lines += ["", "【各类别支出（降序，已排除亲情卡/群收款）】"]
    denom = summary["total_expense"] or 1
    for cat, amt in summary["by_category"].items():
        pct = round(amt / denom * 100, 1)
        prompt_lines.append(f"- {cat}：{amt} 元（{pct}%）")

    prompt_lines += ["", "【Top 类别下的大额交易】"]
    for cat, items in top_txns.items():
        prompt_lines.append(f"- {cat}:")
        for it in items:
            desc = " - ".join(filter(None, [it["counterparty"], it["product"]])) or "无描述"
            prompt_lines.append(f"    · {it['amount']} 元 | {desc}")

    if req.budget:
        used_pct = round(full_summary["total_expense"] / req.budget * 100, 1) if req.budget > 0 else 0
        prompt_lines += ["", f"【预算】{req.budget} 元，已用 {used_pct}%（按账单总支出计）"]

    if req.previous_month_records:
        prev_all = _compute_summary(_to_dicts(req.previous_month_records))
        prev = _compute_summary(_filter_for_analysis(_to_dicts(req.previous_month_records)))
        if prev["total_expense"] > 0:
            delta = (summary["total_expense"] - prev["total_expense"]) / prev["total_expense"] * 100
            sign = "+" if delta >= 0 else ""
            prompt_lines += ["", f"【环比（可分析支出）】上月 {prev['total_expense']} 元，本月 {sign}{delta:.1f}%"]
        if prev_all["total_expense"] > 0:
            delta_all = (full_summary["total_expense"] - prev_all["total_expense"]) / prev_all["total_expense"] * 100
            sign_all = "+" if delta_all >= 0 else ""
            prompt_lines.append(f"【环比（账单总支出）】上月 {prev_all['total_expense']} 元，本月 {sign_all}{delta_all:.1f}%")

    prompt_lines += [
        "",
        "---",
        "请输出 ≤3 条具体行动建议。每条要求：",
        "1) 指向具体类别或具体商家/商品；",
        "2) 给出可量化的削减金额或调整方向；",
        "3) 每条不超过 2 句话，不要客套，不要泛泛而谈。",
    ]

    from openai import APITimeoutError, APIConnectionError, APIStatusError
    try:
        resp = await client.chat.completions.create(
            model=os.getenv("AI_MODEL", "deepseek-chat"),
            messages=[{"role": "user", "content": "\n".join(prompt_lines)}],
        )
    except APITimeoutError:
        raise HTTPException(status_code=504, detail="AI 模型响应超时（>60s），请稍后重试")
    except APIConnectionError as e:
        raise HTTPException(status_code=502, detail=f"无法连接 AI 服务：{e}")
    except APIStatusError as e:
        raise HTTPException(status_code=502, detail=f"AI 服务返回错误 {e.status_code}：{e.message}")
    return {"insights": resp.choices[0].message.content}
