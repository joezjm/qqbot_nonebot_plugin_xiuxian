"""查阅票据：令牌格式、签发 / 解析 / 复用缓存 / 清理；隔离库上的真实读写。"""

from __future__ import annotations

import os
import re
import tempfile
import threading
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.player_web import application as application_module
from nonebot_plugin_xiuxian_2.features.player_web.application import PlayerWebApplication, cleanup_expired_tickets
from nonebot_plugin_xiuxian_2.features.player_web.schemas import ViewTicket
from nonebot_plugin_xiuxian_2.features.player_web.settings import load_player_web_settings
from nonebot_plugin_xiuxian_2.features.player_web.tokens import (
    TOKEN_LENGTH,
    digest_matches,
    is_well_formed,
    new_token,
    token_digest,
)

BASE_URL = "https://xiuxian.example.com"
ISOLATED = bool(os.environ.get("XIUXIAN_MYSQL_SCHEMA_PREFIX") and os.environ.get("XIUXIAN_MYSQL_USER"))


def _settings(**overrides):
    config = {"player_web_enabled": True, **overrides}
    return load_player_web_settings(config, public_base_url=overrides.pop("url", BASE_URL), pool_size=8, admin_web_port=5888)


class Clock:
    def __init__(self, now: float = 1_800_000_000) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


class FakeRepository:
    def __init__(self, characters=("u1",)) -> None:
        self.characters = set(characters)
        self.rows: dict[str, ViewTicket] = {}
        self.inserts = 0
        self.finds = 0
        self.deleted_batches: list[tuple[int, int]] = []

    def character_exists(self, user_id: str) -> bool:
        return user_id in self.characters

    def insert(self, ticket: ViewTicket) -> None:
        self.inserts += 1
        self.rows[ticket.token_hash] = ticket

    def find(self, token_hash: str):
        self.finds += 1
        ticket = self.rows.get(token_hash)
        if ticket is None:
            return None, False
        return ticket, ticket.user_id in self.characters

    def delete_expired_batch(self, before: int, limit: int) -> int:
        self.deleted_batches.append((before, limit))
        expired = [key for key, ticket in self.rows.items() if ticket.expires_at < before][:limit]
        for key in expired:
            del self.rows[key]
        return len(expired)


def _app(repository=None, clock=None, **settings):
    repository = repository or FakeRepository()
    clock = clock or Clock()
    return PlayerWebApplication(_settings(**settings), repository=repository, clock=clock), repository, clock


def _token(url: str) -> str:
    match = re.fullmatch(re.escape(BASE_URL) + r"/v/([A-Za-z0-9_-]{43})", url)
    assert match, url
    return match.group(1)


class TokenTests(unittest.TestCase):
    def test_generated_tokens_have_43_urlsafe_characters_and_differ(self) -> None:
        tokens = {new_token() for _ in range(50)}
        self.assertEqual(len(tokens), 50)
        for token in tokens:
            self.assertEqual(len(token), TOKEN_LENGTH)
            self.assertTrue(is_well_formed(token))

    def test_malformed_tokens_are_rejected(self) -> None:
        for value in ("", "A" * 42, "A" * 44, "A" * 42 + "=", "A" * 42 + "/", "A" * 42 + "\n", None, 123, "Ａ" * 43):
            with self.subTest(value=value):
                self.assertFalse(is_well_formed(value))

    def test_digest_is_sha256_hex_and_compare_is_exact(self) -> None:
        digest = token_digest("A" * 43)
        self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.assertTrue(digest_matches(digest, digest))
        self.assertFalse(digest_matches(digest[:-1] + "0" if digest[-1] != "0" else digest[:-1] + "1", digest))
        self.assertFalse(digest_matches(None, digest))


