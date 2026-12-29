"""玩家端入口：``/v/<token>`` 的 Cookie 与 302、失效页、手机 QQ 引导页、``/app`` 的 Cookie 校验。"""

from __future__ import annotations

import hashlib
import re
import unittest

from nonebot_plugin_xiuxian_2.adapters.player_web.api_routes import make_api_routes
from nonebot_plugin_xiuxian_2.adapters.player_web.app import EXTENSION_KEY, STATIC_FOLDER, create_player_app, static_url
from nonebot_plugin_xiuxian_2.adapters.player_web.routes import VIEW_COOKIE, is_mobile_qq, make_entry_routes
from nonebot_plugin_xiuxian_2.core.player_reasons import REASONS
from nonebot_plugin_xiuxian_2.features.player_web.application import PlayerWebApplication
from nonebot_plugin_xiuxian_2.features.player_web.read_models import CharacterMissing, NotFound
from nonebot_plugin_xiuxian_2.features.player_web.settings import load_player_web_settings
from tests.test_player_web_tickets import BASE_URL, Clock, FakeRepository

IOS_QQ = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Mobile/15E148 QQ/9.0.60.611 V1_IPH_SQ_9.0.60_1_APP_A Pixel/1170 Core/WKWebView"
)
ANDROID_QQ = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 "
    "Chrome/120.0 Mobile Safari/537.36 V1_AND_SQ_9.0.60_6890_YYB_D QQ/9.0.60.17310 NetType/WIFI"
)
WECHAT = IOS_QQ + " MicroMessenger/8.0.47"
DESKTOP_QQ = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) QQ/9.9.9 Chrome/120.0"
DESKTOP = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 Safari/605.1.15"


class Log:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def _record(self, message, *args, **kwargs):
        self.lines.append(str(message))

    info = warning = error = debug = exception = _record


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = Clock()
        self.repository = FakeRepository(characters=("u1",))
        self.log = Log()
        self.client = self.make()

    def make(self, public_base_url=BASE_URL, **config):
        settings = load_player_web_settings(
            {"player_web_enabled": True, **config}, public_base_url=public_base_url, pool_size=8, admin_web_port=5888
        )
        self.base_url = public_base_url
        self.application = PlayerWebApplication(settings, repository=self.repository, clock=self.clock)
        app = create_player_app(
            settings,
            log=self.log,
            register_routes=(
                make_entry_routes(
                    lambda: self.application, dev_mode=settings.dev_mode, cookie_secure=settings.cookie_secure()
                ),
            ),
        )
        app.testing = True
        return app.test_client()

    def issue(self, landing: str = "home") -> str:
        result = self.application.issue_view_ticket("u1", landing)
        return result.url.removeprefix(self.base_url)


class UserAgentTests(unittest.TestCase):
    def test_mobile_qq_detection(self) -> None:
        self.assertTrue(is_mobile_qq(IOS_QQ))
        self.assertTrue(is_mobile_qq(ANDROID_QQ))
        for agent in (WECHAT, DESKTOP_QQ, DESKTOP, "", None):
            with self.subTest(agent=agent):
                self.assertFalse(is_mobile_qq(agent))


