"""Known-missing MySQL indexes are not reported at INFO on every start."""

from __future__ import annotations

import unittest
from unittest import mock

from nonebot_plugin_xiuxian_2.infrastructure.database import game_migrations


class _Conn:
    def __init__(self, present: bool) -> None:
        self.present = present

    def index_exists(self, table_name: str, index_name: str) -> bool:
        return self.present


def _fresh() -> None:
    game_migrations._REPORTED_MISSING.clear()


class MissingIndexReportTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(game_migrations._REPORTED_MISSING, {}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_known_unavailable_index_is_debug_only_and_reported_once(self) -> None:
        logger = mock.Mock()
        with mock.patch.object(game_migrations, "logger", logger):
            for _ in range(2):
                self.assertTrue(
                    game_migrations._skip_index_ddl(_Conn(False), "user_xiuxian", "idx_numeric", repairable=False)
                )
        self.assertEqual([], logger.info.call_args_list)
        self.assertEqual([], logger.warning.call_args_list)
        self.assertEqual(1, logger.debug.call_count)
        self.assertIn("idx_numeric", logger.debug.call_args.args[0])

    def test_a_repairable_index_is_still_a_warning(self) -> None:
        logger = mock.Mock()
        with mock.patch.object(game_migrations, "logger", logger):
            self.assertTrue(
                game_migrations._skip_index_ddl(_Conn(False), "user_cd", "idx_user_cd_user_id", repairable=True)
            )
        self.assertEqual(1, logger.warning.call_count)
        self.assertEqual([], logger.debug.call_args_list)

    def test_an_index_that_exists_needs_no_report(self) -> None:
        # The return value says "do not issue CREATE INDEX": true whether the
        # index is there or not, since on MySQL indexes come from migrations.
        logger = mock.Mock()
        with mock.patch.object(game_migrations, "logger", logger):
            self.assertTrue(game_migrations._skip_index_ddl(_Conn(True), "user_cd", "idx", repairable=True))
        self.assertEqual([], logger.mock_calls)
        self.assertEqual(set(), game_migrations._REPORTED_MISSING)


if __name__ == "__main__":
    unittest.main()
