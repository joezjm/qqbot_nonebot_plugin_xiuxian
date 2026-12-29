from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2 import paths as paths_module

configure_paths = paths_module.configure_paths
configure_paths_from_nonebot = paths_module.configure_paths_from_nonebot
get_paths = paths_module.get_paths
reset_paths_for_test = paths_module.reset_paths_for_test


class XiuxianPathsTests(unittest.TestCase):
    def tearDown(self) -> None:
        reset_paths_for_test()

    def test_default_uses_current_working_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {}, clear=False), patch.object(Path, "cwd", return_value=Path(directory)):
                os.environ.pop("XIUXIAN_DATA_DIR", None)
                reset_paths_for_test()

                paths = get_paths()

        self.assertEqual(paths.data, Path(directory) / "data" / "xiuxian")

    def test_environment_override_is_resolved(self) -> None:
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ,
            {"XIUXIAN_DATA_DIR": directory},
        ):
            reset_paths_for_test()

            paths = get_paths()

        self.assertEqual(paths.data, Path(directory).resolve())
        self.assertEqual(paths.game_db, Path(directory).resolve() / "xiuxian.db")
        self.assertEqual(paths.message_db, Path(directory).resolve() / "message.db")

    def test_explicit_configuration_wins_over_environment(self) -> None:
        with tempfile.TemporaryDirectory() as explicit, tempfile.TemporaryDirectory() as environment:
            with patch.dict(os.environ, {"XIUXIAN_DATA_DIR": environment}):
                paths = configure_paths(explicit)

        self.assertEqual(paths.data, Path(explicit).resolve())
        self.assertEqual(paths.backups, Path(explicit).resolve() / "backups")

    def test_nonebot_startup_reads_data_dir_from_env_file(self) -> None:
        class Config:
            # driver.config mixes in the process environment, so it is ignored.
            xiuxian_data_dir = "/ignored/driver/config"

        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as directory:
            Path(root, ".env").write_text(f"XIUXIAN_DATA_DIR={directory}\n", encoding="utf-8")
            with patch.dict(os.environ, {}, clear=False), patch.object(Path, "cwd", return_value=Path(root)):
                os.environ.pop("XIUXIAN_DATA_DIR", None)
                paths = configure_paths_from_nonebot(Config())

        self.assertEqual(paths.data, Path(directory).resolve())
        self.assertEqual(paths.players, Path(directory).resolve() / "players")
