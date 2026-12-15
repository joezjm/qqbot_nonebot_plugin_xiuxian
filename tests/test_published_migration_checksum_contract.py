from __future__ import annotations

import hashlib
import inspect
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.accessory_package import attached_migrations
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, Migration, MigrationRunner
from nonebot_plugin_xiuxian_2.plugin import build_migrations


_CHECKSUM_FIXTURE = Path(__file__).parent / "fixtures" / "published_migration_checksums_v1_3_5.json"
_V1_3_5_SHA = "b94a81710126d1161cc233e1ac2fe8cf4c04428d"


def _load_snapshot() -> dict:
    return json.loads(_CHECKSUM_FIXTURE.read_text(encoding="utf-8"))


def _implementation_sha256(callback) -> str:
    return hashlib.sha256(inspect.getsource(callback).strip().encode()).hexdigest()


class PublishedMigrationChecksumContractTests(unittest.TestCase):
    def test_central_startup_catalog_preserves_the_v1_3_5_release_snapshot(self) -> None:
        fixture = _load_snapshot()
        self.assertEqual(fixture["baseline"], "v1.3.5")
        self.assertEqual(fixture["source_sha"], _V1_3_5_SHA)
        self.assertEqual(len(fixture["migrations"]), 324)
        expected = {
            row["version"]: (row["name"], row["checksum"])
            for row in fixture["migrations"]
        }
        catalog = build_migrations()
        MigrationRunner(catalog)
        actual = {migration.version: (migration.name, migration.checksum) for migration in catalog}
        changed = {
            version: {"expected": expected[version], "actual": actual[version]}
            for version in expected.keys() & actual.keys()
            if expected[version] != actual[version]
        }
        removed = sorted(expected.keys() - actual.keys())

        self.assertEqual(
            (removed, changed),
            ([], {}),
            "published migration history changed; add a new version instead of editing it",
        )

    def test_attached_startup_migrations_match_the_v1_3_5_release_snapshot(self) -> None:
        fixture = _load_snapshot()
        expected = {
            row["version"]: row
            for row in fixture["attached_migrations"]
        }
        attached_definitions = (
            (
                attached_migrations.ATTACHED_SCHEMA_VERSION,
                attached_migrations.ATTACHED_SCHEMA_NAME,
                attached_migrations.apply_attached_player_accessory,
                attached_migrations._checksum,
            ),
            (
                attached_migrations.ATTACHED_OPERATION_VERSION,
                attached_migrations.ATTACHED_OPERATION_NAME,
                attached_migrations.apply_attached_player_accessory_operations,
                None,
            ),
            (
                attached_migrations.ATTACHED_PRESET_VERSION,
                attached_migrations.ATTACHED_PRESET_NAME,
                attached_migrations.apply_attached_player_accessory_presets,
                None,
            ),
        )
        actual = {}
        for version, name, callback, checksum_helper in attached_definitions:
            actual[version] = {
                "version": version,
                "name": name,
                "checksum": hashlib.sha256(f"{version}:{name}:v1".encode()).hexdigest(),
                "implementation_sha256": _implementation_sha256(callback),
                "checksum_helper_sha256": (
                    _implementation_sha256(checksum_helper) if checksum_helper is not None else None
                ),
            }

        changed = {
            version: {"expected": expected[version], "actual": actual[version]}
            for version in expected.keys() & actual.keys()
            if expected[version] != actual[version]
        }
        removed = sorted(expected.keys() - actual.keys())
        # What a migrated database compares at startup: the recorded checksum and the
        # source of the helper that computes it. These must stay byte-identical to v1.3.5.
        runtime_changed = {
            version: {"expected": expected[version], "actual": actual[version]}
            for version in sorted(expected.keys() & actual.keys())
            if any(expected[version][key] != actual[version][key] for key in ("checksum", "checksum_helper_sha256"))
        }
        self.assertEqual(
            (removed, runtime_changed),
            ([], {}),
            "attached migration checksum changed; databases migrated by v1.3.5 would refuse to start",
        )
        self.assertEqual(
            changed,
            {},
            "attached migration implementation changed; update the snapshot only with a startup-compat review",
        )


if __name__ == "__main__":
    unittest.main()
