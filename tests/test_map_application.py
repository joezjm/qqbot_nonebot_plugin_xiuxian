import asyncio
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger, ReconcileService
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.map.application import MapApplication
from nonebot_plugin_xiuxian_2.features.map.migrations import apply_map_mission_claim
from nonebot_plugin_xiuxian_2.features.map.repository import MapMissionClaimSqlRepository


class Repo:
    def invoke(self, action, *args, **kwargs): return {"status": "applied", "action": action}


class CombatApplication:
    def __init__(self):
        self.kwargs = None

    def settle(self, **kwargs):
        self.kwargs = kwargs
        return "combat-settlement"


class CombatRunner:
    def __init__(self):
        self.arguments = None

    async def __call__(self, user_id, enemy, *, bot_id):
        self.arguments = (user_id, enemy, bot_id)
        return ["battle"], "群友赢了", {"群友": {"剩余气血": 100}}


class Clock:
    def now(self):
        return datetime(2026, 9, 15, 12, tzinfo=timezone.utc)


class RecordingEffects:
    def __init__(self):
        self.event_ids = []

    def dispatch(self, event_id):
        self.event_ids.append(event_id)
        return True


class MapApplicationTest(unittest.TestCase):

    def test_move_uses_operation_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            game = Path(directory) / "game.db"
            player = Path(directory) / "player.db"
            with DatabaseUnitOfWork(game) as uow:
                apply_platform_schema(uow)
            app = MapApplication(game, player, repository=Repo())
            self.assertTrue(app.move(operation_id="map-1", user_id="u").ok)


    def test_combat_settle_delegates_to_combat_feature_application(self):
        with tempfile.TemporaryDirectory() as directory:
            application = MapApplication(Path(directory) / "game.db", Path(directory) / "player.db")
            combat = CombatApplication()
            application._combat_settlement_application = combat
            values = {
                "operation_id": "combat-1",
                "user_id": "u",
                "expected_daily": {"date": "2026-09-21", "combat_count": 1},
                "snapshot": '{"task_id":"combat-1"}',
                "daily_limit": 4,
                "stone": 10,
                "items": ({"id": 1, "name": "材料", "type": "材料", "amount": 2},),
                "max_goods_num": 99,
            }

            self.assertEqual(application.combat_settle(**values), "combat-settlement")
            self.assertEqual(combat.kwargs, values)

    def test_combat_battle_uses_injected_runner_and_preserves_result(self):
        runner = CombatRunner()
        application = MapApplication(
            "game.db",
            "player.db",
            combat_runner=runner,
        )
        enemy = {"name": "守关石傀", "气血": 1000, "攻击": 200}

        result = asyncio.run(
            application.combat_battle(
                user_id="u",
                enemy=enemy,
                bot_id="bot-1",
            )
        )

        self.assertEqual(("u", enemy, "bot-1"), runner.arguments)
        self.assertEqual(
            (["battle"], "群友赢了", {"群友": {"剩余气血": 100}}),
            result,
        )

    def test_combat_battle_propagates_runner_failure(self):
        async def fail(*args, **kwargs):
            raise LookupError("battle engine unavailable")

        application = MapApplication("game.db", "player.db", combat_runner=fail)

        with self.assertRaisesRegex(LookupError, "battle engine unavailable"):
            asyncio.run(
                application.combat_battle(
                    user_id="u",
                    enemy={"name": "守关石傀"},
                    bot_id="bot-1",
                )
            )


if __name__ == "__main__": unittest.main()
