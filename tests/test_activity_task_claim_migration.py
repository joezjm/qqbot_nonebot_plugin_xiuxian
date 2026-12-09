from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.activity_reward.migrations import (
    apply_activity_task_claim,
    apply_activity_task_claim_legacy_receipts,
)
from nonebot_plugin_xiuxian_2.features.activity_reward.task_claim_application import ActivityTaskClaimApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema

ROOT = Path(__file__).resolve().parents[1]


class ActivityTaskClaimMigrationTests(unittest.TestCase):
    @staticmethod
    def _seed_legacy_receipt(activity: Path) -> None:
        with DatabaseUnitOfWork(activity) as uow:
            uow.execute(
                "CREATE TABLE activity_task_claim_operations("
                "operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,"
                "created_at TEXT NOT NULL)"
            )
            payload = json.dumps([
                "u1", "festival-1", [["daily-1", "daily", "2026-09-30", 2, "灵石x50", "签到两次"]],
                50, [], 100,
            ], ensure_ascii=True, separators=(",", ":"))
            result = json.dumps([["签到两次", "灵石x50"]], ensure_ascii=True, separators=(",", ":"))
            uow.execute(
                "INSERT INTO activity_task_claim_operations VALUES(?,?,?,?)",
                ("legacy-task-claim", payload, result, "2026-09-30T00:00:00"),
            )


if __name__ == "__main__":
    unittest.main()
