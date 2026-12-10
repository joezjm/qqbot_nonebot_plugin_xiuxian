from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.back.migrations import apply_recovery_item
from nonebot_plugin_xiuxian_2.features.back.recovery_item_application import (
    RecoveryItemApplication,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from tests.test_db_backend import db_backend


class RecoveryItemApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "recovery-item.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s, %s, %s)",
                ("user", 1000, 100, 200, 80, 120),
            )
            conn.execute(
                "INSERT INTO back VALUES (%s, %s, %s, %s, %s, %s)",
                ("user", 15001, 3, 2, 0, 4),
            )
        with DatabaseUnitOfWork(self.database) as uow:
            apply_recovery_item(uow)
        self.application = RecoveryItemApplication(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            user = conn.execute(
                "SELECT exp,hp,mp,atk,user_stamina FROM user_xiuxian "
                "WHERE user_id=%s",
                ("user",),
            ).fetchone()
            item = conn.execute(
                "SELECT goods_num,bind_num,day_num,all_num FROM back "
                "WHERE user_id=%s AND goods_id=%s",
                ("user", 15001),
            ).fetchone()
            operation_count = conn.execute(
                "SELECT COUNT(*) FROM recovery_item_operations"
            ).fetchone()[0]
        return tuple(map(int, user)), tuple(map(int, item)), int(operation_count)

    def test_hp_mp_recovery_consumes_item_and_updates_state_atomically(self) -> None:
        result = self.application.apply(
            "recovery-1",
            "user",
            15001,
            2,
            mode="hp_mp",
            hp_gain=200,
            mp_gain=500,
        )

        self.assertEqual((result.status, result.hp_after, result.mp_after), ("applied", 300, 700))
        self.assertEqual(self.state(), ((1000, 300, 700, 80, 120), (1, 0, 2, 6), 1))

    def test_full_recovery_resets_hp_mp_and_attack_from_exp(self) -> None:
        result = self.application.apply("recovery-full", "user", 15001, 1, mode="full")

        self.assertEqual((result.hp_after, result.mp_after), (500, 1000))
        self.assertEqual(self.state(), ((1000, 500, 1000, 100, 120), (2, 1, 1, 5), 1))

    def test_stamina_recovery_updates_only_stamina(self) -> None:
        result = self.application.apply(
            "recovery-stamina",
            "user",
            15001,
            1,
            mode="stamina",
            stamina_gain=300,
            max_stamina=500,
        )

        self.assertEqual((result.stamina_before, result.stamina_after), (120, 420))
        self.assertEqual(self.state(), ((1000, 100, 200, 80, 420), (2, 1, 1, 5), 1))

    def test_duplicate_replays_recorded_result_without_mutation(self) -> None:
        first = self.application.apply(
            "recovery-repeat",
            "user",
            15001,
            1,
            mode="hp_mp",
            hp_gain=200,
            mp_gain=500,
        )
        second = self.application.apply(
            "recovery-repeat",
            "user",
            15001,
            3,
            mode="hp_mp",
            hp_gain=900,
            mp_gain=900,
        )

        self.assertEqual((first.status, second.status), ("applied", "duplicate"))
        self.assertEqual((second.quantity, second.hp_after, second.mp_after), (1, 300, 700))
        self.assertEqual(self.state(), ((1000, 300, 700, 80, 120), (2, 1, 1, 5), 1))

    def test_insufficient_item_and_missing_user_do_not_mutate_state(self) -> None:
        insufficient = self.application.apply(
            "recovery-poor",
            "user",
            15001,
            4,
            mode="hp_mp",
            hp_gain=200,
            mp_gain=500,
        )
        missing = self.application.apply(
            "recovery-missing",
            "absent",
            15001,
            1,
            mode="full",
        )

        self.assertEqual((insufficient.status, missing.status), ("item_insufficient", "user_missing"))
        self.assertEqual(self.state(), ((1000, 100, 200, 80, 120), (3, 2, 0, 4), 0))


    def test_missing_schema_is_not_created_at_request_time(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "empty.sqlite3"
            with DatabaseUnitOfWork(database) as uow:
                uow.execute(
                    "SELECT 1"

                )
                uow.execute("SELECT 1")

            with self.assertRaises(mysql_client.OperationalError):
                RecoveryItemApplication(database).apply(
                    "missing-schema", "user", 15001, 1, mode="full"
                )

            with DatabaseUnitOfWork(database) as uow:
                self.assertIsNone(
                    uow.query_one(
                        "SELECT name FROM sqlite_master WHERE type='table' "
                        "AND name='recovery_item_operations'"
                    )
                )

    def test_migration_is_routed_only_to_game_database(self) -> None:
        migrations = build_migrations()
        routed = {
            key: {migration.version for migration in migrations_for_database(migrations, key)}
            for key in ("game_db", "player_db", "trade_db", "impart_db", "message_db")
        }

        self.assertIn("back.010", routed["game_db"])
        for key in routed:
            if key != "game_db":
                self.assertNotIn("back.010", routed[key])


if __name__ == "__main__":
    unittest.main()
