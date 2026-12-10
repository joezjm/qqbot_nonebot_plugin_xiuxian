"""Focused tests for the Xianshi market quotes and watch-list slice.

The fixture builds the real trade migrations (``trade.001``/``trade.013``/
``trade.014``) and inserts rows with the real column sets, so the aggregations
are exercised against the schema production actually has.
"""

from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.trade.manifest import FEATURE as TRADE_FEATURE
from nonebot_plugin_xiuxian_2.features.trade.migrations import (
    apply_trade,
    apply_trade_xianshi_purchase,
    apply_trade_xianshi_watch,
)
from nonebot_plugin_xiuxian_2.features.trade.xianshi_market_application import (
    XianshiMarketApplication,
)
from nonebot_plugin_xiuxian_2.features.trade.xianshi_market_repository import (
    XianshiMarketQuote,
    XianshiMarketSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.trade.xianshi_market_schemas import (
    WATCH_LIMIT,
    is_valid_goods_name,
    normalize_goods_name,
)
from nonebot_plugin_xiuxian_2.features.trade.xianshi_market_view import (
    render_market_quote,
    render_watch_result,
    render_watchlist,
)
from nonebot_plugin_xiuxian_2.features.trade.xianshi_watch_repository import (
    XianshiWatchResult,
    XianshiWatchSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

ROOT = Path(__file__).resolve().parents[1]
TRADE_SOURCE = (
    (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/trade/presentation/trade_commands.py'
).read_text(encoding="utf-8")


class _FixedClock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment


NOW = datetime(2026, 11, 2, 12, 0, 0)
CLOCK = _FixedClock(NOW)


def _money(value: int) -> str:
    return f"{int(value):,}"


class _MarketFixture:
    """Real trade schema plus helpers for trade/listing rows."""

    def __init__(self, root: Path, *, with_market_tables: bool = True) -> None:
        self.database = root / "game.sqlite3"
        with DatabaseUnitOfWork(self.database) as uow:
            apply_trade(uow)
            if with_market_tables:
                apply_trade_xianshi_purchase(uow)
            apply_trade_xianshi_watch(uow)

    def add_trade(
        self,
        *,
        operation_id: str,
        name: str,
        quantity: int,
        total_cost: int,
        created_at: str,
        buyer: str = "u1",
        seller: str = "u2",
    ) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "INSERT INTO xianshi_operations(operation_id,listing_id,buyer_id,"
                "seller_id,goods_id,name,goods_type,quantity,total_cost,created_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    operation_id,
                    f"l-{operation_id}",
                    buyer,
                    seller,
                    1001,
                    name,
                    "丹药",
                    quantity,
                    total_cost,
                    created_at,
                ),
            )

    def add_listing(
        self,
        *,
        listing_id: str,
        name: str,
        price: int,
        quantity: int,
        seller: str = "u1",
    ) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "INSERT INTO xianshi_item(id,user_id,goods_id,name,type,price,quantity)"
                " VALUES(?,?,?,?,?,?,?)",
                (listing_id, seller, 1001, name, "丹药", price, quantity),
            )

    def watch_count(self) -> int:
        with DatabaseUnitOfWork(self.database) as uow:
            return int(
                uow.query_one("SELECT COUNT(*) AS total FROM xianshi_watchlist")["total"]
            )

    def receipt_count(self) -> int:
        with DatabaseUnitOfWork(self.database) as uow:
            return int(
                uow.query_one(
                    "SELECT COUNT(*) AS total FROM xianshi_watch_operations"
                )["total"]
            )

    def tables(self) -> set[str]:
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            rows = uow.query_all("SELECT name FROM sqlite_master WHERE type='table'")
        return {str(row["name"]) for row in rows}


class XianshiWatchRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.fixture = _MarketFixture(self.root)
        self.repository = XianshiWatchSqlRepository(self.fixture.database, clock=CLOCK)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    # ---------------------------------------------------------------- schema
    def test_migration_creates_tables_and_records_version(self) -> None:
        self.assertIn("xianshi_watchlist", self.fixture.tables())
        self.assertIn("xianshi_watch_operations", self.fixture.tables())
        with DatabaseUnitOfWork(self.fixture.database, read_only=True) as uow:
            versions = {
                str(row["version"])
                for row in uow.query_all(
                    "SELECT version FROM trade_feature_migrations"
                )
            }
        self.assertIn("trade.014", versions)

    def test_reapplying_the_migration_is_idempotent(self) -> None:
        with DatabaseUnitOfWork(self.fixture.database) as uow:
            apply_trade_xianshi_watch(uow)
            apply_trade_xianshi_watch(uow)
        with DatabaseUnitOfWork(self.fixture.database, read_only=True) as uow:
            count = uow.query_one(
                "SELECT COUNT(*) AS total FROM trade_feature_migrations "
                "WHERE version='trade.014'"
            )["total"]
        self.assertEqual(1, int(count))


    # ----------------------------------------------------------------- writes


class XianshiMarketRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.fixture = _MarketFixture(self.root)
        self.repository = XianshiMarketSqlRepository(self.fixture.database, clock=CLOCK)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_quote_aggregates_trades_with_weighted_average(self) -> None:
        self.fixture.add_trade(
            operation_id="t1", name="破境丹", quantity=2, total_cost=3000,
            created_at="2026-10-28 10:00:00",
        )
        self.fixture.add_trade(
            operation_id="t2", name="破境丹", quantity=3, total_cost=4500,
            created_at="2026-10-30 11:00:00",
        )
        self.fixture.add_trade(
            operation_id="t3", name="破境丹", quantity=1, total_cost=2000,
            created_at="2026-11-01 09:30:00",
        )

        quote = self.repository.snapshot(["破境丹"])["破境丹"]

        self.assertEqual(3, quote.trade_count)
        self.assertEqual(6, quote.traded_quantity)
        self.assertEqual(1500, quote.min_unit_price)
        self.assertEqual(2000, quote.max_unit_price)
        self.assertEqual(1583, quote.avg_unit_price)  # 9500 / 6, half-up
        self.assertEqual("2026-11-01 09:30:00", quote.last_traded_at)
        self.assertEqual(2000, quote.last_unit_price)

    def test_quote_applies_a_lower_bound_only(self) -> None:
        self.fixture.add_trade(
            operation_id="old", name="破境丹", quantity=1, total_cost=999,
            created_at="2026-10-20 08:00:00",
        )
        self.fixture.add_trade(
            operation_id="edge", name="破境丹", quantity=1, total_cost=1000,
            created_at="2026-10-26 12:00:00",
        )
        # A local-time writer can store a stamp ahead of the UTC clock; an upper
        # bound would wrongly drop it.
        self.fixture.add_trade(
            operation_id="future", name="破境丹", quantity=1, total_cost=1100,
            created_at="2026-11-02 20:00:00",
        )

        quote = self.repository.snapshot(["破境丹"])["破境丹"]

        self.assertEqual(2, quote.trade_count)
        self.assertEqual(1050, quote.avg_unit_price)


    def test_quote_aggregates_listings_across_sellers(self) -> None:
        self.fixture.add_listing(
            listing_id="l1", name="破境丹", price=1200, quantity=2, seller="u1"
        )
        self.fixture.add_listing(
            listing_id="l2", name="破境丹", price=1500, quantity=3, seller="u2"
        )
        self.fixture.add_listing(
            listing_id="l3", name="破境丹", price=1800, quantity=1, seller="0"
        )
        self.fixture.add_listing(
            listing_id="l4", name="破境丹", price=0, quantity=9, seller="u3"
        )
        self.fixture.add_listing(
            listing_id="l5", name="破境丹", price=900, quantity=0, seller="u4"
        )

        quote = self.repository.snapshot(["破境丹"])["破境丹"]

        self.assertEqual(3, quote.listing_count)
        self.assertEqual(3, quote.seller_count)
        self.assertEqual(6, quote.listing_quantity)
        self.assertEqual(1200, quote.min_listing_price)

    def test_quote_matches_names_case_insensitively(self) -> None:
        self.fixture.add_trade(
            operation_id="t1", name="Sword", quantity=1, total_cost=500,
            created_at="2026-10-30 10:00:00",
        )

        quote = self.repository.snapshot(["sWORD"])["sword"]

        self.assertEqual(1, quote.trade_count)
        self.assertEqual("sWORD", quote.name)

    def test_unknown_name_returns_zeros_but_stays_available(self) -> None:
        quote = self.repository.snapshot(["没人卖的"])["没人卖的"]

        self.assertTrue(quote.available)
        self.assertEqual(0, quote.trade_count)
        self.assertEqual(0, quote.listing_count)


    def test_snapshot_handles_empty_requests(self) -> None:
        self.assertEqual({}, self.repository.snapshot([]))
        self.assertEqual({}, self.repository.snapshot(["   "]))

    def test_snapshot_returns_one_entry_per_name(self) -> None:
        quotes = self.repository.snapshot(["甲", "乙", "甲"])

        self.assertEqual({"甲", "乙"}, set(quotes))


class XianshiMarketApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.fixture = _MarketFixture(self.root)
        self.application = XianshiMarketApplication(
            self.fixture.database, clock=CLOCK
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()


    def test_quote_for_a_missing_watch_is_still_usable(self) -> None:
        quote = self.application.quote("破境丹")

        self.assertTrue(quote.available)
        self.assertEqual(0, quote.trade_count)


class XianshiMarketViewTests(unittest.TestCase):
    def test_render_quote_full(self) -> None:
        quote = XianshiMarketQuote(
            "破境丹",
            trade_count=12,
            traded_quantity=30,
            min_unit_price=1000,
            max_unit_price=2500,
            avg_unit_price=1600,
            last_traded_at="2026-11-01 20:15:00",
            last_unit_price=1500,
            listing_count=3,
            listing_quantity=8,
            seller_count=2,
            min_listing_price=1200,
        )

        text = render_market_quote("破境丹", quote, watched=True, number=_money)

        self.assertIn("【仙肆行情】破境丹", text)
        self.assertIn("近7天成交：12 笔 / 30 件", text)
        self.assertIn("成交单价：最低 1,000灵石｜最高 2,500灵石｜加权均价 1,600灵石", text)
        self.assertIn("最近成交：11-01 20:15（单价 1,500灵石）", text)
        self.assertIn("当前在售：3 个摊位 / 8 件", text)
        self.assertIn("最低在售单价：1,200灵石", text)
        self.assertIn("已关注：发送【仙肆关注 取消 破境丹】可取消", text)

    def test_render_quote_empty_states(self) -> None:
        text = render_market_quote(
            "破境丹", XianshiMarketQuote("破境丹"), watched=False, number=_money
        )

        self.assertIn("近7天没有成交记录。", text)
        self.assertIn("当前没有在售。", text)
        self.assertIn("未关注：发送【仙肆关注 破境丹】加入关注", text)

    def test_render_quote_unavailable_sources(self) -> None:
        text = render_market_quote(
            "破境丹",
            XianshiMarketQuote("破境丹", trades_ready=False, listings_ready=False),
            watched=False,
            number=_money,
        )

        self.assertIn("行情数据暂不可用", text)

        partial = render_market_quote(
            "破境丹",
            XianshiMarketQuote("破境丹", trades_ready=True, listings_ready=False),
            watched=False,
            number=_money,
        )
        self.assertIn("近7天没有成交记录。", partial)
        self.assertIn("在售数据暂不可用。", partial)

    def test_render_watchlist_rows_and_footer(self) -> None:
        overview = _overview_for_test()

        text = render_watchlist(overview, number=_money)

        self.assertIn("【我的仙肆关注】2/10", text)
        self.assertIn("1. 破境丹｜近7天 12 笔，均价 1,600灵石｜在售 3 摊 8 件，最低 1,200灵石", text)
        self.assertIn("2. 玄铁｜近7天无成交｜当前无在售", text)
        self.assertIn("提示：仙肆关注 物品名 添加", text)

    def test_render_watchlist_empty(self) -> None:
        from nonebot_plugin_xiuxian_2.features.trade.xianshi_market_application import (
            XianshiWatchOverview,
        )

        text = render_watchlist(XianshiWatchOverview(names=()))

        self.assertIn("你还没有关注任何仙肆物品。", text)
        self.assertIn(f"最多 {WATCH_LIMIT} 个", text)

    def test_render_watch_result_covers_every_status(self) -> None:
        expectations = {
            "added": "已关注",
            "duplicate": "已在关注列表中",
            "removed": "已取消关注",
            "absent": "不在关注列表中",
            "limit_reached": "关注列表已满",
            "invalid_name": "物品名无效",
            "invalid_user": "缺少玩家身份",
            "operation_conflict": "该操作号已用于其他关注操作",
            "schema_missing": "trade.014",
        }
        for status, needle in expectations.items():
            with self.subTest(status=status):
                text = render_watch_result(
                    XianshiWatchResult(status, "破境丹", "u1", 2)
                )
                self.assertIn(needle, text)

    def test_name_helpers(self) -> None:
        self.assertEqual("破境 丹", normalize_goods_name("  破境　丹  "))
        self.assertEqual("破 境", normalize_goods_name("破\t境"))
        self.assertTrue(is_valid_goods_name("破境丹"))
        self.assertTrue(is_valid_goods_name("x" * 24))
        self.assertFalse(is_valid_goods_name("x" * 25))
        self.assertFalse(is_valid_goods_name(""))
        self.assertFalse(is_valid_goods_name("破\x00境"))


def _overview_for_test():
    from nonebot_plugin_xiuxian_2.features.trade.xianshi_market_application import (
        XianshiWatchOverview,
    )

    quotes = {
        "破境丹": XianshiMarketQuote(
            "破境丹",
            trade_count=12,
            traded_quantity=30,
            min_unit_price=1000,
            max_unit_price=2500,
            avg_unit_price=1600,
            last_traded_at="2026-11-01 20:15:00",
            last_unit_price=1500,
            listing_count=3,
            listing_quantity=8,
            seller_count=2,
            min_listing_price=1200,
        ),
        "玄铁": XianshiMarketQuote("玄铁"),
    }
    return XianshiWatchOverview(names=("破境丹", "玄铁"), quotes=quotes)


class XianshiMarketWiringTests(unittest.TestCase):
    def test_commands_and_aliases_are_registered(self) -> None:
        self.assertIn('on_command("仙肆关注", aliases={"关注仙肆物品"}', TRADE_SOURCE)
        self.assertIn('on_command("仙肆行情", aliases={"仙肆价格"}', TRADE_SOURCE)

    def test_manifest_declares_both_commands(self) -> None:
        names = {command.name for command in TRADE_FEATURE.commands}
        self.assertIn("仙肆关注", names)
        self.assertIn("仙肆行情", names)

    def test_handlers_use_session_identity_and_application(self) -> None:
        self.assertIn("xianshi_market_application.watch(", TRADE_SOURCE)
        self.assertIn("xianshi_market_application.unwatch(", TRADE_SOURCE)
        self.assertIn("xianshi_market_application.quote(", TRADE_SOURCE)
        self.assertIn("xianshi_market_application.overview(", TRADE_SOURCE)
        self.assertIn("user_id = str(user_info['user_id'])", TRADE_SOURCE)
        self.assertIn('"xianshi-watch:{action}:{event_id}:{user_id}:{name}"', TRADE_SOURCE)

    def test_watch_command_supports_cancel_prefix(self) -> None:
        self.assertIn('for prefix in ("取消", "取关")', TRADE_SOURCE)
        self.assertIn('action = "remove"', TRADE_SOURCE)


if __name__ == "__main__":
    unittest.main()
