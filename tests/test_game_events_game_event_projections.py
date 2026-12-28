import tempfile
import sys
import unittest
from importlib import import_module
from types import ModuleType
from pathlib import Path
from unittest.mock import Mock, patch

from nonebot_plugin_xiuxian_2.compatibility.game_event_effects import LegacyGameEventEffects
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, Migration, MigrationRunner, OutboxStore
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.game_events.migrations import (
    DONGFU_HARVEST_STATISTICS_MIGRATION_VERSION,
    MIGRATION_VERSION,
    apply_dongfu_harvest_statistics_player,
    apply_game_event_statistics_player,
)
from nonebot_plugin_xiuxian_2.features.game_events.statistics import GameEventStatisticsRepository


class GameEventProjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            OutboxStore().ensure_schema(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            apply_game_event_statistics_player(uow)

    def tearDown(self) -> None:
        self.temp.cleanup()


    def test_migrations_are_routed_to_their_owned_databases(self) -> None:
        migrations = build_migrations()
        game = {item.version for item in migrations_for_database(migrations, "game_db")}
        player = {item.version for item in migrations_for_database(migrations, "player_db")}
        self.assertIn("game_events.001", player)
        self.assertNotIn("game_events.001", game)
        self.assertIn(DONGFU_HARVEST_STATISTICS_MIGRATION_VERSION, player)
        self.assertNotIn(DONGFU_HARVEST_STATISTICS_MIGRATION_VERSION, game)
        self.assertIn("pet.004", game)
        self.assertNotIn("pet.004", player)


class GameEventDispatchFailureTests(unittest.TestCase):
    """Dispatch runs after the reward transaction committed: it must not raise."""

    MODULE = "nonebot_plugin_xiuxian_2.compatibility.game_event_effects"

    def _effects(self) -> LegacyGameEventEffects:
        return LegacyGameEventEffects("xiuxian.db", "player.db", statistics=Mock())

    def test_read_failure_is_logged_and_left_for_replay(self) -> None:
        effects = self._effects()
        with patch(f"{self.MODULE}.DatabaseUnitOfWork", side_effect=RuntimeError("connection lost")), patch(f"{self.MODULE}.logger") as logger:
            self.assertFalse(effects.dispatch("pet.travel.effects:op-1"))
        logger.opt.assert_called_once()
        self.assertIn("event_id=pet.travel.effects:op-1", logger.opt.return_value.error.call_args.args[0])

    def test_missing_receipt_is_logged_instead_of_raised(self) -> None:
        effects = self._effects()
        effects.outbox = Mock()
        effects.outbox.get.return_value = None
        with patch(f"{self.MODULE}.DatabaseUnitOfWork"), patch(f"{self.MODULE}.logger") as logger:
            self.assertFalse(effects.dispatch("pet.travel.effects:op-2"))
        self.assertIsInstance(logger.opt.call_args.kwargs["exception"], RuntimeError)

    def test_projection_and_mark_failures_are_both_logged(self) -> None:
        effects = self._effects()
        effects.outbox = Mock()
        effects.outbox.get.return_value = {"status": "pending", "payload_json": "{}"}
        effects.outbox.mark_failed.side_effect = RuntimeError("lock wait timeout")
        with patch(f"{self.MODULE}.DatabaseUnitOfWork"), patch(f"{self.MODULE}.logger") as logger, patch.object(
            effects, "on_outbox_event", side_effect=ValueError("projection broken")
        ):
            self.assertFalse(effects.dispatch("pet.travel.effects:op-3"))
        logged = [call.kwargs["exception"] for call in logger.opt.call_args_list]
        self.assertEqual([type(exc) for exc in logged], [ValueError, RuntimeError])


if __name__ == "__main__":
    unittest.main()
