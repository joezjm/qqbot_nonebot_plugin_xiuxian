from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import OperationConflictError
from nonebot_plugin_xiuxian_2.features.auction.bid_statistics import AuctionBidStatisticsRepository
from nonebot_plugin_xiuxian_2.features.auction.migrations import apply_auction_bid_statistics
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


class AuctionBidStatisticsTests(unittest.TestCase):
    def test_statistics_migration_is_player_database_only(self):
        migrations = build_migrations()
        game = {item.version for item in migrations_for_database(migrations, "game_db")}
        player = {item.version for item in migrations_for_database(migrations, "player_db")}
        self.assertNotIn("auction.006", game)
        self.assertIn("auction.006", player)


if __name__ == "__main__":
    unittest.main()
