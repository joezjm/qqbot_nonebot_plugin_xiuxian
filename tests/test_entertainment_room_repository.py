from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.entertainment.migrations import apply_entertainment, apply_entertainment_rooms
from nonebot_plugin_xiuxian_2.features.entertainment.room_repository import EntertainmentRoomSqlRepository


def _room_snapshots() -> dict[str, dict]:
    return {
        "gomoku": {
            "room_id": "shared-id",
            "creator_id": "u1",
            "player_black": "u1",
            "player_white": None,
            "player_names": {"u1": "one"},
            "current_player": "u1",
            "board": [[0 for _ in range(15)] for _ in range(15)],
            "moves": [],
            "status": "waiting",
            "winner": None,
            "create_time": "2026-10-05 00:00:00",
            "last_move_time": None,
        },
        "half_ten": {
            "room_id": "shared-id",
            "creator_id": "u2",
            "players": ["u2"],
            "player_names": {"u2": "two"},
            "status": "waiting",
            "create_time": "2026-10-05 00:00:00",
            "start_time": None,
            "close_reason": None,
            "cards": {},
            "points": {},
            "rankings": [],
            "winner": None,
        },
        "minesweeper": {
            "game_id": "shared-id",
            "user_id": "u3",
            "user_name": "three",
            "width": 2,
            "height": 2,
            "mines": 1,
            "status": "playing",
            "create_time": "2026-10-05 00:00:00",
            "last_action_time": "2026-10-05 00:00:00",
            "first_click_done": False,
            "board": [[0, 0], [0, 0]],
            "revealed": [[False, False], [False, False]],
            "flagged": [[False, False], [False, False]],
        },
    }


class EntertainmentRoomMigrationTests(unittest.TestCase):
    pass
if __name__ == "__main__":
    unittest.main()
