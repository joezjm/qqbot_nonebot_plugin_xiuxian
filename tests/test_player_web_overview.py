"""总览分区隔离、日常单项隔离、排名不可用（假数据源），以及隔离库上网页读取零写入（技术方案 16 节）。"""

from __future__ import annotations

import json
import os
import re
import unittest
import uuid
from datetime import datetime
from pathlib import Path
from unittest import mock

from nonebot_plugin_xiuxian_2.features.player_web.rank_reader import PlayerRank
from nonebot_plugin_xiuxian_2.features.player_web.read_models import (
    OVERVIEW_SECTIONS,
    NotFound,
    PlayerWebReadModels,
    RANK_BOARDS,
)
from nonebot_plugin_xiuxian_2.features.player_web.reasons import PLAYER_WEB_DATA_UNAVAILABLE
from tests.test_player_web_read_models import USER_ID, ReadModelCase

ISOLATED = bool(os.environ.get("XIUXIAN_MYSQL_SCHEMA_PREFIX") and os.environ.get("XIUXIAN_MYSQL_USER"))
ERROR_ID = re.compile(r"^[0-9a-f]{12}$")


class OverviewIsolationTests(ReadModelCase):
    def assert_failed_only(self, data: dict, failed: set[str]) -> dict[str, str]:
        error_ids = {}
        for name in OVERVIEW_SECTIONS:
            section = data["sections"][name]
            if name in failed:
                self.assertFalse(section["ok"], name)
                self.assertNotIn("data", section)
                self.assertEqual(section["error"]["code"], PLAYER_WEB_DATA_UNAVAILABLE)
                self.assertRegex(section["error"]["error_id"], ERROR_ID)
                error_ids[name] = section["error"]["error_id"]
            else:
                self.assertTrue(section["ok"], name)
        return error_ids

    def test_each_section_failure_is_isolated(self) -> None:
        for name in OVERVIEW_SECTIONS:
            with self.subTest(section=name):
                self.log.lines.clear()
                with mock.patch.object(PlayerWebReadModels, f"_{name}", side_effect=RuntimeError(USER_ID)):
                    data = self.models.overview(USER_ID)
                error_id = self.assert_failed_only(data, {name})[name]
                joined = "\n".join(self.log.lines)
                self.assertIn(f"定位号={error_id}", joined)
                self.assertNotIn(USER_ID, joined)
                self.assertNotIn(USER_ID, json.dumps(data, ensure_ascii=False))

    def test_source_failures_only_hit_dependent_sections(self) -> None:
        self.sources.fail = {"user_cd"}
        self.assert_failed_only(self.models.overview(USER_ID), {"current"})
        self.sources.fail = {"natal"}
        self.assert_failed_only(self.models.overview(USER_ID), {"gear"})
        self.sources.fail = {"dual_status"}
        self.assert_failed_only(self.models.overview(USER_ID), {"combat", "gear", "relations"})

    def test_shared_detail_failure_is_read_once_with_distinct_error_ids(self) -> None:
        self.sources.fail = {"title_name"}
        data = self.models.overview(USER_ID)
        error_ids = self.assert_failed_only(data, {"identity", "cultivation", "resources", "gear", "relations"})
        self.assertEqual(len(set(error_ids.values())), len(error_ids))
        self.assertEqual(self.sources.calls["title_name"], 1)

    def test_unavailable_rank_only_nulls_the_rank(self) -> None:
        self.rank_reader.rank = PlayerRank(None, None, None)
        data = self.models.overview(USER_ID)
        self.assert_failed_only(data, set())
        resources = data["sections"]["resources"]["data"]
        self.assertEqual((resources["exp_rank"], resources["stone_rank"], resources["rank_as_of"]), (None, None, None))
        self.assertEqual(resources["stamina"], "80")

    def test_unexpected_rank_error_only_fails_resources(self) -> None:
        self.rank_reader.fail = True
        self.assert_failed_only(self.models.overview(USER_ID), {"resources"})


class DailyIsolationTests(ReadModelCase):
    def test_single_item_failure(self) -> None:
        healthy = self.models.daily(USER_ID)
        self.sources.daily.fail = {"work_num"}
        data = self.models.daily(USER_ID)
        by_key = {item["key"]: item for item in data["items"]}
        self.assertEqual((by_key["work"]["kind"], by_key["work"]["text"]), ("off", "暂时无法读取"))
        self.assertNotIn("guide_key", by_key["work"])
        self.assertRegex(by_key["work"]["error_id"], ERROR_ID)
        self.assertEqual([key for key, item in by_key.items() if "error_id" in item], ["work"])
        self.assertEqual(data["todo_count"], healthy["todo_count"] - 1)
        joined = "\n".join(self.log.lines)
        self.assertIn("item=work", joined)
        self.assertIn(f"定位号={by_key['work']['error_id']}", joined)
        self.assertNotIn(USER_ID, joined)

    def test_shared_reader_failure_marks_both_items_with_one_error_id(self) -> None:
        self.sources.daily.fail = {"impart_pk_data"}
        data = self.models.daily(USER_ID)
        by_key = {item["key"]: item for item in data["items"]}
        pk, explore = by_key["impart_pk"], by_key["impart_explore"]
        self.assertEqual((pk["kind"], explore["kind"]), ("off", "off"))
        self.assertRegex(pk["error_id"], ERROR_ID)
        self.assertEqual(pk["error_id"], explore["error_id"])
        self.assertEqual(sorted(key for key, item in by_key.items() if "error_id" in item), ["impart_explore", "impart_pk"])

    def test_multiple_failures_keep_other_items(self) -> None:
        self.sources.daily.fail = {"dual_used", "mix_elixir_info"}
        data = self.models.daily(USER_ID)
        failed = {item["key"] for item in data["items"] if "error_id" in item}
        self.assertEqual(failed, {"dual", "field"})
        self.assertEqual(len(data["items"]), 13)


