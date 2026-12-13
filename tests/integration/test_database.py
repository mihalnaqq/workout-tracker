"""Каждый тест создаёт и удаляет собственную временную базу PostgreSQL."""

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from psycopg import errors, sql

from app.config import get_settings
from app.migrate import MIGRATIONS_DIR, apply_migrations
from app.repositories.database import connect


class TemporaryDatabaseTestCase(unittest.TestCase):
    def setUp(self):
        self.admin_settings = get_settings().model_copy(update={"postgres_db": "postgres"})
        self.database_name = f"workout_test_{uuid4().hex}"
        with connect(self.admin_settings, autocommit=True) as connection:
            connection.execute(
                sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(
                    sql.Identifier(self.database_name)
                )
            )
        self.addCleanup(self.drop_database)
        self.settings = self.admin_settings.model_copy(
            update={"postgres_db": self.database_name}
        )

    def drop_database(self):
        with connect(self.admin_settings, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP DATABASE {}").format(sql.Identifier(self.database_name))
            )


class MigrationTests(TemporaryDatabaseTestCase):
    def test_initial_schema_and_repeat_preserve_data(self):
        self.assertEqual(apply_migrations(self.settings), ["001_initial_schema.sql"])
        with connect(self.settings) as connection:
            connection.execute("INSERT INTO athletes (name) VALUES (%s)", ("Иван",))
        self.assertEqual(apply_migrations(self.settings), [])
        with connect(self.settings) as connection:
            tables = connection.execute(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
            ).fetchall()
            self.assertEqual(
                {row["tablename"] for row in tables},
                {"athletes", "exercises", "workouts", "workout_sets", "schema_migrations"},
            )
            self.assertEqual(
                connection.execute("SELECT name FROM athletes").fetchone()["name"],
                "Иван",
            )
            index = connection.execute(
                "SELECT indexdef FROM pg_indexes WHERE schemaname = 'public' AND indexname = %s",
                ("idx_workouts_athlete_date",),
            ).fetchone()
            self.assertIn("(athlete_id, workout_date)", index["indexdef"])

    def test_failed_migration_rolls_back_schema_and_history(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            original = MIGRATIONS_DIR / "001_initial_schema.sql"
            (directory / original.name).write_text(original.read_text(encoding="utf-8"), encoding="utf-8")
            (directory / "002_broken.sql").write_text(
                "CREATE TABLE migration_probe (id INTEGER); SELECT * FROM missing_table;",
                encoding="utf-8",
            )
            with self.assertRaises(errors.UndefinedTable):
                apply_migrations(self.settings, directory=directory)
        with connect(self.settings) as connection:
            tables = connection.execute(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
            ).fetchall()
            self.assertEqual(tables, [])

    def test_applied_migration_cannot_be_edited(self):
        apply_migrations(self.settings)
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "001_initial_schema.sql").write_text("SELECT 1;", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Изменена уже применённая миграция"):
                apply_migrations(self.settings, directory=directory)

    def test_new_migration_is_applied_once(self):
        apply_migrations(self.settings)
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            original = MIGRATIONS_DIR / "001_initial_schema.sql"
            (directory / original.name).write_text(original.read_text(encoding="utf-8"), encoding="utf-8")
            (directory / "002_add_column.sql").write_text(
                "ALTER TABLE athletes ADD COLUMN test_note TEXT;", encoding="utf-8"
            )
            self.assertEqual(apply_migrations(self.settings, directory=directory), ["002_add_column.sql"])
            self.assertEqual(apply_migrations(self.settings, directory=directory), [])
        with connect(self.settings) as connection:
            self.assertEqual(connection.execute("SELECT test_note FROM athletes").fetchall(), [])

    def test_concurrent_migration_start_is_safe(self):
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: apply_migrations(self.settings), range(2)))
        self.assertCountEqual(results, [["001_initial_schema.sql"], []])


