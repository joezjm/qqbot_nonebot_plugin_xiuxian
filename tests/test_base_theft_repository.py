from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.base.migrations import apply_base_stone_contest_operations
from nonebot_plugin_xiuxian_2.features.base.theft_repository import BaseStoneTheftSqlRepository
class BaseStoneTheftRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.sqlite3"
        with DatabaseUnitOfWork(self.database, immediate=True) as uow:
            pass
            uow.execute("INSERT INTO user_xiuxian VALUES('thief',100,20)")
            uow.execute("INSERT INTO user_xiuxian VALUES('victim',30,20)")
            apply_base_stone_contest_operations(uow)
        self.repository = BaseStoneTheftSqlRepository(self.database)
    def tearDown(self) -> None:
        self.temp_dir.cleanup()
    def _state(self):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return {
                str(row["user_id"]): (int(row["stone"]), int(row["user_stamina"]))
                for row in uow.query_all(
                    "SELECT user_id,stone,user_stamina FROM user_xiuxian ORDER BY user_id"
                )
            }
if __name__ == "__main__":
    unittest.main()