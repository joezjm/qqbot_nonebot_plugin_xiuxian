from __future__ import annotations

import ast
from pathlib import Path
from tests import mysql_client
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock


SOURCE = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2'
BREAKTHROUGHS = (
    ("level_up_", "level_up"),
    ("level_up_lx_continuous", "level_up_lx"),
    ("level_up_drjd_", "level_up_drjd"),
    ("level_up_dr_", "level_up_dr"),
    ("level_up_dr_lx_continuous", "level_up_dr_lx"),
    ("level_up_drjd_lx_continuous", "level_up_drjd_lx"),
)


class FinishedStage(Exception):
    pass


class LiveProfileStageReuseTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.handlers = {}
        for relative in ('features/buff/presentation/buff_commands.py', 'features/base/presentation/breakthrough_tribulation.py'):
            path = SOURCE / relative
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in tree.body:
                if isinstance(node, ast.AsyncFunctionDef):
                    node.decorator_list = []
                    cls.handlers[node.name] = compile(
                        ast.Module(body=[node], type_ignores=[]), str(path), "exec"
                    )

    def setUp(self):
        self.database = mysql_client.connect(":memory:")
        self.database.row_factory = mysql_client.Row
        self.addCleanup(self.database.close)
        self.database.execute(
            "SELECT 1"


        )
        self.database.executemany(
            "INSERT INTO user_xiuxian VALUES(?,'realm','1000','9000',1,2,3,100,'recent',7,'root',4)",
            [("u",), ("v",)],
        )
        self.selects = []
        self.database.set_trace_callback(
            lambda sql: self.selects.append(sql) if sql.startswith("SELECT * FROM user_xiuxian") else None
        )
        self.manager = SimpleNamespace(get_user_info_with_id=Mock(side_effect=self._profile))
        self.bot = SimpleNamespace(self_id="bot")
        self.event = SimpleNamespace(message_id="event", message="出关")

    def _profile(self, user_id):
        row = self.database.execute(
            "SELECT * FROM user_xiuxian WHERE user_id=? ORDER BY rowid ASC LIMIT 1", (user_id,)
        ).fetchone()
        if row is None:
            return None
        profile = dict(row)
        profile["exp"], profile["stone"] = int(profile["exp"]), int(profile["stone"])
        profile["user_name"] = user_id
        return profile

    def _initialize(self, user_id, profile):
        self.database.execute(
            "UPDATE user_xiuxian SET hp=1,mp=22,level_up_cd='recent' WHERE user_id=?", (user_id,)
        )
        profile["hp"], profile["mp"] = 1, 22

    def _environment(self, *matchers):
        namespace = {
            "assign_bot": AsyncMock(return_value=(self.bot, None)),
            "check_user": Mock(side_effect=lambda _: (True, self._profile("u"), "")),
            "_sql_message": lambda: self.manager,
            "_initialize_player_state": Mock(side_effect=self._initialize),
            "handle_send": AsyncMock(),
            "restore_player_stamina": Mock(),
            "OtherSet": lambda: SimpleNamespace(date_diff=lambda *_: 0),
            "XiuConfig": lambda: SimpleNamespace(level_up_cd=60, max_stamina=100),
            "datetime": SimpleNamespace(now=lambda: "now"),
            "CommandArg": lambda: None,
        }
        for matcher in matchers:
            namespace[matcher] = SimpleNamespace(finish=AsyncMock(side_effect=FinishedStage))
        return namespace

    def _handler(self, name, namespace):
        exec(self.handlers[name], namespace)
        return namespace[name]

    async def _run(self, name, namespace, **arguments):
        with self.assertRaises(FinishedStage):
            await self._handler(name, namespace)(self.bot, self.event, **arguments)


if __name__ == "__main__":
    unittest.main()
