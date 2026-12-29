from __future__ import annotations

from ...infrastructure.config import project_env

_TRUE_VALUES = {"1", "true", "yes", "on"}
_FALSE_VALUES = {"0", "false", "no", "off"}


def web_enabled_from_env() -> bool:
    """读取 ``.env`` 中的 ``XIUXIAN_WEB_STATUS``；未配置时默认开启。"""
    value = project_env.get_str("XIUXIAN_WEB_STATUS", "true").lower()
    if value in _TRUE_VALUES:
        return True
    if value in _FALSE_VALUES:
        return False
    raise ValueError(
        "XIUXIAN_WEB_STATUS 必须为 true/false、1/0、yes/no 或 on/off"
    )