class IssueTests(unittest.TestCase):
    def test_issue_inserts_one_row_with_digest_only(self) -> None:
        application, repository, clock = _app()
        result = application.issue_view_ticket("u1", "rank")
        self.assertTrue(result.ok)
        self.assertEqual(result.expires_in, 86400)
        token = _token(result.url)
        self.assertNotIn(token, repr(result))
        [ticket] = repository.rows.values()
        self.assertEqual(ticket.token_hash, token_digest(token))
        self.assertEqual((ticket.kind, ticket.user_id, ticket.landing), ("view", "u1", "rank"))
        self.assertEqual((ticket.created_at, ticket.expires_at), (int(clock.now), int(clock.now) + 86400))
        self.assertNotIn(token, repr(ticket))

    def test_command_issue_always_creates_a_new_ticket_and_keeps_old_ones(self) -> None:
        application, repository, _ = _app()
        first = application.issue_view_ticket("u1")
        second = application.issue_view_ticket("u1")
        self.assertNotEqual(first.url, second.url)
        self.assertEqual(repository.inserts, 2)
        self.assertTrue(application.resolve_view_ticket(_token(first.url)).ok)
        self.assertTrue(application.resolve_view_ticket(_token(second.url)).ok)

    def test_invalid_landing_falls_back_to_home(self) -> None:
        application, repository, _ = _app()
        application.issue_view_ticket("u1", "../admin")
        self.assertEqual(next(iter(repository.rows.values())).landing, "home")

    def test_rejections_carry_specific_reasons_and_do_not_write(self) -> None:
        cases = (
            ({"player_web_enabled": False}, {}, "player_web_disabled"),
            ({"url": ""}, {}, "player_web_not_configured"),
            ({"url": "http://xiuxian.example.com"}, {}, "player_web_not_configured"),
            ({"player_web_view_ticket_ttl": 10}, {}, "player_web_config_invalid"),
            ({}, {"impersonating": True}, "player_web_impersonating"),
        )
        for settings, kwargs, reason in cases:
            with self.subTest(reason=reason, settings=settings):
                application, repository, _ = _app(**settings)
                result = application.issue_view_ticket("u1", **kwargs)
                self.assertEqual(result.reason, reason)
                self.assertEqual(result.url, "")
                self.assertEqual(repository.inserts, 0)

    def test_missing_character_is_rejected(self) -> None:
        application, repository, _ = _app()
        self.assertEqual(application.issue_view_ticket("ghost").reason, "player_web_character_missing")
        self.assertEqual(application.issue_view_ticket("").reason, "player_web_character_missing")
        self.assertEqual(repository.inserts, 0)

    def test_configured_ttl_is_used(self) -> None:
        application, repository, clock = _app(player_web_view_ticket_ttl=300)
        result = application.issue_view_ticket("u1")
        self.assertEqual(result.expires_in, 300)
        self.assertEqual(next(iter(repository.rows.values())).expires_at, int(clock.now) + 300)


class ReuseCacheTests(unittest.TestCase):
    def test_help_issue_reuses_while_remaining_is_at_least_an_hour(self) -> None:
        application, repository, clock = _app()
        first = application.issue_view_ticket("u1", reuse=True)
        clock.now += 86400 - 3600
        second = application.issue_view_ticket("u1", reuse=True)
        self.assertEqual(first.url, second.url)
        self.assertTrue(second.reused)
        self.assertEqual(second.expires_in, 3600)
        self.assertEqual(repository.inserts, 1)
        clock.now += 1
        third = application.issue_view_ticket("u1", reuse=True)
        self.assertNotEqual(first.url, third.url)
        self.assertEqual(repository.inserts, 2)

    def test_threshold_is_half_ttl_for_short_ttls(self) -> None:
        application, repository, clock = _app(player_web_view_ticket_ttl=600)
        self.assertEqual(application.reuse_min_remaining, 300)
        first = application.issue_view_ticket("u1", reuse=True)
        clock.now += 300
        self.assertEqual(application.issue_view_ticket("u1", reuse=True).url, first.url)
        clock.now += 1
        self.assertNotEqual(application.issue_view_ticket("u1", reuse=True).url, first.url)

    def test_command_issue_neither_reads_nor_fills_the_cache(self) -> None:
        application, repository, _ = _app()
        application.issue_view_ticket("u1")
        self.assertEqual(application.reuse_size(), 0)
        cached = application.issue_view_ticket("u1", reuse=True)
        self.assertNotEqual(application.issue_view_ticket("u1").url, cached.url)
        self.assertEqual(repository.inserts, 3)

    def test_cache_keys_by_user_and_landing_and_is_bounded_lru(self) -> None:
        repository = FakeRepository(characters=("a", "b", "c"))
        application = PlayerWebApplication(_settings(), repository=repository, clock=Clock(), reuse_capacity=2)
        a = application.issue_view_ticket("a", reuse=True)
        b = application.issue_view_ticket("b", reuse=True)
        self.assertEqual(application.issue_view_ticket("a", reuse=True).url, a.url)
        application.issue_view_ticket("c", reuse=True)
        self.assertEqual(application.reuse_size(), 2)
        self.assertEqual(application.issue_view_ticket("a", reuse=True).url, a.url)
        self.assertNotEqual(application.issue_view_ticket("b", reuse=True).url, b.url)
        self.assertNotEqual(application.issue_view_ticket("a", "rank", reuse=True).url, a.url)

    def test_rejected_users_never_hit_the_cache(self) -> None:
        application, repository, _ = _app()
        cached = application.issue_view_ticket("u1", reuse=True)
        self.assertTrue(cached.ok)
        repository.characters.clear()
        self.assertEqual(application.issue_view_ticket("u1", reuse=True).reason, "player_web_character_missing")
        self.assertEqual(
            application.issue_view_ticket("u1", reuse=True, impersonating=True).reason, "player_web_impersonating"
        )


