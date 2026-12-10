from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, Migration, MigrationRunner
from nonebot_plugin_xiuxian_2.features.impart.migrations import (
    IMPART_DUPLICATE_ARCHIVE_TABLE,
    apply_impart_duplicate_row_reconciliation,
    restore_impart_duplicate_archive,
)


def reconciliation_runner(*, fail_after: bool = False) -> MigrationRunner:
    migrations = [
        Migration(
            "impart.012",
            "impart_duplicate_row_reconciliation",
            apply_impart_duplicate_row_reconciliation,
        )
    ]
    if fail_after:
        def fail(_uow):
            raise RuntimeError("injected startup migration failure")

        migrations.append(Migration("impart.013", "injected_failure", fail))
    return MigrationRunner(migrations)


class ImpartDuplicateReconciliationTests(unittest.TestCase):
    def _database(self, root: Path) -> Path:
        return root / "impart.db"

    def _seed_legacy_rows(self, database: Path) -> tuple[str, list[tuple]]:
        with DatabaseUnitOfWork(database) as uow:
            uow.execute(
                "SELECT 1"
            )
            for rowid, user_id, stone_num, note in (
                (159, "actor", 670, "effective"),
                (619, "actor", 460, "older-copy"),
                (622, "actor", 310, "newer-copy"),
                (710, None, 3, "anonymous-null-a"),
                (711, None, 4, "anonymous-null-b"),
                (712, "", 5, "anonymous-empty-a"),
                (713, "   ", 6, "anonymous-empty-b"),
            ):
                uow.execute(
                    "INSERT INTO xiuxian_impart(rowid,user_id,stone_num,note) "
                    "VALUES(?,?,?,?)",
                    (rowid, user_id, stone_num, note),
                )
            schema = str(
                uow.query_one(
                    "SELECT sql FROM sqlite_master WHERE type='table' AND name='xiuxian_impart'"
                )["sql"]
            )
            rows = [
                (row["row_id"], row["user_id"], row["stone_num"], row["note"])
                for row in uow.query_all(
                    "SELECT rowid AS row_id,user_id,stone_num,note "
                    "FROM xiuxian_impart ORDER BY rowid"
                )
            ]
        return schema, rows

    def _source_snapshot(self, database: Path) -> tuple[str, list[tuple]]:
        with DatabaseUnitOfWork(database, read_only=True) as uow:
            schema_row = uow.query_one(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='xiuxian_impart'"
            )
            schema = str(schema_row["sql"])
            rows = [
                (row["row_id"], row["user_id"], row["stone_num"], row["note"])
                for row in uow.query_all(
                    "SELECT rowid AS row_id,user_id,stone_num,note "
                    "FROM xiuxian_impart ORDER BY rowid"
                )
            ]
        return schema, rows

    def _apply(self, database: Path, runner: MigrationRunner | None = None) -> None:
        with DatabaseUnitOfWork(database, immediate=True) as uow:
            (runner or reconciliation_runner()).apply(uow)


    def test_generated_columns_are_archived_and_compared(self):
        for storage in ("STORED", "VIRTUAL"):
            with self.subTest(storage=storage), tempfile.TemporaryDirectory() as temp:
                database = self._database(Path(temp))
                with DatabaseUnitOfWork(database) as uow:
                    uow.execute(
                        "SELECT 1"


                        + storage
                        + ")"
                    )
                    uow.execute(
                        "INSERT INTO xiuxian_impart(user_id,stone_num) "
                        "VALUES('actor',670),('actor',460)"
                    )

                self._apply(database)
                with DatabaseUnitOfWork(database, read_only=True) as uow:
                    active = uow.query_one("SELECT rowid,display_key FROM xiuxian_impart")
                    archived = uow.query_one(
                        f'SELECT display_key,"__xiuxian_archive_conflicting_fields" '
                        f'FROM "{IMPART_DUPLICATE_ARCHIVE_TABLE}"'
                    )
                self.assertEqual((active["rowid"], active["display_key"]), (1, "actor:670"))
                self.assertEqual(archived["display_key"], "actor:460")
                self.assertIn("display_key", archived["__xiuxian_archive_conflicting_fields"])

    def test_reserved_archive_columns_are_rejected_even_when_generated(self):
        declarations = (
            '"__xiuxian_archive_source_rowid" TEXT',
            '"__xiuxian_archive_source_rowid" TEXT GENERATED ALWAYS AS (user_id) STORED',
        )
        for declaration in declarations:
            with self.subTest(declaration=declaration), tempfile.TemporaryDirectory() as temp:
                database = self._database(Path(temp))
                with DatabaseUnitOfWork(database) as uow:
                    uow.execute(
                        "SELECT 1"
                        + declaration
                        + ")"
                    )
                    uow.execute(
                        "INSERT INTO xiuxian_impart(user_id,stone_num,note) "
                        "VALUES('actor',670,'first'),('actor',460,'second')"
                    )
                before = self._source_snapshot(database)
                with self.assertRaisesRegex(RuntimeError, "reserved archive columns"):
                    self._apply(database)
                self.assertEqual(self._source_snapshot(database), before)
                with DatabaseUnitOfWork(database, read_only=True) as uow:
                    self.assertIsNone(
                        uow.query_one(
                            "SELECT 1 FROM sqlite_master WHERE type='table' "
                            "AND name=?",
                            (IMPART_DUPLICATE_ARCHIVE_TABLE,),
                        )
                    )
                    self.assertIsNone(
                        uow.query_one(
                            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
                        )
                    )


if __name__ == "__main__":
    unittest.main()
