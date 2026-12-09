"""Sect and body training consume valid migrated membership/profile state."""
from tests.parameter_cases_assets import balances, backpack


def sect_module():
    from nonebot_plugin_xiuxian_2.features.sect.presentation import sect_commands as xiuxian_sect
    return xiuxian_sect


def seed_sect(probe, members=True):
    module = sect_module()
    probe.player(stone=10 ** 12, sect_id=None, sect_position=None)
    created = module.sect_application.create_sect("fixture-sect", "900001", "参数测试宗", 0, 0)
    assert created.applied, created
    if members:
        probe.player("900002", sect_id=created.sect_id, sect_position=12)
    return created.sect_id


def sect_rows(probe):
    return probe.rows(probe.context.paths.game_db, "SELECT * FROM sects ORDER BY sect_id")

