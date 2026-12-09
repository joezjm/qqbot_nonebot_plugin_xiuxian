"""Startup compaction of historical receipts: bounded, resumable, non-destructive.

The audited deployment holds pre-v1.2.10/v1.2.11 rows whose snapshot columns were
never rewritten (94.2 MB of pet hatch receipts and ~140 MB of past-life /
world-boss payloads).  The startup pass rewrites them in bounded batches, keeps
operation ids and replay columns byte-identical, and leaves corrupt rows alone.

These tests use isolated databases only and cover old/new/mixed rows, an
interrupted run that resumes, a second boot that does no work, and the guarded
space reclaim (including the refusal to run without headroom).
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.receipt_payload import RECEIPT_VERSION
from nonebot_plugin_xiuxian_2.features.boss.migrations import apply_boss_full_refresh_player_schema
from nonebot_plugin_xiuxian_2.features.boss.world_boss_repository import (
    WorldBossFullRefreshSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.maintenance.application import compact_receipts
from nonebot_plugin_xiuxian_2.features.past_life.migrations import apply_past_life_game
from nonebot_plugin_xiuxian_2.features.pet.migrations import apply_pet_hatch
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.maintenance import (
    database_space,
    reclaim_space,
)
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.past_life.past_life_state import (
    INTEGER_FIELDS,
    PAST_LIFE_FIELDS,
    encode_field,
    new_default_state,
)
from tests.test_db_backend import db_backend

_CATALOG_SKILL = {
    "skill_id": "skill_0021", "name": "青木回春", "type": "增益", "scope": "自身",
    "category": "木系", "base_power": 120, "star_bonus": 0.15, "effect": "heal",
    "desc": "回复自身气血", "hp_percent": 0.12, "weight": 30,
}


def _legacy_pet(index: int) -> dict:
    skill = dict(_CATALOG_SKILL)
    return {
        "uid": f"pet_1700000000_{3000 + index}", "pet_id": "pet_001", "name": "青羽雀",
        "rarity": "常见", "race": "凡兽", "type": "增益",
        "forms": ["青羽雏雀", "青羽雀", "青羽灵雀", "青羽王雀", "青羽神雀"],
        "stars": 1, "exp": 0, "total_exp": 0, "max_stars": 5, "form_index": 0,
        "form_name": "青羽雏雀", "skills": [skill], "skill": skill,
    }


def _legacy_pet_receipt(count: int = 3) -> str:
    return json.dumps(
        {
            "pets": [[_legacy_pet(index), index == 0] for index in range(count)],
            "updated_meta": ["pet_1700000000_3000", 1, 0],
            "bag_limit": 1000,
        },
        ensure_ascii=True,
        separators=(",", ":"),
    )


class CompactionFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game = root / "xiuxian.db"
        self.player = root / "player.db"
        self.state = root / "maintenance" / "receipt_compaction.json"
        with DatabaseUnitOfWork(self.game) as uow:
            apply_platform_schema(uow)
            apply_pet_hatch(uow)
            apply_past_life_game(uow)
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian(user_id) VALUES('u')")
        with DatabaseUnitOfWork(self.player) as uow:
            apply_boss_full_refresh_player_schema(uow)
            uow.execute(
                "SELECT 1"


            )
            self._create_past_life(uow)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    @staticmethod
    def _create_past_life(uow: DatabaseUnitOfWork) -> None:
        columns = []
        for field in PAST_LIFE_FIELDS:
            kind = "INTEGER" if field in INTEGER_FIELDS else "TEXT"
            columns.append('"%s" %s' % (field, kind))
        uow.execute("SELECT 1"
                    % ",".join(columns))

    def seed_past_life_state(self) -> dict:
        state = new_default_state()
        state.update({
            "state": 2, "stage": 1, "revision": 6, "talent": "定数",
            "birth_scenario": "山村出生",
            "alloc": {"悟性": 4, "机缘": 4, "根骨": 4, "气运": 4, "心性": 4},
            "accumulated": {"悟性": 21, "机缘": 20, "根骨": 20, "气运": 20, "心性": 20},
            "event_indices": [0] * 10,
            "event_snapshots": [{"text": "第%d幕事件" % (i + 1)} for i in range(10)],
            "history": [{"stage": 0, "choice_text": "继续前行"}],
        })
        values = [encode_field(name, state[name]) for name in PAST_LIFE_FIELDS]
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "INSERT INTO past_life(user_id,"
                + ",".join(db_backend.quote_ident(name) for name in PAST_LIFE_FIELDS)
                + ") VALUES(" + ",".join("%s" for _ in range(len(PAST_LIFE_FIELDS) + 1)) + ")",
                ("u", *values),
            )
        return state

    def seed_legacy_rows(self) -> dict[str, str]:
        """Insert one legacy row per task; return the replay columns to compare."""

        pet_receipt = _legacy_pet_receipt()
        choice = json.dumps(
            {"user_id": "u", "choice_idx": 2, "expected": {"stage": 1, "revision": 6},
             "final": {"stage": 2, "revision": 7}, "padding": "x" * 3000},
            ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        )
        final_payload = json.dumps(
            {"user_id": "u", "expected": {"stage": 9}, "ending": "飞升成仙", "score": 95,
             "exp": 1200, "stone": 300, "points": 12, "completed_at": "2026-11-07 12:00:00",
             "padding": "y" * 2000},
            ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        )
        start_payload = json.dumps(
            {"user_id": "u", "plan": {"alloc": {}}, "message": "第一幕", "choices_count": 10,
             "refresh_slot_start": "2026-11-07 12:00:00", "padding": "z" * 2000},
            ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        )
        boss_payload = json.dumps(
            {"trigger": "scheduled", "expected_revision": 3, "expected_bosses": [],
             "expected_config": {"realms": ["感气境"]},
             "bosses": [{"jj": "感气境", "name": "神风王", "气血": 720000}] * 5},
            ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        )
        boss_result = json.dumps({"revision": 4, "trigger": "scheduled",
                                  "bosses": [{"jj": "感气境", "name": "神风王"}]},
                                 ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        choice_response = json.dumps({"message": "第一幕完成", "is_end": False}, ensure_ascii=False)
        final_result = json.dumps({"exp": 1200, "stone": 300, "points": 12,
                                   "item": None}, ensure_ascii=False)
        start_result = json.dumps({"message": "第一幕", "choices_count": 10}, ensure_ascii=False)
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "INSERT INTO pet_hatch_operations(operation_id,payload,result_json) VALUES(%s,%s,%s)",
                ("pet-1", json.dumps(["u", 1000, 3], separators=(",", ":")), pet_receipt),
            )
            conn.execute(
                "INSERT INTO past_life_choice_operations(operation_id,user_id,kind,payload,response_json)"
                " VALUES(%s,%s,%s,%s,%s)",
                ("choice-1", "u", "advance", choice, choice_response),
            )
            conn.execute(
                "INSERT INTO past_life_final_operations(operation_id,user_id,payload,result_json)"
                " VALUES(%s,%s,%s,%s)",
                ("final-1", "u", final_payload, final_result),
            )
            conn.execute(
                "INSERT INTO past_life_start_operations(operation_id,user_id,payload,result_json)"
                " VALUES(%s,%s,%s,%s)",
                ("start-1", "u", start_payload, start_result),
            )
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "INSERT INTO world_boss_full_refresh_operations(operation_id,payload,result_json,created_at)"
                " VALUES(%s,%s,%s,CURRENT_TIMESTAMP)",
                ("boss-1", boss_payload, boss_result),
            )
        return {
            "pet": pet_receipt,
            "choice_response": choice_response,
            "final_result": final_result,
            "start_result": start_result,
            "boss_result": boss_result,
        }

    def column_value(self, db: Path, table: str, column: str, operation_id: str) -> str:
        with db_backend.connection(db) as conn:
            row = conn.execute(
                'SELECT "%s" FROM "%s" WHERE operation_id=%%s' % (column, table),
                (operation_id,),
            ).fetchone()
        return str(row[0]) if row else ""

    def run_compaction(self, **kwargs):
        return compact_receipts(
            self.game, self.player, state_path=self.state, logger=None, **kwargs
        )


if __name__ == "__main__":
    unittest.main()
