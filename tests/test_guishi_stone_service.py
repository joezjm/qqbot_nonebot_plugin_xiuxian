from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.compatibility.legacy_guishi_stone import (
    LegacyGuishiStoneService as GuishiStoneService,
)
from nonebot_plugin_xiuxian_2.features.trade.repository import LegacyTradeFeatureRepository
from nonebot_plugin_xiuxian_2.features.trade.migrations import (
    apply_trade_guishi_deposit,
    apply_trade_guishi_schema,
    apply_trade_guishi_withdraw,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


def test_trade_facade_has_no_guishi_stone_service_getter():
    trade = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.trade.presentation.trade_commands"
    )
    assert not hasattr(trade, "_guishi_stone_service_instance")
    assert not hasattr(trade, "_guishi_stone_service")


def test_legacy_guishi_stone_shim_keeps_explicit_rollback_service():
    from nonebot_plugin_xiuxian_2.features.trade.guishi_stone_service import (
        GuishiStoneService as ShimService,
    )

    assert ShimService is GuishiStoneService


def test_guishi_stone_handlers_use_feature_repositories():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/trade/presentation/trade_commands.py'
    ).read_text(encoding="utf-8")
    start = source.index("async def guishi_deposit_")
    deposit_handler = source[start : source.index("@guishi_withdraw.handle", start)]
    assert "trade_application.guishi_deposit(" in deposit_handler
    assert "_guishi_stone_service().deposit(" not in deposit_handler
    assert "GuishiDepositSqlRepository.STORED_CAP" in deposit_handler
    assert "GuishiDepositSqlRepository.OP_AMOUNT_CAP" in deposit_handler
    withdraw_start = source.index("async def guishi_withdraw_")
    withdraw_handler = source[
        withdraw_start : source.index("@guishi_qiugou.handle", withdraw_start)
    ]
    assert "trade_application.guishi_withdraw(" in withdraw_handler
    assert "_guishi_stone_service().withdraw(" not in withdraw_handler
    assert "GuishiWithdrawSqlRepository.OP_AMOUNT_CAP" in withdraw_handler
    assert "_guishi_stone_service_instance" not in source
    assert "def _guishi_stone_service(" not in source
    assert "guishi_stone_service.withdraw(" not in source
    qiugou_start = source.index("async def guishi_qiugou_")
    qiugou_handler = source[
        qiugou_start : source.index("@guishi_cancel_qiugou.handle", qiugou_start)
    ]
    assert "trade_application.guishi_qiugou(" in qiugou_handler
    assert "xianshi_repository.create_guishi_qiugou_order(" not in qiugou_handler
    baitan_start = source.index("async def guishi_baitan_")
    baitan_handler = source[
        baitan_start : source.index("@guishi_shoutan.handle", baitan_start)
    ]
    assert "trade_application.guishi_baitan(" in baitan_handler
    assert "xianshi_repository.create_guishi_baitan_order(" not in baitan_handler
    cancel_qiugou_start = source.index("async def guishi_cancel_qiugou_")
    cancel_qiugou_handler = source[
        cancel_qiugou_start : source.index("@guishi_baitan.handle", cancel_qiugou_start)
    ]
    assert "trade_application.guishi_cancel_qiugou(" in cancel_qiugou_handler
    assert "xianshi_repository.clear_guishi_qiugou_order(" not in cancel_qiugou_handler
    assert "result.cancelled" in cancel_qiugou_handler
    assert "result.cleared" not in cancel_qiugou_handler
    shoutan_start = source.index("async def guishi_shoutan_")
    shoutan_handler = source[
        shoutan_start : source.index("@guishi_take_item.handle", shoutan_start)
    ]
    assert "trade_application.guishi_cancel_baitan(" in shoutan_handler
    assert "xianshi_repository.clear_expired_guishi_order(" not in shoutan_handler


class GuishiStoneServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.sqlite3"
        self.trade_database = root / "trade.sqlite3"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("user", 1000))
        with db_backend.transaction(self.trade_database) as conn:
            conn.execute(
                "SELECT 1"

            )
        with DatabaseUnitOfWork(self.game_database) as uow:
            apply_trade_guishi_deposit(uow)
            apply_trade_guishi_withdraw(uow)
        with DatabaseUnitOfWork(self.trade_database) as uow:
            apply_trade_guishi_schema(uow)
        self.service = GuishiStoneService(self.game_database, self.trade_database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def balances(self) -> tuple[int, int]:
        with db_backend.connection(self.game_database) as conn:
            player = conn.execute(
                "SELECT stone FROM user_xiuxian WHERE user_id=%s", ("user",)
            ).fetchone()[0]
        with db_backend.connection(self.trade_database) as conn:
            stored = conn.execute(
                "SELECT stored_stone FROM guishi_info WHERE user_id=%s", ("user",)
            ).fetchone()
        return int(player), int(stored[0]) if stored else 0

    def operation_count(self) -> int:
        with db_backend.connection(self.game_database) as conn:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=%s",
                ("guishi_stone_operations",),
            ).fetchone()
            if exists is None:
                return 0
            return int(
                conn.execute("SELECT COUNT(*) FROM guishi_stone_operations").fetchone()[0]
            )


if __name__ == "__main__":
    unittest.main()
