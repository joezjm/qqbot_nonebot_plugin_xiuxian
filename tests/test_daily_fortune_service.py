from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import OperationConflictError
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.daily_fortune.application import DailyFortuneApplication
from nonebot_plugin_xiuxian_2.features.daily_fortune.migrations import apply_daily_fortune


def _application(database: Path) -> DailyFortuneApplication:
    with DatabaseUnitOfWork(database) as uow:
        apply_platform_schema(uow)
        apply_daily_fortune(uow)
    return DailyFortuneApplication(str(database))


class DailyFortuneServiceTests(unittest.TestCase):


    def test_operation_payload_conflict_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            app = _application(Path(directory) / "game.db")
            app.claim(user_id="u", operation_id="same", date="2026-09-12")
            with self.assertRaises(OperationConflictError):
                app.claim(user_id="other", operation_id="same", date="2026-09-12")


if __name__ == "__main__":
    unittest.main()
