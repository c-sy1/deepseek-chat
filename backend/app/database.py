"""数据库引擎、会话工厂与初始化。"""
from __future__ import annotations

import logging
import time
from collections.abc import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_is_sqlite = settings.database_url.startswith("sqlite")
_engine_kwargs: dict = {"pool_pre_ping": True, "future": True}

if _is_sqlite:
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
    if ":memory:" in settings.database_url:
        from sqlalchemy.pool import StaticPool

        _engine_kwargs["poolclass"] = StaticPool
else:
    _engine_kwargs.update(pool_recycle=3600, pool_size=10, max_overflow=20)

engine = create_engine(settings.database_url, **_engine_kwargs)

if _is_sqlite:

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:  # pragma: no cover - 驱动回调
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """建表（幂等）。导入 models 以确保所有映射已注册。"""
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def wait_for_db() -> None:
    """等待数据库就绪并建表；容器启动时数据库可能尚未完成初始化。"""
    last_error: Exception | None = None
    for attempt in range(1, settings.db_connect_retries + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            init_db()
            logger.info("数据库已就绪")
            return
        except Exception as exc:  # noqa: BLE001 - 启动阶段需要捕获所有连接异常并重试
            last_error = exc
            logger.warning(
                "数据库尚未就绪（第 %s/%s 次尝试）：%s",
                attempt,
                settings.db_connect_retries,
                exc.__class__.__name__,
            )
            time.sleep(settings.db_connect_interval_seconds)
    raise RuntimeError("数据库连接失败，已达到最大重试次数") from last_error
