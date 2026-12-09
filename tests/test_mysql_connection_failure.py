"""A failed statement on a long-lived legacy connection must not hide its cause."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path
from unittest.mock import patch

import pytest


def _load(monkeypatch):
    source = Path(__file__).resolve().parents[1] / (
        "nonebot_plugin_xiuxian_2/infrastructure/database/mysql_connection.py"
    )
    package = types.ModuleType("nonebot_plugin_xiuxian_2.infrastructure.database")
    package.__path__ = []
    monkeypatch.setitem(sys.modules, package.__name__, package)
    monkeypatch.setitem(
        sys.modules, "nonebot_plugin_xiuxian_2.infrastructure", types.ModuleType("x")
    )
    monkeypatch.setitem(sys.modules, "nonebot_plugin_xiuxian_2", types.ModuleType("x"))
    monkeypatch.setitem(
        sys.modules,
        "nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings",
        types.SimpleNamespace(read_settings=lambda: None),
    )
    uow_module = types.ModuleType("nonebot_plugin_xiuxian_2.infrastructure.database.mysql_uow")
    uow_module.MySQLUnitOfWork = _FakeUnit
    monkeypatch.setitem(sys.modules, uow_module.__name__, uow_module)
    spec = importlib.util.spec_from_file_location(package.__name__ + ".mysql_connection", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Result:
    rowcount = -1

    def fetchone(self):
        return (1,)

    def fetchall(self):
        return [(1,)]


class _FakeUnit:
    fail_next: Exception | None = None
    exited: list = []

    def __init__(self, *_args, **_kwargs) -> None:
        self._alias_schemas = {}
        self.connection = object()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, *_exc) -> bool:
        type(self).exited.append(exc_type)
        return False

    def execute(self, sql, _params):
        if type(self).fail_next is not None:
            error, type(self).fail_next = type(self).fail_next, None
            raise error
        return _Result()

    def executemany(self, sql, rows):
        return self.execute(sql, rows)


def test_failed_read_rolls_back_and_later_reads_show_real_cause(monkeypatch):
    module = _load(monkeypatch)
    conn = module.MySQLConnection("db")
    _FakeUnit.fail_next = ValueError("bad column")
    with pytest.raises(ValueError, match="bad column"):
        conn.execute("SELECT nope FROM t").fetchone()

    _FakeUnit.fail_next = LookupError("second cause")
    with pytest.raises(LookupError, match="second cause"):
        conn.execute("SELECT nope FROM t").fetchone()
    assert _FakeUnit.exited[-1] is RuntimeError


def test_failed_write_with_pending_changes_stays_poisoned_until_rollback(monkeypatch):
    module = _load(monkeypatch)
    conn = module.MySQLConnection("db")
    conn.execute("UPDATE t SET a=%s", (1,))
    _FakeUnit.fail_next = ValueError("dup")
    with pytest.raises(ValueError, match="dup"):
        conn.execute("UPDATE t SET a=%s", (2,))

    with pytest.raises(RuntimeError, match="rollback before further statements.*dup"):
        conn.execute("SELECT 1").fetchone()
    with pytest.raises(RuntimeError, match="partial changes were rolled back.*dup"):
        conn.commit()

    conn.rollback()
    assert conn.execute("SELECT 1").fetchone() == (1,)


def test_executemany_write_counts_as_pending_change(monkeypatch):
    module = _load(monkeypatch)
    conn = module.MySQLConnection("db")
    conn.executemany("INSERT INTO t VALUES (%s)", [(1,)])
    _FakeUnit.fail_next = ValueError("dup")
    with pytest.raises(ValueError):
        conn.execute("INSERT INTO t VALUES (%s)", (2,))
    assert conn._failed is True
    conn.rollback()
