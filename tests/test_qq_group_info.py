from __future__ import annotations

import asyncio
import unittest
from unittest.mock import patch

import tests  # Keep web-module imports on the isolated test data directory.
import nonebot

nonebot.init()

from nonebot.drivers import Request
from nonebot.exception import ActionFailed, ApiNotAvailable, NetworkError
from yarl import URL

from nonebot_plugin_xiuxian_2.adapters.nonebot.qq.group_info import (
    GROUP_GONE_CODE,
    QQGroupInfoDirectory,
)
from nonebot_plugin_xiuxian_2.adapters.web import core
from nonebot_plugin_xiuxian_2.adapters.web import messages as message_routes


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class FakeLogger:
    def __init__(self) -> None:
        self.warnings: list[str] = []
        self.errors: list[tuple[str, BaseException | None]] = []
        self._exception: BaseException | None = None

    def warning(self, message: str) -> None:
        self.warnings.append(message)

    def opt(self, *, exception=None):
        self._exception = exception
        return self

    def error(self, message: str) -> None:
        self.errors.append((message, self._exception))


class FakeActionFailed(ActionFailed):
    def __init__(self, *, status_code: int, code: int | None = None, message: str | None = None) -> None:
        super().__init__("QQ")
        self.status_code = status_code
        self.code = code
        self.message = message


class FakeAdapter:
    def __init__(self, name: str) -> None:
        self._name = name

    def get_name(self) -> str:
        return self._name

    def get_api_base(self) -> URL:
        return URL("https://api.sgroup.qq.com/")


class FakeQQBot:
    """模拟 pip 版 QQ Bot：没有 get_group_info，未知属性经 __getattr__ 报错。"""

    def __init__(self, responses: dict | None = None, *, adapter: str = "QQ", delay: float = 0.0) -> None:
        self.responses = responses or {}
        self.calls: list[str] = []
        self.requests: list[tuple[str, str]] = []
        self.adapter = FakeAdapter(adapter)
        self.delay = delay

    def __getattr__(self, name: str):
        raise AttributeError(f'"Bot" object has no attribute "{name}"')

    async def _request(self, request: Request):
        url = str(request.url)
        self.requests.append((request.method, url))
        prefix = "https://api.sgroup.qq.com/v2/groups/"
        assert url.startswith(prefix) and url.endswith("/info"), url
        group_openid = url[len(prefix):-len("/info")]
        self.calls.append(group_openid)
        if self.delay:
            await asyncio.sleep(self.delay)
        response = self.responses.get(group_openid)
        if isinstance(response, BaseException):
            raise response
        return response


def _info(name: str, members: int, **extra) -> dict:
    payload = {
        "group_openid": "ignored",
        "group_name": name,
        "group_member_num": members,
        "group_finger_memo": "",
        "group_class_text": "",
        "group_tags": [],
    }
    payload.update(extra)
    return payload


async def _no_sleep(delay: float) -> None:
    return None


class QQGroupInfoDirectoryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.clock = FakeClock()
        self.logger = FakeLogger()
        self.sleeps: list[float] = []

        async def record_sleep(delay: float) -> None:
            self.sleeps.append(round(delay, 6))

        self.directory = QQGroupInfoDirectory(
            clock=self.clock,
            sleep=record_sleep,
            ok_ttl=100,
            error_ttl=50,
            gone_ttl=1000,
            rate_limited_ttl=5,
            min_interval=0.04,
            logger=self.logger,
        )

    async def test_refresh_parses_fields_and_serves_cache_until_ttl(self) -> None:
        bot = FakeQQBot({
            "g1": _info(
                "修仙一群",
                256,
                group_finger_memo="欢迎道友",
                group_class_text="游戏",
                group_tags=["修仙", {"name": "挂机"}, ""],
            ),
        })

        entries = await self.directory.refresh(bot, ["g1", " g1 ", ""])
        payload = entries["g1"].to_payload()
        self.assertEqual(bot.calls, ["g1"])
        self.assertEqual(bot.requests, [("GET", "https://api.sgroup.qq.com/v2/groups/g1/info")])
        self.assertEqual(
            payload,
            {
                "group_id": "g1",
                "ok": True,
                "group_name": "修仙一群",
                "group_member_num": 256,
                "group_finger_memo": "欢迎道友",
                "group_class_text": "游戏",
                "group_tags": ["修仙", "挂机"],
                "reason": "",
                "code": None,
            },
        )
        self.assertFalse(self.directory.is_due("g1"))

        await self.directory.refresh(bot, ["g1"])
        self.assertEqual(bot.calls, ["g1"])

        self.clock.now += 100
        self.assertTrue(self.directory.is_due("g1"))
        await self.directory.refresh(bot, ["g1"])
        self.assertEqual(bot.calls, ["g1", "g1"])

    async def test_known_rejections_keep_specific_reason_and_ttl(self) -> None:
        bot = FakeQQBot({
            "gone": FakeActionFailed(status_code=400, code=GROUP_GONE_CODE, message="group not exist"),
            "limited": FakeActionFailed(status_code=429, code=22009, message="limit"),
            "denied": FakeActionFailed(status_code=403, code=11264, message="no permission"),
            "missing_api": ApiNotAvailable("QQ"),
            "network": NetworkError("QQ", "timeout"),
        })

        entries = await self.directory.refresh(bot, ["gone", "limited", "denied", "missing_api", "network"])

        self.assertEqual(entries["gone"].reason, f"群已注销或不可用（{GROUP_GONE_CODE}）")
        self.assertEqual(entries["gone"].code, GROUP_GONE_CODE)
        self.assertEqual(entries["gone"].expires_at, self.clock.now + 1000)
        self.assertEqual(entries["limited"].reason, "群信息接口限流，稍后自动重试")
        self.assertEqual(entries["limited"].expires_at, self.clock.now + 5)
        self.assertEqual(entries["denied"].reason, "no permission（code=11264, HTTP 403）")
        self.assertEqual(entries["denied"].expires_at, self.clock.now + 50)
        self.assertEqual(entries["missing_api"].reason, "群信息接口不可用（HTTP 404/405）")
        self.assertEqual(entries["network"].reason, "群信息接口网络错误，稍后自动重试")
        self.assertTrue(all(not entry.ok for entry in entries.values()))
        self.assertEqual(self.logger.errors, [])

    async def test_unknown_exception_logs_with_locator(self) -> None:
        boom = RuntimeError("boom")
        bot = FakeQQBot({"g1": boom})

        entry = (await self.directory.refresh(bot, ["g1"]))["g1"]

        self.assertFalse(entry.ok)
        self.assertRegex(entry.reason, r"^群信息查询异常，定位号 [0-9a-f]{8}$")
        locator = entry.reason.rsplit(" ", 1)[1]
        self.assertEqual(len(self.logger.errors), 1)
        message, exception = self.logger.errors[0]
        self.assertIn(locator, message)
        self.assertIs(exception, boom)

    async def test_invalid_payload_is_rejected_with_reason(self) -> None:
        bot = FakeQQBot({"g1": ["not", "an", "object"]})

        entry = (await self.directory.refresh(bot, ["g1"]))["g1"]

        self.assertFalse(entry.ok)
        self.assertEqual(entry.reason, "群信息响应格式无效")

    async def test_requests_are_spaced_by_global_interval(self) -> None:
        bot = FakeQQBot({gid: _info(gid, 1) for gid in ("a", "b", "c")})

        await self.directory.refresh(bot, ["a", "b", "c"])

        self.assertEqual(sorted(bot.calls), ["a", "b", "c"])
        self.assertEqual(sorted(self.sleeps), [0.04, 0.08])

    async def test_concurrent_refreshes_share_one_inflight_request(self) -> None:
        directory = QQGroupInfoDirectory(sleep=_no_sleep, min_interval=0, logger=self.logger)
        bot = FakeQQBot({"g1": _info("一群", 3)}, delay=0.01)

        first, second = await asyncio.gather(
            directory.refresh(bot, ["g1"]),
            directory.refresh(bot, ["g1"]),
        )

        self.assertEqual(bot.calls, ["g1"])
        self.assertEqual(first["g1"].group_name, "一群")
        self.assertEqual(second.get("g1"), None)
        self.assertEqual(directory.get("g1").group_name, "一群")

    async def test_cache_is_bounded(self) -> None:
        directory = QQGroupInfoDirectory(
            clock=self.clock, sleep=_no_sleep, min_interval=0, max_entries=2, logger=self.logger
        )
        bot = FakeQQBot({gid: _info(gid, 1) for gid in ("a", "b", "c")})
        for gid in ("a", "b", "c"):
            await directory.refresh(bot, [gid])
            self.clock.now += 1

        self.assertIsNone(directory.get("a"))
        self.assertIsNotNone(directory.get("b"))
        self.assertIsNotNone(directory.get("c"))


