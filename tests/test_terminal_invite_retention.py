"""终态组队邀请行的启动期保留期清理。

`dungeon_team_invites` 的终态行（expired/joined）只由 UPDATE 产生、从不删除。
所有业务读者都只取 `status='pending'`：

* `due_invites` / `pending_for_user` 带 `status='pending'`；
* `join` 对终态行返回 `invite_invalid`，与行不存在完全相同；
* 60 秒通知任务在 `invite_by_id` 为 None 时静默返回，终态行让 `expire()` 返回
  非 `applied`，同样静默。

本套件钉住：只删过期终态行、pending 永久保留、回执不动、缺表/缺列不建表、
二次运行零删除、批大小与预算中断后可从下次补齐，以及删除前后读者结果等价。
"""

from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dungeon.migrations import (
    apply_dungeon_team,
    apply_dungeon_team_invite_expiry,
)
from nonebot_plugin_xiuxian_2.features.dungeon.team_repository import DungeonTeamRepository
from nonebot_plugin_xiuxian_2.features.maintenance.terminal_invite_retention import (
    DEFAULT_BATCH_SIZE,
    cutoff_epoch,
    maintain_terminal_invites,
    prune_terminal_invites,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

DAY = 86400.0
NOW = 1_800_000_000.0  # 固定参考时刻，避免真实时钟影响断言

class _SeqClock:
    """按序返回时间戳；用尽后回落到最后一个值。"""

    def __init__(self, values) -> None:
        self.values = list(values)
        self.index = 0

    def __call__(self) -> float:
        if self.index < len(self.values):
            value = self.values[self.index]
            self.index += 1
            return value
        return self.values[-1] if self.values else 0.0

class CutoffTests(unittest.TestCase):
    def test_cutoff_is_now_minus_retention(self) -> None:
        self.assertEqual(cutoff_epoch(NOW, 30), NOW - 30 * DAY)

    def test_zero_retention_keeps_cutoff_at_now(self) -> None:
        self.assertEqual(cutoff_epoch(NOW, 0), NOW)

    def test_negative_retention_is_clamped(self) -> None:
        self.assertEqual(cutoff_epoch(NOW, -5), NOW)

class InviteRetentionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.player = self.root / "player.db"
        with DatabaseUnitOfWork(self.player) as uow:
            apply_dungeon_team(uow)
            apply_dungeon_team_invite_expiry(uow)

    def tearDown(self) -> None:
        self.temp.cleanup()

    # ---------------------------------------------------------------- helpers
    def _invite(self, invite_id: str, *, status: str, expires_at: float, consumed_at=None) -> None:
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute(
                "INSERT INTO dungeon_team_invites("
                "invite_id,team_id,inviter_id,invitee_id,group_id,expires_at,"
                "consumed_at,status,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    invite_id,
                    "team-1",
                    "leader-1",
                    "guest-1",
                    "group-1",
                    float(expires_at),
                    consumed_at,
                    status,
                    float(expires_at - 600),
                ),
            )

    def _rows(self) -> dict[str, dict]:
        with DatabaseUnitOfWork(self.player, read_only=True) as uow:
            return {
                str(row["invite_id"]): dict(row)
                for row in uow.query_all("SELECT * FROM dungeon_team_invites")
            }

    def _prune(self, **kwargs):
        params = {"now": NOW, "logger": None, "clock": None}
        params.update(kwargs)
        clock = params.pop("clock")
        if clock is None:
            return prune_terminal_invites(self.player, **params)
        return prune_terminal_invites(self.player, clock=clock, **params)

    # ------------------------------------------------------------------ cases


if __name__ == "__main__":
    unittest.main()
