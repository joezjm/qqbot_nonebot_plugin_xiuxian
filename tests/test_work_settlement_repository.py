import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.work.migrations import (
    apply_work_abort_cleanup,
    apply_work_offer_snapshots,
    apply_work_settlement_operations,
)
from nonebot_plugin_xiuxian_2.features.work.settlement_repository import WorkSettlementSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class WorkSettlementRepositoryTests(unittest.TestCase):
    @staticmethod
    def _failure_db(temp: str, *, with_reward: bool = False) -> Path:
        db = Path(temp) / "failure.db"
        with db_backend.transaction(db) as conn:
            conn.execute("DROP TRIGGER reject_work")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',90)")
            conn.execute("DROP TRIGGER reject_work")
            conn.execute("INSERT INTO user_cd VALUES('u',2,'2026-01-01','任务')")
            conn.execute("DROP TRIGGER reject_work")
            if with_reward:
                conn.execute("INSERT INTO back(user_id,goods_id,goods_name,goods_type,goods_num,bind_num) VALUES('u',1,'旧奖励','物品',2,0)")
        with DatabaseUnitOfWork(db) as uow:
            apply_work_offer_snapshots(uow)
            apply_work_abort_cleanup(uow)
            apply_work_settlement_operations(uow)
            uow.execute(
                "INSERT INTO work_active_snapshots(user_id,snapshot,updated_at) VALUES(?,?,?)",
                ("u", "{}", "now"),
            )
            uow.execute(
                "INSERT INTO work_offer_snapshots(user_id,snapshot,updated_at) VALUES(?,?,?)",
                ("u", "{}", "now"),
            )
        return db

    @staticmethod
    def _failure_state(db: Path) -> tuple[int, int, int, int, int]:
        with db_backend.connection(db) as conn:
            exp = int(conn.execute("SELECT exp FROM user_xiuxian WHERE user_id='u'").fetchone()[0])
            cd = int(conn.execute("SELECT type FROM user_cd WHERE user_id='u'").fetchone()[0])
            reward = int(conn.execute("SELECT COALESCE(goods_num,0) FROM back WHERE user_id='u' AND goods_id=1").fetchone()[0] or 0) if conn.execute("SELECT 1 FROM back WHERE user_id='u' AND goods_id=1").fetchone() else 0
            active = int(conn.execute("SELECT COUNT(*) FROM work_active_snapshots WHERE user_id='u'").fetchone()[0])
            offer = int(conn.execute("SELECT COUNT(*) FROM work_offer_snapshots WHERE user_id='u'").fetchone()[0])
            return exp, cd, reward, active, offer


