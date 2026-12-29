"""玩家网页端配置快照：默认值、取值范围、公网访问地址校验与原因码。"""

from __future__ import annotations

import unittest

from nonebot_plugin_xiuxian_2.core.player_reasons import REASONS, reason_text
from nonebot_plugin_xiuxian_2.features.player_web import reasons
from nonebot_plugin_xiuxian_2.features.player_web.settings import (
    LANDINGS,
    load_player_web_settings,
    normalize_landing,
    validate_public_base_url,
)


def _load(public_base_url="", pool_size=8, admin_web_port=5888, **values):
    return load_player_web_settings(
        dict(values), public_base_url=public_base_url, pool_size=pool_size, admin_web_port=admin_web_port
    )


def _fields(settings):
    return [field for field, _ in settings.problems]


class DefaultsTests(unittest.TestCase):
    def test_defaults_are_closed_and_valid(self) -> None:
        settings = _load()
        self.assertFalse(settings.enabled)
        self.assertFalse(settings.dev_mode)
        self.assertTrue(settings.cookie_secure())
        self.assertEqual(("127.0.0.1", 5889), (settings.host, settings.port))
        self.assertEqual(("127.0.0.1/32",), settings.trusted_proxies)
        self.assertEqual(86400, settings.view_ticket_ttl)
        self.assertEqual(2, settings.max_concurrent_reads)
        self.assertEqual((), settings.problems)
        self.assertEqual(reasons.PLAYER_WEB_DISABLED, settings.issue_rejection())
        self.assertFalse(settings.can_listen())

    def test_xiuconfig_defaults_match_the_manifest(self) -> None:
        from nonebot_plugin_xiuxian_2.features.player_web.manifest import FEATURE
        from nonebot_plugin_xiuxian_2.features.plugin_config.schema import CONFIG_EDITABLE_FIELDS
        from nonebot_plugin_xiuxian_2.infrastructure.config.main import XiuConfig

        config = XiuConfig()
        for spec in FEATURE.config:
            with self.subTest(name=spec.name):
                value = getattr(config, spec.name)
                expected = list(spec.default) if isinstance(spec.default, tuple) else spec.default
                self.assertEqual(expected, value)
                self.assertEqual(spec.type, CONFIG_EDITABLE_FIELDS[spec.name]["type"])
                self.assertEqual("玩家网页端", CONFIG_EDITABLE_FIELDS[spec.name]["category"])
        settings = load_player_web_settings(config, pool_size=8, admin_web_port=5888)
        self.assertEqual((), settings.problems)

    def test_enabled_without_public_url_is_not_configured(self) -> None:
        settings = _load(player_web_enabled=True)
        self.assertTrue(settings.can_listen())
        self.assertEqual(reasons.PLAYER_WEB_NOT_CONFIGURED, settings.issue_rejection())

    def test_enabled_with_public_url_can_issue(self) -> None:
        settings = _load(public_base_url="https://xiuxian.example.com/", player_web_enabled=True)
        self.assertIsNone(settings.issue_rejection())
        self.assertEqual("https://xiuxian.example.com", settings.public_base_url)

    def test_invalid_public_url_is_not_configured(self) -> None:
        settings = _load(public_base_url="http://xiuxian.example.com", player_web_enabled=True)
        self.assertEqual(reasons.PLAYER_WEB_NOT_CONFIGURED, settings.issue_rejection())
        self.assertIn("https", settings.public_base_url_error)


