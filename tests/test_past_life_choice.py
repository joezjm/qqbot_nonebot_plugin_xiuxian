from __future__ import annotations

import copy
import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.past_life.transaction_service import (
    PastLifeChoiceService,
)
from nonebot_plugin_xiuxian_2.features.past_life.application import PastLifeApplication
from nonebot_plugin_xiuxian_2.features.past_life.choice_repository import (
    PastLifeChoiceSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.past_life.choice_repository import (
    PastLifeChoiceResult,
)
from nonebot_plugin_xiuxian_2.features.past_life.past_life_data import (
    check_early_death,
)
from nonebot_plugin_xiuxian_2.features.past_life.past_life_state import (
    INTEGER_FIELDS,
    PAST_LIFE_FIELDS,
    encode_field,
    new_default_state,
)
from tests.test_db_backend import db_backend


class PastLifeChoiceTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES(%s)", ("u",))
            conn.execute("INSERT INTO user_xiuxian VALUES(%s)", ("v",))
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
        self.service = PastLifeChoiceService(self.game, self.player)
        self.initial = self.make_state()
        self.insert_state("u", self.initial)

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def event(text="第一幕事件"):
        return {
            "text": text,
            "choices": [
                {
                    "text": "继续前行",
                    "branches": {
                        "normal": {
                            "result": "你继续前行。",
                            "effects": {"悟性": 1},
                            "score": 2,
                        }
                    },
                }
            ],
        }

    @classmethod
    def make_state(cls):
        state = new_default_state()
        state.update(
            {
                "state": 2,
                "stage": 0,
                "revision": 1,
                "alloc": {"悟性": 4, "机缘": 4, "根骨": 4, "气运": 4, "心性": 4},
                "accumulated": {"悟性": 20, "机缘": 20, "根骨": 20, "气运": 20, "心性": 20},
                "talent": "定数",
                "birth_scenario": "山村出生",
                "event_indices": [0] * 10,
                "event_snapshots": [cls.event(f"第{index + 1}幕事件") for index in range(10)],
            }
        )
        return state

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

    def final_state(self):
        state = copy.deepcopy(self.initial)
        state.update(
            {
                "stage": 1,
                "revision": 2,
                "accumulated": {**state["accumulated"], "悟性": 21},
                "total_score": 2,
                "history": [{"stage": 0, "choice_text": "继续前行"}],
                "early_death_rolls": {"early:悟性": {"value": 5, "roll": 80, "chance": 10, "triggered": False}},
            }
        )
        return state

    @staticmethod
    def response():
        return {"message": "第一幕完成，进入第二幕。", "is_end": False, "ending": None}

    def advance(self, operation="choice-1", user_id="u", expected=None, final=None):
        return self.service.advance(
            operation,
            user_id,
            1,
            expected or self.initial,
            final or self.final_state(),
            self.response(),
        )

    def read(self, user_id="u"):
        with db_backend.connection(self.player) as conn:
            state = conn.execute(
                "SELECT stage,revision,accumulated,history,early_death_rolls "
                "FROM past_life WHERE user_id=%s",
                (user_id,),
            ).fetchone()
        with db_backend.connection(self.game) as conn:
            count = int(conn.execute(
                "SELECT COUNT(*) FROM past_life_choice_operations"
            ).fetchone()[0]) if conn.table_exists("past_life_choice_operations") else 0
        return state, count

    def read_operation_table(self):
        with db_backend.connection(self.game) as conn:
            return conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name='past_life_choice_operations'"
            ).fetchone()


if __name__ == "__main__":
    unittest.main()
