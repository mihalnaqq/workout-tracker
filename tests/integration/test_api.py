"""Проверки HTTP-сценариев с отдельной настоящей PostgreSQL-базой на тест."""

from unittest.mock import patch

import psycopg
from fastapi.testclient import TestClient

from app.main import create_app
from tests.support import TemporaryDatabaseTestCase


class ApiTests(TemporaryDatabaseTestCase):
    def setUp(self):
        super().setUp()
        settings = self.settings.model_copy(update={"log_level": "WARNING"})
        self.client = self.enterContext(TestClient(create_app(settings)))

    def create(self, path, payload):
        response = self.client.post(path, json=payload)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def make_workout(self, day="2026-12-13"):
        athlete = self.create("/athletes", {"name": "Иван"})
        exercise = self.create("/exercises", {"name": "Приседания", "muscle_group": "Ноги"})
        workout = self.create("/workouts", {
            "athlete_id": athlete["id"], "workout_date": day,
            "duration_minutes": 60, "notes": "Первая тренировка",
        })
        return athlete, exercise, workout

    @staticmethod
    def set_data(exercise, workout, number=1):
        return {
            "workout_id": workout["id"], "exercise_id": exercise["id"],
            "set_number": number, "repetitions": 10, "weight_kg": "20.25",
        }

    def test_complete_crud_for_all_entities(self):
        athlete, exercise, workout = self.make_workout()
        approach = self.create("/workout-sets", self.set_data(exercise, workout))
        self.assertEqual(approach["weight_kg"], "20.25")
        resources = [
            ("/athletes", athlete, {"name": "  Иван Петров  "}),
            ("/exercises", exercise, {"name": "Жим лёжа"}),
            ("/workouts", workout, {
                "athlete_id": athlete["id"], "workout_date": "2026-12-14", "duration_minutes": 45,
            }),
            ("/workout-sets", approach, {**self.set_data(exercise, workout), "repetitions": 12, "weight_kg": "22.50"}),
        ]
        for path, record, update in resources:
            with self.subTest(path=path):
                url = f'{path}/{record["id"]}'
                self.assertEqual(self.client.get(url).json(), record)
                listing = self.client.get(path)
                self.assertEqual(listing.status_code, 200)
                self.assertEqual(listing.json(), [record])
                response = self.client.put(url, json=update)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["id"], record["id"])
                self.assertEqual(self.client.get(url).json(), response.json())
        self.assertEqual(self.client.get(f'/athletes/{athlete["id"]}').json()["name"], "Иван Петров")
        self.assertIsNone(self.client.get(f'/exercises/{exercise["id"]}').json()["muscle_group"])
        self.assertIsNone(self.client.get(f'/workouts/{workout["id"]}').json()["notes"])
        self.assertEqual(self.client.get(f'/workout-sets/{approach["id"]}').json()["repetitions"], 12)
        for path, record in [
            ("/workout-sets", approach), ("/workouts", workout),
            ("/exercises", exercise), ("/athletes", athlete),
        ]:
            url = f'{path}/{record["id"]}'
            response = self.client.delete(url)
            self.assertEqual(response.status_code, 204, response.text)
            self.assertEqual(response.content, b"")
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_history_inclusive_dates_sorting_and_pagination(self):
        athlete, _, first = self.make_workout("2026-12-01")
        second = self.create("/workouts", {
            "athlete_id": athlete["id"], "workout_date": "2026-12-10", "duration_minutes": 30,
        })
        third = self.create("/workouts", {
            "athlete_id": athlete["id"], "workout_date": "2026-12-11", "duration_minutes": 40,
        })
        self.make_workout("2026-12-05")  # Тренировка другого спортсмена не входит в выборку.
        filters = {"athlete_id": athlete["id"], "date_from": "2026-12-01", "date_to": "2026-12-10"}
        response = self.client.get("/workouts", params=filters)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual([row["id"] for row in response.json()], [second["id"], first["id"]])
        response = self.client.get("/workouts", params={**filters, "limit": 1, "offset": 1})
        self.assertEqual([row["id"] for row in response.json()], [first["id"]])
        response = self.client.get("/workouts", params={"athlete_id": athlete["id"], "date_from": "2026-12-11"})
        self.assertEqual([row["id"] for row in response.json()], [third["id"]])
        for params in [
            {"date_from": "2026-12-10", "date_to": "2026-12-01"},
            {"date_from": "2026-02-30"}, {"date_to": "123"},
            {"limit": 101}, {"limit": 0}, {"offset": -1}, {"athlete_id": 0},
        ]:
            with self.subTest(params=params):
                self.assertEqual(self.client.get("/workouts", params=params).status_code, 422)

    def test_invalid_bodies_do_not_create_rows(self):
        athlete, exercise, workout = self.make_workout()
        workout_data = {"athlete_id": athlete["id"], "workout_date": "2026-12-13", "duration_minutes": 60}
        cases = [
            ("/athletes", {"name": " \t\n"}),
            ("/athletes", {"name": "a" * 121}),
            ("/athletes", {"name": "Иван", "unexpected": True}),
            ("/exercises", {"name": "Приседания", "muscle_group": " "}),
            ("/workouts", {**workout_data, "duration_minutes": 0}),
            ("/workouts", {**workout_data, "duration_minutes": True}),
            ("/workouts", {**workout_data, "duration_minutes": 1.5}),
            ("/workouts", {**workout_data, "duration_minutes": 2**31}),
            ("/workouts", {**workout_data, "workout_date": 0}),
            ("/workouts", {**workout_data, "workout_date": "2026-02-30"}),
            ("/workouts", {**workout_data, "athlete_id": 2**63}),
            ("/workouts", {"athlete_id": athlete["id"]}),
        ]
        for weight in ["-0.01", "-0.001", "0.001", "NaN", "Infinity", "100000", True]:
            cases.append(("/workout-sets", {**self.set_data(exercise, workout), "weight_kg": weight}))
        for field in ["set_number", "repetitions"]:
            cases.append(("/workout-sets", {**self.set_data(exercise, workout), field: 0}))
        for path, payload in cases:
            with self.subTest(path=path, payload=payload):
                response = self.client.post(path, json=payload)
                self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(len(self.client.get("/athletes").json()), 1)
        self.assertEqual(len(self.client.get("/exercises").json()), 1)
        self.assertEqual(len(self.client.get("/workouts").json()), 1)
        self.assertEqual(self.client.get("/workout-sets").json(), [])
        response = self.client.put(f'/workouts/{workout["id"]}', json={**workout_data, "duration_minutes": -1})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.get(f'/workouts/{workout["id"]}').json()["duration_minutes"], 60)

    def test_missing_records_and_references(self):
        athlete, exercise, workout = self.make_workout()
        payloads = {
            "/athletes": {"name": "Иван"}, "/exercises": {"name": "Приседания"},
            "/workouts": {"athlete_id": athlete["id"], "workout_date": "2026-12-13", "duration_minutes": 60},
            "/workout-sets": self.set_data(exercise, workout),
        }
        missing_id = 999999
        for path, payload in payloads.items():
            url = f"{path}/{missing_id}"
            with self.subTest(path=path):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.put(url, json=payload).status_code, 404)
                self.assertEqual(self.client.delete(url).status_code, 404)
                self.assertEqual(self.client.get(f"{path}/0").status_code, 422)
                self.assertEqual(self.client.get(f"{path}/{2**63}").status_code, 422)
        response = self.client.post("/workouts", json={**payloads["/workouts"], "athlete_id": missing_id})
        self.assertEqual(response.status_code, 404)
        for field in ["workout_id", "exercise_id"]:
            response = self.client.post("/workout-sets", json={**payloads["/workout-sets"], field: missing_id})
            self.assertEqual(response.status_code, 404)
            self.assertEqual(self.client.get("/workout-sets", params={field: missing_id}).status_code, 404)
        self.assertEqual(self.client.get("/workouts", params={"athlete_id": missing_id}).status_code, 404)

    def test_deletion_conflicts_and_cascade(self):
        athlete, exercise, workout = self.make_workout()
        approach = self.create("/workout-sets", self.set_data(exercise, workout))
        self.assertEqual(self.client.delete(f'/athletes/{athlete["id"]}').status_code, 409)
        self.assertEqual(self.client.delete(f'/exercises/{exercise["id"]}').status_code, 409)
        self.assertEqual(self.client.get(f'/workout-sets/{approach["id"]}').status_code, 200)
        self.assertEqual(self.client.delete(f'/workouts/{workout["id"]}').status_code, 204)
        self.assertEqual(self.client.get(f'/workout-sets/{approach["id"]}').status_code, 404)
        self.assertEqual(self.client.delete(f'/athletes/{athlete["id"]}').status_code, 204)
        self.assertEqual(self.client.delete(f'/exercises/{exercise["id"]}').status_code, 204)

    def test_duplicate_set_rollback_and_filters(self):
        _, exercise, workout = self.make_workout()
        first_data = self.set_data(exercise, workout)
        first = self.create("/workout-sets", first_data)
        second = self.create("/workout-sets", self.set_data(exercise, workout, 2))
        response = self.client.post("/workout-sets", json=first_data)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.client.put(f'/workout-sets/{second["id"]}', json=first_data).status_code, 409)
        self.assertEqual(self.client.get(f'/workout-sets/{second["id"]}').json()["set_number"], 2)
        other = self.create("/exercises", {"name": "Жим лёжа"})
        self.create("/workout-sets", {**first_data, "exercise_id": other["id"], "weight_kg": "0"})
        _, another_exercise, another_workout = self.make_workout()
        self.create("/workout-sets", self.set_data(another_exercise, another_workout))
        response = self.client.get("/workout-sets", params={"workout_id": workout["id"], "exercise_id": exercise["id"]})
        self.assertEqual([row["id"] for row in response.json()], [first["id"], second["id"]])

    def test_sql_like_text_is_stored_as_data(self):
        name = "Robert'); DROP TABLE athletes; --"
        record = self.create("/athletes", {"name": name})
        self.assertEqual(self.client.get(f'/athletes/{record["id"]}').json()["name"], name)
        self.assertEqual(self.client.get("/athletes").status_code, 200)

    def test_unavailable_database_is_503_without_connection_details(self):
        with patch("app.services.tracking.connect", side_effect=psycopg.OperationalError("password=do_not_expose")):
            response = self.client.get("/athletes")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("do_not_expose", response.text)
        self.assertEqual(self.client.get("/athletes").status_code, 200)
