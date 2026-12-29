"""玩家网页端“今日日常”的只读读法（技术方案 7.3）。

与 QQ ``日常``（``buff_commands._DailyCommandReaders``）逐项对应，只是换成不写入的版本：
不建表 / 不插行 / 不写 JSON / 不重置幻境 / 不初始化副本 / 不占游戏主连接锁。
各依赖在调用时才导入：本模块被导入时不加载 QQ 指令模块。
"""

from __future__ import annotations

from typing import Any

from ...infrastructure.clock import SystemClock

_CLOCK = SystemClock()


class PlayerWebDailyReaders:
    @property
    def dual_base_limit(self):
        from ..buff.presentation.partner import two_exp_limit

        return two_exp_limit

    @property
    def work_limit(self):
        from ..work.presentation.work_commands import count

        return count

    @property
    def battle_limit(self):
        from ..boss.boss_limit import DAILY_BATTLE_COUNT

        return DAILY_BATTLE_COUNT

    def now(self):
        return _CLOCK.now()

    def dual_used(self, user_id):
        from ..buff.presentation.two_exp_cd import two_exp_cd

        return two_exp_cd.peek_user(user_id)

    def impart_info(self, user_id):
        from ...paths import get_paths
        from ..impart.application import ImpartApplication

        paths = get_paths()
        row = ImpartApplication(
            paths.game_db, impart_database=paths.impart_db, player_database=paths.player_db
        ).state(str(user_id), ensure=False)
        if row is not None and row.get("impart_two_exp") in (None, ""):
            row = {**row, "impart_two_exp": 0}
        return row

    def main_buff(self, user_id):
        from ...infrastructure.database.game_storage import UserBuffDate

        return UserBuffDate(user_id, initialize_missing=False).get_user_main_buff_data()

    def mix_elixir_info(self, user_id):
        from ...infrastructure.database.game_storage import peek_player_info

        return peek_player_info(user_id, "mix_elixir_info")

    def sect_config(self):
        from ..sect.sectconfig import get_config

        return get_config()

    def active_sect_task(self, user_id):
        from ..sect.sect_member_utils import get_user_sect_task

        return get_user_sect_task(user_id)

    def work_num(self, user_id):
        return _manager().get_work_num(user_id)

    def impart_pk_data(self, user_id):
        from ..impart_pk.presentation.impart_pk import impart_pk

        return impart_pk.peek_user_data(user_id)

    def sect_info(self, sect_id):
        return _manager().get_sect_info(sect_id)

    def battle_count(self, user_id):
        from ..boss.boss_limit import boss_limit

        return boss_limit.peek_battle_count(user_id)

    def current_rift(self):
        from ..rift.presentation.rift_commands import GLOBAL_RIFT_KEY, group_rift

        return group_rift.get(GLOBAL_RIFT_KEY)

    def user_cd(self, user_id):
        return _manager().peek_user_cd(user_id)

    def rift_info(self, user_id):
        from ..rift.jsondata import read_rift_data

        return read_rift_data(user_id)

    def training_info(self, user_id):
        from ..training.training_limit import training_limit

        return training_limit.peek_user_training_info(user_id)

    def illusion_info(self, user_id):
        from ..illusion.presentation.IllusionData import IllusionData

        return IllusionData.peek_user_illusion_info(user_id)

    def dungeon_status(self, user_id):
        from ..dungeon.presentation.dungeon_commands import dungeon_application, dungeon_business_date

        return dungeon_application.peek_player_status(str(user_id), dungeon_business_date())


def _manager() -> Any:
    from ...infrastructure.database.game_storage import XiuxianDateManage

    return XiuxianDateManage()


PLAYER_WEB_DAILY_READERS = PlayerWebDailyReaders()

__all__ = ["PLAYER_WEB_DAILY_READERS", "PlayerWebDailyReaders"]
