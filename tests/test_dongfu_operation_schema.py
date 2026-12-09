from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, MigrationRunner
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.dongfu.accelerate_repository import DongfuAccelerateSqlRepository
from nonebot_plugin_xiuxian_2.features.dongfu.array_repository import DongfuArrayUpgradeSqlRepository
from nonebot_plugin_xiuxian_2.features.dongfu.expansion_repository import DongfuExpansionSqlRepository
from nonebot_plugin_xiuxian_2.features.dongfu.fertilize_repository import DongfuFertilizeSqlRepository
from nonebot_plugin_xiuxian_2.features.dongfu.harvest_repository import DongfuHarvestSqlRepository
from nonebot_plugin_xiuxian_2.features.dongfu.operation_schema import OPERATION_TABLE_COLUMNS
from nonebot_plugin_xiuxian_2.features.dongfu.patrol_repository import DongfuPatrolSqlRepository
from nonebot_plugin_xiuxian_2.features.dongfu.plant_repository import DongfuPlantSqlRepository
from nonebot_plugin_xiuxian_2.features.dongfu.visit_reward_repository import DongfuVisitRewardSqlRepository


class DongfuOperationSchemaTests(unittest.TestCase):
    @staticmethod
    def _calls(game: Path, player: Path):
        return (
            DongfuAccelerateSqlRepository(game, player).accelerate("a", "u", "[]", 1, 1, "now", "later"),
            DongfuArrayUpgradeSqlRepository(game, player).upgrade("b", "u", 1, 2, 10, 1, 1),
            DongfuExpansionSqlRepository(game, player).expand("c", "u", 1, 3, 6, 20),
            DongfuFertilizeSqlRepository(game, player).fertilize("d", "u", "[]", 1, 1, 3),
            DongfuHarvestSqlRepository(game, player).harvest("e", "u", "[]", [], [], 99, "now"),
            DongfuPatrolSqlRepository(game, player).patrol("f", "u", "day", 1, 1, 1),
            DongfuPlantSqlRepository(game, player).plant("g", "u", "[]", 1, 1, "seed", "now", "later"),
            DongfuVisitRewardSqlRepository(game, player).reward("h", "u", "other", 1),
        )


if __name__ == "__main__":
    unittest.main()
