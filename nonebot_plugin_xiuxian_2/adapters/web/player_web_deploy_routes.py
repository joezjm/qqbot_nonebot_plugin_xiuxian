"""管理面板：玩家网页端部署配置（写 ``.env``，重启生效）。

登录与 CSRF 由面板全局 ``before_request`` 统一校验，权限见 ``access.WEB_ENDPOINT_PERMISSIONS``。
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from nonebot import get_driver

from ...features.player_web.deploy_config import PlayerWebDeployConfigApplication
from ...infrastructure.config.env_file import locate_env_file
from ...paths import get_paths
from ..player_web import runtime as player_web_runtime
from .core import app, jsonify, request, session
from .qq_restart import detect_restart, schedule_restart

DEPLOY_CONFIG_PATH = "/api/player-web/deploy-config"


def _env_file() -> Path:
    return locate_env_file(getattr(get_driver().config, "_env_file", None), Path.cwd())


def _record_audit(*, operation_id: str, actor: str, status: int) -> None:
    from ...infrastructure.observability import AuditLogger

    AuditLogger(get_paths().game_db).record(
        request_id=uuid.uuid4().hex,
        method="POST",
        path=DEPLOY_CONFIG_PATH,
        status=status,
        actor=actor,
        operation_id=operation_id,
    )


_application = PlayerWebDeployConfigApplication(
    env_file=_env_file,
    runtime_snapshot=player_web_runtime.snapshot,
    server_status=player_web_runtime.server_status,
    environ=lambda: os.environ,
    detect_restart=detect_restart,
    schedule_restart=schedule_restart,
    project_root=Path.cwd,
    record_audit=_record_audit,
)


@app.route("/api/player-web/deploy-config", methods=["GET"])
def player_web_deploy_config():
    result = _application.get()
    return jsonify(result.body), result.status_code


@app.route("/api/player-web/deploy-config", methods=["POST"])
def player_web_deploy_config_save():
    payload = request.get_json(silent=True)
    result = _application.save(payload, actor=str(session.get("admin_id") or ""))
    return jsonify(result.body), result.status_code


@app.route("/api/player-web/restart-capability")
def player_web_restart_capability():
    return jsonify(_application.restart_capability())


@app.route("/api/player-web/restart", methods=["POST"])
def player_web_restart():
    payload = request.get_json(silent=True) or {}
    result = _application.restart(payload.get("confirm") if isinstance(payload, dict) else None)
    return jsonify(result.body), result.status_code
