import pandas as pd
import numpy as np
import io
from typing import List, Dict, Any


def _find_header_row(df_raw: pd.DataFrame) -> int:
    """微信账单前 16 行是元信息，表头行从含"交易时间"的行开始。"""
    for i in range(len(df_raw)):
        row = df_raw.iloc[i].astype(str)
        if any("交易时间" in str(c) for c in row.values):
            return i
    raise ValueError("找不到微信账单表头行，请确认文件格式正确")


def parse_wechat_excel(file_bytes: bytes) -> List[Dict[str, Any]]:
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
    df.rename(columns={k: v for k, v in column_map.items() if k in df.columns}, inplace=True)

    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()

    if "amount" in df.columns:
        # 微信金额偶尔带 "¥" 前缀或千分位逗号，统一用正则去除所有非数值字符
        df["amount"] = df["amount"].astype(str).str.replace(r"[^\d.-]", "", regex=True)
        parsed = pd.to_numeric(df["amount"], errors="coerce")
        bad_mask = parsed.isna() & ~df["amount"].str.strip().isin(["", "nan", "None", "NaN"])
        if bad_mask.any():
            idx = int(bad_mask.idxmax())
            sample = df.loc[idx, "amount"]
            raise ValueError(
                f"金额列存在无法解析的值（第 {idx + 1} 行，原始值: {sample!r}），"
                "请确认文件未被修改"
            )
        df["amount"] = parsed.fillna(0.0)

    # 微信"收/支"列：中性交易（充值/提现/转账等）记为 "/"，统一为"不计收支"
    if "income_or_expense" in df.columns:
        df["income_or_expense"] = df["income_or_expense"].replace({"/": "不计收支"})

    df = df.replace({pd.NA: None, np.nan: None, "nan": None, "NaT": None, "": None, "/": None})

    return df.to_dict(orient="records")
