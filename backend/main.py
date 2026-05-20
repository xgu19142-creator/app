# load_dotenv() must run before any os.getenv() calls — E402 is intentional here
# ruff: noqa: E402
from dotenv import load_dotenv

load_dotenv()

import logging
import os
import sys
import time
import uuid
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.middleware.base import BaseHTTPMiddleware

from app.db import init_db
from app.rate_limit import limiter
from app.routers import analysis, bills, health

# 日志:错误细节落 app.log + stderr;前端只看脱敏文案
_log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=_log_level,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stderr),
        RotatingFileHandler("app.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"),
    ],
)


_req_log = logging.getLogger("app.request")


class _RequestLogMiddleware(BaseHTTPMiddleware):
    """每次 HTTP 请求记录 method / path / status / 耗时，并在响应头注入 X-Request-ID。"""

    async def dispatch(self, request, call_next):
        req_id = uuid.uuid4().hex[:8]
        t0 = time.monotonic()
        response = None
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            status = response.status_code if response else 500
            ms = round((time.monotonic() - t0) * 1000)
            # 健康检查轮询频繁，降到 DEBUG 避免淹没日志
            level = logging.DEBUG if request.url.path == "/api/health" else logging.INFO
            _req_log.log(level, "%s %s %d %dms rid=%s", request.method, request.url.path, status, ms, req_id)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # 启动时建表(幂等)。放在 lifespan 里方便单测注入 in-memory engine。
    init_db()
    yield


app = FastAPI(
    title="Finance Analyzer API",
    version="0.2.0",
    lifespan=lifespan,
)

# 限流:in-memory bucket,单机够用;部署多副本时换 Redis backend
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# 本地开发默认允许，生产环境通过 FRONTEND_URL 环境变量注入 Vercel 地址
_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
_frontend_url = os.getenv("FRONTEND_URL", "")
if _frontend_url:
    _origins.append(_frontend_url.rstrip("/"))

# 默认放行常见私有网段(RFC1918)。校园网/公司网段不同时通过 CORS_LAN_REGEX 覆盖
_DEFAULT_LAN_REGEX = (
    r"^http://(192\.168|10|172\.(1[6-9]|2\d|3[0-1]))(\.\d{1,3}){2}:3000$"
)
_lan_regex = os.getenv("CORS_LAN_REGEX", _DEFAULT_LAN_REGEX)

app.add_middleware(_RequestLogMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_origin_regex=_lan_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(bills.router, prefix="/api/bills", tags=["bills"])
app.include_router(analysis.router, prefix="/api/analysis", tags=["analysis"])
