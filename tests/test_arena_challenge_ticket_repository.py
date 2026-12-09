import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.arena.repository import ArenaChallengePurchaseSqlRepository
from tests.test_db_backend import db_backend


class ArenaChallengeTicketRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("INSERT INTO back VALUES('u',9,3,3)")
        with db_backend.transaction(self.player) as conn:
            conn.execute("INSERT INTO arena VALUES('u',2,1)")

    def tearDown(self):
        self.temp.cleanup()

    def use(self, operation="op", **values):
        params = dict(item_id=9, requested_count=1, expected_item_count=3, expected_challenges_used=2, expected_extra_challenges=1, challenge_cap=11)
        params.update(values)
        return self.repo.use_challenge_ticket(operation, "u", **params)


if __name__ == "__main__":
    unittest.main()
