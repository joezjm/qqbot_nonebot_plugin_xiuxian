import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.sect.buff_search_repository import SectBuffSearchSqlRepository
from tests.test_db_backend import db_backend
from tests.sect_fixtures import migrate_sect

class SectBuffSearchRepositoryTests(unittest.TestCase):
    def _snapshot(self, db):
        with db_backend.connection(db) as c:
            sect = tuple(c.execute(
                'SELECT mainbuff,secbuff,sect_used_stone,sect_materials FROM sects'
            ).fetchone())
            receipt = c.execute('SELECT COUNT(*) FROM sect_buff_search_operations').fetchone()[0]
            effect = c.execute('SELECT COUNT(*) FROM isolated_effect').fetchone()[0]
        return sect, receipt, effect


