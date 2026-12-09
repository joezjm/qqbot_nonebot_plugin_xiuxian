from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.player_reasons import REASONS, reason_text
from nonebot_plugin_xiuxian_2.features.bank.application import BankApplication
from nonebot_plugin_xiuxian_2.features.bank.command_replies import render_bank_reply
from nonebot_plugin_xiuxian_2.features.bank.migrations import apply_bank_accounts
from nonebot_plugin_xiuxian_2.features.sect.creation_repository import SectCreationSqlRepository
from nonebot_plugin_xiuxian_2.features.sect.migrations import apply_sect_operations
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard import failure_reply, result_failure
from nonebot_plugin_xiuxian_2.features.admin_asset.application import AdminAssetApplication
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import apply_admin_stone_adjustment
from nonebot_plugin_xiuxian_2.features.activity_reward.boss_rank_claim_repository import ActivityBossRankClaimRepository
from nonebot_plugin_xiuxian_2.features.activity_reward.boss_rank_claim_application import ActivityBossRankClaimApplication
from nonebot_plugin_xiuxian_2.features.activity_reward.boss_milestone_claim_repository import ActivityBossMilestoneClaimRepository
from nonebot_plugin_xiuxian_2.features.activity_reward.boss_milestone_claim_application import ActivityBossMilestoneClaimApplication
from nonebot_plugin_xiuxian_2.features.activity import activity_boss
from tests import test_accessory_upgrade_application as _accessory


class AccessoryMaterialReasonTests(unittest.TestCase):
    setUp = _accessory.AccessoryUpgradeApplicationTests.setUp
    tearDown = _accessory.AccessoryUpgradeApplicationTests.tearDown
    state = _accessory.AccessoryUpgradeApplicationTests.state

    def assert_material_reason(self, bag, uids, reason, *, repository=True):
        with mysql_client.connect(self.player) as conn:
            conn.execute("UPDATE player_accessory SET bag=? WHERE user_id='u'", (json.dumps(bag),))
        equipped, bag = self.state()
        result = self.application.upgrade("reason", "u", "戒指", equipped, bag, uids)
        self.assertEqual(result.reason, reason)
        message = result_failure("饰品升品", result)
        self.assertIn(reason_text(reason), message)
        self.assertNotIn("或", message)
        self.assertNotIn("定位号", message)
        if repository:
            stored = self.application.repository.upgrade("reason", "u", "戒指", equipped, bag, uids, self.main)
            self.assertEqual((stored.status, stored.reason), (result.status, result.reason))
        self.assertEqual(self.state(), (equipped, bag))
        with mysql_client.connect(self.game) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM accessory_transaction_operations").fetchone()[0], 0)


class SectCreationRollbackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "game.db"
        with mysql_client.connect(self.database) as conn:
            conn.executescript(
                "SELECT 1"


            )
        with DatabaseUnitOfWork(self.database) as uow:
            apply_sect_operations(uow)
        self.repository = SectCreationSqlRepository(self.database)

    def snapshot(self):
        with mysql_client.connect(self.database) as conn:
            return tuple(conn.iterdump())

    def assert_rejected_without_changes(self):
        before = self.snapshot()
        with self.assertRaises(DomainError) as caught:
            self.repository.create("create", "u", "test-sect", 300, 0)
        self.assertEqual(caught.exception.code, "sect_member_write_rejected")
        self.assertIn("成员记录", failure_reply("创建宗门", caught.exception))
        self.assertEqual(self.snapshot(), before)


