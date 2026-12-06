-- ==========================================================================

-- 索引：来源为源码中的 CREATE [UNIQUE] INDEX

-- ==========================================================================

SET NAMES utf8mb4;


USE `game_data`;

CREATE INDEX `idx_activity_boss_milestone_reservations_operation_activity_boss` ON `activity_boss_milestone_claim_reservations` (`operation_id`);
CREATE INDEX `idx_activity_boss_rank_reservations_operation_activity_boss_rank` ON `activity_boss_rank_claim_reservations` (`operation_id`);
CREATE INDEX `idx_activity_collect_drop_daily_activity_collect_drop_log` ON `activity_collect_drop_log` (`activity_key`, `user_id`, `drop_date`);
CREATE INDEX `idx_activity_pass_event_daily_activity_pass_event_log` ON `activity_pass_event_log` (`activity_key`, `user_id`, `event_key`, `record_date`);
CREATE INDEX `idx_activity_pass_claim_reservations_operation_activity_pass_rew` ON `activity_pass_reward_claim_reservations` (`operation_id`);
CREATE INDEX `idx_activity_point_event_daily_activity_point_event_log` ON `activity_point_event_log` (`activity_key`, `user_id`, `event_key`, `record_date`);
CREATE INDEX `idx_activity_task_claim_reservations_operation_activity_task_rew` ON `activity_task_reward_claim_reservations` (`operation_id`);
CREATE INDEX `idx_activity_user_sign_rank_activity_user` ON `activity_user` (`sign_days`, `total_sign_days`, `last_sign_date`, `user_id`);
CREATE INDEX `admin_accessory_batch_running_idx_admin_accessory_batch_operatio` ON `admin_accessory_batch_operations` (`action`, `status`, `created_at`);
CREATE INDEX `admin_accessory_batch_targets_pending_idx_admin_accessory_batch_` ON `admin_accessory_batch_targets` (`operation_id`, `status`, `user_id`);
CREATE INDEX `admin_id_swap_pending_operations_admin_id_swap_operations` ON `admin_id_swap_operations` (`status`, `created_at`);
CREATE INDEX `admin_id_update_pending_operations_admin_id_update_operations` ON `admin_id_update_operations` (`status`, `created_at`);
CREATE INDEX `admin_impart_stone_batch_running_idx_admin_impart_stone_batch_op` ON `admin_impart_stone_batch_operations` (`status`, `created_at`);
CREATE INDEX `admin_impart_stone_batch_targets_pending_idx_admin_impart_stone_` ON `admin_impart_stone_batch_targets` (`operation_id`, `status`, `user_id`);
CREATE INDEX `admin_item_batch_running_idx_admin_item_batch_operations` ON `admin_item_batch_operations` (`action`, `status`, `created_at`);
CREATE INDEX `admin_item_batch_targets_pending_idx_admin_item_batch_targets` ON `admin_item_batch_targets` (`operation_id`, `status`, `user_id`);
CREATE INDEX `admin_player_status_batch_reset_running_idx_admin_player_status_` ON `admin_player_status_batch_reset_operations` (`status`, `operator_id`, `max_stamina`, `created_at`);
CREATE INDEX `admin_player_status_batch_reset_pending_idx_admin_player_status_` ON `admin_player_status_batch_reset_targets` (`operation_id`, `ordinal`, `user_id`);
CREATE INDEX `admin_qqid_batch_target_admin_qqid_batch_entries` ON `admin_qqid_batch_entries` (`batch_id`, `target_id`);
CREATE UNIQUE INDEX `admin_qqid_single_active_admin_qqid_batches` ON `admin_qqid_batches` (`status`);
CREATE INDEX `admin_stone_batch_running_idx_admin_stone_batch_operations` ON `admin_stone_batch_operations` (`operator_id`, `requested_delta`, `status`, `created_at`);
CREATE UNIQUE INDEX `admin_stone_batch_single_running_idx_admin_stone_batch_operation` ON `admin_stone_batch_operations` (`operator_id`, `requested_delta`);
CREATE INDEX `admin_stone_batch_progress_pending_idx_admin_stone_batch_progres` ON `admin_stone_batch_progress` (`operation_id`, `status`, `user_id`);
CREATE UNIQUE INDEX `auction_one_active_session_auction_sessions` ON `auction_sessions` (`status`);
CREATE UNIQUE INDEX `idx_back_user_goods_unique_back` ON `back` (`user_id`, `goods_id`);
CREATE INDEX `direct_breakthrough_pending_outbox_domain_outbox` ON `domain_outbox` (`attempts`, `created_at`, `event_id`);
CREATE INDEX `dufang_bets_user_idx_dufang_bets` ON `dufang_bets` (`user_id`, `placed_at`, `bet_id`);
CREATE INDEX `dufang_player_outbox_pending_idx_dufang_player_outbox` ON `dufang_player_outbox` (`status`, `created_at`, `event_id`);
CREATE INDEX `dufang_share_progress_pending_idx_dufang_share_progress` ON `dufang_share_progress` (`operation_id`, `status`, `ordinal`);
CREATE INDEX `idx_economy_log_created_at_economy_log` ON `economy_log` (`created_at`);
CREATE UNIQUE INDEX `idx_economy_log_event_id_economy_log` ON `economy_log` (`event_id`);
CREATE INDEX `idx_economy_log_sect_time_economy_log` ON `economy_log` (`sect_id`, `created_at`);
CREATE INDEX `idx_economy_log_source_action_economy_log` ON `economy_log` (`source`, `action`);
CREATE INDEX `idx_economy_log_source_action_time_economy_log` ON `economy_log` (`source`, `action`, `created_at`);
CREATE INDEX `idx_economy_log_stone_delta_economy_log` ON `economy_log` (`stone_delta`);
CREATE INDEX `idx_economy_log_trace_id_economy_log` ON `economy_log` (`trace_id`);
CREATE INDEX `idx_economy_log_user_source_time_economy_log` ON `economy_log` (`user_id`, `source`, `created_at`);
CREATE INDEX `idx_economy_log_user_time_economy_log` ON `economy_log` (`user_id`, `created_at`);
CREATE INDEX `entertainment_game_rooms_status_idx_entertainment_game_rooms` ON `entertainment_game_rooms` (`game_type`, `status`, `room_id`);
CREATE INDEX `entertainment_guess_sessions_expiry_idx_entertainment_guess_sess` ON `entertainment_guess_sessions` (`expires_at`);
CREATE INDEX `entertainment_newapi_auto_idx_entertainment_newapi_accounts` ON `entertainment_newapi_accounts` (`auto_checkin`, `account_id`);
CREATE INDEX `idx_lottery_participants_date_lottery_participants` ON `lottery_participants` (`business_date`);
CREATE INDEX `idx_lottery_winners_time_lottery_winner_history` ON `lottery_winner_history` (`won_at`);
CREATE INDEX `idx_messages_created_at_messages` ON `messages` (`created_at`);
CREATE INDEX `idx_messages_direction_messages` ON `messages` (`direction`);
CREATE INDEX `idx_messages_group_id_messages` ON `messages` (`group_id`);
CREATE INDEX `idx_messages_group_latest_messages` ON `messages` (`scene`, `adapter`, `group_id`, `id`);
CREATE INDEX `idx_messages_group_time_messages` ON `messages` (`scene`, `adapter`, `group_id`, `created_at`, `id`);
CREATE INDEX `idx_messages_message_id_messages` ON `messages` (`message_id`);
CREATE INDEX `idx_messages_private_latest_messages` ON `messages` (`scene`, `adapter`, `user_id`, `id`);
CREATE INDEX `idx_messages_private_time_messages` ON `messages` (`scene`, `adapter`, `user_id`, `created_at`, `id`);
CREATE INDEX `idx_messages_reference_id_messages` ON `messages` (`reference_id`);
CREATE INDEX `idx_messages_scene_messages` ON `messages` (`scene`);
CREATE INDEX `idx_messages_source_message_id_messages` ON `messages` (`source_message_id`);
CREATE INDEX `idx_messages_user_id_messages` ON `messages` (`user_id`);
CREATE INDEX `idx_season_rank_query_season_rank` ON `season_rank` (`mode`, `period_key`, `rank_type`, `score`);
CREATE INDEX `idx_sect_task_state_sect_period_sect_task_state` ON `sect_task_state` (`sect_id`, `period`, `status`);
CREATE INDEX `idx_sect_weekly_goal_week_sect_weekly_goal` ON `sect_weekly_goal` (`week_key`, `goal_key`, `progress`);
CREATE INDEX `sign_in_daily_date_sign_in_daily` ON `sign_in_daily` (`business_date`);
CREATE INDEX `idx_user_nicknames_source_group_id_user_nicknames` ON `user_nicknames` (`source_group_id`);
CREATE INDEX `idx_user_nicknames_username_user_nicknames` ON `user_nicknames` (`username`);
CREATE INDEX `idx_user_xiuxian_root_rank_v1_user_xiuxian` ON `user_xiuxian` (`root_level`);
CREATE INDEX `idx_user_xiuxian_user_id_user_xiuxian` ON `user_xiuxian` (`user_id`);
CREATE UNIQUE INDEX `idx_user_xiuxian_user_id_unique_user_xiuxian` ON `user_xiuxian` (`user_id`);
CREATE INDEX `idx_user_xiuxian_user_name_user_xiuxian` ON `user_xiuxian` (`user_name`);
CREATE INDEX `idx_user_xiuxian_user_stamina_user_xiuxian` ON `user_xiuxian` (`user_stamina`);
CREATE INDEX `void_realm_incoming_invites_void_realm_invites` ON `void_realm_invites` (`target`, `expires_at`);
CREATE INDEX `void_realm_preview_expiry_void_realm_previews` ON `void_realm_previews` (`expires_at`);
CREATE UNIQUE INDEX `void_realm_one_active_run_void_realm_runs` ON `void_realm_runs` (`owner`);
CREATE INDEX `void_realm_owner_records_void_realm_runs` ON `void_realm_runs` (`owner`, `updated_at`);

