import asyncio
import importlib
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import nonebot
from nonebot.exception import FinishedException

nonebot.init()

from nonebot_plugin_xiuxian_2.compatibility.legacy_dungeon_explore import (
    DungeonExploreOperationResult,
    DungeonExploreOperationService,
)
from nonebot_plugin_xiuxian_2.features.dungeon.transaction_service import (
    DungeonExploreOperationResult as ShimDungeonExploreOperationResult,
    DungeonExploreOperationService as ShimDungeonExploreOperationService,
)
from nonebot_plugin_xiuxian_2.features.combat_settlement.engine import (
    resolve_final_user_statuses,
)
from tests.test_db_backend import db_backend

dungeon_plugin = importlib.import_module(
    "nonebot_plugin_xiuxian_2.features.dungeon.presentation.dungeon_commands"
)


class DungeonExploreOperationServiceTests(unittest.TestCase):


    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s,%s,%s,%s,%s)",
                ("u", 80, 30, 100, 1000),
            )
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO user_cd VALUES (%s,%s,%s)", ("u", 0, "0"))
            conn.execute(
                "SELECT 1"


            )
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO player_dungeon_status VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                ("u", "d", "D", "not_started", 0, 3, "2026-07-15", 1, "reset-1"),
            )
            conn.execute(
                "SELECT 1"

            )
        self.service = DungeonExploreOperationService(self.game, self.player)

    def tearDown(self):
        self.temp.cleanup()

    def plan(self, **changes):
        plan = {
            "expected_status": {
                "dungeon_id": "d",
                "dungeon_name": "D",
                "dungeon_status": "not_started",
                "current_layer": 0,
                "total_layers": 3,
                "last_reset_date": "2026-07-15",
                "reset_generation": 1,
                "reset_operation_id": "reset-1",
            },
            "team": None,
            "members": [
                {
                    "user_id": "u",
                    "expected": {
                        "hp": 80,
                        "mp": 30,
                        "stone": 100,
                        "exp": 1000,
                        "cd_type": 0,
                    },
                    "final_hp": 55,
                    "final_mp": 12,
                    "stone_delta": 7,
                    "exp_delta": 9,
                    "items": [
                        {
                            "id": 9,
                            "name": "奖品",
                            "type": "道具",
                            "amount": 1,
                            "expected_num": 0,
                            "expected_bind_num": 0,
                        }
                    ],
                }
            ],
            "advance": True,
            "complete": False,
            "resolved": {"kind": "monster", "winner": 0},
            "response": {"battle_messages": [{"data": {"content": "战报"}}], "message": "首次响应"},
        }
        plan.update(changes)
        return plan

    def team_plan(self):
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s,%s,%s,%s,%s)",
                ("v", 60, 20, 200, 800),
            )
            conn.execute("INSERT INTO user_cd VALUES (%s,%s,%s)", ("v", 0, "0"))
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "INSERT INTO teams VALUES (%s,%s,%s,%s)",
                ("team", "u", '["u","v"]', 1),
            )
        plan = self.plan(
            team={
                "team_id": "team",
                "leader": "u",
                "members": ["u", "v"],
                "version": 1,
            }
        )
        plan["members"].append(
            {
                "user_id": "v",
                "expected": {
                    "hp": 60,
                    "mp": 20,
                    "stone": 200,
                    "exp": 800,
                    "cd_type": 0,
                },
                "final_hp": 45,
                "final_mp": 10,
                "stone_delta": 5,
                "exp_delta": 6,
                "items": [],
            }
        )
        return plan

    def state(self):
        with db_backend.connection(self.game) as conn:
            user = tuple(
                conn.execute(
                    "SELECT hp,mp,stone,exp FROM user_xiuxian WHERE user_id='u'"
                ).fetchone()
            )
            item = conn.execute(
                "SELECT goods_num,bind_num FROM back WHERE user_id='u' AND goods_id=9"
            ).fetchone()
            operation = conn.execute(
                "SELECT phase,result_status FROM dungeon_explore_operations "
                "WHERE operation_id='op'"
            ).fetchone() if conn.table_exists("dungeon_explore_operations") else None
        with db_backend.connection(self.player) as conn:
            dungeon = tuple(
                conn.execute(
                    "SELECT dungeon_status,current_layer FROM player_dungeon_status "
                    "WHERE user_id='u'"
                ).fetchone()
            )
        return user, tuple(item) if item else None, dungeon, tuple(operation) if operation else None


if __name__ == "__main__":
    unittest.main()
