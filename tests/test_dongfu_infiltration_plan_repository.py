from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dongfu.infiltration_plan_repository import DongfuInfiltrationPlanSqlRepository
from nonebot_plugin_xiuxian_2.features.dongfu.migrations import apply_dongfu_event_replay, apply_dongfu_operations


class DongfuInfiltrationPlanRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.db"
        with DatabaseUnitOfWork(self.database) as uow:
            apply_dongfu_operations(uow)
            apply_dongfu_event_replay(uow)
        self.repository = DongfuInfiltrationPlanSqlRepository(self.database)
        self.request = {"random": True, "target_name": ""}
        self.plan = {
            "visitor_id": "v",
            "target_id": "t",
            "target_name": "道友",
            "settlement": "success",
            "rewards": [[1, "灵草", "药材", 2]],
            "slot_no": 1,
        }

    def tearDown(self) -> None:
        self.temp_dir.cleanup()


    def test_reused_id_with_changed_request_or_user_is_rejected(self) -> None:
        self.repository.prepare("op", "v", self.request, self.plan)

        changed_request = self.repository.get(
            "op", "v", {"random": False, "target_name": "道友"}
        )
        changed_user = self.repository.get("op", "other", self.request)

        self.assertEqual(changed_request.status, "operation_conflict")
        self.assertEqual(changed_user.status, "operation_conflict")


if __name__ == "__main__":
    unittest.main()