USE `player_data`;

CREATE INDEX `dungeon_reset_business_date_idx_dungeon_reset_operations` ON `dungeon_reset_operations` (`business_date`, `generation`);
CREATE UNIQUE INDEX `dungeon_reset_operation_id_uq_dungeon_reset_operations` ON `dungeon_reset_operations` (`operation_id`);
CREATE INDEX `dungeon_team_invites_expiry_idx_dungeon_team_invites` ON `dungeon_team_invites` (`expires_at`, `invite_id`);
CREATE INDEX `idx_dungeon_team_invites_pending_dungeon_team_invites` ON `dungeon_team_invites` (`invitee_id`, `status`, `expires_at`);
CREATE INDEX `dungeon_team_members_member_idx_dungeon_team_members` ON `dungeon_team_members` (`member_id`, `team_id`);
CREATE INDEX `map_nearby_position_text_uid_map_status` ON `map_status` (`realm`, `heaven`, `node_id`);
CREATE UNIQUE INDEX `mentor_application_pending_apprentice_mentor_applications` ON `mentor_applications` (`apprentice_id`);
CREATE INDEX `mentor_application_pending_expiry_mentor_applications` ON `mentor_applications` (`expires_at`);
CREATE INDEX `mentor_application_pending_mentor_mentor_applications` ON `mentor_applications` (`mentor_id`, `created_at`);
CREATE UNIQUE INDEX `partner_invite_pending_inviter_partner_cultivation_invites` ON `partner_cultivation_invites` (`inviter_id`);
CREATE UNIQUE INDEX `partner_invite_pending_target_partner_cultivation_invites` ON `partner_cultivation_invites` (`target_id`);
CREATE INDEX `idx_task_reward_claim_reservations_operation_task_reward_claim_r` ON `task_reward_claim_reservations` (`operation_id`);
CREATE INDEX `dungeon_teams_leader_idx_teams` ON `teams` (`user_id`);

USE `impart_data`;

CREATE UNIQUE INDEX `xiuxian_impart_user_id_unique_xiuxian_impart` ON `xiuxian_impart` (`user_id`);
