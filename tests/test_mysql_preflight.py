"""Read-only migration preflight against synthetic SQLite snapshots only."""

from __future__ import annotations

import os
from tests import mysql_client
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
        connection = mysql_client.connect(root / filename)
        if filename == "xiuxian.db":
            connection.execute(
                "SELECT 1"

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


