from __future__ import annotations

from tests import mysql_client
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.admin_asset.legacy_realm_adaptation_repository import AdminLegacyRealmAdaptationSqlRepository
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import apply_admin_realm_changes


@pytest.fixture
def realm_adaptation_db(tmp_path: Path) -> Path:
    database = tmp_path / "game.sqlite3"
    with DatabaseUnitOfWork(database, immediate=True) as uow:
        uow.execute("INSERT INTO user_xiuxian VALUES('legacy','搬血境初期')")
        uow.execute("INSERT INTO user_xiuxian VALUES('current','感气境')")
        uow.execute("INSERT INTO user_xiuxian VALUES('duplicate','洞天境中期')")
        uow.execute("INSERT INTO user_xiuxian VALUES('duplicate','other')")
        apply_admin_realm_changes(uow)
    return database


def _mapping() -> dict[str, str]:
    return {"搬血境": "感气境", "洞天境": "练气境"}


