from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tests import mysql_client
import tempfile
from threading import Barrier
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
from urllib.parse import unquote

import nonebot

nonebot.init()

from nonebot.exception import FinishedException
from nonebot_plugin_xiuxian_2.core.errors import OperationConflictError
from nonebot_plugin_xiuxian_2.features.activity.redemption import ActivityRedemptionRejected
from nonebot_plugin_xiuxian_2.core.numeric import as_int_like
from nonebot_plugin_xiuxian_2.features.activity.application import ActivityApplication
from nonebot_plugin_xiuxian_2.features.activity.collect_synthesis import synthesis_cost
from nonebot_plugin_xiuxian_2.features.activity.collect_synthesis_repository import ActivityCollectSynthesisSqlRepository
from nonebot_plugin_xiuxian_2.features.activity.migrations import apply_activity_state_schema, apply_collect_synthesis
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.activity.presentation import activity_commands as commands
from nonebot_plugin_xiuxian_2.features.activity.presentation import activity_config
from nonebot_plugin_xiuxian_2.features.activity import service
from tests import test_activity_view_delivery_contracts as _delivery


def config():
    return {
        "enabled": True, "template_key": "spring", "name": "庆典", "start_time": "0", "end_time": "无限",
        "daily_tasks": [], "weekly_tasks": [],
        "extensions": {"activity_pass": {"enabled": False}, "rank": {"boards": []}},
        "gameplay_activities": [{
            "key": "collect", "name": "庆典集字", "type": "collect_words", "enabled": True,
            "start_time": "0", "end_time": "无限", "drop_events": [],
            "synthesis": {"enabled": True, "cost": 5},
            "letters": [{"char": "福"}, {"char": "运"}, {"char": "仙"}],
            "phrases": [{"name": "福运", "phrase": "福运", "limit": 1, "reward": "灵石x50"}],
        }],
    }


class CollectSynthesisTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.database = Path(temp.name) / "game.db"
        self.cfg = config()
        with DatabaseUnitOfWork(self.database, immediate=True) as uow:
            apply_activity_state_schema(uow)
            apply_collect_synthesis(uow)
            OperationLedger().ensure_schema(uow)
            uow.execute("INSERT INTO user_xiuxian VALUES('u','道友',10,?,?)", (10**30, 10**40))
            uow.execute("INSERT INTO activity_collect_inventory(activity_key,user_id,word_char,count) VALUES('collect','u','福',6)")
        self.application = ActivityApplication(self.database)
        self.application.read_model.config_loader = lambda: self.cfg
        self.application.read_model.clock = SimpleNamespace(now=lambda: datetime(2026, 11, 12, 12))
        loader = patch.object(activity_config, "load_config", side_effect=lambda: self.cfg)
        loader.start()
        self.addCleanup(loader.stop)

    def run_action(self, op="op", query="福 运", uid="u", application=None):
        return (application or self.application).execute(
            operation_id=op, user_id=uid, payload={"action": "synthesize_collect_token", "query": query},
        )

    def snapshot(self, *, business=False):
        with mysql_client.connect(self.database) as conn:
            names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
            return {name: conn.execute(f'SELECT * FROM "{name}" ORDER BY rowid').fetchall()
                    for name in names if not business or name not in {"operation_ledger", "operation_audit", "sqlite_sequence"}}

    def balances(self):
        with mysql_client.connect(self.database) as conn:
            return {char: as_int_like(count) for char, count in conn.execute("SELECT word_char,count FROM activity_collect_inventory WHERE activity_key='collect' AND user_id='u'")}

    def assert_rejected(self, outcome, reason):
        self.assertFalse(outcome.ok)
        self.assertEqual(reason, outcome.data["reason"])
        self.assertEqual("actor", outcome.data["subject"])
        self.assertTrue(outcome.message)


if __name__ == "__main__":
    unittest.main()
