"""ORM 模型。单表存所有账单记录,带月份/订单号索引方便按月查 + 去重。"""
from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column


def _utcnow() -> datetime:
    return datetime.now(UTC)


from app.db import Base  # noqa: E402


class UserORM(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class BillRecordORM(Base):
    __tablename__ = "bill_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, index=True)

    # 真实交易时间
    transaction_time: Mapped[datetime] = mapped_column(DateTime, index=True)
    # 冗余存月份字符串 (YYYY-MM),按月查询走索引,不用每次 strftime
    month: Mapped[str] = mapped_column(String(7), index=True)

    income_or_expense: Mapped[str] = mapped_column(String(8))
    amount: Mapped[float] = mapped_column(Float)

    category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    counterparty: Mapped[str | None] = mapped_column(String(255), nullable=True)
    product: Mapped[str | None] = mapped_column(String(512), nullable=True)
    payment_method: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # 主去重键。原始账单里通常非空,空值用 (time+amount+counterparty) 兜底去重
    order_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    merchant_order_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    note: Mapped[str | None] = mapped_column(String(512), nullable=True)
    ai_category: Mapped[str | None] = mapped_column(String(64), nullable=True)

    __table_args__ = (
        # order_id 非空时唯一,空值不参与约束(部分索引,SQLite 支持 WHERE 子句)
        Index(
            "ix_bill_order_id_unique",
            "order_id",
            unique=True,
            sqlite_where=text("order_id IS NOT NULL"),
        ),
        # 多用户下按月查询的主力索引：WHERE user_id=? AND month=?
        Index("ix_bill_user_month", "user_id", "month"),
    )

    def to_dict(self) -> dict:
        return {
            "transaction_time": (
                self.transaction_time.isoformat() if self.transaction_time else None
            ),
            "income_or_expense": self.income_or_expense,
            "amount": self.amount,
            "category": self.category,
            "counterparty": self.counterparty,
            "product": self.product,
            "payment_method": self.payment_method,
            "status": self.status,
            "order_id": self.order_id,
            "merchant_order_id": self.merchant_order_id,
            "note": self.note,
            "ai_category": self.ai_category,
        }


class AiInsightCacheORM(Base):
    """AI 洞察结果缓存。key 由数据层 SHA-256 决定（model/user_ctx/records/budget/prev_month/user_id）。"""
    __tablename__ = "ai_insight_cache"

    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    model: Mapped[str] = mapped_column(String(64))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    month: Mapped[str | None] = mapped_column(String(7), nullable=True, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, index=True)
