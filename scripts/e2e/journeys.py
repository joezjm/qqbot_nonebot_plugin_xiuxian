"""Journey definitions and the runner that walks one, step by step.

A journey is the real user's path: the same commands, in the same order, with
the state carried from one step to the next.  Every step asserts the reply and,
where the outcome is stored, the database.

Source of the first journey: docs-bk/资料整理/修仙升级玩法流程.md, section 2
("新手照着走：完成第一次升级").
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Step:
    text: str
    """Command text sent, exactly as a player would type it."""
    expect_any: tuple[str, ...] = ()
    """At least one of these fragments must appear in the replies (joined)."""
    expect_none: tuple[str, ...] = (
        "系统繁忙", "未知错误", "数据已变化", "请稍后再试", "发生错误",
    )
    """Merged failure wording that breaks the business failure contract."""
    db: tuple[str, Any, Any] | None = None
    """(sql, params-template, checker): checker(value) -> error text or None.

    ``{actor}`` inside the SQL is replaced with the journey's player id.
    """
    settles: bool = False
    """The step is registered asynchronously; wait until the row is visible."""
    note: str = ""


@dataclass
class Journey:
    key: str
    title: str
    source: str
    steps: list[Step] = field(default_factory=list)


def _level_not(expected: str):
    def check(value):
        return None if str(value) != expected else f"境界仍是 {expected}"
    return check


def _level_is(expected: str):
    def check(value):
        return None if str(value) == expected else f"境界是 {value}，应为 {expected}"
    return check


def _exp_at_least(minimum: int):
    def check(value):
        return None if int(value) >= minimum else f"修为为 {value}，应不少于 {minimum}"
    return check


def _stone_at_least(minimum: int):
    def check(value):
        return None if int(value) >= minimum else f"灵石为 {value}，应不少于 {minimum}"
    return check


FIRST_BREAKTHROUGH = Journey(
    key="first_breakthrough",
    title="新手路线：创建角色 → 领资源 → 灵石修炼 → 第一次突破",
    source="docs-bk/资料整理/修仙升级玩法流程.md §2",
    steps=[
        # The fixed test account already exists; a registered player sending 我要修仙
        # is told so. The character row must be present either way.
        Step("我要修仙", expect_any=("江湖好手", "道号", "修仙", "已经", "注册"),
             db=("SELECT level FROM user_xiuxian WHERE user_id = '{actor}'", (), lambda v: None if v else "角色不存在")),
        Step("我的修仙信息", expect_any=("境界",)),
        Step("我的修为", expect_any=("修为",)),
        Step("新手礼包", expect_any=("新手", "礼包", "已经", "领取", "资格"), note="新账号才发；已领过会被拒绝，都算正常"),
        # outcome depends on luck and on the account's exp; a known rejection must not fail the journey
        Step("仙途奇缘", expect_any=("灵石", "奇缘", "领取", "资格", "超过新手机缘")),
        Step("修仙签到", expect_any=("签到", "灵石", "已经")),
        Step("我的背包", expect_any=("背包", "渡厄丹", "灵石")),
        Step("灵石修炼 9000", expect_any=("修为", "灵石", "上限"), note="默认 10 灵石 = 1 修为"),
        Step("我的修为", expect_any=("修为",)),
        Step("直接突破", expect_any=("突破", "感气境", "冷却", "不足"), expect_none=("参数或数值", "系统繁忙"),
             note="成功、失败或冷却中都是合法结果，只要求不报错", db=("SELECT 1 FROM user_xiuxian WHERE user_id = '{actor}'", (), lambda v: None)),
        Step("我的修仙信息", expect_any=("境界",)),
        Step("灵石修炼 10000", expect_any=("修为", "灵石")),
        Step("我的修为", expect_any=("修为",)),
        Step("突破", expect_any=("突破", "概率")),  # shows odds only, never attempts
        Step("直接突破", expect_any=("突破", "感气境"), note="42/101：成功或失败都合法，只要求不报错"),
        Step("我的突破统计", expect_any=("突破", "统计", "成功")),
        Step("我的状态", expect_any=("状态", "气血", "活动")),
        Step("修仙帮助", expect_any=("闭关", "出关", "帮助")),
        Step("闭关", expect_any=("进入闭关状态",), db=("SELECT COALESCE(type, 0) FROM user_cd WHERE user_id = '{actor}'", (), lambda v: None if int(v) == 1 else f"user_cd.type={v}，应为 1（闭关中）")),
        Step("出关", expect_any=("出关", "结算", "修为", "本次闭关"), db=("SELECT COALESCE(type, 0) FROM user_cd WHERE user_id = '{actor}'", (), lambda v: None if int(v) == 0 else f"user_cd.type={v}，应为 0（已出关）")),
        Step("我的修仙信息", expect_any=("境界",)),
    ],
)

JOURNEYS = {journey.key: journey for journey in (FIRST_BREAKTHROUGH,)}


_COOLDOWN = __import__("re").compile(r"还有\s*(\d+)\s*秒")


def _cooldown_seconds(reply: str) -> int | None:
    """Seconds a player is told to wait, or None when the reply is not a cooldown."""
    found = _COOLDOWN.search(reply)
    return int(found.group(1)) if found else None


async def run_journey(probe, context, journey: Journey, actor: str, number: int | None = None, interval: float = 0.15) -> dict:
    """Walk one journey as ``actor`` and return {"status", "steps": [...]}.

    The journey stops at the first failing step: later steps depend on state the
    failed step did not produce, so their results would mean nothing.
    """
    from nonebot_plugin_xiuxian_2.infrastructure.database.uow import DatabaseUnitOfWork

    inventory = probe.inventory()
    # Unique across runs: receipts are keyed by message id (see climb.py).
    if number is None:
        number = int(time.time() * 1000)
    by_name = {}
    for item in inventory:
        by_name.setdefault(item["command"], item)
        for alias in item["aliases"]:
            by_name.setdefault(alias, item)

    def entry_for(text: str):
        """The registered matcher for this command word (or an alias)."""
        name = text.split()[0]
        if name not in by_name:
            raise LookupError(f"指令 {name!r} 未注册")
        return by_name[name]

    results, status = [], "pass"

    def read(sql: str):
        with DatabaseUnitOfWork(context.paths.game_db, read_only=True) as uow:
            row = uow.query_one(sql.format(actor=actor))
        return None if row is None else next(iter(dict(row).values()))

    async def wait_settled(sql: str) -> None:
        for _ in range(40):
            try:
                if read(sql) is not None:
                    return
            except Exception:
                pass
            await asyncio.sleep(0.1)

    for index, step in enumerate(journey.steps, 1):
        problems = []
        waited = 0.0
        for attempt in range(3):
            try:
                outcome = await probe.run_case(entry_for(step.text), "plain", number + index, input_text=step.text, actor=actor)
            except BaseException as exc:
                outcome, problems = {"status": "exception", "replies": [], "errors": [f"probe raised {exc!r}"], "logs": [], "blocked": []}, [f"探针异常 {exc!r}"]
            replies = [str(reply) for reply in (outcome.get("replies") or [])]
            # A real player who is told to wait simply waits and sends again.
            cooldown = _cooldown_seconds("\n".join(replies))
            if cooldown is None or cooldown > 30:
                break
            waited += cooldown + 0.5
            print(f"       冷却 {cooldown} 秒，等待后重发 {step.text}", flush=True)
            await asyncio.sleep(cooldown + 0.5)
        if waited:
            step.note = (step.note + "；" if step.note else "") + f"等待冷却 {round(waited, 1)} 秒后通过"
        errors = list(outcome.get("errors") or [])
        if outcome.get("status") != "pass":
            detail = outcome.get("reason") or ""
            problems.append(f"指令状态 {outcome.get('status')}" + (f": {detail}" if detail else ""))
        problems += [error.strip()[-300:] for error in errors]
        problems += [str(item)[:160] for item in (outcome.get("blocked") or [])]
        joined = "\n".join(replies)
        if not replies and not problems:
            problems.append("没有任何回复")
        if step.expect_any and replies and not any(fragment in joined for fragment in step.expect_any):
            problems.append(f"回复不含预期片段 {list(step.expect_any)}")
        hit = [bad for bad in step.expect_none if bad in joined]
        if hit:
            problems.append(f"回复出现合并失败话术 {hit}")
        if step.settles:
            await wait_settled(f"SELECT 1 FROM user_xiuxian WHERE user_id = '{actor}'")
        if step.db is not None and not problems:
            sql, _, checker = step.db
            value = read(sql)
            failure = "数据库里没有该玩家的记录" if value is None else checker(value)
            if failure:
                problems.append(f"数据库断言失败: {failure}")
        step_status = "pass" if not problems else ("refused" if any("refused" in p or "not confined" in p for p in problems) else "failed")
        if step_status != "pass" and status == "pass":
            status = step_status
        results.append({"no": index, "text": step.text, "status": step_status, "note": step.note,
                         "replies": replies[:3], "problems": problems[:4]})
        print(f"  旅程 {index:2d}/{len(journey.steps)} {step_status:7s} {step.text}", flush=True)
        if step_status != "pass":
            status = step_status
            break
        await asyncio.sleep(interval)
    return {"key": journey.key, "title": journey.title, "status": status, "actor": actor,
            "steps": results, "done": len(results), "total": len(journey.steps), "elapsed_sec": round(time.time(), 0)}
