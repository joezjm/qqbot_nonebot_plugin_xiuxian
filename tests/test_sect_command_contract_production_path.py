"""Production-shaped evidence for the 宗门 command contract (搜寻/创建/加入/传位/任务).

Every defect pinned here needed the REAL legacy table shape (``sects`` carries
``mainbuff``/``secbuff`` and has **no** ``sect_mainbuff``/``sect_secbuff``), the
REAL ``SectApplication`` and the real feature repositories:

* ``xiuxian_sect`` called ``SectApplication.apply_buff_search(..., owner_position=...)``
  while the method accepted no such keyword -> ``TypeError`` on every 搜寻.
* ``SectBuffSearchSqlRepository`` wrote a nonexistent ``sect_mainbuff``/
  ``sect_secbuff`` column.  legacy engine resolves an unknown identifier in a SELECT
  list to a string literal (silent wrong read) but raises ``OperationalError``
  on UPDATE, so the whole command died.
* ``SectBuffSearchSqlRepository`` compared the actor's ``sect_position`` against
  a hard-coded 0, so a configured owner position other than 0 was always denied.
* ``SectMutationResult.applied`` omitted the real success statuses
  ``applied``/``charged``/``created``/``opened``/``transferred``/``settled``, so
  six commands rendered a *successful* mutation as a failure and told the
  player to retry.
* The 宗主传位 handler read ``result.succeeded`` on that dict-backed result,
  raising ``AttributeError`` before the success branch.

The pre-existing tests hand-built a table carrying ``sect_mainbuff`` and asserted
against it, so all of the above stayed green locally.
"""

from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.application import (
    SectApplication,
    SectMutationResult,
)
from nonebot_plugin_xiuxian_2.features.sect.buff_search_repository import (
    SectBuffSearchSqlRepository,
)
from tests.test_db_backend import db_backend

# Authoritative legacy column sets: base DDL from xiuxian2_handle plus the
# ALTER list in XiuConfig().sql_user_xiuxian / sql_sects / sql_buff / sql_back.
SECTS_DDL = (
    "SELECT 1"


)
USER_XIUXIAN_DDL = (
    "SELECT 1"


)
BUFFINFO_DDL = (
    "CREATE TABLE BuffInfo ("
    "id INTEGER PRIMARY KEY, user_id TEXT, main_buff INTEGER, sec_buff INTEGER)"
)
BACK_DDL = (
    "SELECT 1"


)

# Statuses the sect repositories emit to mean "the mutation happened".
SUCCESS_STATUSES = (
    "applied",
    "charged",
    "created",
    "opened",
    "transferred",
    "settled",
    "claimed",
    "closed",
    "disbanded",
    "granted",
    "inherited",
    "upgraded",
    "duplicate",
)
# Statuses that must NEVER be reported as success.
FAILURE_STATUSES = (
    "not_owner",
    "stone_insufficient",
    "materials_insufficient",
    "scale_insufficient",
    "state_changed",
    "sect_changed",
    "name_exists",
    "already_member",
    "task_missing",
    "task_snapshot_changed",
    "higher_priority",
    "ineligible",
    "target_missing",
    "target_not_member",
    "self_transfer",
    "membership_changed",
    "user_missing",
    "sect_missing",
    "actor_missing",
    "invalid_buff_type",
    "daily_limit",
    "schema_missing",
)


