"""Metadata-bearing backup and restore of the MySQL schemas.

A backup is a directory holding one gzip ``mysqldump`` export per catalogued
schema, copies of extra files (the configuration) and a ``manifest.json`` with
the digest of every member.  Restore verifies the digests, imports each export
into its schema and copies the extra files back.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path
from typing import Any, Mapping

from ..clock import SystemClock
from .backup_capacity import BackupCapacityError, preflight_capacity
from .catalog import DatabaseCatalog
from .mysql_dump import MySQLDumpEngine
from .mysql_settings import schema_for


class BackupService:
    def __init__(
        self,
        catalog: DatabaseCatalog,
        *,
        extra_files: Mapping[str, str | Path] | None = None,
        clock: Any | None = None,
        engine: MySQLDumpEngine | None = None,
    ) -> None:
        self.catalog = catalog
        self.extra_files = {str(key): Path(value) for key, value in (extra_files or {}).items()}
        self.clock = clock or SystemClock()
        self.engine = engine or MySQLDumpEngine()

    @staticmethod
    def _digest(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _schema_of(self, key: str) -> str:
        return schema_for(self.catalog.path(key))[0]

    def _create_size_estimates(self) -> dict[Path, int]:
        estimates: dict[Path, int] = {}
        for spec in self.catalog.specs():
            schema = schema_for(spec.path)[0]
            if self.engine.schema_exists(schema):
                estimates[spec.path] = int(self.engine.estimate_size(schema))
        for _key, source in self.extra_files.items():
            if source.is_file():
                estimates[source] = source.stat().st_size
        return estimates

    def create(self, destination: str | Path) -> Path:
        target = Path(destination).expanduser().resolve()
        preflight_capacity(
            {target: sum(self._create_size_estimates().values())},
            operation="backup",
        )
        target.mkdir(parents=True, exist_ok=True)
        stamp = self.clock.now().strftime("%Y%m%dT%H%M%SZ")
        directory = target / stamp
        directory.mkdir()
        files: list[dict[str, Any]] = []
        try:
            for spec in self.catalog.specs():
                schema = schema_for(spec.path)[0]
                if not self.engine.schema_exists(schema):
                    continue
                destination_file = directory / f"{spec.key}.sql.gz"
                self.engine.dump_schema(schema, destination_file)
                with destination_file.open("rb") as stream:
                    os.fsync(stream.fileno())
                files.append(
                    {
                        "database": spec.key,
                        "schema": schema,
                        "name": destination_file.name,
                        "sha256": self._digest(destination_file),
                        "size": destination_file.stat().st_size,
                    }
                )
            for key, source in self.extra_files.items():
                if not source.is_file():
                    continue
                destination_file = directory / source.name
                temporary = destination_file.with_suffix(destination_file.suffix + ".tmp")
                shutil.copy2(source, temporary)
                with temporary.open("rb") as stream:
                    os.fsync(stream.fileno())
                temporary.replace(destination_file)
                files.append(
                    {"file": key, "name": source.name, "sha256": self._digest(destination_file), "size": destination_file.stat().st_size}
                )
            manifest = directory / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {"created_at": self.clock.now().isoformat(), "backend": "mysql", "files": files},
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            return directory
        except Exception:
            shutil.rmtree(directory, ignore_errors=True)
            raise

    def restore(self, backup: str | Path, *, dry_run: bool = False) -> dict[str, Any]:
        source = Path(backup).expanduser().resolve()
        manifest_path = source / "manifest.json"
        if not manifest_path.is_file():
            raise ValueError("backup manifest is missing")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        restore_plan: list[tuple[Path, str, str]] = []
        for item in manifest.get("files", []):
            name = Path(str(item.get("name", ""))).name
            candidate = source / name
            if not candidate.is_file() or self._digest(candidate) != item.get("sha256"):
                raise ValueError(f"backup checksum mismatch: {name}")
            key = str(item.get("database", ""))
            if key:
                destination = self._schema_of(key)
                restored_key = key
            else:
                file_key = str(item.get("file", ""))
                if file_key not in self.extra_files:
                    raise ValueError(f"unknown backup file: {file_key}")
                destination = str(self.extra_files[file_key])
                restored_key = file_key
            restore_plan.append((candidate, destination, restored_key))

        if not dry_run and restore_plan:
            capacity_requirements: dict[Path, int] = {}
            for candidate, destination, _key in restore_plan:
                target = Path(destination)
                capacity_requirements[target] = capacity_requirements.get(target, 0) + candidate.stat().st_size
            preflight_capacity(capacity_requirements, operation="restore")

        restored: list[str] = []
        for candidate, destination, restored_key in restore_plan:
            if not dry_run:
                if restored_key in self.extra_files:
                    target = Path(destination)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    temporary = target.with_suffix(target.suffix + ".restore.tmp")
                    try:
                        shutil.copy2(candidate, temporary)
                        temporary.replace(target)
                    except Exception:
                        temporary.unlink(missing_ok=True)
                        raise
                else:
                    self.engine.restore_schema(destination, candidate)
            restored.append(restored_key)
        return {"dry_run": dry_run, "restored": restored, "manifest": manifest}


__all__ = ["BackupService"]
