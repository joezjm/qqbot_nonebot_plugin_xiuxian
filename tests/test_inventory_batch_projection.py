from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.inventory import read_inventory_rows


class InventoryBatchProjectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "inventory.db"

    def seed(self, uow, affinity="INTEGER", index=None, bind=True):
        extra = ",bind_num" if bind else ""
        uow.execute("DROP TABLE back")
        if index is not None:
            uow.execute(f"CREATE {index} INDEX inventory_key ON back(user_id,goods_id)")
        rows = [("u", "01", "first", "pill", 7), ("u", 2, None, None, None),
                ("other", 1, "other", "pill", 999)]
        if index != "UNIQUE":
            rows.append(("u", 1, "last", "pill", 8))
        placeholders = "?,?,?,?,?,?" if bind else "?,?,?,?,?"
        for row in rows:
            uow.execute(f"INSERT INTO back VALUES({placeholders})", row + (None,) if bind else row)


    def test_empty_is_zero_io_and_projection_is_controlled(self):
        with DatabaseUnitOfWork(self.database) as uow, patch.object(uow, "query_all") as query:
            self.assertEqual(read_inventory_rows(uow, "u", []), [])
            query.assert_not_called()
            with self.assertRaises(ValueError):
                read_inventory_rows(uow, "u", [1], projection="goods_num FROM secrets")
            query.assert_not_called()


if __name__ == "__main__":
    unittest.main()