class SchemaTests(TemporaryDatabaseTestCase):
    def setUp(self):
        super().setUp()
        apply_migrations(self.settings)
        with connect(self.settings) as connection:
            self.athlete_id = connection.execute(
                "INSERT INTO athletes (name) VALUES (%s) RETURNING id", ("Иван",)
            ).fetchone()["id"]
            self.exercise_id = connection.execute(
                "INSERT INTO exercises (name, muscle_group) VALUES (%s, %s) RETURNING id",
                ("Приседания", "Ноги"),
            ).fetchone()["id"]
            self.workout_id = connection.execute(
                "INSERT INTO workouts (athlete_id, workout_date, duration_minutes) VALUES (%s, %s, %s) RETURNING id",
                (self.athlete_id, date(2026, 12, 13), 60),
            ).fetchone()["id"]

    def insert_set(self, connection, *, number=1, repetitions=10, weight=Decimal("20.25")):
        return connection.execute(
            """INSERT INTO workout_sets
               (workout_id, exercise_id, set_number, repetitions, weight_kg)
               VALUES (%s, %s, %s, %s, %s) RETURNING id""",
            (self.workout_id, self.exercise_id, number, repetitions, weight),
        ).fetchone()["id"]

    def test_related_rows_and_decimal_weight(self):
        with connect(self.settings) as connection:
            self.insert_set(connection)
            self.insert_set(connection, number=2, weight=Decimal("0"))
            row = connection.execute(
                """SELECT a.name, w.duration_minutes, SUM(s.repetitions * s.weight_kg) AS volume
                   FROM athletes a JOIN workouts w ON w.athlete_id = a.id
                   JOIN workout_sets s ON s.workout_id = w.id
                   WHERE w.id = %s GROUP BY a.name, w.duration_minutes""",
                (self.workout_id,),
            ).fetchone()
            self.assertEqual(row, {"name": "Иван", "duration_minutes": 60, "volume": Decimal("202.50")})

    def test_invalid_values_are_rejected(self):
        queries = [
            ("INSERT INTO athletes (name) VALUES (%s)", (None,), errors.NotNullViolation),
            ("INSERT INTO athletes (name) VALUES (%s)", (" \t\n",), errors.CheckViolation),
            ("INSERT INTO exercises (name) VALUES (%s)", ("",), errors.CheckViolation),
            ("UPDATE workouts SET duration_minutes = %s WHERE id = %s", (0, self.workout_id), errors.CheckViolation),
            ("UPDATE workouts SET duration_minutes = %s WHERE id = %s", (-1, self.workout_id), errors.CheckViolation),
            ("UPDATE workouts SET athlete_id = %s WHERE id = %s", (-1, self.workout_id), errors.ForeignKeyViolation),
        ]
        with connect(self.settings) as connection:
            for query, params, expected in queries:
                with self.subTest(query=query, params=params):
                    with self.assertRaises(expected), connection.transaction():
                        connection.execute(query, params)
            for values in ({"number": 0}, {"repetitions": 0}, {"weight": Decimal("-0.01")}, {"weight": Decimal("NaN")}):
                with self.subTest(values=values):
                    with self.assertRaises(errors.CheckViolation), connection.transaction():
                        self.insert_set(connection, **values)
            for workout_id, exercise_id in ((-1, self.exercise_id), (self.workout_id, -1)):
                with self.subTest(workout_id=workout_id, exercise_id=exercise_id):
                    with self.assertRaises(errors.ForeignKeyViolation), connection.transaction():
                        connection.execute(
                            """INSERT INTO workout_sets
                               (workout_id, exercise_id, set_number, repetitions, weight_kg)
                               VALUES (%s, %s, 1, 10, 0)""",
                            (workout_id, exercise_id),
                        )

    def test_set_number_unique_within_workout_and_exercise(self):
        with connect(self.settings) as connection:
            self.insert_set(connection)
            with self.assertRaises(errors.UniqueViolation), connection.transaction():
                self.insert_set(connection)
            another_exercise = connection.execute(
                "INSERT INTO exercises (name) VALUES (%s) RETURNING id", ("Жим лёжа",)
            ).fetchone()["id"]
            connection.execute(
                """INSERT INTO workout_sets
                   (workout_id, exercise_id, set_number, repetitions, weight_kg)
                   VALUES (%s, %s, 1, 10, 0)""",
                (self.workout_id, another_exercise),
            )

    def test_deletion_rules(self):
        with connect(self.settings) as connection:
            self.insert_set(connection)
            with self.assertRaises(errors.ForeignKeyViolation), connection.transaction():
                connection.execute("DELETE FROM athletes WHERE id = %s", (self.athlete_id,))
            with self.assertRaises(errors.ForeignKeyViolation), connection.transaction():
                connection.execute("DELETE FROM exercises WHERE id = %s", (self.exercise_id,))
            connection.execute("DELETE FROM workouts WHERE id = %s", (self.workout_id,))
            self.assertEqual(connection.execute("SELECT * FROM workout_sets").fetchall(), [])
            self.assertEqual(connection.execute("SELECT count(*) AS total FROM exercises").fetchone()["total"], 1)

    def test_connection_rolls_back_failed_operation(self):
        with self.assertRaises(errors.CheckViolation):
            with connect(self.settings) as connection:
                connection.execute("INSERT INTO athletes (name) VALUES (%s)", ("Откат",))
                connection.execute("INSERT INTO athletes (name) VALUES (%s)", ("",))
        self.assertTrue(connection.closed)
        with connect(self.settings) as connection:
            self.assertEqual(connection.execute("SELECT name FROM athletes").fetchall(), [{"name": "Иван"}])


if __name__ == "__main__":
    unittest.main()