class RangeTests(unittest.TestCase):
    def test_ticket_ttl_bounds(self) -> None:
        for value in (300, 86400, "3600"):
            with self.subTest(value=value):
                self.assertEqual((), _load(player_web_view_ticket_ttl=value).problems)
        for value in (299, 86401, 0, -1, "abc", 1.5, True):
            with self.subTest(value=value):
                settings = _load(player_web_view_ticket_ttl=value, player_web_enabled=True)
                self.assertEqual(["player_web_view_ticket_ttl"], _fields(settings))
                self.assertEqual(reasons.PLAYER_WEB_CONFIG_INVALID, settings.issue_rejection())
                self.assertFalse(settings.can_listen())

    def test_concurrent_reads_bounds_and_pool_half(self) -> None:
        self.assertEqual((), _load(player_web_max_concurrent_reads=4, pool_size=8).problems)
        for value in (0, 5, "x"):
            with self.subTest(value=value):
                self.assertEqual(["player_web_max_concurrent_reads"], _fields(_load(player_web_max_concurrent_reads=value)))
        settings = _load(player_web_max_concurrent_reads=3, pool_size=4)
        self.assertEqual(["player_web_max_concurrent_reads"], _fields(settings))
        self.assertIn("连接池", settings.problems[0][1])
        self.assertEqual(2, settings.max_concurrent_reads)
        self.assertEqual(1, _load(player_web_max_concurrent_reads=1, pool_size=1).max_concurrent_reads)

    def test_port_and_host(self) -> None:
        for value in (0, 65536, "port"):
            with self.subTest(value=value):
                self.assertEqual(["player_web_port"], _fields(_load(player_web_port=value)))
        settings = _load(player_web_port=5888, admin_web_port=5888)
        self.assertEqual(["player_web_port"], _fields(settings))
        self.assertIn("管理面板", settings.problems[0][1])
        self.assertEqual(["player_web_host"], _fields(_load(player_web_host="")))
        self.assertEqual(["player_web_host"], _fields(_load(player_web_host="127.0.0.1 x")))

    def test_trusted_proxies(self) -> None:
        settings = _load(player_web_trusted_proxies="127.0.0.1, 10.0.0.0/8")
        self.assertEqual(("127.0.0.1/32", "10.0.0.0/8"), settings.trusted_proxies)
        self.assertEqual(["player_web_trusted_proxies"], _fields(_load(player_web_trusted_proxies=["nginx"])))

    def test_enabled_flag(self) -> None:
        self.assertTrue(_load(player_web_enabled="true").enabled)
        self.assertFalse(_load(player_web_enabled="0").enabled)
        self.assertEqual(["player_web_enabled"], _fields(_load(player_web_enabled="maybe")))


