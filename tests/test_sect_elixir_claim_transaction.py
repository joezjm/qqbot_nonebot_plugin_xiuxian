from tests import mysql_client

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import SectElixirClaimService
from nonebot_plugin_xiuxian_2.compatibility.legacy_sect_elixir_claim import (
    SectElixirClaimService as CompatibilitySectElixirClaimService,
)


def test_transaction_service_import_remains_a_compatibility_shim():
    assert SectElixirClaimService is CompatibilitySectElixirClaimService


def make_database(path):
    with mysql_client.connect(path) as conn:
        conn.executescript(
            "SELECT 1"


        )


def test_elixir_handler_has_no_legacy_split_writes():
    source = open('nonebot_plugin_xiuxian_2/features/sect/presentation/sect_commands.py', encoding="utf-8").read()
    handler = source[source.index("async def sect_elixir_get_"):source.index("@sect_buff_info.handle")]
    assert "sect_application.claim_elixir(" in handler
    assert "sect_elixir_claim_service.claim(" not in handler
    assert "sql_message.send_back(" not in handler
    assert "sql_message.update_user_sect_elixir_get_num(" not in handler
