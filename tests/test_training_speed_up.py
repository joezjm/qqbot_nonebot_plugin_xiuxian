# 灵石加速：立即结算进行中的修炼，按实际可获修为收灵石（10 灵石 = 1 修为）。

from __future__ import annotations

import ast
import asyncio
import json
import unittest
import unittest.mock
from datetime import datetime, timedelta
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.buff import training_complete_repository as module

PACKAGE = Path(__file__).parents[1] / "nonebot_plugin_xiuxian_2"
_STATS = module.NormalTrainingCompleteSqlRepository._STAT_COLUMNS
COLUMNS = {
    **module.NormalTrainingCompleteSqlRepository._GAME_COLUMNS,
    "statistics": {"user_id", *_STATS["cultivation"], *_STATS["mining"]},
    "xiuxian_tasks": {"user_id", "weekly_period", "weekly_progress"},
}


class _Result:
    def __init__(self, rowcount: int = 1) -> None:
        self.rowcount = rowcount


class _UnitOfWork:
    """Answers the settlement's reads from scripted rows and records its writes."""

    def __init__(self, *, pending: bool = True, exp: int = 100, stone: int = 1000, reward: int = 50, cap: int = 100000,
                 row_exp: int | None = None, row_stone: int | None = None):
        self.exp, self.stone, self.reward, self.cap = exp, stone, reward, cap
        # What the player row holds now, when it differs from what the start recorded.
        self.row_exp, self.row_stone = row_exp, row_stone
        self.pending = pending
        self.statements: list[tuple[str, tuple]] = []

    def execute(self, sql: str, params: tuple = ()) -> _Result:
        self.statements.append((sql, tuple(params)))
        return _Result()

    def attach_database(self, database: str, schema: str) -> None:
        self.schemas = getattr(self, "schemas", set()) | {schema}

    def query_all(self, sql: str, params: tuple = ()):
        for table, columns in COLUMNS.items():
            if f"table_info({table})" in sql:
                return [{"name": name} for name in columns]
        return []

    def query_one(self, sql: str, params: tuple = ()):
        if "FROM normal_training_operations" in sql:
            if not self.pending:
                return None
            # The settlement reads payload[2:6] as exp, stone, reward and cap, then [6] as the multiplier.
            payload = ["u1", "cultivation", self.exp, self.stone, self.reward, self.cap, 1.0]
            return {
                "operation_id": "op-1", "user_id": "u1", "kind": "cultivation", "create_time": "2026-12-16 10:00:00.000000",
                "status": "pending", "result_json": None,
                # Written by the start: local, timezone-naive, with microseconds.
                "scheduled_time": "2026-12-16 10:01:30.000000",
                "payload": json.dumps(payload) if "payload" in sql else None,
            }
        if "FROM user_xiuxian" in sql:
            return {"exp": self.row_exp if self.row_exp is not None else self.exp,
                    "stone": self.row_stone if self.row_stone is not None else self.stone, "hp": 10, "mp": 10, "atk": 1}
        if "FROM user_cd" in sql:  # in training, started when the operation was
            return {"type": 5, "create_time": "2026-12-16 10:00:00.000000"}
        return None


