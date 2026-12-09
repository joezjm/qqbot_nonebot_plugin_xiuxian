"""Small deterministic contracts for the mixed-load harness, not a load run."""
import asyncio
from contextvars import copy_context
from contextlib import AsyncExitStack, contextmanager
import io
import json
from pathlib import Path
import queue
from tests import mysql_client
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import mixed_command_probe as probe


def request(key="profile", actor="900001"):
    return {"key": key, "command": "profile", "input_text": "profile", "actor": actor}


class MixedProbeHelperTests(unittest.TestCase):
    def test_rank_projection_io_aggregates_beyond_top_query_diagnostics(self):
        recorder = probe.matrix.QueryRecorder()
        recorder.active = True
        connection = object()
        for index in range(25):
            recorder.record(connection, f"SELECT {index}", "execute", 10)
        statements = {
            "season_target": "SELECT r.rank_key FROM season_rank r WHERE r.user_id=? LIMIT 1",
            "season_count": "SELECT COUNT(1) + 1 AS rank_value FROM season_rank WHERE rank_key=?",
            "season_batch": "WITH targets AS MATERIALIZED (SELECT * FROM season_rank) SELECT * FROM targets",
            "boss_rank": "WITH ranked AS MATERIALIZED (SELECT * FROM boss_limit AS entry) SELECT * FROM ranked",
            "training_rank": "WITH top AS MATERIALIZED (SELECT * FROM player_data.training t LIMIT ?) SELECT * FROM top",
            "season_top": "SELECT r.rank_key FROM season_rank AS r WHERE r.rank_key=? LIMIT ?",
            "boss_rank_indexed": 'WITH target AS (SELECT integral FROM main."boss_limit" WHERE user_id=?) SELECT * FROM target',
            "boss_top_indexed": "SELECT user_id,COALESCE(integral,0) AS integral FROM boss_limit WHERE user_id IS NOT NULL LIMIT ?",
            "season_score_write": "UPDATE season_rank SET score=score+? WHERE rank_key=? AND user_id=?",
            "boss_score_write": 'UPDATE player_data."boss_limit" SET integral=xiuxian_int_sub(integral,?) WHERE user_id=?',
        }
        for sql in statements.values():
            recorder.record(connection, sql, "execute", .5)
            recorder.record(connection, sql, "fetch", .25)
        metrics = probe.recorder_metrics(recorder)
        self.assertEqual(20, len(metrics["top_queries"]))
        self.assertEqual({key: {"statements": 1, "total_ms": .75} for key in statements},
                         metrics["rank_projection_io"])

    def test_phase_selection_requires_real_nonlegacy_traffic(self):
        base = ["--fixture", "/tmp/fixture", "--report", "/tmp/report"]
        args = probe.parse_args(base + ["--scenario", "activity-rank-v12", "--phase-index", "2"])
        self.assertEqual(2, args.phase_index)
        self.assertEqual("activity-rank-v12", args.scenario)
        for extra in (["--phase-index", "0"],
                      ["--scenario", "activity-rank-v12", "--phase-index", "2", "--preflight-only"]):
            with self.subTest(extra=extra), self.assertRaises(SystemExit):
                probe.parse_args(base + extra)


    def test_report_streaming_does_not_build_a_second_full_json_string(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "report.json"
            value = {"samples": [{"user": "synthetic", "sql_ms": 1.25}] * 100}
            with patch.object(probe.json, "dumps", side_effect=AssertionError("full allocation")):
                probe.write_json_stream(target, value)
            self.assertEqual(json.loads(target.read_text()), value)
            with self.assertRaises(FileExistsError):
                probe.write_json_stream(target, value)

    def test_percentiles_expose_empty_and_small_sample_limits(self):
        self.assertIsNone(probe.percentile([], .99))
        self.assertEqual(probe.distribution([1, 2, 3, 4]),
                         {"p50": 2, "p95": 4, "p99": 4, "max": 4})

    def test_overlap_distinguishes_interval_overlap_from_a_task_count(self):
        self.assertEqual(probe.interval_overlap([
            {"start": 0, "end": 1}, {"start": 1, "end": 2}], "start", "end")["peak_active_intervals"], 1)
        overlapping = probe.interval_overlap([
            {"start": 0, "end": 2}, {"start": 1, "end": 3}], "start", "end")
        self.assertEqual(overlapping["peak_active_intervals"], 2)
        self.assertEqual(overlapping["time_with_multiple_active_ms"], 1000)


    def test_router_does_not_mix_context_owned_queries(self):
        router = probe.QueryRouter(Path(tempfile.gettempdir()))
        connection = object()
        router.connections[id(connection)] = "fixture.db"
        first, second = probe.request_row(request(), 1), probe.request_row(request(actor="900002"), 2)
        context_a, context_b = copy_context(), copy_context()
        context_a.run(probe.ACTIVE.set, first)
        context_b.run(probe.ACTIVE.set, second)
        context_a.run(router.record, connection, "SELECT 1", "execute", 3)
        context_b.run(router.record, connection, "SELECT 2", "execute", 7)
        context_a.run(router.record, connection, "SELECT 1", "fetch", 2)
        self.assertEqual(first["_recorder"].snapshot()["by_database"]["fixture.db"]["total_ms"], 5)
        self.assertEqual(second["_recorder"].snapshot()["by_database"]["fixture.db"]["total_ms"], 7)
        self.assertEqual(len(first["_recorder"].by_sql), 1)
        router.phase_active = True
        router.record(connection, "SELECT 3", "execute", 1)
        self.assertEqual(router.unattributed, 1)

    def test_only_explicit_message_worker_on_its_database_is_background(self):
        router = probe.QueryRouter(Path(tempfile.gettempdir()))
        message, game = object(), object()
        router.message_database = "/tmp/message.db"
        router.connections.update({id(message): "/tmp/message.db", id(game): "/tmp/game.db"})
        router.phase_active = True
        token = probe.BACKGROUND_SQL.set("message_writer")
        try:
            router.record(message, "INSERT INTO messages VALUES (?)", "execute", 2)
            router.record(game, "SELECT 1", "execute", 3)
        finally:
            probe.BACKGROUND_SQL.reset(token)
        router.record(message, "SELECT 2", "execute", 4)
        self.assertEqual(router.unattributed, 2)
        self.assertEqual(len(router.unattributed_details), 2)
        self.assertEqual(router.background.snapshot()["by_database"]["message.db"]["query_count"], 1)
        self.assertEqual(router.background.snapshot()["by_database"]["message.db"]["total_ms"], 2)

    def test_message_worker_wrapper_preserves_real_body_and_rejects_late_install(self):
        observed = []
        module = SimpleNamespace(_message_db_writer_started=False,
                                 _message_db_writer_loop=lambda: observed.append(probe.BACKGROUND_SQL.get()))
        module.init_message_db = lambda: module._message_db_writer_loop()
        with patch.object(probe, "ROUTER", probe.QueryRouter("/tmp")):
            probe.prepare_message_writer(module, "/tmp/message.db")
            self.assertEqual(observed, ["message_writer"])
            self.assertIsNone(probe.BACKGROUND_SQL.get())
            module._message_db_writer_started = True
            with self.assertRaisesRegex(RuntimeError, "started before"):
                probe.prepare_message_writer(module, "/tmp/message.db")

    def test_exact_rank_counters_use_complete_sql_beyond_the_top_twenty(self):
        recorder = probe.matrix.QueryRecorder()
        recorder.active = True
        connection = object()
        recorder.connections[id(connection)] = "game.db"
        for index in range(21):
            recorder.record(connection, f"SELECT {index}", "execute", 10)
        recorder.record(connection, 'SELECT 1 + COUNT(DISTINCT xiuxian_int_sort_key_compact("exp")) '
                        'FROM user_xiuxian WHERE xiuxian_int_sort_key_compact("exp") > ?', "execute", 1)
        metrics = probe.recorder_metrics(recorder)
        self.assertEqual(len(metrics["top_queries"]), 20)
        self.assertEqual(metrics["exact_rank_scans"],
                         {"statements": 1, "exp_recomputations": 1, "stone_recomputations": 0, "total_ms": 1})


    def test_cohorts_only_group_profiles_and_keep_all_rank_worker_totals(self):
        rows = []
        connection = object()
        seek = ('WITH RECURSIVE numeric_rank_keys(value) AS '
                '(SELECT xiuxian_int_sort_key_compact("exp") FROM user_xiuxian) '
                'SELECT * FROM numeric_rank_keys')
        for index, (key, cohort, latency) in enumerate((
            ("profile_info", "near", 10), ("profile_info", "near", 30),
            ("profile_info", "deep", 100), ("training", "near", 1000),
        )):
            row = probe.request_row({**request(key=key), "rank_cohort": cohort}, index)
            row["_recorder"].record(connection, seek, "execute", 2)
            row["_recorder"].record(connection, seek, "fetch", 1)
            row["sql"] = probe.recorder_metrics(row["_recorder"], rank_cpu_ms=row["_rank_cpu_ms"])
            row.update(outcome="success", scheduled_at=0, completed_at=latency / 1000,
                       e2e_ms=latency, service_ms=latency, queue_ms=0,
                       loop_dispatch_delay_ms=0, producer_delay_ms=0,
                       db_query_count=1, db_total_ms=3)
            rows.append(row)
        rows[0]["sql_threads"] = {f"xiuxian-exact-rank_{index}":
                                  {"calls": 1, "wall_ms": 2, "cpu_ms": 1} for index in range(25)}
        rows[0]["sql_threads"]["asyncio_0"] = {"calls": 100, "wall_ms": 100, "cpu_ms": 100}
        for row, calls, wall, cpu in ((rows[1], 2, 3, 2), (rows[2], 1, 4, 3), (rows[3], 9, 9, 9)):
            row["sql_threads"] = {"xiuxian-exact-rank_0": {"calls": calls, "wall_ms": wall, "cpu_ms": cpu}}
        summary = probe.summarize(rows)
        self.assertEqual(summary["commands"]["profile_info"]["n"], 3)
        self.assertEqual(summary["commands"]["profile_info"]["exact_rank_worker_sql"],
                         {"calls": 28, "wall_ms": 57, "cpu_ms": 30})
        self.assertEqual(summary["commands"]["profile_info"]["exact_rank_operations"]["seek_batch"]["statements"], 3)
        self.assertEqual(summary["exact_rank_worker_sql"], {"calls": 37, "wall_ms": 66, "cpu_ms": 39})
        near = summary["rank_cohorts"]["near"]
        self.assertEqual(near["n"], 2)
        self.assertEqual(near["e2e_ms"], {"p50": 10, "p95": 30, "p99": 30, "max": 30})
        self.assertEqual(near["db_queries"], 2)
        self.assertEqual(near["db_total_ms"], 6)
        self.assertEqual(near["exact_rank_worker_sql"], {"calls": 27, "wall_ms": 53, "cpu_ms": 27})
        self.assertEqual(near["exact_rank_operations"]["seek_batch"]["total_ms"], 6)
        self.assertEqual(summary["rank_cohorts"]["deep"]["n"], 1)
        self.assertNotIn("cache", near)
        self.assertNotIn("cache", summary["commands"]["profile_info"])


    def test_preflight_plan_requires_unique_resolved_matchers_and_messages(self):
        entry = {"command": "profile", "aliases": []}
        self.assertEqual(probe.validate_plan([request()], [entry]), {"profile": entry})
        with self.assertRaisesRegex(RuntimeError, "resolved to 0"):
            probe.validate_plan([request()], [])
        with self.assertRaisesRegex(RuntimeError, "resolved to 2"):
            probe.validate_plan([request()], [entry, entry])
        with self.assertRaisesRegex(ValueError, "message IDs"):
            probe.validate_plan([{**request(), "number": 1}, {**request(), "number": 1}], [entry])

    def test_resource_stops_preserve_existing_caps(self):
        good = {"available_mb": 1024, "disk_free_bytes": 3 * 1024 ** 3,
                "max_wal_bytes": 0, "rss_mb": 200}
        self.assertIsNone(probe.resource_violation(good))
        for changes in ({"available_mb": 767}, {"disk_free_bytes": 2 * 1024 ** 3 - 1},
                        {"max_wal_bytes": 256 * 1024 ** 2 + 1}, {"rss_mb": 901}):
            self.assertIsNotNone(probe.resource_violation({**good, **changes}))

    def test_cli_keeps_arrival_rate_separate_from_inflight_cap(self):
        args = probe.parse_args(["--fixture", "/tmp/fixture", "--report", "/tmp/report",
                                 "--concurrency", "1,5,10,20", "--arrival-rate", "50",
                                 "--preflight-only"])
        self.assertEqual(args.concurrency, [1, 5, 10, 20])
        self.assertEqual(args.arrival_rate, 50)
        self.assertTrue(args.preflight_only)
        with patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
            probe.parse_args(["--fixture", "/tmp/fixture", "--report", "/tmp/report",
                              "--requests-per-phase", "160", "--arrival-rate", ".5"])

    def test_rank_scenarios_retain_frozen_participants_and_no_bulk(self):
        for scenario in ("rank-seek-v6", "dynamic-relation-v7"):
            with self.subTest(scenario=scenario):
                args = probe.parse_args(["--fixture", "/tmp/fixture", "--report", "/tmp/report",
                                         "--scenario", scenario, "--preflight-only"])
                self.assertEqual(args.scenario, scenario)
                self.assertEqual(args.participants, 128)
                for extra in (("--participants", "32"), ("--bulk-only",)):
                    with patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
                        probe.parse_args(["--fixture", "/tmp/fixture", "--report", "/tmp/report",
                                          "--scenario", scenario, *extra])


class MixedProbeRankStateTests(unittest.TestCase):
    state_sql = (
        "SELECT rank_state.exp_generation, rank_state.stone_generation, "
        "target.user_id, xiuxian_int_sort_key_compact(target.exp), "
        "xiuxian_int_sort_key_compact(target.stone) "
        "FROM xiuxian_numeric_rank_generation AS rank_state "
        "LEFT JOIN user_xiuxian AS target ON target.user_id=? "
        "WHERE rank_state.singleton=1"
    )

    @contextmanager
    def state_connection(self):
        from nonebot_plugin_xiuxian_2.core.numeric import register_numeric_functions

        old_connect, old_router, old_recorder = mysql_client.connect, probe.ROUTER, probe.matrix.RECORDER
        token = probe.ACTIVE.set(None)
        connection = None
        try:
            probe.install_sql_timing(tempfile.gettempdir())
            connection = mysql_client.connect(":memory:")
            register_numeric_functions(connection)
            connection.execute("SELECT 1"
)
            connection.execute("INSERT INTO xiuxian_numeric_rank_generation VALUES(1,17,23)")
            connection.execute("DELETE FROM xiuxian_numeric_rank_generation")
            connection.execute("INSERT INTO user_xiuxian(user_id,exp,stone) VALUES(?,?,?)", (
                "900001", str(10**120 + 7).encode(), str(-(10**95 + 11)).encode()))
            yield connection
        finally:
            if connection is not None:
                connection.close()
            probe.ACTIVE.reset(token)
            mysql_client.connect, probe.ROUTER, probe.matrix.RECORDER = old_connect, old_router, old_recorder


class MixedProbeDispatchTests(unittest.IsolatedAsyncioTestCase):
    async def _dispatch(self, *, allowed=True, cancel=False):
        import nonebot
        from nonebot.adapters.onebot.v11 import Adapter, Bot
        from nonebot.matcher import Matcher
        from nonebot.params import Depends
        from nonebot.rule import Rule
        from tests.command_probe import make_event

        try:
            nonebot.get_driver()
        except ValueError:
            nonebot.init(log_level="ERROR")
        calls, seen = [], []

        async def resource():
            calls.append("open")
            try:
                yield object()
            finally:
                calls.append("close")

        async def rule(value=Depends(resource)):
            calls.append("rule")
            seen.append(value)
            return allowed

        async def handler(value=Depends(resource)):
            calls.append("handler")
            seen.append(value)
            if cancel:
                await asyncio.sleep(30)

        matcher = Matcher.new(type_="message", rule=Rule(rule), handlers=[handler], block=True)
        row = probe.request_row(request(), 1)
        bot = Bot(Adapter(nonebot.get_driver()), "900000")
        try:
            async with AsyncExitStack() as stack:
                operation = probe.dispatch_matcher_once(
                    row, matcher, bot, make_event("profile", "900001", 1), {}, stack)
                if cancel:
                    with self.assertRaises(asyncio.TimeoutError):
                        await asyncio.wait_for(operation, timeout=.05)
                else:
                    await operation
                self.assertNotIn("close", calls)
            self.assertEqual(calls[-1], "close")
        finally:
            matcher.destroy()
        self.assertEqual(calls.count("rule"), 1)
        self.assertEqual(calls.count("open"), 1)
        self.assertLessEqual(row["matcher_check_started_at"], row["matcher_check_completed_at"])
        return row, calls, seen

    async def test_real_rule_and_handler_run_once_with_shared_dependency_lifecycle(self):
        row, calls, seen = await self._dispatch()
        self.assertEqual(calls, ["open", "rule", "handler", "close"])
        self.assertIs(seen[0], seen[1])
        self.assertEqual(row["blocked"], [])
        self.assertLessEqual(row["matcher_check_completed_at"], row["handler_started_at"])
        self.assertLessEqual(row["handler_started_at"], row["handler_completed_at"])

    async def test_real_rule_rejection_never_runs_handler(self):
        row, calls, _ = await self._dispatch(allowed=False)
        self.assertEqual(calls, ["open", "rule", "close"])
        self.assertNotIn("handler_started_at", row)
        self.assertEqual(row["blocked"], ["permission/rule rejected before handler"])

    async def test_timeout_preserves_handler_end_and_dependency_cleanup(self):
        row, calls, _ = await self._dispatch(cancel=True)
        self.assertEqual(calls, ["open", "rule", "handler", "close"])
        self.assertIn("handler_completed_at", row)


class MixedProbeOwnedTaskTests(unittest.IsolatedAsyncioTestCase):
    async def test_message_queue_drain_waits_for_actual_job_completion(self):
        jobs = queue.Queue()
        jobs.reserved_bytes = 10
        jobs.put("actual work")
        module = SimpleNamespace(_message_db_jobs=jobs, _message_db_dropped_jobs=0)

        async def finish():
            await asyncio.sleep(.01)
            jobs.get_nowait()
            with jobs.mutex:
                jobs.reserved_bytes = 0
            jobs.task_done()

        task = asyncio.create_task(finish())
        state = await probe.drain_message_writer(module)
        await task
        self.assertEqual(state["unfinished_jobs"], 0)
        self.assertEqual(state["reserved_bytes"], 0)
        self.assertGreater(state["drain_ms"], 0)
        jobs.put("undrained")
        with self.assertRaisesRegex(RuntimeError, "did not drain"):
            await probe.drain_message_writer(module, timeout=0)

    async def test_drain_only_cancels_request_owned_work(self):
        owned = asyncio.create_task(asyncio.sleep(30))
        unrelated = asyncio.create_task(asyncio.sleep(30))
        row = {"_tasks": [owned], "blocked": [], "errors": []}
        try:
            await probe.drain_owned(row, timeout=.001)
            self.assertTrue(owned.cancelled())
            self.assertFalse(unrelated.done())
            self.assertEqual(row["blocked"], ["owned background work did not drain"])
        finally:
            unrelated.cancel()
            await asyncio.gather(unrelated, return_exceptions=True)


if __name__ == "__main__":
    unittest.main()
