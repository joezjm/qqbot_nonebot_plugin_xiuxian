from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.back.migrations import apply_three_cultivation_pill
from nonebot_plugin_xiuxian_2.features.back.three_cultivation_pill_application import ThreeCultivationPillApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class ThreeCultivationPillApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "three-cultivation-pill.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s,%s,%s,%s,%s,%s)",
                ("user", 1000, 200, 600, 100, 1500),
            )
            conn.execute("INSERT INTO back VALUES (%s,%s,%s,%s)", ("user", 20022, 3, 2))
        with DatabaseUnitOfWork(self.database) as uow:
            apply_three_cultivation_pill(uow)
        self.application = ThreeCultivationPillApplication(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            user = conn.execute(
                "SELECT exp,hp,mp,atk,power FROM user_xiuxian WHERE user_id=%s", ("user",)
            ).fetchone()
            item = conn.execute(
                "SELECT goods_num,bind_num FROM back WHERE user_id=%s AND goods_id=%s",
                ("user", 20022),
            ).fetchone()
            count = conn.execute("SELECT COUNT(*) FROM three_cultivation_pill_operations").fetchone()[0]
        return tuple(map(int, user)), tuple(map(int, item)), int(count)

    def apply(self, operation_id="pill-1", quantity=2, requested_exp=900, **overrides):
        args = {
            "operation_id": operation_id,
            "user_id": "user",
            "item_id": 20022,
            "quantity": quantity,
            "requested_exp": requested_exp,
            "max_exp": 1500,
            "power_multiplier": 1.5,
        }
        args.update(overrides)
        return self.application.apply(**args)


if __name__ == "__main__":
    unittest.main()
