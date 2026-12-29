"""玩家端与管理面板隔离：玩家端不注册任何管理路由、不认管理会话；管理面板不认玩家 Cookie。"""

from __future__ import annotations

import nonebot

nonebot.init()

import unittest

from nonebot_plugin_xiuxian_2.adapters.player_web.app import create_player_app
from nonebot_plugin_xiuxian_2.adapters.web import core
from nonebot_plugin_xiuxian_2.core.player_reasons import REASONS
from nonebot_plugin_xiuxian_2.adapters.web import player_web_deploy_routes  # noqa: F401  注册管理端路由
from nonebot_plugin_xiuxian_2.features.player_web.settings import load_player_web_settings


class _Log:
    def __getattr__(self, name):
        return lambda *args, **kwargs: None


def _player_app():
    settings = load_player_web_settings(
        {"player_web_enabled": True}, public_base_url="https://xiuxian.example.com", pool_size=8, admin_web_port=5888
    )
    app = create_player_app(settings, log=_Log())
    app.testing = True
    return app


class IsolationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._admins = core.ADMIN_IDS
        core.ADMIN_IDS = {"admin-1"}

    def tearDown(self) -> None:
        core.ADMIN_IDS = self._admins

    def test_player_app_registers_no_admin_routes_or_endpoints(self) -> None:
        player = _player_app()
        player_rules = {rule.rule for rule in player.url_map.iter_rules()}
        admin_rules = {rule.rule for rule in core.app.url_map.iter_rules()}
        self.assertEqual(player_rules, {"/healthz", "/static/<path:filename>"})
        # 两个 app 都有 /static/，但各自服务自己的目录；除此之外没有任何共同路由。
        self.assertEqual(player_rules & admin_rules - {"/static/<path:filename>"}, set())
        self.assertNotIn("static", {rule.endpoint for rule in player.url_map.iter_rules()})
        self.assertIn("player_static", {rule.endpoint for rule in player.url_map.iter_rules()})
        from nonebot_plugin_xiuxian_2.adapters.player_web.app import STATIC_FOLDER

        self.assertEqual(STATIC_FOLDER.parent.name, "player_web")
        self.assertEqual(player.test_client().get("/static/player.css").status_code, 200)
        self.assertEqual(player.test_client().get("/static/../app.py").status_code, 404)
        self.assertIsNot(player, core.app)
        self.assertNotEqual(player.secret_key, core.app.secret_key)

    def test_admin_session_cookie_has_no_meaning_on_the_player_app(self) -> None:
        admin_client = core.app.test_client()
        with admin_client.session_transaction() as session:
            session["admin_id"] = "admin-1"
            session["_csrf_token"] = "csrf"
        cookie = admin_client.get_cookie(core.app.config.get("SESSION_COOKIE_NAME", "session"))
        self.assertIsNotNone(cookie)
        player_client = _player_app().test_client()
        player_client.set_cookie(cookie.key, cookie.value)
        for path in ("/api/v1/config", "/config", "/api/player-web/deploy-config"):
            with self.subTest(path=path):
                response = player_client.get(path)
                self.assertEqual(response.status_code, 404)
                if path.startswith("/api/"):
                    self.assertEqual(response.get_json()["error"]["code"], "player_web_not_found")
                else:
                    self.assertIn(REASONS["player_web_not_found"], response.get_data(as_text=True))

    def test_player_cookie_does_not_log_into_the_admin_panel(self) -> None:
        client = core.app.test_client()
        client.set_cookie("pw_view", "A" * 43)
        response = client.get("/api/player-web/deploy-config")
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
