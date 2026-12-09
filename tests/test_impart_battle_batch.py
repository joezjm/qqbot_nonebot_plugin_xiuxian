from __future__ import annotations
import tempfile
import unittest
import importlib
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.impart_pk.transaction_service import ImpartBattleBatchService
from nonebot_plugin_xiuxian_2.features.impart.migrations import apply_impart_exact_crystal_balances
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


def test_impart_facade_defers_battle_batch_service_construction():
    impart = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.impart_pk.presentation.impart_pk_commands"
    )
    assert impart._impart_battle_batch_service_instance is None


def test_impart_battle_handler_uses_lazy_dual_database_service():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/impart_pk/presentation/impart_pk_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("async def impart_pk_now_"):source.index("async def impart_pk_exp_")]
    assert "_impart_battle_batch_service().get_pk_num(" in handler
    assert "impart_pk_application.battle_settle(" in handler
    assert "_run_impart_pk_action(" not in handler
    assert "_impart_battle_batch_service().settle(" not in handler
    assert "xu_world.del_xu_world(" not in handler
    assert "_impart_battle_batch_service_instance = None" in source
    assert "def _impart_battle_batch_service(" in source
    assert "get_paths().impart_db, get_paths().player_db" in source
    assert "impart_battle_batch_service.settle(" not in handler

class ImpartBattleBatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); root=Path(self.tmp.name); self.impart,self.player=root/"impart.db",root/"player.db"
        with db_backend.transaction(self.impart) as c:
            c.execute("SELECT 1"); c.execute("INSERT INTO xiuxian_impart VALUES(%s,%s),(%s,%s)",( "a",0,"b",5))
        with DatabaseUnitOfWork(self.impart) as uow:
            apply_impart_exact_crystal_balances(uow)
        self.service=ImpartBattleBatchService(self.impart,self.player); self.assertEqual(7,self.service.get_pk_num("a",7)); self.assertEqual(6,self.service.get_pk_num("b",6))
    def tearDown(self): self.tmp.cleanup()
    def state(self):
        with db_backend.connection(self.impart) as c: stones=tuple(r[0] for r in c.execute("SELECT stone_num FROM xiuxian_impart ORDER BY user_id").fetchall())
        with db_backend.connection(self.player) as c: pk=tuple(tuple(r) for r in c.execute("SELECT user_id,pk_num,win_num FROM impart_pk_state ORDER BY user_id").fetchall())
        return stones,pk


if __name__ == "__main__": unittest.main()
