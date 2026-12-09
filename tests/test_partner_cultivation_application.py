from __future__ import annotations

from tests import mysql_client
import importlib
import tempfile
import unittest
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.numeric import normalize_user_row
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.buff.migrations import (
    apply_partner_cultivation_operations,
    apply_partner_cultivation_player_schema,
    apply_partner_token_usage,
)
from nonebot_plugin_xiuxian_2.features.buff.partner_cultivation_application import (
    PartnerCultivationApplication,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from tests.test_db_backend import db_backend


class FixedClock:
    def __init__(self, timestamp: float) -> None:
        self.timestamp = timestamp

    def now(self) -> datetime:
        return datetime.fromtimestamp(self.timestamp, timezone.utc)


class PartnerCultivationApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(?,?,0,1,1,1,0)",
                [("a", 1000), ("b", 2000)],
            )
        with DatabaseUnitOfWork(self.game) as uow:
            apply_partner_cultivation_operations(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            apply_partner_token_usage(uow)
            apply_partner_cultivation_player_schema(uow)
            uow.executemany(
                "INSERT INTO partner(user_id,partner_id,affection) VALUES(?,?,?)",
                [("a", "b", 3), ("b", "a", 4)],
            )
            uow.executemany(
                "INSERT INTO partner_two_exp_usage(user_id,used_count) VALUES(?,0)",
                [("a",), ("b",)],
            )
        self.app = PartnerCultivationApplication(
            self.game, self.player, clock=FixedClock(1000)
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def apply(self, operation_id: str = "op", **overrides):
        values = {
            "expected_exp_1": 1000,
            "expected_exp_2": 2000,
            "exp_1": 100,
            "exp_2": 200,
            "used_count": 2,
            "power_1": 1,
            "power_2": 2,
            "hp_1": 3,
            "mp_1": 4,
            "atk_1": 5,
            "hp_2": 6,
            "mp_2": 7,
            "atk_2": 8,
            "expected_affection_1": 3,
            "expected_affection_2": 4,
            "affection_1": 40,
            "affection_2": 20,
            "expected_used_count_1": 0,
            "expected_used_count_2": 0,
        }
        values.update(overrides)
        return self.app.apply(operation_id, "a", "b", **values)

    @staticmethod
    def ensure_nonebot_initialized() -> None:
        import nonebot

        try:
            nonebot.get_driver()
        except ValueError:
            nonebot.init()

    def state(self):
        with db_backend.connection(self.game) as conn:
            users = conn.execute(
                "SELECT user_id,exp,power FROM user_xiuxian ORDER BY user_id"
            ).fetchall()
        with db_backend.connection(self.player) as conn:
            usage = conn.execute(
                "SELECT user_id,used_count FROM partner_two_exp_usage ORDER BY user_id"
            ).fetchall()
            affection = conn.execute(
                "SELECT user_id,affection FROM partner ORDER BY user_id"
            ).fetchall()
            statistics = conn.execute(
                'SELECT user_id,"双修次数" FROM statistics ORDER BY user_id'
            ).fetchall()
        return users, usage, affection, statistics


    def legacy_affection_storage(self, first="3", second="4") -> None:
        with db_backend.transaction(self.player) as conn:
            conn.execute("DROP TABLE partner")
            conn.execute(
                "SELECT 1"

            )
            conn.executemany(
                "INSERT INTO partner VALUES(?,?,NULL,?)",
                [("a", "b", first), ("b", "a", second)],
            )

    def full_snapshot(self):
        snapshots = []
        for database in (self.game, self.player):
            with mysql_client.connect(database) as conn:
                snapshots.append(tuple(conn.iterdump()))
        return snapshots


    def numeric_snapshot(self, value, *, text_storage=False):
        if text_storage:
            with db_backend.transaction(self.game) as conn:
                conn.execute("ALTER TABLE user_xiuxian RENAME TO old_users")
                conn.execute(
                    "SELECT 1"


                )
                conn.execute("INSERT INTO user_xiuxian SELECT * FROM old_users")
                conn.execute("DROP TABLE partner")
        with db_backend.transaction(self.game) as conn:
            conn.execute("UPDATE user_xiuxian SET exp=? WHERE user_id='b'", (value,))
        with db_backend.connection(self.game) as conn:
            raw = conn.execute("SELECT exp FROM user_xiuxian WHERE user_id='b'").fetchone()[0]
        self.ensure_nonebot_initialized()
        from nonebot_plugin_xiuxian_2.features.buff.relation_utils import safe_int

        return raw, safe_int(normalize_user_row({"exp": raw})["exp"])

    def assert_numeric_snapshot_settles_once(self, value, *, text_storage=False):
        raw, expected = self.numeric_snapshot(value, text_storage=text_storage)
        gain = 10**20
        kwargs = {"expected_exp_2": expected, "exp_2": gain}
        self.assertEqual("applied", self.apply(**kwargs).status)
        settled = self.state()
        self.assertEqual("duplicate", self.apply(**kwargs).status)
        self.assertEqual(settled, self.state())
        users, usage, affection, statistics = settled
        self.assertEqual(1100, int(float(users[0][1])))
        self.assertEqual(int(float(raw) + float(gain)), int(float(users[1][1])))
        self.assertEqual([2, 2], [row[1] for row in usage])
        self.assertEqual([43, 24], [row[1] for row in affection])
        self.assertEqual([2, 2], [row[1] for row in statistics])
        with db_backend.connection(self.game) as conn:
            self.assertEqual(1, conn.execute(
                "SELECT COUNT(*) FROM partner_cultivation_operations"
            ).fetchone()[0])


if __name__ == "__main__":
    unittest.main()
