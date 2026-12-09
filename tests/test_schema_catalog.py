from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.base.schema_catalog import (
    sqlite_table_columns,
    sqlite_table_names,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import (
    process_read_cache,
)


class SchemaCatalogTests(unittest.TestCase):
    def setUp(self):
        process_read_cache.clear()
        self.addCleanup(process_read_cache.clear)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def _database(self, name, definition):
        database = self.root / name
        with DatabaseUnitOfWork(database) as uow:
            uow.execute(definition)
        return database


if __name__ == "__main__":
    unittest.main()
