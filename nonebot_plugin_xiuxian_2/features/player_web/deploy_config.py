"""管理端“玩家网页端部署配置”：读取 / 保存 ``.env`` 中的部署键，查询并提交重启。

写入只经 ``infrastructure.config.env_file`` 的白名单与值校验；运行期不重读文件，保存后
页面同时给出“已保存（.env）”与“当前生效（启动快照）”，不一致时标待重启。审计只记键名
和操作者，不记值。本模块不导入任何框架，HTTP 与 NoneBot 依赖由适配层注入。
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from ...core.player_reasons import REASONS
from ...infrastructure.config.env_file import (
    EnvFileError,
    EnvValue,
    EnvWriteResult,
    read_env_values,
    validate_env_value,
    write_env_values,
)
from .settings import PUBLIC_BASE_URL_ENV, PlayerWebSettings, validate_public_base_url

_logger = logging.getLogger(__name__)

ENV_HEADER = "# 修仙玩家网页端（由管理面板写入，重启生效）"
AUDIT_OPERATION = "player_web.deploy_config"
PLACEHOLDER_DOMAIN = "your-domain.example.com"


@dataclass(frozen=True)
class DeployField:
    key: str
    label: str
    placeholder: str
    validator: Callable[[Any], tuple[str, str | None]]


DEPLOY_FIELDS: tuple[DeployField, ...] = (
    DeployField(
        key=PUBLIC_BASE_URL_ENV,
        label="公网访问地址（反向代理域名）",
        placeholder="https://xiuxian.example.com",
        validator=validate_public_base_url,
    ),
)
DEPLOY_KEYS: tuple[str, ...] = tuple(field.key for field in DEPLOY_FIELDS)

SOURCE_ENVIRON = "environ"
SOURCE_ENV_FILE = "env_file"
SOURCE_UNSET = "unset"

STATE_DISABLED = "disabled"
STATE_CONFIG_INVALID = "config_invalid"
STATE_NOT_STARTED = "not_started"
STATE_RUNNING = "running"
STATE_FAILED = "failed"
STATE_STOPPED = "stopped"
STATE_TEXT = {
    STATE_DISABLED: "未启用",
    STATE_CONFIG_INVALID: "配置不合法，未启动",
    STATE_NOT_STARTED: "未启动",
    STATE_RUNNING: "运行中",
    STATE_FAILED: "启动失败",
    STATE_STOPPED: "已停止",
}


@dataclass(frozen=True)
class RuntimeSnapshot:
    """启动时一次性读取的配置快照：校验后的设置 + 公网地址原值与来源。"""

    settings: PlayerWebSettings
    public_base_url_raw: str
    public_base_url_source: str


@dataclass(frozen=True)
class DeployConfigResponse:
    body: dict[str, Any]
    status_code: int = 200


def _locator() -> str:
    return uuid.uuid4().hex[:12]


def _failure(reason: str, message: str, status: int, **extra: Any) -> DeployConfigResponse:
    return DeployConfigResponse({"success": False, "reason": reason, "error": message, **extra}, status)


def _upstream_host(host: str) -> str:
    if host in {"", "0.0.0.0", "::", "[::]"}:
        return "127.0.0.1"
    return f"[{host}]" if ":" in host and not host.startswith("[") else host


def proxy_examples(public_base_url: str, settings: PlayerWebSettings) -> dict[str, str]:
    """反向代理配置示例（Nginx / Caddy），转发到玩家端监听地址。"""
    domain = public_base_url.removeprefix("https://") if public_base_url else PLACEHOLDER_DOMAIN
    server_name = domain.rsplit(":", 1)[0] if domain.count(":") == 1 else domain
    upstream = f"{_upstream_host(settings.host)}:{settings.port}"
    nginx = "\n".join(
        (
            "server {",
            "    listen 443 ssl;",
            f"    server_name {server_name};",
            "    # ssl_certificate / ssl_certificate_key 按你的证书填写",
            "    location / {",
            f"        proxy_pass http://{upstream};",
            "        proxy_set_header Host $host;",
            "        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;",
            "        proxy_set_header X-Forwarded-Proto $scheme;",
            "    }",
            "}",
        )
    )
    caddy = "\n".join((f"{domain} {{", f"    reverse_proxy {upstream}", "}"))
    return {"nginx": nginx, "caddy": caddy, "upstream": upstream}


class PlayerWebDeployConfigApplication:
    def __init__(
        self,
        *,
        env_file: Callable[[], Path],
        runtime_snapshot: Callable[[], RuntimeSnapshot],
        server_status: Callable[[], Mapping[str, Any]],
        environ: Callable[[], Mapping[str, str]],
        detect_restart: Callable[[Path], dict[str, Any]],
        schedule_restart: Callable[[dict[str, Any]], bool],
        project_root: Callable[[], Path],
        record_audit: Callable[..., None],
        read_env: Callable[[Path, Iterable[str]], Mapping[str, EnvValue | None]] = read_env_values,
        write_env: Callable[..., EnvWriteResult] = write_env_values,
        now: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._env_file = env_file
        self._runtime_snapshot = runtime_snapshot
        self._server_status = server_status
        self._environ = environ
        self._detect_restart = detect_restart
        self._schedule_restart = schedule_restart
        self._project_root = project_root
        self._record_audit = record_audit
        self._read_env = read_env
        self._write_env = write_env
        self._now = now

    def _env_failure(self, action: str, exc: EnvFileError) -> DeployConfigResponse:
        locator = _locator()
        _logger.warning("[玩家网页] %s部署配置失败：reason=%s 定位号=%s %s", action, exc.reason, locator, exc.message)
        return _failure(exc.reason, f"{exc.message}（定位号 {locator}）", 500, locator=locator)

    def _unexpected_failure(self, action: str) -> DeployConfigResponse:
        locator = _locator()
        _logger.exception("[玩家网页] %s部署配置异常：定位号=%s", action, locator)
        return _failure(
            "deploy_config_unavailable", f"{action}部署配置失败（定位号 {locator}）", 500, locator=locator
        )

    def _runtime(self, snapshot: RuntimeSnapshot) -> dict[str, Any]:
        settings = snapshot.settings
        status = dict(self._server_status() or {})
        state = str(status.get("state") or STATE_NOT_STARTED)
        rejection = settings.issue_rejection()
        return {
            "state": state,
            "state_text": STATE_TEXT.get(state, state),
            "reason": str(status.get("reason") or ""),
            "listen": str(status.get("listen") or f"{settings.host}:{settings.port}"),
            "enabled": settings.enabled,
            "problems": [{"field": field, "message": message} for field, message in settings.problems],
            "issue_rejection": rejection,
            "issue_rejection_text": REASONS.get(rejection, "") if rejection else "",
        }

    def get(self) -> DeployConfigResponse:
        try:
            path = self._env_file()
            saved = self._read_env(path, DEPLOY_KEYS)
            snapshot = self._runtime_snapshot()
            environ = self._environ()
        except EnvFileError as exc:
            return self._env_failure("读取", exc)
        except Exception:
            return self._unexpected_failure("读取")

        fields = []
        preview_url = ""
        for spec in DEPLOY_FIELDS:
            item = saved.get(spec.key)
            saved_raw = item.value if item is not None else ""
            saved_normalized, saved_error = spec.validator(saved_raw)
            effective_raw = snapshot.public_base_url_raw
            effective_normalized = snapshot.settings.public_base_url
            overridden = spec.key in environ
            saved_compare = saved_normalized or saved_raw
            effective_compare = effective_normalized or effective_raw
            fields.append(
                {
                    "key": spec.key,
                    "label": spec.label,
                    "placeholder": spec.placeholder,
                    "saved": saved_raw,
                    "saved_present": item is not None,
                    "saved_error": saved_error,
                    "occurrences": item.occurrences if item is not None else 0,
                    "effective": effective_raw,
                    "effective_error": snapshot.settings.public_base_url_error,
                    "effective_source": snapshot.public_base_url_source,
                    "overridden_by_environ": overridden,
                    "pending_restart": (not overridden) and saved_compare != effective_compare,
                }
            )
            preview_url = saved_normalized or effective_normalized
        return DeployConfigResponse(
            {
                "success": True,
                "env_file": str(path),
                "env_file_exists": path.exists(),
                "fields": fields,
                "runtime": self._runtime(snapshot),
                "proxy_examples": proxy_examples(preview_url, snapshot.settings),
            }
        )

    def save(self, payload: object, *, actor: str) -> DeployConfigResponse:
        if not isinstance(payload, Mapping):
            return _failure("invalid_payload", "请求格式不正确", 400)
        values = payload.get("values") or {}
        clear = payload.get("clear") or []
        if not isinstance(values, Mapping) or not isinstance(clear, (list, tuple)):
            return _failure("invalid_payload", "请求格式不正确", 400)
        unknown = sorted({str(key) for key in [*values.keys(), *clear] if key not in DEPLOY_KEYS})
        if unknown:
            return _failure("unknown_key", f"不允许修改的配置项：{', '.join(unknown)}", 400)

        specs = {spec.key: spec for spec in DEPLOY_FIELDS}
        updates: dict[str, str] = {key: "" for key in clear}
        errors: dict[str, str] = {}
        for key, value in values.items():
            if key in updates or value is None:
                continue
            text = str(value).strip()
            if not text:
                continue
            problem = validate_env_value(text)
            normalized, error = (text, problem) if problem else specs[key].validator(text)
            if error:
                errors[key] = error
                continue
            updates[key] = normalized
        if errors:
            return _failure(
                "invalid_value",
                "；".join(f"{specs[key].label}：{message}" for key, message in errors.items()),
                400,
                errors=errors,
            )
        if not updates:
            return DeployConfigResponse({"success": True, "changed": [], "message": "没有需要保存的修改。"})

        try:
            environ = self._environ()
            path = self._env_file()
            result = self._write_env(
                path, updates, allowed_keys=DEPLOY_KEYS, header=ENV_HEADER, now=self._now()
            )
        except EnvFileError as exc:
            return self._env_failure("保存", exc)
        except Exception:
            return self._unexpected_failure("保存")

        changed = sorted(updates)
        audit_recorded = True
        try:
            self._record_audit(
                operation_id=f"{AUDIT_OPERATION}:{','.join(changed)}"[:128],
                actor=str(actor or ""),
                status=200,
            )
        except Exception:
            audit_recorded = False
            locator = _locator()
            _logger.exception("[玩家网页] 部署配置已保存但审计写入失败：keys=%s 定位号=%s", ",".join(changed), locator)

        overridden = [key for key in changed if key in environ]
        notes = [f"已保存到 {result.path}，重启后生效。"]
        if result.duplicates:
            notes.append(f"文件中 {', '.join(result.duplicates)} 出现多次，已替换最后一次（生效的那一行）。")
        if overridden:
            notes.append(f"{', '.join(overridden)} 已由系统环境变量设置，修改 .env 不会生效。")
        return DeployConfigResponse(
            {
                "success": True,
                "changed": changed,
                "cleared": sorted(key for key, value in updates.items() if value == ""),
                "env_file": str(result.path),
                "backup": str(result.backup) if result.backup else "",
                "duplicates": list(result.duplicates),
                "overridden_by_environ": overridden,
                "audit_recorded": audit_recorded,
                "message": "".join(notes),
            }
        )

    def restart_capability(self) -> dict[str, Any]:
        capability = self._detect_restart(self._project_root())
        return {
            "success": True,
            "automatic": bool(capability.get("automatic")),
            "mode": capability.get("mode"),
            "message": capability.get("message"),
        }

    def restart(self, confirm: object) -> DeployConfigResponse:
        if confirm is not True:
            return _failure("confirm_required", "需要明确确认重启", 400)
        capability = self._detect_restart(self._project_root())
        if not capability.get("automatic"):
            return _failure(
                "restart_unsupported",
                str(capability.get("message") or "当前启动方式不支持自动重启"),
                409,
                automatic=False,
                mode=capability.get("mode"),
            )
        if not self._schedule_restart(capability):
            return _failure("restart_submit_failed", "无法提交重启任务", 500)
        return DeployConfigResponse(
            {"success": True, "scheduled": True, "message": "重启任务已提交，页面连接将暂时中断。"}
        )


__all__ = [
    "AUDIT_OPERATION",
    "DEPLOY_FIELDS",
    "DEPLOY_KEYS",
    "ENV_HEADER",
    "DeployConfigResponse",
    "DeployField",
    "PlayerWebDeployConfigApplication",
    "RuntimeSnapshot",
    "STATE_TEXT",
    "proxy_examples",
]
