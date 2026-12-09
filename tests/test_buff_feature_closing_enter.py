from __future__ import annotations

import ast
import asyncio
import concurrent.futures
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.buff.application import BuffApplication
from nonebot_plugin_xiuxian_2.features.buff.migrations import apply_closing_enter_game, apply_closing_enter_player
from tests.test_db_backend import db_backend


class FixedClock:
    def now(self):
        return datetime(2026, 1, 5, 12, 0, 0)


class ClosingEnterApplicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(?,?)",
                [("u", "天灵根"), ("mortal", "伪灵根"), ("busy", "天灵根")],
            )
            conn.execute(
                "SELECT 1"
            )
            conn.executemany(
                "INSERT INTO user_cd VALUES(?,?,?,NULL)",
                [("u", 0, "0"), ("mortal", 0, "0"), ("busy", 5, "old")],
            )
        with db_backend.transaction(self.player) as conn:
            conn.execute("DELETE FROM user_xiuxian WHERE user_id='u'")
        with DatabaseUnitOfWork(self.game) as uow:
            OperationLedger(clock=FixedClock()).ensure_schema(uow)
            apply_closing_enter_game(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            apply_closing_enter_player(uow)
        self.application = BuffApplication(self.game, self.player, clock=FixedClock())

    def tearDown(self):
        self.temp.cleanup()

    def state(self, user_id="u"):
        with db_backend.connection(self.game) as conn:
            cd = tuple(
                conn.execute(
                    "SELECT type,create_time,scheduled_time FROM user_cd WHERE user_id=?",
                    (user_id,),
                ).fetchone()
            )
        with db_backend.connection(self.player) as conn:
            row = conn.execute(
                'SELECT "闭关次数" FROM statistics WHERE user_id=?', (user_id,)
            ).fetchone()
        return cd, None if row is None else int(row[0])


    def _handler_replies(self, user_id):
        # Execute the real adapter without importing the legacy plugin graph.
        source_path = ((Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2")) / 'features/buff/presentation/buff_commands.py'
        tree = ast.parse(source_path.read_text(encoding="utf-8"))
        functions = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in {
                "in_closing_", "_closing_enter_operation_id",
            }:
                node.decorator_list = []
                node.returns = None
                for arg in node.args.args:
                    arg.annotation = None
                functions.append(node)

        class Finished(Exception):
            pass

        messages, logs, outcomes = [], [], []

        async def assign_bot(**kwargs):
            return kwargs["bot"], None

        async def handle_send(bot, event, message, **kwargs):
            messages.append(message)

        async def finish():
            raise Finished

        def closing_enter(**kwargs):
            result = self.application.closing_enter(**kwargs)
            outcomes.append(result)
            return result

        namespace = {
            "assign_bot": assign_bot,
            "handle_send": handle_send,
            "check_user": lambda event: (True, {"user_id": user_id}, ""),
            "runtime_clock": FixedClock(),
            "buff_application": SimpleNamespace(closing_enter=closing_enter),
            "in_closing": SimpleNamespace(finish=finish),
            "log_message": lambda *args: logs.append(args),
        }
        exec(compile(ast.Module(body=functions, type_ignores=[]), str(source_path), "exec"), namespace)
        event = SimpleNamespace(message_id="closing-handler-replay")
        for _ in range(2):
            with self.assertRaises(Finished):
                asyncio.run(namespace["in_closing_"](SimpleNamespace(), event))
        return messages, logs, outcomes

    def _assert_rejected_handler_replay(self, user_id, code):
        before = self.state(user_id)
        messages, logs, outcomes = self._handler_replies(user_id)
        self.assertEqual([code, code], [outcome.code for outcome in outcomes])
        self.assertTrue(all(not outcome.ok and outcome.status == "rejected" for outcome in outcomes))
        self.assertFalse(outcomes[0].replayed)
        self.assertTrue(outcomes[1].replayed)
        self.assertEqual([outcomes[0].message] * 2, messages)
        self.assertTrue(all("进入闭关状态" not in message for message in messages))
        self.assertEqual([], logs)
        self.assertEqual(before, self.state(user_id))
        with db_backend.connection(self.game) as conn:
            self.assertEqual(0, conn.execute("SELECT COUNT(*) FROM closing_enter_operations").fetchone()[0])
            self.assertEqual(1, conn.execute("SELECT COUNT(*) FROM operation_ledger").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
