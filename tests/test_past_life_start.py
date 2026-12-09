from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.past_life.past_life_state import (
    INTEGER_FIELDS,
    PAST_LIFE_FIELDS,
    encode_field,
    new_default_state,
)
from nonebot_plugin_xiuxian_2.features.past_life.transaction_service import (
    STATISTICS_FIELD,
    PastLifeStartResult,
    PastLifeStartService,
)
from tests.test_db_backend import db_backend


class PastLifeStartTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO user_xiuxian VALUES(%s,%s)", ("u", 100))
            conn.execute("INSERT INTO user_xiuxian VALUES(%s,%s)", ("v", 100))
        with db_backend.transaction(self.player) as conn:
            definitions = []
            for field_name in PAST_LIFE_FIELDS:
                data_type = "INTEGER" if field_name in INTEGER_FIELDS else "TEXT"
                definitions.append(
                    f"{db_backend.quote_ident(field_name)} {data_type}"
                )
            conn.execute(
                "SELECT 1"
                + ",".join(definitions)
                + ")"
            )
            conn.execute("SELECT 1")
        self.service = PastLifeStartService(self.game, self.player)
        self.slot = datetime(2026, 7, 14, 12, 0, 0)

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def plan():
        event = {
            "text": "你在山村醒来。",
            "choices": [
                {"text": "入山", "effects": {"悟性": 1}},
                {"text": "留村", "effects": {"心性": 1}},
            ],
        }
        return {
            "alloc": {"悟性": 4, "机缘": 4, "根骨": 4, "气运": 3, "心性": 3},
            "accumulated": {"悟性": 5, "机缘": 4, "根骨": 4, "气运": 3, "心性": 3},
            "talent": "天生慧根",
            "birth_scenario": "你出生在山脚下的村庄。",
            "event_indices": [0, 1],
            "event_snapshots": [event, {**event, "text": "你踏入了宗门。"}],
            "first_stage_message": "第一幕：你在山村醒来。\n[1] 入山\n[2] 留村",
            "choices_count": 2,
        }

    def start(self, operation="start-1", user_id="u", expected=None, **overrides):
        args = self.plan()
        args.update(overrides)
        return self.service.start(
            operation,
            user_id,
            expected if expected is not None else new_default_state(),
            refresh_slot_start=self.slot,
            **args,
        )

    def insert_state(self, user_id: str, state: dict) -> None:
        values = [encode_field(name, state[name]) for name in PAST_LIFE_FIELDS]
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "INSERT INTO past_life(user_id,"
                + ",".join(db_backend.quote_ident(name) for name in PAST_LIFE_FIELDS)
                + ") VALUES("
                + ",".join("%s" for _ in range(len(PAST_LIFE_FIELDS) + 1))
                + ")",
                (user_id, *values),
            )

    def read(self, user_id="u"):
        with db_backend.connection(self.player) as conn:
            state = conn.execute(
                "SELECT state,stage,revision,alloc,talent,birth_scenario,"
                "event_indices,event_snapshots,last_run_time,total_runs "
                "FROM past_life WHERE user_id=%s",
                (user_id,),
            ).fetchone()
            columns = {
                str(row[1])
                for row in conn.execute("PRAGMA table_info(statistics)").fetchall()
            }
            statistic = None
            if STATISTICS_FIELD in columns:
                statistic = conn.execute(
                    "SELECT " + db_backend.quote_ident(STATISTICS_FIELD)
                    + " FROM statistics WHERE user_id=%s",
                    (user_id,),
                ).fetchone()
        with db_backend.connection(self.game) as conn:
            operations = int(conn.execute(
                "SELECT COUNT(*) FROM past_life_start_operations"
            ).fetchone()[0]) if conn.table_exists("past_life_start_operations") else 0
        return state, statistic, operations


if __name__ == "__main__":
    unittest.main()
