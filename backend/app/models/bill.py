from pydantic import BaseModel
from typing import Optional, Dict
from datetime import datetime


class BillRecord(BaseModel):
    transaction_time: datetime
    category: str
    counterparty: str
    product: str
    income_or_expense: str  # 收入 / 支出 / 不计收支
    amount: float
    payment_method: str
    status: str
    order_id: str
    merchant_order_id: Optional[str] = None
    note: Optional[str] = None
    ai_category: Optional[str] = None


class BillSummary(BaseModel):
    total_income: float
    total_expense: float
    net: float
    record_count: int
    by_category: Dict[str, float]
    date_range_start: Optional[str] = None
    date_range_end: Optional[str] = None
