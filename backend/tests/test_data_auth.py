import os
import sys
import unittest
from unittest.mock import patch

from fastapi import HTTPException

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data.auth import data_api_key_for_env, require_data_api_key  # noqa: E402
from src.data.router import data_router  # noqa: E402


class DataApiAuthTest(unittest.TestCase):
    def test_local_development_has_a_documented_default_key(self) -> None:
        self.assertEqual(data_api_key_for_env(False, None), "local-dev-data-key")

    def test_production_requires_configured_key(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "DATA_API_KEY"):
            data_api_key_for_env(True, None)

    def test_wrong_or_missing_key_is_rejected(self) -> None:
        with patch("src.data.auth.DATA_API_KEY", "expected"):
            for provided in (None, "wrong"):
                with self.subTest(provided=provided):
                    with self.assertRaises(HTTPException) as raised:
                        require_data_api_key(provided)
                    self.assertEqual(raised.exception.status_code, 401)

    def test_correct_key_is_accepted(self) -> None:
        with patch("src.data.auth.DATA_API_KEY", "expected"):
            self.assertIsNone(require_data_api_key("expected"))

    def test_mutations_are_post_only_and_full_reset_is_not_an_endpoint(self) -> None:
        routes = {route.path: route.methods for route in data_router.routes}
        self.assertNotIn("/reset_all_years", routes)
        for path in ("/reset_curr_year", "/update_curr_year", "/refresh_teams"):
            self.assertEqual(routes[path], {"POST"})


if __name__ == "__main__":
    unittest.main()
