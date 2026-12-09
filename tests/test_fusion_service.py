from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.fusion.fusion_service import FusionService
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from tests.test_db_backend import db_backend


class FusionServiceTests(unittest.TestCase):


    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "fusion.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("DROP TRIGGER ignore_fusion_receipt")
            conn.execute("DROP TRIGGER ignore_fusion_receipt")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("user", 100))
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s, %s, %s)", ("user", 1, "material", "道具", 5, 0))
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s, %s, %s)", ("user", 20006, "protection", "道具", 1, 0))
        self.service = FusionService(self.database)
        self.service.get_result("schema-probe")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            stone = int(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()[0])
            items = {int(row[0]): int(row[1]) for row in conn.execute("SELECT goods_id, goods_num FROM back WHERE user_id=%s", ("user",)).fetchall()}
            return stone, items

    def target_binding(self) -> int:
        with db_backend.connection(self.database) as conn:
            row = conn.execute("SELECT bind_num FROM back WHERE user_id=%s AND goods_id=%s", ("user", 2)).fetchone()
            return int(row[0]) if row else 0

    def apply(self, operation_id, successful, protection_item_id=None):
        return self.service.apply(operation_id, "user", 30, {1: 2}, 2, "target", "装备", successful=successful, protection_item_id=protection_item_id, max_goods_num=999)


if __name__ == "__main__":
    unittest.main()
