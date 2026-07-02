# ruff: noqa: E402
"""
独立测试脚本：用真实支付宝账单 CSV 验证 AI 输出质量。
不启动 FastAPI，直接复用 analysis.py 的 prompt 构造逻辑 + 调 DeepSeek。
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

sys.path.insert(0, str(Path(__file__).parent))
from app.routers.analysis import (
    _enrich_for_prompt,
    _top_transactions_by_category,
)
from app.services.summary import compute_summary
from app.services.csv_parser import parse_alipay_csv
from app.services.wechat_parser import parse_wechat_excel

BILLS_DIR = Path(__file__).parent.parent / "bills"
ALIPAY_BILL = BILLS_DIR / "支付宝交易明细(20260419-20260519).csv"
WECHAT_BILL = BILLS_DIR / "微信支付账单流水文件(20260512-20260519)_20260519214233(1).xlsx"


def load_records():
    """合并支付宝 + 微信账单。"""
    records = []
    if ALIPAY_BILL.exists():
        records += parse_alipay_csv(ALIPAY_BILL.read_bytes())
    if WECHAT_BILL.exists():
        records += parse_wechat_excel(WECHAT_BILL.read_bytes())
    return records


_UNUSED_FAKE_RECORDS = [
    # 餐饮（最大类）
    {"transaction_time": "2026-05-02 19:30:00", "category": "餐饮美食", "counterparty": "海底捞", "product": "火锅套餐", "income_or_expense": "支出", "amount": 358.0},
    {"transaction_time": "2026-05-05 12:15:00", "category": "餐饮美食", "counterparty": "美团外卖", "product": "麦当劳巨无霸套餐", "income_or_expense": "支出", "amount": 42.5},
    {"transaction_time": "2026-05-08 19:00:00", "category": "餐饮美食", "counterparty": "美团外卖", "product": "黄焖鸡米饭", "income_or_expense": "支出", "amount": 28.0},
    {"transaction_time": "2026-05-10 13:00:00", "category": "餐饮美食", "counterparty": "瑞幸咖啡", "product": "生椰拿铁×2", "income_or_expense": "支出", "amount": 32.0},
    {"transaction_time": "2026-05-12 20:00:00", "category": "餐饮美食", "counterparty": "西贝莜面村", "product": "晚餐两人", "income_or_expense": "支出", "amount": 186.0},
    {"transaction_time": "2026-05-15 12:30:00", "category": "餐饮美食", "counterparty": "美团外卖", "product": "黄焖鸡米饭", "income_or_expense": "支出", "amount": 28.0},
    {"transaction_time": "2026-05-18 19:00:00", "category": "餐饮美食", "counterparty": "美团外卖", "product": "肯德基疯狂星期四", "income_or_expense": "支出", "amount": 45.0},
    {"transaction_time": "2026-05-20 12:00:00", "category": "餐饮美食", "counterparty": "瑞幸咖啡", "product": "生椰拿铁×2", "income_or_expense": "支出", "amount": 32.0},
    {"transaction_time": "2026-05-22 19:30:00", "category": "餐饮美食", "counterparty": "美团外卖", "product": "麻辣烫", "income_or_expense": "支出", "amount": 35.0},
    {"transaction_time": "2026-05-25 20:00:00", "category": "餐饮美食", "counterparty": "海底捞", "product": "火锅", "income_or_expense": "支出", "amount": 268.0},
    {"transaction_time": "2026-05-28 12:00:00", "category": "餐饮美食", "counterparty": "瑞幸咖啡", "product": "生椰拿铁", "income_or_expense": "支出", "amount": 16.0},
    {"transaction_time": "2026-05-30 19:00:00", "category": "餐饮美食", "counterparty": "美团外卖", "product": "炸鸡可乐", "income_or_expense": "支出", "amount": 38.0},

    # 购物
    {"transaction_time": "2026-05-03 22:00:00", "category": "日用百货", "counterparty": "淘宝-某店铺", "product": "耳机", "income_or_expense": "支出", "amount": 268.0},
    {"transaction_time": "2026-05-09 14:00:00", "category": "日用百货", "counterparty": "京东", "product": "罗技鼠标", "income_or_expense": "支出", "amount": 199.0},
    {"transaction_time": "2026-05-14 23:00:00", "category": "日用百货", "counterparty": "淘宝-某店铺", "product": "T恤×2", "income_or_expense": "支出", "amount": 128.0},
    {"transaction_time": "2026-05-21 21:00:00", "category": "日用百货", "counterparty": "拼多多", "product": "数据线+充电器", "income_or_expense": "支出", "amount": 45.0},

    # 交通
    {"transaction_time": "2026-05-06 08:30:00", "category": "交通出行", "counterparty": "滴滴出行", "product": "快车", "income_or_expense": "支出", "amount": 28.0},
    {"transaction_time": "2026-05-11 22:00:00", "category": "交通出行", "counterparty": "滴滴出行", "product": "快车", "income_or_expense": "支出", "amount": 35.0},
    {"transaction_time": "2026-05-17 09:00:00", "category": "交通出行", "counterparty": "高德地图", "product": "打车", "income_or_expense": "支出", "amount": 22.0},
    {"transaction_time": "2026-05-23 18:00:00", "category": "交通出行", "counterparty": "滴滴出行", "product": "快车", "income_or_expense": "支出", "amount": 31.0},
    {"transaction_time": "2026-05-27 23:00:00", "category": "交通出行", "counterparty": "滴滴出行", "product": "夜间打车", "income_or_expense": "支出", "amount": 58.0},

    # 娱乐（游戏 + 视频会员 + KTV）
    {"transaction_time": "2026-05-04 23:00:00", "category": "休闲娱乐", "counterparty": "Steam", "product": "黑神话悟空 DLC", "income_or_expense": "支出", "amount": 128.0},
    {"transaction_time": "2026-05-07 20:00:00", "category": "休闲娱乐", "counterparty": "腾讯视频", "product": "VIP 季卡", "income_or_expense": "支出", "amount": 68.0},
    {"transaction_time": "2026-05-13 22:00:00", "category": "休闲娱乐", "counterparty": "网易云音乐", "product": "黑胶 VIP 月卡", "income_or_expense": "支出", "amount": 18.0},
    {"transaction_time": "2026-05-19 21:00:00", "category": "休闲娱乐", "counterparty": "魅 KTV", "product": "周末 3 小时包房", "income_or_expense": "支出", "amount": 220.0},
    {"transaction_time": "2026-05-26 20:00:00", "category": "休闲娱乐", "counterparty": "Steam", "product": "独立游戏", "income_or_expense": "支出", "amount": 58.0},

    # 学习
    {"transaction_time": "2026-05-01 10:00:00", "category": "教育培训", "counterparty": "得到 App", "product": "课程订阅", "income_or_expense": "支出", "amount": 99.0},
    {"transaction_time": "2026-05-16 15:00:00", "category": "教育培训", "counterparty": "当当网", "product": "技术书籍×2", "income_or_expense": "支出", "amount": 89.0},

    # 收入
    {"transaction_time": "2026-05-01 09:00:00", "category": "其他", "counterparty": "妈妈", "product": "生活费", "income_or_expense": "收入", "amount": 3000.0},
    {"transaction_time": "2026-05-15 10:00:00", "category": "其他", "counterparty": "某公司", "product": "兼职稿费", "income_or_expense": "收入", "amount": 800.0},
]


def build_prompt(records, budget=None, prev=None):
    summary = compute_summary(records)
    extra = _enrich_for_prompt(records)
    top_txns = _top_transactions_by_category(records)

    lines = [
        "你是一个直接、有洞察的个人财务顾问。基于以下真实数据给出可执行建议。",
        "",
        "【本月概况】",
        f"总收入 {summary['total_income']} 元，总支出 {summary['total_expense']} 元，净额 {summary['net']} 元",
        f"共 {summary['record_count']} 笔交易，覆盖 {extra['n_days']} 天，日均支出 {extra['daily_avg']} 元",
    ]
    if extra["largest"]:
        L = extra["largest"]
        desc = " - ".join(filter(None, [L["counterparty"], L["product"]])) or "无描述"
        lines.append(f"最大单笔支出：{L['amount']} 元（{desc}）")

    lines += ["", "【各类别支出（降序）】"]
    denom = summary["total_expense"] or 1
    for cat, amt in summary["by_category"].items():
        pct = round(amt / denom * 100, 1)
        lines.append(f"- {cat}：{amt} 元({pct}%)")

    lines += ["", "【Top 类别下的大额交易】"]
    for cat, items in top_txns.items():
        lines.append(f"- {cat}:")
        for it in items:
            desc = " - ".join(filter(None, [it["counterparty"], it["product"]])) or "无描述"
            lines.append(f"    · {it['amount']} 元 | {desc}")

    if budget:
        used_pct = round(summary["total_expense"] / budget * 100, 1) if budget > 0 else 0
        lines += ["", f"【预算】{budget} 元，已用 {used_pct}%"]

    lines += [
        "",
        "---",
        "请输出 ≤3 条具体行动建议。每条要求：",
        "1) 指向具体类别或具体商家/商品；",
        "2) 给出可量化的削减金额或调整方向；",
        "3) 每条不超过 2 句话，不要客套，不要泛泛而谈。",
    ]
    return "\n".join(lines)


def main():
    from openai import OpenAI

    api_key = os.getenv("AI_API_KEY")
    base_url = os.getenv("AI_BASE_URL")
    model = os.getenv("AI_MODEL")

    records = load_records()

    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print(f"  模型: {model}")
    print(f"  端点: {base_url}")
    print("  账单: 支付宝 + 微信合并")
    print(f"  数据: {len(records)} 笔交易")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n")

    prompt = build_prompt(records, budget=3000)
    print("【喂给模型的 Prompt】")
    print(prompt)
    print("\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n")

    client = OpenAI(api_key=api_key, base_url=base_url, timeout=60.0)
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    print("【AI 输出】")
    print(resp.choices[0].message.content)
    print()


if __name__ == "__main__":
    main()
