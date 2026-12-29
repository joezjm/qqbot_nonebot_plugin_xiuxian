"""MySQL logical backup engine: ``mysqldump`` exports and ``mysql`` imports.

One schema is exported per call into a gzip-compressed SQL file.  The export
runs inside a single transaction (``--single-transaction``), so InnoDB tables are
consistent without blocking the Bot.  Credentials are handed to the client
tools through a mode-0600 option file, never on the command line.

There is no fallback: a missing client binary, a missing schema or a failed
export is reported as :class:`MySQLDumpError`.
"""

from __future__ import annotations

import gzip
import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from ..config import project_env
from .mysql_settings import read_settings


_COMPLETED_MARK = b"-- Dump completed"
_TAIL_BYTES = 4096


class MySQLDumpError(RuntimeError):
    """A backup or restore through the MySQL client tools failed."""


def _quote_option_file_value(value: str) -> str:
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


@contextmanager
def _option_file(settings: dict[str, Any]) -> Iterator[Path]:
    lines = ["[client]"]
    if settings.get("user"):
        lines.append(f"user={_quote_option_file_value(settings['user'])}")
    if settings.get("password"):
        lines.append(f"password={_quote_option_file_value(settings['password'])}")
    if settings.get("unix_socket"):
        lines.append(f"socket={_quote_option_file_value(settings['unix_socket'])}")
    else:
        lines.append(f"host={_quote_option_file_value(settings.get('host', '127.0.0.1'))}")
        lines.append(f"port={int(settings.get('port', 3306) or 3306)}")
    if settings.get("option_files"):
        lines.append(f"!include {_quote_option_file_value(settings['option_files'])}")
    descriptor, name = tempfile.mkstemp(prefix="xiuxian-mysql-", suffix=".cnf")
    path = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n")
        os.chmod(path, 0o600)
        yield path
    finally:
        path.unlink(missing_ok=True)


def _resolve_binary(env_name: str, default: str) -> str:
    configured = project_env.get_str(env_name)
    if configured:
        if not Path(configured).is_file():
            raise MySQLDumpError(f"{env_name} 指向的文件不存在: {configured}")
        return configured
    found = shutil.which(default)
    if not found:
        raise MySQLDumpError(
            f"找不到 MySQL 客户端程序 {default}；请安装 MySQL 客户端或设置 {env_name}"
        )
    return found


def _run(command: list[str], *, stdin: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    try:
        completed = subprocess.run(
            command,
            input=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except OSError as exc:
        raise MySQLDumpError(f"无法执行 {command[0]}: {exc}") from exc
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", "replace").strip()[-800:]
        raise MySQLDumpError(f"{Path(command[0]).name} 失败（退出码 {completed.returncode}）: {detail}")
    return completed


def _verify_dump(path: Path) -> None:
    """A complete dump decompresses to EOF and ends with the completion mark."""
    tail = b""
    try:
        with gzip.open(path, "rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                tail = (tail + chunk)[-_TAIL_BYTES:]
    except (OSError, EOFError) as exc:
        raise MySQLDumpError(f"导出文件不完整或损坏: {path.name}: {exc}") from exc
    if _COMPLETED_MARK not in tail:
        raise MySQLDumpError(f"导出文件缺少完成标记，mysqldump 未正常结束: {path.name}")


class MySQLDumpEngine:
    """Schema-level dump and import for the backup feature."""

    def __init__(self, settings_reader: Callable[[], dict[str, Any]] = read_settings) -> None:
        self._settings_reader = settings_reader

    def schema_for(self, database: str) -> str:
        """The MySQL schema of a catalogued logical database name."""
        from .mysql_settings import schema_for

        return schema_for(database)[0]

    def _connect(self):
        import mysql.connector

        settings = self._settings_reader()
        if not settings.get("user"):
            raise MySQLDumpError(
                "未配置 MySQL：备份与恢复需要 XIUXIAN_MYSQL_USER "
                "以及 XIUXIAN_MYSQL_SOCKET 或 XIUXIAN_MYSQL_HOST"
            )
        try:
            return mysql.connector.connect(**settings)
        except Exception as exc:  # noqa: BLE001 - reported as a backup failure
            raise MySQLDumpError(f"无法连接 MySQL: {exc}") from exc

    def schema_exists(self, schema: str) -> bool:
        connection = self._connect()
        try:
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "SELECT 1 FROM information_schema.schemata WHERE schema_name = %s",
                    (schema,),
                )
                return cursor.fetchone() is not None
            finally:
                cursor.close()
        finally:
            connection.close()

    def estimate_size(self, schema: str) -> int:
        """Bytes MySQL reports for the tables of ``schema`` (data plus indexes)."""
        connection = self._connect()
        try:
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "SELECT COALESCE(SUM(data_length + index_length), 0) "
                    "FROM information_schema.tables WHERE table_schema = %s",
                    (schema,),
                )
                row = cursor.fetchone()
                return int(row[0]) if row and row[0] is not None else 0
            finally:
                cursor.close()
        finally:
            connection.close()

    def dump_schema(self, schema: str, target: Path) -> None:
        settings = self._settings_reader()
        mysqldump = _resolve_binary("XIUXIAN_MYSQLDUMP", "mysqldump")
        target.parent.mkdir(parents=True, exist_ok=True)
        with _option_file(settings) as option_file:
            command = [
                mysqldump,
                f"--defaults-file={option_file}",
                "--single-transaction",
                "--quick",
                "--no-tablespaces",
                "--set-gtid-purged=OFF",
                "--routines",
                "--triggers",
                "--events",
                "--default-character-set=utf8mb4",
                "--hex-blob",
                schema,
            ]
            try:
                process = subprocess.Popen(
                    command, stdout=subprocess.PIPE, stderr=subprocess.PIPE
                )
            except OSError as exc:
                raise MySQLDumpError(f"无法执行 mysqldump: {exc}") from exc
            assert process.stdout is not None and process.stderr is not None
            with gzip.open(target, "wb") as output:
                for chunk in iter(lambda: process.stdout.read(1024 * 1024), b""):
                    output.write(chunk)
                output.flush()
                os.fsync(output.fileno())
            stderr = process.stderr.read()
            returncode = process.wait()
        if returncode != 0:
            target.unlink(missing_ok=True)
            detail = stderr.decode("utf-8", "replace").strip()[-800:]
            raise MySQLDumpError(
                f"mysqldump 导出 {schema} 失败（退出码 {returncode}）: {detail}"
            )
        try:
            _verify_dump(target)
        except MySQLDumpError:
            target.unlink(missing_ok=True)
            raise

    def restore_schema(self, schema: str, source: Path) -> None:
        settings = self._settings_reader()
        mysql = _resolve_binary("XIUXIAN_MYSQL_CLIENT", "mysql")
        with _option_file(settings) as option_file:
            command = [
                mysql,
                f"--defaults-file={option_file}",
                "--binary-mode",
                "--default-character-set=utf8mb4",
                schema,
            ]
            with gzip.open(source, "rb") as stream:
                _run(command, stdin=stream.read())


__all__ = ["MySQLDumpEngine", "MySQLDumpError"]
