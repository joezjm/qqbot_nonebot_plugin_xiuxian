"""玩家端 app：安全头、错误信封、限频、读并发闸门、未知异常、可信代理与日志脱敏。"""

from __future__ import annotations

import threading
import unittest

from flask import jsonify, request

from nonebot_plugin_xiuxian_2.adapters.player_web.access import (
    RateLimiter,
    ReadGate,
    ReadGateBusy,
    redact_path,
)
from nonebot_plugin_xiuxian_2.adapters.player_web.app import (
    CONTENT_SECURITY_POLICY,
    create_player_app,
    read_slot,
)
from nonebot_plugin_xiuxian_2.core.player_reasons import REASONS
from nonebot_plugin_xiuxian_2.features.player_web.settings import load_player_web_settings

TOKEN = "A" * 43


class RecordingLog:
    def __init__(self) -> None:
        self.lines: list[tuple[str, str]] = []

    def info(self, message: str) -> None:
        self.lines.append(("info", message))

    def warning(self, message: str) -> None:
        self.lines.append(("warning", message))

    def exception(self, message: str) -> None:
        self.lines.append(("exception", message))

    def text(self) -> str:
        return "\n".join(message for _, message in self.lines)


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def settings(**values):
    config = {"player_web_enabled": True, **values}
    return load_player_web_settings(config, public_base_url="https://xiuxian.example.com", pool_size=8, admin_web_port=5888)


def echo_routes(app):
    @app.get("/api/p1/echo")
    def echo():
        return jsonify({"remote_addr": request.remote_addr, "scheme": request.scheme})

    @app.get("/api/p1/boom")
    def boom():
        raise RuntimeError("secret detail /v/" + TOKEN)

    @app.get("/v/<token>")
    def view(token):
        return jsonify({"seen": len(token)})


class _Case(unittest.TestCase):
    def make(self, routes=(echo_routes,), **values):
        self.log = RecordingLog()
        self.clock = Clock()
        app = create_player_app(settings(**values), log=self.log, clock=self.clock, register_routes=routes)
        app.testing = True
        return app, app.test_client()


class HeaderAndEnvelopeTests(_Case):
    def test_healthz_has_security_headers_and_no_version(self) -> None:
        _, client = self.make()
        response = client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["data"], {"status": "ok"})
        self.assertTrue(response.get_json()["request_id"])
        self.assertEqual(response.headers["Content-Security-Policy"], CONTENT_SECURITY_POLICY)
        for name, value in (
            ("X-Frame-Options", "DENY"),
            ("X-Content-Type-Options", "nosniff"),
            ("Referrer-Policy", "no-referrer"),
            ("Cache-Control", "no-store"),
            ("X-Robots-Tag", "noindex, nofollow"),
        ):
            self.assertEqual(response.headers[name], value)
        self.assertEqual(response.headers["X-Request-ID"], response.get_json()["request_id"])
        self.assertNotIn("version", response.get_data(as_text=True).lower())

    def test_unknown_api_path_is_404_with_allowlisted_message(self) -> None:
        _, client = self.make()
        response = client.get("/api/p1/missing")
        body = response.get_json()
        self.assertEqual(response.status_code, 404)
        self.assertEqual(body["error"], {"code": "player_web_not_found", "message": REASONS["player_web_not_found"]})
        self.assertFalse(body["ok"])
        self.assertIn("X-Frame-Options", response.headers)

    def test_unknown_page_path_is_404_notice_page(self) -> None:
        _, client = self.make()
        response = client.get("/admin")
        self.assertEqual(response.status_code, 404)
        self.assertTrue(response.content_type.startswith("text/html"))
        text = response.get_data(as_text=True)
        self.assertIn(REASONS["player_web_not_found"], text)
        self.assertIn('data-command="网页"', text)
        self.assertIn("X-Frame-Options", response.headers)
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_disabled_settings_answer_404_disabled(self) -> None:
        _, client = self.make(player_web_enabled=False)
        response = client.get("/healthz")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"]["code"], "player_web_disabled")

    def test_unexpected_error_has_locator_and_no_exception_text(self) -> None:
        _, client = self.make()
        response = client.get("/api/p1/boom")
        body = response.get_json()
        self.assertEqual(response.status_code, 500)
        self.assertEqual(body["error"]["code"], "player_web_data_unavailable")
        self.assertEqual(body["error"]["message"], REASONS["player_web_data_unavailable"])
        self.assertRegex(body["error"]["error_id"], r"^[0-9a-f]{12}$")
        self.assertNotIn("secret detail", response.get_data(as_text=True))
        exceptions = [message for level, message in self.log.lines if level == "exception"]
        self.assertEqual(len(exceptions), 1)
        self.assertIn(body["error"]["error_id"], exceptions[0])
        self.assertIn(body["request_id"], exceptions[0])


