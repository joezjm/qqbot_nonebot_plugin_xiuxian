"""师徒解除清算：120% 权威传功修为的原子收取与防刷（P1–P4）。

覆盖：120% 向上取整的纯算术、权威账目按配对隔离、余额不足拒绝、
重放/冲突/并发二次解除、缺表缺列的 fail-closed（含**账目不可读时不得免费解除**）、
统计与历史写入，以及“拜师→传功→解除→再拜”整循环不产生净修为。
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.mentor_dissolution import (
    STATUS_INSUFFICIENT,
    STATUS_NO_CHARGE,
    STATUS_READY,
    dissolution_charge,
    dissolution_decision,
    render_dissolution_line,
)
from nonebot_plugin_xiuxian_2.features.buff.mentor_dissolution_repository import (
    LEDGER_UNAVAILABLE,
    OPERATION_TABLE,
    SCHEMA_MISSING,
    MentorDissolutionService,
)
from nonebot_plugin_xiuxian_2.features.buff.migrations import (
    apply_mentor_dissolution_operations,
    apply_mentor_dissolution_player_schema,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

MENTOR_DDL = (
    "SELECT 1"


)
STATISTICS_DDL = (
    "SELECT 1"


)
USER_DDL = "SELECT 1"
TRANSMISSION_DDL = (
    "SELECT 1"


)


def _transmission_payload(mentor_id: str, apprentice_id: str, reward: int) -> str:
    return (
        f'["{mentor_id}","{apprentice_id}",0,{reward},0,0,0,0,0,0,'
        '"d","d"]'
    )


class DissolutionChargeTests(unittest.TestCase):
    """P1：120% 向上取整的纯算术与判定。"""

    def test_charge_is_120_percent_rounded_up(self):
        self.assertEqual(dissolution_charge(0), 0)
        self.assertEqual(dissolution_charge(1), 2)       # 1.2 -> 2
        self.assertEqual(dissolution_charge(5), 6)       # 6.0 -> 6
        self.assertEqual(dissolution_charge(1000), 1200)
        self.assertEqual(dissolution_charge(3), 4)       # 3.6 -> 4
        self.assertEqual(dissolution_charge(10**12), 12 * 10**11)

    def test_charge_tolerates_bad_values(self):
        for bad in (None, "x", "", -5, 0.0, object()):
            with self.subTest(bad=bad):
                self.assertEqual(dissolution_charge(bad), 0)

    def test_decision_states(self):
        self.assertEqual(dissolution_decision(gained_exp=0, apprentice_exp=100).status, STATUS_NO_CHARGE)
        ready = dissolution_decision(gained_exp=1000, apprentice_exp=1200)
        self.assertEqual(ready.status, STATUS_READY)
        self.assertTrue(ready.payable and ready.charged)
        self.assertEqual(ready.shortfall, 0)
        poor = dissolution_decision(gained_exp=1000, apprentice_exp=1199)
        self.assertEqual(poor.status, STATUS_INSUFFICIENT)
        self.assertFalse(poor.payable)
        self.assertEqual(poor.shortfall, 1)

    def test_render_line_states(self):
        self.assertEqual(render_dissolution_line(dissolution_decision(gained_exp=0, apprentice_exp=9)), "")
        ready = render_dissolution_line(
            dissolution_decision(gained_exp=1000, apprentice_exp=1200), format_number=lambda v: f"{v:,}"
        )
        self.assertIn("1,200", ready)
        poor = render_dissolution_line(
            dissolution_decision(gained_exp=1000, apprentice_exp=10),
            format_number=lambda v: f"{v:,}",
            refusal_tail="师门未变。",
        )
        self.assertIn("还差 1,190", poor)
        self.assertIn("师门未变。", poor)


class DissolutionSettlementTests(unittest.TestCase):
    """P2–P3：原子清算、权威账目、幂等/并发与 fail-closed。"""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.game, self.player = root / "g.db", root / "p.db"
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute(MENTOR_DDL)
            uow.execute(STATISTICS_DDL)
            uow.executemany(
                "INSERT INTO mentor(user_id,mentor_id,apprentice_ids,mentor_rebind_cd,"
                "mentor_history,bind_time,breakthrough_reward_count) VALUES (?,?,?,?,?,?,?)",
                [
                    ("m", None, '["a"]', "{}", "[]", None, 0),
                    ("a", "m", "[]", "{}", "[]", "old", 2),
                ],
            )
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute(USER_DDL)
            uow.executemany(
                "INSERT INTO user_xiuxian VALUES (?,?,?)",
                [("m", "金丹境圆满", 5000), ("a", "感气境初期", 2000)],
            )
            uow.execute(TRANSMISSION_DDL)
        self.service = MentorDissolutionService(self.game, self.player)

    # -- helpers ---------------------------------------------------------
    def _migrate(self):
        with DatabaseUnitOfWork(self.game, immediate=True) as uow:
            apply_mentor_dissolution_operations(uow)

    def _transmit(self, reward: int, mentor="m", apprentice="a", operation="t1"):
        with DatabaseUnitOfWork(self.game, immediate=True) as uow:
            uow.execute(
                "INSERT INTO mentor_transmission_operations(operation_id,payload,reward_exp)"
                " VALUES (?,?,?)",
                (operation, _transmission_payload(mentor, apprentice, reward), reward),
            )

    def _exp(self, user="a"):
        with DatabaseUnitOfWork(self.game, read_only=True) as uow:
            return uow.query_one("SELECT exp FROM user_xiuxian WHERE user_id=?", (user,))["exp"]

    def _stat(self, key: str, user="a"):
        with DatabaseUnitOfWork(self.player, read_only=True) as uow:
            row = uow.query_one(
                f'SELECT "{key}" FROM statistics WHERE user_id=?', (user,)
            )
        return None if row is None else row[key]

    def _count_receipts(self) -> int:
        with DatabaseUnitOfWork(self.game, read_only=True) as uow:
            return uow.query_one(f"SELECT COUNT(*) AS n FROM {OPERATION_TABLE}")["n"]

    def _mentor_row(self, user="a"):
        with DatabaseUnitOfWork(self.player, read_only=True) as uow:
            return uow.query_one(
                "SELECT mentor_id,apprentice_ids,bind_time,mentor_cd_until,"
                "apprentice_cd_until, mentor_rebind_cd, mentor_history"
                " FROM mentor WHERE user_id=?",
                (user,),
            )

    def call(self, operation="d1", action="leave", level="感气境初期"):
        return self.service.settle(
            operation, "m", "a", action=action,
            expected_apprentice_level=level, occurred_at="2026-11-10 12:00:00",
            cooldown_field="apprentice_cd_until", cooldown_until="2026-11-17 12:00:00",
            pair_rebind_until="2026-12-10 12:00:00", history_limit=50,
            mentor_desc="逐出", apprentice_desc="被逐出",
            mentor_cd_until="2026-11-17 12:00:00",
        )

    # -- happy path ------------------------------------------------------


    # -- refusal --------------------------------------------------------


    # -- idempotency / concurrency ---------------------------------------


    # -- fail closed ------------------------------------------------------


if __name__ == "__main__":
    unittest.main()
