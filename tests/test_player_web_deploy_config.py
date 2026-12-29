"""玩家网页端部署配置：读取 / 保存 / 待重启 / 环境变量覆盖 / 审计 / 重启，以及管理面板路由边界。"""

from __future__ import annotations

import nonebot

nonebot.init()

import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from nonebot_plugin_xiuxian_2.adapters.player_web import runtime
from nonebot_plugin_xiuxian_2.adapters.web import access, core
from nonebot_plugin_xiuxian_2.adapters.web import player_web_deploy_routes as routes
from nonebot_plugin_xiuxian_2.features.player_web.deploy_config import (
    ENV_HEADER,
    DeployConfigResponse,
    PlayerWebDeployConfigApplication,
)
from nonebot_plugin_xiuxian_2.features.player_web.web import LEGACY_ROUTES
from nonebot_plugin_xiuxian_2.infrastructure.config.env_file import EnvFileError

KEY = "XIUXIAN_PLAYER_WEB_PUBLIC_BASE_URL"
CSRF = "player-web-deploy-csrf"


def _snapshot(public_base_url="", *, enabled=True):
    driver = SimpleNamespace(**({KEY.lower(): public_base_url} if public_base_url else {}))
    return runtime.build_snapshot({"player_web_enabled": enabled}, environ={}, driver_config=driver, pool_size=8)


