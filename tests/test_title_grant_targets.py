from __future__ import annotations

import ast
from collections import Counter
import inspect
from tests import mysql_client
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from nonebot_plugin_xiuxian_2.features.title.application import TitleGrantTargetApplication
from nonebot_plugin_xiuxian_2.features.title.repository import MAX_TITLE_GRANT_USER_ID_BYTES, TitleGrantTargetSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database.backup_capacity import (
    InsufficientBackupSpace,
    backup_reserve_bytes,
)
from nonebot_plugin_xiuxian_2.infrastructure.database.uow import DatabaseUnitOfWork


def _game_database(path: Path, user_ids: list[str]) -> None:
    with DatabaseUnitOfWork(path, immediate=True) as uow:
        uow.execute("SELECT 1")
        uow.executemany(
            "INSERT INTO user_xiuxian(user_id) VALUES (?)",
            [(user_id,) for user_id in user_ids],
        )


def test_incremental_capacity_check_accounts_for_current_spool_and_preserves_reserve(
    tmp_path: Path,
) -> None:
    repository = TitleGrantTargetSqlRepository(temp_directory=tmp_path)
    written_bytes = 1024**3
    next_record_bytes = 4096

    with patch(
        "nonebot_plugin_xiuxian_2.features.title.repository.preflight_capacity"
    ) as preflight:
        repository._preflight(next_record_bytes, cumulative_bytes=written_bytes)

    requirements = preflight.call_args.args[0]
    kwargs = preflight.call_args.kwargs
    assert requirements == {tmp_path: next_record_bytes}
    assert kwargs["additional_reserve_bytes"] == (
        backup_reserve_bytes(written_bytes + next_record_bytes)
        - backup_reserve_bytes(next_record_bytes)
    )


def test_default_all_grant_uses_snapshot_without_legacy_full_list_or_reordering() -> None:
    package_root = (Path(__file__).resolve().parents[1] ) / "nonebot_plugin_xiuxian_2"
    source_path = ((Path(__file__).resolve().parents[1] )) / 'nonebot_plugin_xiuxian_2/features/title/presentation/title_commands.py'
    source = source_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(source_path))
    handler = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "title_grant_"
    )
    handler_source = ast.get_source_segment(source, handler) or ""
    query_source = inspect.getsource(TitleGrantTargetSqlRepository.snapshot_user_ids)

    assert "_sql_message().get_all_user_id()" not in handler_source
    assert "title_grant_target_application.snapshot" in source
    assert "snapshot.iter_user_ids()" in handler_source
    assert "snapshot.close()" in handler_source
    assert "substr(user_id, 1, ?) AS user_id FROM user_xiuxian" in query_source
    assert "MAX_TITLE_GRANT_USER_ID_BYTES + 1" in query_source
    assert "DISTINCT" not in query_source.upper()
    assert "ORDER BY" not in query_source.upper()
    assert "WHERE" not in query_source.upper()
