"""
共享 pytest fixtures。

test_engine / db_session / client 均为 function-scoped：
每个测试函数得到一个全新的 in-memory SQLite，天然隔离，无需手动清表。
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_session


@pytest.fixture()
def test_engine():
    """每个测试独立的 in-memory SQLite，自动建表。"""
    from app.models import db_models  # noqa: F401 — register ORM models

    # StaticPool: all connections reuse the same underlying SQLite connection.
    # Without this, each new connection gets a fresh empty in-memory DB, so
    # create_all() and the test session would see different databases.
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(test_engine):
    Session = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    session = Session()
    yield session
    session.rollback()
    session.close()


@pytest.fixture()
def client(db_session):
    """FastAPI TestClient，get_session 指向 in-memory test DB。

    不使用 `with TestClient(app)` 上下文管理器 → lifespan 不触发 →
    init_db() 不运行 → 不会碰真实 DB 文件。
    """
    from main import app

    def _override():
        yield db_session

    app.dependency_overrides[get_session] = _override
    c = TestClient(app, raise_server_exceptions=False)
    yield c
    app.dependency_overrides.pop(get_session, None)