class RateLimitTests(_Case):
    def test_view_and_api_buckets_limit_per_ip_and_reset_after_window(self) -> None:
        _, client = self.make()
        for _ in range(30):
            self.assertEqual(client.get(f"/v/{TOKEN}").status_code, 200)
        limited = client.get(f"/v/{TOKEN}")
        self.assertEqual(limited.status_code, 429)
        self.assertIn(REASONS["player_web_rate_limited"], limited.get_data(as_text=True))
        self.assertEqual(limited.headers["Retry-After"], "60")
        self.assertEqual(client.get("/api/p1/echo").status_code, 200)
        other_ip = client.get(f"/v/{TOKEN}", environ_base={"REMOTE_ADDR": "203.0.113.5"})
        self.assertEqual(other_ip.status_code, 200)
        self.assertEqual(client.get("/healthz").status_code, 200)
        self.clock.now += 60
        self.assertEqual(client.get(f"/v/{TOKEN}").status_code, 200)

    def test_api_limit_is_120_per_minute(self) -> None:
        _, client = self.make()
        statuses = [client.get("/api/p1/echo").status_code for _ in range(121)]
        self.assertEqual(statuses.count(200), 120)
        self.assertEqual(statuses[-1], 429)

    def test_limiter_bounds_memory(self) -> None:
        clock = Clock()
        limiter = RateLimiter(1, 60, clock=clock, max_keys=3)
        for key in "abcd":
            self.assertEqual(limiter.hit(key), (True, 0))
        self.assertLessEqual(len(limiter._windows), 3)


class ReadGateTests(_Case):
    def test_full_gate_answers_503_busy_and_recovers(self) -> None:
        entered = threading.Event()
        release = threading.Event()

        def slow_routes(app):
            @app.get("/api/p1/slow")
            def slow():
                with read_slot():
                    entered.set()
                    release.wait(5)
                return jsonify({"done": True})

        app, client = self.make(routes=(slow_routes,), player_web_max_concurrent_reads=1)
        app.extensions["xiuxian_player_web"].read_gate.timeout = 0.05
        results = []
        worker = threading.Thread(target=lambda: results.append(app.test_client().get("/api/p1/slow").status_code))
        worker.start()
        self.assertTrue(entered.wait(5))
        busy = client.get("/api/p1/slow")
        self.assertEqual(busy.status_code, 503)
        self.assertEqual(busy.get_json()["error"]["code"], "player_web_busy")
        self.assertEqual(busy.headers["Retry-After"], "2")
        release.set()
        worker.join(5)
        self.assertEqual(results, [200])
        self.assertEqual(client.get("/api/p1/slow").status_code, 200)

    def test_gate_size_follows_settings(self) -> None:
        app, _ = self.make(player_web_max_concurrent_reads=3)
        gate = app.extensions["xiuxian_player_web"].read_gate
        self.assertEqual(gate.limit, 3)
        held = [gate.slot() for _ in range(3)]
        for slot in held:
            slot.__enter__()
        gate.timeout = 0.01
        with self.assertRaises(ReadGateBusy):
            with gate.slot():
                pass
        for slot in held:
            slot.__exit__(None, None, None)
        with ReadGate(1, timeout=0.01).slot():
            pass


class ProxyTests(_Case):
    def test_forwarded_headers_only_from_trusted_proxy(self) -> None:
        _, client = self.make()
        trusted = client.get(
            "/api/p1/echo",
            headers={"X-Forwarded-For": "198.51.100.1, 203.0.113.9", "X-Forwarded-Proto": "https"},
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        ).get_json()
        self.assertEqual(trusted, {"remote_addr": "203.0.113.9", "scheme": "https"})
        spoofed = client.get(
            "/api/p1/echo",
            headers={"X-Forwarded-For": "203.0.113.9", "X-Forwarded-Proto": "https"},
            environ_base={"REMOTE_ADDR": "198.51.100.7"},
        ).get_json()
        self.assertEqual(spoofed, {"remote_addr": "198.51.100.7", "scheme": "http"})

    def test_chain_skips_trusted_hops_and_stops_at_invalid_entries(self) -> None:
        _, client = self.make(player_web_trusted_proxies=["127.0.0.1", "10.0.0.0/8"])
        chained = client.get(
            "/api/p1/echo",
            headers={"X-Forwarded-For": "203.0.113.9, 10.1.2.3"},
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        ).get_json()
        self.assertEqual(chained["remote_addr"], "203.0.113.9")
        invalid = client.get(
            "/api/p1/echo",
            headers={"X-Forwarded-For": "not-an-ip, 10.1.2.3"},
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        ).get_json()
        self.assertEqual(invalid["remote_addr"], "10.1.2.3")

    def test_rate_limit_uses_resolved_client_address(self) -> None:
        _, client = self.make()
        for index in range(30):
            spoof = {"X-Forwarded-For": f"203.0.113.{index}"}
            client.get(f"/v/{TOKEN}", headers=spoof, environ_base={"REMOTE_ADDR": "198.51.100.7"})
        limited = client.get(f"/v/{TOKEN}", headers={"X-Forwarded-For": "203.0.113.99"}, environ_base={"REMOTE_ADDR": "198.51.100.7"})
        self.assertEqual(limited.status_code, 429)


class RedactionTests(_Case):
    def test_redact_path(self) -> None:
        self.assertEqual(redact_path(f"GET /v/{TOKEN} HTTP/1.1"), "GET /v/*** HTTP/1.1")
        self.assertEqual(redact_path(f"/v/{TOKEN}?x=1"), "/v/***?x=1")
        self.assertEqual(redact_path("/api/p1/overview"), "/api/p1/overview")

    def test_access_log_never_contains_the_token(self) -> None:
        _, client = self.make()
        client.get(f"/v/{TOKEN}")
        client.post(f"/v/{TOKEN}")
        text = self.log.text()
        self.assertIn("/v/***", text)
        self.assertNotIn(TOKEN, text)
        self.assertIn("reason=player_web_read_only", text)
        self.assertTrue(all(message.startswith("[玩家网页]") for _, message in self.log.lines))


if __name__ == "__main__":
    unittest.main()
