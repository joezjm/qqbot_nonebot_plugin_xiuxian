"""帮助入口覆盖：截图里的「功能入口」每一项都要在群聊、私聊各验证一遍。

For every entry of the 修仙帮助 "功能入口" menu:
  1. send the entry itself in both scenes and record the reply;
  2. take the commands of that feature package that the help text mentions
     and run each one in both scenes (once per run; a command shared by two
     entries is reused, not re-run);
  3. report per entry: help reply, command counts and the per-command statuses.
"""

from __future__ import annotations

import asyncio
import csv
import json
import re
import time
from collections import Counter
from pathlib import Path

# A command whose cooldown is under 1.5 s drops a repeat silently (see Cooldown in
# adapters/nonebot/cooldown.py); the longest such cooldown plus a margin.
SILENT_COOLDOWN_WAIT = 1.6
_COOLDOWN = re.compile(r"还有\s*(\d+)\s*秒")

# 功能入口 as shown by 修仙帮助 (the screenshot this mode has to cover).
MENU_ENTRIES = (
    "背包帮助", "饰品帮助", "称号帮助",
    "宗门帮助", "关系帮助", "炼体帮助",
    "炼丹帮助", "功法帮助", "洞府帮助",
    "地图帮助", "秘境帮助", "历练帮助",
    "世界BOSS帮助", "世界事件帮助",
    "交易帮助", "拍卖活动", "灵庄帮助",
    "宠物帮助", "本命法宝帮助",
    "传承帮助", "虚神界帮助", "前尘帮助",
)
MAIN_HELP = "修仙帮助"
SCENE_NAME = {"group": "群聊", "private": "私聊"}
UNREGISTERED_MARKERS = ("角色不存在", "道友尚未注册", "请先注册", "修仙界没有道友的信息")


def feature_of(module: str) -> str:
    parts = module.split(".")
    return parts[parts.index("features") + 1] if "features" in parts else module.rsplit(".", 1)[-1]


class Resolver:
    """The registered matcher a command text goes to: name, alias, or regex."""

    def __init__(self, inventory: list[dict]):
        self.by_name = {}
        for entry in inventory:
            self.by_name.setdefault(entry["command"], entry)
            for alias in entry["aliases"]:
                self.by_name.setdefault(alias, entry)
        self.inventory = inventory

    def __call__(self, text: str) -> dict | None:
        name = text.split()[0] if text.split() else text
        if name in self.by_name:
            return self.by_name[name]
        for entry in self.inventory:
            for pattern in entry.get("patterns") or ():
                try:
                    if re.search(pattern, text):
                        return entry
                except re.error:
                    continue
        return None


def readable(text: str) -> str:
    """Help text with one line break per line: the QQ markdown carries CR (or a literal ``\\r``)."""
    text = text.replace("\r", "\n")
    return re.sub(r"[ \t]*\\r", "\n", text)


def parse_live_menu(help_reply: str) -> list[str]:
    """The 功能入口 items as the live 修仙帮助 lists them."""
    start = help_reply.find("功能入口")
    if start < 0:
        return []
    section = readable(help_reply[start:])
    # Stop at the next section header: the menu ends where the page's next block begins.
    body = section.split("\n", 1)[1] if "\n" in section else ""
    body = re.split(r"\n\s*\*\*[^*]+\*\*\s*\n", body, maxsplit=1)[0]
    section = "功能入口\n" + body
    items = []
    for line in re.split(r"[\r\n]+", section):
        line = line.strip()
        if line.startswith("**") and "功能入口" in line or not line:
            continue
        if not line.startswith("-"):
            continue
        for part in line.lstrip("- ").split(" / "):
            # The live menu is markdown: [背包帮助](mqqapi://aio/inlinecmd?command=...) / ...
            label = re.match(r"\[([^\]]+)\]\(", part.strip())
            part = label.group(1) if label else part.strip().strip("*").strip()
            if part and part not in items:
                items.append(part)
    return items


def mentioned_commands(help_text: str, entries: list[dict]) -> list[dict]:
    """The feature's commands the help text names (any name or alias)."""
    if not help_text:
        return list(entries)
    plain = help_text.replace(" ", "")
    picked = []
    for entry in entries:
        names = [entry["command"], *entry["aliases"]]
        if any(name and name.replace(" ", "") in plain for name in names):
            picked.append(entry)
    return picked or list(entries)