class ResolveTests(unittest.TestCase):
    def test_valid_ticket_resolves_repeatedly_until_expiry(self) -> None:
        application, _, clock = _app()
        token = _token(application.issue_view_ticket("u1", "daily").url)
        for _ in range(3):
            result = application.resolve_view_ticket(token)
            self.assertTrue(result.ok)
            self.assertEqual((result.user_id, result.landing), ("u1", "daily"))
        clock.now += 86399
        self.assertEqual(application.resolve_view_ticket(token).expires_in, 1)
        clock.now += 1
        self.assertEqual(application.resolve_view_ticket(token).reason, "player_web_ticket_expired")

    def test_malformed_token_does_not_query(self) -> None:
        application, repository, _ = _app()
        for token in ("", "short", "A" * 44, None, "A" * 42 + "!"):
            with self.subTest(token=token):
                self.assertEqual(application.resolve_view_ticket(token).reason, "player_web_ticket_invalid")
        self.assertEqual(repository.finds, 0)

    def test_unknown_or_tampered_token_is_invalid(self) -> None:
        application, repository, _ = _app()
        token = _token(application.issue_view_ticket("u1").url)
        tampered = ("B" if token[0] != "B" else "C") + token[1:]
        self.assertEqual(application.resolve_view_ticket(tampered).reason, "player_web_ticket_invalid")
        self.assertEqual(repository.finds, 1)

    def test_deleted_character_is_reported(self) -> None:
        application, repository, _ = _app()
        token = _token(application.issue_view_ticket("u1").url)
        repository.characters.clear()
        self.assertEqual(application.resolve_view_ticket(token).reason, "player_web_character_missing")

    def test_disabled_player_web_rejects_without_query(self) -> None:
        application, repository, _ = _app(player_web_enabled=False)
        self.assertEqual(application.resolve_view_ticket("A" * 43).reason, "player_web_disabled")
        self.assertEqual(repository.finds, 0)

    def test_other_kinds_are_not_view_tickets(self) -> None:
        application, repository, clock = _app()
        token = "L" * 43
        repository.insert(ViewTicket(token_digest(token), "login", "u1", "home", int(clock.now) + 60, int(clock.now)))
        self.assertEqual(application.resolve_view_ticket(token).reason, "player_web_ticket_invalid")


class CleanupTests(unittest.TestCase):
    def test_cleanup_deletes_tickets_expired_over_a_day_in_batches(self) -> None:
        application, repository, clock = _app()
        for _ in range(5):
            application.issue_view_ticket("u1")
        clock.now += 86400
        keep = application.issue_view_ticket("u1")
        clock.now += 86401
        self.assertEqual(application.cleanup_expired_tickets(batch_size=2), 5)
        self.assertEqual([limit for _, limit in repository.deleted_batches], [2, 2, 2])
        self.assertEqual(len(repository.rows), 1)
        clock.now -= 86401
        self.assertTrue(application.resolve_view_ticket(_token(keep.url)).ok)

    def test_cleanup_stops_after_max_batches(self) -> None:
        repository = FakeRepository()
        repository.delete_expired_batch = lambda before, limit: limit
        self.assertEqual(cleanup_expired_tickets(repository, now=0, batch_size=10, max_batches=3), 30)

    def test_concurrent_cleanup_is_skipped(self) -> None:
        started, release = threading.Event(), threading.Event()
        calls = []

        class Blocking(FakeRepository):
            def delete_expired_batch(self, before, limit):
                calls.append(before)
                started.set()
                release.wait(5)
                return 0

        repository = Blocking()
        worker = threading.Thread(target=cleanup_expired_tickets, args=(repository,), kwargs={"now": 100})
        worker.start()
        self.assertTrue(started.wait(5))
        try:
            self.assertEqual(cleanup_expired_tickets(repository, now=100), 0)
        finally:
            release.set()
            worker.join(5)
        self.assertEqual(len(calls), 1)

    def test_tokens_never_reach_the_log(self) -> None:
        application, _, _ = _app()
        with self.assertLogs(application_module.logger, level="INFO") as captured:
            result = application.issue_view_ticket("u1")
        token = _token(result.url)
        joined = "\n".join(captured.output)
        self.assertNotIn(token, joined)
        self.assertNotIn("u1 ", joined)
        self.assertIn("[玩家网页] 签发票据", joined)


