from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.transaction_service import (
    PillFusionService,
)
from tests.test_db_backend import db_backend


def test_breakthrough_facade_defers_pill_fusion_service_construction():
    breakthrough = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.base.presentation.breakthrough_tribulation"
    )
    assert breakthrough._pill_fusion_service_instance is None


def test_fusion_production_uses_feature_application():
    source = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/fusion/presentation/fusion_commands.py'
    text = source.read_text(encoding="utf-8")
    assert "fusion_application.execute(" in text or "fusion_application.apply(" in text
    assert "_fusion_service().apply(" not in text


class PillFusionServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "pill-fusion.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO back VALUES (%s, %s, %s, %s, %s, %s)",
                ("user", 1999, "渡厄丹", "丹药", 8, 5),
            )
        self.service = PillFusionService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def inventory(self, goods_id: int):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(
                "SELECT goods_num, bind_num FROM back WHERE user_id=%s AND goods_id=%s",
                ("user", goods_id),
            ).fetchone()
        return None if row is None else tuple(map(int, row))

    def operation_count(self) -> int:
        with db_backend.connection(self.database) as conn:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=%s",
                ("pill_fusion_operations",),
            ).fetchone()
            if not exists:
                return 0
            return int(conn.execute("SELECT COUNT(*) FROM pill_fusion_operations").fetchone()[0])

    def fuse(self, operation_id: str, quantity: int, successful: bool):
        return self.service.apply(
            operation_id,
            "user",
            1999,
            quantity,
            1996,
            "天命丹",
            "丹药",
            successful=successful,
            max_goods_num=1000,
        )


if __name__ == "__main__":
    unittest.main()
