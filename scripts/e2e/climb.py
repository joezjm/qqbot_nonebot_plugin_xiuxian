"""Climb: take one fixed test player from its current realm to the highest one.

The climb is a driver, not a scripted journey: it reads the character after
every step and decides what a real player would do next.

    realm -> try 直接突破 -> success       => next realm
                        -> 修为不足      => 灵石修炼, then retry
                        -> 突破冷却中    => (test aid) move the clock on
                        -> failed (odds) => retry

Two aids exist because the top realms need billions of exp and cooldowns of
many minutes, which no command loop can produce in test time:

* ``fund``  sets exp directly once the requirement exceeds ``fund_threshold``
* ``clock`` rewinds the player's breakthrough cooldown

Both are confined to the allow-listed player (asserted, and the write guard
requires ``user_id``), and every use is listed in the report under 辅助动作,
so the result is never presented as pure game play. Everything below the
threshold is earned with real commands.

Climbing stops at the tribulation boundary (祭道境圆满 -> 自在境初期): that is a
different branch (开始渡劫) and is reported as reached, not climbed past.
"""

from __future__ import annotations

import asyncio
import datetime
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from allowlist import is_test_player

REPO = Path(__file__).resolve().parents[2]
REALM_DATA = json.loads((REPO / "data/xiuxian/境界.json").read_text(encoding="utf-8"))
REALMS: list[str] = list(REALM_DATA)
TRIBULATION_MIN_REALM = "祭道境圆满"  # XiuConfig.tribulation_min_level: from here every 圆满 needs 渡劫
_RATE_LIMIT = re.compile(r"还有\s*(\d+)\s*秒")


@dataclass
class LevelRecord:
    realm: str
    exp_needed: int
    outcome: str = "blocked"                # passed / blocked / tribulation / budget
    attempts: int = 0
    failures: int = 0
    natural: list[str] = field(default_factory=list)   # real commands that moved the climb
    redeems: list[str] = field(default_factory=list)     # stones bought with real redeem codes
    aids: list[str] = field(default_factory=list)       # test aids used at this realm
    last_reply: str = ""
    problems: list[str] = field(default_factory=list)


@dataclass
class ClimbResult:
    player: str
    start_realm: str
    end_realm: str
    status: str
    levels: list[LevelRecord]
    aids_total: int
    elapsed_sec: float
    max_level: int
    fund_threshold: int

    def as_dict(self) -> dict:
        return {"player": self.player, "start_realm": self.start_realm, "end_realm": self.end_realm,
                "status": self.status, "levels": [vars(level) for level in self.levels],
                "aids_total": self.aids_total, "elapsed_sec": round(self.elapsed_sec, 1),
                "max_level": self.max_level, "fund_threshold": self.fund_threshold}


def classify(reply: str) -> str:
    """What the game told the player, as one branch name."""
    if "突破成功" in reply or "渡劫成功" in reply:
        return "success"
    if "突破失败" in reply or "渡劫失败" in reply:
        return "failed"
    if "冷却中" in reply:
        return "cooldown"
    if "修为不足" in reply or "渡劫条件不足" in reply or "还需修为" in reply:
        return "exp-short"
    if "最高境界" in reply:
        return "at-top"
    return "other"


