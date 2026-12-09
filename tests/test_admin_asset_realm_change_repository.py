from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.admin_asset.level_repository import AdminLevelChangeSqlRepository
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import apply_admin_realm_changes
from nonebot_plugin_xiuxian_2.features.admin_asset.root_repository import AdminRootChangeSqlRepository


class AdminRealmChangeRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with mysql_client.connect(self.database) as connection:
            connection.execute(
                "INSERT INTO user_xiuxian VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                ("u", "练气境初期", 6000, 3000, 6000, 600, 22800, "混沌灵根", 0, "混沌灵根", "青云"),
            )

    def tearDown(self):
        self.temp.cleanup()

    def migrate(self):
        with DatabaseUnitOfWork(self.database) as uow:
            apply_admin_realm_changes(uow)


if __name__ == "__main__":
    unittest.main()
