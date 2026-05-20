import io
from typing import Any

import numpy as np
import pandas as pd


# 支付宝CSV前几行是说明文字，实际表头从第几行开始需要动态探测
def _find_header_row(content: str) -> int:
    for i, line in enumerate(content.splitlines()):
        if "交易时间" in line or "Transaction Time" in line:
            return i
    raise ValueError("找不到支付宝CSV表头行，请确认文件格式正确")


def parse_alipay_csv(file_bytes: bytes) -> list[dict[str, Any]]:
    # 支付宝导出文件编码为 GBK；UTF-8 作为备选；两者都失败则拒绝，不用 errors="replace" 静默损坏数据
    try:
        content = file_bytes.decode("gbk")
    except UnicodeDecodeError:
        try:
            content = file_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(
                "文件编码无法识别（既非 GBK 也非 UTF-8），请在 Excel 中另存为 UTF-8 CSV 后重试"
            ) from exc

    header_row = _find_header_row(content)
    lines = content.splitlines()
    csv_body = "\n".join(lines[header_row:])

    df = pd.read_csv(io.StringIO(csv_body), dtype=str)
    df.columns = [c.strip() for c in df.columns]

    # 删除支付宝表头末尾逗号造成的空列（Unnamed: N）
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]

    # 删除全空行（支付宝CSV末尾有汇总行）
    df.dropna(how="all", inplace=True)
    # 过滤掉末尾的汇总/说明行（"---" 分隔线）
    df = df[~df.iloc[:, 0].astype(str).str.startswith("-", na=True)]

    column_map = {
        "交易时间": "transaction_time",
        "交易分类": "category",
        "交易对方": "counterparty",
        "对方账号": "counterparty_account",
        "商品说明": "product",
        "收/支": "income_or_expense",
        "金额": "amount",
        "收/付款方式": "payment_method",
        "交易状态": "status",
        "交易订单号": "order_id",
        "商家订单号": "merchant_order_id",
        "备注": "note",
    }
    df.rename(columns={k: v for k, v in column_map.items() if k in df.columns}, inplace=True)

    # 清理订单号末尾的制表符（支付宝故意加 \t 防止 Excel 把长数字识别为科学计数法）
    for col in ("order_id", "merchant_order_id"):
        if col in df.columns:
            df[col] = df[col].astype(str).str.rstrip("\t").str.strip()

    # 清理两侧空白
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()

    if "amount" in df.columns:
        parsed = pd.to_numeric(df["amount"], errors="coerce")
        # 非空且非 nan 字符串解析失败 → 说明格式异常，拒绝而不是静默置 0
        clean = df["amount"].astype(str).str.strip()
        bad_mask = parsed.isna() & ~clean.isin(["", "nan", "None", "NaN"])
        if bad_mask.any():
            idx = int(bad_mask.idxmax())
            sample = df.loc[idx, "amount"]
            raise ValueError(
                f"金额列存在无法解析的值（第 {idx + 1} 行，原始值: {sample!r}），"
                "请确认文件未被修改"
            )
        df["amount"] = parsed.fillna(0.0)

    # NaN → None（否则 JSON 序列化会输出 NaN，浏览器 fetch 解析会失败）
    df = df.replace({np.nan: None, "nan": None, "": None})

    records = df.to_dict(orient="records")

    # 亲情卡：支付宝把它归到"亲友代付"，但实际是自己的消费（妈妈的卡替自己付）
    # 真正商家信息丢失（在妈妈账单里），这里只能把分类改成"亲情卡消费"避免被当成"代付他人"
    for r in records:
        if r.get("category") == "亲友代付" and "亲情卡" in (r.get("product") or ""):
            r["category"] = "亲情卡消费"

    return records
