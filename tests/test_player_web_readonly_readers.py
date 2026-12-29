"""M0-3 只读读法：幻境 / 副本 peek 与 QQ 写入读法在“已有记录 / 无记录 / 跨天”下 text 相同且不写入；
以及玩家端排名读取（技术方案 7.3、7.4）。"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from importlib import import_module
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

import nonebot
import pytest

try:
    nonebot.get_driver()
except ValueError:
    nonebot.init()

from tests import mysql_client
from nonebot_plugin_xiuxian_2.features.buff import daily_status
from nonebot_plugin_xiuxian_2.features.dungeon.application import DungeonApplication
from nonebot_plugin_xiuxian_2.features.dungeon.migrations import apply_dungeon_explore_player_schema
from nonebot_plugin_xiuxian_2.features.dungeon.presentation.dungeon_manager import DungeonManager, DungeonTemplate
from nonebot_plugin_xiuxian_2.features.player_web.rank_reader import PlayerRankReader, UNAVAILABLE_RANK
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

illusion_module = import_module("nonebot_plugin_xiuxian_2.features.illusion.presentation.IllusionData")
IllusionData = illusion_module.IllusionData


def _illusion_text(info):
    return daily_status._illusion({}, SimpleNamespace(illusion_info=lambda _uid: info), "u1")


def _dungeon_text(reader):
    return daily_status._dungeon({}, SimpleNamespace(dungeon_status=reader), "u1")


# ---------------------------------------------------------------- 幻境

def _fixed_datetime(now):
    class Fixed(datetime):
        @classmethod
        def now(cls, tz=None):
            return now

    return Fixed


def _snapshot(directory):
    return {path.name: path.read_bytes() for path in sorted(directory.iterdir())}


ILLUSION_CASES = {
    "no_record": None,
    "joined_today": {"last_participate": "2026-12-29 09:00:00", "today_choice": 1, "question_index": 2},
    "cross_day": {"last_participate": "2026-12-28 09:00:00", "today_choice": 0, "question_index": 1},
    "before_reset_hour": {"last_participate": "2026-12-29 07:30:00", "today_choice": 2, "question_index": 0},
    "invalid_json": "{not json",
}


@pytest.mark.parametrize("name", sorted(ILLUSION_CASES))
def test_illusion_peek_matches_writer_and_never_writes(tmp_path, name):
    seed = ILLUSION_CASES[name]
    file_path = tmp_path / "u1.json"
    if isinstance(seed, dict):
        file_path.write_text(json.dumps(seed), encoding="utf-8")
    elif isinstance(seed, str):
        file_path.write_text(seed, encoding="utf-8")
    now = datetime(2026, 12, 29, 10, 20) if name != "before_reset_hour" else datetime(2026, 12, 29, 7, 50)
    with patch.object(IllusionData, "DATA_PATH", tmp_path), \
            patch.object(illusion_module, "datetime", _fixed_datetime(now)):
        before = _snapshot(tmp_path)
        peeked = IllusionData.peek_user_illusion_info("u1")
        assert _snapshot(tmp_path) == before
        written = IllusionData.get_or_create_user_illusion_info("u1")
    assert _illusion_text(peeked) == _illusion_text(written)
    assert peeked["today_choice"] == written["today_choice"]
    assert peeked["last_participate"] == written["last_participate"]


def test_illusion_texts_cover_both_outcomes(tmp_path):
    expected = {"no_record": "❗ 可参与", "joined_today": "✅ 已参与", "cross_day": "❗ 可参与",
                "before_reset_hour": "✅ 已参与", "invalid_json": "❗ 可参与"}
    for name, seed in ILLUSION_CASES.items():
        directory = tmp_path / name
        directory.mkdir()
        if seed is not None:
            (directory / "u1.json").write_text(seed if isinstance(seed, str) else json.dumps(seed), encoding="utf-8")
        now = datetime(2026, 12, 29, 10, 20) if name != "before_reset_hour" else datetime(2026, 12, 29, 7, 50)
        with patch.object(IllusionData, "DATA_PATH", directory), \
                patch.object(illusion_module, "datetime", _fixed_datetime(now)):
            assert _illusion_text(IllusionData.peek_user_illusion_info("u1")) == expected[name], name


# ---------------------------------------------------------------- 副本

class Clock:
    def __init__(self, value):
        self.value = value

    def now(self):
        return self.value


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "player.db"
    with DatabaseUnitOfWork(path) as uow:
        apply_dungeon_explore_player_schema(uow)
    return path


def _manager(database, clock):
    instance = object.__new__(DungeonManager)
    instance._lock = RLock()
    instance.clock = clock
    instance.business_timezone = ZoneInfo("Asia/Shanghai")
    instance.ids = SimpleNamespace(new_id=lambda: "generated")
    template = DungeonTemplate({"id": "d1", "name": "Trial", "total_layers": 3})
    instance.random = SimpleNamespace(choice=Mock(return_value=template))
    instance.dungeon_templates = [template]
    instance.current_dungeon = None
    instance.dungeon_application = DungeonApplication(database.parent / "missing-game.db", database, clock=clock)
    return instance


def _db_state(database):
    with mysql_client.connect(database) as conn:
        return (
            [tuple(row) for row in conn.execute("SELECT * FROM dungeon_global_state ORDER BY user_id").fetchall()],
            [tuple(row) for row in conn.execute("SELECT * FROM player_dungeon_status ORDER BY user_id").fetchall()],
            [tuple(row) for row in conn.execute("SELECT operation_id FROM dungeon_reset_operations ORDER BY operation_id").fetchall()],
        )


def _set_progress(database, status, layer):
    with mysql_client.connect(database) as conn:
        conn.execute("UPDATE player_dungeon_status SET dungeon_status=?, current_layer=? WHERE user_id='u1'", (status, layer))
        conn.commit()


DAY1 = datetime(2026, 12, 29, 2, 0, tzinfo=timezone.utc)   # 上海 10:00
DAY2 = datetime(2026, 12, 29, 17, 0, tzinfo=timezone.utc)  # 上海次日 01:00


def _compare(database, clock):
    manager = _manager(database, clock)
    application = manager.dungeon_application
    before = _db_state(database)
    peek_text = _dungeon_text(lambda uid: application.peek_player_status(uid, manager._get_current_date()))
    assert _db_state(database) == before
    qq_text = _dungeon_text(manager.get_player_status)
    return peek_text, qq_text


def test_dungeon_peek_without_any_record(database):
    peek_text, qq_text = _compare(database, Clock(DAY1))
    assert peek_text == qq_text == "❗ 可挑战"


@pytest.mark.parametrize(("status", "layer", "expected"), [
    ("exploring", 2, "🔄 进行中(2/3)"),
    ("completed", 3, "✅ 已完成(3/3)"),
    ("not_started", 0, "❗ 可挑战"),
])
def test_dungeon_peek_with_today_record(database, status, layer, expected):
    clock = Clock(DAY1)
    _manager(database, clock).get_player_status("u1")
    _set_progress(database, status, layer)
    peek_text, qq_text = _compare(database, clock)
    assert peek_text == qq_text == expected


def test_dungeon_peek_with_new_player_on_existing_day(database):
    clock = Clock(DAY1)
    _manager(database, clock).get_player_status("other")
    peek_text, qq_text = _compare(database, clock)
    assert peek_text == qq_text == "❗ 可挑战"


def test_dungeon_peek_across_days(database):
    _manager(database, Clock(DAY1)).get_player_status("u1")
    _set_progress(database, "completed", 3)
    peek_text, qq_text = _compare(database, Clock(DAY2))
    assert peek_text == qq_text == "❗ 可挑战"


def test_dungeon_peek_schema_missing_reports_unavailable(tmp_path):
    application = DungeonApplication(tmp_path / "game.db", tmp_path / "absent.db")
    assert _dungeon_text(lambda uid: application.peek_player_status(uid, "2026-12-29")) == "⬜ 未开启"


# ---------------------------------------------------------------- 排名

class FakeClock:
    def __init__(self, value=1_000.0):
        self.value = value

    def __call__(self):
        return self.value


def test_rank_reader_caches_for_sixty_seconds_and_reports_as_of():
    manager = Mock()
    manager.get_exp_and_stone_ranks.return_value = (3, 9)
    clock = FakeClock()
    reader = PlayerRankReader(lambda: manager, clock=clock)
    first = reader.read("u1")
    assert (first.exp_rank, first.stone_rank, first.as_of, first.available) == (3, 9, 1000, True)
    clock.value += 59
    assert reader.read("u1") is first
    assert manager.get_exp_and_stone_ranks.call_count == 1
    clock.value += 1
    manager.get_exp_and_stone_ranks.return_value = (2, 8)
    second = reader.read("u1")
    assert (second.exp_rank, second.stone_rank, second.as_of) == (2, 8, 1060)
    manager.get_exp_and_stone_ranks.assert_called_with("u1")


def test_rank_reader_lru_capacity():
    manager = Mock()
    manager.get_exp_and_stone_ranks.side_effect = lambda uid: (int(uid[1:]), 1)
    reader = PlayerRankReader(lambda: manager, clock=FakeClock(), capacity=2)
    reader.read("u1"), reader.read("u2"), reader.read("u1"), reader.read("u3")
    assert manager.get_exp_and_stone_ranks.call_count == 3
    reader.read("u1")
    assert manager.get_exp_and_stone_ranks.call_count == 3
    reader.read("u2")
    assert manager.get_exp_and_stone_ranks.call_count == 4


def test_rank_reader_busy_failure_and_missing_are_unavailable_and_not_cached(caplog):
    manager = Mock()
    reader = PlayerRankReader(lambda: manager, clock=FakeClock(), wait_seconds=0.01)
    assert reader._slot.acquire(blocking=False)
    try:
        assert reader.read("u1") is UNAVAILABLE_RANK
    finally:
        reader._slot.release()
    manager.get_exp_and_stone_ranks.assert_not_called()
    manager.get_exp_and_stone_ranks.side_effect = RuntimeError("scan failed")
    assert reader.read("u1") is UNAVAILABLE_RANK
    manager.get_exp_and_stone_ranks.side_effect = None
    manager.get_exp_and_stone_ranks.return_value = None
    assert reader.read("u1") is UNAVAILABLE_RANK
    manager.get_exp_and_stone_ranks.return_value = (5, 6)
    assert reader.read("u1").exp_rank == 5
    assert "u1" not in caplog.text
    assert not UNAVAILABLE_RANK.available


def test_rank_reader_serializes_scans():
    active = []
    peak = []
    gate = threading.Event()

    def scan(uid):
        active.append(uid)
        peak.append(len(active))
        gate.wait(0.05)
        active.remove(uid)
        return (1, 1)

    manager = SimpleNamespace(get_exp_and_stone_ranks=scan)
    reader = PlayerRankReader(lambda: manager, clock=FakeClock(), wait_seconds=1.0)
    threads = [threading.Thread(target=reader.read, args=(f"u{i}",)) for i in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert max(peak) == 1


# ---------------------------------------------------------------- 修炼待结算

training_module = import_module("nonebot_plugin_xiuxian_2.features.buff.training_complete_repository")


@pytest.fixture
def training_db(tmp_path):
    from nonebot_plugin_xiuxian_2.features.buff.migrations import apply_normal_training_game

    game = tmp_path / "xiuxian.db"
    with DatabaseUnitOfWork(game) as uow:
        apply_normal_training_game(uow)
    return game


def _training_state(game):
    with mysql_client.connect(game) as conn:
        return (
            [tuple(row) for row in conn.execute("SELECT * FROM normal_training_operations ORDER BY operation_id").fetchall()],
            [tuple(row) for row in conn.execute("SELECT user_id, exp FROM user_xiuxian ORDER BY user_id").fetchall()],
        )


def test_training_peek_pending_matches_pending_and_never_writes(training_db, tmp_path):
    repository = training_module.NormalTrainingCompleteSqlRepository(training_db, tmp_path / "player.db")
    assert repository.peek_pending("u1") is None
    with mysql_client.connect(training_db) as conn:
        conn.execute("INSERT INTO user_xiuxian(user_id, exp) VALUES (?, ?)", ("u1", 950))
        conn.execute(
            "INSERT INTO normal_training_operations(operation_id,user_id,payload,kind,create_time,scheduled_time,status) "
            "VALUES (?,?,?,?,?,?,?)",
            ("op1", "u1", json.dumps([0, 0, 120, 0, 120, 1000]), "cultivation",
             "2026-12-29 10:00:00.000000", "2026-12-29 10:01:00.000000", "pending"),
        )
        conn.commit()
    before = _training_state(training_db)
    peeked = repository.peek_pending("u1")
    assert _training_state(training_db) == before
    assert peeked == repository.pending("u1")
    assert (peeked["exp_gain"], peeked["scheduled_time"]) == (50, "2026-12-29 10:01:00.000000")
    assert repository.peek_pending("other") is None


def test_training_peek_pending_uses_a_read_only_unit_and_tolerates_missing_schema(tmp_path):
    repository = training_module.NormalTrainingCompleteSqlRepository(tmp_path / "game.db", tmp_path / "player.db")
    with patch.object(training_module.db_backend, "database_exists", return_value=False):
        assert repository.peek_pending("u1") is None
    with patch.object(training_module.db_backend, "database_exists", return_value=True), \
            patch.object(training_module.db_backend, "table_exists", return_value=False):
        assert repository.peek_pending("u1") is None
    opened = []

    class RecordingUnit:
        def __init__(self, path, **kwargs):
            opened.append(kwargs)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def query_one(self, sql, params=()):
            return None

    with patch.object(training_module.db_backend, "database_exists", return_value=True), \
            patch.object(training_module.db_backend, "table_exists", return_value=True), \
            patch.object(training_module, "DatabaseUnitOfWork", RecordingUnit):
        assert repository.peek_pending("u1") is None
    assert opened == [{"read_only": True}]
