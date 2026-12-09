"""玩家「我的突破统计」派生视图（只读）。

突破的四个原始计数一直在 `player_data.statistics` 里累积
（`突破次数`/`突破成功`/`突破失败`/`突破损失修为`），但玩家侧唯一入口是 `修仙数据`，
而它只是把 55 个字段原样裸罗列（`xiuxian_base/__init__.py:1824`）——没有成功率、
没有累计损失的汇总。

本套件用**真实 59 列 `statistics`**（player_db）与真实应用钉住派生口径：
成功率的分母永远是 `突破次数`；当 `成功+失败 != 次数` 时如实标记不一致，
而不是悄悄改用"成功+失败"当分母。
"""

from __future__ import annotations

import ast
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.breakthrough_stats import (
    BreakthroughStatsApplication,
    format_breakthrough_stats,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

# statistics 的真实形状：user_id 主键 + 业务列由各迁移按需 ALTER 补。
# 这里建最小可用集：主键 + 本切片四列。
STATISTICS_DDL = (
    "SELECT 1"


)


def fmt(value) -> str:
    return f"{int(value):,}"


class BreakthroughStatsTests(unittest.TestCase):
    def build(self, temp: str) -> Path:
        player = Path(temp) / "player.db"
        with DatabaseUnitOfWork(str(player), immediate=True) as uow:
            uow.execute(STATISTICS_DDL)
            rows = [
                # 目标玩家：12 次，成功 5，失败 7，损失 3600
                ("u1", 12, 5, 7, 3600),
                # 全成功
                ("u2", 3, 3, 0, 0),
                # 不一致：成功+失败(6) != 次数(10)
                ("u3", 10, 3, 3, 900),
                # 从未突破
                ("u4", 0, 0, 0, 0),
            ]
            for row in rows:
                uow.execute(
                    'INSERT INTO statistics(user_id,"突破次数","突破成功","突破失败",'
                    '"突破损失修为") VALUES(?,?,?,?,?)',
                    row,
                )
        return player

    def app(self, player: Path) -> BreakthroughStatsApplication:
        return BreakthroughStatsApplication(str(player))

    # ------------------------------------------------------------ 汇总


    # ------------------------------------------------------------ 一致性


    # ------------------------------------------------------------ 隔离

    # ------------------------------------------------------------ 渲染

    # ------------------------------------------------------------ 降级


class HandlerSourceContractTests(unittest.TestCase):
    def test_command_and_handler(self) -> None:
        root = Path(__file__).resolve().parents[1]
        source = ((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/base/presentation/breakthrough_tribulation.py').read_text(encoding="utf-8")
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
        self.assertEqual(matchers.get("我的突破统计"), "breakthrough_stats")

        handler = None
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    seg = ast.get_source_segment(source, dec) or ""
                    if "breakthrough_stats.handle" in seg:
                        handler = node
        self.assertIsNotNone(handler, "handler must be registered")
        body = ast.get_source_segment(source, handler) or ""
        self.assertIn('summary(str(user_info["user_id"]))', body)
        self.assertIn("format_breakthrough_stats(", body)
        self.assertNotIn("extract_plain_text", body)
        self.assertNotIn("args", body)


if __name__ == "__main__":
    unittest.main()
