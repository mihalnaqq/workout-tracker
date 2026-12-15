"""Проверка собранного контейнера в CI через настоящие HTTP-запросы."""

import json
import os
from urllib.request import ProxyHandler, Request, build_opener


def main() -> None:
    base_url = f"http://127.0.0.1:{os.environ.get('APP_PORT', '8000')}"
    opener = build_opener(ProxyHandler({}))

    def request(path: str, method: str = "GET"):
        with opener.open(Request(base_url + path, method=method), timeout=90) as response:
            if response.status != 200:
                raise RuntimeError(f"{method} {path}: HTTP {response.status}")
            return json.load(response)

    if request("/health") != {"status": "ok"}:
        raise RuntimeError("Некорректный ответ /health")
    schema = request("/openapi.json")
    for path in ("/athletes", "/workouts", "/workout-sets", "/analytics/sync", "/analytics/weekly"):
        if path not in schema["paths"]:
            raise RuntimeError(f"В OpenAPI отсутствует {path}")
    result = request("/analytics/sync", "POST")
    if not isinstance(result.get("workouts_count"), int) or not result.get("synced_at"):
        raise RuntimeError("Некорректный ответ синхронизации")
    if not isinstance(request("/analytics/weekly"), list):
        raise RuntimeError("Некорректный ответ недельного отчёта")
    print("Container smoke check passed: health, OpenAPI, PostgreSQL -> ClickHouse, weekly report")


if __name__ == "__main__":
    main()
