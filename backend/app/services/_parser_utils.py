"""账单解析器共用工具函数。"""
from __future__ import annotations

import numpy as np
import pandas as pd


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
    df[col] = parsed.fillna(0.0)


def clean_nan(df: pd.DataFrame, extra: dict | None = None) -> pd.DataFrame:
    """将常见 NaN 表示统一替换为 None（JSON 安全）。extra 传入额外的替换规则。"""
    replacements: dict = {np.nan: None, "nan": None, "NaN": None, "": None}
    if extra:
        replacements.update(extra)
    return df.replace(replacements)
