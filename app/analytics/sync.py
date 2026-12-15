"""Полное обновление аналитики: python -m app.analytics.sync."""

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import psycopg

from app.analytics.errors import AnalyticsConflictError, AnalyticsUnavailableError
from app.config import Settings, get_settings
from app.repositories.clickhouse import ClickHouseClient
from app.repositories.database import connect

logger = logging.getLogger(__name__)
SQL_DIRECTORY = Path(__file__).resolve().parents[2] / "sql" / "clickhouse"
SYNC_LOCK_ID = 90210002
EXTRACT_SQL = """
    SELECT w.id AS workout_id, w.athlete_id, w.workout_date, w.duration_minutes,
           count(s.id) AS sets_count,
           coalesce(sum(s.repetitions), 0) AS repetitions_total,
           coalesce(sum(s.repetitions::numeric * s.weight_kg), 0) AS volume_kg
    FROM workouts w
    LEFT JOIN workout_sets s ON s.workout_id = w.id
    GROUP BY w.id
    ORDER BY w.id
"""


def synchronize(settings: Settings | None = None) -> dict:
    config = settings if settings is not None else get_settings()
    client = ClickHouseClient(config)
    staging = f"workout_facts_stage_{uuid4().hex}"
    with connect(config) as connection:
        locked = connection.execute(
            "SELECT pg_try_advisory_xact_lock(%s) AS locked", (SYNC_LOCK_ID,)
        ).fetchone()["locked"]
        if not locked:
            raise AnalyticsConflictError("Обновление аналитики уже выполняется")

        # Один SELECT видит согласованный снимок всех тренировок и подходов.
        synced_at = datetime.now(timezone.utc)
        facts = connection.execute(EXTRACT_SQL).fetchall()
        for fact in facts:
            day = fact["workout_date"]
            fact["week_start"] = (day - timedelta(days=day.weekday())).isoformat()
            fact["workout_date"] = day.isoformat()
            fact["volume_kg"] = str(fact["volume_kg"])
            fact["synced_at"] = synced_at.strftime("%Y-%m-%d %H:%M:%S.%f")

        engine = client.query(
            "SELECT engine FROM system.databases WHERE name = {name:String}",
            parameters={"name": config.clickhouse_db},
        )
        if not engine or engine[0]["engine"] != "Atomic":
            raise AnalyticsUnavailableError("Для аналитики нужна база ClickHouse с движком Atomic")
        schema = (SQL_DIRECTORY / "workout_facts.sql").read_text(encoding="utf-8")
        try:
            # Имя черновика сгенерировано внутри приложения, а не получено из запроса.
            client.execute(schema.replace("workout_facts", staging))
            for start in range(0, len(facts), 1000):
                payload = "\n".join(json.dumps(row) for row in facts[start:start + 1000])
                client.execute(f"INSERT INTO {staging} FORMAT JSONEachRow\n{payload}")
            counts = client.query(f"SELECT count() AS total, uniqExact(workout_id) AS unique_ids FROM {staging}")[0]
            if int(counts["total"]) != len(facts) or int(counts["unique_ids"]) != len(facts):
                raise AnalyticsUnavailableError("Не удалось проверить полноту снимка")
            client.execute(schema)
            client.execute(f"EXCHANGE TABLES workout_facts AND {staging}")
        finally:
            try:
                client.execute(f"DROP TABLE IF EXISTS {staging}")
            except AnalyticsUnavailableError:
                # После EXCHANGE здесь находится прежняя версия, а до него - черновик.
                logger.warning("Не удалось удалить временную таблицу %s", staging)

    logger.info("Аналитика обновлена: workouts_count=%s", len(facts))
    return {"workouts_count": len(facts), "synced_at": synced_at}


def main() -> int:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level, format="%(levelname)s %(message)s")
    try:
        result = synchronize(settings)
    except (AnalyticsUnavailableError, AnalyticsConflictError, psycopg.Error) as exc:
        logger.error("Обновление не завершено: %s. Проверьте базы и повторите команду.", type(exc).__name__)
        return 1
    print(json.dumps(result, default=str, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
