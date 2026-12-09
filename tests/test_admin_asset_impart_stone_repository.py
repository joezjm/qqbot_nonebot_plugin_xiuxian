from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.admin_asset.application import AdminAssetApplication
from nonebot_plugin_xiuxian_2.features.admin_asset.impart_stone_repository import AdminImpartStoneSqlRepository
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import (
    apply_admin_impart_stone_operations,
    apply_admin_stone_adjustment,
)
from nonebot_plugin_xiuxian_2.features.impart.migrations import (
    apply_impart_exact_crystal_balances,
    apply_impart_exact_crystal_game_receipts,
)
from tests.test_db_backend import db_backend


class AdminImpartStoneRepositoryTests(unittest.TestCase):
    def _databases(self, directory: str) -> tuple[Path, Path]:
        game = Path(directory) / "game.db"
        impart = Path(directory) / "impart.db"
        with db_backend.transaction(game) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES('u',900)")
        with DatabaseUnitOfWork(game) as uow:
            apply_admin_stone_adjustment(uow)
            apply_admin_impart_stone_operations(uow)
            apply_impart_exact_crystal_game_receipts(uow)
        with db_backend.transaction(impart) as conn:
            conn.execute("INSERT INTO xiuxian_impart VALUES('u',8)")
        with DatabaseUnitOfWork(impart) as uow:
            apply_impart_exact_crystal_balances(uow)
        return game, impart


    @staticmethod
    def _precision_state(database):
        with db_backend.connection(database) as conn:
            return tuple(conn.execute(
                "SELECT stone_num,typeof(stone_num),stone_num_exact,stone_num_precision_state "
                "FROM xiuxian_impart WHERE user_id='u'"
            ).fetchone())


if __name__ == "__main__":
    unittest.main()