@unittest.skipUnless(ISOLATED, "needs the isolated test schemas (XIUXIAN_MYSQL_SCHEMA_PREFIX)")
class IsolatedRepositoryTests(unittest.TestCase):
    """隔离库（``test_fix_``）上的真实读写：只碰本测试生成的唯一 user_id 与票据。"""

    def setUp(self) -> None:
        from nonebot_plugin_xiuxian_2.features.player_web.repository import PlayerWebTicketRepository
        from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
        from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings import schema_for

        self.uow = DatabaseUnitOfWork
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = Path(self.directory.name) / "xiuxian.db"
        schema, _ = schema_for(self.database)
        self.assertTrue(schema.startswith(os.environ["XIUXIAN_MYSQL_SCHEMA_PREFIX"]))
        self.repository = PlayerWebTicketRepository(self.database)
        self.user_id = "pwtest-" + new_token()[:20]
        self.addCleanup(self._purge)

    def _purge(self) -> None:
        with self.uow(self.database) as uow:
            uow.execute("DELETE FROM player_web_tickets WHERE user_id=?", (self.user_id,))

    def _count(self) -> int:
        with self.uow(self.database, read_only=True) as uow:
            row = uow.query_one("SELECT COUNT(*) AS n FROM player_web_tickets WHERE user_id=?", (self.user_id,))
            return int(row["n"])

    def test_insert_find_and_cleanup_round_trip(self) -> None:
        clock = Clock(1_900_000_000)
        application = PlayerWebApplication(_settings(), repository=self.repository, clock=clock)
        self.assertFalse(self.repository.character_exists(self.user_id))
        self.assertEqual(application.issue_view_ticket(self.user_id).reason, "player_web_character_missing")
        self.repository.character_exists = lambda user_id: user_id == self.user_id
        first = application.issue_view_ticket(self.user_id, "rank")
        second = application.issue_view_ticket(self.user_id)
        self.assertEqual(self._count(), 2)
        ticket, exists = self.repository.find(token_digest(_token(first.url)))
        self.assertEqual((ticket.user_id, ticket.landing, ticket.kind), (self.user_id, "rank", "view"))
        self.assertEqual(ticket.expires_at - ticket.created_at, 86400)
        self.assertFalse(exists)
        self.assertEqual(application.resolve_view_ticket(_token(second.url)).reason, "player_web_character_missing")
        self.assertEqual(self.repository.find("0" * 64), (None, False))
        clock.now += 86400 + 86400
        self.assertEqual(self._count(), 2)
        clock.now += 1
        before = int(clock.now) - 86400
        while self.repository.delete_expired_batch(before, 1000) == 1000:
            pass
        self.assertEqual(self._count(), 0)

    def test_issue_does_not_touch_the_game_storage_connection_lock(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database.game_storage import XiuxianDateManage

        lock = XiuxianDateManage()._conn_lock
        self.repository.character_exists = lambda user_id: True
        application = PlayerWebApplication(_settings(), repository=self.repository, clock=Clock())
        done = threading.Event()
        with lock:
            worker = threading.Thread(target=lambda: (application.issue_view_ticket(self.user_id), done.set()))
            worker.start()
            self.assertTrue(done.wait(10), "签发在 game_storage 主连接锁被占用时阻塞")
            worker.join(5)
        self.assertEqual(self._count(), 1)


if __name__ == "__main__":
    unittest.main()
