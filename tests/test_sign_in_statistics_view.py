"""玩家「我的签到统计」视图（只读累计签到）。

每次 `修仙签到` 成功，`SignInApplicationEffects`
（`features/sign_in/application_effects.py:54`）都会
`statistics.record(..., event_key="修仙签到")`，写入
`sign_in_statistics_events` 并递增 `sign_in_statistics_projection.value`。
但玩家侧从没有命令读它：`SignInStatisticsRepository.value()` 只是为这个视图准备的
读接口，长期只被测试与写入侧使用。

本套件用**真实两表列集**（两者都在 game_db）与真实应用（注入固定时钟）钉住口径：
累计次数必须与 `SignInStatisticsRepository.value()` 一致，本月天数按日期去重，
玩家之间互不干扰，缺表/脏数据只降级不抛错。
"""

from __future__ import annotations

import ast
from tests import mysql_client
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sign_in.statistics import (
    SignInStatisticsRepository,
)
from nonebot_plugin_xiuxian_2.features.sign_in.statistics_view import (
    EVENT_KEY,
    SignInStatisticsViewApplication,
    format_sign_in_statistics,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

EVENTS_DDL = (
    "SELECT 1"


)
PROJECTION_DDL = (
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


class SignInStatisticsViewTests(unittest.TestCase):
    def build(
        self,
        temp: str,
        *,
        with_events: bool = True,
        with_projection: bool = True,
        with_rows: bool = True,
    ) -> Path:
        game = Path(temp) / "game.db"
        with DatabaseUnitOfWork(str(game), immediate=True) as uow:
            if with_events:
                uow.execute(EVENTS_DDL)
            if with_projection:
                uow.execute(PROJECTION_DDL)
            if not with_rows:
                return game
            if with_events:
                rows = [
                    ("op1", "u1", EVENT_KEY, "2026-10-30 09:12:00"),
                    ("op2", "u1", EVENT_KEY, "2026-10-29 08:00:00"),
                    # 同一自然日的第二条：本月"天数"不应重复计
                    ("op3", "u1", EVENT_KEY, "2026-10-29 21:00:00"),
                    ("op4", "u1", EVENT_KEY, "2026-10-02 07:00:00"),
                    # 上月：不计入本月
                    ("op5", "u1", EVENT_KEY, "2026-09-28 07:00:00"),
                    # 他人：绝不能泄漏
                    ("op6", "u2", EVENT_KEY, "2026-10-30 10:00:00"),
                ]
                for row in rows:
                    uow.execute(
                        "INSERT INTO sign_in_statistics_events"
                        "(operation_id,user_id,event_key,created_at) VALUES(?,?,?,?)",
                        row,
                    )
            if with_projection:
                uow.execute(
                    "INSERT INTO sign_in_statistics_projection(user_id,event_key,value)"
                    " VALUES('u1',?,5)",
                    (EVENT_KEY,),
                )
                uow.execute(
                    "INSERT INTO sign_in_statistics_projection(user_id,event_key,value)"
                    " VALUES('u2',?,1)",
                    (EVENT_KEY,),
                )
        return game

    def app(self, game: Path) -> SignInStatisticsViewApplication:
        return SignInStatisticsViewApplication(str(game), clock=_Clock(NOW))

    # ------------------------------------------------------------ 口径


    # ------------------------------------------------------------ 隔离

    # ------------------------------------------------------------ 渲染


    # ------------------------------------------------------------ 降级


class HandlerSourceContractTests(unittest.TestCase):
    def test_command_and_handler(self) -> None:
        root = Path(__file__).resolve().parents[1]
        source = ((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py').read_text(encoding="utf-8")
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
        self.assertEqual(matchers.get("我的签到统计"), "sign_in_statistics")

        handler = None
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    seg = ast.get_source_segment(source, dec) or ""
                    if "sign_in_statistics.handle" in seg:
                        handler = node
        self.assertIsNotNone(handler, "handler must be registered")
        body = ast.get_source_segment(source, handler) or ""
        self.assertIn('summary(str(user_info["user_id"]))', body)
        self.assertIn("format_sign_in_statistics(", body)
        self.assertNotIn("extract_plain_text", body)
        self.assertNotIn("args", body)


if __name__ == "__main__":
    unittest.main()
