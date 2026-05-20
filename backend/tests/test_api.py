"""API 集成测试。

使用 conftest.py 里的 client fixture（in-memory SQLite，每个测试独立 DB）。
覆盖：健康检查、账单导入、月份列表、记录查询、汇总、删除、校验错误。
"""
import io

import pytest

# ── 测试数据 ───────────────────────────────────────────────────────────────────

# 最小合法 CSV：3 条记录，2 笔支出 + 1 笔收入
_CSV_3 = (
    "交易时间,交易分类,交易对方,商品说明,收/支,金额,"
    "收/付款方式,交易状态,交易订单号,商家订单号,备注\n"
    "2026-05-20 18:30:00,餐饮,美团,外卖,支出,28.50,余额,成功,ORDER001,,\n"
    "2026-05-19 12:00:00,超市,盒马,零食,支出,56.00,招商,成功,ORDER002,,\n"
    "2026-05-18 20:00:00,转账,公司,月薪,收入,5000.00,余额,成功,ORDER003,,\n"
).encode("utf-8")


def _upload(content: bytes, name: str = "bill.csv"):
    return {"file": (name, io.BytesIO(content), "text/csv")}


# ── 健康检查 ───────────────────────────────────────────────────────────────────

class TestHealth:
    def test_returns_ok(self, client):
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


# ── 账单导入 ───────────────────────────────────────────────────────────────────

class TestImport:
    def test_import_csv_returns_counts(self, client):
        r = client.post("/api/bills/import", files=_upload(_CSV_3))
        assert r.status_code == 200
        data = r.json()
        assert data["inserted"] == 3
        assert data["skipped"] == 0
        assert data["months"] == ["2026-05"]

    def test_import_same_file_twice_deduplicates(self, client):
        client.post("/api/bills/import", files=_upload(_CSV_3))
        r2 = client.post("/api/bills/import", files=_upload(_CSV_3))
        assert r2.status_code == 200
        assert r2.json()["inserted"] == 0
        assert r2.json()["skipped"] == 3

    def test_import_unsupported_extension_returns_400(self, client):
        r = client.post("/api/bills/import", files=_upload(b"hello", "bill.txt"))
        assert r.status_code == 400

    def test_import_file_too_large_returns_413(self, client):
        big = b"x" * (5 * 1024 * 1024 + 1)
        r = client.post("/api/bills/import", files=_upload(big))
        assert r.status_code == 413

    def test_import_bad_csv_returns_422(self, client):
        r = client.post("/api/bills/import", files=_upload(b"not,a,valid,bill\n1,2,3,4"))
        assert r.status_code == 422


# ── 月份列表 ───────────────────────────────────────────────────────────────────

class TestMonths:
    def test_empty_db_returns_empty_list(self, client):
        r = client.get("/api/bills/months")
        assert r.status_code == 200
        assert r.json()["months"] == []

    def test_after_import_shows_month(self, client):
        client.post("/api/bills/import", files=_upload(_CSV_3))
        r = client.get("/api/bills/months")
        months = r.json()["months"]
        assert len(months) == 1
        assert months[0]["month"] == "2026-05"
        assert months[0]["count"] == 3


# ── 记录查询 ───────────────────────────────────────────────────────────────────

class TestRecords:
    def test_invalid_month_format_returns_400(self, client):
        r = client.get("/api/bills/records?month=2026-13")
        assert r.status_code == 400

    def test_invalid_month_alpha_returns_400(self, client):
        r = client.get("/api/bills/records?month=abc")
        assert r.status_code == 400

    def test_missing_month_returns_422(self, client):
        r = client.get("/api/bills/records")
        assert r.status_code == 422

    def test_empty_month_returns_empty_records(self, client):
        r = client.get("/api/bills/records?month=2020-01")
        assert r.status_code == 200
        assert r.json()["records"] == []

    def test_after_import_returns_all_records(self, client):
        client.post("/api/bills/import", files=_upload(_CSV_3))
        r = client.get("/api/bills/records?month=2026-05")
        assert r.status_code == 200
        records = r.json()["records"]
        assert len(records) == 3

    def test_pagination_limit(self, client):
        client.post("/api/bills/import", files=_upload(_CSV_3))
        r = client.get("/api/bills/records?month=2026-05&limit=2")
        assert r.status_code == 200
        data = r.json()
        assert len(data["records"]) == 2
        assert data["total"] == 3
        assert data["limit"] == 2
        assert data["offset"] == 0

    def test_limit_out_of_range_returns_400(self, client):
        r = client.get("/api/bills/records?month=2026-05&limit=9999")
        assert r.status_code == 400


# ── 汇总 ───────────────────────────────────────────────────────────────────────

class TestSummary:
    def test_summary_aggregation(self, client):
        client.post("/api/bills/import", files=_upload(_CSV_3))
        r = client.get("/api/bills/summary?month=2026-05")
        assert r.status_code == 200
        s = r.json()["summary"]
        assert s["total_expense"] == pytest.approx(84.5)
        assert s["total_income"] == pytest.approx(5000.0)
        assert s["record_count"] == 3

    def test_summary_empty_month(self, client):
        r = client.get("/api/bills/summary?month=2020-01")
        assert r.status_code == 200
        s = r.json()["summary"]
        assert s["total_expense"] == 0
        assert s["record_count"] == 0


# ── 删除 ───────────────────────────────────────────────────────────────────────

class TestDelete:
    def test_delete_month(self, client):
        client.post("/api/bills/import", files=_upload(_CSV_3))
        r = client.delete("/api/bills/month/2026-05")
        assert r.status_code == 200
        assert r.json()["deleted"] == 3

    def test_delete_nonexistent_month_returns_zero(self, client):
        r = client.delete("/api/bills/month/2020-01")
        assert r.status_code == 200
        assert r.json()["deleted"] == 0

    def test_records_gone_after_delete(self, client):
        client.post("/api/bills/import", files=_upload(_CSV_3))
        client.delete("/api/bills/month/2026-05")
        r = client.get("/api/bills/records?month=2026-05")
        assert r.json()["records"] == []
