from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.combat_settlement.application import CombatSettlementApplication
from nonebot_plugin_xiuxian_2.features.combat_settlement.migrations import (
    apply_dao_battle_operations,
    apply_dao_battle_record,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.ledger import OperationLedger


class DaoBattleReasonContractTests(unittest.TestCase):
    @staticmethod
    def _application(directory: str, *, include_target: bool = False) -> CombatSettlementApplication:
        root = Path(directory)
        game, player = root / "game.db", root / "player.db"
        with DatabaseUnitOfWork(game) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian(user_id) VALUES ('challenger')")
            if include_target:
                uow.execute("INSERT INTO user_xiuxian(user_id) VALUES ('target')")
        with DatabaseUnitOfWork(player) as uow:
            uow.execute(
                "SELECT 1"
            )
            uow.executemany(
                "INSERT INTO map_status VALUES (?,?,?,?)",
                (("challenger", "凡界", "一重天", "n1"), ("target", "凡界", "一重天", "n1")),
            )
            apply_dao_battle_operations(uow)
            apply_dao_battle_record(uow)
            OperationLedger().ensure_schema(uow)
        return CombatSettlementApplication(game, player)


if __name__ == "__main__":
    unittest.main()
