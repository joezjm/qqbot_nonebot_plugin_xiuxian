from __future__ import annotations

import tempfile
import unittest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.impart.application import ImpartApplication
from nonebot_plugin_xiuxian_2.features.impart.catalog import card_definitions, card_names
from nonebot_plugin_xiuxian_2.features.impart.migrations import (
    apply_impart_card_operations,
    apply_impart_crystal_draw_operations,
    apply_impart_draw_operations,
    apply_impart_draw_player_statistics,
    apply_impart_exact_crystal_balances,
)


class ImpartApplicationTest(unittest.TestCase):
    def test_catalog_reads_literal_data_and_returns_detached_definitions(self) -> None:
        names = card_names()
        definitions = card_definitions()
        self.assertEqual(len(names), 106)
        self.assertEqual(set(names), set(definitions))
        definitions[names[0]]["id"] = -1
        self.assertNotEqual(card_definitions()[names[0]]["id"], -1)

    def test_execute_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = f"{directory}/game.db"
            with DatabaseUnitOfWork(database) as uow:
                OperationLedger().ensure_schema(uow)
            app = ImpartApplication(database)
            first = app.execute(operation_id="op-1", user_id="u")
            second = app.execute(operation_id="op-1", user_id="u")
            self.assertEqual(first.operation_id, second.operation_id)
            self.assertTrue(second.replayed)

    def test_mutation_facade_forwards_to_the_declared_repository_methods(self) -> None:
        class RecordingRepository:
            def __init__(self) -> None:
                self.calls = []

            def prayer(self, *args):
                self.calls.append(("prayer", args))
                return "prayer-result"

            def love_sand(self, *args):
                self.calls.append(("love_sand", args))
                return "sand-result"

            def compose(self, *args):
                self.calls.append(("compose", args))
                return "compose-result"

            def disassemble(self, *args):
                self.calls.append(("disassemble", args))
                return "disassemble-result"

        repository = RecordingRepository()
        app = ImpartApplication("unused.db", repository=repository)

        self.assertEqual(
            app.prayer_settle(
                operation_id="p",
                user_id="u",
                game_database="g.db",
                player_database="p.db",
                item_id=1,
                quantity=1,
                cards=("A",),
                card_definitions={"A": {}},
            ),
            "prayer-result",
        )
        self.assertEqual(
            app.love_sand(
                operation_id="s",
                user_id="u",
                game_database="g.db",
                player_database="p.db",
                item_id=2,
                quantity=1,
                gained=10,
                expected_item_count=2,
                expected_stone_num=3,
            ),
            "sand-result",
        )
        self.assertEqual(
            app.compose(
                operation_id="c",
                user_id="u",
                source_card="A",
                target_card="B",
                expected_source_quantity=5,
                expected_target_quantity=0,
                cost=5,
                card_definitions={},
            ),
            "compose-result",
        )
        self.assertEqual(
            app.disassemble(
                operation_id="d",
                user_id="u",
                card_name="A",
                quantity=1,
                expected_card_quantity=2,
                expected_stone_quantity=0,
                reward_per_card=2,
                card_definitions={},
            ),
            "disassemble-result",
        )
        self.assertEqual([name for name, _ in repository.calls], ["prayer", "love_sand", "compose", "disassemble"])


if __name__ == "__main__":
    unittest.main()
