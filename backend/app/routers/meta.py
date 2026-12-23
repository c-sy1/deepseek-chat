"""元数据路由：健康检查与模型目录。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user
from ..model_catalog import get_model_catalog
from ..models import User
from ..schemas import HealthOut, ModelOut

router = APIRouter(tags=["meta"])


@router.get("/health", response_model=HealthOut)
def health(db: Session = Depends(get_db)):
    settings = get_settings()
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "error",
                "database": "unavailable",
                "mock": settings.deepseek_mock,
                "version": settings.app_version,
            },
        )
    return HealthOut(
        status="ok",
        database="ok",
        mock=settings.deepseek_mock,
        version=settings.app_version,
    )


@router.get("/models", response_model=list[ModelOut])
def list_models(_: User = Depends(get_current_user)) -> list[dict]:
    return [spec.to_dict() for spec in get_model_catalog()]
