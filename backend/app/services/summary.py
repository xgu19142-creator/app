"""账单聚合的统一计算。

唯一权威来源:前端、AI prompt 都走这里,避免逻辑漂移。
- 默认包含全部记录(展示用)
- exclude_categories 用于 AI 分析时排除「亲情卡/群收款」等噪声类别
"""
from __future__ import annotations

from collections.abc import Iterable

# AI 分析时排除的类别(展示层不排除)
ANALYSIS_EXCLUDED: frozenset[str] = frozenset({"亲情卡消费", "群收款"})


def _cat(r: dict) -> str:
    return r.get("category") or r.get("ai_category") or "未分类"


def compute_summary(
    records: Iterable[dict],
    exclude_categories: frozenset[str] | set[str] | None = None,
) -> dict:
    excluded = exclude_categories or frozenset()
    expense = 0.0
    income = 0.0
    by_category: dict[str, float] = {}
    dates: list[str] = []
    record_count = 0

    for r in records:
        record_count += 1  # 展示层总数，不受 exclude_categories 影响
        amt = float(r.get("amount") or 0)
        kind = r.get("income_or_expense")
        cat = _cat(r)
        if kind == "支出":
            if cat in excluded:
                continue
            expense += amt
            by_category[cat] = by_category.get(cat, 0.0) + amt
        elif kind == "收入":
            income += amt
        ts = r.get("transaction_time")
        if ts:
            dates.append(str(ts)[:10])

    dates.sort()
    by_category_sorted = {
        k: round(v, 2)
        for k, v in sorted(by_category.items(), key=lambda kv: -kv[1])
    }

    return {
        "total_expense": round(expense, 2),
        "total_income": round(income, 2),
        "net": round(income - expense, 2),
        "by_category": by_category_sorted,
        "record_count": record_count,
        "date_range_start": dates[0] if dates else None,
        "date_range_end": dates[-1] if dates else None,
    }
