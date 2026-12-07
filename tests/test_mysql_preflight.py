"""Read-only migration preflight against synthetic SQLite snapshots only."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

from scripts.sqlite_to_mysql.preflight_data import (
    FILES,
    ROOT,
    column_problem,
    isolated_snapshot,
    preflight,
)


def _sample_snapshot(root: Path, rows: list[tuple]) -> None:
    for filename in FILES:
        connection = sqlite3.connect(root / filename)
        if filename == "xiuxian.db":
            connection.execute(
                "CREATE TABLE user_xiuxian(id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "user_id TEXT,stone TEXT)"
            )
            connection.executemany("INSERT INTO user_xiuxian(user_id,stone) VALUES(?,?)", rows)
        connection.commit()
        connection.close()


def test_preflight_refuses_live_project_directory_and_symlink(tmp_path: Path) -> None:
    _, issues = isolated_snapshot(ROOT / "data")
    assert any("isolated offline copy" in issue for issue in issues)
    (tmp_path / "linked").symlink_to(ROOT / "data")
    _, issues = isolated_snapshot(tmp_path / "linked")
    assert any("symlink" in issue for issue in issues)
    _sample_snapshot(tmp_path, [])
    (tmp_path / "xiuxian.db-wal").write_bytes(b"not checkpointed")
    _, issues = isolated_snapshot(tmp_path)
    assert any("-wal" in issue for issue in issues)


def test_preflight_numeric_dates_and_required_values_fail_closed() -> None:
    decimal = ("decimal", "YES", None, 65, 0)
    varchar = ("varchar", "NO", 4, None, None)
    assert column_problem("9" * 65, decimal) is None
    assert column_problem("9" * 66, decimal) == "decimal_precision"
    assert column_problem("1.5", decimal) == "not_exact_integer"
    assert column_problem("12345", varchar) == "text_too_long"
    assert column_problem(None, varchar) == "null_required"
    assert column_problem(b"\xff", varchar) == "binary_in_nonbinary_column"
    assert column_problem("", ("datetime", "YES", None, None, None)) == "invalid_date"
    assert column_problem("2026-11-12 09:00:00", ("datetime", "YES", None, None, None)) is None
    assert column_problem("1000-01-01T00:00:00+02:00", ("datetime", "YES", None, None, None)) == (
        "date_requires_explicit_conversion"
    )


@pytest.mark.skipif(not os.environ.get("XIUXIAN_TEST_MYSQL_SOCKET"), reason="needs isolated MySQL")
def test_readonly_preflight_on_synthetic_sqlite_copy(tmp_path: Path) -> None:
    import mysql.connector

    socket = os.environ["XIUXIAN_TEST_MYSQL_SOCKET"]
    user = os.environ.get("XIUXIAN_MYSQL_USER", "root")
    _sample_snapshot(tmp_path, [("synthetic-only", str(10**40))])
    source, issues = isolated_snapshot(tmp_path)
    assert not issues
    before = tuple((file.name, file.stat().st_size, file.stat().st_mtime_ns)
                   for file in sorted(source.iterdir()))
    connection = mysql.connector.connect(unix_socket=socket, user=user, autocommit=False)
    try:
        connection.start_transaction(readonly=True)
        report = preflight(source, connection)
        row = report["game_data"]["user_xiuxian"]
        assert row == {"rows": 1, "blockers": {}}
        connection.rollback()
    finally:
        connection.close()
    after = tuple((file.name, file.stat().st_size, file.stat().st_mtime_ns)
                  for file in sorted(source.iterdir()))
    assert before == after

    with sqlite3.connect(tmp_path / "xiuxian.db") as connection:
        connection.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES(?,?)",
                           ("synthetic-only-too-wide-" + "x" * 200, "9" * 66))
        connection.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES(?,?)", (None, "1.5"))
    mysql = mysql.connector.connect(unix_socket=socket, user=user, autocommit=False)
    try:
        mysql.start_transaction(readonly=True)
        report = preflight(source, mysql)
        row = report["game_data"]["user_xiuxian"]
        assert row["rows"] == 3
        assert row["blockers"] == {
            "user_id.text_too_long": 1,
            "stone.decimal_precision": 1,
            "user_id.null_required": 1,
            "stone.not_exact_integer": 1,
        }
        # Counts and column names only: no player ID or monetary value in the report.
        assert "synthetic-only" not in str(report)
        mysql.rollback()
    finally:
        mysql.close()


@pytest.mark.skipif(not os.environ.get("XIUXIAN_TEST_MYSQL_SOCKET"), reason="needs isolated MySQL")
def test_preflight_blocks_missing_nonnullable_destination_columns(tmp_path: Path) -> None:
    import mysql.connector

    _sample_snapshot(tmp_path, [])
    with sqlite3.connect(tmp_path / "xiuxian.db") as sqlite:
        sqlite.execute("CREATE TABLE operation_ledger(operation_id TEXT PRIMARY KEY)")
        sqlite.execute("INSERT INTO operation_ledger(operation_id) VALUES(?)", ("synthetic-only",))
    connection = mysql.connector.connect(unix_socket=os.environ["XIUXIAN_TEST_MYSQL_SOCKET"],
                                         user=os.environ.get("XIUXIAN_MYSQL_USER", "root"), autocommit=False)
    try:
        connection.start_transaction(readonly=True)
        record = preflight(tmp_path, connection)["game_data"]["operation_ledger"]
        assert record["rows"] == 1
        assert any(key.endswith(".destination_requires_value") for key in record["blockers"])
        assert "synthetic-only" not in str(record)
        connection.rollback()
    finally:
        connection.close()


@pytest.mark.skipif(not os.environ.get("XIUXIAN_TEST_MYSQL_SOCKET"), reason="needs isolated MySQL")
def test_preflight_command_only_reports_aggregate_counts(tmp_path: Path, monkeypatch, capsys) -> None:
    from scripts.sqlite_to_mysql import preflight_data

    _sample_snapshot(tmp_path, [("synthetic-only", str(10**40))])
    monkeypatch.setattr("sys.argv", [
        "preflight_data.py", "--snapshot-dir", str(tmp_path),
        "--socket", os.environ["XIUXIAN_TEST_MYSQL_SOCKET"],
        "--i-confirm-isolated-copy",
    ])
    assert preflight_data.main() == 0
    output = capsys.readouterr().out
    assert '"data_migrated": false' in output
    assert '"scanned_rows": 1' in output
    assert "synthetic-only" not in output
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(FILES)