class QQAdapterContractTests(unittest.TestCase):
    def test_loaded_adapter_exposes_request_primitives(self) -> None:
        from nonebot.adapters.qq import Adapter, Bot

        self.assertTrue(callable(getattr(Bot, "_request", None)))
        self.assertTrue(callable(getattr(Adapter, "get_api_base", None)))


class SessionGroupInfoPresenterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = QQGroupInfoDirectory(sleep=_no_sleep, min_interval=0, logger=FakeLogger())
        asyncio.run(self.directory.refresh(FakeQQBot({
            "g-named": _info("修仙一群", 128, group_class_text="游戏"),
            "g-remark": _info("修仙二群", 64),
            "g-gone": FakeActionFailed(status_code=400, code=GROUP_GONE_CODE),
        }), ["g-named", "g-remark", "g-gone"]))

        class Preferences:
            def get_message_session_preferences(self):
                return {
                    "full_message_groups": set(),
                    "group_remarks": {"g-remark": "二群备注"},
                    "pinned_sessions": set(),
                }

        stack = [
            patch.object(message_routes, "qq_group_info_directory", self.directory),
            patch.object(message_routes, "_admin_config_application", return_value=Preferences()),
        ]
        for patcher in stack:
            patcher.start()
            self.addCleanup(patcher.stop)

    def _row(self, target_id: str, *, adapter: str = "QQ", title: str | None = None) -> dict:
        return {
            "adapter": adapter,
            "scene": "group",
            "target_id": target_id,
            "title": target_id if title is None else title,
            "last_content": "hi",
            "direction": "recv",
        }

    def test_cached_group_info_fills_title_and_member_count(self) -> None:
        rows = message_routes._prepare_session_rows([
            self._row("g-named"),
            self._row("g-remark"),
            self._row("g-gone"),
            self._row("g-unknown"),
            self._row("ob-group", adapter="OneBot V11", title=""),
        ])
        by_id = {row["target_id"]: row for row in rows}

        named = by_id["g-named"]
        self.assertEqual(named["title"], "修仙一群")
        self.assertEqual(named["avatar_text"], "修")
        self.assertEqual(named["group_member_num"], 128)
        self.assertEqual(named["group_class_text"], "游戏")
        self.assertFalse(named["group_info_pending"])

        remark = by_id["g-remark"]
        self.assertEqual(remark["title"], "二群备注")
        self.assertEqual(remark["raw_title"], "修仙二群")
        self.assertEqual(remark["group_member_num"], 64)

        gone = by_id["g-gone"]
        self.assertEqual(gone["title"], "g-gone")
        self.assertEqual(gone["group_info_error"], f"群已注销或不可用（{GROUP_GONE_CODE}）")
        self.assertFalse(gone["group_info_pending"])

        unknown = by_id["g-unknown"]
        self.assertTrue(unknown["group_info_pending"])
        self.assertNotIn("group_member_num", unknown)

        self.assertNotIn("group_info_pending", by_id["ob-group"])

    def test_existing_real_title_is_not_overwritten(self) -> None:
        rows = message_routes._prepare_session_rows([self._row("g-named", title="事件里的群名")])

        self.assertEqual(rows[0]["title"], "事件里的群名")
        self.assertEqual(rows[0]["group_member_num"], 128)


