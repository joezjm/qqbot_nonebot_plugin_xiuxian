from __future__ import annotations

import asyncio
import random
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import nonebot

nonebot.init()

import nonebot_plugin_xiuxian_2.features.rift.presentation.rift_commands as rift_module
import nonebot_plugin_xiuxian_2.features.rift.presentation.riftmake as riftmake
from nonebot_plugin_xiuxian_2.features.rift import jsondata
from nonebot_plugin_xiuxian_2.features.rift.transaction_service import (
    RiftEntryService,
)
from tests.test_db_backend import db_backend


def test_rift_world_lifecycle_is_application_owned_and_entry_reader_is_lazy():
    assert not hasattr(rift_module, "_rift_entry_service_instance")
    assert jsondata._rift_entry_reader_instance is None


def test_rift_entry_reader_uses_feature_projection_before_legacy_json():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/rift/jsondata.py'
    ).read_text(encoding="utf-8")
    assert "RiftEntrySqlRepository" in source
    assert "RiftEntryService" not in source


def test_rift_entry_reader_falls_back_to_legacy_json_when_projection_is_empty():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        player_dir = root / "u"
        player_dir.mkdir()
        expected = {"name": "legacy", "time": 60}
        (player_dir / "riftinfo.json").write_text(
            jsondata.json.dumps(expected), encoding="utf-8"
        )
        reader = type("Reader", (), {"read_entry": lambda self, user_id, active_only=False: None})()
        with patch.object(jsondata, "PLAYERSDATA", root), patch.object(
            jsondata, "_rift_entry_reader_instance", reader
        ):
            assert jsondata.read_rift_data("u") == expected


def test_rift_make_uses_lazy_feature_owned_economy_writer():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/rift/presentation/riftmake.py'
    ).read_text(encoding="utf-8")
    assert "_economy_application_instance = None" in source
    assert "def _economy_application(" in source
    assert "PlayerEconomyApplication" in source
    assert ".grant_experience(" in source
    assert ".grant_stone(" in source
    assert "XiuxianDateManage" not in source
    assert ".update_exp(" not in source
    assert ".update_ls(" not in source


def test_rift_boss_compatibility_adapter_persists_through_economy_application():
    class Resolver:
        async def roll(self, *_args, **kwargs):
            assert kwargs["battle_mode"] == 2
            return SimpleNamespace(
                battle_result="battle",
                message="victory",
                outcome={"delta": {"exp": 7, "stone": 11}},
                victory=True,
            )

    class Economy:
        def __init__(self):
            self.experience = []
            self.stones = []

        def grant_experience(self, *args, **kwargs):
            self.experience.append((args, kwargs))

        def grant_stone(self, *args, **kwargs):
            self.stones.append((args, kwargs))

    async def run():
        economy = Economy()
        with patch.object(riftmake, "_boss_battle_resolver", return_value=Resolver()), patch.object(
            riftmake, "_economy_application", return_value=economy
        ):
            result = await riftmake.get_boss_battle_info(
                {"user_id": "u", "exp": 100}, 2, "bot", persist=True
            )
        assert result == ("battle", "victory")
        assert economy.experience == [
            (("u", 7), {"max_exp": 107, "expected_exp": 100})
        ]
        assert economy.stones == [(("u", 11), {})]

    asyncio.run(run())


def test_rift_entry_handlers_use_feature_application():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/rift/presentation/rift_commands.py'
    ).read_text(encoding="utf-8")
    start = source.index("async def _(bot: Bot", source.index("@explore_rift.handle"))
    end = source.index("async def use_rift_explore", start)
    handler = source[start:end]
    assert "rift_application.enter(" in handler
    assert "_rift_entry_service().enter(" not in handler


def test_rift_settlement_reads_cooldown_through_feature_projection():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/rift/presentation/rift_commands.py'
    ).read_text(encoding="utf-8")
    assert "rift_application.read_cooldown(" in source
    assert "get_user_cd(" not in source
    assert "XiuxianDateManage" not in source


class RiftEntryServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = self.root / "game.db"
        with db_backend.transaction(self.db) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.executemany(
                "INSERT INTO user_xiuxian(user_id) VALUES(%s)",
                [("u",), ("v",)],
            )
            conn.execute(
                "SELECT 1"

            )
            conn.executemany(
                "INSERT INTO user_cd(user_id,type) VALUES(%s,0)",
                [("u",), ("v",)],
            )
            conn.execute(
                "SELECT 1"


            )
            conn.executemany(
                "INSERT INTO back(user_id,goods_id,goods_num,bind_num) "
                "VALUES(%s,7,1,1)",
                [("u",), ("v",)],
            )
        self.service = RiftEntryService(self.db)

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def plan(name="东玄域"):
        return {
            "name": name,
            "rank": 1,
            "time": 60,
            "target_nodes": [
                {
                    "realm": "东胜神洲",
                    "heaven": "第一重天",
                    "node_id": "trial-1",
                    "node_name": "问心台",
                    "node_type": "试炼",
                }
            ],
            "target_realm": "东胜神洲",
            "target_heaven": "第一重天",
            "target_node_id": "trial-1",
            "target_node_name": "问心台",
        }

    def generate(self, operation_id="generation-1", plan=None):
        result = self.service.generate(
            operation_id,
            "global",
            plan or self.plan(),
        )
        self.assertTrue(result.succeeded)
        self.assertIsNotNone(result.state)
        return result.state

    def enter(
        self,
        operation_id,
        user_id,
        state,
        ticket_id=0,
        *,
        stamina_cost=0,
        expected_stamina=None,
    ):
        return self.service.enter(
            operation_id,
            user_id,
            "global",
            state.rift_data,
            state.rift_data["time"],
            ticket_id,
            expected_generation_id=state.generation_id,
            expected_revision=state.revision,
            stamina_cost=stamina_cost,
            expected_stamina=expected_stamina,
        )


if __name__ == "__main__":
    unittest.main()
