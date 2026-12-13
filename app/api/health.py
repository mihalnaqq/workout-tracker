"""Проверка доступности процесса приложения."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["Состояние приложения"])


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/health", response_model=HealthResponse, summary="Проверить приложение")
async def health() -> HealthResponse:
    """Проверяет ответ приложения. Подключения к базам данных не проверяются."""
    return HealthResponse()
