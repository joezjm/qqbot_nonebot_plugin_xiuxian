from tests import mysql_client
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dufang.bet_repository import DufangBetSqlRepository
from nonebot_plugin_xiuxian_2.features.dufang.migrations import (
    apply_dufang_bet_payout,
    apply_dufang_player_receipts,
    apply_dufang_resolution,
    apply_dufang_share_player,
)
from nonebot_plugin_xiuxian_2.features.dufang.payout_repository import DufangPayoutSqlRepository
from nonebot_plugin_xiuxian_2.features.dufang.player_stats_repository import DufangPlayerStatsSqlRepository


WIN_PLAN = {"payout_outcome": "win", "gain": 50, "requested_loss": 0}


class DufangPayoutRepositoryTests(unittest.TestCase):
    pass