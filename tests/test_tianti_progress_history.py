"""我的炼体记录：只读个人炼体成长回执视图（P1）。"""

from __future__ import annotations

import json
from tests import mysql_client
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from nonebot_plugin_xiuxian_2.features.tianti_training.progress_history import (
    EMPTY_TEXT,
    MISSING_TEXT,
    TiantiProgressHistoryApplication,
    format_tianti_progress_history,
)

BREAKTHROUGH_DDL = (
    "SELECT 1"


)
QIAOXUE_DDL = (
    "SELECT 1"


)
STONE_DDL = (
    "SELECT 1"


)


class _Clock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment


class ProgressHistoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.game = Path(self.tmp.name) / "game.db"
        self.player = Path(self.tmp.name) / "player.db"
        self.now = datetime(2026, 11, 9, 12, 0, tzinfo=timezone.utc)
        with mysql_client.connect(self.player) as conn:
            conn.execute(BREAKTHROUGH_DDL)
            conn.execute(QIAOXUE_DDL)
            conn.commit()
        with mysql_client.connect(self.game) as conn:
            conn.execute(STONE_DDL)
            conn.commit()
        self.app = TiantiProgressHistoryApplication(
            self.game, self.player, clock=_Clock(self.now)
        )

    def _at(self, hours_ago: float = 1.0) -> str:
        return (self.now - timedelta(hours=hours_ago)).strftime("%Y-%m-%d %H:%M:%S")

    def _breakthrough(self, op, user, old, new, hp_cost, success, created=None):
        with mysql_client.connect(self.player) as conn:
            conn.execute(
                "INSERT INTO tianti_breakthrough_operations(operation_id,user_id,cultivation_rank,"
                "roll_success,old_level,new_level,hp_cost,new_hp,success,created_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (op, user, 1, int(success), old, new, hp_cost, 0, int(success), created or self._at()),
            )
            conn.commit()

    def _qiaoxue(self, op, user, name, group, hp_cost, opened_count, created=None, raw=None):
        payload = raw if raw is not None else json.dumps(
            {"name": name, "group": group, "effect_type": "base_per_min_ratio", "effect_value": 0.1},
            ensure_ascii=False,
        )
        with mysql_client.connect(self.player) as conn:
            conn.execute(
                "INSERT INTO tianti_qiaoxue_operations(operation_id,user_id,roll,qiaoxue_json,"
                "hp_cost,new_hp,opened_count,unlock_limit,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (op, user, 0, payload, hp_cost, 0, opened_count, 108, created or self._at()),
            )
            conn.commit()

    def _stone(self, op, user, requested, cost, gain, created=None):
        with mysql_client.connect(self.game) as conn:
            conn.execute(
                "INSERT INTO tianti_stone_training_operations(operation_id,user_id,requested_stone,"
                "stone_cost,hp_gain,new_hp,created_at) VALUES(?,?,?,?,?,?,?)",
                (op, user, requested, cost, gain, 0, created or self._at()),
            )
            conn.commit()

    # ---------------------------------------------------------------- sections


    # ---------------------------------------------------------------- degrade


    def test_empty_user_id_is_refused(self):
        summary = self.app.summary("")
        self.assertFalse(summary["ok"])
        self.assertEqual(summary["notice"], MISSING_TEXT)

    # ---------------------------------------------------------------- render


    # ---------------------------------------------------------------- wiring
    def test_handler_help_and_manifest_contract(self):
        root = Path(__file__).resolve().parents[1]
        source = ((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/tianti/presentation/tianti_commands.py').read_text(encoding="utf-8")
        self.assertIn('"我的炼体记录", aliases={"炼体记录"}', source)
        self.assertIn("format_tianti_progress_history(summary)", source)
        self.assertIn('tianti_progress_history_application.summary(str(user_info["user_id"]))', source)
        self.assertIn("- 我的炼体记录", source)
        self.assertNotIn(
            "args.extract_plain_text",
            source.split("tianti_progress_history.handle")[1],
        )
        # 三处冲窍上限与突破门控必须走共享纯函数（P2/P3）。
        self.assertIn("qiaoxue_unlock_limit(", source)
        self.assertIn("breakthrough_progress(", source)
        repository = (
            root / "nonebot_plugin_xiuxian_2" / "features" / "tianti_training" / "repository.py"
        ).read_text(encoding="utf-8")
        self.assertIn("qiaoxue_unlock_limit(", repository)
        self.assertNotIn("min(int(self.profile.levels()", repository)


class BreakthroughAndQiaoxueRulesTests(unittest.TestCase):
    """P2/P3/P4 纯函数：门控与上限单一来源。"""

    def test_qiaoxue_unlock_limit_boundaries(self):
        from nonebot_plugin_xiuxian_2.features.tianti_training.presentation import qiaoxue_unlock_limit

        self.assertEqual(qiaoxue_unlock_limit(0), 0)
        self.assertEqual(qiaoxue_unlock_limit(1), 3)
        self.assertEqual(qiaoxue_unlock_limit(36), 108)
        self.assertEqual(qiaoxue_unlock_limit(1000), 108)
        self.assertEqual(qiaoxue_unlock_limit(-5), 0)
        self.assertEqual(qiaoxue_unlock_limit(None), 0)
        self.assertEqual(qiaoxue_unlock_limit("bad"), 0)

    def test_breakthrough_progress_reasons(self):
        from nonebot_plugin_xiuxian_2.features.tianti_training.presentation import breakthrough_progress

        # 比较方向与写入路径一致：cultivation_rank 数值越大境界越低，需 <= required_rank。
        ready = breakthrough_progress(
            {"tianti_hp": 500}, next_level="金刚境", next_config={"need_hp": 100},
            required_rank=10, cultivation_rank=10,
        )
        self.assertTrue(ready.ready)
        self.assertEqual(ready.reason, "ready")
        self.assertEqual(ready.hp_shortfall, 0)

        low_hp = breakthrough_progress(
            {"tianti_hp": 40}, next_level="金刚境", next_config={"need_hp": 100},
            required_rank=10, cultivation_rank=10,
        )
        self.assertFalse(low_hp.ready)
        self.assertEqual(low_hp.reason, "hp_insufficient")
        self.assertEqual(low_hp.hp_shortfall, 60)

        low_realm = breakthrough_progress(
            {"tianti_hp": 500}, next_level="金刚境", next_config={"need_hp": 100},
            required_rank=3, cultivation_rank=10,
        )
        self.assertEqual(low_realm.reason, "cultivation_insufficient")

        top = breakthrough_progress(
            {"tianti_hp": 500}, next_level=None, next_config=None,
            required_rank=0, cultivation_rank=0,
        )
        self.assertTrue(top.max_level)
        self.assertEqual(top.reason, "max_level")
        self.assertFalse(top.ready)

    def test_breakthrough_progress_tolerates_bad_data(self):
        from nonebot_plugin_xiuxian_2.features.tianti_training.presentation import breakthrough_progress

        broken = breakthrough_progress(
            None, next_level="金刚境", next_config={"need_hp": "bad"},
            required_rank=None, cultivation_rank=None,
        )
        self.assertEqual(broken.current_hp, 0)
        self.assertEqual(broken.required_hp, 0)
        # 坏 need_hp fail-closed：绝不显示「可以突破」。
        self.assertFalse(broken.ready)
        self.assertEqual(broken.reason, "hp_insufficient")
        self.assertEqual(broken.hp_shortfall, 0)

    def test_render_breakthrough_status_four_states(self):
        from nonebot_plugin_xiuxian_2.features.tianti_training.presentation import (
            breakthrough_progress,
            render_breakthrough_status,
        )

        def line(**overrides):
            kwargs = dict(
                data={"tianti_hp": 500}, next_level="金刚境", next_config={"need_hp": 100},
                required_rank=10, cultivation_rank=10,
            )
            kwargs.update(overrides)
            return render_breakthrough_status(breakthrough_progress(kwargs.pop("data"), **kwargs))

        self.assertIn("现在可以突破", line())
        self.assertIn("还差60炼体气血", line(data={"tianti_hp": 40}))
        self.assertIn("修仙境界不足", line(required_rank=3))
        self.assertIn("已达炼体最高境界", line(next_level=None, next_config=None))


if __name__ == "__main__":
    unittest.main()
