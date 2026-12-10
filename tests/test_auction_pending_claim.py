from __future__ import annotations
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.auction.migrations import (
    apply_auction_pending_delivery,
    apply_auction_settlement,
)
from nonebot_plugin_xiuxian_2.features.auction.pending import AuctionPendingApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
class PendingClaimFixture:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.database = root / "game.sqlite3"
        with DatabaseUnitOfWork(self.database) as uow:
            pass
            pass
            apply_auction_settlement(uow)
            apply_auction_pending_delivery(uow)
    def park(
        self,
        *,
        auction_id: str,
        owner_id: str,
        role: str = "winner",
        item_id: int = 1001,
        item_name: str = "玩家法器",
        reason: str = "inventory_full",
    ) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "INSERT INTO auction_pending_items(auction_id,item_id,item_name,item_type,"
                "owner_id,owner_name,role,reason) VALUES(?,?,?,?,?,?,?,?)",
                (auction_id, item_id, item_name, "装备", owner_id, f"名-{owner_id}", role, reason),
            )
    def give(self, user_id: str, item_id: int, quantity: int) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "INSERT INTO back(user_id,goods_id,goods_name,goods_type,goods_num,"
                "create_time,update_time,bind_num) VALUES(?,?,?,?,?,?,?,0) "
                "ON CONFLICT(user_id,goods_id) DO UPDATE SET goods_num=?",
                (user_id, item_id, "玩家法器", "装备", quantity, "t", "t", quantity),
            )
    def copies(self, user_id: str, item_id: int) -> int:
        with DatabaseUnitOfWork(self.database) as uow:
            row = uow.query_one(
                "SELECT goods_num,bind_num FROM back WHERE user_id=? AND goods_id=?",
                (user_id, item_id),
            )
        return int(row["goods_num"]) if row else 0
    def binds(self, user_id: str, item_id: int) -> int:
        with DatabaseUnitOfWork(self.database) as uow:
            row = uow.query_one(
                "SELECT bind_num FROM back WHERE user_id=? AND goods_id=?",
                (user_id, item_id),
            )
        return int(row["bind_num"]) if row else 0
    def unclaimed(self, user_id: str) -> int:
        with DatabaseUnitOfWork(self.database) as uow:
            row = uow.query_one(
                "SELECT COUNT(*) AS n FROM auction_pending_items "
                "WHERE owner_id=? AND claimed_at IS NULL",
                (user_id,),
            )
        return int(row["n"])
    def claim_receipts(self) -> int:
        with DatabaseUnitOfWork(self.database) as uow:
            return int(
                uow.query_one(
                    "SELECT COUNT(*) AS n FROM auction_pending_claim_operations"
                )["n"]
            )
class AuctionPendingClaimTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.fixture = PendingClaimFixture(Path(self.temp_dir.name))
        self.application = AuctionPendingApplication(
            self.fixture.database, max_goods_num=10
        )
    def tearDown(self) -> None:
        self.temp_dir.cleanup()
    def test_list_only_shows_the_players_unclaimed_items(self) -> None:
        self.fixture.park(auction_id="a1", owner_id="buyer", role="winner")
        self.fixture.park(auction_id="a2", owner_id="buyer", role="seller", item_id=2002, item_name="灵草")
        self.fixture.park(auction_id="a3", owner_id="other", role="winner")
        rows = self.application.list_for("buyer")
        self.assertEqual(["a1", "a2"], [row["auction_id"] for row in rows])
        self.assertEqual(["中标", "流拍"], [row["role_label"] for row in rows])
        self.assertEqual([], self.application.list_for("nobody"))
    def test_claim_cannot_touch_another_players_item(self) -> None:
        self.fixture.park(auction_id="a1", owner_id="other")
        result = self.application.claim(
            operation_id="claim-other", user_id="buyer", auction_id="a1"
        )
        self.assertEqual("empty", result.status)
        self.assertEqual(0, self.fixture.copies("buyer", 1001))
        self.assertEqual(1, self.fixture.unclaimed("other"))
    def test_default_capacity_is_not_one(self) -> None:
        application = AuctionPendingApplication(self.fixture.database)
        self.assertGreater(application.max_goods_num, 1)
class AuctionPendingWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        root = Path(__file__).resolve().parents[1]
        cls.command_source = (
            (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/trade/presentation/trade_commands.py'
        ).read_text(encoding="utf-8")
        cls.help_source = (
            (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/trade/presentation/trade_help.py'
        ).read_text(encoding="utf-8")
    def test_my_auction_handler_claims_and_lists_pending_items(self) -> None:
        start = self.command_source.index("async def my_auction_(")
        handler = self.command_source[start : self.command_source.index("@auction_info.handle", start)]
        self.assertIn("_auction_pending_application().claim(", handler)
        self.assertIn("_auction_pending_application().list_for(", handler)
        self.assertIn("我的拍卖 领取", handler)
    def test_help_documents_the_claim_action(self) -> None:
        self.assertIn("我的拍卖 领取 [拍卖ID]", self.help_source)
    def test_pending_application_uses_the_configured_cap(self) -> None:
        start = self.command_source.index("def _auction_pending_application()")
        factory = self.command_source[start : start + 500]
        self.assertIn("AuctionPendingApplication(", factory)
        self.assertIn("max_goods_num=XiuConfig().max_goods_num", factory)
if __name__ == "__main__":
    unittest.main()