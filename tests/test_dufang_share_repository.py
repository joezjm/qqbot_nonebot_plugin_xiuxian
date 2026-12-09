from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, MigrationRunner
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema, build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.dufang.application import DufangApplication
from nonebot_plugin_xiuxian_2.features.dufang.migrations import apply_dufang_share, apply_dufang_share_player
from nonebot_plugin_xiuxian_2.features.dufang.repository import DufangRepository
from nonebot_plugin_xiuxian_2.features.dufang.share_repository import DufangShareSqlRepository


class DufangShareRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute(
                "SELECT 1"
            )
            uow.executemany(
                "INSERT INTO user_xiuxian VALUES(?,?,?)",
                (("source", "发起者", 1000), ("u1", "甲", 100), ("u2", "乙", 20), ("u3", "丙", 0)),
            )
        self.migrate()
        self.repository = DufangShareSqlRepository(self.game, self.player)

    def tearDown(self):
        self.temp.cleanup()

    def migrate(self):
        with DatabaseUnitOfWork(self.game) as uow:
            apply_dufang_share(uow)
            apply_platform_schema(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            apply_dufang_share_player(uow)

    def settle(self, operation="share", event_type="profit", amount=30, recipients=(("u1", "甲"), ("u2", "乙")), **kwargs):
        return self.repository.settle(
            operation_id=operation,
            source_id="source",
            event_type=event_type,
            event_title="福泽共享" if event_type == "profit" else "厄运共享",
            event_description="冻结事件描述",
            effect_amount=amount,
            bonus_percent=12,
            recipients=recipients,
            occurred_at="2026-07-14 07:00:00",
            **kwargs,
        )

    def stones(self):
        with DatabaseUnitOfWork(self.game) as uow:
            return {
                str(row["user_id"]): int(row["stone"])
                for row in uow.query_all("SELECT user_id,stone FROM user_xiuxian ORDER BY user_id")
            }

    def sharing_stats(self):
        with DatabaseUnitOfWork(self.player) as uow:
            return {
                str(row["user_id"]): tuple(int(row[name] or 0) for name in (
                    "shared_profit", "shared_loss", "received_profit", "received_loss"
                ))
                for row in uow.query_all(
                    "SELECT user_id,shared_profit,shared_loss,received_profit,received_loss "
                    "FROM unseal_data ORDER BY user_id"
                )
            }


    def _concurrent_settle(self, repository):
        return repository.settle(
            operation_id="race", source_id="source", event_type="profit", event_title="福泽共享",
            event_description="冻结事件描述", effect_amount=30, bonus_percent=12,
            recipients=(("u1", "甲"), ("u2", "乙")), occurred_at="now",
        )


    def _app_settle(self, app, operation, *, event_type="profit", amount=30, recipients=(("u1", "甲"), ("u2", "乙"))):
        return app.share_settle(
            operation_id=operation,
            user_id="source",
            event_type=event_type,
            title="福泽共享" if event_type == "profit" else "厄运共享",
            desc="冻结事件描述",
            effect_amount=amount,
            cost_bonus_percent=12,
            recipients=recipients,
            settled_at="now",
        )


if __name__ == "__main__":
    unittest.main()