class FinalReplyTests(unittest.TestCase):
    def test_unexplained_fresh_rejection_is_never_labeled_as_legacy(self):
        with patch("nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard.report_exception", return_value="unmapped") as report:
            self.assertEqual(result_failure("操作", {"status": "state_changed"}), "unmapped")
        self.assertIn("state_changed", str(report.call_args.args[1]))
        self.assertNotIn("state_changed", REASONS)

    def test_legacy_evidence_and_specific_reason_have_distinct_replies(self):
        legacy = result_failure("操作", {"status": "state_changed", "reason": "legacy_rejection"})
        current = result_failure("操作", {"status": "state_changed", "reason": "exp_changed", "subject": "target"})
        self.assertIn("旧请求回执", legacy)
        self.assertIn("目标方", current)
        self.assertIn("修为", current)
        self.assertNotIn("邀请", current)

    def test_write_rejections_do_not_expose_implementation_or_guess_causes(self):
        for code, message in REASONS.items():
            if code.endswith("write_rejected"):
                with self.subTest(reason=code):
                    self.assertTrue(message.strip())
                    self.assertNotIn("行数", message)
                    self.assertNotIn("SQL", message)
                    self.assertNotIn("定位号", message)
                    self.assertNotIn(code, message)
                    self.assertEqual(
                        f"操作：{message}",
                        result_failure("操作", {"status": "state_changed", "reason": code}),
                    )

    def test_known_write_rejections_preserve_the_failed_stage_and_subject(self):
        stages = {
            "sect_weekly_progress_goal": "同门勤务周常进度没有记入",
            "sect_weekly_progress_settlement": "周常进度记账未完成",
            "dungeon_purchase_stone": "扣除灵石未能保存",
            "dungeon_purchase_inventory": "物品入库未能保存",
            "dungeon_purchase_receipt": "回执未能完整保存",
            "work_abort_cleanup_cooldown": "冷却清理保存失败",
            "work_abort_cleanup_offer_snapshot": "列表清理保存失败",
            "work_abort_cleanup_receipt": "回执保存失败",
            "boss_battle_stamina": "体力与角色状态未完整保存",
            "boss_battle_cooldown": "冷却记录未保存",
            "boss_battle_daily": "今日次数或收益未保存",
            "boss_battle_integral": "积分未保存",
            "boss_battle_inventory": "掉落物未完整入库",
            "boss_battle_state": "血量状态未保存",
            "boss_battle_statistics": "讨伐统计未保存",
            "boss_battle_tasks": "任务进度未保存",
            "boss_battle_activity_state": "活动首领血量未保存",
            "boss_battle_activity_damage": "活动首领伤害记录未保存",
            "boss_battle_activity_log": "活动首领讨伐记录未保存",
            "boss_battle_activity_milestone": "活动首领里程碑未保存",
            "boss_battle_receipt": "结算回执未保存",
            "guishi_immediate_match": "撮合请求保存失败",
            "partner_invite_create": "邀请保存失败",
            "partner_invite_expiry": "邀请过期状态保存失败",
            "partner_invite_resolve": "邀请处理状态保存失败",
            "partner_cultivation_user": "角色修为保存失败",
            "partner_cultivation_usage": "次数保存失败",
            "partner_cultivation_statistics": "统计保存失败",
            "partner_cultivation_invite": "邀请状态保存失败",
            "partner_cultivation_receipt": "结算回执保存失败",
            "accessory_affix_state": "词条状态保存失败",
            "accessory_affix_receipt": "词条操作回执保存失败",
            "accessory_wash_stone": "洗练石扣除未能保存",
            "accessory_wash_state": "洗练状态保存失败",
            "accessory_wash_receipt": "洗练操作回执保存失败",
            "accessory_decompose_stone": "分解所得洗练石未能保存",
            "accessory_decompose_state": "分解状态保存失败",
            "accessory_decompose_receipt": "分解操作回执保存失败",
        }
        for stage, phrase in stages.items():
            code = stage + "_write_rejected"
            with self.subTest(reason=code):
                reply = result_failure("操作", {"status": "state_changed", "reason": code, "subject": "actor"})
                self.assertIn(phrase, reply)
                self.assertTrue(reply.startswith("操作：发起方，"))
                self.assertNotIn("数据已变化", reply)
                self.assertNotIn("未知错误", reply)


class BankReasonChainTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "game.db"
        with mysql_client.connect(self.database) as conn:
            conn.executescript("SELECT 1")
        with DatabaseUnitOfWork(self.database) as uow:
            apply_bank_accounts(uow)
            apply_platform_schema(uow)
            uow.execute("INSERT INTO bank_accounts(user_id,saved_stone,bank_level,updated_at) VALUES('u',100,'1','before')")
        self.application = BankApplication(self.database)

    def assert_chain(self, method, reason, **changes):
        request = dict(operation_id=method + reason, user_id="u", expected_saved_stone=100, expected_saved_at="before", bank_level="1", interest=0, settled_at="after")
        if method in {"deposit", "withdraw"}:
            request["amount"] = 10
        if method == "deposit":
            request["save_limit"] = 1000
        request.update(changes)
        first = getattr(self.application, method)(**request)
        replay = getattr(self.application, method)(**request)
        self.assertEqual((first.code, first.data["reason"]), ("state_changed", reason))
        self.assertEqual(replay.data, first.data)
        self.assertTrue(replay.replayed)
        self.assertEqual(first.message, reason_text(reason))
        self.assertEqual(render_bank_reply(first.data, {}), reason_text(reason))
        with mysql_client.connect(self.database) as conn:
            self.assertEqual(conn.execute("SELECT stone FROM user_xiuxian").fetchone(), (1000,))
            self.assertEqual(conn.execute("SELECT saved_stone,bank_level,updated_at FROM bank_accounts").fetchone(), (100, "1", "before"))
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM bank_account_operations").fetchone(), (0,))


