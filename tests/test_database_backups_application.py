from __future__ import annotations

import hashlib
import zipfile
from contextlib import contextmanager
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.features.database_backups.application import DatabaseBackupApplication
from nonebot_plugin_xiuxian_2.features.database_backups.repository import (
    DatabaseBackupRepository,
    InvalidDatabaseBackup,
    PartialDatabaseRestoreError,
    StagedDatabaseBackup,
)


class FakeEngine:
    """Schema-level stand-in for ``MySQLDumpEngine`` backed by plain files."""

    def __init__(self) -> None:
        self.schemas: dict[str, bytes] = {}
        self.restored: dict[str, bytes] = {}
        self.dumped: list[str] = []
        self.fail_restore: str | None = None
        self.fail_dump: str | None = None

    def schema_for(self, database: str) -> str:
        return {"xiuxian.db": "game_data", "player.db": "player_data"}[database]

    def schema_exists(self, schema: str) -> bool:
        return schema in self.schemas

    def estimate_size(self, schema: str) -> int:
        return len(self.schemas.get(schema, b""))

    def dump_schema(self, schema: str, target: Path) -> None:
        if self.fail_dump == schema:
            raise RuntimeError("dump failed")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self.schemas[schema])
        self.dumped.append(schema)

    def restore_schema(self, schema: str, source: Path) -> None:
        if self.fail_restore == schema:
            raise RuntimeError("restore failed")
        self.schemas[schema] = source.read_bytes()
        self.restored[schema] = source.read_bytes()