class GroupInfoRouteTests(unittest.TestCase):
    csrf_token = "group-info-csrf"

    def setUp(self) -> None:
        core.app.config.update(TESTING=True, SECRET_KEY="group-info-routes")
        self.client = core.app.test_client()
        self.directory = QQGroupInfoDirectory(sleep=_no_sleep, min_interval=0, logger=FakeLogger())
        for patcher in (
            patch.object(core, "ADMIN_IDS", {"admin-1"}),
            patch.object(message_routes, "qq_group_info_directory", self.directory),
            patch.object(message_routes, "run_async", side_effect=lambda coro: asyncio.run(coro)),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def _login(self) -> None:
        with self.client.session_transaction() as session:
            session["admin_id"] = "admin-1"
            session["_csrf_token"] = self.csrf_token

    def _post(self, data):
        return self.client.post(
            "/api/messages/group_info",
            json=data,
            headers={"X-CSRF-Token": self.csrf_token},
        )

    def test_requires_login(self) -> None:
        response = self.client.post("/api/messages/group_info", json={"group_ids": ["g1"]})

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), {"success": False, "error": "未登录"})

    def test_rejects_invalid_requests_with_reason(self) -> None:
        self._login()
        bot = FakeQQBot()
        with patch.object(message_routes, "get_bot_for_message_row", return_value=bot):
            cases = (
                ({"group_ids": "  "}, "缺少 group_ids"),
                ({"group_ids": {"a": 1}}, "group_ids 必须是数组"),
                ({"group_ids": [f"g{i}" for i in range(21)]}, "单次最多查询 20 个群"),
            )
            for payload, error in cases:
                with self.subTest(error=error):
                    self.assertEqual(
                        self._post(payload).get_json(), {"success": False, "error": error}
                    )
        self.assertEqual(bot.calls, [])

    def test_rejects_missing_or_non_qq_bot(self) -> None:
        self._login()
        for bot in (None, FakeQQBot(adapter="OneBot V11")):
            with self.subTest(bot=bot), patch.object(
                message_routes, "get_bot_for_message_row", return_value=bot
            ):
                self.assertEqual(
                    self._post({"group_ids": ["g1"]}).get_json(),
                    {"success": False, "error": "未找到在线 QQ 官方 Bot"},
                )
        self.assertEqual(self.directory.get("g1"), None)

    def test_returns_group_payloads_and_uses_row_bot(self) -> None:
        self._login()
        bot = FakeQQBot({
            "g1": _info("修仙一群", 99),
            "g2": FakeActionFailed(status_code=400, code=GROUP_GONE_CODE),
        })
        with patch.object(message_routes, "get_bot_for_message_row", return_value=bot) as selector:
            data = self._post({"group_ids": ["g1", "g2", "g1"], "bot_id": "app-1"}).get_json()

        selector.assert_called_once_with({"bot_id": "app-1", "adapter": "QQ"})
        self.assertTrue(data["success"])
        self.assertEqual(data["pending"], [])
        self.assertEqual(data["groups"]["g1"]["group_name"], "修仙一群")
        self.assertEqual(data["groups"]["g1"]["group_member_num"], 99)
        self.assertFalse(data["groups"]["g2"]["ok"])
        self.assertEqual(data["groups"]["g2"]["reason"], f"群已注销或不可用（{GROUP_GONE_CODE}）")
        self.assertEqual(sorted(bot.calls), ["g1", "g2"])


if __name__ == "__main__":
    unittest.main()
