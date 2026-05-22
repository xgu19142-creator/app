import io
from typing import Any

import pandas as pd

from app.services._parser_utils import clean_nan, infer_category, rename_columns, strip_string_columns, validate_and_parse_amount


def _find_header_row(df_raw: pd.DataFrame) -> int:
    """微信账单前 16 行是元信息，表头行从含"交易时间"的行开始。"""
    for i in range(len(df_raw)):
        if any("交易时间" in str(c) for c in df_raw.iloc[i].astype(str).values):
            return i
    raise ValueError("找不到微信账单表头行，请确认文件格式正确")


def parse_wechat_excel(file_bytes: bytes) -> list[dict[str, Any]]:
    buf = io.BytesIO(file_bytes)
    df_raw = pd.read_excel(buf, header=None, dtype=str)
    header_row = _find_header_row(df_raw)

    buf.seek(0)
    df = pd.read_excel(buf, header=header_row, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    df.dropna(how="all", inplace=True)

    column_map = {
        "交易时间": "transaction_time",
        "交易类型": "category",
        "交易对方": "counterparty",
        "商品": "product",
        "收/支": "income_or_expense",
        "金额(元)": "amount",
        "支付方式": "payment_method",
        "当前状态": "status",
        "交易单号": "order_id",
        "商户单号": "merchant_order_id",
        "备注": "note",
    }
    rename_columns(df, column_map)
    strip_string_columns(df)

    if "amount" in df.columns:
        # 微信金额偶尔带 "¥" 前缀或千分位逗号，去除所有非数值字符后再校验
        df["amount"] = df["amount"].astype(str).str.replace(r"[^\d.-]", "", regex=True)
        validate_and_parse_amount(df)

    # 中性交易（充值/提现/转账等）记为 "/"，统一为"不计收支"
    if "income_or_expense" in df.columns:
        df["income_or_expense"] = df["income_or_expense"].replace({"/": "不计收支"})

    df = clean_nan(df, extra={pd.NA: None, "NaT": None, "/": None})

    records = df.to_dict(orient="records")

    # 微信"商户消费"是宽泛兜底分类，用关键字细分；其他 category 为 null 的也尝试推断
    for r in records:
        cat = r.get("category")
        if cat == "商户消费" or cat is None:
            inferred = infer_category(r.get("counterparty"), r.get("product"))
            if inferred:
                r["category"] = inferred

    return records
