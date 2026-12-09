from __future__ import annotations

import ast
import json
from tests import mysql_client
from pathlib import Path

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.tasks.migrations import apply_task_progress
from nonebot_plugin_xiuxian_2.features.tasks.progress import TasksProgressRepository
from nonebot_plugin_xiuxian_2.features.tasks.application import TaskProgressApplication
from nonebot_plugin_xiuxian_2.features.tasks.task_data import (
    record_task_progress_event_strict,
    task_manager,
)
from nonebot_plugin_xiuxian_2.features.tasks.transaction_service import TaskProgressEventService


PERIODS = {"daily": "2026-07-14", "weekly": "2026-W29"}
TASKS = (
    {
        "key": "daily_sign",
        "cycle": "daily",
        "name": "今日问道",
        "target": 1,
        "amount": 1,
    },
    {
        "key": "weekly_sign",
        "cycle": "weekly",
        "name": "七日勤修",
        "target": 2,
        "amount": 1,
    },
)


def read_state(database: Path):
    with mysql_client.connect(database) as conn:
        row = conn.execute(
            "SELECT daily_period,daily_progress,daily_claimed,"
            "weekly_period,weekly_progress,weekly_claimed "
            "FROM xiuxian_tasks WHERE user_id='u'"
        ).fetchone()
    return (
        row[0],
        json.loads(row[1]),
        json.loads(row[2]),
        row[3],
        json.loads(row[4]),
        json.loads(row[5]),
    )


def new_service(database: Path):
    with DatabaseUnitOfWork(database, immediate=True) as uow:
        apply_task_progress(uow)
    return TasksProgressRepository(database)


def test_period_rollover_resets_progress_and_claimed_together(tmp_path: Path) -> None:
    database = tmp_path / "player.db"
    service = new_service(database)
    service.get_states("u", PERIODS)
    with mysql_client.connect(database) as conn:
        conn.execute(
            "UPDATE xiuxian_tasks SET daily_progress=?,daily_claimed=?,"
            "weekly_progress=?,weekly_claimed=? WHERE user_id='u'",
            (
                json.dumps({"old_daily": 8}),
                json.dumps(["old_daily"]),
                json.dumps({"old_weekly": 9}),
                json.dumps(["old_weekly"]),
            ),
        )
        conn.commit()

    states = service.get_states(
        "u", {"daily": "2026-07-15", "weekly": "2026-W30"}
    )

    assert states == {
        "daily": ({}, [], "2026-07-15"),
        "weekly": ({}, [], "2026-W30"),
    }
    assert read_state(database) == (
        "2026-07-15",
        {},
        [],
        "2026-W30",
        {},
        [],
    )


def test_legacy_transaction_module_reexports_compatibility_identity() -> None:
    from nonebot_plugin_xiuxian_2.compatibility.legacy_task_transactions import (
        LegacyTaskProgressEventService as CompatibilityService,
    )
    from nonebot_plugin_xiuxian_2.features.tasks.transaction_service import (
        LegacyTaskProgressEventService as LegacyService,
    )

    assert LegacyService is CompatibilityService
    assert TaskProgressEventService is TasksProgressRepository


def test_production_entries_use_batched_idempotent_task_events() -> None:
    root = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2'
    task_source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/tasks/task_data.py').read_text(encoding="utf-8")
    event_source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/world_events/game_events.py').read_text(encoding="utf-8")
    base_source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py').read_text(encoding="utf-8")
    buff_source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/buff/presentation/buff_commands.py').read_text(encoding="utf-8")
    impart_source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/impart_pk/presentation/impart_pk_commands.py').read_text(encoding="utf-8")
    work_source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/work/presentation/work_commands.py').read_text(encoding="utf-8")
    work_effects_source = (root / "features/work/effects.py").read_text(encoding="utf-8")
    pet_source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/pet/presentation/pet_commands.py').read_text(encoding="utf-8")
    closing_effects_source = (root / "compatibility/buff_closing_effects.py").read_text(encoding="utf-8")
    task_repository_source = (root / "features/sign_in/tasks.py").read_text(encoding="utf-8")
    task_effects_source = (root / "features/sign_in/task_effects.py").read_text(encoding="utf-8")
    progress_repository_source = (root / "features/tasks/progress.py").read_text(encoding="utf-8")

    assert "TaskProgressApplication(get_paths().player_db)" in task_source
    assert "TaskProgressEventService(" not in task_source
    assert "update_or_write_data" not in task_source
    assert "record_task_progress_event(user_id, updates, operation_id)" in event_source
    assert "completed.extend(record_task_progress(" not in event_source
    assert "self.repository.record(user_id=str(user_id), operation_id=str(operation_id), occurred_at=now)" in task_effects_source
    assert "ON CONFLICT(operation_id) DO NOTHING" in task_repository_source
    assert "task_progress_event_operations" in progress_repository_source
    assert "CREATE TABLE" not in progress_repository_source
    assert "record_task_progress" not in base_source
    for source in (impart_source, work_effects_source):
        assert "operation_id=f\"task-progress:" in source
    assert "record_task_progress" not in work_source
    assert 'operation_id=f"task-progress:{operation_id}"' in closing_effects_source
    assert "def _grant_pet_travel_rewards" not in pet_source
    travel_handler = pet_source[pet_source.index("@pet_travel_claim.handle"):]
    assert "claim_outcome = pet_application.claim_travel(" in travel_handler
    assert "operation_id=operation_id," in travel_handler
    assert "safe_record_game_event(" not in travel_handler
    pet_application = (root / "features/pet/application.py").read_text(encoding="utf-8")
    pet_repository = (root / "features/pet/repository.py").read_text(encoding="utf-8")
    assert "PetTravelClaimSqlRepository(self.game_database, self.player_database" in pet_application
    tree = ast.parse(pet_repository)
    owner = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "PetTravelClaimSqlRepository")
    method = next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == "claim")
    claim = ast.get_source_segment(pet_repository, method)
    assert "self.outbox.append(" in claim
    assert 'event_type="game_event.projection"' in claim
    assert '"event_key": "pet_travel_claim"' in claim
    assert '"trace_id": operation_id' in claim
