from __future__ import annotations

from tests import mysql_client
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.admin.id_swap_repository import TARGET_COLUMNS
from nonebot_plugin_xiuxian_2.features.admin.migrations import apply_admin_qqid_batch
from nonebot_plugin_xiuxian_2.features.admin.qqid_batch_repository import AdminQqidBatchRepository, QqidBatchSchemaError


@pytest.fixture
def batch(tmp_path):
    path = tmp_path / "game.db"
    with DatabaseUnitOfWork(path) as uow:
        apply_admin_qqid_batch(uow)
        apply_admin_qqid_batch(uow)
    return AdminQqidBatchRepository(path)


def test_distinct_instances_serialize_whole_runs_using_a_separate_lock_path(batch):
    entered, release, second_started, second_entered = Event(), Event(), Event(), Event()
    other = AdminQqidBatchRepository(batch.database)

    def first():
        with batch.exclusive_run():
            entered.set()
            assert release.wait(5)

    def second():
        second_started.set()
        with other.exclusive_run():
            second_entered.set()

    with ThreadPoolExecutor(max_workers=2) as pool:
        first_run = pool.submit(first)
        try:
            assert entered.wait(5)
            second_run = pool.submit(second)
            assert second_started.wait(5)
            assert not second_entered.wait(0.05)
        finally:
            release.set()
        first_run.result(timeout=5)
        second_run.result(timeout=5)
    assert second_entered.is_set()
    assert batch.database.with_name(".admin-qqid-batch.lock").is_file()
    assert not batch.database.with_name(".admin-id-mutation.lock").exists()
