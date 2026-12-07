-- ==========================================================================

-- 索引：来源为源码中的 CREATE [UNIQUE] INDEX

-- ==========================================================================

SET NAMES utf8mb4;


USE `game_data`;

CREATE INDEX `idx_activity_boss_damage_rank` ON `activity_boss_damage` (`activity_key`, `total_damage`, `user_id`);
CREATE INDEX `idx_activity_boss_fight_daily` ON `activity_boss_fight_log` (`activity_key`, `user_id`, `fight_date`, `source`);
CREATE INDEX `idx_activity_boss_milestone_reservations_operation` ON `activity_boss_milestone_claim_reservations` (`operation_id`);
CREATE INDEX `idx_activity_boss_rank_reservations_operation` ON `activity_boss_rank_claim_reservations` (`operation_id`);
CREATE INDEX `idx_activity_collect_drop_daily` ON `activity_collect_drop_log` (`activity_key`, `user_id`, `drop_date`);
CREATE INDEX `idx_activity_pass_event_daily` ON `activity_pass_event_log` (`activity_key`, `user_id`, `event_key`, `record_date`);
CREATE INDEX `idx_activity_pass_claim_reservations_operation` ON `activity_pass_reward_claim_reservations` (`operation_id`);
CREATE INDEX `idx_activity_point_event_daily` ON `activity_point_event_log` (`activity_key`, `user_id`, `event_key`, `record_date`);
CREATE INDEX `idx_activity_task_claim_reservations_operation` ON `activity_task_reward_claim_reservations` (`operation_id`);
CREATE INDEX `idx_activity_user_sign_rank` ON `activity_user` (`sign_days`, `total_sign_days`, `last_sign_date`, `user_id`);
CREATE INDEX `admin_accessory_batch_running_idx` ON `admin_accessory_batch_operations` (`action`, `status`, `created_at`);
CREATE INDEX `admin_accessory_batch_targets_pending_idx` ON `admin_accessory_batch_targets` (`operation_id`, `status`, `user_id`);
CREATE INDEX `admin_id_swap_pending_operations` ON `admin_id_swap_operations` (`status`, `created_at`);
CREATE INDEX `admin_id_update_pending_operations` ON `admin_id_update_operations` (`status`, `created_at`);
CREATE INDEX `admin_impart_stone_batch_running_idx` ON `admin_impart_stone_batch_operations` (`status`, `created_at`);
CREATE INDEX `admin_impart_stone_batch_targets_pending_idx` ON `admin_impart_stone_batch_targets` (`operation_id`, `status`, `user_id`);
CREATE INDEX `admin_item_batch_running_idx` ON `admin_item_batch_operations` (`action`, `status`, `created_at`);
CREATE INDEX `admin_item_batch_targets_pending_idx` ON `admin_item_batch_targets` (`operation_id`, `status`, `user_id`);
CREATE INDEX `admin_player_status_batch_reset_running_idx` ON `admin_player_status_batch_reset_operations` (`status`, `operator_id`, `max_stamina`, `created_at`);
CREATE INDEX `admin_player_status_batch_reset_pending_idx` ON `admin_player_status_batch_reset_targets` (`operation_id`, `ordinal`, `user_id`);
CREATE INDEX `admin_qqid_batch_target` ON `admin_qqid_batch_entries` (`batch_id`, `target_id`);
CREATE UNIQUE INDEX `admin_qqid_single_active` ON `admin_qqid_batches` (`status`);
CREATE INDEX `admin_stone_batch_running_idx` ON `admin_stone_batch_operations` (`operator_id`, `requested_delta`, `status`, `created_at`);
CREATE UNIQUE INDEX `admin_stone_batch_single_running_idx` ON `admin_stone_batch_operations` (`operator_id`, `requested_delta`);
CREATE INDEX `admin_stone_batch_progress_pending_idx` ON `admin_stone_batch_progress` (`operation_id`, `status`, `user_id`);
CREATE UNIQUE INDEX `auction_one_active_session` ON `auction_sessions` (`status`);
CREATE UNIQUE INDEX `idx_back_user_goods_unique` ON `back` (`user_id`, `goods_id`);
CREATE INDEX `direct_breakthrough_pending_outbox` ON `domain_outbox` (`attempts`, `created_at`, `event_id`);
CREATE INDEX `dufang_bets_user_idx` ON `dufang_bets` (`user_id`, `placed_at`, `bet_id`);
CREATE INDEX `dufang_player_outbox_pending_idx` ON `dufang_player_outbox` (`status`, `created_at`, `event_id`);
CREATE INDEX `dufang_share_progress_pending_idx` ON `dufang_share_progress` (`operation_id`, `status`, `ordinal`);
CREATE INDEX `idx_economy_log_created_at` ON `economy_log` (`created_at`);
CREATE UNIQUE INDEX `idx_economy_log_event_id` ON `economy_log` (`event_id`);
CREATE UNIQUE INDEX `idx_economy_log_event_id_economy_log` ON `economy_log` (`event_id`);
CREATE INDEX `idx_economy_log_sect_time` ON `economy_log` (`sect_id`, `created_at`);
CREATE INDEX `idx_economy_log_source_action` ON `economy_log` (`source`, `action`);
CREATE INDEX `idx_economy_log_source_action_time` ON `economy_log` (`source`, `action`, `created_at`);
CREATE INDEX `idx_economy_log_stone_delta` ON `economy_log` (`stone_delta`);
CREATE INDEX `idx_economy_log_trace_id` ON `economy_log` (`trace_id`);
CREATE INDEX `idx_economy_log_trace_id_economy_log` ON `economy_log` (`trace_id`);
CREATE INDEX `idx_economy_log_user_source_time` ON `economy_log` (`user_id`, `source`, `created_at`);
CREATE INDEX `idx_economy_log_user_time` ON `economy_log` (`user_id`, `created_at`);
CREATE INDEX `entertainment_game_rooms_status_idx` ON `entertainment_game_rooms` (`game_type`, `status`, `room_id`);
CREATE INDEX `entertainment_guess_sessions_expiry_idx` ON `entertainment_guess_sessions` (`expires_at`);
CREATE INDEX `entertainment_newapi_auto_idx` ON `entertainment_newapi_accounts` (`auto_checkin`, `account_id`);
CREATE INDEX `idx_lottery_participants_date` ON `lottery_participants` (`business_date`);
CREATE INDEX `idx_lottery_winners_time` ON `lottery_winner_history` (`won_at`);
CREATE INDEX `idx_messages_created_at` ON `messages` (`created_at`);
CREATE INDEX `idx_messages_direction` ON `messages` (`direction`);
CREATE INDEX `idx_messages_group_id` ON `messages` (`group_id`);
CREATE INDEX `idx_messages_group_latest` ON `messages` (`scene`, `adapter`, `group_id`, `id`);
CREATE INDEX `idx_messages_group_time` ON `messages` (`scene`, `adapter`, `group_id`, `created_at`, `id`);
CREATE INDEX `idx_messages_message_id` ON `messages` (`message_id`);
CREATE INDEX `idx_messages_private_latest` ON `messages` (`scene`, `adapter`, `user_id`, `id`);
CREATE INDEX `idx_messages_private_time` ON `messages` (`scene`, `adapter`, `user_id`, `created_at`, `id`);
CREATE INDEX `idx_messages_reference_id` ON `messages` (`reference_id`);
CREATE INDEX `idx_messages_scene` ON `messages` (`scene`);
CREATE INDEX `idx_messages_source_message_id` ON `messages` (`source_message_id`);
CREATE INDEX `idx_messages_user_id` ON `messages` (`user_id`);
CREATE INDEX `idx_season_rank_query` ON `season_rank` (`mode`, `period_key`, `rank_type`, `score`);
CREATE INDEX `season_score_exact_order_v1` ON `season_rank` (`rank_key`);
CREATE INDEX `season_score_exact_rank_v1` ON `season_rank` (`rank_key`);
CREATE INDEX `idx_sect_task_state_sect_period` ON `sect_task_state` (`sect_id`, `period`, `status`);
CREATE INDEX `idx_sect_weekly_goal_week` ON `sect_weekly_goal` (`week_key`, `goal_key`, `progress`);
CREATE INDEX `sign_in_daily_date` ON `sign_in_daily` (`business_date`);
CREATE INDEX `idx_user_nicknames_source_group_id` ON `user_nicknames` (`source_group_id`);
CREATE INDEX `idx_user_nicknames_username` ON `user_nicknames` (`username`);
CREATE INDEX `idx_user_xiuxian_root_rank_v1` ON `user_xiuxian` (`root_level`);
CREATE INDEX `idx_user_xiuxian_user_id` ON `user_xiuxian` (`user_id`);
CREATE UNIQUE INDEX `idx_user_xiuxian_user_id_unique` ON `user_xiuxian` (`user_id`);
CREATE INDEX `idx_user_xiuxian_user_name` ON `user_xiuxian` (`user_name`);
CREATE INDEX `idx_user_xiuxian_user_stamina` ON `user_xiuxian` (`user_stamina`);
CREATE INDEX `void_realm_incoming_invites` ON `void_realm_invites` (`target`, `expires_at`);
CREATE INDEX `void_realm_preview_expiry` ON `void_realm_previews` (`expires_at`);
CREATE UNIQUE INDEX `void_realm_one_active_run` ON `void_realm_runs` (`owner`);
CREATE INDEX `void_realm_owner_records` ON `void_realm_runs` (`owner`, `updated_at`);
CREATE UNIQUE INDEX `xiuxian_impart_user_id_unique` ON `xiuxian_impart` (`user_id`);

