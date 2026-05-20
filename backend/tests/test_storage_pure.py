"""storage.py 里几个纯函数的单测——不碰数据库。

注意:_parse_time / _fingerprint / previous_month 都是模块级私有函数,
测试时直接 import 用,改名要同步改这里。
"""
from datetime import datetime

from app.services.storage import _fingerprint, _parse_time


class TestParseTime:
    def test_iso_with_seconds(self):
        assert _parse_time("2026-05-20 18:30:00") == datetime(2026, 5, 20, 18, 30, 0)

    def test_iso_with_minutes_only(self):
        assert _parse_time("2026-05-20 18:30") == datetime(2026, 5, 20, 18, 30)

    def test_date_only(self):
        assert _parse_time("2026-05-20") == datetime(2026, 5, 20)

    def test_slash_separator(self):
        # 支付宝/微信偶尔出现 2026/05/20 这种格式
        assert _parse_time("2026/05/20 18:30:00") == datetime(2026, 5, 20, 18, 30, 0)

    def test_passthrough_datetime(self):
        dt = datetime(2026, 5, 20, 18, 30)
        assert _parse_time(dt) is dt

    def test_none(self):
        assert _parse_time(None) is None

    def test_empty_string(self):
        assert _parse_time("") is None
        assert _parse_time("   ") is None

    def test_garbage(self):
        assert _parse_time("not a date") is None

    def test_strips_whitespace(self):
        assert _parse_time("  2026-05-20 18:30:00  ") == datetime(2026, 5, 20, 18, 30, 0)


class TestFingerprint:
    def test_normalizes_amount_and_strips(self):
        ts = datetime(2026, 5, 20, 18, 30)
        fp = _fingerprint(
            {"amount": "12.345", "counterparty": "  美团  ", "product": " 外卖 "},
            ts,
        )
        # round 到两位、两侧 strip
        assert fp == ("2026-05-20T18:30:00", 12.35, "美团", "外卖")

    def test_handles_missing_fields(self):
        ts = datetime(2026, 5, 20)
        fp = _fingerprint({}, ts)
        assert fp == ("2026-05-20T00:00:00", 0.0, "", "")

    def test_deterministic(self):
        ts = datetime(2026, 1, 1)
        rec = {"amount": 9.99, "counterparty": "X", "product": "Y"}
        assert _fingerprint(rec, ts) == _fingerprint(rec, ts)


