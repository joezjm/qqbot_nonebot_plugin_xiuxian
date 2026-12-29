"""项目配置只读 NoneBot .env 文件、不读进程环境变量的契约。"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.config import project_env


class ProjectEnvTest(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.root = Path(self._directory.name)
        self.addCleanup(self._directory.cleanup)
        project_env.reload()
        self.addCleanup(project_env.reload)

    def test_environment_file_overrides_base_file_and_process_environment_is_ignored(self) -> None:
        (self.root / ".env").write_text("ENVIRONMENT=dev\nXIUXIAN_WEB_PORT=1111\nxiuxian_priority=5\n", encoding="utf-8")
        (self.root / ".env.dev").write_text(
            'XIUXIAN_WEB_PORT=2222\nXIUXIAN_WEB_TERMINAL_PASSWORD="secret value"\n', encoding="utf-8"
        )
        files = project_env.env_files(self.root)
        self.assertEqual(files, (self.root / ".env", self.root / ".env.dev"))

        project_env.install_overlay(None)
        self.addCleanup(project_env.install_overlay, lambda: os.environ)
        with patch.object(project_env, "env_files", lambda cwd=None: files), patch.dict(
            os.environ, {"XIUXIAN_WEB_PORT": "9999", "XIUXIAN_MYSQL_USER": "from-shell"}
        ):
            self.assertEqual(project_env.get("XIUXIAN_WEB_PORT"), "2222")
            self.assertEqual(project_env.get("xiuxian_web_terminal_password"), "secret value")
            self.assertIsNone(project_env.get("XIUXIAN_MYSQL_USER"))
            self.assertEqual(project_env.get_int("XIUXIAN_PRIORITY", 2), 5)
            self.assertEqual(project_env.config_mapping("XIUXIAN_")["xiuxian_priority"], 5)

    def test_environment_defaults_to_prod_without_driver(self) -> None:
        (self.root / ".env").write_text("XIUXIAN_WEB_STATUS=false\n", encoding="utf-8")
        self.assertEqual(project_env.env_files(self.root), (self.root / ".env", self.root / ".env.prod"))

    def test_typed_helpers_fall_back_to_defaults(self) -> None:
        overlay = {"FLAG": "off", "BROKEN": "maybe", "NUMBER": "abc", "LIST": '["1", "2"]', "UNSET": None}
        project_env.install_overlay(lambda: overlay)
        self.addCleanup(project_env.install_overlay, lambda: os.environ)
        self.assertFalse(project_env.get_bool("FLAG", True))
        self.assertTrue(project_env.get_bool("BROKEN", True))
        self.assertEqual(project_env.get_int("NUMBER", 7), 7)
        self.assertEqual(project_env.config_value("LIST"), ["1", "2"])
        self.assertIsNone(project_env.get("UNSET"))
        self.assertFalse(project_env.contains("UNSET"))


if __name__ == "__main__":
    unittest.main()
