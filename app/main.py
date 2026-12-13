"""Точка входа ASGI-приложения."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.health import router as health_router
from app.config import get_settings
from app.migrate import apply_migrations

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = app.state.settings
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    apply_migrations(settings)
    logger.info("Приложение запущено")
    yield
    logger.info("Приложение остановлено")


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        description="Учебный проект: журнал тренировок и аналитика нагрузки.",
        version="0.2.0",
        lifespan=lifespan,
    )
    application.state.settings = settings
    application.include_router(health_router)
    return application


app = create_app()
