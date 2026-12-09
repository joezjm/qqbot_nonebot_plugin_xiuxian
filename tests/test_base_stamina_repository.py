import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.base.migrations import apply_base_stamina_operations
from nonebot_plugin_xiuxian_2.features.base.stamina_application import PlayerStaminaApplication
from nonebot_plugin_xiuxian_2.features.base.stamina_repository import PlayerStaminaSqlRepository
class PlayerStaminaRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.sqlite3"
        with DatabaseUnitOfWork(self.database, immediate=True) as uow:
            pass
            uow.execute("INSERT INTO user_xiuxian VALUES('u',10)")
        self.repository = PlayerStaminaSqlRepository(self.database)
    def tearDown(self) -> None:
        self.temp_dir.cleanup()
    def _stamina(self):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return int(uow.query_one("SELECT user_stamina FROM user_xiuxian WHERE user_id='u'")["user_stamina"])
if __name__ == "__main__":
    unittest.main()