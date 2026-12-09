from __future__ import annotations

import tempfile
import unittest

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.lunhui.application import LunhuiApplication
from nonebot_plugin_xiuxian_2.features.lunhui.repository import LunhuiRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema


class LunhuiApplicationTest(unittest.TestCase):
    def test_repository_defers_legacy_service_import_until_use(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = LunhuiRepository(f"{directory}/game.db")
            self.assertIsNone(repository._reset_service)
            self.assertIsNone(repository._recall_service)
            self.assertIsNone(repository._settle_service)


    def test_execute_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = f"{directory}/game.db"
            with DatabaseUnitOfWork(database) as uow:
                apply_platform_schema(uow)
            app = LunhuiApplication(database)
            first = app.execute(operation_id="op-1", user_id="u")
            second = app.execute(operation_id="op-1", user_id="u")
            self.assertEqual(first.operation_id, second.operation_id)
            self.assertTrue(second.replayed)


if __name__ == "__main__":
    unittest.main()