def classify(result: dict) -> tuple[str, list[str]]:
    errors = list(result.get("errors") or [])
    blocked = list(result.get("blocked") or [])
    status = result.get("status", "exception")
    replies = [str(reply) for reply in (result.get("replies") or [])]
    if status == "pass" and blocked:
        status = "blocked"
    if status == "pass" and any(text in reply for reply in replies[:1] for text in UNREGISTERED_MARKERS):
        status = "blocked"
        blocked.append("测试玩家未被识别为已注册: " + (replies[0] if replies else "")[:40])
    if any("write refused" in error or "not confined to a key" in error for error in errors):
        status = "refused"
    if status == "blocked" and not blocked:
        blocked.append(f"无有效回复: {result.get('reason') or 'no reply'}")
    return status, blocked + [error.strip()[-300:] for error in errors]


def first_line(text: str, width: int = 60) -> str:
    cleaned = re.sub(r"<@[^>]*>", "", text)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", readable(cleaned))  # markdown link -> its label
    cleaned = cleaned.replace("\r", " ").replace("\n", " ").strip()
    return cleaned[:width].replace("|", "｜")


def regex_phrases(help_text: str, entry: dict, help_name: str) -> list[str]:
    """The full command phrases a regex-matched entry (e.g. 灵庄) lists in its help text.

    Help lines look like ``- 灵庄存灵石 [金额]``; the bracketed argument is dropped so the
    command answers with its usage, which is what a player typing it without arguments gets.
    """
    phrases = []
    for raw in readable(help_text).splitlines():
        line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", raw.strip())
        line = re.sub(r"^(?:[-*>]\s*)+", "", line).strip()
        phrase = re.split(r"\s*[\[<（(]", line)[0].strip().strip("*").strip()
        if not phrase or phrase in (entry["command"], help_name) or " " in phrase:
            continue
        if any(pattern and re.search(pattern, phrase) for pattern in entry.get("patterns") or ()):
            if phrase not in phrases:
                phrases.append(phrase)
    return phrases


