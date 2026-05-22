"""账单解析器共用工具函数。"""
from __future__ import annotations

import numpy as np
import pandas as pd

# 关键字 → 分类映射（顺序优先，首次匹配生效）
# 匹配范围：交易对方 + 商品说明，不区分大小写
_KEYWORD_RULES: list[tuple[str, str]] = [
    # 娱乐游戏
    ("王者荣耀", "娱乐游戏"),
    ("腾讯天游", "娱乐游戏"),
    ("网易游戏", "娱乐游戏"),
    ("steam", "娱乐游戏"),
    ("链动小铺", "娱乐游戏"),
    ("游戏", "娱乐游戏"),
    ("点券", "娱乐游戏"),
    # 文化休闲
    ("哔哩哔哩", "文化休闲"),
    ("bilibili", "文化休闲"),
    ("爱奇艺", "文化休闲"),
    ("优酷", "文化休闲"),
    ("腾讯视频", "文化休闲"),
    ("抖音", "文化休闲"),
    ("网易云音乐", "文化休闲"),
    ("spotify", "文化休闲"),
    # 网络购物
    ("拼多多", "网络购物"),
    ("淘宝", "网络购物"),
    ("京东", "网络购物"),
    ("天猫", "网络购物"),
    ("唯品会", "网络购物"),
    ("当当", "网络购物"),
    ("闲鱼", "网络购物"),
    # 餐饮美食
    ("美团", "餐饮美食"),
    ("饿了么", "餐饮美食"),
    ("肯德基", "餐饮美食"),
    ("麦当劳", "餐饮美食"),
    ("星巴克", "餐饮美食"),
    ("瑞幸", "餐饮美食"),
    ("海底捞", "餐饮美食"),
    # 交通出行
    ("滴滴", "交通出行"),
    ("高德", "交通出行"),
    ("摩拜", "交通出行"),
    ("哈啰", "交通出行"),
    ("青桔", "交通出行"),
    ("铁路", "交通出行"),
    ("航空", "交通出行"),
    ("机场", "交通出行"),
    # 教育校园
    ("一卡通", "教育校园"),
    ("缴网费", "教育校园"),
    ("网费", "教育校园"),
    ("大学", "教育校园"),
    ("高校", "教育校园"),
    ("学院", "教育校园"),
    ("学校", "教育校园"),
    # 充值缴费
    ("话费", "充值缴费"),
    ("手机充值", "充值缴费"),
    ("联通", "充值缴费"),
    ("电信", "充值缴费"),
    ("移动", "充值缴费"),
    ("水电", "充值缴费"),
    ("燃气", "充值缴费"),
    # 医疗健康
    ("医院", "医疗健康"),
    ("药店", "医疗健康"),
    ("诊所", "医疗健康"),
    ("药房", "医疗健康"),
]


def infer_category(counterparty: str | None, product: str | None) -> str | None:
    """根据交易对方和商品说明关键字推断分类，无法推断时返回 None。"""
    text = f"{counterparty or ''} {product or ''}".lower()
    for keyword, category in _KEYWORD_RULES:
        if keyword.lower() in text:
            return category
    return None


def rename_columns(df: pd.DataFrame, column_map: dict[str, str]) -> None:
    df.rename(columns={k: v for k, v in column_map.items() if k in df.columns}, inplace=True)


def strip_string_columns(df: pd.DataFrame) -> None:
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()


def validate_and_parse_amount(df: pd.DataFrame, col: str = "amount") -> None:
    """原地将金额列转为 float；发现无法解析的非空值时抛 ValueError。"""
    parsed = pd.to_numeric(df[col], errors="coerce")
    clean = df[col].astype(str).str.strip()
    bad_mask = parsed.isna() & ~clean.isin(["", "nan", "None", "NaN"])
    if bad_mask.any():
        idx = int(bad_mask.idxmax())
        sample = df.loc[idx, col]
        raise ValueError(
            f"金额列存在无法解析的值（第 {idx + 1} 行，原始值: {sample!r}），"
            "请确认文件未被修改"
        )
    empty_idx = df.index[parsed.isna()]
    if not empty_idx.empty:
        df.drop(index=empty_idx, inplace=True)
        parsed = parsed.dropna()
    df[col] = parsed


def clean_nan(df: pd.DataFrame, extra: dict | None = None) -> pd.DataFrame:
    """将常见 NaN 表示统一替换为 None（JSON 安全）。extra 传入额外的替换规则。"""
    replacements: dict = {np.nan: None, "nan": None, "NaN": None, "": None}
    if extra:
        replacements.update(extra)
    return df.replace(replacements)
