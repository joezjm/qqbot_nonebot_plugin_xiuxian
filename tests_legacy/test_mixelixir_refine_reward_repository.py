import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.mixelixir.migrations import apply_mixelixir_refine_claim, apply_mixelixir_refine_claim_player
from nonebot_plugin_xiuxian_2.features.mixelixir.refine_reward_repository import MixelixirRefineRewardSqlRepository
from nonebot_plugin_xiuxian_2.features.mixelixir.application import MixelixirApplication
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema, build_migrations, migrations_for_database
from tests.test_db_backend import db_backend


class MixelixirRefineRewardRepositoryTests(unittest.TestCase):
    expected = {
        "丹药控火": "1",
        "炼丹记录": {"19": {"name": "旧丹", "num": "2"}},
        "炼丹经验": "10",
    }
    updated = {
        "丹药控火": "1",
        "炼丹记录": {
            "19": {"name": "旧丹", "num": 2},
            "20": {"name": "丹", "num": 1},
        },
        "炼丹经验": "15",
    }

    def _databases(self, temp: str) -> tuple[Path, Path]:
        game, player = Path(temp) / "game.db", Path(temp) / "player.db"
        with db_backend.transaction(game) as conn:
            conn.execute("DROP TABLE mixelixir_refine_reward_operations")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',2)")
            conn.execute("INSERT INTO user_xiuxian VALUES('other',0)")
            conn.execute(
                "SELECT 1"

            )
        with DatabaseUnitOfWork(game) as uow:
            apply_mixelixir_refine_claim(uow)
        with db_backend.transaction(player) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "INSERT INTO mix_elixir_info VALUES('u','1',?, '10')",
                (json.dumps({"19": {"num": 2, "name": "旧丹"}}, ensure_ascii=False),),
            )
        with DatabaseUnitOfWork(player) as uow:
            apply_mixelixir_refine_claim_player(uow)
        return game, player

    def _task(self, game: Path, task_id="t1", *, expected=None, updated=None, reward_id=20, quantity=2):
        with DatabaseUnitOfWork(game) as uow:
            uow.execute(
                "INSERT INTO mixelixir_refine_tasks "
                "(task_id,user_id,recipe_set_id,recipe_key,status,materials_json,reward_id,reward_name,"
                "reward_quantity,expected_mix_state,updated_mix_state) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    task_id,
                    "u",
                    "custom",
                    "recipe-a",
                    "ready",
                    "[[1,2]]",
                    reward_id,
                    "丹",
                    quantity,
                    json.dumps(expected or self.expected, ensure_ascii=False),
                    json.dumps(updated or self.updated, ensure_ascii=False),
                ),
            )


    def test_stale_mix_snapshot_and_full_inventory_leave_task_unclaimed(self):
        for stale, full in ((True, False), (False, True)):
            with self.subTest(stale=stale, full=full), tempfile.TemporaryDirectory() as temp:
                game, player = self._databases(temp)
                if stale:
                    with db_backend.transaction(player) as conn:
                        conn.execute("UPDATE mix_elixir_info SET 炼丹经验='9' WHERE user_id='u'")
                self._task(game, quantity=2)
                if full:
                    with db_backend.transaction(game) as conn:
                        conn.execute("INSERT INTO back VALUES('u',20,'丹','丹药',98,0)")
                result = MixelixirRefineRewardSqlRepository(game, player).claim("claim-1", "u", "t1", 99)
                self.assertEqual(result.status, "state_changed" if stale else "inventory_full")
                with db_backend.transaction(game) as conn:
                    self.assertEqual(conn.execute("SELECT status FROM mixelixir_refine_tasks WHERE task_id='t1'").fetchone()[0], "ready")
                    count = conn.execute("SELECT COUNT(*) FROM back WHERE user_id='u' AND goods_id=20").fetchone()[0]
                    if full:
                        self.assertEqual(conn.execute("SELECT goods_num FROM back WHERE user_id='u' AND goods_id=20").fetchone()[0], 98)
                    else:
                        self.assertEqual(count, 0)
                with db_backend.transaction(player) as conn:
                    self.assertEqual(conn.execute("SELECT COUNT(*) FROM statistics WHERE user_id='u'").fetchone()[0], 0)


    def test_refine_claim_migrations_are_routed_to_the_owning_databases(self):
        catalog = build_migrations()
        game = {item.version for item in migrations_for_database(catalog, "game_db")}
        player = {item.version for item in migrations_for_database(catalog, "player_db")}
        self.assertIn("mixelixir.002", game)
        self.assertNotIn("mixelixir.002", player)
        self.assertIn("mixelixir.003", player)
        self.assertNotIn("mixelixir.003", game)

    def test_game_migration_upgrades_an_existing_incomplete_task_table(self):
        with tempfile.TemporaryDirectory() as temp:
            game = Path(temp) / "game.db"
            with DatabaseUnitOfWork(game) as uow:
                uow.execute(
                    "SELECT 1"


                )
                apply_mixelixir_refine_claim(uow)
                columns = {row["name"] for row in uow.query_all("PRAGMA table_info(mixelixir_refine_tasks)")}
                operations = {
                    row["name"]
                    for row in uow.query_all("SELECT name FROM sqlite_master WHERE type='table'")
                }
            self.assertTrue({"recipe_key", "reward_id", "reward_name", "expected_mix_state", "updated_mix_state"}.issubset(columns))
            self.assertTrue({"mixelixir_refine_cost_operations", "mixelixir_refine_reward_operations"}.issubset(operations))


if __name__ == "__main__":
    unittest.main()
