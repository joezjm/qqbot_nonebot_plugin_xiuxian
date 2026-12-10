import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.admin.transaction_service import (
    AdminItemDestroyService,
)
from tests.test_db_backend import db_backend


class AdminItemDestroyTransactionTests(unittest.TestCase):
    def test_admin_item_destroy_uses_feature_application(self):
        source = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py'
        text = source.read_text(encoding="utf-8")
        handler = text[text.index("async def hmll_"):text.index("@restate.handle")]
        assert "_destroy_admin_item(" in handler
        helper = text[text.index("def _destroy_admin_item("):text.index("def _grant_admin_accessory(")]
        assert "admin_asset_application.destroy_item(" in helper
        assert "_admin_item_destroy_service().destroy(" not in helper
    def test_admin_facade_defers_item_destroy_service_construction(self):
        from nonebot_plugin_xiuxian_2.features.admin.presentation import admin_commands as xiuxian_admin

        self.assertIsNone(xiuxian_admin._admin_item_destroy_service_instance)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute("INSERT INTO user_xiuxian(user_id) VALUES('u')")
            conn.execute("INSERT INTO back(user_id,goods_id,goods_name,goods_type,goods_num,create_time,update_time,bind_num) VALUES('u',10,'丹药','丹药',5,'','',4)")
        self.service = AdminItemDestroyService(self.database)

    def tearDown(self):
        self.temp.cleanup()

    def destroy(self, operation="op", **changes):
        values = dict(
            operation_id=operation,
            operator_id="admin",
            user_id="u",
            item_id=10,
            item_name="丹药",
            item_type="丹药",
            quantity=2,
            expected_quantity=5,
            target_name="道友",
        )
        values.update(changes)
        return self.service.destroy(**values)


    def test_production_entry_uses_service_for_target_and_self_only(self):
        source = (
            (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py'
        ).read_text(encoding="utf-8")
        self.assertEqual(source.count("_destroy_admin_item("), 3)
        self.assertEqual(source.count("admin_asset_application.destroy_item("), 1)
        self.assertGreaterEqual(source.count("_destroy_admin_accessory("), 3)


if __name__ == "__main__":
    unittest.main()