class SpeedUpTests(unittest.TestCase):
    def setUp(self) -> None:
        # The settlement asks whether the schemas exist before touching them.
        exists = unittest.mock.patch.object(module.db_backend, "database_exists", return_value=True)
        exists.start()
        self.addCleanup(exists.stop)
        self.repository = module.NormalTrainingCompleteSqlRepository("game", "player")
        self.period = "2026-W51"

    def test_charges_ten_stones_per_exp_and_settles_the_training(self) -> None:
        uow = _UnitOfWork(exp=100, stone=1000, reward=50, cap=1000)  # cap - exp = 900, so all 50 reward
        result = self.repository.speed_up_in_uow(uow, "u1", self.period)
        self.assertEqual("applied", result.status)
        self.assertEqual(50, result.exp_gain)
        self.assertEqual(500, result.stone_cost)
        fee = [params for sql, params in uow.statements if "xiuxian_int_sub(COALESCE(stone,0)" in sql]
        self.assertEqual(1, len(fee), "the fee must be charged exactly once")
        self.assertIn(500, fee[0])
        saved = [params for sql, params in uow.statements if "result_json=?" in sql]
        self.assertEqual(500, json.loads(saved[0][0])["stone_cost"])

    def test_charges_only_what_the_cap_still_allows(self) -> None:
        uow = _UnitOfWork(exp=990, stone=1000, reward=50, cap=1000)  # only 10 more exp possible
        result = self.repository.speed_up_in_uow(uow, "u1", self.period)
        self.assertEqual(10, result.exp_gain)
        self.assertEqual(100, result.stone_cost)

    def test_nothing_to_gain_is_refunded_in_full(self) -> None:
        uow = _UnitOfWork(exp=1000, stone=1000, reward=50, cap=1000)
        result = self.repository.speed_up_in_uow(uow, "u1", self.period)
        self.assertEqual("nothing_to_gain", result.status)
        self.assertEqual([], [1 for sql, _ in uow.statements if "UPDATE user_xiuxian" in sql])

    def test_not_training(self) -> None:
        uow = _UnitOfWork(pending=False)
        self.assertEqual("not_in_training", self.repository.speed_up_in_uow(uow, "u1", self.period).status)

    def test_too_few_stones_changes_nothing(self) -> None:
        uow = _UnitOfWork(exp=100, stone=300, reward=50, cap=1000)  # needs 500
        result = self.repository.speed_up_in_uow(uow, "u1", self.period)
        self.assertEqual("stone_insufficient", result.status)
        self.assertEqual([], [1 for sql, _ in uow.statements if "UPDATE" in sql])

    def test_an_ordinary_settlement_charges_nothing(self) -> None:
        uow = _UnitOfWork()
        result = self.repository.complete_in_uow(uow, "op-1", self.period, "u1")
        self.assertEqual("applied", result.status)
        self.assertEqual(0, result.stone_cost)
        self.assertEqual([], [1 for sql, _ in uow.statements if "xiuxian_int_sub" in sql])

    def test_a_stone_change_while_training_does_not_reject_the_settlement(self) -> None:
        # 修炼的 60 秒里买了一样东西：普通结算不碰灵石，不能因此拒绝（曾卡在“还有0秒”）。
        uow = _UnitOfWork(stone=1000, row_stone=900_000)  # started with 1000, spent since
        result = self.repository.complete_in_uow(uow, "op-1", self.period, "u1")
        self.assertEqual("applied", result.status)
        guard = [sql for sql, _ in uow.statements if "UPDATE user_xiuxian SET exp=?" in sql][0]
        self.assertNotIn("xiuxian_int_cmp(COALESCE(stone,0)", guard, "普通修炼结算不以灵石为准")

    def test_an_exp_change_while_training_still_rejects_the_settlement(self) -> None:
        uow = _UnitOfWork(exp=100, row_exp=150)
        result = self.repository.complete_in_uow(uow, "op-1", self.period, "u1")
        self.assertEqual("state_changed", result.status)
        self.assertEqual("exp_changed", result.reason)
        self.assertEqual([], [1 for sql, _ in uow.statements if "UPDATE" in sql])

    def test_a_speed_up_still_needs_the_recorded_stones(self) -> None:
        result = self.repository.speed_up_in_uow(_UnitOfWork(stone=1000, row_stone=900_000), "u1", self.period)
        self.assertEqual("state_changed", result.status)
        self.assertEqual("stone_changed", result.reason)

    def test_a_speed_up_replays_as_duplicate_with_its_fee(self) -> None:
        uow = _UnitOfWork()
        self.repository.speed_up_in_uow(uow, "u1", self.period)

        class Applied(_UnitOfWork):
            def query_one(self, sql: str, params: tuple = ()):
                row = super().query_one(sql, params)
                if row is not None and "FROM normal_training_operations" in sql:
                    row["status"] = "applied"
                    row["result_json"] = json.dumps({"exp_gain": 50, "stone_gain": 0, "hp_gain": 0, "mp_gain": 0, "stone_cost": 500})
                return row

        replay = self.repository.complete_in_uow(Applied(), "op-1", self.period, "u1")
        self.assertEqual("duplicate", replay.status)
        self.assertEqual(500, replay.stone_cost)