class _Player:
    """The allow-listed player's character: read freely, write only with aids."""

    def __init__(self, context, actor: str):
        self.context, self.actor = context, actor
        if not is_test_player(actor):
            raise RuntimeError(f"refused: {actor} is not an allow-listed test player")

    def read(self) -> dict:
        from nonebot_plugin_xiuxian_2.infrastructure.database.uow import DatabaseUnitOfWork

        with DatabaseUnitOfWork(self.context.paths.game_db, read_only=True) as uow:
            row = uow.query_one("SELECT level, exp, stone, level_up_cd FROM user_xiuxian WHERE user_id = ?", (self.actor,))
        return dict(row) if row else {}

    def _aid(self, sql: str, params: tuple) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database.uow import DatabaseUnitOfWork

        if "WHERE user_id = ?" not in sql:
            raise RuntimeError("test aid refused: statement is not confined to one player")
        with DatabaseUnitOfWork(self.context.paths.game_db, immediate=True) as uow:
            uow.execute(sql, params)

    def fund_exp(self, value: int) -> None:
        self._aid("UPDATE user_xiuxian SET exp = ? WHERE user_id = ?", (str(value), self.actor))

    ADMIN = "900003"  # the probe's superuser: creates codes, never receives anything
    REDEEM_LOTS = 100_000_000

    async def redeem_stones(self, probe, record: "LevelRecord", wanted: int, number: int) -> tuple[int, int]:
        """Top up the player's stones through the game's own redeem-code flow.

        The admin creates a single-use, one-hour code worth at least REDEEM_LOTS
        stones and the player redeems it with ``兑换``. Nothing is written to the
        database directly; the stones arrive through the economy service.
        """
        amount = max(wanted, self.REDEEM_LOTS)
        code = f"E2E{int(time.time() * 1000) % 10**10}"
        replies, errors = await _send(probe, f"新增兑换码 {code} 灵石x{amount} 1 1小时 0", self.ADMIN, number)
        if not any("已创建" in reply or "成功" in reply for reply in replies) or errors:
            record.problems.append(f"新增兑换码未成功: {(replies[0] if replies else '')[:120]} {errors[:1]}")
            return number + 1, 0
        replies, errors = await _send(probe, f"兑换 {code}", self.actor, number + 1)
        if not any("兑换成功" in reply for reply in replies) or errors:
            record.problems.append(f"兑换未成功: {(replies[0] if replies else '')[:120]} {errors[:1]}")
            return number + 2, 0
        record.redeems.append(f"兑换码 {code} 充值 {amount} 灵石（管理员发码，限用 1 次）")
        return number + 2, amount

    async def earn_exp(self, probe, record: LevelRecord, shortfall: int, reason: str, number: int) -> int:
        """Earn ``shortfall`` exp with 灵石修炼 when the stones allow; otherwise top up
        the stones by aid and say so. Returns the next message number."""
        if shortfall <= 0:
            return number
        cost = shortfall * 10 + 100
        stones = int(self.read()["stone"])
        if stones < cost:
            number, granted = await self.redeem_stones(probe, record, cost, number)
            if not granted:
                return number
        amount = min(cost, int(self.read()["stone"]))
        if amount <= 0:
            return number
        await _send(probe, f"灵石修炼 {amount}", actor=self.actor, number=number)
        record.natural.append(f"{reason}灵石修炼 {amount}")
        return number + 1

    def rewind_cooldown(self, *, tribulation: bool = False) -> str:
        """Move the player's cooldown into the past; return a short description."""
        from nonebot_plugin_xiuxian_2.infrastructure.config.main import XiuConfig

        if tribulation:
            hours = int(XiuConfig().tribulation_cd) + 1
            past = datetime.datetime.now() - datetime.timedelta(hours=hours)
            # The row appears with the first attempt; nothing to rewind before that.
            self._aid("UPDATE user_tribulation SET last_time = ? WHERE user_id = ?", (past.strftime("%Y-%m-%d %H:%M:%S"), self.actor))
            return f"渡劫冷却回拨 {hours} 小时"
        minutes = int(XiuConfig().level_up_cd) + 1
        past = datetime.datetime.now() - datetime.timedelta(minutes=minutes)
        self._aid("UPDATE user_xiuxian SET level_up_cd = ? WHERE user_id = ?", (past.strftime("%Y-%m-%d %H:%M:%S"), self.actor))
        return f"突破冷却回拨 {minutes} 分钟"


async def _send(probe, text: str, actor: str, number: int) -> tuple[list[str], list[str]]:
    """Send one command; when the global rate limit answers, wait and resend."""
    entry = next(item for item in probe.inventory() if text.split()[0] in (item["command"], *item["aliases"]))
    for _ in range(4):
        outcome = await probe.run_case(entry, "plain", number, input_text=text, actor=actor)
        replies = [str(reply) for reply in (outcome.get("replies") or [])]
        found = _RATE_LIMIT.search("\n".join(replies))
        if not found or int(found.group(1)) > 30:
            return replies, list(outcome.get("errors") or [])
        await asyncio.sleep(int(found.group(1)) + 0.3)
    return replies, list(outcome.get("errors") or [])


