"""Изоляция интеграционных тестов в отдельных базах PostgreSQL."""

import unittest
from uuid import uuid4

from psycopg import sql

from app.config import get_settings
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
        self.settings = self.admin_settings.model_copy(update={"postgres_db": self.database_name})

    def drop_database(self):
        with connect(self.admin_settings, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP DATABASE {}").format(sql.Identifier(self.database_name))
            )
