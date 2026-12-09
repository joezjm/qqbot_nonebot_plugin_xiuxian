from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.rift.key_event_repository import RiftKeyEventSqlRepository
from nonebot_plugin_xiuxian_2.features.rift.migrations import apply_rift_demon_token_player_schema, apply_rift_key_event_operations
from tests.test_db_backend import db_backend


class FixedClock:
    def now(self):
        return datetime(2026, 9, 25, tzinfo=timezone.utc)


class RiftKeyEventRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="rift-key-event-")
        root = Path(self.temp.name)
        self.game_db, self.player_db = root / "game.db", root / "player.db"
        self.rift = {"name": "key", "rank": 2, "time": 30}
        with db_backend.transaction(self.game_db) as conn:
            conn.execute("DROP TABLE rift_key_event_operations")
            conn.execute("DROP TABLE rift_key_event_operations")
            conn.execute("DROP TABLE rift_key_event_operations")
            conn.execute("DROP TABLE rift_key_event_operations")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',1000,500,100,80)")
            conn.execute("INSERT INTO user_cd VALUES('u',3,'now','30')")
            conn.execute("INSERT INTO rift_entries VALUES('u',%s,'active')", (json.dumps(self.rift),))
            conn.execute("INSERT INTO back VALUES('u',20001,'key','item',1,'','',1)")
        with db_backend.transaction(self.player_db) as conn:
            conn.execute("DROP TABLE rift_key_event_operations")
            conn.execute("INSERT INTO rift VALUES('u','preserved')")
            conn.execute("DROP TABLE rift_key_event_operations")
            conn.execute("INSERT INTO statistics VALUES('u',7)")
        with DatabaseUnitOfWork(self.game_db) as uow:
            apply_rift_key_event_operations(uow)
        with DatabaseUnitOfWork(self.player_db) as uow:
            apply_rift_demon_token_player_schema(uow)
        with db_backend.transaction(self.player_db) as conn:
            conn.execute('UPDATE rift SET "explore_count"=9 WHERE user_id=\'u\'')
        self.repository = RiftKeyEventSqlRepository(self.game_db, self.player_db, clock=FixedClock())
        self.user = {"stone": 1000, "exp": 500, "hp": 100, "mp": 80}
        self.outcome = {
            "delta": {"stone": 250, "exp": 75, "hp": -30, "mp": -20},
            "items": [{"id": 300, "name": "loot", "type": "weapon", "amount": 1}],
            "progress_reward": {"id": 20018, "name": "token", "type": "item", "amount": 1},
            "statistics": {"秘境打怪": 1, "秘境次数": 1},
            "message": "fixed key event",
        }

    def tearDown(self) -> None:
        self.temp.cleanup()

    def settle(self, operation_id="key-op", **changes):
        values = {
            "user_id": "u",
            "item_id": 20001,
            "expected_rift": self.rift,
            "expected_user": self.user,
            "expected_explore_count": 9,
            "outcome": self.outcome,
            "max_goods_num": 1000,
        }
        values.update(changes)
        return self.repository.settle(operation_id, **values)


if __name__ == "__main__":
    unittest.main()
