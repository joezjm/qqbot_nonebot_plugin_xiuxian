"""项目配置的唯一读取入口：只读 NoneBot 的 ``.env`` 体系文件，不读进程环境变量。

读取的文件与 NoneBot 实际加载的一致：driver 已初始化时取 ``driver.config._env_file``
（默认 ``(".env", ".env.{ENVIRONMENT}")``）；没有 driver（维护 CLI、脚本）时按 NoneBot
约定，从当前目录的 ``.env`` 读 ``ENVIRONMENT``（缺省 ``prod``），再叠加
``.env.{ENVIRONMENT}``。后面的文件覆盖前面的同名键，键名不区分大小写。

``export``、systemd ``Environment=``、``docker --env-file`` 等进程环境变量一律忽略。
文件按路径缓存一次，修改 ``.env`` 后需重启生效（与 NoneBot 自身配置一致）。

本模块只依赖标准库和 python-dotenv，不做包内相对导入：测试引导可以在导入插件包
之前单独加载它，并通过 :func:`install_overlay` 注入覆盖层。生产代码不得调用覆盖层接口。
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Mapping
from pathlib import Path
from threading import RLock
from typing import Any

from dotenv import dotenv_values

_TRUE = frozenset({"1", "true", "yes", "on"})
_FALSE = frozenset({"0", "false", "no", "off", ""})

_lock = RLock()
_cache: dict[tuple[Path, ...], dict[str, str]] = {}
_overlay: Callable[[], Mapping[str, Any]] | None = None


def _normalize_files(configured: Any) -> tuple[str, ...] | None:
    if configured is None:
        return None
    if isinstance(configured, (str, os.PathLike)):
        return (os.fspath(configured),)
    if isinstance(configured, (list, tuple)):
        return tuple(os.fspath(item) for item in configured if isinstance(item, (str, os.PathLike)) and str(item))
    return None


def _driver_env_files() -> tuple[str, ...] | None:
    try:
        from nonebot import get_driver

        config = get_driver().config
    except Exception:
        return None
    return _normalize_files(getattr(config, "_env_file", None))


def read_env_file(path: str | os.PathLike[str]) -> dict[str, str]:
    """解析单个 dotenv 文件；键转大写，无 ``=`` 的键忽略，文件不存在返回空。"""
    target = Path(path).expanduser()
    if not target.is_file():
        return {}
    values = dotenv_values(target, encoding="utf-8")
    return {str(key).upper(): str(value) for key, value in values.items() if value is not None}


def env_files(cwd: str | os.PathLike[str] | None = None) -> tuple[Path, ...]:
    """返回按优先级从低到高排列的 env 文件路径（不要求文件存在）。"""
    base = Path(cwd) if cwd is not None else Path.cwd()
    names = _driver_env_files() if cwd is None else None
    if names is None:
        environment = (read_env_file(base / ".env").get("ENVIRONMENT") or "prod").strip() or "prod"
        names = (".env", f".env.{environment}")
    resolved: list[Path] = []
    for name in names:
        path = Path(name).expanduser()
        resolved.append(path if path.is_absolute() else base / path)
    return tuple(resolved)


def _file_values(files: tuple[Path, ...]) -> dict[str, str]:
    with _lock:
        cached = _cache.get(files)
        if cached is None:
            cached = {}
            for path in files:
                cached.update(read_env_file(path))
            _cache[files] = cached
        return cached


def values() -> dict[str, str]:
    """当前生效的全部键值（键为大写）。"""
    merged = dict(_file_values(env_files()))
    provider = _overlay
    if provider is not None:
        for key, value in dict(provider()).items():
            if value is None:
                merged.pop(str(key).upper(), None)
            else:
                merged[str(key).upper()] = str(value)
    return merged


def get(name: str, default: str | None = None) -> str | None:
    """按键名（不区分大小写）读取原始字符串；未配置返回 ``default``。"""
    key = str(name).upper()
    provider = _overlay
    if provider is not None:
        overlay = provider()
        if key in overlay:
            value = overlay[key]
            return default if value is None else str(value)
    value = _file_values(env_files()).get(key)
    return default if value is None else value


def contains(name: str) -> bool:
    return get(name) is not None


def get_str(name: str, default: str = "") -> str:
    value = get(name)
    return default if value is None else value.strip()


def get_bool(name: str, default: bool = False) -> bool:
    """``1/true/yes/on`` 为真，``0/false/no/off/空`` 为假；未配置或无法识别时取默认。"""
    value = get(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in _TRUE:
        return True
    if normalized in _FALSE:
        return False
    return default


def get_int(name: str, default: int, *, minimum: int | None = None) -> int:
    value = get(name)
    try:
        result = int(float(value.strip())) if value is not None and value.strip() else default
    except ValueError:
        result = default
    return max(minimum, result) if minimum is not None else result


def get_float(name: str, default: float, *, minimum: float | None = None) -> float:
    value = get(name)
    try:
        result = float(value.strip()) if value is not None and value.strip() else default
    except ValueError:
        result = default
    return max(minimum, result) if minimum is not None else result


def config_value(name: str, default: Any = None) -> Any:
    """与 NoneBot 处理自定义配置一致：非空值先尝试按 JSON 解码，失败按字符串返回。"""
    value = get(name)
    if value is None:
        return default
    stripped = value.strip()
    if not stripped:
        return value
    try:
        return json.loads(stripped)
    except ValueError:
        return value


def config_mapping(prefix: str = "") -> dict[str, Any]:
    """以小写键返回（可按前缀过滤的）JSON 解码后的配置，供 pydantic 模型解析。"""
    wanted = prefix.upper()
    return {key.lower(): config_value(key) for key in values() if key.startswith(wanted)}


def reload() -> None:
    """丢弃文件缓存；下次读取重新解析 env 文件。"""
    with _lock:
        _cache.clear()


def install_overlay(provider: Callable[[], Mapping[str, Any]] | None) -> None:
    """仅供测试：安装优先级最高的覆盖层（值为 ``None`` 表示视为未配置）；传 ``None`` 卸载。"""
    global _overlay
    _overlay = provider


__all__ = [
    "config_mapping",
    "config_value",
    "contains",
    "env_files",
    "get",
    "get_bool",
    "get_float",
    "get_int",
    "get_str",
    "install_overlay",
    "read_env_file",
    "reload",
    "values",
]
