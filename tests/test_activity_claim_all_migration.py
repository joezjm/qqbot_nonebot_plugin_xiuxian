from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.activity_reward.claim_all_application import ActivityClaimAllApplication
from nonebot_plugin_xiuxian_2.features.activity_reward.migrations import (
    apply_activity_claim_all,
    apply_activity_claim_all_legacy_receipts,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

# The plan the pre-refactor plugin wrote into the legacy activity database. The
# migration validates this exact historical plan, so it must not track the
# current, larger claim-all plan.
LEGACY_STEP_NAMES = ("tasks", "pass", "boss_milestone", "boss_rank")


class ActivityClaimAllMigrationTests(unittest.TestCase):
    @staticmethod
    def _seed_legacy(database: Path) -> None:
        with DatabaseUnitOfWork(database) as uow:
            apply_activity_claim_all(uow)
            for operation_id, complete in (("legacy-done", True), ("legacy-pending", False)):
                result = json.dumps({
                    "ok": True, "text": "task reward",
                    "steps": [{"name": name, "ok": name == "tasks", "text": "task reward" if name == "tasks" else "no reward"}
                              for name in LEGACY_STEP_NAMES],
                }) if complete else ""
                uow.execute(
                    "INSERT INTO activity_claim_all_operations(operation_id,user_id,status,result_json,created_at,updated_at) "
                    "VALUES(?,?,?,?,?,?)",
                    (operation_id, "u1", "completed" if complete else "pending", result, "t0", "t1"),
                )
                for ordinal, name in enumerate(LEGACY_STEP_NAMES):
                    done = complete or ordinal == 0
                    uow.execute(
                        "INSERT INTO activity_claim_all_steps(operation_id,step_name,ordinal,status,attempts,ok,result_text,error_text,updated_at) "
                        "VALUES(?,?,?,?,?,?,?,?,?)",
                        (operation_id, name, ordinal, "completed" if done else "pending", 1 if done else 0,
                         1 if ordinal == 0 else 0 if complete else None,
                         "task reward" if ordinal == 0 else "no reward" if complete else "", "", "t1"),
                    )


if __name__ == "__main__":
    unittest.main()
