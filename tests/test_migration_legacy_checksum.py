"""A checksum recorded by another published release is accepted only when listed."""

from __future__ import annotations

import unittest
import unittest.mock
from datetime import datetime
from typing import Any

from nonebot_plugin_xiuxian_2.infrastructure.database.migrations import LEGACY_CHECKSUMS, Migration, MigrationRunner
from nonebot_plugin_xiuxian_2.plugin import build_migrations


def apply_first(uow: Any) -> None:
    uow.log.append("first")


def apply_second(uow: Any) -> None:
    uow.log.append("second")


class _UnitOfWork:
    """``schema_migrations`` in memory, with the statements a runner needs."""

    def __init__(self, rows: dict[str, str]) -> None:
        self.rows = rows
        self.log: list[str] = []
        self.writes = 0

    def execute(self, sql: str, params: Any = ()) -> None:
        self.writes += 1
        if sql.lstrip().startswith("INSERT INTO schema_migrations"):
            self.rows[params[0]] = params[2]

    def query_all(self, sql: str, params: Any = ()) -> list[dict[str, str]]:
        if "version, checksum" in sql or "SELECT * FROM schema_migrations" in sql:
            return [{"version": version, "checksum": checksum} for version, checksum in self.rows.items()]
        return [{"version": version} for version in self.rows]

    def query_one(self, sql: str, params: Any = ()) -> dict[str, int]:
        return {"present": 1}  # the metadata table already exists in these cases


def _runner() -> MigrationRunner:
    return MigrationRunner(
        (
            Migration("a.001", "first", apply_first),
            Migration("b.002", "second", apply_second),
        ),
        clock=datetime,  # only ``now()`` is called on it
    )


class LegacyChecksumTests(unittest.TestCase):
    def setUp(self) -> None:
        self.runner = _runner()
        self.first = self.runner.migrations[0]
        self.second = self.runner.migrations[1]

    def _with_legacy(self, version: str, checksum: str) -> None:
        patcher = unittest.mock.patch.dict(LEGACY_CHECKSUMS, {version: (checksum,)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_recorded_checksum_of_this_release_passes_without_writing(self) -> None:
        uow = _UnitOfWork({"a.001": self.first.checksum, "b.002": self.second.checksum})
        expected = {"a.001": self.first.checksum, "b.002": self.second.checksum}
        self.assertEqual([], self.runner.preview(uow))
        self.runner.validate_applied(uow)
        self.assertEqual([], self.runner.apply(uow))
        self.assertEqual(expected, uow.rows)
        self.assertEqual([], uow.log)  # nothing was re-applied

    def test_a_listed_checksum_of_another_release_is_accepted_and_left_as_recorded(self) -> None:
        other = "a" * 64
        self._with_legacy("a.001", other)
        uow = _UnitOfWork({"a.001": other})
        info = unittest.mock.patch("nonebot_plugin_xiuxian_2.infrastructure.database.migrations.logger.info")
        with info as report:
            self.assertEqual(["b.002"], self.runner.preview(uow))
            self.assertEqual(["b.002"], self.runner.apply(uow))
        self.assertEqual(["second"], uow.log)
        self.assertEqual(other, uow.rows["a.001"])
        # reported once per check, naming the migration
        self.assertEqual(2, report.call_count)
        self.assertTrue(all("a.001" in call.args[0] for call in report.call_args_list))

    def test_an_unlisted_checksum_is_still_rejected(self) -> None:
        self._with_legacy("a.001", "b" * 64)
        uow = _UnitOfWork({"a.001": "c" * 64})
        for step in (self.runner.preview, self.runner.validate_applied, self.runner.apply):
            with self.subTest(step.__name__), self.assertRaisesRegex(ValueError, "a.001"):
                step(uow)
        self.assertEqual([], uow.log)
        self.assertEqual(["c" * 64], list(uow.rows.values()))

    def test_a_listed_checksum_does_not_cover_another_version(self) -> None:
        other = "d" * 64
        self._with_legacy("a.001", other)
        uow = _UnitOfWork({"b.002": other})
        with self.assertRaisesRegex(ValueError, "b.002"):
            self.runner.validate_applied(uow)


class PublishedLegacyListTests(unittest.TestCase):
    def test_only_dungeon_009_is_listed_with_the_published_value(self) -> None:
        self.assertEqual(
            [
                "74db4e97178fb0636c3ee0c7cb65b67672695d0075c61da3a9f055caa42efd69",
            ],
            list(LEGACY_CHECKSUMS["dungeon.009"]),
        )
        self.assertEqual(["dungeon.009"], list(LEGACY_CHECKSUMS))

    def test_the_listed_value_is_not_this_release_checksum(self) -> None:
        migration = next(m for m in build_migrations() if m.version == "dungeon.009")
        self.assertTrue(migration.matches_checksum(LEGACY_CHECKSUMS["dungeon.009"][0]))
        self.assertNotEqual(LEGACY_CHECKSUMS["dungeon.009"][0], migration.checksum)


if __name__ == "__main__":
    unittest.main()
