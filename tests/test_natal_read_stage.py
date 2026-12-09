from __future__ import annotations

from tests import mysql_client
import tempfile
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch


def _modules():
    import nonebot

    try:
        nonebot.get_driver()
    except ValueError:
        nonebot.init(command_start={"", "/"}, log_level="ERROR")
    from nonebot_plugin_xiuxian_2.features.natal_treasure import natal_data
    from nonebot_plugin_xiuxian_2.infrastructure.database import player_data_manager

    return natal_data, player_data_manager


class NatalReadStageTests(unittest.TestCase):
    def setUp(self):
        self.natal, module = _modules()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        manager = object.__new__(module.PlayerDataManager)
        manager.database_path = Path(temporary.name) / "player.db"
        manager.conn = module.db_backend.connect(manager.database_path)
        self.addCleanup(manager.conn.close)
        manager._conn_lock = threading.RLock()
        manager._ensured_tables = set()
        manager._ensured_fields = set()
        manager._field_list_cache = {}
        manager._field_list_cache_charged_bytes = 0
        self.manager = manager
        binding = patch.object(self.natal, "_player_data_manager", return_value=manager)
        binding.start()
        self.addCleanup(binding.stop)

    def _seed(self, user_id="u", *, form=1):
        treasure = self.natal.NatalTreasure(user_id)
        treasure._ensure_record()
        self.manager.update_or_write_data(user_id, treasure.table, "form", form, data_type="INTEGER")
        return treasure

    @contextmanager
    def _reads(self):
        statements = []

        def trace(statement):
            normalized = " ".join(statement.upper().split())
            if normalized.startswith("SELECT ") and (
                'FROM "NATAL_TREASURE"' in normalized
                or "FROM NATAL_TREASURE" in normalized
            ):
                statements.append(statement)

        self.manager.conn._raw.set_trace_callback(trace)
        try:
            yield statements
        finally:
            self.manager.conn._raw.set_trace_callback(None)


if __name__ == "__main__":
    unittest.main()
