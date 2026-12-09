from __future__ import annotations

import asyncio
from tests import mysql_client
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import nonebot
from nonebot.exception import FinishedException

nonebot.init()

from nonebot_plugin_xiuxian_2.features.arena.application import ArenaApplication
from nonebot_plugin_xiuxian_2.features.arena.migrations import apply_arena_challenge_purchase, apply_arena_state
from nonebot_plugin_xiuxian_2.features.arena.repository import ArenaChallengePurchaseSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from tests.test_db_backend import db_backend


class ArenaChallengePurchaseIngressTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        self.today = date.today().isoformat()
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES('u',5000000)")
            apply_arena_challenge_purchase(uow)
            OperationLedger().ensure_schema(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            apply_arena_state(uow)
            uow.execute(
                "INSERT INTO arena(user_id,daily_challenge_buys,daily_extra_challenges,last_buy_date) "
                "VALUES('u',1,1,?)", (self.today,)
            )

    def tearDown(self):
        self.temp.cleanup()


    def test_reason_reply_keeps_onebot_qq_markdown_and_send_failure_contracts(self):
        from nonebot_plugin_xiuxian_2.adapters.nonebot import message_helpers as utils

        async def run_contracts():
            for onebot, markdown, send_fails in ((True, True, False), (False, False, False), (False, True, False), (False, True, True)):
                bot = SimpleNamespace(adapter=SimpleNamespace(get_name=lambda: "OneBot V11" if onebot else "QQ"))
                config = SimpleNamespace(markdown_status=markdown, markdown_id="", markdown_id2="", markdown_button_status=False, at_sender=False, message_optimization=False, img=False)
                plain = AsyncMock()
                markdown_send = AsyncMock(side_effect=RuntimeError("isolated purchase delivery failure") if send_fails else None)
                with (
                    patch.object(utils, "XiuConfig", return_value=config),
                    patch.object(utils, "get_chat_scene", return_value="group"),
                    patch.object(utils, "is_group_event", return_value=True),
                    patch.object(utils, "get_real_id_async", new=AsyncMock(return_value="")),
                    patch.object(utils, "_send_event_message", plain),
                    patch.object(utils, "_send_markdown_or_keyboard", markdown_send),
                ):
                    await utils.handle_send(bot, SimpleNamespace(get_user_id=lambda: "u"), "竞技场购买次数回执保存失败", md_type="竞技场", k1="竞技场", v1="竞技场查看")
                if onebot or not markdown or send_fails:
                    plain.assert_awaited_once()
                    self.assertEqual(plain.call_args.kwargs["message"], "竞技场购买次数回执保存失败")
                else:
                    markdown_send.assert_awaited_once()

        asyncio.run(run_contracts())


if __name__ == "__main__":
    unittest.main()
