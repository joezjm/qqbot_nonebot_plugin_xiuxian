"""End-to-end business flows (sign-in, makeup) on MySQL, against the generated DDL.

The application code runs unchanged: ``SignInApplication`` -> repository ->
``OperationLedger`` / ``OutboxStore`` -> ``DatabaseUnitOfWork`` (MySQL).  The
tables are the ones created by ``docs-bk/database-info/mysql-db/10-game_data.sql``
in the real ``game_data`` schema, not test-local copies, so a column type or a
default in the generated DDL that the code cannot live with shows up here.

Opt-in, because it writes into ``game_data``.  Point it only at a throwaway
instance whose schemas were created from the generated SQL
(``scripts/sqlite_to_mysql/import_verify.py`` does that):

    XIUXIAN_TEST_MYSQL_SOCKET=/tmp/xiuxian-mysql80/mysql.sock \
    XIUXIAN_TEST_MYSQL_GAME_DATA=1 python -m pytest tests/test_mysql_business_flow.py

Every row the tests write carries the ``e2e-`` prefix and is removed again; no
other row of the schema is read or changed.
"""

from __future__ import annotations

import os
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from tests.test_mysql_uow import HOST, SOCKET, SUPPORTED, USER

from nonebot_plugin_xiuxian_2.core.numeric import as_int_like
from nonebot_plugin_xiuxian_2.features.sign_in.application import SignInApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import (
    DatabaseUnitOfWork,
    OperationLedger,
    OutboxStore,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_uow import close_pool

OPTED_IN = SUPPORTED and os.environ.get("XIUXIAN_TEST_MYSQL_GAME_DATA") == "1"
PREFIX = "e2e-"
GAME_TABLES = (
    "user_xiuxian",
    "sign_in_operations",
    "sign_in_daily",
    "operation_ledger",
    "operation_audit",
    "domain_outbox",
)
# column carrying the e2e prefix in each table
KEY_COLUMN = {
    "user_xiuxian": "user_id",
    "sign_in_operations": "operation_id",
    "sign_in_daily": "operation_id",
    "operation_ledger": "operation_id",
    "operation_audit": "operation_id",
    "domain_outbox": "event_id",
}


class _Clock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment


class _Random:
    def __init__(self, value: int) -> None:
        self.value = value

    def randint(self, lower: int, upper: int) -> int:
        return max(lower, min(upper, self.value))


class _Effects:
    """A non-null effects object so that the outbox path is exercised."""

    def __init__(self) -> None:
        self.signed: list[tuple[str, bool]] = []

    def on_signed(self, *, user_id: str, operation_id: str, stone: int, replayed: bool):
        self.signed.append((operation_id, replayed))
        return None

    def on_makeup(self, **kwargs):
        return None


def _admin_connection():
    import mysql.connector

    options = {"unix_socket": SOCKET} if SOCKET else {"host": HOST}
    return mysql.connector.connect(user=USER, database="game_data", **options)


def _clean() -> None:
    cnx = _admin_connection()
    try:
        cur = cnx.cursor()
        for table in GAME_TABLES:
            cur.execute(f"DELETE FROM `{table}` WHERE `{KEY_COLUMN[table]}` LIKE %s", (f"{PREFIX}%",))
        cnx.commit()
    finally:
        cnx.close()


@unittest.skipUnless(OPTED_IN, "needs XIUXIAN_TEST_MYSQL_SOCKET and XIUXIAN_TEST_MYSQL_GAME_DATA=1")
class SignInOnMySQLTests(unittest.TestCase):
    TODAY = datetime(2026, 11, 12, 9, 0)

    def setUp(self) -> None:
        env = {
            "XIUXIAN_DB_BACKEND": "mysql",
            "XIUXIAN_MYSQL_USER": USER,
            "XIUXIAN_MYSQL_POOL_SIZE": "4",
        }
        if SOCKET:
            env["XIUXIAN_MYSQL_SOCKET"] = SOCKET
        else:
            env["XIUXIAN_MYSQL_HOST"] = HOST
        self._saved = {key: os.environ.get(key) for key in env}
        os.environ.update(env)
        close_pool()
        db_backend.set_dialect("mysql")

        self.directory = tempfile.TemporaryDirectory()
        # ``xiuxian.db`` is the game database: it maps to the ``game_data`` schema.
        self.database = Path(self.directory.name) / "xiuxian.db"
        _clean()
        self.addCleanup(self._teardown)

        self.effects = _Effects()
        self.application = SignInApplication(
            self.database,
            clock=_Clock(self.TODAY),
            random_source=_Random(300_000),
            makeup_cost=100_000,
            effects=self.effects,
        )
        self._add_user(f"{PREFIX}u1", 1_000_000)

    def _teardown(self) -> None:
        try:
            _clean()
        finally:
            close_pool()
            for key, value in self._saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            db_backend.set_dialect("sqlite")
            self.directory.cleanup()

    # -- helpers -----------------------------------------------------------

    def _add_user(self, user_id: str, stone: int, is_sign: int = 0) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "INSERT INTO user_xiuxian(user_id, user_name, is_sign, stone) VALUES (?,?,?,?)",
                (user_id, "道友", is_sign, stone),
            )

    def _user(self, user_id: str) -> dict:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            row = uow.query_one(
                "SELECT is_sign, stone FROM user_xiuxian WHERE user_id = ?", (user_id,)
            )
        return {"is_sign": int(row["is_sign"]), "stone": as_int_like(row["stone"])}

    def _count(self, table: str, column: str, value: str) -> int:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return int(
                uow.query_one(f"SELECT COUNT(*) AS n FROM {table} WHERE {column} = ?", (value,))["n"]
            )

    def _ledger(self, operation_id: str, action: str) -> dict | None:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            row = OperationLedger().get(uow, operation_id, action)
        return None if row is None else {"status": row.status, "has_result": bool(row.result_json)}

    # -- legacy connection + read-only entry points -----------------------

    def test_legacy_connections_and_read_only_query_use_mysql_only(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database.readonly import ReadOnlyQuery

        self.assertFalse(self.database.exists())
        self.assertTrue(db_backend.database_exists(self.database))
        with db_backend.connect(self.database) as connection:
            self.assertTrue(connection.table_exists("user_xiuxian"))
            self.assertIn("stone", connection.column_names("user_xiuxian"))
            result = connection.execute("SELECT stone FROM user_xiuxian WHERE user_id=?", (f"{PREFIX}u1",))
            self.assertEqual(as_int_like(result.fetchone()["stone"]), 1_000_000)
            self.assertEqual(result.description[0][0], "stone")
            self.assertEqual(result.rowcount, -1)
        reader = ReadOnlyQuery(self.database)
        self.assertEqual(as_int_like(reader.one("SELECT stone FROM user_xiuxian WHERE user_id=?",
                                                  (f"{PREFIX}u1",))["stone"]), 1_000_000)
        self.assertFalse(self.database.exists(), "MySQL connection must not open a SQLite game database")
        with self.assertRaises(RuntimeError):
            with db_backend.connect_readonly(self.database) as connection:
                with self.assertRaises(Exception):
                    connection.execute("UPDATE user_xiuxian SET stone=0 WHERE user_id=?", (f"{PREFIX}u1",))
        self.assertEqual(self._user(f"{PREFIX}u1")["stone"], 1_000_000)

    def test_historical_message_file_is_not_silently_migrated_into_sqlite(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database.message_archive import (
            MessageDatabaseMigrationConflict, migrate_legacy_message_db,
        )

        source = Path(self.directory.name) / "old-message.db"
        target = Path(self.directory.name) / "message.db"
        source.write_bytes(b"historical message database")
        with self.assertRaises(MessageDatabaseMigrationConflict):
            migrate_legacy_message_db(source, target)
        self.assertEqual(source.read_bytes(), b"historical message database")
        self.assertFalse(target.exists())

    def test_legacy_connection_transaction_rolls_back_on_error(self) -> None:
        user = f"{PREFIX}u1"
        conn = db_backend.connect(self.database)
        try:
            conn.execute("UPDATE user_xiuxian SET stone = stone - ? WHERE user_id=?", (300_000, user))
            self.assertEqual(as_int_like(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=?",
                                                       (user,)).fetchone()[0]), 700_000)
            conn.rollback()
            self.assertEqual(self._user(user)["stone"], 1_000_000)
            conn.execute("UPDATE user_xiuxian SET stone = stone - ? WHERE user_id=?", (200_000, user))
            conn.commit()
            self.assertEqual(self._user(user)["stone"], 800_000)
        finally:
            conn.close()
        self.assertFalse(self.database.exists())

    # -- sign-in -----------------------------------------------------------

    def test_claim_settles_stone_receipts_ledger_and_audit(self) -> None:
        user, op = f"{PREFIX}u1", f"{PREFIX}claim-1"
        outcome = self.application.claim(user_id=user, operation_id=op)

        self.assertTrue(outcome.ok, outcome.message)
        self.assertEqual(outcome.status, "applied")
        self.assertEqual(self._user(user), {"is_sign": 1, "stone": 1_300_000})
        self.assertEqual(self._count("sign_in_operations", "operation_id", op), 1)
        self.assertEqual(self._count("sign_in_daily", "operation_id", op), 1)
        self.assertEqual(self._ledger(op, "sign_in.claim"), {"status": "applied", "has_result": True})
        self.assertEqual(self._count("operation_audit", "operation_id", op), 1)
        # the effects outbox event was recorded and then delivered
        event = f"{op}:sign_in.claim"
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            row = OutboxStore().get(uow, event)
        self.assertIsNotNone(row)
        self.assertEqual(row["status"], "sent")
        self.assertEqual(self.effects.signed, [(op, False)])

    def test_the_same_operation_is_replayed_and_paid_once(self) -> None:
        user, op = f"{PREFIX}u1", f"{PREFIX}claim-2"
        first = self.application.claim(user_id=user, operation_id=op)
        again = self.application.claim(user_id=user, operation_id=op)

        self.assertTrue(first.ok)
        self.assertTrue(again.ok)
        self.assertTrue(again.replayed)
        self.assertEqual(self._user(user)["stone"], 1_300_000)
        self.assertEqual(self._count("operation_audit", "operation_id", op), 1)

    def test_a_second_claim_the_same_day_is_refused_with_its_reason(self) -> None:
        user = f"{PREFIX}u1"
        self.assertTrue(self.application.claim(user_id=user, operation_id=f"{PREFIX}a").ok)
        refused = self.application.claim(user_id=user, operation_id=f"{PREFIX}b")

        self.assertFalse(refused.ok)
        self.assertEqual(refused.code, "already_signed")
        self.assertEqual(self._user(user)["stone"], 1_300_000)
        self.assertEqual(self._ledger(f"{PREFIX}b", "sign_in.claim")["status"], "rejected")

    def test_an_unknown_player_is_refused_without_writes(self) -> None:
        refused = self.application.claim(user_id=f"{PREFIX}ghost", operation_id=f"{PREFIX}g")
        self.assertFalse(refused.ok)
        self.assertEqual(refused.code, "user_missing")
        self.assertEqual(self._count("sign_in_daily", "operation_id", f"{PREFIX}g"), 0)

    def test_a_balance_beyond_int64_is_credited_exactly(self) -> None:
        user = f"{PREFIX}rich"
        huge = 10 ** 40 + 7
        self._add_user(user, huge)
        outcome = self.application.claim(user_id=user, operation_id=f"{PREFIX}rich-1")
        self.assertTrue(outcome.ok, outcome.message)
        self.assertEqual(self._user(user)["stone"], huge + 300_000)

    def test_calendar_lists_the_signed_day(self) -> None:
        user = f"{PREFIX}u1"
        self.application.claim(user_id=user, operation_id=f"{PREFIX}cal")
        self.assertIn("12", self.application.calendar_text(user))
        reply = self.application.reply(user_id=user, operation_id=f"{PREFIX}cal")
        self.assertIn("签到", reply.content if hasattr(reply, "content") else str(reply))

    # -- makeup ------------------------------------------------------------

    def test_makeup_charges_the_cost_and_leaves_a_receipt(self) -> None:
        user, op = f"{PREFIX}u1", f"{PREFIX}mk-1"
        outcome = self.application.makeup(user_id=user, operation_id=op, business_date="2026-11-03")

        self.assertTrue(outcome.ok, outcome.message)
        self.assertEqual(self._user(user)["stone"], 900_000)
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            receipt = uow.query_one(
                "SELECT source, stone FROM sign_in_daily WHERE user_id = ? AND business_date = ?",
                (user, "2026-11-03"),
            )
        self.assertEqual(receipt["source"], "makeup")
        self.assertEqual(as_int_like(receipt["stone"]), 0)

    def test_makeup_for_a_day_already_signed_is_refused_and_free(self) -> None:
        user = f"{PREFIX}u1"
        self.assertTrue(self.application.makeup(user_id=user, operation_id=f"{PREFIX}m1", business_date="2026-11-04").ok)
        refused = self.application.makeup(user_id=user, operation_id=f"{PREFIX}m2", business_date="2026-11-04")
        self.assertFalse(refused.ok)
        self.assertEqual(refused.code, "already_signed")
        self.assertEqual(self._user(user)["stone"], 900_000)

    def test_makeup_without_enough_stone_is_refused_and_leaves_the_balance(self) -> None:
        poor = f"{PREFIX}poor"
        self._add_user(poor, 99_999)
        refused = self.application.makeup(user_id=poor, operation_id=f"{PREFIX}m3", business_date="2026-11-05")
        self.assertFalse(refused.ok)
        self.assertEqual(refused.code, "stone_insufficient")
        self.assertEqual(self._user(poor)["stone"], 99_999)
        self.assertEqual(self._count("sign_in_daily", "user_id", poor), 0)

    def test_makeup_charge_guard_never_goes_below_zero_under_a_race(self) -> None:
        """Two makeups for different days with money for one: exactly one is paid."""
        user = f"{PREFIX}tight"
        self._add_user(user, 150_000)
        results: dict[str, object] = {}

        def run(name: str, day: str) -> None:
            try:
                results[name] = self.application.makeup(
                    user_id=user, operation_id=f"{PREFIX}race-{name}", business_date=day
                )
            except Exception as exc:  # a lost race may surface as a conflict
                results[name] = exc

        threads = [
            threading.Thread(target=run, args=("a", "2026-11-06")),
            threading.Thread(target=run, args=("b", "2026-11-07")),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)

        paid = [r for r in results.values() if getattr(r, "ok", False)]
        self.assertEqual(len(paid), 1, results)
        self.assertEqual(self._user(user)["stone"], 50_000)
        self.assertEqual(self._count("sign_in_daily", "user_id", user), 1)

    # -- concurrency -------------------------------------------------------

    def test_two_claims_at_once_credit_the_player_once(self) -> None:
        user = f"{PREFIX}u1"
        results: dict[str, object] = {}

        def run(name: str) -> None:
            try:
                results[name] = self.application.claim(user_id=user, operation_id=f"{PREFIX}par-{name}")
            except Exception as exc:
                results[name] = exc

        threads = [threading.Thread(target=run, args=(name,)) for name in ("a", "b")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)

        self.assertEqual(sum(1 for r in results.values() if getattr(r, "ok", False)), 1, results)
        self.assertEqual(self._user(user), {"is_sign": 1, "stone": 1_300_000})
        self.assertEqual(self._count("sign_in_daily", "user_id", user), 1)

    def test_the_same_operation_twice_at_once_credits_once(self) -> None:
        user, op = f"{PREFIX}u1", f"{PREFIX}same"
        results: list[object] = []
        lock = threading.Lock()

        def run() -> None:
            try:
                outcome = self.application.claim(user_id=user, operation_id=op)
            except Exception as exc:
                outcome = exc
            with lock:
                results.append(outcome)

        threads = [threading.Thread(target=run) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)

        self.assertEqual(len(results), 2)
        self.assertEqual(self._user(user)["stone"], 1_300_000)
        self.assertEqual(self._count("sign_in_operations", "operation_id", op), 1)
        # whatever the loser saw, it must not have paid
        self.assertLessEqual(sum(1 for r in results if getattr(r, "ok", False) and not r.replayed), 1)


if __name__ == "__main__":
    unittest.main()
