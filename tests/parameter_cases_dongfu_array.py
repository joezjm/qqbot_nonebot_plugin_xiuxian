"""Bounded real-command coverage for cave array upgrades."""

from tests.parameter_cases_dongfu_harvest import _database_projection


def _seed(probe, *, level=4, node_type="矿脉", stone=100_000_000, item_count=4, bound_count=4):
    from nonebot_plugin_xiuxian_2.features.dongfu.application import DongfuApplication
    from nonebot_plugin_xiuxian_2.features.dongfu.presentation import dongfu_commands as module

    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    probe.seed(
        player,
        "INSERT INTO dongfu_status(user_id,built,node_type,array_level) "
        "VALUES('900001',1,?,?) ON CONFLICT(user_id) DO UPDATE SET "
        "built=1,node_type=excluded.node_type,array_level=excluded.array_level",
        (node_type, level),
    )
    probe.player(stone=stone)
    if item_count:
        probe.grant_item(module.DONGFU_ITEM_ARRAY_STONE, quantity=item_count)
        probe.seed(
            game,
            "UPDATE back SET bind_num=? WHERE user_id='900001' AND goods_id=?",
            (bound_count, module.DONGFU_ITEM_ARRAY_STONE),
        )
    module.configure_dongfu_application(DongfuApplication(game, player))
    return module


def _business(probe):
    game, player = probe.context.paths.game_db, probe.context.paths.player_db
    return {
        "wallet": probe.rows(game, "SELECT stone FROM user_xiuxian WHERE user_id='900001'"),
        "inventory": probe.rows(game, "SELECT * FROM back WHERE user_id='900001' ORDER BY goods_id"),
        "cave": probe.rows(player, "SELECT * FROM dongfu_status ORDER BY user_id"),
        "receipt": probe.rows(game, "SELECT * FROM dongfu_array_upgrade_operations ORDER BY operation_id"),
    }


async def _command(probe, *, number, actor="900001", command="洞府布阵", event_type="group",
                   expect_abort=False):
    reply = await probe.command(command, command, actor=actor, number=number,
                                event_type=event_type, allow_exception=True)
    errors = "\n".join(probe.calls[-1]["errors"])
    if expect_abort:
        assert "IntegrityError: array upgrade refused" in errors and "Traceback" in errors, probe.calls[-1]
        assert "定位号" in reply and "array upgrade refused" not in reply, reply
    else:
        assert probe.calls[-1]["errors"] == [], probe.calls[-1]
    return reply

