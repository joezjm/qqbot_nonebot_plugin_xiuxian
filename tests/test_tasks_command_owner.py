from __future__ import annotations

import ast
import json
from tests import mysql_client
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.tasks.application import TaskProgressApplication
from nonebot_plugin_xiuxian_2.features.tasks.migrations import apply_task_progress
from nonebot_plugin_xiuxian_2.features.tasks.progress import TasksProgressRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


ROOT = Path(__file__).resolve().parents[1]
TASK_COMMANDS = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/tasks/presentation/tasks_commands.py'
TASK_DATA = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/tasks/task_data.py'


def test_task_command_handlers_keep_one_shared_owner_boundary() -> None:
    source = TASK_COMMANDS.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(TASK_COMMANDS))
    functions = {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, ast.AsyncFunctionDef)
    }

    expected_cycles = {"task_info_": None, "daily_task_": "daily", "weekly_task_": "weekly"}
    for handler, cycle in expected_cycles.items():
        calls = {
            node.func.attr
            for node in ast.walk(functions[handler])
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "task_manager"
        }
        assert "build_status_message" in calls
        call = next(
            node for node in ast.walk(functions[handler])
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "task_manager"
            and node.func.attr == "build_status_message"
        )
        if cycle is None:
            assert len(call.args) == 1
        else:
            assert len(call.args) == 2
            assert isinstance(call.args[1], ast.Constant)
            assert call.args[1].value == cycle

    claim_calls = {
        node.func.attr
        for node in ast.walk(functions["claim_task_"])
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "task_manager"
    }
    assert "claim_rewards" in claim_calls

    data_tree = ast.parse(TASK_DATA.read_text(encoding="utf-8"), filename=str(TASK_DATA))
    build_status = next(
        node for node in ast.walk(data_tree)
        if isinstance(node, ast.FunctionDef) and node.name == "build_status_message"
    )
    read_calls = {
        node.func.attr
        for node in ast.walk(build_status)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Attribute)
        and isinstance(node.func.value.value, ast.Name)
        and node.func.value.value.id == "self"
        and node.func.value.attr == "progress_application"
    }
    assert "read_states" in read_calls
    assert "get_states" not in read_calls

    claim_source = TASK_DATA.read_text(encoding="utf-8")
    assert "self.claim_application.claim_rewards(" in claim_source
    assert "TaskRewardClaimService" not in claim_source


