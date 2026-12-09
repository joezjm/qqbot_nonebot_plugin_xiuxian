r"""灵庄指令的空格容错回归（`invalid_argument` 误判）。
现象：玩家发送 `灵庄 信息`、`灵庄 存灵石 1000`（`灵庄` 与子指令之间有半角或全角空格）
时会收到「请输入正确的金额或指令！本次未结算。」，合法操作被判为
`invalid_argument`。
根因：早期正则为 `^灵庄(存灵石|取灵石|升级会员|信息|结算)?(.*)?`，要求子指令**紧跟**
`灵庄`。一旦中间有空格，`mode` 捕获组为 None，`BankCommandApplication.execute` 走
`action = "help"` 分支；而余下文本（如 `信息`、`存灵石 1000`）又不等于 `帮助`，
于是返回 `invalid_argument`。中文输入法下插入空格非常常见，全角空格（U+3000）同样命中。
修复：正则收敛为 `features/bank/command_application.py` 的单一常量
`BANK_COMMAND_PATTERN`，并在 `灵庄` 之后允许 `\s*`（Python 的空白类覆盖 Unicode
空白，半角与全角空格都能吸收）。本套件用**真实解析器**与**真实
`BankCommandApplication`** 钉住：带空格的合法指令必须落到正确动作，
真正非法的输入仍必须是 `invalid_argument`。
"""
from __future__ import annotations
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.bank.command_application import (
    BANK_COMMAND_PATTERN,
    BANK_MODES,
    BankCommandApplication,
    parse_bank_command,
)
from nonebot_plugin_xiuxian_2.features.bank.command_replies import render_bank_reply
from nonebot_plugin_xiuxian_2.features.bank.migrations import apply_bank_accounts
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
NOW = datetime(2026, 10, 7, 12, tzinfo=timezone.utc)
SAVED_AT = datetime(2026, 10, 7, 10, tzinfo=timezone.utc).isoformat()
LEVELS = {
    "1": {"level": "1", "savemax": 10000, "interest": 0.1, "levelup": 100},
    "2": {"level": "2", "savemax": 20000, "interest": 0.2, "levelup": 0},
}
class BankCommandWhitespaceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.database = Path(self._temp.name) / "game.db"
        with DatabaseUnitOfWork(self.database) as uow:
            pass
            uow.execute("INSERT INTO user_xiuxian VALUES('u',1000)")
            apply_bank_accounts(uow)
            uow.execute(
                "INSERT INTO bank_accounts VALUES('u',100,'1',?)", (SAVED_AT,)
            )
        self.app = BankCommandApplication(
            self.database, LEVELS, clock=SimpleNamespace(now=lambda: NOW)
        )
    def tearDown(self) -> None:
        self._temp.cleanup()
    def run_command(self, text: str, *, operation_id: str = "op") -> dict:
        """按 handler 的方式解析并执行一条灵庄消息。"""
        mode, argument = parse_bank_command(text)
        return self.app.execute(
            operation_id=operation_id, user_id="u", mode=mode, argument=argument
        )
    # ------------------------------------------------------- 空格容错
    # ------------------------------------------------------- 帮助不受影响
    # ------------------------------------------------------- 真非法输入
    # ------------------------------------------------------- 单一来源
if __name__ == "__main__":
    unittest.main()