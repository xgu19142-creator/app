"""services/summary.py 的 compute_summary 测试。

这是前后端共用的权威聚合,改它要小心。
"""
from app.services.summary import ANALYSIS_EXCLUDED, compute_summary


def _rec(**kwargs):
    """构造账单记录的便捷函数。"""
    default = {
        "transaction_time": "2026-05-20T12:00:00",
        "income_or_expense": "支出",
        "amount": 10.0,
        "category": "餐饮",
    }
    default.update(kwargs)
    return default


class TestEmpty:
    def test_no_records(self):
        s = compute_summary([])
        assert s == {
            "total_expense": 0,
            "total_income": 0,
            "net": 0,
            "by_category": {},
            "record_count": 0,
            "date_range_start": None,
            "date_range_end": None,
        }


class TestBasicAggregation:
    def test_pure_expense(self):
        s = compute_summary([
            _rec(amount=12.5, category="餐饮"),
            _rec(amount=7.5, category="餐饮"),
            _rec(amount=30.0, category="交通"),
        ])
        assert s["total_expense"] == 50.0
        assert s["total_income"] == 0
        assert s["net"] == -50.0
        # 餐饮合并、降序
        assert list(s["by_category"].items()) == [("餐饮", 20.0), ("交通", 30.0)] or \
               list(s["by_category"].items()) == [("交通", 30.0), ("餐饮", 20.0)]
        # 交通 30 > 餐饮 20,降序应该交通在前
        assert list(s["by_category"].keys())[0] == "交通"

    def test_pure_income(self):
        s = compute_summary([
            _rec(income_or_expense="收入", amount=1000, category=None),
        ])
        assert s["total_income"] == 1000.0
        assert s["total_expense"] == 0
        assert s["net"] == 1000.0
        # 收入不进 by_category
        assert s["by_category"] == {}

    def test_mixed(self):
        s = compute_summary([
            _rec(income_or_expense="收入", amount=2000),
            _rec(income_or_expense="支出", amount=500, category="餐饮"),
            _rec(income_or_expense="不计收支", amount=100),
        ])
        assert s["total_income"] == 2000.0
        assert s["total_expense"] == 500.0
        assert s["net"] == 1500.0
        assert s["record_count"] == 3

    def test_floats_rounded_to_2(self):
        s = compute_summary([
            _rec(amount=0.1, category="A"),
            _rec(amount=0.2, category="A"),
        ])
        # 0.1 + 0.2 在浮点下是 0.30000...004,round 到 0.3
        assert s["total_expense"] == 0.3
        assert s["by_category"]["A"] == 0.3


class TestCategoryFallback:
    def test_missing_category_uses_ai_category(self):
        s = compute_summary([_rec(category=None, ai_category="智能识别·零食")])
        assert "智能识别·零食" in s["by_category"]

    def test_no_category_falls_to_uncategorized(self):
        s = compute_summary([_rec(category=None, ai_category=None)])
        assert "未分类" in s["by_category"]


class TestExclusion:
    def test_excludes_categories_from_total_and_by_category(self):
        s = compute_summary(
            [
                _rec(amount=100, category="餐饮"),
                _rec(amount=500, category="亲情卡消费"),
                _rec(amount=200, category="群收款"),
            ],
            exclude_categories=ANALYSIS_EXCLUDED,
        )
        # 亲情卡 + 群收款被排除,只剩 100
        assert s["total_expense"] == 100.0
        assert "亲情卡消费" not in s["by_category"]
        assert "群收款" not in s["by_category"]
        # 但 record_count 仍是 3(展示总记录数不受影响)
        assert s["record_count"] == 3

    def test_no_exclusion_by_default(self):
        s = compute_summary([
            _rec(amount=100, category="餐饮"),
            _rec(amount=500, category="亲情卡消费"),
        ])
        assert s["total_expense"] == 600.0
        assert "亲情卡消费" in s["by_category"]


class TestDateRange:
    def test_min_max_dates(self):
        s = compute_summary([
            _rec(transaction_time="2026-05-20T12:00:00"),
            _rec(transaction_time="2026-05-01T08:00:00"),
            _rec(transaction_time="2026-05-15T20:00:00"),
        ])
        assert s["date_range_start"] == "2026-05-01"
        assert s["date_range_end"] == "2026-05-20"

    def test_handles_missing_time(self):
        s = compute_summary([
            _rec(transaction_time=None),
        ])
        assert s["date_range_start"] is None
        assert s["date_range_end"] is None
