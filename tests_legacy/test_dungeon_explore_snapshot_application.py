from __future__ import annotations

from tests import mysql_client
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.features.dungeon.explore_snapshot import (
    DungeonExploreSnapshotApplication,
    DungeonExploreSnapshotError,
)


def _database(path: Path) -> None:
    with mysql_client.connect(path) as connection:
        connection.execute("SELECT 1")
        connection.execute(
            "SELECT 1"
        )
        connection.executemany(
            "INSERT INTO user_cd VALUES (?,?)", [("u", 1), ("u", 3), ("v", 2)]
        )
        connection.executemany(
            "INSERT INTO back VALUES (?,?,?,?)",
            [("u", 9, 3, 2), ("u", 10, 1, 1), ("v", 9, 4, 4)],
        )


def test_empty_member_ids_do_not_open_or_create_database(tmp_path: Path):
    database = tmp_path / "missing" / "game.db"
    application = DungeonExploreSnapshotApplication(
        database,
        profile_reader=lambda _user_id: (_ for _ in ()).throw(
            AssertionError("empty input must not read profiles")
        ),
    )

    assert application.read([]) == {"profiles": {}, "cd_types": {}, "inventory": {}}
    assert not database.exists()
    assert not database.parent.exists()


@pytest.mark.parametrize("table_sql", [
    "SELECT 1",
    "SELECT 1",
])
def test_missing_required_table_fails_closed_without_creating_wal(
    tmp_path: Path, table_sql: str
):
    database = tmp_path / "partial.db"
    with mysql_client.connect(database) as connection:
        connection.execute(table_sql)
    before = set(path.name for path in tmp_path.iterdir())
    application = DungeonExploreSnapshotApplication(
        database, profile_reader=lambda _user_id: {"user_id": "u"}
    )

    with pytest.raises(DungeonExploreSnapshotError):
        application.read(["u"])

    assert set(path.name for path in tmp_path.iterdir()) == before
    assert not (tmp_path / "partial.db-wal").exists()


