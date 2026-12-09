"""玩家「我的资产总览」视图（跨库个人资产一览）。

The gap this feature closes: a player's holdings live in two databases and five
tables — 灵石 (`user_xiuxian`), 灵庄 (`bank_accounts`), 宗门 (`sects`),
背包 (`back`), 竞技场 (`arena`) — and before this slice there was no single
command that showed them together.  `grep` over every `on_command`/`on_regex`
in `xiuxian/` for 资产/总览/一览 returned nothing.

This suite pins the composition against REAL column sets (the legacy
`user_xiuxian`/`sects`/`back` shape from `xiuxian2_handle` + `XiuConfig` ALTERs,
and the migrated `bank_accounts`/`arena` shape), the real
`PlayerAssetsOverviewApplication`, and a pure-rendering contract.
"""

from __future__ import annotations

import ast
import asyncio
from tests import mysql_client
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.assets_overview import (
    PlayerAssetsOverviewApplication,
    format_assets_overview,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.uow import _CONNECTION_SCOPE
from nonebot_plugin_xiuxian_2.features.info.profile_repository import PlayerProfileSqlRepository

# Authoritative legacy shapes (xiuxian2_handle DDL + XiuConfig().sql_user_xiuxian).
USER_XIUXIAN_DDL = (
    "SELECT 1"


)
SECTS_DDL = "SELECT 1"
BACK_DDL = (
    "SELECT 1"

)
# Migrated shapes (features/bank/migrations.py, features/arena/migrations.py).
BANK_DDL = (
    "SELECT 1"

)
ARENA_DDL = (
    "SELECT 1"
)


def _fmt(value) -> str:
    return f"{int(value):,}"


class AssetsOverviewTests(unittest.TestCase):
    """Drive the overview the way the ``我的资产总览`` handler drives it."""

    def build(
        self,
        temp: str,
        *,
        with_bank: bool = True,
        with_arena: bool = True,
        with_player_db: bool = True,
        with_sects: bool = True,
        with_back: bool = True,
    ) -> tuple[Path, Path]:
        game = Path(temp) / "game.db"
        player = Path(temp) / "player.db"
        with DatabaseUnitOfWork(str(game)) as uow:
            uow.execute(USER_XIUXIAN_DDL)
            if with_sects:
                uow.execute(SECTS_DDL)
            if with_back:
                uow.execute(BACK_DDL)
            if with_bank:
                uow.execute(BANK_DDL)
            # 目标玩家：有宗门、有贡献
            uow.execute(
                "INSERT INTO user_xiuxian(id,user_id,user_name,stone,sect_id,sect_position,"
                "sect_contribution) VALUES(1,'u1','甲',123456,7,0,8800)"
            )
            # 另一名玩家：全部资产都很大，用于验证玩家隔离
            uow.execute(
                "INSERT INTO user_xiuxian(id,user_id,user_name,stone,sect_id,sect_position,"
                "sect_contribution) VALUES(2,'u2','乙',999999,8,0,777777)"
            )
            if with_sects:
                uow.execute("INSERT INTO sects(sect_id,sect_name,sect_owner) VALUES(7,'青云宗','u1')")
                uow.execute("INSERT INTO sects(sect_id,sect_name,sect_owner) VALUES(8,'黑水宗','u2')")
            if with_back:
                uow.execute("INSERT INTO back VALUES('u1',1,'丹药',5,0)")
                uow.execute("INSERT INTO back VALUES('u1',2,'材料',12,0)")
                uow.execute("INSERT INTO back VALUES('u1',3,'空物',0,0)")  # goods_num=0 不计
                uow.execute("INSERT INTO back VALUES('u2',9,'巨款',5000,0)")
            if with_bank:
                uow.execute("INSERT INTO bank_accounts VALUES('u1',500000,'黄金','2026-10-30T00:00:00')")
                uow.execute("INSERT INTO bank_accounts VALUES('u2',888888,'钻石','2026-10-30T00:00:00')")

        if not with_player_db:
            player.write_bytes(b"")
        else:
            with DatabaseUnitOfWork(str(player)) as uow:
                if with_arena:
                    uow.execute(ARENA_DDL)
                    uow.execute("INSERT INTO arena VALUES('u1',1520,'白银',3300)")
                    uow.execute("INSERT INTO arena VALUES('u2',9999,'王者',99999)")
        return game, player

    def app(self, temp: str, **kwargs) -> PlayerAssetsOverviewApplication:
        game, player = self.build(temp, **kwargs)
        return PlayerAssetsOverviewApplication(str(game), str(player))

    # ------------------------------------------------------------ 完整取数


    def _dispatch_handler(self, application, check_user):
        path = ((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py')
        handler = next(node for node in ast.parse(path.read_text(encoding="utf-8")).body
                       if isinstance(node, ast.AsyncFunctionDef) and node.name == "assets_overview_")
        handler.decorator_list = []
        replies = []

        class Finished(Exception):
            pass

        async def assign_bot(**kwargs):
            self.assertIsNone(_CONNECTION_SCOPE.get())
            return kwargs["bot"], 1

        async def send(bot, event, text, **kwargs):
            self.assertIsNone(_CONNECTION_SCOPE.get(), "a connection scope must never span await")
            replies.append(text)

        async def finish():
            self.assertIsNone(_CONNECTION_SCOPE.get())
            raise Finished

        namespace = {"DatabaseUnitOfWork": DatabaseUnitOfWork, "assign_bot": assign_bot,
                     "check_user": check_user, "handle_send": send,
                     "assets_overview_application": application,
                     "format_assets_overview": format_assets_overview, "number_to": _fmt,
                     "assets_overview": SimpleNamespace(finish=finish)}
        exec(compile(ast.Module(body=[handler], type_ignores=[]), str(path), "exec"), namespace)
        with self.assertRaises(Finished):
            asyncio.run(namespace["assets_overview_"](object(), object()))
        self.assertIsNone(_CONNECTION_SCOPE.get())
        return replies


    def test_handler_rejected_user_does_not_read_assets_or_hold_scope_for_reply(self):
        application = SimpleNamespace(overview=lambda *args, **kwargs: self.fail("rejected user read"))
        self.assertEqual(self._dispatch_handler(application, lambda event: (False, None, "blocked")), ["blocked"])


    # ------------------------------------------------------------ 玩家隔离

    # ---------------------------------------------------------- 分段省略


    # ---------------------------------------------------------- 错误响应


    # ------------------------------------------------------------ 纯函数
    def test_render_omits_bank_level_when_blank(self) -> None:
        payload = {
            "found": True, "stone": 10, "bank_saved": 500, "bank_level": None,
            "sect_name": None, "sect_contribution": None,
            "bag_kinds": None, "bag_items": None,
            "arena_rank": None, "arena_score": None, "arena_honor": None,
        }
        text = format_assets_overview(payload, format_number=_fmt)
        self.assertIn("灵庄存款：500", text)
        self.assertNotIn("（", text)

    def test_render_sect_without_contribution(self) -> None:
        payload = {
            "found": True, "stone": 10, "bank_saved": None, "bank_level": None,
            "sect_name": "青云宗", "sect_contribution": None,
            "bag_kinds": None, "bag_items": None,
            "arena_rank": None, "arena_score": None, "arena_honor": None,
        }
        self.assertIn("宗门：青云宗", format_assets_overview(payload, format_number=_fmt))

    # ------------------------------------------------------- handler 源合同
    def test_handler_source_contract(self) -> None:
        path = (
            (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py'
        )
        source = path.read_text(encoding="utf-8")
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
        self.assertEqual(matchers.get("我的资产总览"), "assets_overview")

        handler = None
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    seg = ast.get_source_segment(source, dec) or ""
                    if "assets_overview.handle" in seg:
                        handler = node
        self.assertIsNotNone(handler, "assets_overview handler must be registered")
        body = ast.get_source_segment(source, handler) or ""
        self.assertIn('str(user_info["user_id"])', body)
        self.assertIn("profile=user_info", body)
        self.assertIn("format_assets_overview(", body)
        # 安全：不得把命令参数里的 user_id 传给应用。
        self.assertNotIn("extract_plain_text", body)
        self.assertNotIn("args", body)


if __name__ == "__main__":
    unittest.main()
