from __future__ import annotations
import json
import ast
import multiprocessing
import os
from tests import mysql_client
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from threading import RLock
from unittest.mock import Mock, patch
from nonebot_plugin_xiuxian_2.compatibility.base_breakthrough_effects import LegacyDirectBreakthroughEffects, _power_for, _cap_for
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OutboxStore
from nonebot_plugin_xiuxian_2.features.game_events.migrations import apply_game_event_statistics_player
from nonebot_plugin_xiuxian_2.features.base.application import BaseApplication
from nonebot_plugin_xiuxian_2.features.base.breakthrough_repository import BaseDirectBreakthroughSqlRepository
from nonebot_plugin_xiuxian_2.features.base.migrations import (
    apply_base_direct_breakthrough_operations, apply_base_direct_breakthrough_plans,
    apply_base_direct_breakthrough_player,
)
class DirectBreakthroughRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.game, self.player = self.root / "game.db", self.root / "player.db"
        with DatabaseUnitOfWork(self.game, immediate=True) as uow:
            pass
            uow.executemany(
                "INSERT INTO user_xiuxian VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                [(user, "before", 10000, 5000, 10000, 1000, 10000, 5, None, "root", user) for user in ("a", "m")],
            )
            apply_base_direct_breakthrough_operations(uow)
            OutboxStore().ensure_schema(uow)
            apply_base_direct_breakthrough_plans(uow)
            uow.execute(
                "CREATE INDEX IF NOT EXISTS direct_breakthrough_pending_outbox "
                "ON domain_outbox(attempts,created_at,event_id) "
                "WHERE event_type='base.direct_breakthrough.effects' AND status='pending'"
            )
        with DatabaseUnitOfWork(self.player, immediate=True) as uow:
            apply_base_direct_breakthrough_player(uow)
            apply_game_event_statistics_player(uow)
            uow.executemany(
                "INSERT INTO mentor(user_id,mentor_id,apprentice_ids,bind_time,breakthrough_reward_count,mentor_history) VALUES(?,?,?,?,?,?)",
                [("a", "m", "[]", "binding", 26, "[]"), ("m", None, '["a"]', "", 0, "[]")],
            )
            uow.executemany(
                "INSERT INTO partner(user_id,partner_id,bind_time,affection) VALUES(?,?,?,?)",
                [("a", "m", "pair", 1000), ("m", "a", "pair", 1000)],
            )
        self.effects = LegacyDirectBreakthroughEffects(
            self.game, self.player, players_dir=self.root / "players", power_for=lambda row, exp: exp * 2,
            cap_for=lambda row: 20000, refresh_titles=Mock(),
        )
        self.app = BaseApplication(self.game, self.player, direct_breakthrough_effects=self.effects)
        self.repo = self.app._direct_breakthrough_repository
        self.expected = self.row(self.game, "user_xiuxian", "user_id='a'")
        self.factory = Mock(side_effect=self.plan)
        self.relation_plans = []
    def row(self, database, table, where="1=1"):
        with DatabaseUnitOfWork(database, read_only=True) as uow:
            return uow.query_one(f"SELECT * FROM {table} WHERE {where}")
    def relation(self, kind="mentor"):
        return {
            "kind": kind, "source_id": "a", "target_id": "m", "bind_time": "binding" if kind == "mentor" else "pair",
            "target_bind_time": "pair", "reward_exp": 100, "max_exp": 20000,
            "reward_limit": 27, "history_limit": 50, "occurred_at": "2026-10-02 12:00:00",
            "source_description": "source reward", "target_description": "target reward", "message": " reward",
        }
    def plan(self, uow, snapshot, occurred_at):
        return {
            "core": {
                "outcome": "success", "expected_level": "before", "target_level": "after", "expected_exp": 10000,
                "expected_hp": 5000, "expected_mp": 10000, "expected_rate": 5, "root_rate": 1, "level_spend": 2,
            },
            "message": "success",
            "effects": {"statistics": {"突破次数": 1, "突破成功": 1}, "log_message": "success", "relations": self.relation_plans},
        }
    def resolve(self, *, repository_only=False, operation="root"):
        if repository_only:
            return self.repo.resolve(operation, "a", expected=self.expected, plan_factory=self.factory)
        return self.app.resolve_direct_breakthrough(operation_id=operation, user_id="a", expected=self.expected, plan_factory=self.factory)
if __name__ == "__main__":
    unittest.main()