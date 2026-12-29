"""玩家端独立 server：未启用 / 配置不合法不监听；监听失败只记状态；启动后可访问、可停止；Werkzeug 日志脱敏。"""

from __future__ import annotations

import nonebot

nonebot.init()

import json
import socket
import unittest
import urllib.request
from types import SimpleNamespace
from unittest import mock

from werkzeug.serving import make_server

from nonebot_plugin_xiuxian_2.adapters.player_web import runtime, server

TOKEN = "B" * 43


def _snapshot(**values):
    config = {"player_web_enabled": True, **values}
    return runtime.build_snapshot(config, environ={}, driver_config=SimpleNamespace(), pool_size=8)


class RecordingLogger:
    def __init__(self) -> None:
        self.lines: list[tuple[str, str]] = []

    def __getattr__(self, level):
        return lambda message, *args, **kwargs: self.lines.append((level, str(message)))


class ServerLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        runtime.reset_for_tests()
        self.logger = RecordingLogger()
        patcher = mock.patch.object(server, "logger", self.logger)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(runtime.reset_for_tests)
        self.addCleanup(server.stop_player_web_server)

    def test_disabled_does_not_listen(self) -> None:
        factory = mock.Mock()
        self.assertFalse(server.start_player_web_server(_snapshot(player_web_enabled=False), server_factory=factory))
        factory.assert_not_called()
        self.assertEqual(runtime.server_status()["state"], "disabled")

    def test_invalid_configuration_does_not_listen_and_explains_why(self) -> None:
        factory = mock.Mock()
        started = server.start_player_web_server(_snapshot(player_web_view_ticket_ttl=10), server_factory=factory)
        self.assertFalse(started)
        factory.assert_not_called()
        status = runtime.server_status()
        self.assertEqual(status["state"], "config_invalid")
        self.assertIn("player_web_view_ticket_ttl", status["reason"])

    def test_port_in_use_is_recorded_as_failed(self) -> None:
        with socket.socket() as occupied:
            occupied.bind(("127.0.0.1", 0))
            occupied.listen(1)
            port = occupied.getsockname()[1]
            started = server.start_player_web_server(_snapshot(player_web_port=port))
        self.assertFalse(started)
        status = runtime.server_status()
        self.assertEqual(status["state"], "failed")
        self.assertIn(f"127.0.0.1:{port}", status["reason"])
        self.assertTrue(any(level == "error" for level, _ in self.logger.lines))

    def test_running_server_answers_and_stops(self) -> None:
        def ephemeral(host, port, app, **kwargs):
            return make_server(host, 0, app, **kwargs)

        self.assertTrue(server.start_player_web_server(_snapshot(), server_factory=ephemeral))
        self.assertTrue(server.start_player_web_server(_snapshot(), server_factory=ephemeral))
        status = runtime.server_status()
        self.assertEqual(status["state"], "running")
        port = int(status["listen"].rsplit(":", 1)[1])
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=5) as response:
            body = json.loads(response.read().decode("utf-8"))
            self.assertEqual(body["data"], {"status": "ok"})
            self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        request = urllib.request.Request(f"http://127.0.0.1:{port}/v/{TOKEN}", method="DELETE")
        with self.assertRaises(urllib.error.HTTPError) as raised:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(raised.exception.code, 405)
        self.assertTrue(any("公网访问地址" in message for _, message in self.logger.lines))
        server.stop_player_web_server()
        self.assertEqual(runtime.server_status()["state"], "stopped")
        with self.assertRaises(OSError):
            urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=1)


class RequestHandlerLogTests(unittest.TestCase):
    def test_werkzeug_logs_are_redacted_and_access_lines_suppressed(self) -> None:
        logger = RecordingLogger()
        handler = object.__new__(server.RedactingRequestHandler)
        handler.client_address = ("203.0.113.9", 50000)
        with mock.patch.object(server, "logger", logger):
            handler.log("error", "code %s, message %s ('%s')", 400, "Bad request syntax", f"GET /v/{TOKEN} HTTP/1.1")
            handler.log_request(200, 12)
        self.assertEqual(len(logger.lines), 1)
        level, message = logger.lines[0]
        self.assertEqual(level, "warning")
        self.assertIn("/v/***", message)
        self.assertNotIn(TOKEN, message)
        self.assertTrue(message.startswith("[玩家网页]"))


if __name__ == "__main__":
    unittest.main()
