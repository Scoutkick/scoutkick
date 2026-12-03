import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.constants import database_url_for_env  # noqa: E402


class DatabaseConfigTest(unittest.TestCase):
    def test_normalizes_render_postgres_url(self) -> None:
        self.assertEqual(
            database_url_for_env(False, "postgres://user:pass@host/db"),
            "postgresql://user:pass@host/db",
        )

    def test_preserves_sqlalchemy_driver_url(self) -> None:
        url = "postgresql+psycopg2://user:pass@host/db"
        self.assertEqual(database_url_for_env(False, url), url)

    def test_requires_database_url_in_production(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "DATABASE_URL"):
            database_url_for_env(True)

    def test_uses_local_postgres_for_development(self) -> None:
        self.assertEqual(
            database_url_for_env(False),
            "postgresql+psycopg2://root@localhost:5432/scoutkick",
        )


if __name__ == "__main__":
    unittest.main()
