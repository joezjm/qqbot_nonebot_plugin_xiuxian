from __future__ import annotations
import tempfile
import unittest
import importlib
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.trade.presentation.transaction_service import (
    AuctionQueueService,
)
from nonebot_plugin_xiuxian_2.features.auction.queue_application import AuctionQueueApplication
from nonebot_plugin_xiuxian_2.features.auction.migrations import (
    apply_auction_player_queue,
    apply_auction_queue_operations,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from tests.test_db_backend import db_backend
def test_trade_facade_defers_auction_queue_service_construction():
    trade = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.trade.presentation.trade_commands"
    )
    assert trade._auction_queue_application_instance is None
def test_auction_queue_handlers_use_lazy_game_trade_service():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/trade/presentation/trade_commands.py'
    ).read_text(encoding="utf-8")
    assert "_auction_queue_application_instance = None" in source
    assert "def _auction_queue_application(" in source
    assert "get_paths().game_db" in source
    assert "get_paths().trade_db" in source
    assert "_auction_queue_application().enqueue(" in source
    assert "_auction_queue_application().dequeue(" in source
    assert "_auction_queue_application().get_operation(" in source
    assert "_auction_queue_application().get_player_items(" in source
    assert "_auction_queue_application().count_player_items(" in source
    assert "_trade_manager().get_player_auction_items(" not in source
    assert "auction_queue_service.enqueue(" not in source
    assert "auction_queue_service.dequeue(" not in source
class AuctionQueueServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.sqlite3"
        self.trade_database = root / "trade.sqlite3"
        with db_backend.transaction(self.game_database) as conn:
            pass
            conn.execute(
                "INSERT INTO back VALUES (%s, %s, %s, %s, %s, NULL, NULL, %s, %s)",
                ("user", 1001, "测试法器", "装备", 3, 1, 0),
            )
        with DatabaseUnitOfWork(self.game_database) as uow:
            apply_auction_queue_operations(uow)
        with DatabaseUnitOfWork(self.trade_database) as uow:
            apply_auction_player_queue(uow)
        self.application = AuctionQueueApplication(
            self.game_database, self.trade_database, max_goods_num=99
        )
    def tearDown(self) -> None:
        self.temp_dir.cleanup()
    def inventory(self) -> tuple[int, int]:
        with db_backend.connection(self.game_database) as conn:
            row = conn.execute(
                "SELECT goods_num, bind_num FROM back WHERE user_id=%s AND goods_id=%s",
                ("user", 1001),
            ).fetchone()
        return int(row[0]), int(row[1])
    def queue_count(self) -> int:
        with db_backend.connection(self.trade_database) as conn:
            return int(
                conn.execute("SELECT COUNT(*) FROM auction_player_upload").fetchone()[0]
            )
    def operation_count(self) -> int:
        with db_backend.connection(self.game_database) as conn:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=%s",
                ("auction_queue_operations",),
            ).fetchone()
            if exists is None:
                return 0
            return int(
                conn.execute("SELECT COUNT(*) FROM auction_queue_operations").fetchone()[0]
            )
    def enqueue(self, operation_id="enqueue-1"):
        return self.application.enqueue(
            operation_id,
            "user",
            1001,
            "测试法器",
            600000,
            "测试道友",
            max_user_items=3,
        )
if __name__ == "__main__":
    unittest.main()