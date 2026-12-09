from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.arena.transaction_service import (
    ArenaChallengeSettlementService,
)
from nonebot_plugin_xiuxian_2.features.arena.repository import (
    ArenaChallengePurchaseSqlRepository,
)
from tests.test_db_backend import db_backend


class ArenaChallengeSettlementTests(unittest.TestCase):
    challenger_arena = {
        "score": 1490,
        "total_wins": 2,
        "total_losses": 1,
        "win_streak": 2,
        "max_win_streak": 2,
        "rank": "青铜",
        "daily_challenges_used": 2,
        "daily_extra_challenges": 1,
        "last_challenge_time": "old",
    }
    opponent_arena = {
        "score": 1600,
        "total_wins": 4,
        "total_losses": 2,
        "win_streak": 1,
        "max_win_streak": 3,
        "rank": "白银",
    }
    challenger_player = {"hp": 50, "mp": 40, "user_stamina": 8}
    opponent_player = {"hp": 60, "mp": 45}

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES('user',50,40,8)")
            conn.execute("INSERT INTO user_xiuxian VALUES('other',60,45,9)")
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "INSERT INTO arena VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                ("user", *self.challenger_arena.values()),
            )
            conn.execute(
                "INSERT INTO arena VALUES(%s,%s,%s,%s,%s,%s,%s,0,0,'')",
                ("other", *self.opponent_arena.values()),
            )
        self.service = ArenaChallengeSettlementService(self.game, self.player)
        with db_backend.transaction(self.game) as conn:
            pass
        self.feature_repository = ArenaChallengePurchaseSqlRepository(
            self.game, self.player
        )

    def tearDown(self):
        self.temp.cleanup()

    def settle(self, operation="challenge", **overrides):
        values = {
            "opponent_id": "other",
            "outcome": "win",
            "cap": 11,
            "stamina_cost": 3,
            "challenged_at": "new",
            "challenger_arena": self.challenger_arena,
            "opponent_arena": self.opponent_arena,
            "challenger_player": self.challenger_player,
            "opponent_player": self.opponent_player,
            "final_challenger": (11, 12),
            "final_opponent": (21, 22),
        }
        values.update(overrides)
        return self.service.settle(
            operation,
            "user",
            values["opponent_id"],
            values["outcome"],
            values["cap"],
            values["stamina_cost"],
            values["challenged_at"],
            values["challenger_arena"],
            values["opponent_arena"],
            values["challenger_player"],
            values["opponent_player"],
            *values["final_challenger"],
            *values["final_opponent"],
            20,
            10,
            10,
        )

    def state(self):
        with db_backend.connection(self.player) as conn:
            arena = conn.execute(
                "SELECT score,total_wins,total_losses,win_streak,max_win_streak,rank,"
                "daily_challenges_used,daily_extra_challenges,last_challenge_time "
                "FROM arena WHERE user_id='user'"
            ).fetchone()
            opponent = conn.execute(
                "SELECT score,total_wins,total_losses,win_streak,max_win_streak,rank "
                "FROM arena WHERE user_id='other'"
            ).fetchone()
        with db_backend.connection(self.game) as conn:
            players = conn.execute(
                "SELECT user_id,hp,mp,user_stamina FROM user_xiuxian ORDER BY user_id"
            ).fetchall()
        return tuple(arena), tuple(opponent), [tuple(row) for row in players]

    def pristine_state(self):
        return (
            tuple(self.challenger_arena.values()),
            tuple(self.opponent_arena.values()),
            [("other", 60, 45, 9), ("user", 50, 40, 8)],
        )


    def feature_settle(self, operation="feature-challenge", **overrides):
        values = {
            "opponent_id": "other",
            "outcome": "win",
            "cap": 11,
            "stamina_cost": 3,
            "challenged_at": "new",
            "challenger_arena": self.challenger_arena,
            "opponent_arena": self.opponent_arena,
            "challenger_player": self.challenger_player,
            "opponent_player": self.opponent_player,
            "final_challenger": (11, 12),
            "final_opponent": (21, 22),
        }
        values.update(overrides)
        return self.feature_repository.settle(
            operation, "user", values["opponent_id"], values["outcome"],
            values["cap"], values["stamina_cost"], values["challenged_at"],
            values["challenger_arena"], values["opponent_arena"],
            values["challenger_player"], values["opponent_player"],
            *values["final_challenger"], *values["final_opponent"], 20, 10, 10,
        )


    def _assert_feature_write_rejection(self, trigger: str, reason: str, subject: str, operation: str):
        case = self.__class__("test_feature_repository_commits_win_and_replays")
        case.setUp()
        try:
            database = case.game if any(name in trigger for name in ("user_xiuxian", "settlement_operations")) else case.player
            with db_backend.transaction(database) as conn:
                conn.execute(trigger)
            result = case.feature_settle(operation)
            self.assertEqual((result["status"], result["reason"], result["subject"]),
                             ("state_changed", reason, subject))
            self.assertEqual(case.pristine_state(), case.state())
            with db_backend.connection(case.game) as conn:
                self.assertEqual(conn.execute(
                    "SELECT COUNT(*) FROM arena_challenge_settlement_operations"
                ).fetchone()[0], 0)
        finally:
            case.tearDown()


if __name__ == "__main__":
    unittest.main()