USE `player_data`;

CREATE INDEX `direct_breakthrough_pending_outbox` ON `domain_outbox` (`attempts`, `created_at`, `event_id`);
CREATE INDEX `dungeon_reset_business_date_idx` ON `dungeon_reset_operations` (`business_date`, `generation`);
CREATE INDEX `dungeon_reset_business_date_idx_dungeon_reset_operations` ON `dungeon_reset_operations` (`business_date`, `generation`);
CREATE UNIQUE INDEX `dungeon_reset_operation_id_uq` ON `dungeon_reset_operations` (`operation_id`);
CREATE UNIQUE INDEX `dungeon_reset_operation_id_uq_dungeon_reset_operations` ON `dungeon_reset_operations` (`operation_id`);
CREATE INDEX `dungeon_team_invites_expiry_idx` ON `dungeon_team_invites` (`expires_at`, `invite_id`);
CREATE INDEX `idx_dungeon_team_invites_pending` ON `dungeon_team_invites` (`invitee_id`, `status`, `expires_at`);
CREATE INDEX `idx_dungeon_team_invites_pending_dungeon_team_invites` ON `dungeon_team_invites` (`invitee_id`, `status`, `expires_at`);
CREATE INDEX `dungeon_team_members_member_idx` ON `dungeon_team_members` (`member_id`, `team_id`);
CREATE INDEX `map_nearby_position_text_uid` ON `map_status` (`realm`, `heaven`, `node_id`);
CREATE UNIQUE INDEX `mentor_application_pending_apprentice` ON `mentor_applications` (`apprentice_id`);
CREATE INDEX `mentor_application_pending_expiry` ON `mentor_applications` (`expires_at`);
CREATE INDEX `mentor_application_pending_mentor` ON `mentor_applications` (`mentor_id`, `created_at`);
CREATE UNIQUE INDEX `partner_invite_pending_inviter` ON `partner_cultivation_invites` (`inviter_id`);
CREATE UNIQUE INDEX `partner_invite_pending_target` ON `partner_cultivation_invites` (`target_id`);
CREATE INDEX `idx_player_pet_item_user_active` ON `player_pet_item` (`user_id`, `is_active`);
CREATE UNIQUE INDEX `idx_player_pet_item_user_uid` ON `player_pet_item` (`user_id`, `uid`);
CREATE INDEX `idx_task_reward_claim_reservations_operation` ON `task_reward_claim_reservations` (`operation_id`);
CREATE INDEX `dungeon_teams_leader_idx` ON `teams` (`leader`, `user_id`);

