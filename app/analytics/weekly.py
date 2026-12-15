"""Чтение последнего опубликованного снимка без обращения к PostgreSQL."""

from datetime import date

from app.analytics.errors import AnalyticsConflictError
from app.analytics.sync import SQL_DIRECTORY
from app.config import Settings
from app.repositories.clickhouse import ClickHouseClient
from app.services.errors import InvalidInputError


def weekly_summary(
    settings: Settings, *, athlete_id: int | None = None,
    date_from: date | None = None, date_to: date | None = None,
    limit: int = 50, offset: int = 0,
) -> list[dict]:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise InvalidInputError("Начало периода не может быть позже его окончания")
    client = ClickHouseClient(settings)
    exists = client.query("EXISTS TABLE workout_facts")[0]["result"]
    if not int(exists):
        raise AnalyticsConflictError("Сначала выполните POST /analytics/sync")
    return client.query(
        (SQL_DIRECTORY / "weekly_summary.sql").read_text(encoding="utf-8"),
        parameters={
            "athlete_id": athlete_id or 0,
            "date_from": (date_from or date.min).isoformat(),
            "date_to": (date_to or date.max).isoformat(),
            "limit": limit, "offset": offset,
        },
    )