class SendOnClickTests(unittest.TestCase):
    """`handle_send(send_on_click=...)`: 命名的按钮点击即发送，其余照旧。"""

    @classmethod
    def setUpClass(cls) -> None:
        source = (PACKAGE / "adapters/nonebot/message_helpers.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        def wanted_name(node) -> bool:
            if isinstance(node, ast.FunctionDef):
                return node.name == "_send_on_click"
            return isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "_BUTTON_LINK" for t in node.targets)

        wanted = [n for n in tree.body if wanted_name(n)]
        namespace: dict = {"re": __import__("re")}
        exec(compile(ast.Module(body=wanted, type_ignores=[]), "message_helpers", "exec"), namespace)
        cls.send_on_click = staticmethod(namespace["_send_on_click"])

    def test_one_click_to_send_button_per_message(self) -> None:
        # QQ 客户端只把一条消息里第一个回车指令渲染成按钮，第二个会露出原始 mqqapi 地址
        # （截图里「灵石加速」变成了一段网址）。
        source = (PACKAGE / "features" / "buff" / "presentation" / "buff_commands.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        up_exp = next(node for node in ast.walk(tree) if isinstance(node, ast.AsyncFunctionDef) and node.name == "up_exp_")
        sizes = [
            len(keyword.value.elts)
            for call in ast.walk(up_exp) if isinstance(call, ast.Call) and getattr(call.func, "id", None) == "handle_send"
            for keyword in call.keywords if keyword.arg == "send_on_click"
        ]
        self.assertTrue(sizes, "修炼的回复带点击即发送按钮")
        self.assertEqual([], [size for size in sizes if size > 1], "每条消息最多一个点击即发送按钮")

    def test_only_the_named_buttons_send(self) -> None:
        text = ("[刷新状态](mqqapi://aio/inlinecmd?command=刷新状态&enter=false&reply=false) | "
                "[灵石加速](mqqapi://aio/inlinecmd?command=灵石加速&enter=false&reply=false) | "
                "[存档](mqqapi://aio/inlinecmd?command=我的修仙信息&enter=false&reply=false)")
        result = self.send_on_click(text, ("刷新状态", "灵石加速"))
        self.assertEqual(2, result.count("&enter=true"))
        self.assertIn("[存档](mqqapi://aio/inlinecmd?command=我的修仙信息&enter=false", result)
        self.assertEqual(text.count("&enter=false") - 2, result.count("&enter=false"))

    def test_nothing_requested_changes_nothing(self) -> None:
        text = "[存档](mqqapi://aio/inlinecmd?command=我的修仙信息&enter=false&reply=false)"
        self.assertEqual(text, self.send_on_click(text, ()))

    def test_a_command_with_parentheses_is_left_alone(self) -> None:
        text = "[修为](mqqapi://aio/inlinecmd?command=我的修为(1)&enter=false&reply=false)"
        self.assertEqual(text, self.send_on_click(text, ("修为",)))


class ResultDataTests(unittest.TestCase):
    def test_the_settlement_data_carries_the_fee(self) -> None:
        # Handlers read result.data; a fee left out of it shows as 0 and the
        # wake-up of the original flow then reports a normal settlement again.
        from nonebot_plugin_xiuxian_2.features.buff.application import BuffApplication

        data = BuffApplication._training_result_data(
            module.NormalTrainingCompleteResult("duplicate", "cultivation", "t", exp_gain=50, stone_cost=500)
        )
        self.assertEqual(500, data["stone_cost"])


class RegistrationTests(unittest.TestCase):
    def test_the_commands_are_registered(self) -> None:
        from nonebot_plugin_xiuxian_2.features.base.manifest import FEATURE

        names = {spec.name for spec in FEATURE.commands}
        # 「刷新状态」不是独立指令：它是修炼中回复里的按钮，点了发送「修炼」。
        self.assertTrue({"修炼", "灵石加速"} <= names)
        self.assertNotIn("刷新状态", names)

    def test_the_lookup_has_an_index_on_both_engines(self) -> None:
        migrations = (PACKAGE / "infrastructure/database/game_migrations.py").read_text(encoding="utf-8")
        self.assertIn('"idx_normal_training_user_status", "normal_training_operations", ["user_id", "status"]', migrations)
        sql = (Path(__file__).parents[1] / "docs-bk/database-info/mysql-db/91-core-runtime.sql").read_text(encoding="utf-8")
        # TEXT 列必须带长度前缀，否则 MySQL 报 1170；守卫前先切回 game_data（前一段在 player_data）。
        self.assertIn("`idx_normal_training_user_status` ON `normal_training_operations` (`user_id`(191),`status`(16))'", sql)


if __name__ == "__main__":
    unittest.main()


class RecordedRefusalIsDecidedAgainTests(unittest.TestCase):
    """结算被拒会记进 operation_ledger。之后同一 operation_id 再结算，必须按当前状态重新判定，
    而不是回放旧拒绝——否则玩家永远卡在修炼中（曾卡在“灵石余额与操作前不一致”）。"""

    class _Ledger:
        def __init__(self, status: str) -> None:
            self.status, self.calls = status, []
            RecordedRefusalIsDecidedAgainTests._ledger_calls = self.calls  # kept past the exception the conflict raises

        def begin(self, uow, operation_id, action, payload):
            from nonebot_plugin_xiuxian_2.infrastructure.database.ledger import OperationRecord

            record = unittest.mock.Mock(spec=OperationRecord)
            record.status = self.status
            record.outcome.return_value = None if self.status == "started" else unittest.mock.Mock(ok=False)
            self.calls.append(("begin", self.status))
            return record

        def reopen_rejected(self, uow, operation_id, action) -> None:
            self.calls.append(("reopen",))

        def finish(self, uow, outcome) -> None:
            self.calls.append(("finish", outcome.status))

        def record_failure(self, database, operation_id, action, payload, error) -> None:
            self.calls.append(("failure", type(error).__name__))


    def _run(self, recorded: str):
        from nonebot_plugin_xiuxian_2.features.buff.application import BuffApplication

        application = BuffApplication.__new__(BuffApplication)
        application.ledger = self._Ledger(recorded)
        application.clock = None
        application.game_database = "game"
        calls: list = []

        def call(uow):
            calls.append("called")
            return module.NormalTrainingCompleteResult("applied", "cultivation", "2026-12-16 10:00:00.000000", exp_gain=7)

        with unittest.mock.patch.object(module.db_backend, "database_exists", return_value=True), \
             unittest.mock.patch("nonebot_plugin_xiuxian_2.features.buff.application.DatabaseUnitOfWork") as uow:
            outcome = application._training_lifecycle_execute("op-1", "u1", "buff.training_complete", {}, call, ("g",))
        return application.ledger.calls, calls, outcome

    def test_a_recorded_refusal_is_retried_on_the_current_state(self) -> None:
        calls, business, outcome = self._run("rejected")
        self.assertEqual(calls[0], ("begin", "rejected"))
        self.assertIn(("reopen",), calls)
        self.assertEqual(["called"], business, "要重新调用仓储")
        self.assertTrue(outcome.ok, "修为未变、灵石已放宽后应结算成功")
        self.assertEqual(7, outcome.data["exp_gain"])

    def test_an_applied_record_is_replayed_not_redone(self) -> None:
        calls, business, _ = self._run("applied")
        self.assertNotIn(("reopen",), calls)
        self.assertEqual([], business, "已成功的结算只回放")
        self.assertNotIn(("finish", "applied"), calls)

    def test_a_pending_record_still_blocks(self) -> None:
        # 结算进行中（崩溃留下的 started 行）：不重做，按原规则报冲突。
        from nonebot_plugin_xiuxian_2.core.errors import ConflictError

        try:
            self._run("started")
        except ConflictError:
            pass
        else:
            self.fail("结算进行中时应报冲突")
        ledger_calls = type(self)._ledger_calls
        self.assertNotIn(("reopen",), ledger_calls)
        self.assertEqual("failure", ledger_calls[-1][0], "冲突照旧记入失败记录")


class SpeedUpReceiptTests(unittest.IsolatedAsyncioTestCase):
    """加速结算已提交，回执必须送到；送达后原「修炼」醒来不再发第二条。"""

    def _load(self, handle_send, bot_send):
        source = (PACKAGE / "features" / "buff" / "presentation" / "buff_commands.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        function = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "_send_speed_up_receipt")
        namespace: dict = {"asyncio": asyncio, "handle_send": handle_send, "logger": unittest.mock.Mock(),
                           "XiuConfig": lambda: unittest.mock.Mock(button_id=1),
                           "_SPEED_UP_RECEIPT_RETRIES": (0, 1, 2)}
        exec(compile(ast.Module(body=[function], type_ignores=[]), "<buff_commands>", "exec"), namespace)
        return namespace["_send_speed_up_receipt"], bot_send

    def _bot(self, event):
        return unittest.mock.Mock(**{"send.side_effect": (lambda e, t: None)})

    async def test_the_receipt_is_sent_once_when_the_first_try_works(self) -> None:
        handle_send = unittest.mock.AsyncMock()
        sent, _ = self._load(handle_send, None)
        self.assertTrue(await sent("bot", unittest.mock.Mock(), "加速成功"))
        handle_send.assert_awaited_once()

    async def test_a_failed_send_is_retried_then_delivered(self) -> None:
        handle_send = unittest.mock.AsyncMock(side_effect=[RuntimeError("x"), RuntimeError("x"), None])
        send, _ = self._load(handle_send, None)
        with unittest.mock.patch.object(asyncio, "sleep", unittest.mock.AsyncMock()) as sleep:
            self.assertTrue(await send("bot", unittest.mock.Mock(), "加速成功"))
        self.assertEqual(3, handle_send.await_count)
        self.assertEqual(2, sleep.await_count, "重试之间退避")

    async def test_when_styling_keeps_failing_the_raw_text_is_sent(self) -> None:
        handle_send = unittest.mock.AsyncMock(side_effect=RuntimeError("x"))
        send, _ = self._load(handle_send, None)
        bot = unittest.mock.Mock()
        bot.send = unittest.mock.AsyncMock()
        event = unittest.mock.Mock()
        with unittest.mock.patch.object(asyncio, "sleep", unittest.mock.AsyncMock()):
            self.assertTrue(await send(bot, event, "加速成功"))
        bot.send.assert_awaited_once_with(event, "加速成功")

    async def test_an_undeliverable_receipt_is_raised_not_swallowed(self) -> None:
        send, _ = self._load(unittest.mock.AsyncMock(side_effect=RuntimeError("x")), None)
        bot = unittest.mock.Mock()
        bot.send = unittest.mock.AsyncMock(side_effect=RuntimeError("offline"))
        with unittest.mock.patch.object(asyncio, "sleep", unittest.mock.AsyncMock()):
            with self.assertRaises(RuntimeError):
                await send(bot, unittest.mock.Mock(), "加速成功")

    def test_the_waking_cultivation_is_silent_only_after_a_delivered_receipt(self) -> None:
        source = (PACKAGE / "features" / "buff" / "presentation" / "buff_commands.py").read_text(encoding="utf-8")
        self.assertIn("if delivered and settled_operation_id:", source, "没送达就不记，原修炼醒来时告诉玩家")
        self.assertIn("if operation_id in _speed_up_delivered:", source, "送达过才静默")
        index = source.index("if operation_id in _speed_up_delivered:")
        self.assertLess(index, source.index("本次修炼已通过灵石加速完成"), "静默分支在发确认之前")
        # 修炼醒来那段用到的名字都必须先赋值（曾误删 `paid = ...` 导致 NameError）。
        tree = ast.parse(source)
        handler = next(n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "up_exp_")
        assigned = {n.id for n in ast.walk(handler) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        used_in_guard = [n.id for n in ast.walk(handler) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
                         and n.id in {"paid", "exp_gain", "recovery_msg", "operation_id", "result_data", "user_id"}]
        self.assertEqual(set(), set(used_in_guard) - assigned, "修炼醒来那段有名字只用了没赋值")


class HandlerUsesTheSynchronousUserCheckTests(unittest.TestCase):
    """check_user 是同步函数，返回 (isUser, user_info, msg)；写成 `await check_user(event)` 一触发就报错。

    「刷新状态」不是独立指令：修炼进行中再发「修炼」（含点按钮）只报进度，原话术不动。
    """

    HANDLERS = ("training_speed_up_",)

    def test_handlers_do_not_await_check_user(self) -> None:
        source = (PACKAGE / "features" / "buff" / "presentation" / "buff_commands.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        functions = {node.name: node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for name in self.HANDLERS:
            with self.subTest(handler=name):
                awaited = [
                    node.lineno
                    for node in ast.walk(functions[name])
                    if isinstance(node, ast.Await) and isinstance(node.value, ast.Call)
                    and getattr(node.value.func, "id", None) == "check_user"
                ]
                self.assertEqual(awaited, [], f"{name} 第 {awaited} 行把同步的 check_user 写成了 await")
                called = any(
                    isinstance(node, ast.Call) and getattr(node.func, "id", None) == "check_user"
                    for node in ast.walk(functions[name])
                )
                self.assertTrue(called, f"{name} 没有做用户检查")

    def test_unregistered_users_get_the_prompt(self) -> None:
        source = (PACKAGE / "features" / "buff" / "presentation" / "buff_commands.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in self.HANDLERS:
                with self.subTest(handler=node.name):
                    assigns = [
                        child for child in ast.walk(node)
                        if isinstance(child, ast.Assign) and isinstance(child.value, ast.Call)
                        and getattr(child.value.func, "id", None) == "check_user"
                    ]
                    self.assertEqual(len(assigns), 1, "应解包 check_user 的三元组")
                    self.assertEqual(len(assigns[0].targets[0].elts), 3)
                    names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
                    self.assertTrue({"isUser", "msg"} <= names and "handle_send" in names, "未注册时要回复提示")


class TrainingRemainingTimeTests(unittest.TestCase):
    """刷新状态显示的剩余时间：以库里存的 scheduled_time 为准，时钟基准和开始修炼一致。"""

    STARTED = datetime(2026, 12, 16, 10, 0, 0)       # create_time of the pending operation
    DUE = datetime(2026, 12, 16, 10, 1, 30)           # scheduled_time: a 90-second cultivation

    def setUp(self) -> None:
        self.repository = module.NormalTrainingCompleteSqlRepository("xiuxian.db", "player.db")
        self.pending = self.repository._pending_cultivation(_UnitOfWork(), "u1")

    def test_pending_carries_the_stored_due_time(self) -> None:
        self.assertEqual(self.pending["scheduled_time"], "2026-12-16 10:01:30.000000")
        self.assertEqual(self.pending["create_time"], "2026-12-16 10:00:00.000000")

    def test_counts_down_to_the_stored_due_time_not_a_fixed_duration(self) -> None:
        # 90-second cultivation half-way: a hard-coded 60 seconds would report "already due".
        self.assertEqual(module.remaining_seconds(self.pending, self.STARTED + timedelta(seconds=30)), 60)

    def test_accepts_the_timezone_aware_system_clock(self) -> None:
        aware_now = (self.STARTED + timedelta(seconds=30)).astimezone()
        self.assertIsNotNone(aware_now.tzinfo)
        self.assertEqual(module.remaining_seconds(self.pending, aware_now), 60)

    def test_is_never_negative_once_due(self) -> None:
        self.assertEqual(module.remaining_seconds(self.pending, self.DUE), 0)
        self.assertEqual(module.remaining_seconds(self.pending, self.DUE + timedelta(minutes=5)), 0)

    def test_a_row_without_a_due_time_is_treated_as_due(self) -> None:
        del self.pending["scheduled_time"]
        with self.assertRaises(KeyError):
            module.remaining_seconds(self.pending, self.STARTED)

    def test_overdue_is_negative_until_due_and_counts_up_after(self) -> None:
        self.assertLess(module.overdue_seconds(self.pending, self.STARTED), 0)
        self.assertEqual(0, module.overdue_seconds(self.pending, self.DUE))
        self.assertEqual(300, module.overdue_seconds(self.pending, self.DUE + timedelta(minutes=5)))
        self.assertEqual(300, module.overdue_seconds(self.pending, (self.DUE + timedelta(minutes=5)).astimezone()))

    def test_refresh_settles_only_a_few_seconds_past_due(self) -> None:
        settle = module.settlement_is_overdue
        self.assertFalse(settle(self.pending, self.STARTED), "修炼中不结算")
        self.assertFalse(settle(self.pending, self.DUE), "刚到点：留给 60 秒流程自己结算")
        self.assertFalse(settle(self.pending, self.DUE + timedelta(seconds=2)))
        self.assertTrue(settle(self.pending, self.DUE + timedelta(seconds=3)), "流程没了（如重启）时刷新补结算")
        broken = dict(self.pending)
        del broken["scheduled_time"]
        self.assertFalse(settle(broken, self.DUE + timedelta(minutes=5)), "缺到期时间不结算")

    def test_refreshing_is_the_cultivation_command_itself(self) -> None:
        source = (PACKAGE / "features" / "buff" / "presentation" / "buff_commands.py").read_text(encoding="utf-8")
        self.assertNotIn('on_command("刷新状态"', source, "刷新状态不应是独立指令")
        tree = ast.parse(source)
        up_exp = next(node for node in ast.walk(tree) if isinstance(node, ast.AsyncFunctionDef) and node.name == "up_exp_")
        buttons = {
            (keyword.arg, getattr(keyword.value, "value", None))
            for call in ast.walk(up_exp) if isinstance(call, ast.Call)
            for keyword in call.keywords if keyword.arg in ("k1", "v1", "send_on_click")
        }
        self.assertIn(("k1", "刷新状态"), buttons)
        self.assertIn(("v1", "修炼"), buttons, "刷新状态按钮点了发送修炼")
        self.assertNotIn(("v1", "刷新状态"), buttons, "没有指令会发送“刷新状态”")
        clicks = {
            ast.unparse(keyword.value)
            for call in ast.walk(up_exp) if isinstance(call, ast.Call)
            for keyword in call.keywords if keyword.arg == "send_on_click"
        }
        self.assertTrue(any("修炼" in click for click in clicks), "点了按钮要发送修炼")
        self.assertFalse(any("刷新状态" in click for click in clicks), "点按钮不会发送“刷新状态”")
        texts = [
            node for node in ast.walk(up_exp) if isinstance(node, ast.JoinedStr)
            and any(isinstance(part, ast.FormattedValue) and getattr(part.value, "id", None) == "remaining" for part in node.values)
        ]
        self.assertEqual(len(texts), 1, "剩余秒数应在修炼中的回复里")
        literal = "".join(part.value for part in texts[0].values if isinstance(part, ast.Constant))
        self.assertIn("\n还有", literal, "还有 N 秒放在第二行")

    def test_in_progress_reply_offers_speed_up_instead_of_help(self) -> None:
        source = (PACKAGE / "features" / "buff" / "presentation" / "buff_commands.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        up_exp = next(node for node in ast.walk(tree) if isinstance(node, ast.AsyncFunctionDef) and node.name == "up_exp_")

        def shows_remaining(node: ast.AST) -> bool:
            return (
                isinstance(node, ast.JoinedStr)
                and any(isinstance(part, ast.FormattedValue) and getattr(part.value, "id", None) == "remaining" for part in node.values)
            )

        replies = [
            call for call in ast.walk(up_exp) if isinstance(call, ast.Call)
            and any(shows_remaining(arg) for arg in call.args)
        ]
        self.assertEqual(len(replies), 1, "修炼中的回复只有一条")
        buttons = {keyword.arg: getattr(keyword.value, "value", None) for keyword in replies[0].keywords}
        self.assertEqual(buttons.get("k1"), "刷新状态")
        self.assertEqual(buttons.get("k2"), "灵石加速", "第二个按钮是灵石加速，不是默认的帮助")
        self.assertEqual(buttons.get("v2"), "灵石加速")
        self.assertIsNone(buttons.get("k3"), "第三个按钮仍是默认的存档")

    def test_in_progress_reply_keeps_the_original_wording(self) -> None:
        source = (PACKAGE / "features" / "buff" / "presentation" / "buff_commands.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        up_exp = next(node for node in ast.walk(tree) if isinstance(node, ast.AsyncFunctionDef) and node.name == "up_exp_")
        replies = [
            node for node in ast.walk(up_exp) if isinstance(node, ast.JoinedStr)
            and any(isinstance(part, ast.FormattedValue) and getattr(part.value, "id", None) == "remaining" for part in node.values)
        ][0]
        first = replies.values[0]
        self.assertEqual(getattr(getattr(first, "value", None), "id", None), "msg", "第一行是 check_user_type 的原话术")
