"""Небольшой HTTP-клиент ClickHouse без дополнительных зависимостей."""

import json
from decimal import Decimal
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from app.analytics.errors import AnalyticsUnavailableError
from app.config import Settings


class ClickHouseClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        # Локальная сеть Docker и localhost не должны проходить через системный proxy.
        self.opener = build_opener(ProxyHandler({}))

    def execute(self, query: str, *, parameters: dict | None = None) -> str:
        config = self.settings
        options = {
            "database": config.clickhouse_db,
            "wait_end_of_query": "1",
            "max_execution_time": str(config.clickhouse_timeout),
            **{f"param_{key}": str(value) for key, value in (parameters or {}).items()},
        }
        request = Request(
            f"http://{config.clickhouse_host}:{config.clickhouse_port}/?{urlencode(options)}",
            data=query.encode("utf-8"), method="POST",
            headers={
                "X-ClickHouse-User": config.clickhouse_user,
                "X-ClickHouse-Key": config.clickhouse_password.get_secret_value(),
                "Content-Type": "text/plain; charset=utf-8",
            },
        )
        try:
            with self.opener.open(request, timeout=config.clickhouse_timeout + 5) as response:
                if response.headers.get("X-ClickHouse-Exception-Code"):
                    raise AnalyticsUnavailableError("ClickHouse не выполнил запрос")
                return response.read().decode("utf-8")
        except HTTPError as exc:
            exc.close()
            raise AnalyticsUnavailableError("ClickHouse не выполнил запрос") from None
        except (URLError, OSError, HTTPException, UnicodeError):
            # Не передаём тело ошибки сервера, SQL и пароль пользователю или в журнал.
            raise AnalyticsUnavailableError("ClickHouse недоступен или не выполнил запрос") from None

    def query(self, query: str, *, parameters: dict | None = None) -> list[dict]:
        content = self.execute(query.rstrip().rstrip(";") + " FORMAT JSONEachRow", parameters=parameters)
        try:
            return [json.loads(line, parse_float=Decimal) for line in content.splitlines() if line]
        except (ValueError, TypeError):
            raise AnalyticsUnavailableError("Некорректный ответ ClickHouse") from None