class ViewEntryTests(_Case):
    def test_valid_ticket_sets_cookie_and_redirects_without_token(self) -> None:
        path = self.issue("rank")
        token = path.rsplit("/", 1)[-1]
        response = self.client.get(path, headers={"User-Agent": IOS_QQ})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/app#/rank")
        self.assertNotIn(token, response.headers["Location"])
        cookie = response.headers["Set-Cookie"]
        self.assertTrue(cookie.startswith(f"{VIEW_COOKIE}={token};"))
        for attribute in ("Secure", "HttpOnly", "SameSite=Lax", "Path=/", "Max-Age=86400"):
            self.assertIn(attribute, cookie)
        self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_cookie_lifetime_follows_remaining_ticket_time(self) -> None:
        path = self.issue()
        self.clock.now += 86400 - 120
        response = self.client.get(path, headers={"User-Agent": ANDROID_QQ})
        self.assertIn("Max-Age=120", response.headers["Set-Cookie"])

    def test_ticket_can_be_opened_repeatedly(self) -> None:
        path = self.issue()
        for _ in range(3):
            self.assertEqual(self.client.get(path, headers={"User-Agent": IOS_QQ}).status_code, 302)

    def test_failures_render_notice_pages_with_specific_reasons(self) -> None:
        valid = self.issue()
        cases = {
            "player_web_ticket_invalid": ("/v/" + "A" * 43, "/v/short", "/v/" + "A" * 42 + "!"),
        }
        for reason, paths in cases.items():
            for path in paths:
                with self.subTest(path=path):
                    response = self.client.get(path, headers={"User-Agent": IOS_QQ})
                    self.assertIn(response.status_code, (401, 404))
                    self.assertNotIn("Set-Cookie", response.headers)
        response = self.client.get("/v/" + "A" * 43, headers={"User-Agent": IOS_QQ})
        self.assertEqual(response.status_code, 401)
        self.assertIn(REASONS["player_web_ticket_invalid"], response.get_data(as_text=True))
        self.clock.now += 86400
        expired = self.client.get(valid, headers={"User-Agent": IOS_QQ})
        self.assertEqual(expired.status_code, 401)
        self.assertIn(REASONS["player_web_ticket_expired"], expired.get_data(as_text=True))
        self.assertIn('data-command="网页"', expired.get_data(as_text=True))
        self.assertNotIn("Set-Cookie", expired.headers)

    def test_deleted_character_points_to_create_command(self) -> None:
        path = self.issue()
        self.repository.characters.clear()
        response = self.client.get(path, headers={"User-Agent": IOS_QQ})
        text = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 401)
        self.assertIn(REASONS["player_web_character_missing"], text)
        self.assertIn('data-command="我要修仙"', text)

    def test_non_mobile_qq_sees_guide_without_ticket_lookup(self) -> None:
        path = self.issue()
        finds = self.repository.finds
        for agent in (DESKTOP, WECHAT, DESKTOP_QQ):
            with self.subTest(agent=agent):
                response = self.client.get(path, headers={"User-Agent": agent})
                self.assertEqual(response.status_code, 200)
                self.assertIn(REASONS["player_web_not_in_mobile_qq"], response.get_data(as_text=True))
                self.assertNotIn("Set-Cookie", response.headers)
        self.assertEqual(self.repository.finds, finds)

    def test_disabled_player_web_is_404_page(self) -> None:
        client = self.make(player_web_enabled=False)
        response = client.get("/v/" + "A" * 43, headers={"User-Agent": IOS_QQ})
        self.assertEqual(response.status_code, 404)
        self.assertIn(REASONS["player_web_disabled"], response.get_data(as_text=True))

    def test_notice_page_escapes_nothing_from_the_request(self) -> None:
        response = self.client.get("/v/<script>alert(1)</script>", headers={"User-Agent": IOS_QQ})
        self.assertNotIn("<script>alert", response.get_data(as_text=True))

    def test_access_log_redacts_the_token(self) -> None:
        path = self.issue()
        token = path.rsplit("/", 1)[-1]
        self.client.get(path, headers={"User-Agent": IOS_QQ})
        self.client.get("/v/" + "B" * 43, headers={"User-Agent": IOS_QQ})
        joined = "\n".join(self.log.lines)
        self.assertNotIn(token, joined)
        self.assertNotIn("B" * 43, joined)
        self.assertIn("/v/***", joined)
        self.assertIn("reason=player_web_ticket_invalid", joined)
        self.assertNotIn("u1", re.sub(r"user=[0-9a-f]{10}", "", joined))


LOCAL_URL = "http://127.0.0.1:5889"


