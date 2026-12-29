"""玩家网页端运行期状态：启动时一次性读取的配置快照，以及玩家端 server 的状态。

公网访问地址只读 NoneBot 的 env 文件（``.env`` / ``.env.{ENVIRONMENT}``），不读进程环境变量。
快照首次访问时生成，之后不重读；管理端改 ``.env`` 后需重启才生效。
"""

from __future__ import annotations

import threading
from typing import Any, Mapping

from ...features.player_web.deploy_config import (
    SOURCE_ENV_FILE,
    SOURCE_UNSET,
    STATE_CONFIG_INVALID,
    STATE_DISABLED,
    STATE_NOT_STARTED,
    RuntimeSnapshot,
)
from ...features.player_web.application import PlayerWebApplication
from ...infrastructure.config import project_env
from ...features.player_web.settings import PUBLIC_BASE_URL_ENV, load_player_web_settings

_lock = threading.Lock()
_snapshot: RuntimeSnapshot | None = None
_status: dict[str, str] | None = None
_application: PlayerWebApplication | None = None


def _env_values(environ: Mapping[str, str] | None) -> Mapping[str, str]:
    """``environ`` 仅供测试注入；缺省读取 env 文件的当前值。"""
    return project_env.values() if environ is None else environ


def read_public_base_url(environ: Mapping[str, str] | None = None) -> tuple[str, str]:
    """返回 ``(原值, 来源)``，来源为 ``env_file`` / ``unset``。"""
    env = _env_values(environ)
    if PUBLIC_BASE_URL_ENV not in env:
        return "", SOURCE_UNSET
    return str(env.get(PUBLIC_BASE_URL_ENV) or ""), SOURCE_ENV_FILE


def admin_web_port(environ: Mapping[str, str] | None = None) -> int | None:
    env = _env_values(environ)
    try:
        return int(str(env.get("XIUXIAN_WEB_PORT", "5888")).strip())
    except ValueError:
        return None


def build_snapshot(
    config: Any = None,
    *,
    environ: Mapping[str, str] | None = None,
    pool_size: int | None = None,
) -> RuntimeSnapshot:
    raw, source = read_public_base_url(environ)
    settings = load_player_web_settings(
        config, public_base_url=raw, pool_size=pool_size, admin_web_port=admin_web_port(environ)
    )
    return RuntimeSnapshot(settings=settings, public_base_url_raw=raw, public_base_url_source=source)


def snapshot() -> RuntimeSnapshot:
    global _snapshot
    with _lock:
        if _snapshot is None:
            _snapshot = build_snapshot()
        return _snapshot


def application() -> PlayerWebApplication:
    """QQ 指令、帮助按钮与玩家端共用的应用实例（同一份启动快照与复用缓存）。"""
    global _application
    current = snapshot()
    with _lock:
        if _application is None:
            _application = PlayerWebApplication(current.settings)
        return _application


def set_server_status(state: str, *, reason: str = "", listen: str = "") -> None:
    global _status
    with _lock:
        _status = {"state": state, "reason": reason, "listen": listen}


def server_status() -> dict[str, str]:
    with _lock:
        if _status is not None:
            return dict(_status)
    settings = snapshot().settings
    if not settings.enabled:
        state = STATE_DISABLED
    elif settings.problems:
        state = STATE_CONFIG_INVALID
    else:
        state = STATE_NOT_STARTED
    return {"state": state, "reason": "", "listen": f"{settings.host}:{settings.port}"}


def reset_for_tests() -> None:
    global _snapshot, _status, _application
    with _lock:
        _snapshot = None
        _status = None
        _application = None


__all__ = [
    "admin_web_port",
    "application",
    "build_snapshot",
    "read_public_base_url",
    "reset_for_tests",
    "server_status",
    "set_server_status",
    "snapshot",
]
