from __future__ import annotations

import __future__
import ast
import asyncio
import datetime
import hashlib
import json
import os
import random
import re
from pathlib import Path
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

import tests  # Establish isolated paths before importing plugin modules.
import pytest

from nonebot_plugin_xiuxian_2.features.rift.application import RiftApplication
from nonebot_plugin_xiuxian_2.features.rift.generation_repository import RiftGenerationSqlRepository
from tests import test_rift_generation_repository as generation_fixtures
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard import GENERIC_FAILURE_TEXT, report_exception, result_failure
from nonebot_plugin_xiuxian_2.core.player_reasons import reason_text


ROOT = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2'
RIFT = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/rift'


def _load_nodes(path, names, namespace):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
             and node.name in names]
    assert {node.name for node in nodes} == set(names)
    for node in nodes:
        node.decorator_list = []
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec",
                 flags=__future__.annotations.compiler_flag), namespace)
    return namespace


@pytest.fixture
def flow(tmp_path):
    return _flow(tmp_path)


def _flow(tmp_path, *, migration=True):
    database = tmp_path / "game.db"
    generation_fixtures.TestRiftGenerationRepository._prepare(database, migration=migration)
    application = RiftApplication(database, tmp_path / "player.db")
    output = []
    logger = Mock()

    async def assign_bot(**kwargs):
        return kwargs["bot"], "group"

    async def send(bot, event, message, **kwargs):
        output.append(message)

    rift_type = _load_nodes((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/rift/presentation/riftmake.py', ("Rift",), {})["Rift"]
    json_store = _load_nodes((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/infrastructure/filesystem/json_store.py', ("_path_lock", "save_json_file"), {
        "Path": Path, "os": os, "json": json, "RLock": RLock,
        "_LOCKS_GUARD": RLock(), "_PATH_LOCKS": {},
    })
    projection_namespace = _load_nodes((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/rift/presentation/old_rift_info.py', ("OLD_RIFT_INFO", "MyEncoder"), {
        "json": json, "datetime": datetime, "save_json_file": json_store["save_json_file"],
    })
    projection_type = projection_namespace["OLD_RIFT_INFO"]
    projection = projection_type.__new__(projection_type)
    projection.data_path = tmp_path / "rift_info.json"
    projection.data = {}
    namespace = _load_nodes((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/rift/presentation/rift_commands.py', (
        "create_rift", "_event_id", "_build_fixed_rift", "_rift_world_snapshot",
        "_rift_from_world_state", "_sync_world_projection", "_generation_outcome",
        "_normalise_rift_target_node", "get_rift_target_nodes", "format_rift_target_nodes",
        "assign_rift_trial_node", "build_rift_data", "build_rift_appear_msg",
    ), {
        "__package__": "nonebot_plugin_xiuxian_2.features.rift.presentation",
        "SimpleNamespace": SimpleNamespace, "hashlib": hashlib, "random": random,
        "Rift": rift_type, "GLOBAL_RIFT_KEY": "global", "group_rift": {},
        "rift_application": application, "old_rift_info": projection,
        "runtime_ids": SimpleNamespace(new_id=Mock(return_value="generated-id")),
        "get_rift_type": lambda: "alpha",
        "config": {"rift": {"alpha": {"rank": 1, "time": 60}, "beta": {"rank": 2, "time": 90}}},
        "get_random_trial_nodes_by_realm": lambda: [{
            "realm": "realm", "heaven": "heaven", "node_id": "trial", "node_name": "Trial",
        }],
        "get_random_trial_node": lambda: None,
        "assign_bot": assign_bot, "handle_send": send, "logger": logger,
        "report_exception": report_exception, "result_failure": result_failure,
    })
    admin = _load_nodes((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py', ("create_new_rift_",), {
        "create_rift": namespace["create_rift"], "assign_bot": assign_bot,
    })

    def run(message_id="first"):
        output.clear()
        asyncio.run(admin["create_new_rift_"](object(), SimpleNamespace(message_id=message_id)))
        assert len(output) == 1
        return output[0]

    return SimpleNamespace(
        run=run, namespace=namespace, application=application, database=database,
        projection=projection, logger=logger,
        current=lambda: RiftGenerationSqlRepository(database).get_current("global"),
        json=lambda: json.loads(projection.data_path.read_text(encoding="utf-8")),
    )


def _generations(flow):
    with DatabaseUnitOfWork(flow.database, read_only=True) as uow:
        return uow.query_one("SELECT COUNT(*) AS count FROM rift_generation_operations")["count"]


