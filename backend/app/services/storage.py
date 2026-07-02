"""账单持久化的 CRUD。

设计:
- 入库时按 order_id 去重(原始账单提供);为空时用 (time+amount+counterparty) 兜底
- 月份字符串 YYYY-MM 是冗余索引列,查询时直接过滤,不走函数计算
- 时间一律存 datetime,JSON 出口才转 ISO 字符串
- 所有接口接受 user_id 参数,保证多用户数据隔离
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import case, delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.db_models import AiInsightCacheORM, BillRecordORM


def _parse_time(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    s = str(value).strip()
    if not s:
        return None
    s = s.replace("/", "-")
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(s, fmt)
            except ValueError:
                continue
        return None


def _fingerprint(rec: dict, ts: datetime) -> tuple:
    """order_id 为空时的兜底唯一键。"""
    return (
        ts.isoformat(),
        round(float(rec.get("amount") or 0), 2),
        (rec.get("counterparty") or "").strip(),
        (rec.get("product") or "").strip(),
    )


def import_records(session: Session, records: Iterable[dict], user_id: int) -> dict:
    """把解析出的记录写库,返回 {inserted, skipped, months}。"""
    records = list(records)
    if not records:
        return {"inserted": 0, "skipped": 0, "months": []}

    prepared: list[tuple[datetime, str | None, dict]] = []
    skipped = 0
    batch_oids: set[str] = set()
    batch_months: set[str] = set()
    for r in records:
        ts = _parse_time(r.get("transaction_time"))
        if ts is None:
            skipped += 1
            continue
        oid_raw = r.get("order_id")
        oid = str(oid_raw).strip() if oid_raw not in (None, "") else None
        if oid:
            batch_oids.add(oid)
        batch_months.add(ts.strftime("%Y-%m"))
        prepared.append((ts, oid, r))

    existing_order_ids: set[str] = set()
    if batch_oids:
        batch_oid_list = list(batch_oids)
        for i in range(0, len(batch_oid_list), 500):
            chunk = batch_oid_list[i : i + 500]
            existing_order_ids.update(
                oid for (oid,) in session.execute(
                    select(BillRecordORM.order_id).where(
                        BillRecordORM.order_id.in_(chunk),
                        BillRecordORM.user_id == user_id,
                    )
                ).all()
            )

    existing_fps: set[tuple] = set()
    if batch_months:
        for ts, amt, cp, prod in session.execute(
            select(
                BillRecordORM.transaction_time,
                BillRecordORM.amount,
                BillRecordORM.counterparty,
                BillRecordORM.product,
            ).where(
                BillRecordORM.order_id.is_(None),
                BillRecordORM.month.in_(batch_months),
                BillRecordORM.user_id == user_id,
            )
        ).all():
            if ts:
                existing_fps.add(
                    (ts.isoformat(), round(float(amt or 0), 2), (cp or ""), (prod or ""))
                )

    pending: list[dict] = []
    batch_seen_oids: set[str] = set()
    batch_seen_fps: set[tuple] = set()

    for ts, oid, r in prepared:
        if oid:
            if oid in existing_order_ids or oid in batch_seen_oids:
                skipped += 1
                continue
            batch_seen_oids.add(oid)
        else:
            fp = _fingerprint(r, ts)
            if fp in existing_fps or fp in batch_seen_fps:
                skipped += 1
                continue
            batch_seen_fps.add(fp)

        pending.append({
            "user_id": user_id,
            "transaction_time": ts,
            "month": ts.strftime("%Y-%m"),
            "income_or_expense": str(r.get("income_or_expense") or "不计收支"),
            "amount": float(r.get("amount") or 0),
            "category": r.get("category"),
            "counterparty": r.get("counterparty"),
            "product": r.get("product"),
            "payment_method": r.get("payment_method"),
            "status": r.get("status"),
            "order_id": oid,
            "merchant_order_id": r.get("merchant_order_id"),
            "note": r.get("note"),
            "ai_category": r.get("ai_category"),
        })

    inserted = 0
    touched_months: set[str] = set()
    if pending:
        try:
            session.add_all(BillRecordORM(**d) for d in pending)
            session.commit()
            inserted = len(pending)
            touched_months = {d["month"] for d in pending}
        except IntegrityError:
            session.rollback()
            for d in pending:
                try:
                    with session.begin_nested():
                        session.add(BillRecordORM(**d))
                    inserted += 1
                    touched_months.add(d["month"])
                except IntegrityError:
                    skipped += 1
            if inserted:
                session.commit()

    if inserted:
        _invalidate_ai_cache(session, touched_months, user_id)
    return {"inserted": inserted, "skipped": skipped, "months": sorted(touched_months)}


def list_months(session: Session, user_id: int) -> list[dict]:
    """列出该用户有数据的月份及条数,按月份倒序。"""
    rows = session.execute(
        select(BillRecordORM.month, func.count(BillRecordORM.id))
        .where(BillRecordORM.user_id == user_id)
        .group_by(BillRecordORM.month)
        .order_by(BillRecordORM.month.desc())
    ).all()
    return [{"month": m, "count": c} for m, c in rows]


def query_by_month(
    session: Session,
    month: str,
    user_id: int,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    stmt = (
        select(BillRecordORM)
        .where(BillRecordORM.month == month, BillRecordORM.user_id == user_id)
        .order_by(BillRecordORM.transaction_time.asc())
    )
    if limit is not None:
        stmt = stmt.offset(offset).limit(limit)
    rows = session.execute(stmt).scalars().all()
    return [r.to_dict() for r in rows]


def count_by_month(session: Session, month: str, user_id: int) -> int:
    return session.execute(
        select(func.count(BillRecordORM.id)).where(
            BillRecordORM.month == month,
            BillRecordORM.user_id == user_id,
        )
    ).scalar_one()


def delete_month(session: Session, month: str, user_id: int) -> int:
    result = session.execute(
        delete(BillRecordORM).where(
            BillRecordORM.month == month,
            BillRecordORM.user_id == user_id,
        )
    )
    _invalidate_ai_cache(session, {month}, user_id)
    session.commit()
    return result.rowcount or 0


def compute_summary_db(session: Session, month: str, user_id: int) -> dict:
    """SQL-level aggregation — avoids loading all records into Python."""
    agg = session.execute(
        select(
            func.count(BillRecordORM.id).label("record_count"),
            func.coalesce(
                func.sum(
                    case((BillRecordORM.income_or_expense == "支出", BillRecordORM.amount), else_=0.0)
                ),
                0.0,
            ).label("total_expense"),
            func.coalesce(
                func.sum(
                    case((BillRecordORM.income_or_expense == "收入", BillRecordORM.amount), else_=0.0)
                ),
                0.0,
            ).label("total_income"),
            func.min(BillRecordORM.transaction_time).label("date_start"),
            func.max(BillRecordORM.transaction_time).label("date_end"),
        ).where(BillRecordORM.month == month, BillRecordORM.user_id == user_id)
    ).one()

    cat_col = func.coalesce(
        func.nullif(BillRecordORM.ai_category, ""),
        func.nullif(BillRecordORM.category, ""),
        "未分类",
    )
    cat_rows = session.execute(
        select(cat_col.label("cat"), func.sum(BillRecordORM.amount).label("total"))
        .where(
            BillRecordORM.month == month,
            BillRecordORM.income_or_expense == "支出",
            BillRecordORM.user_id == user_id,
        )
        .group_by(cat_col)
        .order_by(func.sum(BillRecordORM.amount).desc())
    ).all()

    expense = round(float(agg.total_expense), 2)
    income = round(float(agg.total_income), 2)
    by_category = {cat: round(float(total), 2) for cat, total in cat_rows}

    return {
        "total_expense": expense,
        "total_income": income,
        "net": round(income - expense, 2),
        "by_category": by_category,
        "record_count": agg.record_count,
        "date_range_start": agg.date_start.isoformat()[:10] if agg.date_start else None,
        "date_range_end": agg.date_end.isoformat()[:10] if agg.date_end else None,
    }


def _invalidate_ai_cache(session: Session, months: set[str], user_id: int) -> None:
    """删除指定用户、指定月份的 AI 洞察缓存。"""
    if not months:
        return
    session.execute(
        delete(AiInsightCacheORM).where(
            AiInsightCacheORM.month.in_(months),
            AiInsightCacheORM.user_id == user_id,
        )
    )