async def run_menu(probe, context, args, actor: str, inventory: list[dict]) -> dict:
    resolver = Resolver(inventory)
    by_feature: dict[str, list[dict]] = {}
    for entry in inventory:
        by_feature.setdefault(feature_of(entry["module"]), []).append(entry)
    scenes = ["group", "private"] if args.scene == "both" else [args.scene]
    started = time.time()

    async def send(text: str, number: int) -> dict:
        entry = resolver(text)
        if entry is None:
            return {"status": "unregistered", "replies": [], "errors": [], "blocked": [f"未找到匹配的已注册指令: {text}"]}
        return await probe.run_case(entry, "plain", number, input_text=text, actor=actor, timeout=args.timeout)

    async def fire(entry: dict | None, text: str, number: int) -> tuple[dict, int]:
        """Send once; when the game asks the player to wait, wait and send again.

        Two cases: a command on cooldown answers "还有 N 秒" and a command whose cooldown
        is under 1.5 s is dropped silently (cooldown.py). Both are normal for a player
        who sends the same command in two scenes back to back, so the retry is recorded
        and the final answer is what the report shows.
        """
        retries = 0
        result = {"status": "unregistered", "replies": [], "errors": [], "blocked": [f"未找到匹配的已注册指令: {text}"]}
        for attempt in range(4):
            if entry is not None:
                try:
                    result = await probe.run_case(entry, "plain", number + retries, input_text=text,
                                                  actor=actor, timeout=args.timeout)
                except BaseException as exc:  # a probe failure is recorded, never ends the menu run
                    result = {"status": "exception", "replies": [], "errors": [f"probe crashed: {exc!r}"], "blocked": []}
            status, notes = classify(result)
            if status in ("exception", "refused", "unregistered"):
                return result, retries
            replies = [str(reply) for reply in (result.get("replies") or [])]
            cooldown = _COOLDOWN.search("\n".join(replies))
            silent_drop = not replies and all(note.startswith("无有效回复") for note in notes)
            if not cooldown and not silent_drop:
                return result, retries
            if cooldown:
                wait = min(int(cooldown.group(1)), 30) + 0.5
            elif attempt:  # already waited once for a silent drop: something else is wrong
                return result, retries
            else:
                wait = SILENT_COOLDOWN_WAIT
            print(f"       冷却中，等待 {round(wait, 1)} 秒后重发 {text}", flush=True)
            await asyncio.sleep(wait)
            retries += 1
        return result, retries

    async def both(text: str, label: str) -> dict:
        out = {}
        for scene in scenes:
            probe.DEFAULT_SCENE = scene
            result, retries = await fire(resolver(text), text, int(time.time() * 1000) + 10 * len(out))
            status, notes = classify(result)
            if retries:
                notes.insert(0, f"冷却等待重发 {retries} 次后通过")
            replies = [str(reply) for reply in (result.get("replies") or [])]
            out[scene] = {"status": status, "replies": replies, "notes": notes[:3], "label": label}
            print(f"    {scene:7s} {status:9s} {label}", flush=True)
        return out

    # 1. The live menu against the list this mode must cover.
    probe.DEFAULT_SCENE = scenes[0]
    try:
        main = await send(MAIN_HELP, int(time.time() * 1000))
    except BaseException as exc:  # the menu run does not depend on the main help page
        main = {"status": "exception", "replies": [], "errors": [f"probe crashed: {exc!r}"], "blocked": []}
    live = parse_live_menu("\n".join(str(r) for r in (main.get("replies") or [])))
    main_help = {"status": main.get("status"), "replies": [str(r) for r in (main.get("replies") or [])]}
    if args.only:
        wanted = {name.strip() for name in args.only.split(",")}
        entries_to_run = [name for name in MENU_ENTRIES if name in wanted]
    else:
        entries_to_run = list(MENU_ENTRIES)

    # 2. Every entry: itself, then the commands its help text names.
    results, command_cache = [], {}
    number = int(time.time() * 1000)
    for help_name in entries_to_run:
        print(f"\n  {help_name}", flush=True)
        probe.DEFAULT_SCENE = scenes[0]
        help_out = await both(help_name, help_name)
        help_text = "\n".join(help_out[scenes[0]]["replies"])
        entry = resolver(help_name)
        feature = feature_of(entry["module"]) if entry else "?"
        commands = mentioned_commands(help_text, by_feature.get(feature, []))
        if args.limit:
            commands = commands[: args.limit]
        runs = []  # (text to send, the registered entry it belongs to)
        for command in commands:
            for text in (regex_phrases(help_text, command, help_name) or [command["command"]]) \
                    if command.get("patterns") else [command["command"]]:
                if (text, command["command"]) not in [(t, c["command"]) for t, c in runs]:
                    runs.append((text, command))
        rows = []
        for text, command in runs:
            key = (feature, text)
            for scene in scenes:
                cache_key = (scene,) + key
                if cache_key in command_cache:
                    row = dict(command_cache[cache_key], reused=True)
                else:
                    number += 1
                    probe.DEFAULT_SCENE = scene
                    result, retries = await fire(command, text, number)
                    status, notes = classify(result)
                    if retries:
                        notes.insert(0, f"冷却等待重发 {retries} 次后通过")
                    row = {"command": text, "scene": scene, "status": status,
                           "reply": first_line("\n".join(str(r) for r in (result.get("replies") or []))),
                           "notes": notes[:2], "reused": False}
                    command_cache[cache_key] = row
                    print(f"    {scene:7s} {status:9s} {text}", flush=True)
                rows.append(row)
        results.append({"entry": help_name, "feature": feature, "help": help_out, "commands": rows})

    elapsed = round(time.time() - started)
    for item in results:
        item["counts"] = Counter(row["status"] for row in item["commands"])
    summary = Counter()
    for item in results:
        for scene in scenes:
            summary[item["help"][scene]["status"]] += 1
    return {"menu_entries": list(MENU_ENTRIES), "live_menu": live, "scenes": scenes, "actor": actor,
            "elapsed_sec": elapsed, "results": results, "help_status": dict(summary),
            "main_help": main_help}


