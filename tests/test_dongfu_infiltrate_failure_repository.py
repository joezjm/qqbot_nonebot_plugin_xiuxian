from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.dongfu.application import DongfuApplication
from nonebot_plugin_xiuxian_2.features.dongfu.infiltrate_failure_repository import (
    DongfuInfiltrateFailureSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.dongfu.migrations import (
    apply_dongfu_infiltrate_failure,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class DongfuInfiltrateFailureSqlRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.sqlite3"
        self.player_database = root / "player.sqlite3"
        with DatabaseUnitOfWork(self.game_database) as uow:
            uow.execute("DROP TRIGGER infiltration_fault")
            uow.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES(?,?)", ("u", 1000))
            apply_dongfu_infiltrate_failure(uow)
        with DatabaseUnitOfWork(self.player_database) as uow:
            uow.execute(
                "SELECT 1"


            )
            uow.executemany(
                "INSERT INTO dongfu_status VALUES(?,?,?,?,?,?,?,?)",
                (
                    ("u", 1, "", 0, 0, "", 0, 0),
                    ("t", 1, "", 0, 0, "", 0, 1),
                ),
            )
        self.repository = DongfuInfiltrateFailureSqlRepository(
            self.game_database, self.player_database
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def settle(self, operation_id: str = "op", **overrides: object):
        values: dict[str, object] = {
            "day": "2026-07-13",
            "mode_field": "infiltrate_active_count",
            "loss": 200,
            "consume_guard": True,
        }
        values.update(overrides)
        return self.repository.settle(
            operation_id,
            "u",
            "t",
            str(values["day"]),
            str(values["mode_field"]),
            3,
            3,
            int(values["loss"]),
            bool(values["consume_guard"]),
        )

    def state(self) -> tuple[int, tuple[str, int], tuple[str, int, int]]:
        with DatabaseUnitOfWork(self.game_database) as uow:
            stone = int(
                uow.query_one("SELECT stone FROM user_xiuxian WHERE user_id=?", ("u",))["stone"]
            )
        with DatabaseUnitOfWork(self.player_database) as uow:
            visitor = uow.query_one(
                "SELECT infiltrate_date,infiltrate_active_count FROM dongfu_status WHERE user_id=?",
                ("u",),
            )
            target = uow.query_one(
                "SELECT intrude_date,intrude_count,patrol_guard FROM dongfu_status WHERE user_id=?",
                ("t",),
            )
        return (
            stone,
            (str(visitor["infiltrate_date"]), int(visitor["infiltrate_active_count"])),
            (
                str(target["intrude_date"]),
                int(target["intrude_count"]),
                int(target["patrol_guard"]),
            ),
        )


if __name__ == "__main__":
    unittest.main()
