"""Синхронизация и отчёты на настоящих PostgreSQL и ClickHouse."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal
from threading import Event
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.analytics.errors import AnalyticsUnavailableError
from app.analytics.sync import synchronize
from app.main import create_app
from app.repositories.clickhouse import ClickHouseClient
from app.repositories.database import connect
from tests.support import TemporaryDatabaseTestCase


class AnalyticsTests(TemporaryDatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.ch_database = f"workout_test_{uuid4().hex}"
        self.admin_ch = ClickHouseClient(self.settings.model_copy(update={"clickhouse_db": "default"}))
        self.admin_ch.execute(f"CREATE DATABASE {self.ch_database} ENGINE = Atomic")
        self.addCleanup(self.admin_ch.execute, f"DROP DATABASE {self.ch_database} SYNC")
        self.settings = self.settings.model_copy(update={
            "clickhouse_db": self.ch_database, "log_level": "WARNING",
        })
        self.ch = ClickHouseClient(self.settings)
        self.client = self.enterContext(TestClient(create_app(self.settings)))

    def create(self, path, data):
        response = self.client.post(path, json=data)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]

    def seed(self):
        self.athlete = self.create("/athletes", {"name": "Тест аналитики"})
        self.exercise = self.create("/exercises", {"name": "Приседания"})
        self.first = self.workout("2026-12-13", 60)  # Воскресенье.
        self.second = self.workout("2026-12-07", 30)  # Понедельник той же недели, без подходов.
        self.third = self.workout("2026-12-14", 45)  # Следующая неделя.
        self.approach = self.create("/workout-sets", {
            "workout_id": self.first, "exercise_id": self.exercise,
            "set_number": 1, "repetitions": 10, "weight_kg": "20.25",
        })
        self.create("/workout-sets", {
            "workout_id": self.first, "exercise_id": self.exercise,
            "set_number": 2, "repetitions": 5, "weight_kg": "0",
        })
        self.create("/workout-sets", {
            "workout_id": self.third, "exercise_id": self.exercise,
            "set_number": 1, "repetitions": 3, "weight_kg": "0.10",
        })

    def workout(self, day, duration):
        return self.create("/workouts", {
            "athlete_id": self.athlete, "workout_date": day, "duration_minutes": duration,
        })

    def sync(self):
        response = self.client.post("/analytics/sync")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def weekly(self, **params):
        response = self.client.get("/analytics/weekly", params=params)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_manual_totals_weeks_filters_and_repeat(self):
        self.seed()
        result = self.sync()
        self.assertEqual(result["workouts_count"], 3)
        rows = self.weekly()
        self.assertEqual([r["week_start"] for r in rows], ["2026-12-14", "2026-12-07"])
        self.assertEqual(Decimal(rows[0]["volume_kg"]), Decimal("0.30"))
        older = rows[1]
        self.assertEqual((older["workouts_count"], older["duration_minutes"], older["sets_count"], older["repetitions_total"]), (2, 90, 2, 15))
        self.assertEqual(Decimal(older["volume_kg"]), Decimal("202.50"))
        self.assertEqual(datetime.fromisoformat(older["synced_at"]), datetime.fromisoformat(result["synced_at"]))
        filtered = self.weekly(athlete_id=self.athlete, date_from="2026-12-13", date_to="2026-12-13")
        self.assertEqual(filtered[0]["duration_minutes"], 60)
        self.assertEqual(filtered[0]["workouts_count"], 1)
        self.assertEqual(self.weekly(limit=1, offset=1), [older])
        self.assertEqual(self.weekly(athlete_id=999999), [])
        self.assertEqual(self.weekly(date_from="2027-01-01"), [])
        self.sync()
        repeated = self.weekly()
        self.assertEqual([{k: v for k, v in r.items() if k != "synced_at"} for r in repeated],
                         [{k: v for k, v in r.items() if k != "synced_at"} for r in rows])
        self.assertEqual(int(self.ch.query("SELECT count() AS n FROM workout_facts")[0]["n"]), 3)

    def test_changes_deletes_and_empty_snapshot(self):
        self.seed()
        self.sync()
        previous = self.weekly()
        response = self.client.put(f"/workout-sets/{self.approach}", json={
            "workout_id": self.first, "exercise_id": self.exercise,
            "set_number": 1, "repetitions": 2, "weight_kg": "100.10",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.delete(f"/workouts/{self.third}").status_code, 204)
        self.assertEqual(self.weekly(), previous)  # Снимок меняется только по команде.
        self.assertEqual(self.sync()["workouts_count"], 2)
        self.assertEqual(len(self.weekly()), 1)
        self.assertEqual(Decimal(self.weekly()[0]["volume_kg"]), Decimal("200.20"))
        for record_id in (self.first, self.second):
            self.assertEqual(self.client.delete(f"/workouts/{record_id}").status_code, 204)
        self.assertEqual(self.sync()["workouts_count"], 0)
        self.assertEqual(self.weekly(), [])

    def test_failed_partial_upload_keeps_previous_snapshot(self):
        self.seed()
        self.sync()
        previous = self.weekly()
        original = ClickHouseClient.execute

        def fail_after_insert(client, query, **kwargs):
            result = original(client, query, **kwargs)
            if query.startswith("INSERT INTO workout_facts_stage_"):
                raise AnalyticsUnavailableError("Искусственный сбой после записи данных")
            return result

        self.workout("2026-12-15", 20)
        with patch.object(ClickHouseClient, "execute", fail_after_insert):
            response = self.client.post("/analytics/sync")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.weekly(), previous)
        self.assertEqual(self.ch.query("SHOW TABLES"), [{"name": "workout_facts"}])
        self.assertEqual(self.sync()["workouts_count"], 4)

    def test_readers_see_old_snapshot_until_publish_and_concurrent_sync_rejected(self):
        self.seed()
        self.sync()
        previous = self.weekly()
        self.workout("2026-12-15", 20)
        entered, release = Event(), Event()
        original = ClickHouseClient.execute

        def pause_before_exchange(client, query, **kwargs):
            if query.startswith("EXCHANGE TABLES"):
                entered.set()
                if not release.wait(15):
                    raise RuntimeError("Тест не разрешил публикацию")
            return original(client, query, **kwargs)

        with patch.object(ClickHouseClient, "execute", pause_before_exchange), ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(synchronize, self.settings)
            try:
                self.assertTrue(entered.wait(10))
                self.assertEqual(self.weekly(), previous)
                self.assertEqual(self.client.post("/analytics/sync").status_code, 409)
            finally:
                release.set()
            self.assertEqual(future.result(timeout=10)["workouts_count"], 4)
        self.assertEqual(self.weekly()[0]["workouts_count"], 2)

    def test_unavailable_clickhouse_does_not_break_crud_and_validation(self):
        with patch.object(ClickHouseClient, "execute", side_effect=AnalyticsUnavailableError("secret sql")):
            for response in [self.client.get("/analytics/weekly"), self.client.post("/analytics/sync")]:
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("secret", response.text)
            self.seed()
            self.assertEqual(self.client.get("/workouts").status_code, 200)
        for params in [
            {"date_from": "2026-12-15", "date_to": "2026-12-01"},
            {"athlete_id": 0}, {"limit": 0}, {"offset": -1}, {"date_from": "yesterday"},
        ]:
            self.assertEqual(self.client.get("/analytics/weekly", params=params).status_code, 422)
        self.assertEqual(self.client.get("/analytics/weekly").status_code, 409)
        self.sync()

    def test_empty_first_sync_and_date_range_supported_by_crud(self):
        self.assertEqual(self.sync()["workouts_count"], 0)
        self.assertEqual(self.weekly(), [])
        self.athlete = self.create("/athletes", {"name": "Даты"})
        for day in ["0001-01-01", "9999-12-31"]:
            self.workout(day, 1)
        self.sync()
        self.assertEqual([row["week_start"] for row in self.weekly()], ["9999-12-27", "0001-01-01"])

    def test_two_athletes_are_not_combined(self):
        self.seed()
        first_athlete = self.athlete
        self.athlete = self.create("/athletes", {"name": "Другой спортсмен"})
        self.workout("2026-12-13", 15)
        self.sync()
        self.assertEqual(len(self.weekly()), 3)
        rows = self.weekly(athlete_id=self.athlete)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["duration_minutes"], 15)
        self.assertEqual(len(self.weekly(athlete_id=first_athlete)), 2)

    def test_multiple_upload_batches_and_large_exact_volume(self):
        self.seed()
        with connect(self.settings) as connection:
            connection.execute(
                "INSERT INTO workouts (athlete_id, workout_date, duration_minutes) "
                "SELECT %s, '2026-12-13'::date, 1 FROM generate_series(1, 1000)",
                (self.athlete,),
            )
        response = self.client.put(f"/workout-sets/{self.approach}", json={
            "workout_id": self.first, "exercise_id": self.exercise,
            "set_number": 1, "repetitions": 2147483647, "weight_kg": "99999.99",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.sync()["workouts_count"], 1003)
        rows = self.weekly(date_to="2026-12-13")
        self.assertEqual(rows[0]["workouts_count"], 1002)
        self.assertEqual(rows[0]["duration_minutes"], 1090)
        self.assertEqual(Decimal(rows[0]["volume_kg"]), Decimal("2147483647") * Decimal("99999.99"))

    def test_real_clickhouse_authentication_failure_is_sanitized(self):
        bad_settings = self.settings.model_copy(update={
            "clickhouse_password": SecretStr("deliberately-invalid-password"),
        })
        with TestClient(create_app(bad_settings)) as client:
            response = client.post("/analytics/sync")
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("password", response.text)
            self.assertEqual(client.get("/workouts").status_code, 200)
        self.assertEqual(self.client.get("/analytics/weekly").status_code, 409)
        self.sync()  # Блокировка освобождена после неудачи.
