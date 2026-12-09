from __future__ import annotations

import json
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.admin.blackhouse_repository import AdminBlackhouseSqlRepository
from nonebot_plugin_xiuxian_2.features.admin.migrations import apply_admin_blackhouse


def _players(database: Path, *, migrated: bool = False) -> None:
    with DatabaseUnitOfWork(database) as uow:
        uow.execute("INSERT INTO user_xiuxian VALUES('u','Player',0)")
        if migrated:
            apply_admin_blackhouse(uow)


def _migrate(database: Path) -> None:
    with DatabaseUnitOfWork(database, immediate=True) as uow:
        apply_admin_blackhouse(uow)


@pytest.mark.parametrize("changes", [
    {"operation_id": None}, {"operator_id": " "}, {"user_id": False},
    {"banned": "false"}, {"expected_banned": "true"}, {"name": {}}, {"reason": []},
])
def test_invalid_inputs_do_not_create_database(tmp_path: Path, changes: dict) -> None:
    database = tmp_path / "absent" / "game.db"
    arguments = {
        "operation_id": "op", "operator_id": "admin", "user_id": "u",
        "expected_banned": False, "banned": True,
    }
    arguments.update(changes)

    with pytest.raises(ValueError):
        AdminBlackhouseSqlRepository(database).set_banned(**arguments)

    assert not database.parent.exists()
