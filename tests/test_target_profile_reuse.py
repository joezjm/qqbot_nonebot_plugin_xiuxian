"""Execute actual target-selection code against isolated profile repositories."""
import ast
import asyncio
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from nonebot_plugin_xiuxian_2.features.info.profile_application import PlayerProfileApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.game_repositories import UserRepository

ROOT = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2'


def load_functions(path, names, namespace, *, before_operation=False, return_names=()):
    functions = [node for node in ast.parse(path.read_text(encoding="utf-8")).body
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names]
    for node in functions:
        node.decorator_list = []
        node.args.defaults = []
        node.returns = None
        for arg in node.args.args + node.args.kwonlyargs:
            arg.annotation = None
        if before_operation:
            boundary = next(i for i, statement in enumerate(node.body) if isinstance(statement, ast.Assign)
                            and any(isinstance(target, ast.Name) and target.id == "operation_id" for target in statement.targets))
            node.body = node.body[:boundary] + [ast.Return(value=ast.Tuple(
                elts=[ast.Name(id=name, ctx=ast.Load()) for name in return_names], ctx=ast.Load()))]
    exec(compile(ast.fix_missing_locations(ast.Module(body=functions, type_ignores=[])), str(path), "exec"), namespace)


class StopCommand(Exception):
    pass


class TargetProfileReuseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "profiles.db"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("DROP TABLE user_xiuxian")
            uow.executemany("INSERT INTO user_xiuxian VALUES(?,?,1000,100)",
                            [("active", "actor"), ("first", "same"), ("second", "same"), ("raw", "mentioned")])
        self.application = Mock(wraps=PlayerProfileApplication(self.database))
        self.env = {"_player_profile": lambda: self.application}
        load_functions((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/adapters/nonebot/player_checks.py',
                       {"get_target_profile", "get_user_profile", "get_user_profile_by_name"}, self.env)
        self.resolve = self.env["get_target_profile"]