def write_menu_report(out: Path, data: dict, meta: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    scenes = data["scenes"]
    (out / "report.json").write_text(json.dumps({"meta": meta, **data}, ensure_ascii=False, indent=1), encoding="utf-8")
    with (out / "commands.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["帮助项", "模块", "场景", "指令", "状态", "首条回复", "说明"])
        for item in data["results"]:
            for row in item["commands"]:
                writer.writerow([item["entry"], item["feature"], SCENE_NAME.get(row["scene"], row["scene"]),
                                 row["command"], row["status"], row["reply"], "; ".join(row["notes"])])

    total_commands = sum(len(item["commands"]) for item in data["results"])
    all_rows = [row for item in data["results"] for row in item["commands"]]
    totals = Counter(row["status"] for row in all_rows)
    missing_live = [name for name in data["menu_entries"] if name not in data["live_menu"]]
    extra_live = [name for name in data["live_menu"] if name not in data["menu_entries"]]

    lines = ["# 帮助入口覆盖报告（修仙帮助 → 功能入口）", "",
             f"- 运行号: `{meta['run_id']}`   时间: {meta['started_at']}",
             f"- 被测代码: 提交 `{meta['commit'][:10]}`，未提交的插件文件 {meta['uncommitted_plugin_files']} 个",
             f"- 数据库: {meta['db_version']}   场景: {'、'.join(SCENE_NAME[s] for s in scenes)}   "
             f"用时: {data['elapsed_sec']} 秒   测试玩家: {data['actor']}",
             f"- 清单 {len(data['menu_entries'])} 项，本轮验证 {len(data['results'])} 项；执行指令 {total_commands} 行"
             + (f"（每个帮助项限 {meta['limit']} 条）" if meta.get("limit") else ""),
             "", "## 一、验证了哪些内容", "",
             "每个帮助项本身在以下场景各发一次；再执行该项帮助文本里提到的本模块指令（同一指令本轮只执行一次，"
             "被多个帮助项共用时结果复用）。`pass` = 有回复且无报错；业务拒绝也算 pass，回复摘要见明细。", "",
             "### 1. 线上菜单与清单的比对", ""]
    if data["live_menu"]:
        lines += [f"- 线上 `修仙帮助` 的功能入口共 {len(data['live_menu'])} 项。"]
    else:
        lines += ["- 未能从线上 `修仙帮助` 回复中解析出功能入口（回复被分页或格式变化），本轮按清单执行，比对未完成。"]
    lines += [f"- 清单有、线上菜单没有: {missing_live or '无'}",
              f"- 线上菜单有、清单没有: {extra_live or '无'}", ""]
    lines += ["### 2. 每个帮助项的验证结果", "", "| 帮助项 | 模块 | " + " | ".join(SCENE_NAME[s] for s in scenes)
              + " | 指令数 | 通过 / 阻塞 / 异常 / 拒绝 | 帮助回复摘要 |", "|---|---|" + "---|" * len(scenes) + "---|---|---|"]
    for item in data["results"]:
        counts = item["counts"]
        line = f"| `{item['entry']}` | {item['feature']} | "
        line += " | ".join(item["help"][s]["status"] for s in scenes) + f" | {len(item['commands'])} | "
        line += f"{counts.get('pass', 0)} / {counts.get('blocked', 0)} / {counts.get('exception', 0)} / {counts.get('refused', 0)} | "
        line += first_line("\n".join(item["help"][scenes[0]]["replies"]), 40) + " |"
        lines.append(line)
    lines += ["", f"帮助项本身的状态统计（按场景计）: {data['help_status']}", "",
              "## 二、每个帮助项下的指令明细", "",
              "完整清单见 `commands.csv`。下面只列出未通过的指令。", ""]
    for item in data["results"]:
        bad = [row for row in item["commands"] if row["status"] != "pass"]
        if not bad:
            lines += [f"### `{item['entry']}`（{item['feature']}）", "", "全部通过。", ""]
            continue
        lines += [f"### `{item['entry']}`（{item['feature']}）", "",
                  "| 场景 | 指令 | 状态 | 首条回复 | 说明 |", "|---|---|---|---|---|"]
        for row in bad:
            lines.append(f"| {SCENE_NAME.get(row['scene'], row['scene'])} | `{row['command']}` | {row['status']} | "
                         f"{row['reply']} | {'；'.join(n[:80] for n in row['notes']).replace('|', '｜')} |")
        lines.append("")
    lines += ["## 三、涉及哪些表", "",
              "本次未度量写表覆盖（写审计触发器尚未启用，它要对本机库执行 DDL，需确认后启用）。", "",
              "## 四、发现了哪些问题", ""]
    problems = []
    for item in data["results"]:
        for scene in scenes:
            if item["help"][scene]["status"] != "pass":
                problems.append(f"帮助项 `{item['entry']}` 在{SCENE_NAME[scene]}场景为 {item['help'][scene]['status']}"
                                + (f": {item['help'][scene]['notes'][0][:120]}" if item["help"][scene]["notes"] else ""))
        for row in item["commands"]:
            if row["status"] in ("exception", "refused", "unregistered"):
                problems.append(f"`{item['entry']}` → {SCENE_NAME.get(row['scene'], row['scene'])} `{row['command']}` "
                                f"{row['status']}: {row['notes'][0][:160] if row['notes'] else row['reply']}")
    problems = list(dict.fromkeys(problems))
    if not problems:
        lines.append("未发现异常；被阻塞（blocked）的指令多为需要前置条件或管理权限，见明细。")
    lines += [f"- {text}" for text in problems]
    lines += ["", "## 五、需要怎么做、是否已解决", ""]
    lines += (["- 异常（exception）/ 拒绝（refused）: 按 `report.json` 的 notes 与 `commands.csv` 定位修复后重跑；**是否已解决: 否**"]
              if problems else ["- 无。"])
    lines += ["- 阻塞（blocked）: 阅读回复摘要，确认是否为合理的前置条件或权限限制；不合理的按业务失败契约补 reason。",
              "- 复跑单项: `bash scripts/e2e/e2e.sh menu --only 帮助项1,帮助项2 [--limit N] [--scene both]`。", ""]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
