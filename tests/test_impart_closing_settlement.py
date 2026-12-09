from __future__ import annotations
import tempfile
import unittest
import importlib
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.impart_pk.transaction_service import ImpartClosingSettlementService
from tests.test_db_backend import db_backend


def test_impart_facade_defers_closing_settlement_service_construction():
    impart = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.impart_pk.presentation.impart_pk_commands"
    )
    assert impart._impart_closing_settlement_service_instance is None


def test_impart_closing_handler_uses_lazy_three_database_service():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/impart_pk/presentation/impart_pk_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("async def impart_pk_out_closing_"):]
    assert "impart_pk_application.closing_settle(" in handler
    assert "_run_impart_pk_action(" not in handler
    assert "_impart_closing_settlement_service().settle(" not in handler
    assert "_impart_closing_settlement_service_instance = None" in source
    assert "def _impart_closing_settlement_service(" in source
    assert "get_paths().game_db, get_paths().impart_db, get_paths().player_db" in source
    assert "impart_closing_settlement_service.settle(" not in handler

class ImpartClosingSettlementTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); root=Path(self.tmp.name)
        self.game,self.impart,self.player=root/"game.db",root/"impart.db",root/"player.db"
        with db_backend.transaction(self.game) as c:
            c.execute("SELECT 1")
            c.execute("SELECT 1")
            c.execute("INSERT INTO user_xiuxian VALUES(%s,%s,%s,%s,%s,%s)",( "u",100,1,2,3,4)); c.execute("INSERT INTO user_cd VALUES(%s,%s,%s,%s)",( "u",4,"start",None))
        with db_backend.transaction(self.impart) as c:
            c.execute("SELECT 1"); c.execute("INSERT INTO xiuxian_impart VALUES(%s,%s)",( "u",30))
        self.service=ImpartClosingSettlementService(self.game,self.impart,self.player)
    def tearDown(self): self.tmp.cleanup()
    def state(self):
        with db_backend.connection(self.game) as c: user=tuple(c.execute("SELECT exp,hp,mp,atk,power FROM user_xiuxian").fetchone()); cd=tuple(c.execute("SELECT type,create_time FROM user_cd").fetchone())
        with db_backend.connection(self.impart) as c: day=c.execute("SELECT exp_day FROM xiuxian_impart").fetchone()[0]
        return user,cd,day
if __name__ == "__main__": unittest.main()
