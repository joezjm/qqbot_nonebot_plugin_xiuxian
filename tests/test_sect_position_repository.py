import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.sect.repository import SectRenameSqlRepository
from tests.test_db_backend import db_backend
class SectPositionRepositoryTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.db=Path(self.t.name)/'s.db'
  with db_backend.transaction(self.db) as c:
   c.execute("SELECT 1");c.execute("INSERT INTO user_xiuxian(user_id,sect_id,sect_position,user_name) VALUES('elder',1,2,'长老')");c.execute("INSERT INTO user_xiuxian(user_id,sect_id,sect_position,user_name) VALUES('member',1,5,'成员')");c.execute("SELECT 1")
  self.r=SectRenameSqlRepository(self.db)
 def tearDown(self):self.t.cleanup()
 def test_change_duplicate_and_invalid_rank(self):
  a=self.r.change_position('x','elder','member',4,{4:2,5:3},manager_max_position=2);b=self.r.change_position('x','elder','member',4,{4:2,5:3},manager_max_position=2);c=self.r.change_position('y','member','elder',4,{4:2,5:3},manager_max_position=2);self.assertEqual(('changed','duplicate','actor_not_manager'),(a['status'],b['status'],c['status']))

 def test_changed_operation_payload_is_conflict(self):
  self.assertEqual('changed', self.r.change_position('x','elder','member',4,{4:2,5:3},manager_max_position=2)['status'])
  result=self.r.change_position('x','elder','member',5,{4:2,5:3},manager_max_position=2)
  self.assertEqual(('operation_conflict','operation_conflict','actor'),(result['status'],result['reason'],result['subject']))


if __name__=='__main__':unittest.main()