class SectCommandContractProductionPathTests(unittest.TestCase):
    """Drive the affected sect commands the way the bot handlers drive them."""

    def build(
        self,
        temp: str,
        *,
        owner_position: int = 0,
        caller_position: int = 0,
        caller: str = "outsider",
        sect_open: int = 1,
        sect_closed: int = 0,
        used_stone: int = 100000,
        materials: int = 50000,
        mainbuff: str = "[]",
        secbuff: str = "[]",
    ) -> Path:
        database = Path(temp) / "sect-contract.sqlite3"
        with db_backend.transaction(database) as conn:
            conn.execute(SECTS_DDL)
            conn.execute(USER_XIUXIAN_DDL)
            conn.execute(BUFFINFO_DDL)
            conn.execute(BACK_DDL)
            conn.execute(
                "INSERT INTO sects(sect_id,sect_name,sect_owner,sect_scale,sect_used_stone,"
                "sect_materials,mainbuff,secbuff,join_open,closed,elixir_room_level) "
                "VALUES(1,'测试宗','founder',5,?,?,?,?,?,?,1)",
                (used_stone, materials, mainbuff, secbuff, sect_open, sect_closed),
            )
            conn.execute(
                "INSERT INTO user_xiuxian(id,user_id,user_name,sect_id,sect_position,stone,hp,mp) "
                "VALUES(1,'founder','宗主',1,?,500000,500000,500000)",
                (owner_position,),
            )
            if caller != "founder":
                conn.execute(
                    "INSERT INTO user_xiuxian(id,user_id,user_name,sect_id,sect_position,stone,hp,mp) "
                    "VALUES(2,?,?,1,?,500000,500000,500000)",
                    (caller, "道友", caller_position),
                )
            else:
                # caller IS the founder: align its position with the configured one.
                conn.execute(
                    "UPDATE user_xiuxian SET sect_position=? WHERE user_id='founder'",
                    (caller_position,),
                )
            conn.execute(
                "INSERT INTO user_xiuxian(id,user_id,user_name,sect_id,sect_position,stone,hp,mp) "
                "VALUES(3,'loose_cultivator','散修',NULL,99,500000,500000,500000)"
            )
            conn.execute("INSERT INTO BuffInfo(id,user_id,main_buff,sec_buff) VALUES(2,?,0,0)", (caller,))
        # Real task tables, created by the feature's own migration functions.
        self._apply_task_schema(database)
        return database

    @staticmethod
    def _apply_task_schema(database: Path) -> None:
        from nonebot_plugin_xiuxian_2.features.sect.migrations import (
            apply_sect_operations,
            apply_sect_task_claim_operations,
            apply_sect_task_settlement_operations,
            apply_sect_task_weekly_event_status,
            apply_sect_task_state,
        )
        from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

        with DatabaseUnitOfWork(str(database)) as uow:
            apply_sect_task_state(uow)
            apply_sect_task_claim_operations(uow)
            apply_sect_task_settlement_operations(uow)
            apply_sect_task_weekly_event_status(uow)
            # `sect.019` owns the command receipt ledgers; the request path only verifies.
            apply_sect_operations(uow)

    def value(self, database: Path, sql: str, params=()):
        with db_backend.connection(database) as conn:
            row = conn.execute(sql, params).fetchone()
        return None if row is None else tuple(row)

    def columns(self, database: Path, table: str) -> set[str]:
        with db_backend.connection(database) as conn:
            return {str(row[1]) for row in conn.execute(f'PRAGMA table_info("{table}")')}

    # ------------------------------------------------------------------ shape

    def test_repository_source_has_no_bogus_column_names(self) -> None:
        import ast

        path = (
            Path(__file__).resolve().parents[1]
            / "nonebot_plugin_xiuxian_2"
            / "features"
            / "sect"
            / "buff_search_repository.py"
        )
        tree = ast.parse(path.read_text(encoding="utf-8"))
        # Compare against executable string literals only, so prose comments may
        # still name the historical defect.
        literals = {
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        }
        self.assertNotIn("sect_mainbuff", literals)
        self.assertNotIn("sect_secbuff", literals)
        self.assertIn("mainbuff", literals)
        self.assertIn("secbuff", literals)


    # --------------------------------------------------------- success set
    def test_success_set_covers_every_real_success_status(self) -> None:
        for status in SUCCESS_STATUSES:
            with self.subTest(status=status):
                self.assertTrue(SectMutationResult({"status": status}).applied)

    def test_success_set_never_includes_a_failure_status(self) -> None:
        for status in FAILURE_STATUSES:
            with self.subTest(status=status):
                self.assertFalse(SectMutationResult({"status": status}).applied)

    # ------------------------------------------------------------ 功法搜寻


    # -------------------------------------------------- honour owner_position


    # ------------------------------------------------------- 创建/改名/加入


    # ------------------------------------------------------------ 宗主传位


    # ---------------------------------------------------------- 任务结算


    # ------------------------------------------------------ handler contract
    def test_handler_source_contract(self) -> None:
        source = (
            (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/sect/presentation/sect_commands.py'
        ).read_text(encoding="utf-8")
        # 宗主传位 gates on the dict-backed result's real predicate.
        self.assertIn("if result.applied:", source)
        self.assertNotIn("if result.succeeded:", source)
        # Both 搜寻 handlers pass owner_position through, right after the
        # buff_search operation id.
        search_calls = [
            block
            for block in source.split("apply_buff_search(")[1:]
            if "]" in block
        ]
        self.assertEqual(len(search_calls), 2)
        for block in search_calls:
            call_text = block.split("if not result.applied:")[0]
            self.assertIn("owner_position=owner_position", call_text)
