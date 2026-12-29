from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory


_PROJECT_ENV_MODULE = "nonebot_plugin_xiuxian_2.infrastructure.config.project_env"


def install_process_environment_overlay():
    """让测试继续用 ``os.environ`` 配置插件。

    生产代码只读 NoneBot 的 ``.env`` 文件；测试在导入插件包之前，按规范模块名
    单独预载 ``project_env``（它不做包内相对导入），再把进程环境注入为覆盖层，
    避免插件包初始化时先按仓库 ``.env`` 解析出生产数据目录。
    """
    module = sys.modules.get(_PROJECT_ENV_MODULE)
    if module is None:
        path = Path(__file__).resolve().parents[1].joinpath(*_PROJECT_ENV_MODULE.split(".")).with_suffix(".py")
        spec = importlib.util.spec_from_file_location(_PROJECT_ENV_MODULE, path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"无法加载 {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[_PROJECT_ENV_MODULE] = module
        spec.loader.exec_module(module)
    module.install_overlay(lambda: os.environ)
    return module


# These directories are created by the runtime and must never be copied into
# a test data directory.  Static JSON/image assets live beside them in the
# legacy layout, so the copy is intentionally file-based rather than a whole
# tree copy.
_RUNTIME_DIRS = {"backups", "cache", "logs", "players"}
_RUNTIME_FILES = {
    "blackhouse.json",
    "compatibility_hits.json",
    "message_db_config.json",
    "scheduler_overrides.json",
    "web_secret_key",
}
_DATABASE_SUFFIXES = (".db", ".db-shm", ".db-wal", ".sqlite", ".sqlite3")


@lru_cache(maxsize=4)
def _static_data_files(source_path: Path) -> tuple[tuple[Path, Path], ...]:
    files = []
    for path in source_path.rglob("*"):
        relative = path.relative_to(source_path)
        if any(part in _RUNTIME_DIRS for part in relative.parts):
            continue
        if not path.is_file():
            continue
        if path.name in _RUNTIME_FILES:
            continue
        if any(path.name.endswith(suffix) for suffix in _DATABASE_SUFFIXES):
            continue
        files.append((path, relative))
    return tuple(files)


def copy_static_data(source: str | os.PathLike[str], target: str | os.PathLike[str]) -> Path:
    """Overlay immutable repository assets onto an isolated data directory."""
    source_path = Path(source).resolve()
    target_path = Path(target).resolve()
    target_path.mkdir(parents=True, exist_ok=True)
    for path, relative in _static_data_files(source_path):
        destination = target_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    return target_path


@contextmanager
def isolated_data_dir():
    """Unittest equivalent of the pytest fixture."""
    with TemporaryDirectory(prefix="xiuxian-test-") as directory:
        previous = os.environ.get("XIUXIAN_DATA_DIR")
        data_dir = copy_static_data(
            Path(__file__).resolve().parents[1] / "data" / "xiuxian",
            Path(directory) / "data",
        )
        os.environ["XIUXIAN_DATA_DIR"] = str(data_dir)
        from nonebot_plugin_xiuxian_2.paths import configure_paths, reset_paths_for_test

        configure_paths(os.environ["XIUXIAN_DATA_DIR"])
        try:
            yield data_dir
        finally:
            if previous is None:
                os.environ.pop("XIUXIAN_DATA_DIR", None)
            else:
                os.environ["XIUXIAN_DATA_DIR"] = previous
            reset_paths_for_test()


__all__ = ["copy_static_data", "install_process_environment_overlay", "isolated_data_dir"]
