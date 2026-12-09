"""虚神界统计列契约：`虚神界闭关` / `投影虚神界` 在真实 schema 上必须可用。

两个迁移后仓储此前都依赖
``CREATE TABLE IF NOT EXISTS statistics(user_id TEXT PRIMARY KEY, "<列>" INTEGER DEFAULT 0)``
把业务列内联进建表语句。但 ``statistics`` 早已被 base/training/auction/boss 等迁移以
``CREATE TABLE IF NOT EXISTS statistics(user_id TEXT PRIMARY KEY)`` 建好，
``IF NOT EXISTS`` 分支是 no-op，内联列永远不会被创建。于是在真实库上：

* ``ImpartClosingEnterSqlRepository.enter()`` ->
  ``OperationalError: no such column: 虚神界闭关次数``
* ``ImpartProjectJoinSqlRepository.join()`` ->
  ``OperationalError: table statistics has no column named 虚神界投影次数``

两个 handler 在调用处都没有 try/except，异常直接冒泡 —— 玩家收不到任何回复。

本套件刻意用**生产形态**的 ``statistics``（只有 ``user_id``，绝不内联目标列），
而不是自建带目标列的表，这样回归一旦复现就会失败。
"""

from __future__ import annotations

import ast
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.impart_pk.closing_enter_repository import (
    ImpartClosingEnterSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.impart_pk.migrations import (
    apply_impart_pk_impart_statistics,
    apply_impart_pk_operations,
    apply_impart_pk_player_operations,
)
from nonebot_plugin_xiuxian_2.features.impart_pk.project_join_repository import (
    ImpartProjectJoinSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.impart_pk.statistics_columns import (
    ensure_statistics_column,
    increment_statistics,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

CLOSING_FIELD = "虚神界闭关次数"
PROJECT_FIELD = "虚神界投影次数"


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        root = Path(self._temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        # 生产形态：statistics 只有 user_id（base/training/auction/boss 迁移建的形状）。
        with DatabaseUnitOfWork(str(self.player), immediate=True) as uow:
            uow.execute("DELETE FROM statistics WHERE user_id='u1'")
        with DatabaseUnitOfWork(str(self.game), immediate=True) as uow:
            uow.execute(
                "SELECT 1"

            )
            uow.execute(
                "SELECT 1"

            )
            self._player(uow, "u1", "天灵根")
            self._player(uow, "u2", "伪灵根")
            uow.execute("INSERT INTO user_xiuxian(id,user_id,user_name,stone,root_type,level)"
                        " VALUES(3,'u3','丙',100,'天灵根',10)")
            uow.execute("INSERT INTO user_cd(user_id,type,create_time) VALUES('u3',0,'2026-10-30 00:00:00')")
        # 回执/投影表由启动迁移创建；请求路径只校验 schema。
        with DatabaseUnitOfWork(str(self.game), immediate=True) as uow:
            apply_impart_pk_operations(uow)
        with DatabaseUnitOfWork(str(self.player), immediate=True) as uow:
            apply_impart_pk_player_operations(uow)
            apply_impart_pk_impart_statistics(uow)

    def tearDown(self) -> None:
        self._temp.cleanup()

    @staticmethod
    def _player(uow, user_id: str, root: str) -> None:
        uow.execute(
            "INSERT INTO user_xiuxian(id,user_id,user_name,stone,root_type,level)"
            " VALUES(?,?,?,100,?,10)",
            (9 if user_id == "u2" else 1, user_id, user_id, root),
        )
        uow.execute(
            "INSERT INTO user_cd(user_id,type,create_time) VALUES(?,0,'2026-10-30 00:00:00')",
            (user_id,),
        )

    # -- helpers ---------------------------------------------------------
    def stat(self, field=CLOSING_FIELD, user_id="u1"):
        with mysql_client.connect(self.player) as conn:
            try:
                row = conn.execute(
                    f'SELECT "{field}" FROM statistics WHERE user_id=?', (user_id,)
                ).fetchone()
            except mysql_client.OperationalError:
                return "__no_column__"
        return None if row is None else row[0]

    def columns(self):
        with mysql_client.connect(self.player) as conn:
            return {r[1] for r in conn.execute("PRAGMA table_info(statistics)")}

    def closing(self) -> ImpartClosingEnterSqlRepository:
        return ImpartClosingEnterSqlRepository(str(self.game), str(self.player))

    def project(self, capacity: int = 40) -> ImpartProjectJoinSqlRepository:
        return ImpartProjectJoinSqlRepository(str(self.player), capacity)

    def reset_cd(self, user_id="u1") -> None:
        with DatabaseUnitOfWork(str(self.game), immediate=True) as uow:
            uow.execute("UPDATE user_cd SET type=0 WHERE user_id=?", (user_id,))

    def set_root(self, user_id: str, root: str) -> None:
        with DatabaseUnitOfWork(str(self.game), immediate=True) as uow:
            uow.execute("UPDATE user_xiuxian SET root_type=? WHERE user_id=?", (root, user_id))


class ClosingEnterStatisticsTests(_Base):
    """`虚神界闭关` —— 此前 100% 抛 OperationalError。"""


class ProjectJoinStatisticsTests(_Base):
    """`投影虚神界` —— 此前 100% 抛 'no column named 虚神界投影次数'。"""


class StatisticsColumnHelperTests(_Base):
    """共享兜底函数本身。"""


class HandlerSourceContractTests(unittest.TestCase):
    """两条命令仍然注册，且调用点仍指向修好的仓储路径。"""

    def test_matchers_and_call_sites(self) -> None:
        path = (
            (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/impart_pk/presentation/impart_pk_commands.py'
        )
        source = path.read_text(encoding="utf-8")
        self.assertIn('on_command("虚神界闭关"', source)
        self.assertIn('on_command("投影虚神界"', source)
        self.assertIn("impart_pk_application.closing_enter(", source)
        self.assertIn("impart_pk_application.project_join(", source)


if __name__ == "__main__":
    unittest.main()
