'玩家「我的宗门贡献流水」视图（只读个人贡献收支）。\n\n宗门贡献是玩家用灵石换来的个人额度：`宗门捐献` 加、`宗门商店兑换` 减、宗门设施升级\n也走同一列。`economy_log.sect_contribution_delta` 由这些真实写路径持续记录\n（`features/sect/presentation/sect_commands.py` 的 donate / shop_exchange / fairyland_upgrade /\nelixir_room_upgrade，以及社团任务结算），但玩家此前只能看到\n`user_xiuxian.sect_contribution` 这一个当前余额。\n\n本套件用**真实 `economy_log` 列集**（15 列，含 `sect_contribution_delta`）钉住聚合口径、\n时间窗、玩家隔离、分段省略与降级行为。\n'

from __future__ import annotations

import ast
from tests import mysql_client
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.economy_ledger.contribution_flow import (
    ContributionFlowApplication,
    format_contribution_flow,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

# 真实 economy_log 列集（features/tasks|dufang migrations 与兼容写入方共建的 15 列）。
ECONOMY_LOG_DDL = (
    "SELECT 1"


)
USER_XIUXIAN_DDL = (
    "SELECT 1"

)
SECTS_DDL = (
    "SELECT 1"

)


class _Clock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment


NOW = datetime(2026, 10, 30, 12, 0, 0)


def fmt(value) -> str:
    return f"{int(value):,}"


class ContributionFlowTests(unittest.TestCase):
    def build(self, temp: str, *, with_economy_log: bool = True,
              with_sects: bool = True, with_contribution_column: bool = True) -> Path:
        game = Path(temp) / "game.db"
        with DatabaseUnitOfWork(str(game), immediate=True) as uow:
            if with_economy_log:
                uow.execute(ECONOMY_LOG_DDL)
            contrib_col = "sect_contribution INTEGER" if with_contribution_column else "level INTEGER"
            uow.execute(
                "SELECT 1"

            )
            if with_sects:
                uow.execute(SECTS_DDL)
                uow.execute("INSERT INTO sects(sect_id,sect_name,sect_owner,sect_scale)"
                            " VALUES(7,'青云宗','u1',1)")
            if with_contribution_column:
                uow.execute(
                    "INSERT INTO user_xiuxian(id,user_id,user_name,stone,sect_id,sect_position,"
                    "sect_contribution) VALUES(1,'u1','甲',100,7,0,8800)"
                )
                uow.execute(
                    "INSERT INTO user_xiuxian(id,user_id,user_name,stone,sect_id,sect_position,"
                    "sect_contribution) VALUES(2,'u2','乙',100,7,0,50000)"
                )
            else:
                uow.execute(
                    "INSERT INTO user_xiuxian(id,user_id,user_name,stone,sect_id,sect_position)"
                    " VALUES(1,'u1','甲',100,7,0)"
                )
                uow.execute(
                    "INSERT INTO user_xiuxian(id,user_id,user_name,stone,sect_id,sect_position)"
                    " VALUES(2,'u2','乙',100,7,0)"
                )
            if not with_economy_log:
                return game
            rows = [
                # 目标玩家，近 7 天
                ("u1", "sect", "donate", -1000, 1000, "2026-10-29 10:00:00"),
                ("u1", "sect", "donate", -500, 500, "2026-10-28 10:00:00"),
                ("u1", "sect", "task_complete", 0, 120, "2026-10-30 09:00:00"),
                ("u1", "sect", "shop_exchange", 0, -300, "2026-10-29 15:00:00"),
                ("u1", "sect", "fairyland_upgrade", 0, -200, "2026-10-27 08:00:00"),
                # 零变化行：不计入笔数
                ("u1", "sect", "donate", -50, 0, "2026-10-30 11:00:00"),
                # 他人：绝不能泄漏
                ("u2", "sect", "donate", -9999, 9999, "2026-10-30 10:00:00"),
                # 窗外（7 天以前）
                ("u1", "sect", "donate", -7777, 7777, "2026-10-01 10:00:00"),
            ]
            for user_id, source, action, stone, contrib, ts in rows:
                uow.execute(
                    "INSERT INTO economy_log(user_id,sect_id,source,action,stone_delta,"
                    "sect_contribution_delta,created_at) VALUES(?,7,?,?,?,?,?)",
                    (user_id, source, action, stone, contrib, ts),
                )
        return game

    def app(self, temp: str, **kwargs) -> ContributionFlowApplication:
        return ContributionFlowApplication(str(self.build(temp, **kwargs)), clock=_Clock(NOW))

    # ------------------------------------------------------------ 聚合口径


    # ------------------------------------------------------------ 玩家隔离


    # ------------------------------------------------------------ 渲染合同


    # ------------------------------------------------------------ 兼容/降级


    @staticmethod
    def _tables(path: Path) -> set[str]:
        with mysql_client.connect(path) as conn:
            return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}


class HandlerSourceContractTests(unittest.TestCase):
    def test_command_and_handler(self) -> None:
        root = Path(__file__).resolve().parents[1]
        source = ((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/sect/presentation/sect_commands.py').read_text(encoding="utf-8")
        tree = ast.parse(source)
        matchers = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                fn = node.value.func
                if getattr(fn, "id", None) == "on_command" and node.value.args:
                    name = node.value.args[0]
                    if isinstance(name, ast.Constant):
                        for target in node.targets:
                            if isinstance(target, ast.Name):
                                matchers[name.value] = target.id
        self.assertEqual(matchers.get("我的宗门贡献流水"), "sect_contribution_flow")

        handler = None
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    seg = ast.get_source_segment(source, dec) or ""
                    if "sect_contribution_flow.handle" in seg:
                        handler = node
        self.assertIsNotNone(handler, "handler must be registered")
        body = ast.get_source_segment(source, handler) or ""
        self.assertIn('summary(str(user_info["user_id"]))', body)
        self.assertIn("format_contribution_flow(", body)
        # 安全：不得用命令参数选择他人。
        self.assertNotIn("extract_plain_text", body)
        self.assertNotIn("args", body)


if __name__ == "__main__":
    unittest.main()
