import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.sect.repository import SectRenameSqlRepository
from tests.test_db_backend import db_backend


class SectShopWriteContractTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO user_xiuxian(user_id,sect_id,sect_contribution) VALUES ('u', 1, 100)")
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO sects(sect_id,sect_materials,closed) VALUES (1, 100, 0)")
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"


            )
        self.repository = SectRenameSqlRepository(self.database)

    def tearDown(self):
        self.temp_dir.cleanup()

    def rows(self, sql):
        with db_backend.connection(self.database) as conn:
            return [tuple(row) for row in conn.execute(sql)]

    def purchase(self, operation_id="op-1"):
        return self.repository.purchase(
            operation_id, "u", 1, 9, "丹药", "丹药", 2, 10, 5, 0, 99,
            week_key="2026-W47",
        )

    def assert_rolled_back(self, result, reason, subject):
        self.assertEqual(
            (result["status"], result["reason"], result["subject"]),
            ("state_changed", reason, subject),
        )
        self.assertEqual(self.rows("SELECT sect_contribution,sect_materials FROM user_xiuxian JOIN sects ON sects.sect_id=1"), [(100, 100)])
        self.assertEqual(self.rows("SELECT goods_num,bind_num FROM back"), [])
        self.assertEqual(self.rows("SELECT quantity FROM sect_shop_weekly_purchases"), [])
        self.assertEqual(self.rows("SELECT operation_id FROM sect_shop_purchase_operations"), [])


    def test_operation_conflict_keeps_actor_subject(self):
        self.assertEqual(self.purchase()["status"], "applied")
        conflict = self.repository.purchase(
            "op-1", "u", 1, 9, "丹药", "丹药", 3, 10, 5, 0, 99,
            week_key="2026-W47",
        )
        self.assertEqual((conflict["status"], conflict["reason"], conflict["subject"]), ("state_changed", "operation_conflict", "actor"))


if __name__ == "__main__":
    unittest.main()
