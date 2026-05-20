"""账单持久化的 CRUD。

设计:
- 入库时按 order_id 去重(原始账单提供);为空时用 (time+amount+counterparty) 兜底
- 月份字符串 YYYY-MM 是冗余索引列,查询时直接过滤,不走函数计算
- 时间一律存 datetime,JSON 出口才转 ISO 字符串
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.db_models import BillRecordORM

# 单进程内的月份列表缓存。写操作（import/delete）递增版本号令缓存失效。
# 多进程部署下各进程有独立缓存，版本号不同步，但 list_months 只读且最终一致，可接受。
_months_cache: list[dict] | None = None
_months_write_version: int = 0
_months_cached_version: int = -1


def _invalidate_months_cache() -> None:
    global _months_write_version
    _months_write_version += 1


def _parse_time(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    s = str(value).strip()
    if not s:
        return None
    # 支付宝/微信导出格式 YYYY-MM-DD HH:MM:SS,直接 fromisoformat 兼容
    s = s.replace("/", "-")
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        # 尝试常见非标准格式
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


def import_records(session: Session, records: Iterable[dict]) -> dict:
    """把解析出的记录写库,返回 {inserted, skipped, months}。

    去重策略:
    - 有 order_id:只查"本批 order_id"是否已存在(IN 查询,不扫全表)
    - 无 order_id:用 (time+amount+counterparty+product) 兜底,且只查本批涉及的月份
    - 并发兜底:每行单独 INSERT,捕获 IntegrityError(命中部分唯一索引)
    """
    records = list(records)
    if not records:
        return {"inserted": 0, "skipped": 0, "months": []}

    # 先一遍预处理:解析时间、归一化 oid、收集本批涉及的 oid 集合和月份集合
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

    # 只查"本批 order_id"在库中已有的子集(IN 查询走索引,不扫全表)
    existing_order_ids: set[str] = set()
    if batch_oids:
        # SQLite 单次 IN 上限默认 999,分块查
        batch_oid_list = list(batch_oids)
        for i in range(0, len(batch_oid_list), 500):
            chunk = batch_oid_list[i : i + 500]
            existing_order_ids.update(
                oid for (oid,) in session.execute(
                    select(BillRecordORM.order_id).where(BillRecordORM.order_id.in_(chunk))
                ).all()
            )

    # 无 order_id 的指纹兜底:只在本批涉及的月份内查(走 month 索引)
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
            )
        ).all():
            if ts:
                existing_fps.add(
                    (ts.isoformat(), round(float(amt or 0), 2), (cp or ""), (prod or ""))
                )

    # 先在内存里过滤,build 所有待插入的 row dict;批量 INSERT
    # 5000 条规模下,从「单行 flush × 5000」降到「一次 add_all + commit」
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
            # 并发场景:另一请求抢先写入了同 oid。回退到逐行 savepoint 兜底
            # 用 begin_nested() 创建 SAVEPOINT，失败只回滚当前行，已插入的不受影响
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
        _invalidate_months_cache()
    return {"inserted": inserted, "skipped": skipped, "months": sorted(touched_months)}


def list_months(session: Session) -> list[dict]:
    """列出所有有数据的月份及条数,按月份倒序。结果缓存于内存,写操作后自动失效。"""
    global _months_cache, _months_cached_version
    if _months_cache is not None and _months_cached_version == _months_write_version:
        return _months_cache
    rows = session.execute(
        select(BillRecordORM.month, func.count(BillRecordORM.id))
        .group_by(BillRecordORM.month)
        .order_by(BillRecordORM.month.desc())
    ).all()
    _months_cache = [{"month": m, "count": c} for m, c in rows]
    _months_cached_version = _months_write_version
    return _months_cache


def query_by_month(
    session: Session,
    month: str,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    stmt = (
        select(BillRecordORM)
        .where(BillRecordORM.month == month)
        .order_by(BillRecordORM.transaction_time.asc())
    )
    if limit is not None:
        stmt = stmt.offset(offset).limit(limit)
    rows = session.execute(stmt).scalars().all()
    return [r.to_dict() for r in rows]


def count_by_month(session: Session, month: str) -> int:
    return session.execute(
        select(func.count(BillRecordORM.id)).where(BillRecordORM.month == month)
    ).scalar_one()


def delete_month(session: Session, month: str) -> int:
    result = session.execute(delete(BillRecordORM).where(BillRecordORM.month == month))
    session.commit()
    _invalidate_months_cache()
    return result.rowcount or 0
