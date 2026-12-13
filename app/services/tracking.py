"""Транзакции, проверка связей и операции с тренировочными записями."""

import logging
from datetime import date
from typing import Any

from app.config import Settings
from app.repositories.database import connect
from app.repositories.records import RecordRepository
from app.services.errors import InvalidInputError, NotFoundError

logger = logging.getLogger(__name__)
LABELS = {
    "athletes": "Спортсмен", "exercises": "Упражнение",
    "workouts": "Тренировка", "workout_sets": "Подход",
}
REFERENCES = {
    "athletes": {}, "exercises": {},
    "workouts": {"athlete_id": "athletes"},
    "workout_sets": {"workout_id": "workouts", "exercise_id": "exercises"},
}


class TrackingService:
    def __init__(self, settings: Settings):
        self.settings = settings

    @staticmethod
    def require_record(connection, table: str, record_id: int):
        row = RecordRepository(connection, table).get(record_id)
        if row is None:
            raise NotFoundError(f"Не найдена запись «{LABELS[table]}» с id={record_id}")
        return row

    def check_references(self, connection, table: str, values: dict[str, Any]):
        for field, referenced_table in REFERENCES[table].items():
            if field in values:
                self.require_record(connection, referenced_table, values[field])

    def create(self, table: str, values: dict[str, Any]):
        with connect(self.settings) as connection:
            self.check_references(connection, table, values)
            row = RecordRepository(connection, table).create(values)
        logger.info("Создана запись: table=%s id=%s", table, row["id"])
        return row

    def get(self, table: str, record_id: int):
        with connect(self.settings) as connection:
            return self.require_record(connection, table, record_id)

    def update(self, table: str, record_id: int, values: dict[str, Any]):
        with connect(self.settings) as connection:
            self.require_record(connection, table, record_id)
            self.check_references(connection, table, values)
            row = RecordRepository(connection, table).update(record_id, values)
            if row is None:
                raise NotFoundError(f"Не найдена запись «{LABELS[table]}» с id={record_id}")
        logger.info("Обновлена запись: table=%s id=%s", table, record_id)
        return row

    def delete(self, table: str, record_id: int):
        with connect(self.settings) as connection:
            if not RecordRepository(connection, table).delete(record_id):
                raise NotFoundError(f"{LABELS[table]} с id={record_id} не найден")
        logger.info("Удалена запись: table=%s id=%s", table, record_id)

    def list(
        self, table: str, *, limit: int, offset: int,
        filters: dict[str, int | None] | None = None,
        date_from: date | None = None, date_to: date | None = None,
    ):
        if date_from is not None and date_to is not None and date_from > date_to:
            raise InvalidInputError("Начало периода не может быть позже окончания")
        present_filters = {key: value for key, value in (filters or {}).items() if value is not None}
        with connect(self.settings) as connection:
            self.check_references(connection, table, present_filters)
            return RecordRepository(connection, table).list(
                limit=limit, offset=offset, filters=present_filters,
                date_from=date_from, date_to=date_to,
            )
