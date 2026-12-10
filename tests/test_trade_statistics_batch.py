from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.player_data_manager import (
    DocumentWriteRejected,
    PlayerDataManager,
)


class TradeStatisticsBatchTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = Path(self.directory.name) / "player.db"
        self.manager = self.make_manager()

    def make_manager(self):
        manager = object.__new__(PlayerDataManager)
        manager.database_path = self.database
        manager.conn = db_backend.connect(self.database, check_same_thread=False)
        manager._conn_lock = threading.RLock()
        manager._ensured_tables = set()
        manager._ensured_fields = set()
        manager._field_list_cache = {}
        manager._field_list_cache_charged_bytes = 0
        self.addCleanup(manager.conn.close)
        return manager


class TradeStatisticsAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import nonebot
        nonebot.init()
        from nonebot_plugin_xiuxian_2.features.info import statistics_service as utils
        from nonebot_plugin_xiuxian_2.features.trade import trade_utils
        cls.utils, cls.trade_utils = utils, trade_utils

    def test_one_event_resolves_impersonation_and_updates_once(self):
        manager = Mock()
        with (patch.object(self.utils, "_player_data_manager", return_value=manager),
              patch.object(self.utils, "get_impersonating_target", return_value="target") as target):
            self.utils.update_statistics_values("actor", {"count": 1, "amount": 20})
        target.assert_called_once_with("actor")
        manager.increment_statistics.assert_called_once_with("target", {"count": 1, "amount": 20})

    def test_event_keeps_system_user_log_and_zero_counter_behavior(self):
        with (patch.object(self.trade_utils, "log_message") as log,
              patch.object(self.trade_utils, "update_statistics_values") as increment):
            self.trade_utils.record_trade_event("0", "title", "detail", {"count": 1})
            log.assert_not_called()
            increment.assert_not_called()
            self.trade_utils.record_trade_event("buyer", "title", "detail", {})
            log.assert_called_once_with("buyer", "[title] detail")
            increment.assert_not_called()
            self.trade_utils.record_trade_event("buyer", "title", "detail", {"count": 1, "zero": 0})
            increment.assert_called_once_with("buyer", {"count": 1, "zero": 0})

    def test_zero_event_skips_impersonation_and_manager_lookup(self):
        with (patch.object(self.utils, "_player_data_manager") as manager,
              patch.object(self.utils, "get_impersonating_target") as target):
            self.utils.update_statistics_values("actor", {"count": 0})
        manager.assert_not_called()
        target.assert_not_called()


if __name__ == "__main__":
    unittest.main()
