from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.rift.migrations import apply_rift_demon_token_player_schema, apply_rift_settlement_operations
from nonebot_plugin_xiuxian_2.features.rift.settlement_repository import RiftSettlementSqlRepository
from tests.test_db_backend import db_backend


class FixedClock:
    def __init__(self, hour: int = 12) -> None:
        self.value = datetime(2026, 9, 25, hour, tzinfo=timezone.utc)

    def now(self):
        return self.value


class RiftSettlementRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="rift-settlement-")
        root = Path(self.temp.name)
        self.game_db, self.player_db = root / "game.db", root / "player.db"
        self.rift = {"name": "settlement", "rank": 2, "time": 30}
        with db_backend.transaction(self.game_db) as conn:
            conn.execute("DROP TABLE rift_settlement_operations")
            conn.execute("DROP TABLE rift_settlement_operations")
            conn.execute("DROP TABLE rift_settlement_operations")
            conn.execute("DROP TABLE rift_settlement_operations")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',1000,500,100,80)")
            conn.execute("INSERT INTO user_cd VALUES('u',3,'2026-09-25T10:00:00+00:00','30')")
            conn.execute("INSERT INTO rift_entries VALUES('u',%s,'active')", (json.dumps(self.rift),))
        with db_backend.transaction(self.player_db) as conn:
            conn.execute("DROP TABLE rift_settlement_operations")
            conn.execute("INSERT INTO rift VALUES('u','preserved')")
            conn.execute("DROP TABLE rift_settlement_operations")
            conn.execute("INSERT INTO statistics VALUES('u',7)")
        with DatabaseUnitOfWork(self.game_db) as uow:
            apply_rift_settlement_operations(uow)
        with DatabaseUnitOfWork(self.player_db) as uow:
            apply_rift_demon_token_player_schema(uow)
        with db_backend.transaction(self.player_db) as conn:
            conn.execute('UPDATE rift SET "explore_count"=7 WHERE user_id=\'u\'')
        self.repository = RiftSettlementSqlRepository(self.game_db, self.player_db, clock=FixedClock())
        self.user = {"stone": 1000, "exp": 500, "hp": 100, "mp": 80}
        self.outcome = {
            "delta": {"stone": 250, "exp": 75, "hp": -30, "mp": -20},
            "items": [{"id": 300, "name": "loot", "type": "weapon", "amount": 1}],
            "statistics": {"秘境次数": 1},
            "message": "fixed settlement",
        }

    def tearDown(self) -> None:
        self.temp.cleanup()

    def settle(self, operation_id="settle-op", **changes):
        values = {
            "user_id": "u",
            "expected_rift": self.rift,
            "expected_user": self.user,
            "expected_explore_count": 7,
            "outcome": self.outcome,
            "max_goods_num": 1000,
        }
        values.update(changes)
        return self.repository.settle(operation_id, **values)


    @staticmethod
    def _snapshot(case):
        with db_backend.connection(case.game_db) as conn:
            game = {
                "user": tuple(conn.execute("SELECT stone,exp,hp,mp FROM user_xiuxian WHERE user_id='u'").fetchone()),
                "loot": conn.execute("SELECT goods_num,bind_num FROM back WHERE user_id='u' AND goods_id=300").fetchone(),
                "entry": tuple(conn.execute("SELECT rift_data,status FROM rift_entries WHERE user_id='u'").fetchone()),
                "cd": tuple(conn.execute("SELECT type,create_time,scheduled_time FROM user_cd WHERE user_id='u'").fetchone()),
                "receipt": conn.execute("SELECT COUNT(*) FROM rift_settlement_operations").fetchone()[0],
            }
        with db_backend.connection(case.player_db) as conn:
            player = {
                "rift": tuple(conn.execute("SELECT explore_count FROM rift WHERE user_id='u'").fetchone()),
                "stats": tuple(conn.execute("SELECT \"existing_stat\",\"秘境次数\" FROM statistics WHERE user_id='u'").fetchone()),
            }
        return game, player


if __name__ == "__main__":
    unittest.main()