class _AppCase(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory(prefix="xiuxian-pw-deploy-")
        self.root = Path(self._directory.name)
        self.path = self.root / "bot.env"
        self.audits: list[dict] = []
        self.environ: dict[str, str] = {}
        self.snapshot = _snapshot("https://running.example.com")
        self.status = {"state": "running", "reason": "", "listen": "127.0.0.1:5889"}
        self.capability = {"automatic": True, "mode": "manager", "command": "/srv/manage.sh", "message": "ok"}
        self.scheduled: list[dict] = []
        self.schedule_result = True

    def tearDown(self) -> None:
        self._directory.cleanup()

    def app(self, **overrides) -> PlayerWebDeployConfigApplication:
        options = dict(
            env_file=lambda: self.path,
            runtime_snapshot=lambda: self.snapshot,
            server_status=lambda: self.status,
            environ=lambda: self.environ,
            detect_restart=lambda root: dict(self.capability),
            schedule_restart=lambda capability: self.scheduled.append(capability) or self.schedule_result,
            project_root=lambda: self.root,
            record_audit=lambda **fields: self.audits.append(fields),
            now=lambda: datetime(2026, 12, 29, 18, 0, 0),
        )
        options.update(overrides)
        return PlayerWebDeployConfigApplication(**options)

    def field(self, body: dict) -> dict:
        (field,) = body["fields"]
        return field


class ReadTests(_AppCase):
    def test_saved_and_effective_match_without_pending_restart(self) -> None:
        self.path.write_text(f'{KEY}="https://running.example.com/"\n', encoding="utf-8")
        result = self.app().get()
        self.assertEqual(result.status_code, 200)
        body = result.body
        field = self.field(body)
        self.assertEqual(body["env_file"], str(self.path))
        self.assertTrue(body["env_file_exists"])
        self.assertEqual(field["saved"], "https://running.example.com/")
        self.assertEqual(field["effective"], "https://running.example.com")
        self.assertEqual(field["effective_source"], "env_file")
        self.assertFalse(field["pending_restart"])
        self.assertFalse(field["overridden_by_environ"])
        self.assertEqual(body["runtime"]["state_text"], "运行中")
        self.assertIsNone(body["runtime"]["issue_rejection"])
        self.assertIn("server_name running.example.com;", body["proxy_examples"]["nginx"])
        self.assertIn("proxy_pass http://127.0.0.1:5889;", body["proxy_examples"]["nginx"])
        self.assertIn("reverse_proxy 127.0.0.1:5889", body["proxy_examples"]["caddy"])

    def test_changed_file_is_pending_restart_and_invalid_values_are_explained(self) -> None:
        self.path.write_text(f"{KEY}=http://intranet.local\n", encoding="utf-8")
        field = self.field(self.app().get().body)
        self.assertTrue(field["pending_restart"])
        self.assertEqual(field["saved_error"], "公网访问地址必须以 https:// 开头")

    def test_environment_variable_override_is_reported_and_not_pending(self) -> None:
        self.environ = {KEY: "https://env.example.com"}
        self.snapshot = runtime.build_snapshot(
            {"player_web_enabled": True}, environ=self.environ, driver_config=SimpleNamespace(), pool_size=8
        )
        self.path.write_text(f"{KEY}=https://file.example.com\n", encoding="utf-8")
        field = self.field(self.app().get().body)
        self.assertTrue(field["overridden_by_environ"])
        self.assertFalse(field["pending_restart"])
        self.assertEqual((field["effective"], field["effective_source"]), ("https://env.example.com", "environ"))

    def test_missing_configuration_reports_issue_rejection(self) -> None:
        self.snapshot = _snapshot("", enabled=True)
        self.status = {}
        body = self.app().get().body
        self.assertFalse(body["env_file_exists"])
        self.assertEqual(self.field(body)["saved_present"], False)
        self.assertEqual(body["runtime"]["issue_rejection"], "player_web_not_configured")
        self.assertTrue(body["runtime"]["issue_rejection_text"])
        self.assertIn("your-domain.example.com", body["proxy_examples"]["caddy"])

    def test_read_failure_keeps_specific_reason_and_locator(self) -> None:
        def broken(path, keys):
            raise EnvFileError("env_read_failed", "读取 bot.env 失败：Permission denied")

        with self.assertLogs("nonebot_plugin_xiuxian_2.features.player_web.deploy_config", "WARNING"):
            result = self.app(read_env=broken).get()
        self.assertEqual(result.status_code, 500)
        self.assertEqual(result.body["reason"], "env_read_failed")
        self.assertIn("Permission denied", result.body["error"])
        self.assertIn(result.body["locator"], result.body["error"])


class SaveTests(_AppCase):
    def test_valid_value_is_normalized_backed_up_and_audited_without_value(self) -> None:
        self.path.write_text("DRIVER=~fastapi\n", encoding="utf-8")
        result = self.app().save({"values": {KEY: "  https://New.Example.com:443/  "}}, actor="admin-1")
        self.assertEqual(result.status_code, 200, result.body)
        self.assertEqual(result.body["changed"], [KEY])
        self.assertTrue(result.body["audit_recorded"])
        self.assertIn(str(self.path), result.body["message"])
        self.assertTrue(Path(result.body["backup"]).is_file())
        self.assertEqual(
            self.path.read_text(encoding="utf-8"),
            f'DRIVER=~fastapi\n\n{ENV_HEADER}\n{KEY}="https://new.example.com"\n',
        )
        self.assertEqual(self.audits, [{"operation_id": f"player_web.deploy_config:{KEY}", "actor": "admin-1", "status": 200}])
        self.assertNotIn("example.com", repr(self.audits))

    def test_saving_does_not_change_the_effective_snapshot(self) -> None:
        app = self.app()
        app.save({"values": {KEY: "https://new.example.com"}}, actor="admin-1")
        field = self.field(app.get().body)
        self.assertEqual(field["effective"], "https://running.example.com")
        self.assertEqual(field["saved"], "https://new.example.com")
        self.assertTrue(field["pending_restart"])

    def test_invalid_payloads_are_rejected_before_any_write(self) -> None:
        self.path.write_text("A=1\n", encoding="utf-8")
        cases = (
            (None, "invalid_payload"),
            ({"values": ["x"]}, "invalid_payload"),
            ({"values": {"XIUXIAN_OTHER": "x"}}, "unknown_key"),
            ({"clear": ["XIUXIAN_OTHER"]}, "unknown_key"),
            ({"values": {KEY: "http://example.com"}}, "invalid_value"),
            ({"values": {KEY: "https://192.168.1.2"}}, "invalid_value"),
            ({"values": {KEY: "https://a.example.com/$(id)"}}, "invalid_value"),
            ({"values": {KEY: 'https://a.example.com"'}}, "invalid_value"),
        )
        for payload, reason in cases:
            with self.subTest(payload=payload):
                result = self.app().save(payload, actor="admin-1")
                self.assertEqual(result.status_code, 400)
                self.assertEqual(result.body["reason"], reason)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "A=1\n")
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["bot.env"])
        self.assertEqual(self.audits, [])

    def test_blank_value_means_unchanged_and_clear_writes_empty(self) -> None:
        self.path.write_text(f"{KEY}=https://a.example.com\n", encoding="utf-8")
        unchanged = self.app().save({"values": {KEY: "   "}}, actor="admin-1")
        self.assertEqual((unchanged.status_code, unchanged.body["changed"]), (200, []))
        self.assertEqual(self.audits, [])
        cleared = self.app().save({"values": {KEY: "https://b.example.com"}, "clear": [KEY]}, actor="admin-1")
        self.assertEqual(cleared.body["cleared"], [KEY])
        self.assertEqual(self.path.read_text(encoding="utf-8"), f'{KEY}=""\n')

    def test_environment_override_and_duplicates_are_explained_after_saving(self) -> None:
        self.environ = {KEY: "https://env.example.com"}
        self.path.write_text(f"{KEY}=https://a.example.com\n{KEY}=https://b.example.com\n", encoding="utf-8")
        body = self.app().save({"values": {KEY: "https://c.example.com"}}, actor="admin-1").body
        self.assertEqual(body["duplicates"], [KEY])
        self.assertEqual(body["overridden_by_environ"], [KEY])
        self.assertIn("修改 .env 不会生效", body["message"])
        self.assertIn("出现多次", body["message"])

    def test_write_failure_reports_reason_and_locator_without_audit(self) -> None:
        def broken(*args, **kwargs):
            raise EnvFileError("env_write_failed", "写入 bot.env 失败：No space left on device")

        with self.assertLogs("nonebot_plugin_xiuxian_2.features.player_web.deploy_config", "WARNING"):
            result = self.app(write_env=broken).save({"values": {KEY: "https://a.example.com"}}, actor="admin-1")
        self.assertEqual(result.status_code, 500)
        self.assertEqual(result.body["reason"], "env_write_failed")
        self.assertIn(result.body["locator"], result.body["error"])
        self.assertEqual(self.audits, [])

    def test_unexpected_failure_is_logged_with_locator(self) -> None:
        def broken(*args, **kwargs):
            raise RuntimeError("boom")

        with self.assertLogs("nonebot_plugin_xiuxian_2.features.player_web.deploy_config", "ERROR") as logs:
            result = self.app(write_env=broken).save({"values": {KEY: "https://a.example.com"}}, actor="a")
        self.assertEqual((result.status_code, result.body["reason"]), (500, "deploy_config_unavailable"))
        self.assertIn(result.body["locator"], "\n".join(logs.output))

    def test_audit_failure_does_not_hide_a_committed_save(self) -> None:
        def broken(**fields):
            raise RuntimeError("audit down")

        with self.assertLogs("nonebot_plugin_xiuxian_2.features.player_web.deploy_config", "ERROR"):
            result = self.app(record_audit=broken).save({"values": {KEY: "https://a.example.com"}}, actor="a")
        self.assertEqual(result.status_code, 200)
        self.assertFalse(result.body["audit_recorded"])
        self.assertIn("https://a.example.com", self.path.read_text(encoding="utf-8"))


