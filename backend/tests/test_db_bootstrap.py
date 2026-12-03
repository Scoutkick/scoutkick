import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.db import models  # noqa: E402,F401
from src.db.main import Base, create_schema, engine  # noqa: E402


class DatabaseBootstrapTest(unittest.TestCase):
    def test_create_schema_is_non_destructive_and_idempotent(self) -> None:
        with patch.object(Base.metadata, "create_all") as create_all:
            create_schema()

        create_all.assert_called_once_with(engine)

    def test_all_application_tables_are_registered(self) -> None:
        self.assertTrue(
            {
                "teams",
                "years",
                "team_years",
                "events",
                "team_events",
                "matches",
                "etags",
            }.issubset(Base.metadata.tables)
        )


if __name__ == "__main__":
    unittest.main()
