from dotenv import load_dotenv
load_dotenv()

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import bills, analysis, health

app = FastAPI(
    title="Finance Analyzer API",
    version="0.1.0",
)

# 本地开发默认允许，生产环境通过 FRONTEND_URL 环境变量注入 Vercel 地址
_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
_frontend_url = os.getenv("FRONTEND_URL", "")
if _frontend_url:
    _origins.append(_frontend_url.rstrip("/"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_origin_regex=r"^http://(192\.168|10|172\.(1[6-9]|2\d|3[0-1]))(\.\d{1,3}){2}:3000$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(bills.router, prefix="/api/bills", tags=["bills"])
app.include_router(analysis.router, prefix="/api/analysis", tags=["analysis"])
