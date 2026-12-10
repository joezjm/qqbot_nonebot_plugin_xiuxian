import json
import os
from tests import mysql_client
import unittest
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from PIL import Image

import tests.test_void_realm_commands as fixtures
from nonebot_plugin_xiuxian_2.features.void_realm.route_map import project_route_map
from nonebot_plugin_xiuxian_2.features.void_realm.route_image import RouteImageRenderer, WIDTH, HEIGHT, positions
from nonebot_plugin_xiuxian_2.features.void_realm.run import new_run, transition
from nonebot_plugin_xiuxian_2.features.void_realm.schemas import Rejection
from nonebot_plugin_xiuxian_2.paths import get_paths


class ProjectionTests(unittest.TestCase):
    def test_malformed_topology_is_rejected_instead_of_drawing_invented_edges(self):
        run, _ = new_run("malformed", "owner", "seed")
        for mutation in ("duplicate_side", "extra_depth", "missing_branch"):
            broken = deepcopy(run)
            if mutation == "duplicate_side":
                broken.map["1"][2]["side"] = "left"
            elif mutation == "extra_depth":
                broken.map["1"][0]["depth"] = 8
            else:
                broken.map["1"].pop(2)
            with self.assertRaises(Rejection) as caught:
                project_route_map(broken)
            self.assertEqual(caught.exception.reason, "route_map_invalid")

    def test_full_real_map_forks_returns_risk_and_single_common_boss(self):
        run, _ = new_run("topology", "onebot:bot:fixture", "seed")
        before = run.to_dict()
        view = project_route_map(run)
        self.assertEqual(run.to_dict(), before)
        self.assertEqual({n["id"] for n in view["nodes"]}, {n["id"] for n in run.map["1"]})
        self.assertEqual(len(view["nodes"]), 28)
        self.assertEqual(view["anchor"], "start")
        self.assertEqual(sum(n["kind"] == "stage_boss" for n in view["nodes"]), 1)
        edges = set(view["edges"])
        for route in ("A", "B"):
            for depth in (2, 6):
                for side in ("left", "right"):
                    self.assertIn((f"s1/{route}/{depth - 1}/", f"s1/{route}/{depth}/{side}"), edges)
                    self.assertIn((f"s1/{route}/{depth}/{side}", f"s1/{route}/{depth + 1}/"), edges)
        for route in ("A", "B", "C"):
            self.assertIn((f"s1/{route}/7/", "s1/common/8"), edges)
        self.assertIn(("s1/common/8", "s1/common/9"), edges)
        self.assertIn(("s1/common/9", "s1/common/10"), edges)
        self.assertEqual([n["kind"] for n in view["nodes"] if n["route"] == "C" and n["depth"] in (5, 6, 7)], ["risk_elite", "risk_elite", "route_boss"])

    def test_branch_and_evidence_do_not_guess_missing_history_from_depth(self):
        run, _ = new_run("evidence", "owner", "seed")
        run, _ = transition(run, "route", {"route": "A"})
        run.depth, run.phase = 6, "branch"
        run.history = [{"node": "s1/A/1/", "stage": 1, "outcome": "won"}, {"node": "s1/A/3/", "stage": 1, "outcome": "skipped"}]
        run.branches["1/A/2"] = "right"
        view = project_route_map(run)
        states = {n["id"]: n["state"] for n in view["nodes"]}
        self.assertEqual(view["fork"], ["s1/A/6/left", "s1/A/6/right"])
        self.assertEqual(states["s1/A/1/"], "done")
        self.assertEqual(states["s1/A/3/"], "skipped")
        self.assertEqual(states["s1/A/4/"], "unknown")
        self.assertEqual(states["s1/A/2/left"], "unreachable")
        self.assertEqual(states["s1/B/6/left"], "unreachable")
        self.assertEqual(states["s1/common/10"], "future")
        run, _ = transition(run, "branch", {"side": "right"})
        view = project_route_map(run)
        self.assertEqual(view["anchor"], "s1/A/6/right")
        self.assertEqual(next(n["state"] for n in view["nodes"] if n["id"] == "s1/A/6/left"), "unreachable")

    def test_all_active_phases_anchor_real_node_and_stage_change_uses_current_map(self):
        run, _ = new_run("positions", "owner", "seed")
        run, _ = transition(run, "route", {"route": "C"})
        for depth, phase in ((1, "reward"), (2, "event"), (3, "shop"), (5, "battle"), (10, "boss_regroup")):
            run.depth, run.phase = depth, phase
            view = project_route_map(run)
            self.assertEqual(view["anchor"], run.node["id"])
            self.assertEqual(sum(n["state"] == "current" for n in view["nodes"]), 1)
        run.stage, run.depth, run.phase = 2, 1, "route"
        view = project_route_map(run)
        self.assertEqual(view["anchor"], "start")
        self.assertTrue(all(n["id"].startswith("s2/") for n in view["nodes"]))


    def test_real_images_formats_positions_font_and_bounded_cache(self):
        font = Path(os.environ.get("VOID_ROUTE_TEST_FONT", get_paths().data / "font/SarasaMonoSC-Bold.ttf"))
        if not font.is_file():
            self.skipTest("trusted data font is not installed in this fixture")
        ticks = [0]
        renderer = RouteImageRenderer(max_entries=2, max_bytes=16 * 1024 * 1024, ttl=10, clock=lambda: ticks[0])
        artifacts = os.environ.get("VOID_ROUTE_ARTIFACT_DIR")
        for index, img_type in enumerate(("jpeg", "webp", "jpeg")):
            run, _ = new_run("image-" + str(index), "owner", "image-seed-" + str(index))
            if index:
                run, _ = transition(run, "route", {"route": "A"})
                run.depth, run.phase = 6, "branch"
                run.branches["1/A/2"] = "left"
                run.history = [{"node": "s1/A/1/", "stage": 1, "outcome": "won"}, {"node": "s1/A/3/", "stage": 1, "outcome": "skipped"}]
            if index == 2:
                run.depth, run.phase = 10, "node"
                run, _ = transition(run, "enter")
                run.battle.turn = 6
                run.actor.base["speed"] = 999
                run.battle.start_turn()
                run, _ = transition(run, "act", {"op": "retreat"})
                self.assertEqual(run.phase, "boss_regroup")
            view = project_route_map(run)
            content, extension = renderer.render(view, font, img_type)
            picture = Image.open(BytesIO(content))
            self.assertEqual(picture.size, (WIDTH, HEIGHT))
            self.assertEqual(picture.format, img_type.upper())
            self.assertLess(len(content), 2 * 1024 * 1024)
            self.assertLessEqual(len(renderer.cache), 2)
            self.assertLessEqual(renderer.cache_bytes, renderer.max_bytes)
            self.assertGreater(picture.convert("L").getextrema()[1] - picture.convert("L").getextrema()[0], 150)
            coords = positions(view)
            self.assertEqual(len(coords), len(set(coords.values())))
            self.assertEqual(view, project_route_map(run))
            if artifacts:
                target = Path(artifacts)
                target.mkdir(parents=True, exist_ok=True)
                (target / f"route-{index}.{extension}").write_bytes(content)
                if index == 1:
                    picture.resize((390, round(HEIGHT * 390 / WIDTH))).save(target / "route-mobile.jpeg", quality=85)
                    picture.convert("L").save(target / "route-gray.jpeg", quality=85)
        run.stage, run.depth, run.phase = 2, 1, "route"
        renderer.render(project_route_map(run), font)
        self.assertFalse(any(k[0] == run.id and k[1] == 1 for k in renderer.cache))
        ticks[0] = 11
        renderer.render(project_route_map(run), font)
        self.assertEqual(len(renderer.cache), 1)
        renderer.evict_run(run.id)
        self.assertEqual(renderer.cache_bytes, 0)
        renderer = RouteImageRenderer(max_bytes=1)
        original_save = Image.Image.save
        def unsupported_webp(picture, output, format=None, **kwargs):
            if format == "WEBP":
                raise OSError("fixture webp unavailable")
            return original_save(picture, output, format=format, **kwargs)
        with patch.object(Image.Image, "save", unsupported_webp):
            content, extension = renderer.render(project_route_map(run), font, "webp")
        self.assertEqual(extension, "jpeg")
        self.assertEqual(Image.open(BytesIO(content)).format, "JPEG")
        self.assertEqual(renderer.cache_bytes, 0)


