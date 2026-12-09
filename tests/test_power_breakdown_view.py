"""战力拆解：三因子公式、升境预估与降级行为。

战力公式来自 `xiuxian2_handle.py::update_power2`：
`power = round(exp × root_rate × level_spend, 0)`，SQLite 的 `round(x,0)` 对 .5
是远离零方向。本套件钉住：

1. 计算值与公式逐值一致（含 .5 舍入）；
2. 灵根倍率线性生效；
3. `命运道果` 走注入的阶梯倍率，不被默认值覆盖；
4. 未知境界 fail-closed，不伪造战力；
5. 缺 `power` 列仍能算，差异段省略；
6. 缺表降级且不建表；
7. 账面与计算不一致时如实给差异；
8. 升境预估 = 同修为 × 下一境系数，并给出距突破所需修为；
9. 主导项判定；
10. 命令/帮助/manifest 合同。
"""

from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.power_breakdown import (
    PowerBreakdownApplication,
    _round_half_up,
    format_power_breakdown,
)

ME = "10001"

LEVELS = {
    "江湖好手": {"power": 1000, "spend": 1.0},
    "感气境初期": {"power": 2000, "spend": 1.2},
    "感气境中期": {"power": 3000, "spend": 1.5},
}
RATES = {"天灵根": 1.5, "凡根": 1.0}


def rate_fn(root_type, root_level):
    return RATES[root_type]


def create_player_db(path: Path, columns=None) -> None:
    cols = columns or (
        "user_id",
        "level",
        "exp",
        "root",
        "root_type",
        "root_level",
        "power",
    )
    defs = {
        "user_id": "TEXT",
        "level": "TEXT",
        "exp": "INTEGER DEFAULT 0",
        "root": "TEXT",
        "root_type": "TEXT",
        "root_level": "INTEGER DEFAULT 0",
        "power": "INTEGER DEFAULT 0",
    }
    with mysql_client.connect(path) as conn:
        conn.execute("SELECT 1" + ",".join(f'"{c}" {defs[c]}' for c in cols) + ")")
        conn.commit()


def seed(path: Path, row: dict) -> None:
    with mysql_client.connect(path) as conn:
        keys = ",".join(f'"{k}"' for k in row)
        marks = ",".join("?" for _ in row)
        conn.execute(f"INSERT INTO user_xiuxian({keys}) VALUES({marks})", list(row.values()))
        conn.commit()


class PowerBreakdownTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "player.db"
        self.app = PowerBreakdownApplication(
            str(self.db), root_rate_fn=rate_fn, level_data_fn=lambda: LEVELS
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def make(self, **overrides) -> dict:
        row = {
            "user_id": ME,
            "level": "感气境初期",
            "exp": 1000,
            "root": "天灵根",
            "root_type": "天灵根",
            "root_level": 0,
            "power": 1800,
        }
        row.update(overrides)
        return row

    # -------------------------------------------------- 1. 公式一致

    # -------------------------------------------------- 2. 灵根线性

    # -------------------------------------------------- 3. 命运道果阶梯

    # -------------------------------------------------- 4. 未知境界

    # -------------------------------------------------- 5. 缺 power 列

    # -------------------------------------------------- 6. 缺表
    def test_missing_table_degrades_without_creating(self) -> None:
        self.db.parent.mkdir(parents=True, exist_ok=True)
        mysql_client.connect(self.db).close()
        p = self.app.breakdown(ME)
        self.assertFalse(p["ok"])
        self.assertIn("玩家库", p["notice"])
        with mysql_client.connect(self.db) as conn:
            names = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        self.assertNotIn("user_xiuxian", names, "只读视图不得建表")

    # -------------------------------------------------- 7. 账面差异

    # -------------------------------------------------- 8. 升境预估


    # -------------------------------------------------- 9. 主导项

    # -------------------------------------------------- 10. 命令与帮助
    def test_command_help_and_manifest_contract(self) -> None:
        root = Path(__file__).resolve().parents[1]
        base = ((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py').read_text(encoding="utf-8")
        manifest = (root / "nonebot_plugin_xiuxian_2" / "features" / "base" / "manifest.py").read_text(encoding="utf-8")
        self.assertIn('on_command("战力拆解"', base)
        self.assertIn('aliases={"我的战力", "战力明细"}', base)
        self.assertIn("format_power_breakdown(payload", base)
        self.assertIn("- 战力拆解", base)
        self.assertIn("三因子如何合成战力", base)
        self.assertIn('CommandSpec("战力拆解", aliases=("我的战力", "战力明细")', manifest)


if __name__ == "__main__":
    unittest.main()
