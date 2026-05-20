import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_session

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health")
def health_check(request: Request, session: Session = Depends(get_session)):
    """轻量连通性检查:除返回 app 版本外,顺手 ping 一下 DB。

    DB 异常时 503,让前端 apiOnline=false 触发"离线 · 点此重连"提示。
    """
    try:
        # 查 bill_records 表而非 SELECT 1：若表不存在（迁移未跑）也能感知
        session.execute(text("SELECT COUNT(*) FROM bill_records"))
    except Exception as exc:
        logger.exception("健康检查 DB 探测失败")
        raise HTTPException(status_code=503, detail="数据库不可用") from exc
    return {"status": "ok", "version": request.app.version}