class DevModeEntryTests(_Case):
    def setUp(self) -> None:
        super().setUp()
        self.client = self.make(player_web_dev_mode=True, public_base_url=LOCAL_URL)

    def test_browser_opens_the_link_directly_with_a_plain_cookie(self) -> None:
        result = self.application.issue_view_ticket("u1", "daily")
        self.assertTrue(result.url.startswith(LOCAL_URL + "/v/"))
        response = self.client.get(self.issue("daily"), headers={"User-Agent": DESKTOP})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/app#/daily")
        cookie = response.headers["Set-Cookie"]
        self.assertTrue(cookie.startswith(f"{VIEW_COOKIE}="))
        for attribute in ("HttpOnly", "SameSite=Lax", "Path=/", "Max-Age=86400"):
            self.assertIn(attribute, cookie)
        self.assertNotIn("Secure", cookie)
        page = self.client.get("/app", headers={"User-Agent": DESKTOP})
        self.assertEqual(page.status_code, 200)
        self.assertNotIn(REASONS["player_web_not_in_mobile_qq"], page.get_data(as_text=True))

    def test_dev_mode_still_rejects_invalid_tickets(self) -> None:
        response = self.client.get("/v/" + "A" * 43, headers={"User-Agent": DESKTOP})
        self.assertEqual(response.status_code, 401)
        self.assertIn(REASONS["player_web_ticket_invalid"], response.get_data(as_text=True))
        self.assertNotIn("Set-Cookie", response.headers)

    def test_https_address_in_dev_mode_keeps_the_secure_cookie(self) -> None:
        client = self.make(player_web_dev_mode=True)
        response = client.get(self.issue(), headers={"User-Agent": DESKTOP})
        self.assertEqual(response.status_code, 302)
        self.assertIn("Secure", response.headers["Set-Cookie"])

    def test_without_dev_mode_browsers_still_see_the_guide(self) -> None:
        plain = self.make()
        self.assertFalse(self.application.settings.dev_mode)
        response = plain.get(self.issue(), headers={"User-Agent": DESKTOP})
        self.assertEqual(response.status_code, 200)
        self.assertIn(REASONS["player_web_not_in_mobile_qq"], response.get_data(as_text=True))
        self.assertNotIn("Set-Cookie", response.headers)


class AppShellTests(_Case):
    def test_app_requires_a_valid_cookie(self) -> None:
        response = self.client.get("/app")
        self.assertEqual(response.status_code, 401)
        self.assertIn(REASONS["player_web_ticket_invalid"], response.get_data(as_text=True))

    def test_app_after_entry_and_expiry(self) -> None:
        path = self.issue()
        self.client.get(path, headers={"User-Agent": IOS_QQ})
        response = self.client.get("/app", headers={"User-Agent": IOS_QQ})
        self.assertEqual(response.status_code, 200)
        self.assertIn("修仙 · 网页版", response.get_data(as_text=True))
        self.clock.now += 86400
        expired = self.client.get("/app")
        self.assertEqual(expired.status_code, 401)
        self.assertIn(REASONS["player_web_ticket_expired"], expired.get_data(as_text=True))

    def test_new_link_replaces_the_previous_cookie(self) -> None:
        self.repository.characters.add("u2")
        self.client.get(self.issue(), headers={"User-Agent": IOS_QQ})
        other = self.application.issue_view_ticket("u2", "daily").url.removeprefix(BASE_URL)
        response = self.client.get(other, headers={"User-Agent": IOS_QQ})
        self.assertEqual(response.headers["Location"], "/app#/daily")
        self.assertEqual(self.client.get_cookie(VIEW_COOKIE).value, other.rsplit("/", 1)[-1])

    def test_static_assets_are_served_with_security_headers(self) -> None:
        for name in ("player.css", "entry.js"):
            with self.subTest(name=name):
                response = self.client.get(f"/static/{name}")
                self.assertEqual(response.status_code, 200)
                self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])
        self.assertEqual(self.client.get("/static/missing.js").status_code, 404)

    def test_notice_page_uses_no_inline_script(self) -> None:
        text = self.client.get("/app").get_data(as_text=True)
        self.assertNotRegex(text, r"<script>(?!</script>)")
        self.assertRegex(text, r'<script src="/static/entry\.js\?v=[0-9a-f]{10}" defer></script>')
        self.assertRegex(text, r'<link rel="stylesheet" href="/static/player\.css\?v=[0-9a-f]{10}">')

    def test_app_shell_loads_player_script_without_inline_code(self) -> None:
        self.client.get(self.issue("daily"), headers={"User-Agent": IOS_QQ})
        text = self.client.get("/app").get_data(as_text=True)
        self.assertRegex(text, r'<script src="/static/player\.js\?v=[0-9a-f]{10}" defer></script>')
        self.assertNotRegex(text, r"<script>(?!</script>)")
        self.assertNotRegex(text, r"\son[a-z]+=")
        self.assertIn('data-expires-in="86400"', text)
        self.assertIn('data-landing="daily"', text)

    def test_static_url_uses_content_hash(self) -> None:
        for name in ("player.js", "player.css", "entry.js"):
            with self.subTest(name=name):
                digest = hashlib.sha256((STATIC_FOLDER / name).read_bytes()).hexdigest()[:10]
                self.assertEqual(static_url(name), f"/static/{name}?v={digest}")
                self.assertEqual(self.client.get(static_url(name)).status_code, 200)
        self.assertEqual(static_url("missing.js"), "/static/missing.js")
        self.assertEqual(static_url("../app.py"), "/static/../app.py")


