from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.rift.entry_repository import RiftEntrySqlRepository
from nonebot_plugin_xiuxian_2.features.rift.generation_repository import RiftGenerationSqlRepository
from nonebot_plugin_xiuxian_2.features.rift.migrations import apply_rift_entry_schema, apply_rift_world_generation
from tests.test_db_backend import db_backend


class RiftEntryRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="rift-entry-")
        self.database = Path(self.temp.name) / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute("DROP TABLE rift_entries")
            conn.executemany("INSERT INTO user_xiuxian(user_id) VALUES(?)", [("u",), ("v",)])
            conn.execute("DROP TABLE rift_entries")
            conn.executemany("INSERT INTO user_cd(user_id,type) VALUES(?,0)", [("u",), ("v",)])
            conn.execute("DROP TABLE rift_entries")
            conn.executemany("INSERT INTO back(user_id,goods_id,goods_num,bind_num) VALUES(?,7,1,1)", [("u",), ("v",)])
        with DatabaseUnitOfWork(self.database) as uow:
            apply_rift_world_generation(uow)
            apply_rift_entry_schema(uow)
        self.plan = {
            "name": "entry",
            "rank": 1,
            "time": 60,
            "target_node_id": "trial-1",
            "target_node_name": "问心台",
        }
        self.world = RiftGenerationSqlRepository(self.database).generate("generation-1", "global", self.plan).state
        self.repository = RiftEntrySqlRepository(self.database)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def enter(self, operation_id="entry-1", user_id="u", **changes):
        values = {
            "rift_key": "global",
            "rift_data": self.plan,
            "duration": 60,
            "expected_generation_id": self.world["generation_id"],
            "expected_revision": self.world["revision"],
            "stamina_cost": 6,
            "expected_stamina": 100,
        }
        values.update(changes)
        return self.repository.enter(operation_id, user_id, **values)


if __name__ == "__main__":
    unittest.main()
