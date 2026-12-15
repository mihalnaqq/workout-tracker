"""Преобразование ошибок в HTTP-ответы без SQL и параметров подключения."""

import logging

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.services.errors import InvalidInputError, NotFoundError
from app.analytics.errors import AnalyticsConflictError, AnalyticsUnavailableError

logger = logging.getLogger(__name__)
ERROR_RESPONSES = {
    404: {"description": "Запись или связанная сущность не найдена"},
    409: {"description": "Конфликт данных или удаление используемой записи"},
    503: {"description": "PostgreSQL временно недоступен"},
}


async def not_found_handler(request: Request, exc: NotFoundError):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


async def invalid_input_handler(request: Request, exc: InvalidInputError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


async def database_error_handler(request: Request, exc: psycopg.Error):
    if isinstance(exc, psycopg.errors.UniqueViolation):
        status, message = 409, "Такой номер подхода уже есть у упражнения в этой тренировке"
    elif isinstance(exc, psycopg.errors.ForeignKeyViolation):
        status, message = 409, "Операция нарушает связи записей: проверьте зависимые данные"
    elif isinstance(exc, (psycopg.IntegrityError, psycopg.DataError)):
        status, message = 422, "Данные не соответствуют ограничениям базы"
    elif isinstance(exc, (psycopg.OperationalError, psycopg.InterfaceError)):
        status, message = 503, "PostgreSQL временно недоступен. Повторите запрос позже"
    else:
        status, message = 500, "Не удалось выполнить операцию с базой данных"
    logger.warning("Ошибка PostgreSQL: type=%s status=%s", type(exc).__name__, status)
    return JSONResponse(status_code=status, content={"detail": message})


async def analytics_error_handler(request: Request, exc: Exception):
    if isinstance(exc, AnalyticsConflictError):
        return JSONResponse(status_code=409, content={"detail": str(exc)})
    logger.warning("Ошибка аналитики: type=%s", type(exc).__name__)
    return JSONResponse(status_code=503, content={
        "detail": "ClickHouse недоступен или не выполнил запрос. Проверьте сервис и повторите операцию",
    })


def register_error_handlers(application: FastAPI) -> None:
    application.add_exception_handler(NotFoundError, not_found_handler)
    application.add_exception_handler(InvalidInputError, invalid_input_handler)
    application.add_exception_handler(psycopg.Error, database_error_handler)
    application.add_exception_handler(AnalyticsConflictError, analytics_error_handler)
    application.add_exception_handler(AnalyticsUnavailableError, analytics_error_handler)