class RestartTests(_AppCase):
    def test_restart_requires_explicit_confirmation(self) -> None:
        for confirm in (None, "true", 1, False):
            with self.subTest(confirm=confirm):
                result = self.app().restart(confirm)
                self.assertEqual((result.status_code, result.body["reason"]), (400, "confirm_required"))
        self.assertEqual(self.scheduled, [])

    def test_unsupported_and_failed_and_scheduled_restart(self) -> None:
        self.capability = {"automatic": False, "mode": "manual", "message": "请手动重启"}
        result = self.app().restart(True)
        self.assertEqual((result.status_code, result.body["reason"], result.body["error"]), (409, "restart_unsupported", "请手动重启"))
        self.assertFalse(self.app().restart_capability()["automatic"])

        self.capability = {"automatic": True, "mode": "manager", "command": "/srv/manage.sh"}
        self.schedule_result = False
        self.assertEqual(self.app().restart(True).body["reason"], "restart_submit_failed")
        self.schedule_result = True
        result = self.app().restart(True)
        self.assertEqual((result.status_code, result.body["scheduled"]), (200, True))
        self.assertEqual(len(self.scheduled), 2)


class RuntimeSnapshotTests(unittest.TestCase):
    def tearDown(self) -> None:
        runtime.reset_for_tests()

    def test_environment_variable_takes_priority_over_env_file(self) -> None:
        config = SimpleNamespace(**{KEY.lower(): "https://file.example.com"})
        self.assertEqual(
            runtime.read_public_base_url({KEY: "https://env.example.com"}, config), ("https://env.example.com", "environ")
        )
        self.assertEqual(runtime.read_public_base_url({}, config), ("https://file.example.com", "env_file"))
        self.assertEqual(runtime.read_public_base_url({}, SimpleNamespace()), ("", "unset"))

    def test_admin_port_conflict_is_a_configuration_problem(self) -> None:
        snapshot = runtime.build_snapshot(
            {"player_web_enabled": True, "player_web_port": 15888},
            environ={"XIUXIAN_WEB_PORT": "15888"},
            driver_config=SimpleNamespace(),
            pool_size=8,
        )
        self.assertEqual(snapshot.settings.issue_rejection(), "player_web_config_invalid")
        self.assertIsNone(runtime.admin_web_port({"XIUXIAN_WEB_PORT": "abc"}))

    def test_status_defaults_follow_the_snapshot_until_the_server_reports(self) -> None:
        runtime._snapshot = runtime.build_snapshot(
            {"player_web_enabled": False}, environ={}, driver_config=SimpleNamespace(), pool_size=8
        )
        self.assertEqual(runtime.server_status()["state"], "disabled")
        runtime._snapshot = runtime.build_snapshot(
            {"player_web_enabled": True, "player_web_view_ticket_ttl": 10}, environ={}, driver_config=SimpleNamespace(), pool_size=8
        )
        self.assertEqual(runtime.server_status()["state"], "config_invalid")
        runtime.set_server_status("failed", reason="端口被占用", listen="127.0.0.1:5889")
        self.assertEqual(runtime.server_status(), {"state": "failed", "reason": "端口被占用", "listen": "127.0.0.1:5889"})


class AdminRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.calls: list = []
        calls = self.calls

        class Application:
            def get(self):
                calls.append("get")
                return DeployConfigResponse({"success": True, "fields": []})

            def save(self, payload, *, actor):
                calls.append(("save", payload, actor))
                return DeployConfigResponse({"success": True, "changed": []})

            def restart_capability(self):
                calls.append("capability")
                return {"success": True, "automatic": False}

            def restart(self, confirm):
                calls.append(("restart", confirm))
                return DeployConfigResponse({"success": False, "reason": "confirm_required"}, 400)

        self._original_application = routes._application
        self._original_admins = core.ADMIN_IDS
        routes._application = Application()
        core.ADMIN_IDS = {"admin-1"}
        self.client = core.app.test_client()

    def tearDown(self) -> None:
        routes._application = self._original_application
        core.ADMIN_IDS = self._original_admins

    def login(self) -> None:
        with self.client.session_transaction() as session:
            session["admin_id"] = "admin-1"
            session["_csrf_token"] = CSRF

    def test_routes_are_declared_with_permissions(self) -> None:
        endpoints = {
            "player_web_deploy_config": access.WebPermission.READ,
            "player_web_deploy_config_save": access.WebPermission.DATABASE_WRITE,
            "player_web_restart_capability": access.WebPermission.READ,
            "player_web_restart": access.WebPermission.UPDATE,
        }
        for endpoint, permission in endpoints.items():
            self.assertEqual(access.WEB_ENDPOINT_PERMISSIONS[endpoint], permission)
        rules = {(method, rule.rule) for rule in core.app.url_map.iter_rules() for method in rule.methods}
        for method, path, _ in LEGACY_ROUTES:
            self.assertIn((method, path), rules)
        self.assertNotIn("player_web_deploy_config", core.undeclared_web_endpoints())

    def test_anonymous_requests_are_rejected_without_calling_the_application(self) -> None:
        self.assertEqual(self.client.get("/api/player-web/deploy-config").status_code, 401)
        self.assertEqual(self.client.get("/api/player-web/restart-capability").status_code, 401)
        self.assertEqual(self.client.post("/api/player-web/deploy-config", json={}).status_code, 401)
        self.assertEqual(self.calls, [])

    def test_writes_require_csrf_and_pass_the_admin_as_actor(self) -> None:
        self.login()
        self.assertEqual(self.client.get("/api/player-web/deploy-config").status_code, 200)
        self.assertEqual(self.client.get("/api/player-web/restart-capability").status_code, 200)
        self.assertEqual(self.client.post("/api/player-web/deploy-config", json={"values": {}}).status_code, 403)
        self.assertEqual(self.client.post("/api/player-web/restart", json={"confirm": True}).status_code, 403)
        headers = {"X-CSRF-Token": CSRF}
        saved = self.client.post("/api/player-web/deploy-config", json={"values": {KEY: "x"}}, headers=headers)
        restart = self.client.post("/api/player-web/restart", json={"confirm": True}, headers=headers)
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(restart.status_code, 400)
        self.assertEqual(
            self.calls,
            ["get", "capability", ("save", {"values": {KEY: "x"}}, "admin-1"), ("restart", True)],
        )


if __name__ == "__main__":
    unittest.main()
