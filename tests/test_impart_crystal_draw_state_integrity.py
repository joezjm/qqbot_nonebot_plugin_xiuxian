from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from tests import mysql_client
import tempfile
from pathlib import Path
from threading import Barrier
import unittest

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.numeric import as_int_like
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.impart.application import ImpartApplication
from nonebot_plugin_xiuxian_2.features.impart.migrations import (
    apply_impart_base_schema,
    apply_impart_crystal_and_card_operations,
    apply_impart_draw_player_statistics,
    apply_impart_exact_crystal_balances,
)


class ImpartCrystalDrawStateIntegrityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        self.game = root / "game.db"
        self.impart = root / "impart.db"
        self.player = root / "player.db"
        with DatabaseUnitOfWork(self.impart) as uow:
            apply_impart_base_schema(uow)
            apply_impart_crystal_and_card_operations(uow)
            apply_impart_exact_crystal_balances(uow)
            uow.execute(
                "INSERT INTO xiuxian_impart(user_id,stone_num,wish,exp_day) VALUES(?,?,?,?)",
                ("actor", 100, 7, 5),
            )
            uow.execute(
                "INSERT INTO xiuxian_impart(user_id,stone_num,wish,exp_day) VALUES(?,?,?,?)",
                ("other", 777, 2, 9),
            )
        with DatabaseUnitOfWork(self.player) as uow:
            apply_impart_draw_player_statistics(uow)
        self.app = ImpartApplication(
            self.game,
            impart_database=self.impart,
            player_database=self.player,
        )
        self.definitions = {"A": {"type": "impart_atk_per", "vale": 0.1}}

    def tearDown(self) -> None:
        self.directory.cleanup()

    def _draw(
        self,
        operation_id: str,
        *,
        user_id: str = "actor",
        expected_stone: int = 100,
        expected_wish: int = 7,
        cost: int = 20,
        requested_pulls: int = 2,
    ):
        return self.app.crystal_draw(
            operation_id=operation_id,
            user_id=user_id,
            expected_stone=expected_stone,
            expected_wish=expected_wish,
            cost=cost,
            new_wish=9,
            exp_minutes=60,
            cards=("A",),
            card_definitions=self.definitions,
            statistics_user_id=user_id,
            statistics={
                "传承祈愿": cost,
                "传承祈愿次数": requested_pulls,
                "思恋结晶消耗": cost,
                "虚神界时间获取": 60,
                "传承保底次数": 0,
            },
            requested_pulls=requested_pulls,
        )

    def _rows(self, database: Path, sql: str, params=()):
        with DatabaseUnitOfWork(database, read_only=True) as uow:
            return [tuple(row.values()) for row in uow.query_all(sql, params)]

    def _state(self, user_id: str):
        return self._rows(
            self.impart,
            "SELECT rowid,stone_num,wish,exp_day FROM xiuxian_impart "
            "WHERE user_id=? ORDER BY rowid",
            (user_id,),
        )

    def _snapshot(self):
        return (
            self._rows(self.impart, "SELECT * FROM xiuxian_impart ORDER BY rowid"),
            self._rows(self.impart, "SELECT * FROM impart_cards ORDER BY user_id,card_name"),
            self._rows(self.impart, "SELECT * FROM impart_crystal_draw_operations ORDER BY operation_id"),
            self._rows(self.player, "SELECT * FROM statistics ORDER BY user_id"),
        )

    def _add_mirror(self, user_id: str, stone_num: int | str | None = None) -> None:
        with DatabaseUnitOfWork(self.impart) as uow:
            source = uow.query_one(
                "SELECT stone_num,stone_num_exact,wish,exp_day FROM xiuxian_impart WHERE user_id=? ORDER BY rowid LIMIT 1",
                (user_id,),
            )
            if source is None:
                self.fail(f"missing fixture state for {user_id}")
            uow.execute(
                "INSERT INTO xiuxian_impart(user_id,stone_num,stone_num_exact,"
                "stone_num_precision_state,wish,exp_day) VALUES(?,?,?,'exact',?,?)",
                (
                    user_id,
                    source["stone_num"] if stone_num is None else stone_num,
                    str(source["stone_num_exact"] if stone_num is None else stone_num),
                    source["wish"],
                    source["exp_day"],
                ),
            )


if __name__ == "__main__":
    unittest.main()
