# 灵石加速：立即结算进行中的修炼，按实际可获修为收灵石（10 灵石 = 1 修为）。
from __future__ import annotations

import ast
import json
import unittest
import unittest.mock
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

    def __init__(self, *, pending: bool = True, exp: int = 100, stone: int = 1000, reward: int = 50, cap: int = 100000):
        self.exp, self.stone, self.reward, self.cap = exp, stone, reward, cap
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
                "payload": json.dumps(payload) if "payload" in sql else None,
            }
        if "FROM user_xiuxian" in sql:
            return {"exp": self.exp, "stone": self.stone, "hp": 10, "mp": 10, "atk": 1}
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
        self.assertTrue({"修炼", "刷新状态", "灵石加速"} <= names)

    def test_the_lookup_has_an_index_on_both_engines(self) -> None:
        migrations = (PACKAGE / "infrastructure/database/game_migrations.py").read_text(encoding="utf-8")
        self.assertIn('"idx_normal_training_user_status", "normal_training_operations", ["user_id", "status"]', migrations)
        sql = (Path(__file__).parents[1] / "docs-bk/database-info/mysql-db/91-core-runtime.sql").read_text(encoding="utf-8")
        self.assertIn("`idx_normal_training_user_status` ON `normal_training_operations` (`user_id`(191),`status`)", sql)


if __name__ == "__main__":
    unittest.main()
