"""支付宝 CSV / 微信 XLSX 表头探测函数测试。

这两个解析器的鲁棒性命门:表头行位置不固定,中英文表头都要识别。
"""
import pandas as pd
import pytest

from app.services.csv_parser import _find_header_row as find_csv_header
from app.services.wechat_parser import _find_header_row as find_xlsx_header


class TestCsvHeader:
    def test_alipay_typical(self):
        content = (
            "------支付宝账单明细------\n"
            "账号:foo@bar.com\n"
            "起始日期:2026-05-01\n"
            "交易时间,交易分类,交易对方,商品说明,收/支,金额\n"
            "2026-05-20 18:30:00,餐饮,美团,外卖,支出,28.5\n"
        )
        assert find_csv_header(content) == 3

    def test_english_header(self):
        content = "Some note\nTransaction Time,Amount\n2026-05-20,10\n"
        assert find_csv_header(content) == 1

    def test_header_on_first_line(self):
        content = "交易时间,金额\n2026-05-20,10\n"
        assert find_csv_header(content) == 0

    def test_raises_when_no_header(self):
        content = "完全没有表头\n仅说明文本\n"
        with pytest.raises(ValueError, match="找不到"):
            find_csv_header(content)

    def test_empty_content_raises(self):
        with pytest.raises(ValueError):
            find_csv_header("")


class TestWechatHeader:
    def test_typical(self):
        # 微信前 16 行是元信息,第 17 行才是表头
        rows = [["微信支付账单明细"]] * 16
        rows.append(["交易时间", "交易类型", "交易对方", "金额(元)"])
        rows.append(["2026-05-20 18:30:00", "餐饮", "美团", "28.5"])
        df = pd.DataFrame(rows)
        assert find_xlsx_header(df) == 16

    def test_header_on_first_row(self):
        df = pd.DataFrame([
            ["交易时间", "金额(元)"],
            ["2026-05-20", "10"],
        ])
        assert find_xlsx_header(df) == 0

    def test_raises_when_no_header(self):
        df = pd.DataFrame([
            ["完全没有", "表头行"],
            ["仅说明", "文本"],
        ])
        with pytest.raises(ValueError, match="找不到"):
            find_xlsx_header(df)