class FakeRuntime:
    def __init__(self) -> None:
        self.after_restore_calls: list[list[str]] = []

    def database_backup_database_names(self) -> list[str]:
        return ["xiuxian.db", "player.db"]

    def database_backup_after_restore(self, names: list[str]) -> None:
        self.after_restore_calls.append(list(names))

    def database_backup_keep_days(self) -> int:
        return 10

    def database_backup_cloud_enabled(self) -> bool:
        return False

    def database_backup_webdav_paths(self):
        return False, "WebDAV unavailable", None

    def database_backup_webdav_join_url(self, base_url: str, relative_path: str) -> str:
        return f"{base_url.rstrip('/')}/{relative_path}"

    def database_backup_webdav_make_directories(self, base_url, relative_path, auth):
        return True, "ok"

    def database_backup_cleanup_cloud(self):
        return True, "ok"

    def database_backup_format_time(self, value: str) -> str:
        return value or "未知"


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _write_archive(path: Path, members: dict[str, bytes], *, manifest: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name, payload in members.items():
            archive.writestr(name, payload)
        if manifest:
            import json

            archive.writestr(
                "manifest.json",
                json.dumps(
                    {
                        "backend": "mysql",
                        "files": [
                            {
                                "database": name.removesuffix(".sql.gz"),
                                "schema": name,
                                "name": name,
                                "sha256": _sha256(payload),
                                "size": len(payload),
                            }
                            for name, payload in members.items()
                        ],
                    }
                ),
            )


def _repository(tmp_path: Path, engine: FakeEngine) -> DatabaseBackupRepository:
    runtime = FakeRuntime()
    backup_directory = tmp_path / "backups" / "db_backup"
    return DatabaseBackupRepository(backup_directory, tmp_path / "data", runtime, engine=engine)


def test_create_local_backup_contains_only_existing_schemas(tmp_path: Path) -> None:
    engine = FakeEngine()
    engine.schemas["game_data"] = b"-- dump of game_data\n-- Dump completed"
    repository = _repository(tmp_path, engine)

    ok, result, names = repository.create_local_backup()

    assert ok is True
    assert names == ["xiuxian.db"]
    with zipfile.ZipFile(result) as archive:
        assert archive.namelist() == ["xiuxian.db.sql.gz", "manifest.json"]
        assert archive.read("xiuxian.db.sql.gz") == engine.schemas["game_data"]
        manifest = archive.read("manifest.json").decode("utf-8")
    assert _sha256(engine.schemas["game_data"]) in manifest
    assert engine.dumped == ["game_data"]


def test_create_local_backup_fails_when_no_schema_exists(tmp_path: Path) -> None:
    ok, message, names = _repository(tmp_path, FakeEngine()).create_local_backup()

    assert ok is False
    assert "没有可备份的数据库" in message
    assert names == []


def test_create_local_backup_leaves_no_archive_when_dump_fails(tmp_path: Path) -> None:
    engine = FakeEngine()
    engine.schemas["game_data"] = b"x"
    engine.fail_dump = "game_data"
    repository = _repository(tmp_path, engine)

    ok, message, _names = repository.create_local_backup()

    assert ok is False
    assert "dump failed" in message
    assert list((tmp_path / "backups" / "db_backup").iterdir()) == []


def test_restore_stages_verified_dump_and_reconnects_once(tmp_path: Path) -> None:
    engine = FakeEngine()
    engine.schemas["game_data"] = b"before"
    repository = _repository(tmp_path, engine)
    _write_archive(
        tmp_path / "backups" / "db_backup" / "db_backup_20261006_010203.zip",
        {"xiuxian.db.sql.gz": b"-- restored dump\n-- Dump completed"},
    )
    application = DatabaseBackupApplication(repository, FakeRuntime())

    ok, message = application.restore_local_backup(
        "db_backup_20261006_010203.zip", ["xiuxian"]
    )

    assert ok is True
    assert "xiuxian.db" in message
    assert engine.schemas["game_data"] == b"-- restored dump\n-- Dump completed"
    before = list((tmp_path / "backups" / "db_restore_before").iterdir())
    assert len(before) == 1 and before[0].read_bytes() == b"before"


def test_restore_rejects_traversal_before_touching_mysql(tmp_path: Path) -> None:
    engine = FakeEngine()
    engine.schemas["game_data"] = b"before"
    repository = _repository(tmp_path, engine)
    _write_archive(
        tmp_path / "backups" / "db_backup" / "db_backup_20261006_010203.zip",
        {"../outside.sql.gz": b"not a dump"},
        manifest=False,
    )

    with pytest.raises(InvalidDatabaseBackup, match="成员路径非法"):
        with repository.stage_restore("db_backup_20261006_010203.zip", ["xiuxian.db"]):
            pytest.fail("unsafe archive must not be staged")
    assert engine.restored == {}


def test_restore_rejects_legacy_file_archive(tmp_path: Path) -> None:
    engine = FakeEngine()
    repository = _repository(tmp_path, engine)
    _write_archive(
        tmp_path / "backups" / "db_backup" / "db_backup_20261006_010203.zip",
        {"xiuxian.db": b"legacy engine format 3"},
        manifest=False,
    )

    with pytest.raises(InvalidDatabaseBackup, match="旧 原文件引擎 文件归档"):
        with repository.stage_restore("db_backup_20261006_010203.zip", ["xiuxian.db"]):
            pytest.fail("legacy archive must not be staged")
    assert engine.restored == {}


def test_restore_rejects_tampered_member_before_touching_mysql(tmp_path: Path) -> None:
    engine = FakeEngine()
    engine.schemas["game_data"] = b"before"
    repository = _repository(tmp_path, engine)
    archive_path = tmp_path / "backups" / "db_backup" / "db_backup_20261006_010203.zip"
    _write_archive(archive_path, {"xiuxian.db.sql.gz": b"original"})
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("xiuxian.db.sql.gz", b"tampered")
        archive.writestr(
            "manifest.json",
            '{"backend": "mysql", "files": [{"database": "xiuxian.db", "name": "xiuxian.db.sql.gz", '
            f'"sha256": "{_sha256(b"original")}", "size": 8}}]}}',
        )

    with pytest.raises(InvalidDatabaseBackup, match="校验和不匹配"):
        with repository.stage_restore(archive_path.name, ["xiuxian.db"]):
            pytest.fail("tampered archive must not be staged")
    assert engine.restored == {}


def test_failed_restore_reconnects_attempted_databases_once(tmp_path: Path) -> None:
    engine = FakeEngine()
    engine.schemas["game_data"] = b"one"
    engine.schemas["player_data"] = b"two"
    engine.fail_restore = "player_data"
    repository = _repository(tmp_path, engine)
    staged = StagedDatabaseBackup(
        {"xiuxian.db": tmp_path / "one.sql.gz", "player.db": tmp_path / "two.sql.gz"}, ()
    )
    (tmp_path / "one.sql.gz").write_bytes(b"snapshot")
    (tmp_path / "two.sql.gz").write_bytes(b"snapshot")

    with pytest.raises(PartialDatabaseRestoreError) as error:
        repository.restore_staged(staged)

    assert error.value.restored == ("xiuxian.db",)
    assert engine.schemas["player_data"] == b"two"
    assert repository._runtime.database_backup_keep_days() == 10


def test_cloud_restore_keeps_local_fallback_after_download_failure(tmp_path: Path) -> None:
    runtime = FakeRuntime()

    class Repository:
        calls: list[object] = []

        def download_cloud_backup(self, filename, *, overwrite):
            self.calls.append(("download", filename, overwrite))
            return False, "remote unavailable"

        def local_backup_exists(self, filename):
            self.calls.append(("exists", filename))
            return True

        @contextmanager
        def stage_restore(self, filename, selected):
            self.calls.append(("stage", filename, selected))
            yield StagedDatabaseBackup({}, ())

        def restore_staged(self, staged):
            self.calls.append(("restore",))
            return [], list(staged.skipped)

    repository = Repository()
    application = DatabaseBackupApplication(repository, runtime)  # type: ignore[arg-type]

    ok, message = application.restore_cloud_backup(
        "db_backup_20261006_010203.zip", ["player"]
    )

    assert ok is True
    assert message == "恢复完成，已恢复: []"
    assert repository.calls == [
        ("download", "db_backup_20261006_010203.zip", True),
        ("exists", "db_backup_20261006_010203.zip"),
        ("stage", "db_backup_20261006_010203.zip", ["player.db"]),
        ("restore",),
    ]


def test_cloud_restore_rejects_empty_selection_before_download(tmp_path: Path) -> None:
    runtime = FakeRuntime()

    class Repository:
        called = False

        def download_cloud_backup(self, filename, *, overwrite):
            self.called = True
            return True, "downloaded"

    repository = Repository()
    application = DatabaseBackupApplication(repository, runtime)  # type: ignore[arg-type]

    ok, message = application.restore_cloud_backup(
        "db_backup_20261006_010203.zip", ["unknown"]
    )

    assert ok is False
    assert message == "至少选择一个数据库进行恢复"
    assert repository.called is False


def test_batch_delete_bounds_work_and_rejects_other_zip_files(tmp_path: Path) -> None:
    runtime = FakeRuntime()

    class Repository:
        deleted: list[str] = []

        def delete_local_backup(self, filename):
            self.deleted.append(filename)
            return True, "deleted"

    repository = Repository()
    application = DatabaseBackupApplication(repository, runtime)  # type: ignore[arg-type]
    filenames = [f"db_backup_20261006_0102{index:02d}.zip" for index in range(101)]
    filenames.insert(0, "plugin_backup.zip")

    deleted, failed = application.delete_local_backups(filenames)

    assert len(repository.deleted) == 99
    assert deleted == repository.deleted
    assert failed[0] == {"filename": "plugin_backup.zip", "reason": "无效文件名"}
    assert failed[-1]["reason"] == "单次最多删除 100 个文件"
