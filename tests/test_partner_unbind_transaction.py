import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import PartnerUnbindService
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.numeric import as_int_like
from tests.test_db_backend import db_backend


class PartnerUnbindTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("DROP TABLE partner")
            conn.executemany("INSERT INTO user_xiuxian VALUES(%s)", [("a",), ("b",)])
        with db_backend.transaction(self.player) as conn:
            conn.execute("DROP TABLE partner")
            conn.executemany("INSERT INTO partner VALUES(%s,%s,%s,%s)", [("a", "b", "2026-07-01 00:00:00", 8), ("b", "a", "2026-07-01 00:00:00", 9)])
        self.service = PartnerUnbindService(self.game, self.player)

    def tearDown(self):
        self.temp.cleanup()

    def apply(self, operation="op", *, affection=8, checked_at="2026-07-13 00:00:00"):
        return self.service.apply(operation, "a", "b", expected_user_bind_time="2026-07-01 00:00:00", expected_partner_bind_time="2026-07-01 00:00:00", expected_user_affection=affection, expected_partner_affection=9, checked_at=checked_at, minimum_days=7)

    def state(self):
        with db_backend.connection(self.player) as conn:
            return [tuple(row) for row in conn.execute("SELECT user_id,partner_id,bind_time,affection FROM partner ORDER BY user_id").fetchall()]


    def legacy_affection(self, first="8", second="9", affinity="TEXT"):
        with db_backend.transaction(self.player) as conn:
            conn.execute("DROP TABLE partner")
            conn.execute("DROP TABLE partner")
            conn.executemany("INSERT INTO partner VALUES(%s,%s,%s,%s)", [
                ("a", "b", "2026-07-01 00:00:00", first),
                ("b", "a", "2026-07-01 00:00:00", second),
            ])
        with db_backend.transaction(self.game) as conn:
            conn.execute("DROP TABLE partner")
            conn.execute("DROP TABLE partner")

    def snapshot(self):
        result = []
        for database in (self.game, self.player):
            with db_backend.connection(database) as conn:
                tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
                result.append({r[0]: [tuple(row) for row in conn.execute(f'SELECT * FROM "{r[0]}" ORDER BY rowid').fetchall()] for r in tables})
        return result

    def apply_numeric(self, first=8, second=9, operation="numeric"):
        return self.service.apply(operation, "a", "b",
            expected_user_bind_time="2026-07-01 00:00:00",
            expected_partner_bind_time="2026-07-01 00:00:00",
            expected_user_affection=first, expected_partner_affection=second,
            checked_at="2026-07-13 00:00:00")


if __name__ == "__main__":
    unittest.main()
