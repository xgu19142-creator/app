import io
from typing import Any

import pandas as pd

from app.services._parser_utils import clean_nan, infer_category, rename_columns, strip_string_columns, validate_and_parse_amount


def _find_header_row(content: str) -> int:
    for i, line in enumerate(content.splitlines()):
        if "交易时间" in line or "Transaction Time" in line:
            return i
    raise ValueError("找不到支付宝CSV表头行，请确认文件格式正确")


def parse_alipay_csv(file_bytes: bytes) -> list[dict[str, Any]]:
    # 支付宝导出文件编码为 GBK；UTF-8 作为备选；两者都失败则拒绝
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
    csv_body = "\n".join(content.splitlines()[header_row:])

    df = pd.read_csv(io.StringIO(csv_body), dtype=str)
    df.columns = [c.strip() for c in df.columns]

    # 删除支付宝表头末尾逗号造成的空列（Unnamed: N）
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]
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
    rename_columns(df, column_map)

    # 清理订单号末尾的制表符（支付宝故意加 \t 防止 Excel 把长数字识别为科学计数法）
    for col in ("order_id", "merchant_order_id"):
        if col in df.columns:
            df[col] = df[col].astype(str).str.rstrip("\t").str.strip()

    strip_string_columns(df)

    if "amount" in df.columns:
        validate_and_parse_amount(df)

    df = clean_nan(df)
    records = df.to_dict(orient="records")

    for r in records:
        cat = r.get("category")
        # 亲情卡：支付宝把它归到"亲友代付"，实际是自己的消费
        if cat == "亲友代付" and "亲情卡" in (r.get("product") or ""):
            r["category"] = "亲情卡消费"
        # category 为 null 时用关键字兜底推断
        elif cat is None:
            inferred = infer_category(r.get("counterparty"), r.get("product"))
            if inferred:
                r["category"] = inferred

    return records
