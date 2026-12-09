import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.fusion.presentation.fusion_commands import parse_fusion_args
from nonebot_plugin_xiuxian_2.features.fusion.fusion_service import FusionService
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from tests.test_db_backend import db_backend


class FusionBatchTransactionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "fusion-batch.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("DROP TRIGGER ignore_fusion_batch_receipt")
            conn.execute("DROP TRIGGER ignore_fusion_batch_receipt")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("user", 200))
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s, %s, %s)", ("user", 1, "material", "装备", 10, 1))
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s, %s, %s)", ("user", 20006, "protection", "道具", 2, 0))
        self.service = FusionService(self.database)
        self.service.get_batch_result("schema-probe")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            stone = int(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()[0])
            inventory = {int(row[0]): (int(row[1]), int(row[2])) for row in conn.execute("SELECT goods_id, goods_num, bind_num FROM back WHERE user_id=%s", ("user",)).fetchall()}
            return stone, inventory

    def apply(self, operation_id="batch", outcomes=(True, False, False, False), **kwargs):
        return self.service.apply_batch(operation_id, "user", 30, {1: 2}, 2, "target", "装备", outcomes, protection_item_id=20006, reserved_items={1: 1}, max_goods_num=999, **kwargs)


if __name__ == "__main__":
    unittest.main()
