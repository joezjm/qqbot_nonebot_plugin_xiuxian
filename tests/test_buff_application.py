import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import ValidationError
from nonebot_plugin_xiuxian_2.features.buff.application import BuffApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger, OutboxStore, ReconcileService
from nonebot_plugin_xiuxian_2.features.buff.migrations import apply_closing_settlement_game


class Repo:
    def invoke(self, action, *args, **kwargs): return {"status": "applied", "action": action}


class FailOnceEffects:
    def __init__(self):
        self.calls = []

    def on_closing_settled(self, *, payload, event_id):
        self.calls.append((event_id, dict(payload)))
        if len(self.calls) == 1:
            raise RuntimeError("interrupted after a partial projection")


class RecordingEffects:
    def __init__(self):
        self.calls = []

    def on_closing_settled(self, *, payload, event_id):
        self.calls.append((event_id, dict(payload)))


class BuffApplicationTest(unittest.TestCase):
    def test_pvp_settlement_requires_opponent(self):
        app = BuffApplication("game.db", "player.db")
        with self.assertRaisesRegex(ValidationError, "opponent_id is required"):
            app.pvp_settle(operation_id="pvp-1", user_id="u")

    def test_operation_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "game.db"
            with DatabaseUnitOfWork(database, immediate=True) as uow:
                OperationLedger().ensure_schema(uow)
            app = BuffApplication(database, Path(directory) / "player.db", repository=Repo())
            self.assertTrue(app.open(operation_id="buff-1", user_id="u").ok)
            self.assertTrue(app.open(operation_id="buff-1", user_id="u").replayed)


if __name__ == "__main__": unittest.main()
