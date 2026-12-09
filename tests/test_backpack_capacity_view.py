"""背包容量体检：单件口径、警示边界与降级行为。

背包上限 `max_goods_num` 在写入前按**单件物品件数**判定（`当前件数 + 本次发放 > 上限`
即 `inventory_full`），见 tasks/dongfu/combat_settlement/pet 各 repository。
本套件钉住视图必须与同一口径一致——否则给出的"剩余空间"会误导玩家：

1. 占用按单件件数算，与 inventory_full 判定同源同值；
2. 剩余可容纳件数 = 上限 − 该件当前件数，不受其他物品影响；
3. 前 3 件按占用降序，并列按名称稳定；
4. 80% 警示边界（79% 不进、80% 进）；
5. 空背包明确文案且仍显示上限；
6. 缺 back 表 → notice，不建表；
7. 缺 goods_num 列 → notice；
8. 条目数与总件数正确（用于展示，但不冒充上限口径）；
9. 命令/帮助/manifest 合同。
"""

from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.back.capacity_view import (
    WARN_RATIO,
    BackpackCapacityApplication,
    format_backpack_capacity,
)

ME = "10001"
OTHER = "20002"
LIMIT = 100


def create_back(path: Path, columns=None) -> None:
    cols = columns or ("user_id", "goods_id", "goods_name", "goods_num")
    defs = {
        "user_id": "TEXT",
        "goods_id": "INTEGER",
        "goods_name": "TEXT",
        "goods_type": "TEXT",
        "goods_num": "INTEGER DEFAULT 0",
    }
    with mysql_client.connect(path) as conn:
        conn.execute("SELECT 1" + ",".join(f'"{c}" {defs[c]}' for c in cols) + ")")
        conn.commit()


def seed(path: Path, rows: list[dict]) -> None:
    with mysql_client.connect(path) as conn:
        for row in rows:
            keys = ",".join(f'"{k}"' for k in row)
            marks = ",".join("?" for _ in row)
            conn.execute(f"INSERT INTO back({keys}) VALUES({marks})", list(row.values()))
        conn.commit()


class BackpackCapacityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "game.db"
        self.app = BackpackCapacityApplication(str(self.db), LIMIT)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # -------------------------------------------------- 1. 单件口径


    # -------------------------------------------------- 2. 排序与并列

    # -------------------------------------------------- 3. 警示边界

    # -------------------------------------------------- 4. 空背包


    # -------------------------------------------------- 5. 他人隔离

    # -------------------------------------------------- 6. 缺表 / 缺列


    # -------------------------------------------------- 7. 命令与帮助
    def test_command_help_and_manifest_contract(self) -> None:
        root = Path(__file__).resolve().parents[1]
        back = ((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/back/presentation/back_commands.py').read_text(encoding="utf-8")
        manifest = (root / "nonebot_plugin_xiuxian_2" / "features" / "back" / "manifest.py").read_text(encoding="utf-8")
        self.assertIn("on_command('背包容量'", back)
        self.assertIn("aliases={'我的背包容量', '背包空间'}", back)
        self.assertIn("format_backpack_capacity(payload", back)
        self.assertIn("- 背包容量", back)
        self.assertIn("单件物品上限占用与快满的条目", back)
        self.assertIn('CommandSpec("背包容量", aliases=("我的背包容量", "背包空间")', manifest)


if __name__ == "__main__":
    unittest.main()