async def climb(probe, context, actor: str, *, max_level: int = 76, fund_threshold: int = 1_000_000,
                max_attempts: int = 300, budget_sec: float = 900.0) -> ClimbResult:
    player = _Player(context, actor)
    if not player.read():
        raise RuntimeError(f"{actor} has no character; the climb never registers one")
    # Message ids must never repeat across runs: the game's receipts are keyed by
    # them, and a reused id replays an old result (or reports a payload conflict).
    started, aids_total = time.time(), 0
    number = int(time.time() * 1000)
    start_realm = player.read()["level"]
    levels: list[LevelRecord] = []
    status = "running"

    def log(record: LevelRecord) -> None:
        print(f"  {record.realm} -> {player.read()['level']}  {record.outcome}  attempts={record.attempts} "
              f"failures={record.failures} aids={len(record.aids)} natural={len(record.natural)}", flush=True)

    while status == "running":
        realm, exp = player.read()["level"], int(player.read()["exp"])
        index = REALMS.index(realm)
        if index >= max_level or index == len(REALMS) - 1:
            status = "at-top"
            break
        # From the tribulation line on, a 圆满 realm is left by 渡劫, the realms in
        # between by 突破 (see level_up_zj / start_tribulation).
        by_tribulation = realm.endswith("圆满") and index >= REALMS.index(TRIBULATION_MIN_REALM)
        command = "开始渡劫" if by_tribulation else "直接突破"
        target = REALMS[index + 1]
        # The breakthrough gate is the target realm's ``power`` (see
        # plan_breakthrough in breakthrough_tribulation.py), not its ``exp`` column.
        needed = int(REALM_DATA[target]["power"])
        record = LevelRecord(realm, needed)

        # 1. One real attempt tells which branch this realm is on.
        replies, errors = await _send(probe, command, actor, number); number += 1
        record.attempts, record.last_reply = 1, (replies[0] if replies else "")[:200]
        record.problems += errors[:1]
        branch = "success" if player.read()["level"] != realm else classify("\n".join(replies))

        # 2. Handle the branch: real play where possible, aids only where scale forces it.
        if branch == "success":
            record.natural.append(f"{command}一次成功")
        elif branch == "exp-short":
            shortfall = needed - exp
            if shortfall <= fund_threshold:
                number = await player.earn_exp(probe, record, shortfall, "", number)
            else:
                player.fund_exp(needed)
                record.aids.append(f"资源预置：修为缺口 {shortfall} 超过阈值 {fund_threshold}，直接设为 {needed}")
                aids_total += 1
        elif branch == "cooldown":
            record.aids.append(f"时钟推进：{player.rewind_cooldown(tribulation=by_tribulation)}")
            aids_total += 1
        elif branch == "failed":
            record.failures += 1
        else:  # at-top or an answer the driver does not know
            record.outcome = "blocked"
            record.problems.append(f"无法识别的回复: {record.last_reply[:120]}")
            levels.append(record); status = "blocked"
            log(record)
            break

        # 3. Retry until the realm changes, the odds run out, or the budget ends.
        advanced = player.read()["level"] != realm
        while (not advanced and record.attempts < max_attempts and time.time() - started < budget_sec):
            replies, errors = await _send(probe, command, actor, number); number += 1
            record.attempts, record.last_reply = record.attempts + 1, (replies[0] if replies else "")[:200]
            record.problems += errors[:1]
            if any(classify(reply) == "failed" for reply in replies):
                record.failures += 1
            advanced = player.read()["level"] != realm
            if advanced:
                break
            kind = classify("\n".join(replies))
            if kind == "failed":
                record.failures += 1
            elif kind == "exp-short":   # a failure consumes exp; earn it back the same way
                shortfall = needed - int(player.read()["exp"])
                if shortfall <= fund_threshold:
                    number = await player.earn_exp(probe, record, shortfall, "突破失败后 ", number)
                else:
                    record.aids.append(f"资源预置：突破失败后修为回补到 {needed}")
                    player.fund_exp(needed); aids_total += 1
            elif kind == "cooldown":
                record.aids.append(f"时钟推进：{player.rewind_cooldown(tribulation=by_tribulation)}"); aids_total += 1
            elif kind == "other":
                record.problems.append(f"无法识别的回复: {record.last_reply[:120]}")
                break

        if player.read()["level"] != realm:
            record.outcome = "passed"
        else:  # the odds or the budget ran out: stop here, never loop back
            record.outcome = "budget" if time.time() - started >= budget_sec else "blocked"
            record.problems.append(f"{record.attempts} 次尝试后仍在 {realm}；最后回复: {record.last_reply[:120]}")
            status = record.outcome
        levels.append(record)
        log(record)

    return ClimbResult(actor, start_realm, player.read()["level"], status, levels, aids_total,
                       time.time() - started, max_level, fund_threshold)
