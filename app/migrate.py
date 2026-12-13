"""Последовательное применение версионируемых SQL-файлов PostgreSQL."""

import hashlib
import logging
from pathlib import Path

from app.config import Settings, get_settings
from app.repositories.database import connect

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "sql" / "postgres"
# Один и тот же ключ сериализует запуски миграций в пределах этой базы.
MIGRATION_LOCK_ID = 90210001
logger = logging.getLogger(__name__)


def apply_migrations(
    settings: Settings | None = None, *, directory: Path = MIGRATIONS_DIR
) -> list[str]:
    files = sorted(directory.glob("*.sql"))
    if not files:
        raise RuntimeError(f"Не найдены SQL-миграции: {directory}")

    completed: list[str] = []
    with connect(settings) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_ID,))
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                checksum TEXT NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        applied = connection.execute(
            "SELECT version, checksum FROM schema_migrations ORDER BY version"
        ).fetchall()
        if [row["version"] for row in applied] != [
            file.name for file in files[: len(applied)]
        ]:
            raise RuntimeError("История миграций не совпадает с SQL-файлами проекта")

        checksums = {row["version"]: row["checksum"] for row in applied}
        for file in files:
            content = file.read_text(encoding="utf-8")
            checksum = hashlib.sha256(content.encode("utf-8")).hexdigest()
            if file.name in checksums:
                if checksums[file.name] != checksum:
                    raise RuntimeError(f"Изменена уже применённая миграция: {file.name}")
                continue

            # SQL берётся из файлов проекта; пользовательские значения передаются
            # отдельно через параметры запросов, как в записи истории ниже.
            connection.execute(content, prepare=False)
            connection.execute(
                "INSERT INTO schema_migrations (version, checksum) VALUES (%s, %s)",
                (file.name, checksum),
            )
            completed.append(file.name)

    for version in completed:
        logger.info("Применена миграция %s", version)
    if not completed:
        logger.info("Схема PostgreSQL актуальна")
    return completed


if __name__ == "__main__":
    settings = get_settings()
    logging.basicConfig(level=settings.log_level, format="%(levelname)s %(message)s")
    apply_migrations(settings)
