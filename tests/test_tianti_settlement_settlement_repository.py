import json
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest

from nonebot_plugin_xiuxian_2.features.tianti_settlement.repository import TiantiSettlementSqlRepository
from nonebot_plugin_xiuxian_2.features.tianti_training import repository as training_repository
from nonebot_plugin_xiuxian_2.features.tianti_training.presentation import bath_remaining_text, bath_status
from tests import mysql_client


class Profile:
    def default_data(self):
        return {"tianti_level": "one", "tianti_hp": 10, "last_settle_time": None, "medicine_last_time": None, "medicine_end_time": None, "medicine_effect": 0.0, "medicine_name": "", "opened_qiaoxue": [], "opened_qiaoxue_detail": [], "qiaoxue_stage_opened": {}}

    def levels(self):
        return {"one": {"rank": 1, "hp_gain_per_min": 2, "need_hp": 0}}

    def clean(self, row):
        data = self.default_data()
        data.update({key: value for key, value in row.items() if value is not None})
        return data

    def cap(self, data):
        return 1000


class SettlementRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.database = Path(self.tmp.name) / "player.db"
        with mysql_client.connect(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO tianti_info (user_id, tianti_level, tianti_hp, last_settle_time, opened_qiaoxue, opened_qiaoxue_detail, qiaoxue_stage_opened) VALUES ('u', 'one', '10', '2026-09-14 09:00:00', '[]', '[]', '{}')")
            conn.execute("SELECT 1")
        self.repo = TiantiSettlementSqlRepository(self.database, profile_reader=Profile())

    def tearDown(self):
        self.tmp.cleanup()


@pytest.fixture
def shanghai_timezone(monkeypatch):
    if not hasattr(time, "tzset"):
        pytest.skip("process timezone switching is unavailable")
    try:
        with monkeypatch.context() as context:
            context.setenv("TZ", "Asia/Shanghai")
            time.tzset()
            yield
    finally:
        time.tzset()


@pytest.mark.parametrize("settled_at", [
    datetime(2026, 9, 14, 4, 5, tzinfo=timezone.utc),
    datetime(2026, 9, 14, 12, 5),
])
def test_settlement_uses_local_minutes_and_preserves_active_bath(shanghai_timezone, settled_at):
    profile = Profile()
    row = profile.default_data()
    fields = tuple(row)
    row.update(last_settle_time="2026-09-14 12:00:00", medicine_end_time="2026-09-14 12:30:00",
               medicine_effect=1.5, medicine_name="灵药浴")
    receipt = {}
    uow = Mock()
    uow.query_all.side_effect = [
        [{"name": "tianti_info"}, {"name": "tianti_settlement_operations"}],
        [{"name": field} for field in fields],
    ]
    uow.query_one.side_effect = lambda sql, _params: row if "FROM tianti_info" in sql else receipt or None

    def execute(sql, params):
        if sql.startswith('INSERT INTO "player_data"."tianti_info"'):
            row.update(zip(fields, params[1:]))
        else:
            assert sql.startswith("INSERT INTO tianti_settlement_operations")
            receipt.update(zip(("user_id", "sect_level", "result_status", "detail_json"), params[1:]))
        return SimpleNamespace(rowcount=1)

    uow.execute.side_effect = execute
    repo = TiantiSettlementSqlRepository("player.db", profile_reader=profile)
    result = repo.settle_in_uow(uow, "settle-1", "u", settled_at)

    detail = result["detail"]
    assert (result["status"], detail["mins"], detail["real_gain"], detail["new_hp"]) == ("settled", 5, 15, 25)
    assert detail["bath"]["end_time"] == datetime(2026, 9, 14, 12, 30)
    assert row["last_settle_time"] == "2026-09-14 12:05:00"
    assert json.loads(receipt["detail_json"])["mins"] == 5
    assert bath_status(row, settled_at).remaining_minutes == 25
    assert bath_remaining_text(row["medicine_end_time"], settled_at) == "剩余 25 分钟"


@pytest.mark.parametrize(("bath_end", "status"), [
    ("2026-09-14 12:30:00", "bath_active"),
    ("2026-09-14 12:04:00", "applied"),
])
def test_reopening_bath_checks_and_writes_local_time(shanghai_timezone, monkeypatch, bath_end, status):
    profile = Profile()
    row = profile.default_data()
    fields = tuple(row)
    row.update(last_settle_time="2026-09-14 12:00:00", medicine_end_time=bath_end, medicine_effect=1.5)
    context = MagicMock()
    uow = context.__enter__.return_value
    uow.query_all.side_effect = [
        [{"name": "tianti_medicine_bath_operations"}],
        [{"name": field} for field in fields],
        [{"name": "tianti_info"}],
    ]
    stock = {"goods_num": 5, "bind_num": 5}
    receipt = {}

    def query_one(sql, _params):
        if "FROM back" in sql:
            return stock
        if "FROM tianti_medicine_bath_operations" in sql:
            return receipt or None
        return row

    def execute(sql, params):
        if sql.startswith("UPDATE back"):
            stock.update(goods_num=3, bind_num=3)
        elif sql.startswith('INSERT INTO "player_data"."tianti_info"'):
            row.update(zip(fields, params[1:]))
        else:
            assert sql.startswith("INSERT INTO tianti_medicine_bath_operations")
            receipt.update(zip(("user_id", "request_json", "result_json"), params[1:]))
        return SimpleNamespace(rowcount=1)

    uow.query_one.side_effect = query_one
    uow.execute.side_effect = execute
    monkeypatch.setattr(training_repository, "DatabaseUnitOfWork", lambda *args, **kwargs: context)
    repo = training_repository.TiantiMedicineBathSqlRepository("game.db", "player.db", profile_reader=profile)

    result = repo.apply_bath(
        "bath-1", "u", ({"item_id": 1, "name": "herb", "amount": 2},),
        1.5, "午酉血火", datetime(2026, 9, 14, 4, 5, tzinfo=timezone.utc), 360,
    )

    assert result.status == status
    if status == "bath_active":
        uow.execute.assert_not_called()
    else:
        assert result.settlement == {"status": "settle", "mins": 5, "real_gain": 10, "new_hp": 20}
        assert row["last_settle_time"] == row["medicine_last_time"] == "2026-09-14 12:05:00"
        assert result.end_time == row["medicine_end_time"] == "2026-09-14 18:05:00"


if __name__ == "__main__":
    unittest.main()
