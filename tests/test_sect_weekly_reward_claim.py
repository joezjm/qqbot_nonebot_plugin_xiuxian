import tempfile
import unittest
import importlib
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import (
    SectWeeklyRewardClaimResult,
    SectWeeklyRewardClaimService,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_sect_weekly_reward_claim import (
    SectWeeklyRewardClaimResult as CompatibilitySectWeeklyRewardClaimResult,
    SectWeeklyRewardClaimService as CompatibilitySectWeeklyRewardClaimService,
)
from nonebot_plugin_xiuxian_2.features.sect.sect_weekly import SectWeeklyGoalManager
from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.weekly_progress_repository import SectWeeklyProgressSqlRepository
from scripts.check_full_refactor_progress import _slice_status
from tests.test_db_backend import db_backend
from tests import test_guishi_parameter_dispatch as dispatch


def test_transaction_service_reexports_compatibility_implementation():
    assert SectWeeklyRewardClaimResult is CompatibilitySectWeeklyRewardClaimResult
    assert SectWeeklyRewardClaimService is CompatibilitySectWeeklyRewardClaimService


def test_sect_weekly_facade_has_no_legacy_claim_service_dependency():
    weekly = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.sect.presentation.sect_weekly_commands"
    )
    source = Path(
        'nonebot_plugin_xiuxian_2/features/sect/presentation/sect_weekly_commands.py'
    ).read_text(encoding="utf-8")
    assert not hasattr(weekly, "_legacy_sect_weekly_reward_service")
    assert "SectWeeklyRewardClaimService" not in source
    assert "_legacy_sect_weekly_reward_service" not in source


def test_sect_weekly_facade_does_not_construct_a_legacy_sql_manager():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/sect/presentation/sect_weekly_commands.py'
    ).read_text(encoding="utf-8")
    assert "_sect_weekly_application().get_sect_info(sect_id)" in source
    assert "_sql_message" not in source
    assert "XiuxianDateManage" not in source


def test_sect_weekly_claim_uses_feature_application_without_legacy_fallback():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/sect/presentation/sect_weekly_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[
        source.index("@sect_weekly_claim.handle"):
        source.index("@sect_weekly_rank.handle")
    ]
    assert "SectWeeklyRewardClaimService" not in source
    assert "_legacy_sect_weekly_reward_service" not in source
    assert "_sect_weekly_application().claim_weekly(" in handler
    assert "_legacy_sect_weekly_reward_service().claim(" not in handler


def test_sect_weekly_migrations_route_game_and_player_schema_separately():
    from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database

    migrations = build_migrations()
    game = {migration.version for migration in migrations_for_database(migrations, "game_db")}
    player = {migration.version for migration in migrations_for_database(migrations, "player_db")}
    assert "sect.011" in game
    assert "sect.011" not in player
    assert "sect.012" in player
    assert "sect.012" not in game


def test_sect_weekly_goal_manager_does_not_create_schema_during_requests():
    source = Path('nonebot_plugin_xiuxian_2/features/sect/sect_weekly.py').read_text(encoding="utf-8")
    assert "CREATE TABLE" not in source
    assert "ALTER TABLE" not in source
    repository = Path("nonebot_plugin_xiuxian_2/features/sect/weekly_progress_repository.py").read_text(encoding="utf-8")
    assert "schema is not ready; run migrations first" in repository
    assert "CREATE TABLE" not in repository
    assert "ALTER TABLE" not in repository


def test_sect_weekly_progress_profile_read_uses_application():
    source = Path('nonebot_plugin_xiuxian_2/features/sect/sect_weekly.py').read_text(encoding="utf-8")
    assert "_sect_application().get_user_profile(str(user_id))" in source
    assert "self._sql_message().get_user_info_with_id(" not in source


def test_sect_weekly_progress_persistence_is_feature_owned():
    sect = _slice_status()["sect"]
    assert sect["sect_weekly_progress_application_owned"]
    assert sect["sect_weekly_progress_repository_owned"]
    assert sect["sect_weekly_progress_request_path_has_no_ddl"]
    assert sect["sect_weekly_progress_manager_no_legacy_writes"]


class SectWeeklyRewardClaimTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',1,10,20,30)")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO sects VALUES(1,100,200)")
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.executemany("INSERT INTO sect_weekly_goal VALUES(1,'2026-W29',%s,%s,%s,'[]','')", (("g1", 10, 10), ("g2", 20, 20), ("pending", 1, 5)))
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO boss_limit VALUES('u',7)")
        self.service = SectWeeklyRewardClaimService(self.game, self.player)
        self.goals = [
            {"key": "g1", "name": "目标一", "target": 10, "rewards": {"stone": 5, "exp": 6, "sect_contribution": 7, "sect_scale": 8, "sect_materials": 9, "boss_integral": 10, "items": [{"id": 101, "name": "周常令", "type": "道具", "amount": 2}]}},
            {"key": "g2", "name": "目标二", "target": 20, "rewards": {"stone": 11, "sect_contribution": 12, "sect_scale": 13, "sect_materials": 14, "boss_integral": 15, "items": [{"id": 101, "name": "周常令", "type": "道具", "amount": 3}]}},
        ]

    def tearDown(self):
        self.tmp.cleanup()

    def claim(self, operation_id="op", **changes):
        args = dict(operation_id=operation_id, user_id="u", sect_id=1, week_key="2026-W29", goals=self.goals, max_goods_num=100)
        args.update(changes)
        return self.service.claim(**args)


if __name__ == "__main__":
    unittest.main()
