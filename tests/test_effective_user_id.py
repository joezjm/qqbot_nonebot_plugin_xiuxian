"""当前生效玩家 ID 的解析只有一处：身外化身的激活 ID，管理员伪装优先于化身。

状态查询（check_user_type）、档案查询（check_user）都走 effective_user_id，
不会出现"查状态用化身的号、查档案用本号"的分歧。
"""
from __future__ import annotations

import unittest
from unittest import mock

from nonebot_plugin_xiuxian_2.adapters.nonebot import player_checks


class _Avatar:
    def __init__(self, active: str | None):
        self.active = active

    def get_active_user_id(self, user_id: str) -> str:
        return self.active or user_id


class EffectiveUserIdTests(unittest.TestCase):
    def _given(self, *, avatar_active: str | None, impersonated: str | None) -> None:
        self.enterContext(
            mock.patch.object(player_checks, "_player_avatar", return_value=_Avatar(avatar_active))
        )
        self.enterContext(
            mock.patch.object(player_checks, "get_impersonating_target", return_value=impersonated)
        )

    def test_the_avatars_active_id_is_used(self) -> None:
        self._given(avatar_active="20002", impersonated=None)
        self.assertEqual(player_checks.effective_user_id("10001"), "20002")

    def test_without_an_avatar_the_original_id_is_kept(self) -> None:
        self._given(avatar_active=None, impersonated=None)
        self.assertEqual(player_checks.effective_user_id("10001"), "10001")

    def test_impersonation_wins_over_the_avatar(self) -> None:
        self._given(avatar_active="20002", impersonated="30003")
        self.assertEqual(player_checks.effective_user_id("10001"), "30003")

    def test_the_original_callers_keep_their_wording(self) -> None:
        self._given(avatar_active="20002", impersonated="30003")
        with mock.patch.object(player_checks.logger, "warning") as warning:
            player_checks.effective_user_id("10001")
            player_checks.effective_user_id("10001", actor="管理员", impersonated_label="用户", tail=" 执行命令")
        self.assertEqual(
            [call.args[0] for call in warning.call_args_list],
            ["用户 10001 正在伪装 30003", "管理员 10001 正在伪装用户 30003 执行命令"],
        )

if __name__ == "__main__":
    unittest.main()
