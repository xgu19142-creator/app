from datetime import datetime

from pydantic import BaseModel


class BillRecord(BaseModel):
    transaction_time: datetime
    income_or_expense: str  # 收入 / 支出 / 不计收支
    amount: float
    # 以下字段在原始账单里都可能缺失(空商品说明、空备注、亲情卡缺商家等)
    category: str | None = None
    counterparty: str | None = None
    product: str | None = None
    payment_method: str | None = None
    status: str | None = None
    order_id: str | None = None
    merchant_order_id: str | None = None
    note: str | None = None
    ai_category: str | None = None


class BillSummary(BaseModel):
    total_income: float
    total_expense: float
    net: float
    record_count: int
    by_category: dict[str, float]
    date_range_start: str | None = None
    date_range_end: str | None = None