USE `trade_data`;

CREATE INDEX `direct_breakthrough_pending_outbox` ON `domain_outbox` (`attempts`, `created_at`, `event_id`);

USE `impart_data`;

CREATE INDEX `direct_breakthrough_pending_outbox` ON `domain_outbox` (`attempts`, `created_at`, `event_id`);
CREATE UNIQUE INDEX `xiuxian_impart_user_id_unique` ON `xiuxian_impart` (`user_id`);

USE `message_data`;

CREATE INDEX `direct_breakthrough_pending_outbox` ON `domain_outbox` (`attempts`, `created_at`, `event_id`);
CREATE INDEX `idx_messages_created_at` ON `messages` (`created_at`);
CREATE INDEX `idx_messages_direction` ON `messages` (`direction`);
CREATE INDEX `idx_messages_group_id` ON `messages` (`group_id`);
CREATE INDEX `idx_messages_group_latest` ON `messages` (`scene`, `adapter`, `group_id`, `id`);
CREATE INDEX `idx_messages_group_time` ON `messages` (`scene`, `adapter`, `group_id`, `created_at`, `id`);
CREATE INDEX `idx_messages_message_id` ON `messages` (`message_id`);
CREATE INDEX `idx_messages_private_latest` ON `messages` (`scene`, `adapter`, `user_id`, `id`);
CREATE INDEX `idx_messages_private_time` ON `messages` (`scene`, `adapter`, `user_id`, `created_at`, `id`);
CREATE INDEX `idx_messages_reference_id` ON `messages` (`reference_id`);
CREATE INDEX `idx_messages_scene` ON `messages` (`scene`);
CREATE INDEX `idx_messages_source_message_id` ON `messages` (`source_message_id`);
CREATE INDEX `idx_messages_user_id` ON `messages` (`user_id`);
CREATE INDEX `idx_user_nicknames_source_group_id` ON `user_nicknames` (`source_group_id`);
CREATE INDEX `idx_user_nicknames_username` ON `user_nicknames` (`username`);
