"""Sect displays and upgrade preflight reuse only one explicit read stage."""
from __future__ import annotations

import __future__
import ast
import asyncio
from pathlib import Path
from tests import mysql_client
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from nonebot_plugin_xiuxian_2.core.numeric import bind_sqlite_param
from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.member_repository import SectMemberSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


ROOT = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/sect'


def load(path, names, namespace):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body
             if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names]
    if {node.name for node in nodes} != set(names):
        raise AssertionError("missing sect implementation")
    for node in nodes:
        node.decorator_list = []
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec",
                 flags=__future__.annotations.compiler_flag), namespace)
    return namespace


class Finished(Exception):
    pass


class SectReadFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "sect.db"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("SELECT 1"

)
            uow.execute("CREATE INDEX member_sect ON user_xiuxian(sect_id)")
            uow.execute("SELECT 1"

)
            uow.execute("INSERT INTO user_xiuxian VALUES('u','Viewer',1,1000000000,1,"
                        "1000000000,0,0,0)")
            uow.execute("INSERT INTO sects VALUES(1,'Sect',50000000,8000000000,'u',100,0,1,0)")
            uow.execute("SELECT 1"

)
        self.app = SectApplication(self.database)
        self.helpers = load((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/sect/sect_member_utils.py',
                            {"get_sect_level", "sect_level_from_scale"}, {
                                "sect_application": self.app, "config": {"等级建设度": 5000000}})
        self.message = 1

    def run_handler(self, name, count="1", *, position_reader=None):
        async def finish():
            raise Finished

        sender = AsyncMock()
        rules = {"等级建设度": 5000000,
                 "宗门丹房参数": {"elixir_room_level": {"1": {"name": "Room"}}}}
        namespace = {
            "CommandArg": lambda: None,
            "assign_bot": AsyncMock(return_value=(None, None)),
            "check_user": lambda event: (True, self.app.get_user_profile("u"), ""),
            "handle_send": sender, "sect_application": self.app,
            "sect_level_from_scale": self.helpers["sect_level_from_scale"],
            "get_sect_level": Mock(side_effect=AssertionError("duplicate sect read")),
            "get_sect_contribution_level": lambda value: divmod(value, 5000000),
            "get_sect_member_limit": lambda value: min(20 + value // 50000000, 100),
            "get_sect_fairyland_bonus": lambda level: 0,
            "_get_sect_fairyland_level": lambda row: 0,
            "_get_sect_fairyland_config": lambda level: {"name": "Room", "minutes": 10},
            "config": rules, "number_to": str,
            "LEVLECOST": {str(level): 5000000 for level in range(101)},
            "_parse_practice_count": lambda args, cap: int(args or 1),
            "_sect_operation_id": lambda event, action, sect: f"sect:{event}:{action}:{sect}",
            "result_failure": lambda action, result: result.reason or result.status,
            "jsondata": SimpleNamespace(sect_config_data=position_reader or (lambda: {
                "0": {"title": "宗主"}, "1": {"title": "Member"}})),
        }
        for matcher in ("upatkpractice", "uphppractice", "upmppractice", "my_sect",
                        "sect_buildings", "sect_position_update"):
            namespace[matcher] = SimpleNamespace(finish=finish)
        load((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/sect/presentation/sect_commands.py', {name}, namespace)
        args = (None, self.message)
        if "practice" in name:
            args += (SimpleNamespace(extract_plain_text=lambda: count),)
        self.message += 1
        with self.assertRaises(Finished):
            asyncio.run(namespace[name](*args))
        return sender.call_args.args[2]


