from __future__ import annotations

import ast
import importlib.util
from tests import mysql_client
import sys
import unittest
from pathlib import Path
from types import MethodType, ModuleType, SimpleNamespace
from unittest.mock import patch


PACKAGE = (
    Path(__file__).resolve().parents[1]
    / "nonebot_plugin_xiuxian_2"
)
FATE = "命运道果"
ETERNAL = "永恒道果"
ORDINARY = "天灵根"


def load_root_rate():
    source_path = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/infrastructure/database/game_storage.py'
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    sentinel = next(
        node for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "_ROOT_LEVEL_UNSET"
                for target in node.targets)
    )
    manager_class = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "XiuxianDateManage"
    )
    method = next(
        node for node in manager_class.body
        if isinstance(node, ast.FunctionDef) and node.name == "get_root_rate"
    )
    package_name = "_root_rate_read_stage_source.infrastructure.database"
    namespace = {
        "__package__": package_name,
        "jsondata": SimpleNamespace(root_data=lambda: {
            FATE: {"type_speeds": 2.0},
            ETERNAL: {"type_speeds": 7.0},
            ORDINARY: {"type_speeds": 3.5},
        }),
    }
    exec(compile(ast.Module(body=[sentinel, method], type_ignores=[]),
                 str(source_path), "exec"), namespace)
    spec = importlib.util.spec_from_file_location(
        "_root_rate_read_stage_numeric", PACKAGE / "infrastructure/database/number_binding.py"
    )
    assert spec and spec.loader
    numeric = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(numeric)
    package = ModuleType(package_name)
    package.__path__ = []
    return namespace["get_root_rate"], {
        package_name: package,
        "_root_rate_read_stage_source.infrastructure.database.number_binding": numeric,
    }


class RootRateReadStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rate_method, cls.modules = load_root_rate()

    def setUp(self):
        self.connection = mysql_client.connect(":memory:")
        self.connection.row_factory = mysql_client.Row
        self.connection.execute(
            "SELECT 1"
        )
        self.connection.execute("INSERT INTO user_xiuxian VALUES('u',40)")
        self.selects = []
        self.connection.set_trace_callback(
            lambda statement: self.selects.append(statement)
            if statement.lstrip().upper().startswith("SELECT") else None
        )

        def read_profile(user_id):
            row = self.connection.execute(
                "SELECT * FROM user_xiuxian WHERE user_id=?", (user_id,)
            ).fetchone()
            return dict(row) if row is not None else None

        self.manager = SimpleNamespace(get_user_info_with_id=read_profile)
        self.rate = MethodType(type(self).rate_method, self.manager)
        self.module_patch = patch.dict(sys.modules, self.modules)
        self.module_patch.start()
        self.addCleanup(self.module_patch.stop)
        self.addCleanup(self.connection.close)


if __name__ == "__main__":
    unittest.main()
