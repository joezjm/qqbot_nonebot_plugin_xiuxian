from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.rift.demon_token_repository import RiftDemonTokenBattleSqlRepository
from nonebot_plugin_xiuxian_2.features.rift.migrations import apply_rift_demon_token_operations, apply_rift_demon_token_player_schema
from tests.test_db_backend import db_backend


class FixedClock:
    def now(self):
        return datetime(2026, 9, 25, tzinfo=timezone.utc)


class RiftDemonTokenRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="rift-demon-token-")
        root = Path(self.temp.name)
        self.game_db, self.player_db = root / "game.db", root / "player.db"
        self.rift = {"name": "boss", "rank": 4}
        with db_backend.transaction(self.game_db) as conn:
            conn.execute("DROP TABLE rift_demon_token_battle_operations")
            conn.execute("DROP TABLE rift_demon_token_battle_operations")
            conn.execute("DROP TABLE rift_demon_token_battle_operations")
            conn.execute("DROP TABLE rift_demon_token_battle_operations")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',1000,500,100,80)")
            conn.execute("INSERT INTO user_cd VALUES('u',3,'now','30')")
            conn.execute("INSERT INTO rift_entries VALUES('u',%s,'active')", (json.dumps(self.rift),))
            conn.execute("INSERT INTO back VALUES('u',20018,'token','item',1,'','',1)")
        with db_backend.transaction(self.player_db) as conn:
            conn.execute("DROP TABLE rift_demon_token_battle_operations")
            conn.execute("INSERT INTO rift VALUES('u','preserved')")
            conn.execute("DROP TABLE rift_demon_token_battle_operations")
            conn.execute("INSERT INTO statistics VALUES('u',7)")
        with DatabaseUnitOfWork(self.game_db) as uow:
            apply_rift_demon_token_operations(uow)
        with DatabaseUnitOfWork(self.player_db) as uow:
            apply_rift_demon_token_player_schema(uow)
        with db_backend.transaction(self.player_db) as conn:
            conn.execute('UPDATE rift SET "explore_count"=3 WHERE user_id=\'u\'')
        self.repository = RiftDemonTokenBattleSqlRepository(
            self.game_db, self.player_db, clock=FixedClock()
        )
        self.user = {"stone": 1000, "exp": 500, "hp": 100, "mp": 80}
        self.outcome = {
            "delta": {"stone": 250, "exp": 75, "hp": -30, "mp": -20},
            "items": [{"id": 300, "name": "loot", "type": "weapon", "amount": 1}],
            "statistics": {"秘境打怪": 1, "秘境次数": 1},
            "message": "fixed win",
        }

    def tearDown(self) -> None:
        self.temp.cleanup()

    def settle(self, operation_id="boss-op", **changes):
        values = {
            "user_id": "u",
            "item_id": 20018,
            "expected_rift": self.rift,
            "expected_user": self.user,
            "expected_explore_count": 3,
            "outcome": self.outcome,
            "max_goods_num": 1000,
        }
        values.update(changes)
        return self.repository.settle(operation_id, **values)


    def _snapshot_state(self):
        with db_backend.connection(self.game_db) as conn:
            game = {
                "user": tuple(conn.execute("SELECT stone,exp,hp,mp FROM user_xiuxian WHERE user_id='u'").fetchone()),
                "item": tuple(conn.execute("SELECT goods_num,bind_num FROM back WHERE user_id='u' AND goods_id=20018").fetchone()),
                "loot": conn.execute("SELECT goods_num,bind_num FROM back WHERE user_id='u' AND goods_id=300").fetchone(),
                "entry": tuple(conn.execute("SELECT rift_data,status FROM rift_entries WHERE user_id='u'").fetchone()),
                "cd": tuple(conn.execute("SELECT type,create_time,scheduled_time FROM user_cd WHERE user_id='u'").fetchone()),
                "receipt": conn.execute("SELECT COUNT(*) FROM rift_demon_token_battle_operations").fetchone()[0],
            }
        with db_backend.connection(self.player_db) as conn:
            player = {
                "rift": tuple(conn.execute("SELECT explore_count FROM rift WHERE user_id='u'").fetchone()),
                "stats": tuple(conn.execute("SELECT \"existing_stat\",\"秘境打怪\",\"秘境次数\" FROM statistics WHERE user_id='u'").fetchone()),
            }
        return game, player


if __name__ == "__main__":
    unittest.main()
