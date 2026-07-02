"""SQLite + SQLAlchemy 持久化基础设施。

数据库文件默认放在 backend/data/finance.db,可通过 DATABASE_URL 环境变量覆盖。
进程内单 engine,多 session 短事务。
"""
from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_DATA_DIR.mkdir(exist_ok=True)
_DEFAULT_DB = _DATA_DIR / "finance.db"

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{_DEFAULT_DB.as_posix()}")

# check_same_thread=False: FastAPI 在不同线程间复用 session,SQLite 默认不允许
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=_connect_args, future=True)

if DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_wal(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA journal_mode=WAL")
        dbapi_conn.execute("PRAGMA synchronous=NORMAL")

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_session():
    """FastAPI Depends 用。每请求一个 session,结束自动关闭。"""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def init_db() -> None:
    """启动时建表/跑迁移。

    有 alembic.ini（生产/开发）→ alembic upgrade head，支持字段演进。
    无 alembic.ini（单测 in-memory SQLite）→ create_all 直接建表。
    """
    from app.models import db_models  # noqa: F401

    alembic_ini = Path(__file__).resolve().parent.parent / "alembic.ini"
    if alembic_ini.exists():
        try:
            from alembic import command
            from alembic.config import Config

            cfg = Config(str(alembic_ini))
            command.upgrade(cfg, "head")
            return
        except Exception:
            import logging
            logging.getLogger(__name__).warning(
                "Alembic migration failed, falling back to create_all", exc_info=True
            )

    Base.metadata.create_all(engine)
