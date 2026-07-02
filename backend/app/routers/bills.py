import logging
import re

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_session
from app.dependencies import get_current_user
from app.models.db_models import UserORM
from app.rate_limit import limiter
from app.services import storage
from app.services.csv_parser import parse_alipay_csv
from app.services.wechat_parser import parse_wechat_excel

logger = logging.getLogger(__name__)
router = APIRouter()

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5MB

_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def valid_month(month: str) -> str:
    if not _MONTH_RE.match(month or ""):
        raise HTTPException(status_code=400, detail="month 参数格式应为 YYYY-MM")
    return month


def _dispatch_parser(filename: str, content: bytes):
    name = (filename or "").lower()
    if name.endswith(".csv"):
        return parse_alipay_csv(content)
    if name.endswith(".xlsx") or name.endswith(".xls"):
        return parse_wechat_excel(content)
    raise HTTPException(status_code=400, detail="仅支持 CSV (支付宝) 或 XLSX (微信)")


async def _read_and_parse(file: UploadFile) -> list[dict]:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"文件超过 {MAX_UPLOAD_BYTES // 1024 // 1024}MB 限制",
            )
        chunks.append(chunk)
    content = b"".join(chunks)
    try:
        return _dispatch_parser(file.filename, content)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("解析账单失败 filename=%s size=%d", file.filename, len(content))
        raise HTTPException(
            status_code=422,
            detail="账单格式无法识别,请确认是支付宝原始 CSV 或微信原始 XLSX(未修改过表头)",
        ) from exc


@router.post("/parse")
@limiter.limit("20/minute")
async def parse_bill(
    request: Request,
    file: UploadFile = File(...),
    current_user: UserORM = Depends(get_current_user),
):
    """仅解析,不入库。用于即时预览。"""
    return {"records": await _read_and_parse(file)}


@router.post("/import")
@limiter.limit("20/minute")
async def import_bill(
    request: Request,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    current_user: UserORM = Depends(get_current_user),
):
    records = await _read_and_parse(file)
    try:
        stats = storage.import_records(session, records, current_user.id)
    except Exception as exc:
        logger.exception("入库失败 filename=%s", file.filename)
        raise HTTPException(status_code=500, detail="入库失败,请稍后重试") from exc
    return stats


@router.get("/months")
@limiter.limit("60/minute")
def list_months(
    request: Request,
    session: Session = Depends(get_session),
    current_user: UserORM = Depends(get_current_user),
):
    return {"months": storage.list_months(session, current_user.id)}


@router.get("/records")
@limiter.limit("60/minute")
def get_records_by_month(
    request: Request,
    month: str = Depends(valid_month),
    limit: int | None = None,
    offset: int = 0,
    session: Session = Depends(get_session),
    current_user: UserORM = Depends(get_current_user),
):
    if limit is not None and (limit < 1 or limit > 1000):
        raise HTTPException(status_code=400, detail="limit 取值范围 1-1000")
    if offset < 0:
        raise HTTPException(status_code=400, detail="offset 不能为负")
    records = storage.query_by_month(session, month, current_user.id, limit=limit, offset=offset)
    payload = {"month": month, "records": records}
    if limit is not None:
        payload["total"] = storage.count_by_month(session, month, current_user.id)
        payload["limit"] = limit
        payload["offset"] = offset
    return payload


@router.get("/summary")
@limiter.limit("60/minute")
def get_summary_by_month(
    request: Request,
    month: str = Depends(valid_month),
    session: Session = Depends(get_session),
    current_user: UserORM = Depends(get_current_user),
):
    return {"month": month, "summary": storage.compute_summary_db(session, month, current_user.id)}


class DeleteMonthResponse(BaseModel):
    deleted: int


@router.delete("/month/{month}", response_model=DeleteMonthResponse)
@limiter.limit("10/minute")
def delete_month_records(
    request: Request,
    month: str = Depends(valid_month),
    session: Session = Depends(get_session),
    current_user: UserORM = Depends(get_current_user),
):
    return {"deleted": storage.delete_month(session, month, current_user.id)}
