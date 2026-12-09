import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.mixelixir.harvest_level_upgrade_repository import MixelixirHarvestLevelUpgradeSqlRepository
from nonebot_plugin_xiuxian_2.features.mixelixir.migrations import apply_mixelixir_operations
from tests.test_db_backend import db_backend

# The authoritative player column set, from xiuxian2_handle.mix_elixir_infoconfigkey.
REAL_PLAYER_FIELDS = (
    "收取时间",
    "收取等级",
    "灵田数量",
    "药材速度",
    "灵田傀儡",
    "丹药控火",
    "丹药耐药性",
    "炼丹记录",
    "炼丹经验",
)


class MixelixirHarvestLevelUpgradeRepositoryTests(unittest.TestCase):
    def build(self, temp: str, *, stone: int = 100, level: str = "1", experience: str = "100"):
        game = Path(temp) / "game.db"
        player = Path(temp) / "player.db"
        with db_backend.transaction(game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',%s)", (stone,))
        with db_backend.transaction(player) as conn:
            columns = ", ".join(f'"{field}" TEXT' for field in REAL_PLAYER_FIELDS)
            conn.execute("SELECT 1")
            conn.execute(
                'INSERT INTO mix_elixir_info(user_id,"收取等级","炼丹经验") VALUES(?,?,?)',
                ("u", level, experience),
            )
        with DatabaseUnitOfWork(game, immediate=True) as uow:
            apply_mixelixir_operations(uow)
        return game, player


if __name__ == "__main__":
    unittest.main()
