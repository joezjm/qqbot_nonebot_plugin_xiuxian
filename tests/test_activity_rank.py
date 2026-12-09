"""Activity rank feature: config, board queries, claim, views, help.

Written as ``unittest.TestCase`` because the CI quality job collects tests with
``python -m unittest discover``.
"""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.migrations import (
    apply_activity_rank_indexes,
    apply_activity_state_schema,
)
from nonebot_plugin_xiuxian_2.features.activity.rank import (
    board_by_query,
    board_labels,
    position_text,
    rewards_for_board,
    tier_for_position,
    value_text,
)
from nonebot_plugin_xiuxian_2.features.activity.rank_claim_application import (
    ActivityRankClaimApplication,
)
from nonebot_plugin_xiuxian_2.features.activity.rank_claim_repository import (
    ActivityRankClaimRepository,
)
from nonebot_plugin_xiuxian_2.features.activity.read_model_application import (
    ActivityReadModelApplication,
)
from nonebot_plugin_xiuxian_2.features.activity.read_model_repository import (
    ActivityReadModelSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.activity.presentation.activity_config import (
    DEFAULT_RANK_BOARDS,
    activity_rank_config,
)
from nonebot_plugin_xiuxian_2.adapters.nonebot.markdown import (
    strip_md_command_links,
)

NOW = datetime(2026, 10, 15, 12)
ROOT = Path(__file__).resolve().parents[1]
ACTIVITY_MODULE = (
    (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/activity/presentation/activity_commands.py'
)

BOARDS = [
    {"key": "sign", "label": "签到榜", "source": "sign", "limit": 10},
    {"key": "points", "label": "积分榜", "source": "points", "limit": 2},
]
REWARDS = [
    {
        "board": "points",
        "rank_min": 1,
        "rank_max": 1,
        "key": "champion",
        "name": "榜首",
        "reward": "灵石x1000",
    },
    {
        "board": "points",
        "rank_min": 2,
        "rank_max": 3,
        "key": "top3",
        "name": "前三",
        "reward": "灵石x500",
    },
]


def _config(rank=None, *, enabled: bool = True) -> dict:
    extensions: dict = {}
    if rank is not None:
        extensions["rank"] = rank
    return {
        "template_key": "spring",
        "enabled": enabled,
        "name": "春日庆典",
        "start_time": "0",
        "end_time": "无限",
        "extensions": extensions,
    }


class ActivityRankTests(unittest.TestCase):
    def _database(self, *, with_names: bool = False) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        database = Path(tmp.name) / "game.db"
        with DatabaseUnitOfWork(database, immediate=True) as uow:
            apply_activity_state_schema(uow)
            if with_names:
                pass
        return database

    @staticmethod
    def _seed_points(database: Path, rows) -> None:
        with DatabaseUnitOfWork(database, immediate=True) as uow:
            for user_id, points, total in rows:
                uow.execute(
                    "INSERT INTO activity_point_balance"
                    "(activity_key,user_id,points,total_points,update_time) "
                    "VALUES('spring',?,?,?,'')",
                    (user_id, points, total),
                )


    # --- 阶段一：配置与数据 ---------------------------------------------

    def test_rank_config_defaults_to_sign_board_without_rewards(self) -> None:
        rank = activity_rank_config(_config())
        self.assertEqual(rank["boards"], DEFAULT_RANK_BOARDS)
        self.assertEqual(rank["rewards"], [])

    def test_rank_config_normalizes_boards_and_rewards(self) -> None:
        rank = activity_rank_config(
            _config(
                {
                    "boards": [
                        {"source": "points", "limit": 0},
                        {"source": "points"},
                        {"source": "unknown"},
                        "not-a-row",
                        {
                            "key": "collect_key",
                            "source": "collect",
                            "label": "字牌榜",
                            "limit": 500,
                        },
                    ],
                    "rewards": [
                        {"board": "unknown", "rank_min": 1, "reward": "灵石x1"},
                        {"board": "points", "rank_min": 2, "rank_max": 1, "reward": "灵石x2"},
                        {"board": "points", "rank_min": 2, "rank_max": 1, "reward": "灵石x9"},
                        {"board": "points", "rank_min": 5, "reward": ""},
                        {
                            "board": "points",
                            "rank_min": 5,
                            "rank_max": 5,
                            "name": "第五",
                            "reward": "灵石x5",
                        },
                    ],
                }
            )
        )
        self.assertEqual(
            rank["boards"],
            [
                {"key": "points", "label": "积分榜", "source": "points", "limit": 1},
                {
                    "key": "collect_key",
                    "label": "字牌榜",
                    "source": "collect",
                    "limit": 100,
                },
            ],
        )
        self.assertEqual(
            rank["rewards"],
            [
                {
                    "board": "points",
                    "rank_min": 2,
                    "rank_max": 2,
                    "key": "points_2_2",
                    "name": "第2-2名",
                    "reward": "灵石x2",
                },
                {
                    "board": "points",
                    "rank_min": 5,
                    "rank_max": 5,
                    "key": "points_5_5",
                    "name": "第五",
                    "reward": "灵石x5",
                },
            ],
        )

    # --- 阶段二：榜单数据层（纯逻辑） -----------------------------------

    def test_board_resolution_and_tier_matching(self) -> None:
        boards = activity_rank_config(_config({"boards": BOARDS}))["boards"]
        self.assertEqual(board_by_query(boards, "积分榜")["source"], "points")
        self.assertEqual(board_by_query(boards, "points")["key"], "points")
        self.assertEqual(board_by_query(boards, "sign")["key"], "sign")
        self.assertIsNone(board_by_query(boards, "不存在"))
        self.assertIsNone(board_by_query(boards, ""))
        self.assertEqual(board_labels(boards), "签到榜、积分榜")

        tiers = rewards_for_board(REWARDS, {"key": "points", "source": "points"})
        self.assertEqual([tier["key"] for tier in tiers], ["champion", "top3"])
        self.assertEqual(
            rewards_for_board(REWARDS, {"key": "sign", "source": "sign"}), []
        )
        self.assertEqual(tier_for_position(tiers, 1)["key"], "champion")
        self.assertEqual(tier_for_position(tiers, 3)["key"], "top3")
        self.assertIsNone(tier_for_position(tiers, 4))
        self.assertIsNone(tier_for_position(tiers, 0))

        self.assertEqual(value_text("points", 12), "累计积分 12分")
        self.assertEqual(position_text(2, 10), "第 2 名 / 共 10 人")
        self.assertEqual(position_text(0, 10), "尚未上榜")


    # --- 阶段四：结算与领取 ---------------------------------------------


    # --- 阶段三/五：玩家入口、呈现与帮助 --------------------------------


    def test_help_and_command_wiring_document_rank_commands(self) -> None:
        source = ACTIVITY_MODULE.read_text(encoding="utf-8")
        start = source.index('ACTIVITY_HELP = """') + len('ACTIVITY_HELP = """')
        help_text = source[start : source.index('"""', start)]
        self.assertIn("活动排行", help_text)
        self.assertIn("活动排行领取", help_text)
        self.assertIn("领取排行奖励", help_text)

        self.assertIn(
            'on_command("活动排行领取", aliases={"领取排行奖励"}', source
        )
        self.assertIn('"claim_rank_rewards"', source)
        self.assertIn("rank_board_text", source)
        self.assertIn("rank_overview_text", source)


if __name__ == "__main__":
    unittest.main()
