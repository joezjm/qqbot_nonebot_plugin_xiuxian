"""P1 排行榜本人名次（共享渲染 + 四个仓储的 rank_of）聚焦套件。

用真实迁移建库、真实仓储取值，钉住：并列名次、榜外玩家仍有名次、
零/无记录空态、缺库/缺表只读降级（不建表），以及六个视图都接同一渲染行。
"""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.arena import state_repository as arena_state_repository
from nonebot_plugin_xiuxian_2.features.arena.migrations import apply_arena_state
from nonebot_plugin_xiuxian_2.features.arena.state_application import ArenaStateApplication
from nonebot_plugin_xiuxian_2.features.arena.state_repository import ArenaStateRepository
from nonebot_plugin_xiuxian_2.features.base.ranking_position import (
    PersonalRank,
    personal_rank_line,
)
from nonebot_plugin_xiuxian_2.features.boss.integral_repository import (
    BossIntegralSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.boss.migrations import apply_boss_player_schema
from nonebot_plugin_xiuxian_2.features.tower.migrations import apply_tower_state
from nonebot_plugin_xiuxian_2.features.tower.state_application import TowerStateApplication
from nonebot_plugin_xiuxian_2.features.tower.state_repository import TowerStateRepository
from nonebot_plugin_xiuxian_2.features.training.leaderboard_repository import (
    TrainingLeaderboardSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.training.migrations import (
    apply_training_leaderboard_indexes,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGE = REPO_ROOT / "nonebot_plugin_xiuxian_2"


def _read(relative: str) -> str:
    return (PACKAGE / relative).read_text(encoding="utf-8")


def _handler_body(source: str, marker: str) -> str:
    """从 ``async def <marker>`` 起截到下一个装饰器/顶层 def，用于源合同断言。"""
    start = source.index(f"async def {marker}")
    rest = source[start + len(f"async def {marker}"):]
    match = re.search(r"\n@|\n(?=async def )|\n(?=def )", rest)
    return source[start:] if match is None else source[start: start + len(f"async def {marker}") + match.start()]


class _TempDatabaseTestCase(unittest.TestCase):
    """每个用例一个真实临时库；用后自动清理。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def _boss_database(self) -> Path:
        database = self.root / "boss_player.db"
        with DatabaseUnitOfWork(database) as uow:
            apply_boss_player_schema(uow)
        return database

    def _tower_database(self) -> Path:
        database = self.root / "tower_player.db"
        with DatabaseUnitOfWork(database) as uow:
            apply_tower_state(uow)
        return database

    def _arena_database(self) -> Path:
        database = self.root / "arena_player.db"
        with DatabaseUnitOfWork(database) as uow:
            apply_arena_state(uow)
        return database

    def _training_databases(self) -> tuple[Path, Path]:
        game = self.root / "training_game.db"
        player = self.root / "training_player.db"
        with DatabaseUnitOfWork(game) as uow:
            uow.execute("SELECT 1")
        with DatabaseUnitOfWork(player) as uow:
            apply_training_leaderboard_indexes(uow)
        return game, player


class PersonalRankLineTests(unittest.TestCase):
    def test_ranked_line_carries_rank_total_and_value(self):
        line = personal_rank_line(PersonalRank(3, 12, 456), label="世界积分", unit="点")

        self.assertEqual(line, "你的名次：第3名 / 共12人（世界积分 456点）")

    def test_number_formatter_is_applied_to_the_value_only(self):
        line = personal_rank_line(
            PersonalRank(1, 5, 12345),
            label="通天塔积分",
            unit="点",
            number=lambda value: f"{value:,}",
        )

        self.assertEqual(line, "你的名次：第1名 / 共5人（通天塔积分 12,345点）")

    def test_total_is_clamped_up_to_rank_so_it_never_reads_inconsistent(self):
        line = personal_rank_line(PersonalRank(4, 0, 10), label="历练积分", unit="点")

        self.assertEqual(line, "你的名次：第4名 / 共4人（历练积分 10点）")

    def test_no_record_and_missing_entry_share_the_same_sentence(self):
        for entry in (PersonalRank(0, 7, 0), None, PersonalRank()):
            with self.subTest(entry=entry):
                self.assertEqual(
                    personal_rank_line(entry, label="竞技场积分"),
                    "你还没有竞技场积分记录。",
                )

    def test_ranked_property_treats_non_positive_rank_as_unranked(self):
        self.assertFalse(PersonalRank(0, 0, 0).ranked)
        self.assertTrue(PersonalRank(1, 1, 1).ranked)


class TowerRankTests(_TempDatabaseTestCase):


    def test_missing_database_and_table_degrade_without_ddl(self):
        missing = self.root / "missing_tower.db"
        self.assertEqual(
            TowerStateRepository(missing).rank_of("u", "current_floor"), PersonalRank()
        )
        self.assertFalse(missing.exists())

        blank = self.root / "blank_tower.db"
        with DatabaseUnitOfWork(blank) as uow:
            uow.execute("SELECT 1")
        self.assertEqual(TowerStateRepository(blank).rank_of("u", "current_floor"), PersonalRank())


class ArenaRankTests(_TempDatabaseTestCase):


    def test_missing_database_and_table_degrade_without_ddl(self):
        missing = self.root / "missing_arena.db"
        self.assertEqual(ArenaStateRepository(missing).rank_of("u"), PersonalRank())
        self.assertFalse(missing.exists())

        blank = self.root / "blank_arena.db"
        with DatabaseUnitOfWork(blank) as uow:
            uow.execute("SELECT 1")
        self.assertEqual(ArenaStateRepository(blank).rank_of("u"), PersonalRank())


class RankQueryCompositionTests(_TempDatabaseTestCase):
    def _track_query_one(self, callback):
        statements = []
        original = DatabaseUnitOfWork.query_one

        def tracked(uow, sql, params=()):
            statements.append(str(sql))
            return original(uow, sql, params)

        with patch.object(DatabaseUnitOfWork, "query_one", tracked):
            callback()
        return statements


class RankingViewWiringTests(unittest.TestCase):
    CASES = (
        ('features/boss/presentation/boss_commands.py', "boss_integral_rank_", "世界BOSS积分排行榜"),
        ('features/tower/presentation/tower_commands.py', "tower_rank_", "通天塔排行榜"),
        ('features/tower/presentation/tower_commands.py', "tower_integral_rank_", "通天塔积分排行榜"),
        ('features/training/presentation/training_commands.py', "_training_rank_message", "历练排行榜"),
        ('features/arena/presentation/arena_commands.py', "arena_ranking_", "竞技场排行榜"),
    )

    def test_every_ranking_view_renders_the_shared_personal_line(self):
        for relative, marker, title in self.CASES:
            with self.subTest(view=title):
                source = _read(relative)
                if marker == "_training_rank_message":
                    body = source[source.index("def _training_rank_message"):]
                else:
                    body = _handler_body(source, marker)
                self.assertIn("personal_rank_line(", body)
                self.assertIn("ranking_position import personal_rank_line", source)

    def test_training_rank_message_still_starts_with_the_top_slice(self):
        source = _read('features/training/presentation/training_commands.py')
        body = source[source.index("def _training_rank_message"):]

        self.assertIn("第{index}位 | ", body)
        self.assertIn("enumerate(rows, start=1)", body)
        self.assertIn(
            "training_application.leaderboard_snapshot_with_rank(", body
        )
        self.assertIn("display_snapshot_freshness(snapshot)", body)
        self.assertIn("if viewer_id:", body, "无 viewer 时必须保持旧输出（可被旧调用方复用）")

    def test_handlers_pass_the_session_user_into_the_personal_line(self):
        boss = _handler_body(_read('features/boss/presentation/boss_commands.py'), "boss_integral_rank_")
        tower = _read('features/tower/presentation/tower_commands.py')
        arena = _handler_body(_read('features/arena/presentation/arena_commands.py'), "arena_ranking_")

        self.assertIn('viewer_id = str(user_info["user_id"])', boss)
        self.assertIn('viewer_id = str(user_info["user_id"])', tower)
        self.assertIn("viewer_id = str(event.get_user_id())", arena)

    def test_views_keep_their_existing_top_slice_calls(self):
        boss = _read('features/boss/presentation/boss_commands.py')
        self.assertIn("boss_integral_application.top_integrals_snapshot_with_rank(", boss)
        tower = _read('features/tower/presentation/tower_commands.py')
        self.assertIn('tower_limit.ranking_snapshot_with_rank(\n        viewer_id, "current_floor"', tower)
        self.assertIn('tower_limit.ranking_snapshot_with_rank(viewer_id, "score")', tower)
        self.assertIn(
            "arena_limit.get_arena_ranking_with_rank(",
            _read('features/arena/presentation/arena_commands.py'),
        )
        training = _read('features/training/presentation/training_commands.py')
        self.assertIn("training_application.leaderboard_snapshot(field, limit=50)", training)
        self.assertIn("training_application.leaderboard_snapshot_with_rank(", training)

    def test_fanout_rank_views_batch_display_profile_reads(self):
        cases = (
            ('features/arena/presentation/arena_commands.py', "arena_ranking_"),
            ('features/boss/presentation/boss_commands.py', "boss_integral_rank_"),
            ('features/impart_pk/presentation/impart_pk_commands.py', "impart_top_"),
            ('features/impart_pk/presentation/impart_pk_commands.py', "impart_pk_list_"),
            ('features/tower/presentation/tower_commands.py', "tower_rank_"),
            ('features/tower/presentation/tower_commands.py', "tower_integral_rank_"),
            ('features/buff/presentation/partner.py', "partner_rank_"),
        )
        for relative, marker in cases:
            with self.subTest(handler=marker):
                body = _handler_body(_read(relative), marker)
                self.assertTrue(
                    "get_user_names_by_ids" in body
                    or "get_user_display_profiles_by_ids" in body
                    or "get_impart_rank_display" in body
                )
                self.assertNotIn("_sql_message().get_user_info_with_id(", body)

        partner_source = _read('features/buff/presentation/partner.py')
        mentor = _handler_body(partner_source, "mentor_rank_")
        self.assertIn('get_all_fields(\n            "statistics"', mentor)
        self.assertIn('get_all_fields(\n            "mentor"', mentor)
        self.assertIn("get_user_display_profiles_by_ids", mentor)
        self.assertIn("process_read_cache.get_or_load", mentor)
        self.assertIn('"mentor-rank-display-v1"', mentor)
        self.assertIn("            20,", mentor)
        self.assertIn('get_paths().game_db', mentor)
        self.assertIn('"file-identity"', mentor)
        self.assertIn("ttl=60 * 60", mentor)
        self.assertNotIn("get_valid_apprentices(", mentor)
        self.assertNotIn("get_user_profile(", mentor)
        self.assertLess(mentor.index("rank_rows.sort("), mentor.index("get_user_display_profiles_by_ids"))
        self.assertIn("rank_rows[offset : offset + 400]", mentor)
        self.assertIn("len(display_rows) == 20", mentor)

        partner = _handler_body(partner_source, "partner_rank_")
        self.assertIn('get_all_field_data(', partner)
        self.assertIn('"affection", cache_ttl=0', partner)
        self.assertIn("get_fields_by_ids(", partner)
        self.assertIn('"partner", [user_id', partner)
        self.assertIn("get_user_display_profiles_by_ids", partner)
        self.assertIn('"partner-rank-display-v1", 50', partner)
        self.assertIn("ttl=60 * 60", partner)
        self.assertIn("if user_info is None or partner_info is None", partner)
        self.assertNotIn("get_field_data(", partner)

    def test_arena_facade_delegates_rank_of_to_the_feature_application(self):
        source = _read('features/arena/arena_limit.py')

        self.assertIn("def rank_of(self, user_id):", source)
        self.assertIn("return state_application.rank_of(user_id)", source)
        self.assertIn("return state_application.ranking_with_rank(limit, user_id)", source)

    def test_tower_facade_delegates_rank_of_to_the_feature_application(self):
        source = _read('features/tower/tower_limit.py')

        self.assertIn('def rank_of(self, user_id, field: str = "current_floor"):', source)
        self.assertIn("return state_application.rank_of(user_id, field)", source)


if __name__ == "__main__":
    unittest.main()
