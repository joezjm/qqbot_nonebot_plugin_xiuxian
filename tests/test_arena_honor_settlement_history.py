from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.arena.honor_settlement_view import (
    render_honor_settlements,
)
from nonebot_plugin_xiuxian_2.features.arena.migrations import (
    apply_arena_daily_reward_player,
    apply_arena_season_reward,
)
from nonebot_plugin_xiuxian_2.features.arena.season_reward_application import (
    ArenaSeasonRewardApplication,
)
from nonebot_plugin_xiuxian_2.features.arena.season_reward_repository import (
    ArenaHonorSettlement,
    ArenaSeasonRewardRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


def _payload(
    user_id: str,
    season_key: str,
    *,
    base: int,
    bonus: int,
    rank: str = "黄金",
    position: int = 3,
) -> str:
    return json.dumps(
        [
            user_id,
            season_key,
            2000,
            rank,
            position,
            100,
            200,
            base,
            bonus,
            [],
            99,
            None,
        ],
        ensure_ascii=True,
        sort_keys=True,
    )


class ArenaHonorSettlementHistoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with DatabaseUnitOfWork(self.game, immediate=True) as uow:
            apply_arena_season_reward(uow)
        self.repository = ArenaSeasonRewardRepository(self.game, self.player)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def insert(
        self,
        season_key: str,
        *,
        user_id: str = "u1",
        honor: int = 600,
        honor_points: int = 1600,
        earned: int = 2600,
        payload: str | None = None,
    ) -> None:
        with DatabaseUnitOfWork(self.game, immediate=True) as uow:
            uow.execute(
                "INSERT INTO arena_season_reward_operations("
                "operation_id,payload,season_key,user_id,honor,honor_points,total_honor_earned"
                ") VALUES(?,?,?,?,?,?,?)",
                (
                    f"{user_id}:{season_key}",
                    payload if payload is not None else _payload(user_id, season_key, base=300, bonus=300),
                    season_key,
                    user_id,
                    honor,
                    honor_points,
                    earned,
                ),
            )


    def test_application_delegates_recent_settlements(self) -> None:
        calls = []

        class FakeRepository:
            def recent_settlements(self, user_id, limit=5):
                calls.append((user_id, limit))
                return ("sentinel",)

        application = ArenaSeasonRewardApplication(
            self.game, self.player, repository=FakeRepository()
        )

        self.assertEqual(("sentinel",), application.recent_settlements("u1", limit=3))
        self.assertEqual([("u1", 3)], calls)

    def test_empty_renderer_shows_auto_settlement_note(self) -> None:
        text = render_honor_settlements(())

        self.assertIn("【最近荣誉结算】", text)
        self.assertIn("暂无荣誉结算记录", text)

    def test_renderer_formats_details_and_legacy_rows(self) -> None:
        detailed = ArenaHonorSettlement(
            "2026-10-29", 600, 1600, 2600, 300, 300, "黄金", 3, True
        )
        legacy = ArenaHonorSettlement("2026-10-28", 100, 1100, 1200, 0, 0, "", 0, False)

        text = render_honor_settlements((detailed, legacy), limit=5)

        self.assertIn("2026-10-29：基础 300 + 排名 300 = 本次 600", text)
        self.assertIn("黄金第3名", text)
        self.assertIn("2026-10-28：本次 +100 荣誉", text)
        self.assertIn("明细不可用", text)
        self.assertIn("最多显示最近 5 次", text)

    def test_honor_handler_keeps_estimate_and_appends_history(self) -> None:
        source_path = (
            (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/arena/presentation/arena_commands.py'
        )
        source = source_path.read_text(encoding="utf-8")
        start = source.index("async def arena_honor_")
        block = source[start : source.index("async def arena_buy_challenge_", start)]

        self.assertIn("recent_settlements(user_id)", block)
        self.assertIn("render_honor_settlements(settlements)", block)
        self.assertIn("明日预计奖励", block)


if __name__ == "__main__":
    unittest.main()
