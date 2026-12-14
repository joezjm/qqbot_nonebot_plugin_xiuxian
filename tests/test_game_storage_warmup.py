"""The store's one-time initialisation guard and the startup warm-up.

Importing the package connects to MySQL, so the tests load the two definitions
under test straight from the source instead.
"""

from __future__ import annotations

import ast
import threading
import unittest
from pathlib import Path
from unittest import mock

SOURCE = Path(__file__).parents[1] / "nonebot_plugin_xiuxian_2/infrastructure/database/game_storage.py"


def _load():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    wanted = {"XiuxianDateManage", "warm_database"}
    nodes = [
        node for node in tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and node.name in wanted
    ]
    assert {node.name for node in nodes} == wanted, "the definitions under test were renamed"
    # Keep the guard and the methods that take part in it. The rest of the class
    # needs the whole package, and is not what these tests are about.
    store = next(node for node in nodes if isinstance(node, ast.ClassDef))
    keep = {"_instance", "_has_init", "_init_lock"}
    methods = {"__new__", "__init__", "_initialize"}
    kept = []
    for item in store.body:
        is_setting = isinstance(item, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in keep for target in item.targets)
        if is_setting:
            kept.append(item)
        elif isinstance(item, ast.FunctionDef) and item.name in methods:
            item.decorator_list = []
            kept.append(item)
    assert len(kept) == len(keep) + len(methods), "the initialisation guard changed shape"
    store.body = kept

    class Logger:
        def __init__(self) -> None:
            self.warnings: list[str] = []

        def warning(self, message: str) -> None:
            self.warnings.append(message)

    logger = Logger()
    namespace = {"threading": threading, "logger": logger, "xiuxian_num": "key"}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["XiuxianDateManage"], namespace["warm_database"], logger


Store, warm_database, _ = _load()


class _Store(Store):
    """The real store with its own instance and flag."""

    _instance = {}
    _has_init = {}


class GameStorageWarmupTests(unittest.TestCase):
    def setUp(self) -> None:
        _Store._instance.clear()
        _Store._has_init.clear()

    def test_concurrent_first_use_initialises_once(self) -> None:
        # A command and the startup warm-up may both be the first to use the store.
        calls = []
        lock = threading.Lock()
        entered = threading.Event()
        release = threading.Event()

        def initialize(self) -> None:
            with lock:
                calls.append(threading.current_thread().name)
            # Hold the lock until the other users are waiting for it.
            entered.set()
            release.wait(timeout=10)

        with mock.patch.object(_Store, "_initialize", initialize):
            results = []

            def use() -> None:
                results.append(_Store())

            # Gives the others time to queue up behind the one that got the lock.
            threading.Timer(0.3, release.set).start()
            threads = [threading.Thread(target=use, name=f"user-{index}") for index in range(8)]
            for thread in threads:
                thread.start()
            self.assertTrue(entered.wait(timeout=10))
            for thread in threads:
                thread.join(timeout=10)
        self.assertEqual(1, len(calls))
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(8, len(results))
        self.assertEqual(1, len({id(instance) for instance in results}))
        self.assertTrue(_Store._has_init["key"])

    def test_failed_initialisation_is_retried_on_the_next_use(self) -> None:
        attempts = []

        def initialize(self) -> None:
            attempts.append(1)
            if len(attempts) == 1:
                raise ConnectionError("database not ready yet")

        with mock.patch.object(_Store, "_initialize", initialize):
            with self.assertRaises(ConnectionError):
                _Store()
            self.assertFalse(_Store._has_init.get("key"))
            _Store()
        self.assertEqual(2, len(attempts))
        self.assertTrue(_Store._has_init["key"])

    def test_warm_database_reports_a_failure_and_does_not_raise(self) -> None:
        store, warm, logger = _load()
        attempts = []

        def initialize(self) -> None:
            attempts.append(1)
            if len(attempts) == 1:
                raise ConnectionError("database not ready yet")

        with mock.patch.object(store, "_initialize", initialize):
            self.assertFalse(warm())
            self.assertFalse(store._has_init.get("key"))
            self.assertTrue(warm())
            self.assertTrue(warm())  # already done: no new attempt
        self.assertEqual(2, len(attempts))
        self.assertEqual(1, len(logger.warnings))
        self.assertIn("数据库预热失败", logger.warnings[0])

    def test_startup_hook_warms_the_store_off_the_event_loop_before_ready(self) -> None:
        source = (Path(__file__).parents[1] / "nonebot_plugin_xiuxian_2/plugin.py").read_text(encoding="utf-8")
        self.assertIn("from .infrastructure.database.game_storage import warm_database", source)
        self.assertIn("await asyncio.to_thread(warm_store)", source)
        self.assertIn('os.environ.get("XIUXIAN_STARTUP_DB_WARMUP", "1")', source)
        conftest = (Path(__file__).parent / "conftest.py").read_text(encoding="utf-8")
        self.assertIn('os.environ.setdefault("XIUXIAN_STARTUP_DB_WARMUP", "false")', conftest)


if __name__ == "__main__":
    unittest.main()
