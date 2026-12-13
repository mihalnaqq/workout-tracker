"""SQL-операции над четырьмя сущностями тренировочного дневника."""

from datetime import date
from typing import Any

from psycopg import Connection, sql

FIELDS = {
    "athletes": ("name",),
    "exercises": ("name", "muscle_group"),
    "workouts": ("athlete_id", "workout_date", "duration_minutes", "notes"),
    "workout_sets": ("workout_id", "exercise_id", "set_number", "repetitions", "weight_kg"),
}
ORDER_BY = {
    "athletes": "id",
    "exercises": "id",
    "workouts": "workout_date DESC, id DESC",
    "workout_sets": "workout_id, exercise_id, set_number, id",
}


class RecordRepository:
    def __init__(self, connection: Connection, table: str):
        if table not in FIELDS:
            raise ValueError("Неизвестная сущность")
        self.connection = connection
        self.table_name = table
        self.table = sql.Identifier(table)

    def get(self, record_id: int) -> dict[str, Any] | None:
        return self.connection.execute(
            sql.SQL("SELECT * FROM {} WHERE id = %s").format(self.table), (record_id,)
        ).fetchone()

    def create(self, values: dict[str, Any]) -> dict[str, Any]:
        columns = FIELDS[self.table_name]
        query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING *").format(
            self.table,
            sql.SQL(", ").join(map(sql.Identifier, columns)),
            sql.SQL(", ").join(sql.Placeholder() for _ in columns),
        )
        return self.connection.execute(query, [values[column] for column in columns]).fetchone()

    def update(self, record_id: int, values: dict[str, Any]) -> dict[str, Any] | None:
        columns = FIELDS[self.table_name]
        assignments = sql.SQL(", ").join(
            sql.SQL("{} = %s").format(sql.Identifier(column)) for column in columns
        )
        query = sql.SQL("UPDATE {} SET {} WHERE id = %s RETURNING *").format(
            self.table, assignments
        )
        return self.connection.execute(
            query, [values[column] for column in columns] + [record_id]
        ).fetchone()

    def delete(self, record_id: int) -> bool:
        row = self.connection.execute(
            sql.SQL("DELETE FROM {} WHERE id = %s RETURNING id").format(self.table),
            (record_id,),
        ).fetchone()
        return row is not None

    def list(
        self, *, limit: int, offset: int, filters: dict[str, int] | None = None,
        date_from: date | None = None, date_to: date | None = None,
    ) -> list[dict[str, Any]]:
        conditions = []
        parameters: list[Any] = []
        for column, value in (filters or {}).items():
            if column not in FIELDS[self.table_name]:
                raise ValueError("Неизвестный фильтр")
            conditions.append(sql.SQL("{} = %s").format(sql.Identifier(column)))
            parameters.append(value)
        if date_from is not None:
            conditions.append(sql.SQL("workout_date >= %s"))
            parameters.append(date_from)
        if date_to is not None:
            conditions.append(sql.SQL("workout_date <= %s"))
            parameters.append(date_to)
        where = sql.SQL(" WHERE ") + sql.SQL(" AND ").join(conditions) if conditions else sql.SQL("")
        query = sql.SQL("SELECT * FROM {}{} ORDER BY {} LIMIT %s OFFSET %s").format(
            self.table, where, sql.SQL(ORDER_BY[self.table_name])
        )
        return self.connection.execute(query, parameters + [limit, offset]).fetchall()
