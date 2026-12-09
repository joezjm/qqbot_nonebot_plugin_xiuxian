from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import ast
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.core.numeric import bind_sqlite_param
from nonebot_plugin_xiuxian_2.features.arena.migrations import apply_arena_state
from nonebot_plugin_xiuxian_2.features.arena.state_application import ArenaStateApplication
from nonebot_plugin_xiuxian_2.features.training.migrations import apply_training_state
from tests import mixed_arena_training_fixture as fixture
from tests.test_mixed_player_projection_fixture import manifest as base_manifest


def manifest():
    saved = base_manifest()
    arena = {"score": 1000, "rank": "青铜", "honor_points": 50,
             "total_honor_earned": 70, "position": 0, "base": 100,
             "bonus": 0, "total": 100, "cap": 12, "remaining": 5, "buys": 2}
    training = {"top": [{"user_id": str(index), "name": f"Name{index}", "value": 100 - index}
                         for index in range(50)],
                "actors": {actor: {"value": 20, "total": 8190, "rank": 100}
                           for actor in saved["actors"]}}
    saved["arena_training"] = {"oracle": {
        "arena": {actor: dict(arena) for actor in saved["actors"]},
        "training": {field: deepcopy(training) for field in ("completed", "points")}}}
    return saved


def reply(request):
    expected, key = request["expected_arena_training"], request["key"]
    if key.startswith("training_"):
        from nonebot_plugin_xiuxian_2.core.number_format import number_to
        label, unit = (("历练完成次数", "次") if expected["field"] == "completed" else ("历练积分", "点"))
        return ("\n".join(f"第{index}位 | {row['name']} | {number_to(row['value'])}"
                          for index, row in enumerate(expected["top"], 1))
                + f"\n公共榜单快照截至 2026-11-27\n你的名次：第{expected['rank']}名 / 共{expected['total']}人"
                  f"（{label} {number_to(expected['value'])}{unit}）")
    if key == "arena_info":
        return (f"**竞技场信息**\n当前积分\n> {expected['score']}\n当前段位\n> {expected['rank']}\n"
                f"今日挑战\n> {expected['remaining']}/{expected['cap']}次\n今日购买\n> {expected['buys']}/3次\n")
    return (f"**我的荣誉**\n当前段位\n> {expected['rank']}\n当前排名\n> 第{expected['position']}名\n"
            f"当前荣誉值\n> {expected['honor_points']}点\n累计获得荣誉值\n> {expected['total_honor_earned']}点\n"
            f"基础奖励\n> {expected['base']}点\n排名奖励\n> {expected['bonus']}点\n总计\n> {expected['total']}点\n"
            "【最近荣誉结算】")


class ArenaTrainingPlanTests(unittest.TestCase):
    def test_frozen_phases_keep_live_writer_profiles_and_replace_only_relation_slots(self):
        saved, numbers = manifest(), set()
        for phase, spec in enumerate(fixture.phase_specs()):
            base = fixture.player.request_plan(saved, spec["mode"], 128, phase)
            plan = fixture.request_plan(saved, spec["mode"], 128, phase)
            self.assertEqual(plan, fixture.request_plan(saved, spec["mode"], 128, phase))
            self.assertEqual(128, len(plan))
            current = {row["number"] for row in plan}
            self.assertEqual(128, len(current))
            self.assertFalse(numbers & current)
            numbers |= current
            counts = Counter(row["key"] for row in plan)
            self.assertEqual(56, counts["profile_info"])
            self.assertEqual(0 if phase == 0 else 32, counts["stone_training"])
            for key, *_ in fixture.COMMANDS:
                self.assertEqual(18 if phase == 0 else 10, counts[key])
            targets = [row for row in plan if "expected_arena_training" in row]
            self.assertFalse({row["actor"] for row in targets}
                             & set(saved["groups"]["preserved_background"]))
            for old, new in zip(base, plan):
                if old["key"] in {"profile_info", "stone_training"}:
                    self.assertEqual(old, new)
            self.assertGreater(len({row["actor"] for row in plan}), 56)

    def test_target_command_names_are_real_primary_matchers(self):
        root = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2'
        names = []
        for feature in ("arena", "training"):
            tree = ast.parse((root / f"features/{feature}/presentation/{feature}_commands.py").read_text(encoding="utf-8"))
            names += [node.args[0].value for node in ast.walk(tree)
                      if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                      and node.func.id == "on_command" and node.args
                      and isinstance(node.args[0], ast.Constant)]
        for _, command, _ in fixture.COMMANDS:
            self.assertEqual(1, names.count(command), command)

    def test_invalid_phase_count_is_rejected_before_dispatch(self):
        for mode, count, phase in (("pure", 160, 0), ("mixed", 128, 0), ("pure", 128, 3)):
            with self.subTest(mode=mode, count=count, phase=phase), self.assertRaises(ValueError):
                fixture.request_plan(manifest(), mode, count, phase)

    def test_exact_reply_oracle_rejects_wrong_values_missing_rows_and_normalizes_newlines(self):
        plan = fixture.request_plan(manifest(), "pure", 128, 0)
        for request in [row for row in plan if "expected_arena_training" in row][:4]:
            text = reply(request)
            for newline in ("\n", "\r", "\r\n"):
                self.assertEqual("success", fixture.classify_result(request, {
                    "replies": [text.replace("\n", newline)]})["outcome"])
            damaged = deepcopy(request)
            expected = damaged["expected_arena_training"]
            field = ("value" if request["key"].startswith("training_") else
                     "score" if request["key"] == "arena_info" else "position")
            expected[field] += 1
            self.assertEqual("unclassified", fixture.classify_result(damaged, {"replies": [text]})["outcome"])
            self.assertEqual("exception", fixture.classify_result(request, {
                "errors": ["injected"], "replies": [text]})["outcome"])
            self.assertEqual("boundary", fixture.classify_result(request, {
                "blocked": ["outside"], "replies": [text]})["outcome"])
        request = next(row for row in plan if row["key"] == "training_rank")
        text = reply(request)
        self.assertEqual("unclassified", fixture.classify_result(request, {
            "replies": [text.replace("Name3", "WrongName")]})["outcome"])
        lines = text.splitlines()
        lines[0], lines[1] = lines[1], lines[0]
        self.assertEqual("unclassified", fixture.classify_result(request, {
            "replies": ["\n".join(lines)]})["outcome"])


class ArenaTrainingPopulationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.paths = SimpleNamespace(game_db=root / "game.db", player_db=root / "player.db")
        with fixture.shared._uow(self.paths.game_db) as uow:
            uow.execute("DELETE FROM arena")
            uow.executemany("INSERT INTO user_xiuxian VALUES(?,?)",
                            ((str(index), f"User{index}") for index in range(1, 1005)))
            uow.execute("DELETE FROM arena")
        with fixture.shared._uow(self.paths.player_db) as uow:
            apply_arena_state(uow)
            apply_training_state(uow)
            uow.executemany("INSERT INTO arena(user_id,score,rank,honor_points,total_honor_earned,"
                            "daily_extra_challenges,daily_challenge_buys,daily_challenges_used) "
                            "VALUES(?,?,'青铜',50,70,2,2,7)",
                            ((str(index), 5000 - index // 2) for index in range(1, 1005)))
            uow.executemany("INSERT INTO training(user_id,completed,points) VALUES(?,?,?)",
                            ((str(index), 1004 - index, bind_sqlite_param(10**40 + index, exact=True))
                             for index in range(1, 1005)))


