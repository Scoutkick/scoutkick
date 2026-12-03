import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import health  # noqa: E402


class HealthTest(unittest.TestCase):
    def test_health_checks_database_and_returns_ok(self) -> None:
        with patch("main.engine.connect") as connect:
            result = health()

        connect.return_value.__enter__.return_value.execute.assert_called_once()
        self.assertEqual(result, {"status": "ok"})


if __name__ == "__main__":
    unittest.main()
