from __future__ import annotations

import ast
import importlib.util
import json
import os
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import tests  # Isolate data before importing the plugin.

from nonebot_plugin_xiuxian_2.infrastructure.config import upgrade
from nonebot_plugin_xiuxian_2.infrastructure.filesystem import startup_upgrade as recovery


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "nonebot_plugin_xiuxian_2"
OLD_COMMIT = "3cb3bd141583e707c505fc3f5ac5fc796a934d18"  # v1.3.24
OLD_CONFIG = '''raise RuntimeError("never execute the legacy config")
class XiuConfig:
    def __init__(self):
        self.response_group = False
        self.shield_group = []
        self.shield_private = False
        self.img_type = "jpeg"
        self.put_bot = ["fixture-bot"]
        self.group_welcome_msg = "custom\\nwelcome"
        self.limit = 37
        self.custom_deployment_field = "keep-me"
'''
NEW_CONFIG = '''class XiuConfig:
    def __init__(self):
        self.response_group = True
        self.shield_group = ["default-a", "default-b"]
        self.shield_private = True
        self.img_type = "webp"
        self.put_bot = ["fixture-bot"]
        self.group_welcome_msg = "default"
        self.limit = 100
        self.new_field = True
'''


def _old_class(path, name, namespace):
    """Execute the actual historical implementation, not a re-created updater."""
    source = subprocess.run(
        ["git", "show", f"{OLD_COMMIT}:nonebot_plugin_xiuxian_2/{path}"],
        cwd=ROOT, check=True, capture_output=True, text=True, timeout=10,
    ).stdout
    node = next(node for node in ast.parse(source).body if isinstance(node, ast.ClassDef) and node.name == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), path, "exec"), namespace)
    return namespace[name]


class StartupLayoutRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="startup-layout-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.package = self.root / "installed/nonebot_plugin_xiuxian_2"
        self.legacy = self.package / "xiuxian"
        self.old = self.legacy / "xiuxian_config.py"
        self.current = self.package / "infrastructure/config/main.py"
        self.backups = self.root / "data/xiuxian/backups"
        self.old.parent.mkdir(parents=True)
        self.current.parent.mkdir(parents=True)
        self.old.write_text(OLD_CONFIG, encoding="utf-8")
        self.current.write_text(NEW_CONFIG, encoding="utf-8")
        self.data = self.backups.parent
        self.data.mkdir(parents=True, exist_ok=True)
        (self.data / "untouched.json").write_bytes(b'{"runtime":true}')

    def recover(self):
        return recovery.recover_legacy_layout(self.package, self.backups)

    def values(self):
        return upgrade._assignments(self.current.read_text(encoding="utf-8"))

    def assert_preserved(self):
        values = self.values()
        for name, value in upgrade._assignments(OLD_CONFIG).items():
            self.assertEqual(ast.dump(values[name]), ast.dump(value), name)
        self.assertTrue(ast.literal_eval(values["new_field"]))

    def receipt(self):
        path = next(self.backups.glob("source_layout/*/receipt.json"))
        return path, json.loads(path.read_text(encoding="utf-8"))


    def install_startup_fixture(self, package):
        files = (
            "__init__.py", "paths.py", "infrastructure/filesystem/__init__.py",
            "infrastructure/filesystem/atomic.py", "infrastructure/filesystem/layout_upgrade.py",
            "infrastructure/filesystem/startup_upgrade.py", "infrastructure/config/upgrade.py",
            "infrastructure/config/project_env.py",
            "infrastructure/config/main.py", "features/admin/config_application.py",
            "features/admin/config_repository.py",
        )
        for relative in files:
            destination = package / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PACKAGE / relative, destination)
        # Small import fixture: omit unrelated database/framework composition.
        for relative in ("infrastructure", "infrastructure/config", "features", "features/admin"):
            (package / relative / "__init__.py").write_text("")
        early = package / "adapters/nonebot/transport/early_inject.py"
        early.parent.mkdir(parents=True)
        early.write_text('''def force_builtin_qq_adapter():
    import ast
    import os
    from pathlib import Path
    from nonebot_plugin_xiuxian_2.infrastructure.config.main import XiuConfig
    config = XiuConfig()
    assert config.response_group is False
    assert config.shield_group == []
    assert config.shield_private is False
    assert config.img_type == "jpeg"
    assert not Path(__file__).resolve().parents[3].joinpath("xiuxian").exists()
    tree = ast.parse(Path(os.environ["FILTER_SOURCE"]).read_text())
    snapshots = [node for node in tree.body if isinstance(node, ast.Assign)
                 and any(isinstance(target, ast.Name) and target.id in
                         {"put_bot", "shield_group", "response_group", "shield_private"}
                         for target in node.targets)]
    scope = {"XiuConfig": XiuConfig}
    exec(compile(ast.Module(body=snapshots, type_ignores=[]), "events-snapshots", "exec"), scope)
    assert scope["response_group"] is False
    assert scope["shield_group"] == []
    assert scope["shield_private"] is False
    Path(os.environ["EARLY_EVIDENCE"]).write_text("first-config-and-filter-snapshots-preserved")
''')
    def assert_fresh_start(self):
        evidence = self.root / "early.txt"
        command = "import nonebot_plugin_xiuxian_2; print('startup-import-ok')"
        # The plugin reads XIUXIAN_DATA_DIR only from the .env file in the working directory.
        (self.root / ".env").write_text(f"XIUXIAN_DATA_DIR={self.data}\n", encoding="utf-8")
        environment = {key: value for key, value in os.environ.items() if key != "XIUXIAN_DATA_DIR"} | {
            "PYTHONPATH": str(self.package.parent),
            "EARLY_EVIDENCE": str(evidence), "FILTER_SOURCE": str(PACKAGE / "adapters/nonebot/events.py"),
        }
        result = subprocess.run([sys.executable, "-c", command], cwd=self.root,
                                env=environment, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(evidence.read_text(), "first-config-and-filter-snapshots-preserved")
        self.assertFalse(list(self.data.rglob("*.db")))

    def test_first_real_config_import_precedes_qq_and_filter_snapshot(self):
        self.install_startup_fixture(self.package)
        self.assert_fresh_start()


if __name__ == "__main__":
    unittest.main()
