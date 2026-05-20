"""支付宝 CSV 解析器测试。

覆盖：编码探测、金额验证、表头偏移、脏数据清洗、亲情卡分类修正。
"""
import pytest

from app.services.csv_parser import parse_alipay_csv

# 最小合法表头
_HEADER = (
    "交易时间,交易分类,交易对方,商品说明,收/支,金额,"
    "收/付款方式,交易状态,交易订单号,商家订单号,备注"
)


def _csv(rows: list[str], preamble: list[str] | None = None) -> bytes:
    lines = (preamble or []) + [_HEADER] + rows
    return "\n".join(lines).encode("utf-8")


# ── 基础解析 ─────────────────────────────────────────────────────────────────

class TestParseBasic:
    def test_single_expense_row(self):
        records = parse_alipay_csv(
            _csv(["2026-05-20 18:30:00,餐饮,美团,外卖,支出,28.50,余额,成功,ORDER001,,"])
        )
        assert len(records) == 1
        r = records[0]
        assert r["transaction_time"] == "2026-05-20 18:30:00"
        assert r["income_or_expense"] == "支出"
        assert float(r["amount"]) == 28.50
        assert r["category"] == "餐饮"
        assert r["counterparty"] == "美团"

    def test_income_row(self):
        records = parse_alipay_csv(
            _csv(["2026-05-18 20:00:00,转账,张三,月薪,收入,5000.00,余额,成功,ORDER003,,"])
        )
        assert records[0]["income_or_expense"] == "收入"
        assert float(records[0]["amount"]) == 5000.0

    def test_preamble_lines_skipped(self):
        records = parse_alipay_csv(
            _csv(
                ["2026-05-20 18:30:00,餐饮,美团,外卖,支出,28.50,余额,成功,ORDER001,,"],
                preamble=["------支付宝账单明细------", "账号:foo@bar.com"],
            )
        )
        assert len(records) == 1

    def test_trailing_tab_stripped_from_order_id(self):
        # 支付宝为防 Excel 科学计数法在订单号后加 \t
        records = parse_alipay_csv(
            _csv(["2026-05-20 18:30:00,餐饮,美团,外卖,支出,28.50,余额,成功,ORDER001\t,,"])
        )
        assert records[0]["order_id"] == "ORDER001"

    def test_summary_separator_rows_stripped(self):
        # 账单末尾有 "---..." 分隔行，应被过滤
        records = parse_alipay_csv(
            _csv([
                "2026-05-20 18:30:00,餐饮,美团,外卖,支出,28.50,余额,成功,ORDER001,,",
                "----------------------------",
            ])
        )
        assert len(records) == 1

    def test_empty_string_fields_become_none(self):
        records = parse_alipay_csv(
            _csv(["2026-05-20 18:30:00,,美团,,支出,28.50,,成功,ORDER001,,"])
        )
        assert records[0]["category"] is None
        assert records[0]["product"] is None

    def test_multiple_rows(self):
        records = parse_alipay_csv(
            _csv([
                "2026-05-20 18:30:00,餐饮,美团,外卖,支出,28.50,余额,成功,ORDER001,,",
                "2026-05-19 12:00:00,超市,盒马,零食,支出,56.00,招商,成功,ORDER002,,",
            ])
        )
        assert len(records) == 2


# ── 编码探测 ──────────────────────────────────────────────────────────────────

class TestEncoding:
    def test_utf8_accepted(self):
        records = parse_alipay_csv(
            _csv(["2026-05-20 18:30:00,餐饮,美团,外卖,支出,28.50,余额,成功,ORDER001,,"])
        )
        assert len(records) == 1

    def test_gbk_accepted(self):
        row = "2026-05-20 18:30:00,餐饮,美团,外卖,支出,28.50,余额,成功,ORDER001,,"
        csv_gbk = (_HEADER + "\n" + row).encode("gbk")
        records = parse_alipay_csv(csv_gbk)
        assert len(records) == 1
        assert records[0]["counterparty"] == "美团"

    def test_unknown_encoding_raises(self):
        # \x80 不是合法 GBK 首字节，也不是合法 UTF-8 字节
        bad = b"\x80\x81\x82 definitely not valid"
        with pytest.raises(ValueError, match="编码"):
            parse_alipay_csv(bad)


# ── 金额验证 ──────────────────────────────────────────────────────────────────

class TestAmountValidation:
    def test_non_numeric_amount_raises(self):
        csv = _csv(["2026-05-20 18:30:00,餐饮,美团,外卖,支出,INVALID,余额,成功,ORDER001,,"])
        with pytest.raises(ValueError, match="金额"):
            parse_alipay_csv(csv)

    def test_empty_amount_becomes_zero(self):
        # 偶有"不计收支"行金额为空
        csv = _csv(["2026-05-20 18:30:00,,美团,,不计收支,,余额,成功,ORDER001,,"])
        records = parse_alipay_csv(csv)
        assert float(records[0]["amount"]) == 0.0


# ── 分类修正 ──────────────────────────────────────────────────────────────────

class TestCategoryFix:
    def test_qinqingka_category_corrected(self):
        csv = _csv([
            "2026-05-20 18:30:00,亲友代付,妈妈,亲情卡支付200元,支出,200.00,余额,成功,ORDER001,,"
        ])
        records = parse_alipay_csv(csv)
        assert records[0]["category"] == "亲情卡消费"

    def test_regular_category_unchanged(self):
        csv = _csv(["2026-05-20 18:30:00,餐饮,美团,外卖,支出,28.50,余额,成功,ORDER001,,"])
        records = parse_alipay_csv(csv)
        assert records[0]["category"] == "餐饮"

    def test_qinyoudaifu_without_qinqingka_unchanged(self):
        # "亲友代付"但商品说明不含"亲情卡"→ 不改
        csv = _csv([
            "2026-05-20 18:30:00,亲友代付,老爸,代付餐费,支出,50.00,余额,成功,ORDER001,,"
        ])
        records = parse_alipay_csv(csv)
        assert records[0]["category"] == "亲友代付"
