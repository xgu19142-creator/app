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

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.middleware.base import BaseHTTPMiddleware

from app.db import init_db
from app.rate_limit import limiter
from app.routers import analysis, bills, health
from app.routers import auth

# 云部署只输出 stdout（平台负责收集）；本地开发可设 LOG_FILE=app.log 同时落文件
_log_level = os.getenv("LOG_LEVEL", "INFO").upper()
_handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
if _log_file := os.getenv("LOG_FILE"):
    from logging.handlers import RotatingFileHandler
    _handlers.append(RotatingFileHandler(_log_file, maxBytes=2_000_000, backupCount=3, encoding="utf-8"))
logging.basicConfig(
    level=_log_level,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    handlers=_handlers,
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
    _secret = os.getenv("SECRET_KEY", "")
    if not _secret or _secret.startswith("CHANGE_ME"):
        raise RuntimeError(
            "SECRET_KEY 未设置或使用了默认占位符，请在 .env / Secret 中配置随机密钥。"
            " 生成命令: python -c \"import secrets; print(secrets.token_hex(32))\""
        )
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

# 生产部署：FRONTEND_URL 设为前端公网域名（如 https://xxx.cloud.sealos.io）
# 多个域名用逗号分隔：FRONTEND_URL=https://a.com,https://b.com
_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
for _url in os.getenv("FRONTEND_URL", "").split(","):
    if _url := _url.strip().rstrip("/"):
        _origins.append(_url)

# CORS_ORIGIN_REGEX 可用于通配：如 Sealos 的 *.cloud.sealos.io
# 默认同时放行常见私有网段(RFC1918)，方便局域网访问
_DEFAULT_LAN_REGEX = (
    r"^http://(192\.168|10|172\.(1[6-9]|2\d|3[0-1]))(\.\d{1,3}){2}:3000$"
)
_lan_regex = os.getenv("CORS_ORIGIN_REGEX", _DEFAULT_LAN_REGEX)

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
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(bills.router, prefix="/api/bills", tags=["bills"])
app.include_router(analysis.router, prefix="/api/analysis", tags=["analysis"])
