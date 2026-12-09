from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.transaction_service import (
    PlayerRenameService,
)
from tests.test_db_backend import db_backend


def test_base_facade_does_not_construct_legacy_player_rename_service():
    base = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.base.presentation.base_commands"
    )
    assert not hasattr(base, "_player_rename_service_instance")


def test_player_rename_replay_reads_use_feature_application():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("async def remaname_"):source.index("@run_xiuxian.handle")]
    assert "base_application.get_rename_result(" in handler
    assert "base_application.rename(" in handler
    assert "_player_rename_service" not in source
    assert "player_rename_service.rename_user(" not in source


def test_player_rename_handlers_use_feature_application():
    source = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py'
    text = source.read_text(encoding="utf-8")
    assert "base_application.rename(" in text


def test_player_rename_compatibility_implementation_is_isolated():
    root = Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2"
    transaction_source = ((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/base/transaction_service.py').read_text(encoding="utf-8")
    compatibility_source = (root / "compatibility/legacy_base_player_rename.py").read_text(encoding="utf-8")
    assert "class PlayerRenameService" not in transaction_source
    assert "class PlayerRenameService" in compatibility_source


class PlayerRenameServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "player-rename.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s)",
                ("user", "旧道号", "混沌灵根", 1000),
            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s)",
                ("other", "已有道号", "火灵根", 1000),
            )
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s)", ("user", 20011, 2, 1))
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s)", ("user", 20025, 1, 1))
        self.service = PlayerRenameService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def player(self):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(
                "SELECT user_name, root, stone FROM user_xiuxian WHERE user_id=%s",
                ("user",),
            ).fetchone()
        return str(row[0]), str(row[1]), int(row[2])

    def inventory(self, goods_id: int):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(
                "SELECT goods_num, bind_num FROM back WHERE user_id=%s AND goods_id=%s",
                ("user", goods_id),
            ).fetchone()
        return None if row is None else tuple(map(int, row))

    def operation_count(self) -> int:
        with db_backend.connection(self.database) as conn:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=%s",
                ("player_rename_operations",),
            ).fetchone()
            if not exists:
                return 0
            return int(conn.execute("SELECT COUNT(*) FROM player_rename_operations").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
