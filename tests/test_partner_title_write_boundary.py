import json
from tests import mysql_client
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.title.application import TitleApplication
from nonebot_plugin_xiuxian_2.features.title.migrations import apply_title_schema
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger


def _ready_title_database(database: Path) -> None:
    with DatabaseUnitOfWork(database, immediate=True) as uow:
        OperationLedger().ensure_schema(uow)
        apply_title_schema(uow)


def test_partner_title_writer_no_longer_uses_player_data_manager() -> None:
    source = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/buff/presentation/partner.py'
    text = source.read_text(encoding="utf-8")
    assert "_mentor_title_application().grant(" in text
    assert "_player_data_manager().update_or_write_data(" not in text