class PublicBaseUrlTests(unittest.TestCase):
    def test_accepted_forms_are_normalized(self) -> None:
        cases = {
            "https://xiuxian.example.com": "https://xiuxian.example.com",
            "  https://XiuXian.Example.com/  ": "https://xiuxian.example.com",
            "https://xiuxian.example.com:8443": "https://xiuxian.example.com:8443",
            "https://xiuxian.example.com:443/": "https://xiuxian.example.com",
            "https://xn--fiq228c.example.com": "https://xn--fiq228c.example.com",
            "https://8.8.8.8": "https://8.8.8.8",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual((expected, None), validate_public_base_url(value))

    def test_empty_is_unconfigured_not_an_error(self) -> None:
        self.assertEqual(("", None), validate_public_base_url(""))
        self.assertEqual(("", None), validate_public_base_url(None))

    def test_rejected_forms(self) -> None:
        for value in (
            "http://xiuxian.example.com",
            "xiuxian.example.com",
            "https://xiuxian.example.com/app",
            "https://xiuxian.example.com/?a=1",
            "https://xiuxian.example.com/#x",
            "https://user:pass@xiuxian.example.com",
            "https://localhost",
            "https://a.localhost",
            "https://127.0.0.1",
            "https://192.168.1.2",
            "https://10.0.0.1:8443",
            "https://[::1]",
            "https://xiuxian",
            "https://bad_name.example.com",
            "https://xiuxian.example.com:99999",
            "https://xiu\nxian.example.com",
            "https://xiuxian.example.com\t/",
            "https://xiu xian.example.com",
        ):
            with self.subTest(value=value):
                url, error = validate_public_base_url(value)
                self.assertEqual("", url)
                self.assertTrue(error)


class DevModeTests(unittest.TestCase):
    LOCAL_URL = "http://127.0.0.1:5889"

    def test_dev_mode_accepts_http_and_local_addresses(self) -> None:
        cases = {
            "http://127.0.0.1:5889": "http://127.0.0.1:5889",
            "http://localhost:5889/": "http://localhost:5889",
            "http://localhost:80": "http://localhost",
            "http://192.168.1.10:5889": "http://192.168.1.10:5889",
            "https://127.0.0.1": "https://127.0.0.1",
            "https://xiuxian.example.com:443": "https://xiuxian.example.com",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual((expected, None), validate_public_base_url(value, allow_local=True))
                settings = _load(public_base_url=value, player_web_enabled=True, player_web_dev_mode=True)
                self.assertTrue(settings.dev_mode)
                self.assertEqual((), settings.problems)
                self.assertEqual(expected, settings.public_base_url)
                self.assertIsNone(settings.issue_rejection())
                self.assertTrue(settings.can_listen())

    def test_local_addresses_stay_rejected_without_dev_mode(self) -> None:
        for value in (self.LOCAL_URL, "http://localhost:5889", "http://192.168.1.10:5889"):
            with self.subTest(value=value):
                url, error = validate_public_base_url(value)
                self.assertEqual("", url)
                self.assertIn("https", error)
                settings = _load(public_base_url=value, player_web_enabled=True)
                self.assertFalse(settings.dev_mode)
                self.assertEqual(reasons.PLAYER_WEB_NOT_CONFIGURED, settings.issue_rejection())

    def test_dev_mode_keeps_the_other_rules(self) -> None:
        for value in (
            "ftp://127.0.0.1",
            "127.0.0.1:5889",
            "http://127.0.0.1:5889/app",
            "http://127.0.0.1:5889/?a=1",
            "http://127.0.0.1:5889/#x",
            "http://user:pass@localhost",
            "http://localhost:99999",
            "http://bad_name.example.com",
            "http://xiuxian",
            "http://127.0.0.1\t:5889",
        ):
            with self.subTest(value=value):
                url, error = validate_public_base_url(value, allow_local=True)
                self.assertEqual("", url)
                self.assertTrue(error)
                settings = _load(public_base_url=value, player_web_enabled=True, player_web_dev_mode=True)
                self.assertEqual(reasons.PLAYER_WEB_NOT_CONFIGURED, settings.issue_rejection())

    def test_invalid_dev_mode_flag_is_a_config_problem(self) -> None:
        settings = _load(player_web_dev_mode="maybe", player_web_enabled=True, public_base_url=self.LOCAL_URL)
        self.assertEqual(["player_web_dev_mode"], _fields(settings))
        self.assertFalse(settings.dev_mode)
        self.assertFalse(settings.can_listen())
        self.assertEqual(reasons.PLAYER_WEB_CONFIG_INVALID, settings.issue_rejection())
        self.assertTrue(_load(player_web_dev_mode="on").dev_mode)
        self.assertFalse(_load(player_web_dev_mode="0").dev_mode)

    def test_cookie_secure_only_dropped_for_http_in_dev_mode(self) -> None:
        self.assertTrue(_load(public_base_url="https://xiuxian.example.com").cookie_secure())
        self.assertTrue(_load(public_base_url="https://xiuxian.example.com", player_web_dev_mode=True).cookie_secure())
        self.assertFalse(_load(public_base_url=self.LOCAL_URL, player_web_dev_mode=True).cookie_secure())
        self.assertTrue(_load(public_base_url=self.LOCAL_URL).cookie_secure())


class LandingTests(unittest.TestCase):
    def test_only_whitelisted_landings(self) -> None:
        for landing in LANDINGS:
            self.assertEqual(landing, normalize_landing(landing))
        for value in ("", None, "admin", "../home", "HOME"):
            self.assertEqual("home", normalize_landing(value))


class ReasonTests(unittest.TestCase):
    def test_every_player_web_reason_has_allowlisted_text(self) -> None:
        for code in reasons.PLAYER_WEB_REASON_CODES:
            with self.subTest(code=code):
                self.assertTrue(code.startswith("player_web_"))
                self.assertEqual(REASONS[code], reason_text(code))
        declared = {code for code in REASONS if code.startswith("player_web_")}
        self.assertEqual(declared, set(reasons.PLAYER_WEB_REASON_CODES))

    def test_private_only_text_tells_the_player_where_to_go(self) -> None:
        self.assertEqual("网页版请私聊机器人发送「网页」获取。", REASONS["player_web_private_only"])
        self.assertNotIn("http", "".join(REASONS[code] for code in reasons.PLAYER_WEB_REASON_CODES))


if __name__ == "__main__":
    unittest.main()