def _ensure_nonebot() -> None:
    import nonebot

    try:
        nonebot.get_driver()
    except ValueError:
        nonebot.init(command_start={"", "/"}, superusers={"900003"}, log_level="ERROR")


_TEXT_TYPES = ("char", "varchar", "text", "tinytext", "mediumtext", "longtext")
_DATABASES = ("game_db", "player_db", "impart_db")


def _db_snapshot(user_id: str) -> dict:
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
    from nonebot_plugin_xiuxian_2.paths import get_paths

    snapshot = {}
    for attr in _DATABASES:
        with DatabaseUnitOfWork(getattr(get_paths(), attr), read_only=True) as uow:
            tables = [row["t"] for row in uow.query_all(
                "SELECT table_name AS t FROM information_schema.tables "
                "WHERE table_schema=DATABASE() AND table_type='BASE TABLE' ORDER BY table_name"
            )]
            keyed = {row["t"] for row in uow.query_all(
                "SELECT table_name AS t, data_type AS d FROM information_schema.columns "
                "WHERE table_schema=DATABASE() AND column_name='user_id'"
            ) if str(row["d"]).lower() in _TEXT_TYPES}
            for table in tables:
                count = int(uow.query_one(f"SELECT COUNT(*) AS n FROM `{table}`")["n"])
                rows = None
                if table in keyed:
                    rows = sorted(
                        repr(sorted(row.items()))
                        for row in uow.query_all(f"SELECT * FROM `{table}` WHERE user_id=?", (user_id,))
                    )
                snapshot[(attr, table)] = (count, rows)
    return snapshot


def _file_snapshot() -> dict:
    from nonebot_plugin_xiuxian_2.features.illusion.presentation.IllusionData import IllusionData
    from nonebot_plugin_xiuxian_2.paths import get_paths

    snapshot = {}
    for root in (Path(get_paths().data_root), Path(IllusionData.DATA_PATH)):
        if not root.exists():
            snapshot[str(root)] = None
            continue
        for path in sorted(root.rglob("*")):
            if path.is_file():
                stat = path.stat()
                snapshot[str(path)] = (stat.st_size, stat.st_mtime_ns)
    return snapshot


@unittest.skipUnless(ISOLATED, "needs the isolated test schemas (XIUXIAN_MYSQL_SCHEMA_PREFIX)")
class IsolatedZeroWriteTests(unittest.TestCase):
    """隔离库（``test_fix_``）：用唯一 user_id 建号后逐个调用读模型，库表与数据目录前后不变。"""

    def setUp(self) -> None:
        _ensure_nonebot()
        from nonebot_plugin_xiuxian_2.infrastructure.database.game_storage import XiuxianDateManage
        from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings import schema_for
        from nonebot_plugin_xiuxian_2.paths import get_paths

        schema, _ = schema_for(get_paths().game_db)
        self.assertTrue(schema.startswith(os.environ["XIUXIAN_MYSQL_SCHEMA_PREFIX"]))
        suffix = uuid.uuid4().hex[:10]
        self.user_id = f"pwzero-{suffix}"
        self.addCleanup(self._purge)
        created, _ = XiuxianDateManage().create_user(
            self.user_id, "混沌灵根", "混沌灵根", "100", datetime.now(), f"零写入{suffix}"
        )
        self.assertTrue(created)

    def _purge(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
        from nonebot_plugin_xiuxian_2.paths import get_paths

        for (attr, table), (_count, rows) in _db_snapshot(self.user_id).items():
            if rows:
                with DatabaseUnitOfWork(getattr(get_paths(), attr)) as uow:
                    uow.execute(f"DELETE FROM `{table}` WHERE user_id=?", (self.user_id,))

    def test_reads_do_not_write(self) -> None:
        from loguru import logger

        models = PlayerWebReadModels(log=logger)
        db_before = _db_snapshot(self.user_id)
        files_before = _file_snapshot()
        self.assertTrue(db_before[("game_db", "user_xiuxian")][1])

        me = models.me(self.user_id, expires_in=60)
        overview = models.overview(self.user_id)
        daily = models.daily(self.user_id)
        ranks = [models.rank(self.user_id, board) for board in RANK_BOARDS]
        training = models.training(self.user_id)
        breakthrough = models.breakthrough(self.user_id)
        backpack = models.backpack(self.user_id)
        with self.assertRaises(NotFound):
            models.item(self.user_id, 1999)

        self.assertEqual(_db_snapshot(self.user_id), db_before)
        self.assertEqual(_file_snapshot(), files_before)

        for name, section in overview["sections"].items():
            self.assertTrue(section["ok"], name)
        self.assertEqual(len(daily["items"]), 13)
        self.assertFalse([item["key"] for item in daily["items"] if "error_id" in item])
        self.assertEqual(me["daily_todo"], daily["todo_count"])
        self.assertEqual(training["state"], "idle")
        self.assertEqual(backpack["total"], 0)
        payload = json.dumps([me, overview, daily, ranks, training, breakthrough, backpack], ensure_ascii=False)
        self.assertNotIn(self.user_id, payload)

        from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
        from nonebot_plugin_xiuxian_2.paths import get_paths

        with DatabaseUnitOfWork(get_paths().game_db) as uow:
            uow.execute("UPDATE user_xiuxian SET user_stamina=user_stamina+1 WHERE user_id=?", (self.user_id,))
        self.assertNotEqual(_db_snapshot(self.user_id), db_before, "快照没有发现写入，零写入断言无效")


if __name__ == "__main__":
    unittest.main()
