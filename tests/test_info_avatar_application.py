from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.errors import OperationConflictError
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database import request_hash
from nonebot_plugin_xiuxian_2.features.info.avatar_application import PlayerAvatarApplication
from nonebot_plugin_xiuxian_2.features.info.avatar_repository import AvatarStateSqlRepository
from nonebot_plugin_xiuxian_2.features.info.migrations import apply_avatar_identity_player, apply_avatar_initialization_player


class PlayerAvatarApplicationTests(unittest.TestCase):
    @staticmethod
    def _database(path: Path) -> None:
        with DatabaseUnitOfWork(path) as uow:
            apply_avatar_identity_player(uow)
            apply_avatar_initialization_player(uow)
            uow.execute(
                "INSERT INTO avatar(user_id, main_id, avatar_id, active_id, create_time) "
                "VALUES('main', 'main', 'avatar', 'main', '2026-10-02 00:00:00')"
            )


    def test_migration_is_player_db_only(self) -> None:
        from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database

        migrations = build_migrations()
        game = {item.version for item in migrations_for_database(migrations, "game_db")}
        player = {item.version for item in migrations_for_database(migrations, "player_db")}
        self.assertNotIn("info.avatar.001", game)
        self.assertIn("info.avatar.001", player)
        self.assertNotIn("info.avatar.002", game)
        self.assertIn("info.avatar.002", player)


class AvatarIdentityResolutionTests(unittest.TestCase):
    def test_check_user_keeps_impersonation_above_avatar_identity(self) -> None:
        import nonebot

        try:
            nonebot.get_driver()
        except ValueError:
            nonebot.init()
        from nonebot_plugin_xiuxian_2.adapters.nonebot import player_checks as utils
        from nonebot_plugin_xiuxian_2.features.admin.impersonation_state import _impersonating_users

        class AvatarApplication:
            resolved: list[str] = []

            def get_active_user_id(self, user_id: str) -> str:
                self.resolved.append(str(user_id))
                return "avatar-id" if user_id == "real-id" else user_id

        queried: list[str] = []

        def get_profile(user_id: str):
            queried.append(str(user_id))
            return {"user_id": str(user_id), "is_ban": 0}

        class SqlMessage:
            def get_user_cd(self, user_id: str):
                queried.append(str(user_id))
                return {"type": 1}

        with patch.object(utils, "_player_avatar", return_value=AvatarApplication()):
            with patch.object(utils, "get_user_profile", side_effect=get_profile):
                with patch.object(utils, "_sql_message", return_value=SqlMessage()):
                    with patch(
                        "nonebot_plugin_xiuxian_2.adapters.nonebot.blackhouse.is_users_blackhoused",
                        return_value={"impersonated-id": False, "real-id": False},
                    ):
                        _impersonating_users["real-id"] = "impersonated-id"
                        try:
                            is_user, profile, message = utils.check_user("real-id")
                            state_matches, _ = utils.check_user_type("real-id", 1)
                        finally:
                            _impersonating_users.pop("real-id", None)

        self.assertTrue(is_user)
        self.assertEqual(message, "")
        self.assertEqual(queried, ["impersonated-id", "impersonated-id"])
        self.assertEqual(AvatarApplication.resolved, ["real-id", "real-id"])
        self.assertTrue(state_matches)
        self.assertEqual(profile["user_id"], "impersonated-id")

    def test_check_user_routes_to_avatar_when_not_impersonating(self) -> None:
        import nonebot

        try:
            nonebot.get_driver()
        except ValueError:
            nonebot.init()
        from nonebot_plugin_xiuxian_2.adapters.nonebot import player_checks as utils

        class AvatarApplication:
            def get_active_user_id(self, _user_id: str) -> str:
                return "avatar-id"

        with patch.object(utils, "_player_avatar", return_value=AvatarApplication()):
            with patch.object(
                utils,
                "get_user_profile",
                return_value={"user_id": "avatar-id", "is_ban": 0},
            ):
                with patch(
                    "nonebot_plugin_xiuxian_2.adapters.nonebot.blackhouse.is_users_blackhoused",
                    return_value={"avatar-id": False, "real-id": False},
                ):
                    is_user, profile, message = utils.check_user("real-id")

        self.assertTrue(is_user)
        self.assertEqual(message, "")
        self.assertEqual(profile["user_id"], "avatar-id")

    def test_runtime_facades_do_not_write_or_read_active_id_through_legacy_manager(self) -> None:
        root = (Path(__file__).parents[1] )
        avatar_source = (
            ((Path(__file__).parents[1] )) / 'nonebot_plugin_xiuxian_2/features/info/presentation/avatar.py'
        ).read_text(encoding="utf-8")
        utility_source = (
            root / "nonebot_plugin_xiuxian_2/adapters/nonebot/player_checks.py"
        ).read_text(encoding="utf-8")
        base_source = (
            ((Path(__file__).parents[1] )) / 'nonebot_plugin_xiuxian_2/features/base/presentation/base_commands.py'
        ).read_text(encoding="utf-8")

        self.assertIn("_player_avatar_application().toggle_active(", avatar_source)
        self.assertIn("_player_avatar_application().restore_active(", avatar_source)
        self.assertNotIn(
            '_player_data_manager().update_or_write_data(main_id, "avatar", "active_id"',
            avatar_source,
        )
        self.assertIn("_player_avatar().get_active_user_id(", utility_source)
        self.assertIn("user_id = get_active_user_id(real_user_id)", base_source)


if __name__ == "__main__":
    unittest.main()
