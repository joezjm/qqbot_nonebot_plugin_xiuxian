from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.features.trade.xianshi_query_repository import (
    XianshiQuerySqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class XianshiQueryRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "SELECT 1"


            )
            uow.executemany(
                "INSERT INTO xianshi_item(id,user_id,goods_id,name,type,price,quantity) VALUES(?,?,?,?,?,?,?)",
                (
                    ("a", "seller-1", 1, "法器", "装备", 20, 2),
                    ("b", "seller-2", 2, "灵草", "药材", 10, 1),
                ),
            )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_reads_legacy_shape_and_filters(self) -> None:
        repository = XianshiQuerySqlRepository(self.database)
        self.assertEqual([row["id"] for row in repository.get_items()], ["a", "b"])
        self.assertEqual(
            repository.get_items(goods_type="装备")[0]["name"],
            "法器",
        )
        self.assertEqual(
            repository.get_items(listing_id="b", name="灵草")[0]["user_id"],
            "seller-2",
        )
        self.assertEqual(repository.get_items(user_id="missing"), [])


    def test_trade_application_owns_default_query_repository(self) -> None:
        application = TradeApplication(self.database, Path(self.temp.name) / "trade.db")
        self.assertEqual(application.xianshi_get_items(name="法器")[0]["id"], "a")
        self.assertEqual(
            application.xianshi_query_repository.__class__.__module__,
            "nonebot_plugin_xiuxian_2.features.trade.xianshi_query_repository",
        )


