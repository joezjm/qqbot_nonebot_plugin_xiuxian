from __future__ import annotations

from pathlib import Path
import unittest
from unittest.mock import patch

from scripts.check_full_refactor_progress import _parse_source, _retry_actions_include, _slice_status, _walk


class RefactorProgressTests(unittest.TestCase):
    def test_retry_action_check_requires_members_and_allows_additional_actions(self):
        source = 'self.retry_started_actions = frozenset({"new", "claim_sign", "claim_collect_phrase"})'
        self.assertTrue(_retry_actions_include(source, "claim_collect_phrase", "claim_sign"))
        self.assertFalse(_retry_actions_include(source, "claim_collect_phrase", "claim_point_shop_item"))
        self.assertFalse(_retry_actions_include('note = "claim_sign"', "claim_sign"))

    def test_progress_ast_cache_reuses_immutable_source_traversals(self) -> None:
        _parse_source.cache_clear()
        _walk.cache_clear()

        source = "value = 1\n"
        tree = _parse_source(source)
        self.assertIs(tree, _parse_source(source))
        self.assertIs(_walk(tree), _walk(tree))
        self.assertEqual(1, _parse_source.cache_info().misses)
        self.assertEqual(1, _parse_source.cache_info().hits)
        self.assertEqual(1, _walk.cache_info().misses)
        self.assertEqual(1, _walk.cache_info().hits)

    def test_progress_report_tracks_interactive_command_ownership(self) -> None:
        interactive = _slice_status()["interactive"]
        self.assertTrue(interactive["static_commands_remain_message_only"])
        self.assertTrue(interactive["effectful_commands_use_interactive_application"])
        self.assertTrue(interactive["application_and_repository_own_reward_effects"])
        self.assertTrue(interactive["startup_migration_manifest_and_service_registered"])
        self.assertTrue(interactive["exp_application_replay_and_asset_effect_tested"])
        self.assertTrue(interactive["legacy_fortune_suppression_has_migrated_matcher"])

    def test_progress_report_tracks_bounded_unique_nearby_display(self) -> None:
        mapping = _slice_status()["map"]
        self.assertTrue(mapping["nearby_display_feature_owned"])
        self.assertTrue(mapping["nearby_display_unique_uid_seek_and_first_pair"])
        self.assertTrue(mapping["nearby_display_bounded_short_read_only"])
        self.assertTrue(mapping["nearby_display_fair_sample_and_legacy_small_order"])
        self.assertTrue(mapping["nearby_display_full_list_and_unbounded_seen_disabled"])


    def test_progress_report_tracks_tianti_frozen_display_owners(self) -> None:
        tianti = _slice_status()["tianti"]
        self.assertTrue(tianti["frozen_display_commands_registered"])
        self.assertTrue(tianti["frozen_dynamic_profile_commands_use_feature_reader"])
        self.assertTrue(tianti["my_tianti_display_uses_feature_presentation"])
        self.assertTrue(tianti["my_qiaoxue_display_uses_feature_reader_and_static_catalog"])
        self.assertTrue(tianti["my_qiaoxue_display_uses_feature_presentation"])
        self.assertTrue(tianti["frozen_static_commands_remain_message_only"])

    def test_progress_report_tracks_single_named_map_target(self) -> None:
        mapping = _slice_status()["map"]
        self.assertTrue(mapping["named_nearby_target_feature_owned"])
        self.assertTrue(mapping["named_nearby_target_single_row_read_only"])
        self.assertTrue(mapping["named_nearby_self_and_empty_semantics_preserved"])
        self.assertTrue(mapping["named_nearby_full_list_disabled"])

    def test_progress_report_tracks_bounded_random_dongfu_selection(self) -> None:
        dongfu = _slice_status()["dongfu"]
        self.assertTrue(dongfu["random_target_feature_owned"])
        self.assertTrue(dongfu["random_target_bounded_short_read_only"])
        self.assertTrue(dongfu["random_target_fair_cooperative_fail_closed"])
        self.assertTrue(dongfu["legacy_random_target_full_list_disabled"])

    def test_progress_report_tracks_single_named_dongfu_target(self) -> None:
        dongfu = _slice_status()["dongfu"]
        self.assertTrue(dongfu["named_target_feature_owned"])
        self.assertTrue(dongfu["named_target_single_row_read_only"])
        self.assertTrue(dongfu["legacy_named_target_list_disabled"])

    def test_progress_report_separates_retained_cache_from_query_peak(self) -> None:
        cache = _slice_status()["field_list_cache"]
        self.assertTrue(cache["shared_entry_and_byte_budget"])
        self.assertTrue(cache["bounded_charge_before_and_after_copy"])
        self.assertTrue(cache["expiry_invalidation_and_lifecycle_release"])
        self.assertEqual(cache["status"], "retained_cache_bounded_query_materialization_open")


    def test_progress_report_tracks_work_offer_projection_owners(self) -> None:
        work = _slice_status()["work"]
        self.assertTrue(work["offer_projection_adapter_wired_to_each_application"])
        self.assertTrue(work["status_application_owns_offer_projection"])
        self.assertTrue(work["refresh_application_owns_offer_projection"])
        self.assertTrue(work["claim_application_owns_offer_projection"])
        self.assertTrue(work["capture_json_projection_application_owned"])
        self.assertTrue(work["offer_projection_applications_own_legacy_json"])

    def test_progress_report_tracks_replay_safe_map_and_pet_claim_effects(self) -> None:
        claims = _slice_status()["game_event_claims"]
        self.assertTrue(claims["pet_travel_claim_effects_outbox_owned"])
        self.assertTrue(claims["pet_travel_claim_effects_dispatched_on_replay"])
        self.assertTrue(claims["claim_projection_receipts_and_migrations_owned"])
        self.assertTrue(claims["claim_projection_runtime_and_cli_reconcile_owned"])
        self.assertTrue(claims["claim_operation_recovery_runtime_and_cli_owned"])
        self.assertTrue(claims["claim_projection_migrations_routed"])
        map_status = _slice_status()["map"]
        self.assertTrue(map_status["mission_claim_effects_outbox_owned"])
        self.assertTrue(map_status["mission_claim_effects_dispatched_on_replay"])

    def test_progress_report_separates_direct_breakthrough_core_from_effect_recovery(self) -> None:
        base = _slice_status()["base"]
        self.assertTrue(base["direct_breakthrough_handler_feature_owned"])
        self.assertTrue(base["direct_breakthrough_startup_migration_registered"])
        self.assertTrue(base["direct_breakthrough_request_path_has_no_ddl"])
        self.assertTrue(base["direct_breakthrough_effects_replay_owned"])
        self.assertTrue(base["direct_breakthrough_effects_runtime_and_cli_owned"])
        self.assertTrue(base["direct_breakthrough_effects_migrations_routed"])

    def test_progress_report_tracks_recoverable_closing_effects(self) -> None:
        buff = _slice_status()["buff"]
        self.assertTrue(buff["closing_settlement_replay_application_owned"])
        self.assertTrue(buff["closing_settlement_request_path_has_no_ddl"])
        self.assertTrue(buff["closing_effects_runtime_and_cli_reconcile_owned"])
        self.assertTrue(buff["closing_effect_projections_have_stable_receipts"])
        self.assertTrue(buff["closing_effects_migrations_routed"])

    def test_progress_report_tracks_normal_closing_effects_scope_v3(self) -> None:
        buff = _slice_status()["buff"]
        self.assertTrue(buff["closing_effects_application_feature_owned"])
        self.assertTrue(buff["closing_effects_default_runtime_feature_owned"])
        self.assertTrue(buff["closing_effects_legacy_receipts_remain_explicit"])

    def test_progress_report_tracks_normal_closing_enter_scope(self) -> None:
        buff = _slice_status()["buff"]
        self.assertTrue(buff["closing_enter_handler_application_owned"])
        self.assertTrue(buff["closing_enter_operation_identity_event_stable"])
        self.assertTrue(buff["closing_enter_application_owns_attached_uow_and_ledger"])
        self.assertTrue(buff["closing_enter_repository_cas_and_statistics_owned"])
        self.assertTrue(buff["closing_enter_rejection_and_replay_statuses_explicit"])
        self.assertTrue(buff["closing_enter_request_path_has_no_ddl"])
        self.assertTrue(buff["closing_enter_migrations_registered_and_routed"])

    def test_progress_report_tracks_normal_closing_reward_scope_v2(self) -> None:
        buff = _slice_status()["buff"]
        self.assertTrue(buff["closing_reward_handler_application_owned"])
        self.assertTrue(buff["closing_reward_snapshot_calculation_owned"])
        self.assertTrue(buff["closing_reward_replay_before_snapshot_reads"])
        self.assertTrue(buff["closing_reward_operation_identity_event_stable"])
        self.assertTrue(buff["closing_reward_stone_alias_uses_same_application_path"])

    def test_closing_replay_gate_rejects_missing_or_early_stage_without_breaking_report(self) -> None:
        facade = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/buff/presentation/buff_commands.py'
        read_text = Path.read_text
        source = read_text(facade, encoding="utf-8")
        start = source.index("async def out_closing_")
        end = source.index("@mind_state.handle", start)
        handler = source[start:end]
        stage = "    user_mes = dict(user_info)\n"
        without_stage = handler.replace(stage, "", 1)
        early_stage = without_stage.replace("    closing_operation_id =", stage + "    closing_operation_id =", 1)
        for name, candidate in (("missing", without_stage), ("before_replay", early_stage)):
            with self.subTest(stage=name):
                replacement = source[:start] + candidate + source[end:]

                def read_candidate(path, *args, **kwargs):
                    return replacement if path == facade else read_text(path, *args, **kwargs)

                _slice_status.cache_clear()
                try:
                    with patch.object(Path, "read_text", read_candidate):
                        report = _slice_status()
                    self.assertFalse(report["buff"]["closing_reward_replay_before_snapshot_reads"])
                    self.assertTrue(report["sect"]["name_refresh_application_owned"])
                finally:
                    _slice_status.cache_clear()

    def test_progress_report_tracks_avatar_identity_cutover(self) -> None:
        avatar = _slice_status()["avatar_identity"]
        self.assertTrue(avatar["migration_is_player_db_only"])
        self.assertTrue(avatar["initialization_migration_is_player_db_only"])
        self.assertTrue(avatar["legacy_avatar_rows_preserved_and_prebuilt"])
        self.assertTrue(avatar["active_id_writes_are_player_owned_and_atomic"])
        self.assertTrue(avatar["active_id_reads_use_application_and_preserve_priority"])
        self.assertTrue(avatar["initialization_is_player_application_owned_and_recoverable"])
        self.assertTrue(avatar["request_path_has_no_ddl"])

    def test_progress_report_tracks_dufang_share_repository_cutover(self) -> None:
        dufang = _slice_status()["dufang"]
        self.assertTrue(dufang["share_application_owned"])
        self.assertTrue(dufang["share_resume_reachable"])
        self.assertTrue(dufang["share_repository_owned"])
        self.assertTrue(dufang["share_legacy_settlement_disabled"])
        self.assertTrue(dufang["share_request_path_has_no_ddl"])
        self.assertTrue(dufang["share_ledger_identity_stable"])
        self.assertTrue(dufang["share_player_receipt_recovery_owned"])
        self.assertTrue(dufang["share_migrations_registered_and_routed"])
        self.assertTrue(dufang["bet_payout_request_path_has_no_ddl"])
        self.assertTrue(dufang["bet_payout_missing_schema_fails_closed"])
        self.assertTrue(dufang["bet_payout_migration_registered"])
        self.assertTrue(dufang["bet_resolution_migrations_registered"])
        self.assertTrue(dufang["bet_resolution_replay_uses_frozen_plan"])
        self.assertTrue(dufang["bet_payout_player_stats_use_outbox_receipts"])
        self.assertTrue(dufang["bet_payout_started_ledger_recovers"])
        self.assertTrue(dufang["bet_payout_pending_reconciliation_is_bounded"])
        self.assertTrue(dufang["storage_audit_is_read_only_and_bounded"])
        self.assertTrue(dufang["backup_capacity_preflight_is_shared_and_fail_closed"])
        self.assertTrue(dufang["payout_result_is_read_only"])
        self.assertTrue(dufang["sharing_preference_commands_use_application"])
        self.assertTrue(dufang["sharing_preferences_repository_is_schema_owned"])
        self.assertTrue(dufang["sharing_preferences_migration_registered_and_player_db_only"])
        self.assertTrue(dufang["legacy_stats_import_application_owned_and_idempotent"])

    def test_progress_report_tracks_compensation_claim_cleanup_boundary(self) -> None:
        compensation = _slice_status()["compensation"]
        self.assertTrue(compensation["claim_delete_application_owned"])
        self.assertTrue(compensation["claim_delete_request_path_has_no_ddl"])
        self.assertTrue(compensation["claim_delete_is_atomic_with_definition"])
        self.assertTrue(compensation["claim_delete_admin_handlers_handle_failure"])

    def test_progress_report_tracks_boss_weekly_purchase_read_ownership(self) -> None:
        boss = _slice_status()["boss"]
        self.assertTrue(boss["weekly_purchase_snapshot_application_owned"])
        self.assertTrue(boss["weekly_purchase_snapshot_read_only_and_no_ddl"])
        self.assertTrue(boss["weekly_purchase_handlers_use_feature_snapshot"])
        self.assertTrue(boss["weekly_purchase_snapshot_and_write_share_schema_selection"])
        self.assertTrue(boss["weekly_purchase_legacy_row_initialized_only_on_success"])


if __name__ == "__main__":
    unittest.main()