class FakeReadModels:
    """记录调用参数；``error`` 非空时抛出。"""

    ENDPOINTS = ("me", "overview", "daily", "rank", "training", "breakthrough", "backpack", "item", "guides")

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.error: Exception | None = None

    def __getattr__(self, name):
        if name not in self.ENDPOINTS:
            raise AttributeError(name)

        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            if self.error is not None:
                raise self.error
            return {"endpoint": name}

        return call


API_PATHS = (
    "/api/p1/me", "/api/p1/overview", "/api/p1/daily", "/api/p1/rank", "/api/p1/training",
    "/api/p1/breakthrough", "/api/p1/backpack", "/api/p1/items/1999", "/api/p1/guides",
)


class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = Clock()
        self.repository = FakeRepository(characters=("u1",))
        self.models = FakeReadModels()
        self.log = Log()
        self.client = self.make()

    def make(self, **config):
        settings = load_player_web_settings(
            {"player_web_enabled": True, **config}, public_base_url=BASE_URL, pool_size=8, admin_web_port=5888
        )
        self.application = PlayerWebApplication(settings, repository=self.repository, clock=self.clock)
        provider = lambda: self.application  # noqa: E731
        self.app = create_player_app(
            settings, log=self.log, read_gate_timeout=0.05,
            register_routes=(make_entry_routes(provider), make_api_routes(provider, self.models)),
        )
        self.app.testing = True
        return self.app.test_client()

    def enter(self) -> None:
        path = self.application.issue_view_ticket("u1", "home").url.removeprefix(BASE_URL)
        self.assertEqual(self.client.get(path, headers={"User-Agent": IOS_QQ}).status_code, 302)

    def assert_error(self, response, status: int, code: str) -> dict:
        self.assertEqual(response.status_code, status)
        self.assertEqual(response.mimetype, "application/json")
        body = response.get_json()
        self.assertFalse(body["ok"])
        self.assertEqual(body["error"]["code"], code)
        self.assertEqual(body["error"]["message"], REASONS[code])
        return body

    def test_routes_are_get_only(self) -> None:
        api_rules = [rule for rule in self.app.url_map.iter_rules() if rule.rule.startswith("/api/p1/")]
        self.assertEqual(len(api_rules), len(API_PATHS))
        for rule in api_rules:
            self.assertLessEqual(set(rule.methods), {"GET", "HEAD"})
        self.enter()
        for path in API_PATHS:
            with self.subTest(path=path):
                self.assert_error(self.client.post(path), 405, "player_web_read_only")
        self.assertEqual(self.models.calls, [])

    def test_without_cookie_every_api_is_401(self) -> None:
        for path in API_PATHS:
            with self.subTest(path=path):
                self.assert_error(self.client.get(path), 401, "player_web_ticket_invalid")
        self.assertEqual(self.models.calls, [])

    def test_reads_with_cookie_and_passes_parameters(self) -> None:
        self.enter()
        for path in API_PATHS:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.get_json()["ok"])
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])
        overview = self.client.get("/api/p1/overview").get_json()["data"]
        self.assertEqual(overview, {"endpoint": "overview", "expires_in": 86400})
        self.client.get("/api/p1/rank?board=stone")
        self.client.get("/api/p1/backpack?cat=elixir&q=丹&page=2")
        calls = {name: (args, kwargs) for name, args, kwargs in self.models.calls}
        self.assertEqual(calls["me"], (("u1",), {"expires_in": 86400}))
        self.assertEqual(calls["rank"], (("u1", "stone"), {}))
        self.assertEqual(calls["backpack"], (("u1",), {"cat": "elixir", "q": "丹", "page": "2"}))
        self.assertEqual(calls["item"], (("u1", "1999"), {}))
        self.assertEqual(calls["guides"], ((), {}))

    def test_default_query_parameters(self) -> None:
        self.enter()
        self.client.get("/api/p1/rank")
        self.client.get("/api/p1/backpack")
        calls = {name: (args, kwargs) for name, args, kwargs in self.models.calls}
        self.assertEqual(calls["rank"], (("u1", "realm"), {}))
        self.assertEqual(calls["backpack"], (("u1",), {"cat": "all", "q": "", "page": "1"}))

    def test_expired_ticket_and_deleted_character(self) -> None:
        self.enter()
        self.repository.characters.clear()
        self.assert_error(self.client.get("/api/p1/me"), 401, "player_web_character_missing")
        self.repository.characters.add("u1")
        self.clock.now += 86400
        self.assert_error(self.client.get("/api/p1/overview"), 401, "player_web_ticket_expired")
        self.assertEqual(self.models.calls, [])

    def test_read_model_rejections(self) -> None:
        self.enter()
        self.models.error = CharacterMissing("u1")
        self.assert_error(self.client.get("/api/p1/daily"), 401, "player_web_character_missing")
        self.models.error = NotFound("x")
        self.assert_error(self.client.get("/api/p1/items/abc"), 404, "player_web_not_found")
        self.assert_error(self.client.get("/api/p1/rank?board=x"), 404, "player_web_not_found")

    def test_unknown_error_is_500_with_error_id(self) -> None:
        self.enter()
        self.models.error = RuntimeError("secret detail u1")
        response = self.client.get("/api/p1/overview")
        body = self.assert_error(response, 500, "player_web_data_unavailable")
        self.assertRegex(body["error"]["error_id"], r"^[0-9a-f]{12}$")
        self.assertNotIn("secret detail", response.get_data(as_text=True))
        self.assertIn(f"定位号={body['error']['error_id']}", "\n".join(self.log.lines))

    def test_busy_read_gate_is_503(self) -> None:
        self.enter()
        gate = self.app.extensions[EXTENSION_KEY].read_gate
        with gate.slot(), gate.slot():
            response = self.client.get("/api/p1/me")
        self.assert_error(response, 503, "player_web_busy")
        self.assertEqual(response.headers["Retry-After"], "2")
        self.assertEqual(self.models.calls, [])
        self.assertEqual(self.client.get("/api/p1/me").status_code, 200)

    def test_disabled_is_404_json(self) -> None:
        client = self.make(player_web_enabled=False)
        self.assert_error(client.get("/api/p1/me"), 404, "player_web_disabled")
        self.assertEqual(self.models.calls, [])

    def test_unknown_api_path_is_json_404(self) -> None:
        self.enter()
        self.assert_error(self.client.get("/api/p1/missing"), 404, "player_web_not_found")


if __name__ == "__main__":
    unittest.main()
