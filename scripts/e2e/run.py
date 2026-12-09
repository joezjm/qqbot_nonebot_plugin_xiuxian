#!/usr/bin/env python3
"""End-to-end user-flow runner: drives every registered command against MySQL.

Usage (run from the repository root):

    .venv/bin/python scripts/e2e/run.py                 # every xiuxian command (娱乐帮助菜单 excluded)
    .venv/bin/python scripts/e2e/run.py --limit 20      # first 20, for a smoke
    .venv/bin/python scripts/e2e/run.py --shard 2/5     # one shard of five
    .venv/bin/python scripts/e2e/run.py --mysql-socket /tmp/mysql.sock --mysql-user root

What v0 does: boots the plugin in this process through the existing command
probe (real routing, permission, rules, handlers; the OneBot transport is
mocked), connects it to the MySQL named on the command line, sends every
command as one fresh test player and writes a report under doc/e2e-reports.

What v0 deliberately does not do yet: journey scripting, write-audit
triggers, log tailing, automatic fixes.  The report says so instead of
pretending.

Test data: only the fixed accounts in allowlist.py are used; the tool never
registers new users. Nothing is deleted afterwards.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REPORT_ROOT = REPO / "doc" / "e2e-reports"
LEDGER = Path(__file__).resolve().parent / "ledger" / "issue_ledger.json"
CONFIRM_RUNS = 3
sys.path.insert(0, str(Path(__file__).resolve().parent))
from allowlist import is_test_player, player  # noqa: E402
from climb import REALMS  # noqa: E402
from journeys import JOURNEYS, run_journey  # noqa: E402

SCHEMA = "xiuxian.e2e.ledger/1"
# The 娱乐帮助 menu: everything under features/entertainment. End-to-end covers xiuxian logic only.
ENTERTAINMENT_MODULE_PREFIX = "nonebot_plugin_xiuxian_2.features.entertainment"


def is_entertainment(entry: dict) -> bool:
    return (entry.get("module") or "").startswith(ENTERTAINMENT_MODULE_PREFIX)


def git_identity() -> dict:
    def run(*args: str) -> str:
        return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True).stdout.strip()

    status = run("status", "--porcelain", "--", "nonebot_plugin_xiuxian_2")
    return {"commit": run("rev-parse", "HEAD") or "unknown",
            "uncommitted_plugin_files": len(status.splitlines()) if status else 0}


def feature_of(module: str) -> str:
    """The feature package of a module: ...features.<name>...."""
    parts = module.split(".")
    return parts[parts.index("features") + 1] if "features" in parts else module.rsplit(".", 1)[-1]


def category_of(error_text: str) -> tuple[str, str]:
    """Return (category, key) for one error; key feeds the issue fingerprint."""
    rules = [
        (r"1265 \(01000\): Data truncated for column '([^']+)'", "列类型不匹配"),
        (r"1406 \(22001\): Data too long for column '([^']+)'", "列宽不足"),
        (r"1049 \(42000\): Unknown database '([^']+)'", "引用了不存在的库（SQLite 别名未翻译）"),
        (r"2006 \(HY000\): MySQL server has gone away", "语句未送达（驱动包装为 2006）"),
        (r"1146 \(42S02\): Table '([^']+)' doesn't exist", "表缺失"),
        (r"1054 \(42S22\): Unknown column '([^']+)'", "列缺失"),
        (r"does not exist; on MySQL the schema is created only by the migration step", "结构缺失"),
        (r"MySQL transaction failed; rollback", "事务失败态"),
        (r"DDLNotAllowedError", "运行期尝试 DDL"),
        (r"ProbeBlocked: (.*)", "探针环境受限"),
        (r"unscoped write refused on (\w+)", "全局写被拒绝"),
        (r"write on (\w+) is not confined to a key", "写入未限定到记录"),
        (r"offline boundary: (.*)", "探针环境受限"),
    ]
    for pattern, name in rules:
        found = re.search(pattern, error_text)
        if found:
            return name, found.group(1) if found.groups() else ""
    return "业务异常", ""


def fingerprint(category: str, module: str, command: str, key: str) -> str:
    raw = "\x1f".join((category, module.rsplit(".", 2)[0], command, key))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def ledger_load() -> dict:
    if LEDGER.is_file():
        return json.loads(LEDGER.read_text(encoding="utf-8"))
    return {"schema": SCHEMA, "issues": {}}


def ledger_store(ledger: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def write_report(out: Path, meta: dict, rows: list[dict], issues: list[dict], audit_note: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    counts = Counter(row["status"] for row in rows)
    severity = Counter(issue["severity"] for issue in issues)
    states = Counter(issue["state"] for issue in issues)
    (out / "report.json").write_text(json.dumps(
        {"meta": meta, "counts": counts, "commands": rows, "issues": issues,
         "tables": {"measured": False, "note": audit_note}}, ensure_ascii=False, indent=1), encoding="utf-8")
    with (out / "commands.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["指令", "别名", "模块", "处理器", "场景", "状态", "回复数", "首条回复", "问题指纹"])
        for row in rows:
            writer.writerow([row["command"], " ".join(row["aliases"]), row["module"], ",".join(row["handlers"]),
                             {"group": "群聊", "private": "私聊"}.get(row.get("scene"), row["scenario"]), row["status"],
                             len(row["replies"]), row["replies"][0] if row["replies"] else "",
                             " ".join(sorted({fp for fp in row["fingerprints"].split() if fp}))])
    (out / "issues.json").write_text(json.dumps(issues, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "tables.csv").write_text("状态,说明\n未度量," + audit_note.replace("\n", " ") + "\n", encoding="utf-8-sig")
    excerpt = out / "log_excerpt.txt"
    excerpt.write_text("\n".join(row["first_error"] for row in rows if row["first_error"]) or "（无报错）\n", encoding="utf-8")

    lines = ["# 端到端测试报告", "",
             f"- 运行号: `{meta['run_id']}`   时间: {meta['started_at']}",
             f"- 被测代码: 提交 `{meta['commit'][:10]}`，未提交的插件文件 {meta['uncommitted_plugin_files']} 个",
             f"- 数据库: {meta['db_version']}（本机实例，与 Bot 共用数据）",
             f"- 范围: {meta['shard']}   用时: {meta['elapsed_sec']} 秒",
             "", "## 一、本次概况", "",
             f"共执行 {len(rows)} 条指令: 通过 {counts.get('pass', 0)}，被阻塞 {counts.get('blocked', 0)}，"
             f"异常 {counts.get('exception', 0)}，超时 {counts.get('timeout', 0)}。",
             f"发现问题 {len(issues)} 个: 严重 {severity.get('高', 0)}，中 {severity.get('中', 0)}，低 {severity.get('低', 0)}；"
             f"其中新增 {states.get('新增', 0)}，仍存在 {states.get('仍存在', 0)}，待确认 {states.get('待确认', 0)}。",
             "", "> 本版本未实现旅程编排与写审计：每条指令以单个新玩家独立执行，未度量涉及的表（见第三部分）。", ""]
    scene_name = {"group": "群聊", "private": "私聊"}
    lines += ["## 二、验证了哪些指令", "", "| 指令 | 模块 | 场景 | 状态 | 首条回复 |", "|---|---|---|---|---|"]
    lines += [f"| `{row['command']}` | {feature_of(row['module'])} | {scene_name.get(row.get('scene'), '')} | {row['status']} | "
              f"{(row['replies'][0] if row['replies'] else '')[:60].replace('|', '｜')} |" for row in rows]
    lines += ["", f"完整清单见 `commands.csv`（{len(rows)} 行）。", "",
              "## 三、涉及哪些表", "", audit_note, "",
              "## 四、发现了哪些问题", ""]
    if not issues:
        lines.append("本次未发现问题。")
    for issue in issues:
        lines += [f"### 问题 `{issue['fingerprint']}` [{issue['state']}] 严重: {issue['severity']}  类别: {issue['category']}",
                  f"- 触发: 指令 `{issue['command']}`，模块 `{issue['module']}`，场景 {scene_name.get(issue.get('scene'), '')}",
                  f"- 现象: {issue['evidence'][:300]}",
                  f"- 首次出现: {issue['first_seen']}   最近出现: {issue['last_seen']}   连续未复现: {issue['clean_runs']} 次"]
    lines += ["", "## 五、需要怎么做、是否已解决", ""]
    if not issues:
        lines.append("无。")
    for issue in issues:
        lines.append(f"- `{issue['fingerprint']}` {issue['command']}: {issue['advice']}  **是否已解决: "
                     f"{'是' if issue['state'] == '已修复' else '否'}**")
    lines += ["", "说明: “已修复”需要连续 %d 次运行不再出现；本次未复现的问题记为“待确认”。" % CONFIRM_RUNS, ""]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")


def write_climb_report(out: Path, result, identity: dict, db_version: str, elapsed: int) -> None:
    out.mkdir(parents=True, exist_ok=True)
    # Stone top-ups granted while earning exp are recorded on the level, not in
    # the running total; the report counts what the levels actually used.
    result.aids_total = sum(len(level.aids) for level in result.levels)
    (out / "report.json").write_text(json.dumps(result.as_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
    passed = [level for level in result.levels if level.outcome == "passed"]
    aided = [level for level in result.levels if level.aids]
    start, end = REALMS.index(result.start_realm), REALMS.index(result.end_realm)
    natural_commands = sum(level.attempts for level in result.levels) + sum(
        1 for level in result.levels if any("灵石修炼" in item for item in level.natural))
    lines = ["# 端到端测试报告（爬塔）", "",
             f"- 运行号: `{out.name}`   被测代码: 提交 `{identity['commit'][:10]}`，"
             f"未提交的插件文件 {identity['uncommitted_plugin_files']} 个",
             f"- 数据库: {db_version}（本机实例，与 Bot 共用数据）   用时: {elapsed} 秒   测试玩家: `{result.player}`",
             "", "## 一、本次概况", "",
             f"**{result.start_realm}（第 {start} 级）→ {result.end_realm}（第 {end} 级）**，结果: `{result.status}`；"
             f"目标上限第 {result.max_level} 级。",
             f"经过 {len(result.levels)} 个境界，通过 {len(passed)} 个；命令尝试 "
             f"{sum(level.attempts for level in result.levels)} 次，其中突破失败 "
             f"{sum(level.failures for level in result.levels)} 次。",
             f"灵石不足时通过**真实的兑换码流程**充值（管理员发一次性码，玩家 `兑换`），共 "
             f"{sum(len(level.redeems) for level in result.levels)} 次，逐条记在各境界下。",
             f"**辅助动作 {result.aids_total} 次**，分布在 {len(aided)} 个境界：修为缺口超过 "
             f"{result.fund_threshold} 时直接预置；突破/渡劫冷却回拨。这些境界不是靠正常玩法升上去的，"
             "只能证明该境界的突破逻辑可执行，不能证明数值平衡。", "",
             "## 二、验证了哪些指令", "",
             "圆满境界执行 `开始渡劫`，其余执行 `直接突破`；修为缺口在阈值内时执行 `灵石修炼`。"
             f"共发出真实指令 {natural_commands} 条。", "",
             "| 境界 | 结果 | 尝试 | 失败 | 真实指令 | 辅助动作 | 兑换码充值 |", "|---|---|---|---|---|---|---|"]
    for level in result.levels:
        lines.append(f"| {level.realm} | {level.outcome} | {level.attempts} | {level.failures} | "
                     f"{'；'.join(level.natural) or '—'} | {'；'.join(level.aids) or '—'} | "
                     f"{'；'.join(level.redeems) or '—'} |")
    lines += ["", "## 三、涉及哪些表", "",
              "本次未度量写表覆盖。每一步之后读取 `game_data.user_xiuxian` 的 "
              "`level / exp / stone / level_up_cd` 判断走向；辅助动作只写这张表里白名单玩家的一行。", "",
              "## 四、发现了哪些问题", ""]
    trouble = [level for level in result.levels if level.problems]
    if not trouble:
        lines.append("爬塔过程中没有报错。")
    for level in trouble:
        lines.append(f"- {level.realm}: 最后回复「{level.last_reply[:100]}」")
        lines += [f"  - {problem[:300]}" for problem in level.problems[:3]]
    if result.status == "tribulation":
        lines.append("- 已到渡劫分界：祭道境圆满 → 自在境初期 需要 `开始渡劫`，本版本未覆盖。")
    if result.status in ("blocked", "budget"):
        lines.append(f"- 在 {result.end_realm} 停下（{result.status}）。")
    lines += ["", "## 五、需要怎么做、是否已解决", ""]
    if result.status == "at-top":
        lines.append(f"已到达第 {result.max_level} 级，没有未解决问题。")
    elif result.status == "tribulation":
        lines.append("下一步：加入渡劫分支（`开始渡劫` 的成功与失败）。**是否已解决: 否**。")
    else:
        lines.append("下一步：按第四部分的最后回复定位该境界的阻塞原因。**是否已解决: 否**。")
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

def write_journey_report(out: Path, result: dict, identity: dict, db_version: str, elapsed: int) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    first = next((step for step in result["steps"] if step["status"] != "pass"), None)
    lines = ["# 端到端测试报告（旅程）", "",
             f"- 运行号: `{out.name}`   被测代码: 提交 `{identity['commit'][:10]}`，未提交的插件文件 {identity['uncommitted_plugin_files']} 个",
             f"- 数据库: {db_version}（本机实例，与 Bot 共用数据）   用时: {elapsed} 秒   测试玩家: `{result['actor']}`",
             f"- 旅程: 「{result['title']}」（{JOURNEYS[result['key']].source}）", "",
             "## 一、本次概况", "",
             f"结果: **{result['status']}**，完成 {result['done']}/{result['total']} 步。"
             + (f" 在第 {first['no']} 步「{first['text']}」中断，其后步骤未执行（它们依赖这一步产生的状态）。" if first else ""),
             "", "## 二、验证了哪些指令", "", "| # | 指令 | 结果 | 回复（首条） | 说明 |", "|---|---|---|---|---|"]
    lines += [f"| {s['no']} | `{s['text']}` | {s['status']} | {(s['replies'][0] if s['replies'] else '')[:80].replace('|', '｜').replace(chr(10), ' ')} | {s['note']} |" for s in result["steps"]]
    lines += ["", "## 三、涉及哪些表", "",
              "本次未度量写表覆盖（写审计触发器未启用）。旅程断言读取了 `game_data.user_xiuxian` 的 `level / exp / stone`。", ""]
    lines += ["## 四、发现了哪些问题", ""]
    problems = [s for s in result["steps"] if s["status"] != "pass"]
    if not problems:
        lines.append("未发现问题。")
    for s in problems:
        lines.append(f"- 第 {s['no']} 步 `{s['text']}`（{s['status']}）:")
        lines += [f"  - {p[:300]}" for p in s["problems"]]
    lines += ["", "## 五、需要怎么做、是否已解决", ""]
    if not problems:
        lines.append("无。")
    else:
        lines.append("- 按上面的问题定位修复后重跑本旅程；本版本不自动生成修复提案。**是否已解决: 否**（问题台账在后续版本接入旅程）。")
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


async def run(args: argparse.Namespace) -> int:
    sys.path.insert(0, str(REPO))
    import tests  # noqa: F401  (creates the throwaway data directory used by the probe)
    from tests import command_probe as probe

    started = time.time()
    identity = git_identity()  # runs git; must happen before the offline boundary is installed
    probe.isolate_source()
    probe.install_boundary(Path(tests._data_dir), allowed_sockets=(args.mysql_socket,),
                         allowed_writes=(REPORT_ROOT, LEDGER.parent))
    context, managers = await probe.prepare(seed=False, mysql_socket=args.mysql_socket, mysql_user=args.mysql_user)
    run_id = time.strftime("%Y%m%d-%H%M%S")
    # Fixed test players only (allowlist.py). The runner never registers an
    # account: these were registered once by hand and are reused, so no run
    # leaves new users behind. Anything else is refused outright.
    actor = player(args.player)
    if not is_test_player(actor):
        raise SystemExit(f"refused: {actor} is not an end-to-end test player")
    import mysql.connector

    cnx = mysql.connector.connect(unix_socket=args.mysql_socket, user=args.mysql_user)
    cur = cnx.cursor()
    cur.execute("SELECT VERSION(), @@datadir")
    db_version, datadir = cur.fetchone()
    cnx.close()
    # Which chat scene the commands arrive in. Numeric QQ numbers travel as OneBot
    # group/private events, openids as QQ official-bot (GROUP_AT / C2C) events.
    scenes = ["group", "private"] if args.scene == "both" else [args.scene]
    stamp_scene = "" if len(scenes) == 1 and scenes[0] == "group" else "-{scene}"
    if args.climb or args.journey:
        worst = 0
        for scene in scenes:
            probe.DEFAULT_SCENE = scene
            if args.climb:
                from climb import climb as run_climb  # noqa: E402

                result = await run_climb(probe, context, actor, max_level=args.max_level,
                                         fund_threshold=args.fund_threshold, budget_sec=args.budget,
                                         max_attempts=args.attempts)
                code = 0 if result.status == "at-top" else 1
                label, out = "climb", f"climb{stamp_scene.format(scene=scene)}"
            else:
                journey = JOURNEYS[args.journey]
                result = await run_journey(probe, context, journey, actor)
                code = 0 if result["status"] == "pass" else 1
                label, out = f"「{journey.title}」", f"{journey.key}{stamp_scene.format(scene=scene)}"
            elapsed = round(time.time() - started)
            out = REPORT_ROOT / f"{time.strftime('%Y%m%d-%H%M%S')}-{out}"
            writer = write_climb_report if args.climb else write_journey_report
            writer(out, result, identity, db_version, elapsed)
            (REPORT_ROOT / "LATEST").write_text(out.name + "\n", encoding="utf-8")
            summary = (f"{result.start_realm} -> {result.end_realm}，{result.status}，辅助动作 {result.aids_total} 次"
                       if args.climb else
                       f"{result['status']}，完成 {result['done']}/{result['total']} 步")
            print(f"\n{scene} 场景 {label}: {summary}，{elapsed} 秒，玩家 {actor}")
            print(f"报告: {out / 'report.md'}")
            worst = max(worst, code)
        return worst
    # 娱乐帮助菜单下的指令（features.entertainment，依赖外网 API）不属于修仙逻辑，不纳入端到端扫描。
    full_inventory = probe.inventory()
    inventory = [entry for entry in full_inventory if not is_entertainment(entry)]
    excluded_entertainment = len(full_inventory) - len(inventory)
    if args.only and not args.menu:
        wanted = {name.strip() for name in args.only.split(",")}
        inventory = [entry for entry in inventory
                     if entry["command"] in wanted or wanted & set(entry["aliases"])]
    # Every table with a user_id column is a player table: from here on the probe
    # refuses any UPDATE/DELETE on them whose WHERE does not filter on user_id, and
    # any UPDATE/DELETE without WHERE at all.  Nothing table-wide can reach the database.
    cur = cnx2 = mysql.connector.connect(unix_socket=args.mysql_socket, user=args.mysql_user)
    cur2 = cnx2.cursor()
    cur2.execute("SELECT LOWER(table_name) FROM information_schema.columns WHERE table_schema IN "
                 "('game_data','player_data','trade_data','impart_data','message_data') AND column_name = 'user_id'")
    player_tables = frozenset(name for (name,) in cur2.fetchall())
    cnx2.close()
    probe.install_write_guard(player_tables)
    if args.menu:
        from menu import run_menu, write_menu_report  # noqa: E402

        data = await run_menu(probe, context, args, actor, inventory)
        elapsed = round(time.time() - started)
        meta = {"run_id": run_id, "started_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(started)),
                "commit": identity["commit"], "uncommitted_plugin_files": identity["uncommitted_plugin_files"],
                "db_version": db_version, "db_datadir": datadir, "scenes": data["scenes"], "limit": args.limit,
                "elapsed_sec": elapsed, "actor": actor, "inventory_total": len(inventory),
                "excluded_entertainment": excluded_entertainment}
        out = REPORT_ROOT / (f"{run_id}-menu" + ("" if len(data["scenes"]) == 1 and data["scenes"][0] == "group"
                                                 else "-" + "-".join(data["scenes"])))
        write_menu_report(out, data, meta)
        (REPORT_ROOT / "LATEST").write_text(out.name + "\n", encoding="utf-8")
        help_status = Counter(data["help_status"])
        print(f"\n帮助入口覆盖: {len(data['results'])} 项，帮助项状态 {dict(help_status)}，{elapsed} 秒，玩家 {actor}")
        print(f"报告: {out / 'report.md'}")
        ok = set(help_status) == {"pass"}
        for item in data["results"]:
            ok = ok and all(row["status"] not in ("exception", "refused", "unregistered") for row in item["commands"])
        return 0 if ok else 1
    shard_number, shard_count = (int(part) for part in args.shard.split("/"))
    if not 1 <= shard_number <= shard_count:
        parser_error = f"--shard must be N/M with 1 <= N <= M, got {args.shard}"
        raise SystemExit(parser_error)
    selected = [entry for index, entry in enumerate(inventory) if index % shard_count == shard_number - 1]
    if args.limit:
        selected = selected[: args.limit]

    rows, number = [], 50000000
    for scene in scenes:
        probe.DEFAULT_SCENE = scene
        for entry in selected:
            number += 1
            try:
                result = await probe.run_case(entry, "plain", number, actor=actor, timeout=args.timeout)
            except BaseException as exc:  # refused writes or a probe failure must never end the sweep
                result = {"status": "exception", "replies": [], "errors": [f"probe crashed: {exc!r}"], "logs": [], "blocked": []}
            errors = list(result.get("errors") or [])
            blocked = list(result.get("blocked") or [])
            status = result.get("status", "exception")
            if status == "pass" and blocked:
                status = "blocked"
            if status == "pass" and any(text in reply for reply in (result.get("replies") or [])[:1]
                                         for text in ("角色不存在", "道友尚未注册", "请先注册", "修仙界没有道友的信息")):
                status = "blocked"
                blocked.append("测试玩家未被识别为已注册: " + (result.get("replies") or [""])[0][:40])
            error_text = "\n".join(errors)
            fingerprints = set()
            for error in errors:
                category, key = category_of(error)
                fingerprints.add(fingerprint(category, entry["module"], entry["command"], key))
            if any("write refused" in error or "not confined to a key" in error for error in errors):
                status = "refused"
                blocked.append(next(error for error in errors if "refused" in error or "not confined" in error)[:120])
            if status == "exception" and not errors:
                category, key = category_of(" ".join(blocked) or "no error captured")
                fingerprints.add(fingerprint(category, entry["module"], entry["command"], key))
            rows.append({"command": entry["command"], "aliases": entry["aliases"], "module": entry["module"],
                         "handlers": entry["handlers"], "scenario": "plain", "scene": scene, "status": status,
                         "replies": [str(reply)[:200] for reply in (result.get("replies") or [])],
                         "first_error": errors[0][-1200:] if errors else "", "blocked": blocked[:3],
                         "fingerprints": " ".join(sorted(fingerprints))})
            print(f"[{len(rows):3d}/{len(selected) * len(scenes)}] {scene:7s} {status:9s} {entry['command']}", flush=True)

    # Ledger: mark everything seen this run, then age what was not.
    ledger = ledger_load()
    known = ledger["issues"]
    now = time.strftime("%Y-%m-%d %H:%M")
    seen_now = {fp for row in rows for fp in row["fingerprints"].split()}
    issues = []
    for row in rows:
        for fp in sorted({fp for fp in row["fingerprints"].split()}):
            category, key = category_of(row["first_error"] or " ".join(row["blocked"]))
            record = known.get(fp)
            state = "新增" if record is None else ("重新出现" if record["state"] == "已修复" else "仍存在")
            known[fp] = {"category": category, "command": row["command"], "module": row["module"],
                         "state": "open", "first_seen": record["first_seen"] if record else now,
                         "last_seen": now, "clean_runs": 0}
            issues.append({"fingerprint": fp, "category": category, "command": row["command"], "module": row["module"],
                           "scene": row.get("scene", "group"),
                           "state": state, "severity": "高" if category != "探针环境受限" else "低",
                           "evidence": row["first_error"][-300:] or " ".join(row["blocked"]),
                           "first_seen": known[fp]["first_seen"], "last_seen": now, "clean_runs": 0,
                           "advice": {"列类型不匹配": "核对源码写入类型与 DDL，加入 91-core-runtime.sql 的幂等修正后执行 update。",
                                      "列宽不足": "加宽 DDL 中的列并加入 91-core-runtime.sql，执行 update。",
                                      "全局写被拒绝": "该指令发出不带 WHERE 的全表写入。必须改为只作用于指定账号；这不是测试环境问题。",
                                      "写入未限定到记录": "该指令的 UPDATE/DELETE 条件里没有任何按 ID 的等值过滤，属于批量改写。必须限定到指定账号或记录。",
                                      "全局写被拒绝": "该指令发出不带 WHERE 的全表写入。必须改为只作用于指定账号；这不是测试环境问题。",
                                      }.get(category, "阅读 log_excerpt.txt 中的堆栈，定位后修复；需要时在报告中补充复现步骤。")})
    for fp, record in known.items():
        if record["state"] == "已修复" or fp in seen_now or record["last_seen"] == now:
            continue
        record["clean_runs"] += 1
        if record["clean_runs"] >= CONFIRM_RUNS:
            record["state"] = "已修复"
    ledger_store(ledger)

    elapsed = round(time.time() - started)
    meta = {"run_id": run_id, "started_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(started)),
            "commit": identity["commit"], "uncommitted_plugin_files": identity["uncommitted_plugin_files"],
            "db_version": db_version, "db_datadir": datadir, "shard": f"{args.shard}" + (f" 限 {args.limit} 条" if args.limit else ""),
            "elapsed_sec": elapsed, "actor": actor, "scenes": scenes, "inventory_total": len(inventory),
            "excluded_entertainment": excluded_entertainment, "executed": len(rows)}
    suffix = "-both" if len(scenes) > 1 else stamp_scene.format(scene=scenes[0])
    out = REPORT_ROOT / (run_id + suffix)
    note = ("本次未度量写表覆盖：写审计触发器尚未安装（它要对本机五个库执行 DDL，需确认后启用）。\n"
            "启用后此处列出：已写 / 白名单 / 未覆盖 的表，以及每张表的来源指令。")
    write_report(out, meta, rows, issues, note)
    REPORT_ROOT.mkdir(parents=True, exist_ok=True)
    (REPORT_ROOT / "LATEST").write_text(run_id + "\n", encoding="utf-8")
    counts = Counter(row["status"] for row in rows)
    print(f"\n完成: {len(rows)} 条指令，{dict(counts)}，{elapsed} 秒，测试玩家 {actor}")
    print(f"报告: {out / 'report.md'}")
    return 0 if rows and counts.get("exception", 0) == 0 and not issues else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mysql-socket", required=True, help="unix socket of the local MySQL")
    parser.add_argument("--mysql-user", default=os.environ.get("XIUXIAN_MYSQL_USER", "root"))
    parser.add_argument("--limit", type=int, default=0, help="run only the first N commands of the shard")
    parser.add_argument("--shard", default="1/1", help="N/M: run commands whose index %% M == N-1")
    parser.add_argument("--timeout", type=float, default=8.0, help="seconds per command")
    parser.add_argument("--player", type=int, default=1, choices=(1, 2),
                        help="which fixed test player to act as (1 = traveller, 2 = partner)")
    parser.add_argument("--climb", action="store_true", help="drive one player up to --max-level")
    parser.add_argument("--max-level", type=int, default=76, help="highest realm index to reach (0..76)")
    parser.add_argument("--fund-threshold", type=int, default=1_000_000,
                        help="exp gaps up to this are earned with 灵石修炼; larger ones are set directly (aid)")
    parser.add_argument("--budget", type=float, default=900.0, help="seconds before the climb stops")
    parser.add_argument("--attempts", type=int, default=300, help="breakthrough attempts per realm before giving up")
    parser.add_argument("--only", metavar="NAMES", help="sweep: just these commands (name or alias); "
                        "--menu: just these help entries")
    parser.add_argument("--menu", action="store_true",
                        help="cover every 功能入口 of 修仙帮助: the entry itself plus the commands its help names")
    parser.add_argument("--scene", default="group", choices=("group", "private", "both"),
                        help="chat scene the commands arrive in (群聊 / 私聊 / 两者各跑一遍)")
    parser.add_argument("--journey", metavar="KEY", help="run one journey instead of the command sweep "
                        "(" + ", ".join(JOURNEYS) + ")")
    args = parser.parse_args()
    if args.journey and args.journey not in JOURNEYS:
        parser.error(f"unknown journey {args.journey!r}; choose from {sorted(JOURNEYS)}")
    return asyncio.run(run(args))


if __name__ == "__main__":
    sys.exit(main())
