import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.map.migrations import apply_map_dongfu_status_schema
from nonebot_plugin_xiuxian_2.features.dongfu.expansion_repository import DongfuExpansionSqlRepository
from tests.dongfu_fixtures import install_operation_schema
from tests.test_db_backend import db_backend


class DongfuExpansionRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',100)")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO back VALUES('u',1,2)")
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute(
                "SELECT 1"
            )
            uow.execute("INSERT INTO dongfu_status VALUES('u',1,3)")
            apply_map_dongfu_status_schema(uow)
        install_operation_schema(self.game)
        self.repo = DongfuExpansionSqlRepository(self.game, self.player)

    def tearDown(self):
        self.temp_dir.cleanup()

    def player_row(self):
        with DatabaseUnitOfWork(self.player, read_only=True) as uow:
            return uow.query_one(
                "SELECT plot_count,plant_slots,planting,plant_seed_id,plant_start,plant_finish "
                "FROM dongfu_status WHERE user_id='u'"
            )

    def game_balances(self):
        with DatabaseUnitOfWork(self.game, read_only=True) as uow:
            return (
                uow.query_one("SELECT stone FROM user_xiuxian WHERE user_id='u'")["stone"],
                uow.query_one("SELECT goods_num FROM back WHERE user_id='u'")["goods_num"],
            )

    def expand(self, operation_id):
        return self.repo.expand(
            operation_id, "u", 1, 3, 6, 20, seed_names={21001: "青灵草种"}
        )


if __name__ == "__main__":
    unittest.main()
