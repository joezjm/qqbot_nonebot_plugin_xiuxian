from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.activity.migrations import (
    apply_activity_state_legacy,
    apply_activity_state_schema,
    apply_activity_event_receipts,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.activity.point_shop_purchase_repository import (
    ActivityPointShopPurchaseSqlRepository,
)


class ActivityStateMigrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.database = self.root / "game.db"
        self.legacy_database = self.root / "activity" / "activity.db"
        self.legacy_database.parent.mkdir()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()


    def create_legacy_state(self) -> None:
        with mysql_client.connect(self.legacy_database) as conn:
            conn.executemany(
                "INSERT INTO activity_user(user_id,sign_days,last_sign_date) VALUES(?,?,?)",
                ((f"u{index}", index % 8, "2026-09-01") for index in range(205)),
            )
            conn.execute(
                "INSERT INTO activity_sign_log(user_id,sign_date,day_index,reward_status) "
                "VALUES('u0','2026-09-01',4,'success')"
            )
            conn.execute(
                "INSERT INTO activity_point_balance(activity_key,user_id,points) VALUES('fall','u0',17)"
            )
            conn.execute(
                "INSERT INTO activity_point_purchase_operations"
                "(operation_id,payload,quantity,cost,points,personal_count,total_count) "
                "VALUES('op1','payload',2,100,17,2,5)"
            )

    def migrate(self) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            apply_activity_state_schema(uow)
            apply_activity_state_legacy(uow)
            apply_activity_event_receipts(uow)


if __name__ == "__main__":
    unittest.main()
