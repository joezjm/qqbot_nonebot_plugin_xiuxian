"""玩家端只读守卫：路由只接受 GET / HEAD；任何写方法在路由分发前被拒（含不存在的路径）。"""

from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

from flask import jsonify

from nonebot_plugin_xiuxian_2.adapters.player_web.app import create_player_app
from nonebot_plugin_xiuxian_2.core.player_reasons import REASONS
from nonebot_plugin_xiuxian_2.features.player_web.settings import load_player_web_settings

WRITE_METHODS = ("POST", "PUT", "PATCH", "DELETE", "OPTIONS")
EXTRA_PATHS = ("/", "/v/" + "A" * 43, "/app", "/api/p1/overview", "/api/p1/missing", "/static/x.js", "/login")


class _Log:
    def __getattr__(self, name):
        return lambda *args, **kwargs: None


def _app(*, enabled=True, calls=None):
    calls = [] if calls is None else calls

    def routes(app):
        @app.get("/api/p1/overview")
        def overview():
            calls.append("overview")
            return jsonify({})

    settings = load_player_web_settings(
        {"player_web_enabled": enabled}, public_base_url="https://xiuxian.example.com", pool_size=8, admin_web_port=5888
    )
    app = create_player_app(settings, log=_Log(), register_routes=(routes,))
    app.testing = True
    return app


class ReadOnlyGuardTests(unittest.TestCase):
    def test_every_rule_accepts_only_get_and_head(self) -> None:
        app = _app()
        rules = list(app.url_map.iter_rules())
        self.assertTrue(rules)
        for rule in rules:
            with self.subTest(rule=rule.rule):
                self.assertLessEqual(set(rule.methods), {"GET", "HEAD"})

    def test_write_methods_are_rejected_on_every_path_before_dispatch(self) -> None:
        calls: list[str] = []
        for enabled in (True, False):
            app = _app(enabled=enabled, calls=calls)
            client = app.test_client()
            paths = sorted({rule.rule for rule in app.url_map.iter_rules()} | set(EXTRA_PATHS))
            for path in paths:
                for method in WRITE_METHODS:
                    with self.subTest(enabled=enabled, path=path, method=method):
                        response = client.open(path, method=method, json={"x": 1})
                        self.assertEqual(response.status_code, 405)
                        self.assertEqual(response.headers["Allow"], "GET, HEAD")
                        error = response.get_json()["error"]
                        self.assertEqual(error["code"], "player_web_read_only")
                        self.assertEqual(error["message"], REASONS["player_web_read_only"])
        self.assertEqual(calls, [])

    def test_get_and_head_still_reach_the_route(self) -> None:
        calls: list[str] = []
        client = _app(calls=calls).test_client()
        self.assertEqual(client.get("/api/p1/overview").status_code, 200)
        self.assertEqual(client.head("/api/p1/overview").status_code, 200)
        self.assertEqual(calls, ["overview", "overview"])

    def test_method_override_headers_are_ignored(self) -> None:
        calls: list[str] = []
        client = _app(calls=calls).test_client()
        response = client.post("/api/p1/overview", headers={"X-HTTP-Method-Override": "GET"})
        self.assertEqual(response.status_code, 405)
        self.assertEqual(calls, [])

    def test_production_route_set_is_read_only(self) -> None:
        from nonebot_plugin_xiuxian_2.adapters.player_web.api_routes import make_api_routes
        from nonebot_plugin_xiuxian_2.adapters.player_web.routes import make_entry_routes
        from tests.test_player_web_routes import FakeReadModels

        settings = load_player_web_settings(
            {"player_web_enabled": True}, public_base_url="https://xiuxian.example.com", pool_size=8, admin_web_port=5888
        )
        models = FakeReadModels()
        provider = lambda: None  # noqa: E731 - 写方法在路由分发前被拒，不会用到
        app = create_player_app(
            settings, log=_Log(), register_routes=(make_entry_routes(provider), make_api_routes(provider, models))
        )
        app.testing = True
        client = app.test_client()
        rules = list(app.url_map.iter_rules())
        self.assertTrue(any(rule.rule.startswith("/api/p1/") for rule in rules))
        for rule in rules:
            self.assertLessEqual(set(rule.methods), {"GET", "HEAD"}, rule.rule)
            path = re.sub(r"<[^>]+>", "x", rule.rule)
            for method in WRITE_METHODS:
                with self.subTest(path=path, method=method):
                    response = client.open(path, method=method)
                    self.assertEqual(response.status_code, 405)
                    self.assertEqual(response.get_json()["error"]["code"], "player_web_read_only")
        self.assertEqual(models.calls, [])


PACKAGE = Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2"
READ_SIDE_MODULES = (
    "features/player_web/read_models.py",
    "features/player_web/daily_readers.py",
    "features/player_web/rank_reader.py",
    "adapters/player_web/api_routes.py",
)
# 写入口：QQ 侧查看信息时的写入、建默认行、初始化 / 重置、直接提交。
FORBIDDEN_CALLS = {
    "update_last_check_info_time", "get_or_create", "ensure_player_status", "get_or_create_user_illusion_info",
    "save_user_illusion_info",
    "get_user_tianti_info", "get_user_accessory_data", "load_partner", "load_mentor", "commit",
    "executemany", "create_user", "update_ls", "update_exp", "update_j_exp", "update_power2",
}


def _calls(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            yield name, {kw.arg: kw.value for kw in node.keywords if kw.arg}, node.lineno


class ReadSideSourceTests(unittest.TestCase):
    """网页读侧只调用只读读法（技术方案 7.3、16 节“只读守卫”的架构约束）。"""

    def test_read_side_calls_no_write_entry(self) -> None:
        for relative in READ_SIDE_MODULES:
            path = PACKAGE / relative
            for name, keywords, line in _calls(path):
                where = f"{relative}:{line} {name}"
                with self.subTest(where=where):
                    self.assertNotIn(name, FORBIDDEN_CALLS)
                    self.assertFalse(name.startswith(("update_", "insert_", "delete_", "set_")), where)
                    for flag in ("initialize_missing", "ensure"):
                        if flag in keywords:
                            self.assertIs(ast.literal_eval(keywords[flag]), False, where)
                    if name == "UserBuffDate":
                        self.assertIn("initialize_missing", keywords, where)
                    if name == "DatabaseUnitOfWork":
                        self.assertIs(ast.literal_eval(keywords.get("read_only", ast.Constant(False))), True, where)

    def test_known_write_entries_would_be_caught(self) -> None:
        names = {name for relative in READ_SIDE_MODULES for name, _k, _l in _calls(PACKAGE / relative)}
        self.assertTrue({"peek_user_cd", "peek_partner", "peek_pending"} & names)
        self.assertFalse(names & FORBIDDEN_CALLS)


if __name__ == "__main__":
    unittest.main()
