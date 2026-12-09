from tests import mysql_client

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import SectShopPurchaseService
from nonebot_plugin_xiuxian_2.compatibility.legacy_sect_shop_purchase import (
    SectShopPurchaseService as CompatibilitySectShopPurchaseService,
)


def test_transaction_service_import_remains_a_compatibility_shim():
    assert SectShopPurchaseService is CompatibilitySectShopPurchaseService


def make_database(path):
    with mysql_client.connect(path) as conn:
        conn.executescript(
            "SELECT 1"


        )


def test_shop_handler_has_no_legacy_split_writes():
    source = open('nonebot_plugin_xiuxian_2/features/sect/presentation/sect_commands.py', encoding="utf-8").read()
    handler = source[source.index("async def _(bot: Bot", source.index("@sect_buy.handle")):]
    assert "sect_application.purchase(" in handler
    assert "sect_shop_purchase_service.purchase(" not in handler
    assert "sql_message.update_sect_materials(" not in handler[:handler.index("await sect_buy.finish()", handler.index("成功兑换"))]
    assert "sql_message.deduct_sect_contribution(" not in handler
    assert "update_sect_weekly_purchase(" not in handler
