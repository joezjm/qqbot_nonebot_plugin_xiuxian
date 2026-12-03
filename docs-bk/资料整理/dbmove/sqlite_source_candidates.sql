-- Source-only SQLite CREATE TABLE candidates; owner and reachability NOT resolved.
-- These are source fragments, NOT a runnable schema or PostgreSQL DDL.
-- Every SQL line is commented to avoid accidentally creating conflicting legacy tables.
-- Some fragments are partial or repeated old/new versions; inspect original source and final migration shape.

-- CANDIDATE activity_boss_reward_claim_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_activity/transaction_service.py:1311
-- CREATE TABLE IF NOT EXISTS activity_boss_reward_claim_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE activity_config_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_activity/config_event_service.py:49
-- CREATE TABLE IF NOT EXISTS activity_config_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,outcome TEXT NOT NULL,revision INTEGER NOT NULL,result_json TEXT NOT NULL,result_text TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE activity_config_state
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_activity/config_event_service.py:44
-- CREATE TABLE IF NOT EXISTS activity_config_state(state_key TEXT PRIMARY KEY,revision INTEGER NOT NULL,config_json TEXT NOT NULL,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE activity_state_migration_audit
-- SOURCE nonebot_plugin_xiuxian_2/features/activity/migrations.py:157
-- CREATE TABLE IF NOT EXISTS activity_state_migration_audit (table_name TEXT PRIMARY KEY,source_rows INTEGER NOT NULL,applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE apprentice_leave_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:2094
-- CREATE TABLE IF NOT EXISTS apprentice_leave_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE arena_battle_settlement_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_arena_transactions.py:1060
-- CREATE TABLE IF NOT EXISTS arena_battle_settlement_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,challenger_score INTEGER NOT NULL,challenger_rank TEXT NOT NULL,opponent_score INTEGER,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE bank_deposit_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_bank/transaction_service.py:49
-- CREATE TABLE IF NOT EXISTS bank_deposit_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, deposited INTEGER NOT NULL, interest INTEGER NOT NULL, wallet_stone INTEGER NOT NULL, saved_stone INTEGER NOT NULL, saved_at TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_bank/transaction_service.py:106
-- CREATE TABLE IF NOT EXISTS bank_deposit_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, deposited INTEGER NOT NULL, interest INTEGER NOT NULL, wallet_stone INTEGER NOT NULL, saved_stone INTEGER NOT NULL, saved_at TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE bank_interest_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_bank_upgrade_interest.py:184
-- CREATE TABLE IF NOT EXISTS bank_interest_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, interest INTEGER NOT NULL, wallet_stone INTEGER NOT NULL, saved_at TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_bank_upgrade_interest.py:228
-- CREATE TABLE IF NOT EXISTS bank_interest_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, interest INTEGER NOT NULL, wallet_stone INTEGER NOT NULL, saved_at TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE bank_upgrade_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_bank_upgrade_interest.py:43
-- CREATE TABLE IF NOT EXISTS bank_upgrade_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, cost INTEGER NOT NULL, wallet_stone INTEGER NOT NULL, bank_level TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_bank_upgrade_interest.py:76
-- CREATE TABLE IF NOT EXISTS bank_upgrade_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, cost INTEGER NOT NULL, wallet_stone INTEGER NOT NULL, bank_level TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE bank_withdrawal_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_bank/transaction_service.py:224
-- CREATE TABLE IF NOT EXISTS bank_withdrawal_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, withdrawn INTEGER NOT NULL, interest INTEGER NOT NULL, wallet_stone INTEGER NOT NULL, saved_stone INTEGER NOT NULL, saved_at TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_bank/transaction_service.py:274
-- CREATE TABLE IF NOT EXISTS bank_withdrawal_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, withdrawn INTEGER NOT NULL, interest INTEGER NOT NULL, wallet_stone INTEGER NOT NULL, saved_stone INTEGER NOT NULL, saved_at TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE boss_reward_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_boss/transaction_service.py:1383
-- CREATE TABLE IF NOT EXISTS boss_reward_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, exp INTEGER NOT NULL, stone INTEGER NOT NULL, integral INTEGER NOT NULL, item_quantity INTEGER NOT NULL, total_exp INTEGER NOT NULL, wallet_stone INTEGER NOT NULL, daily_stone INTEGER NOT NULL, daily_integral INTEGER NOT NULL, total_integral INTEGER NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE continuous_breakthrough_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_base_breakthrough.py:87
-- 
--             CREATE TABLE IF NOT EXISTS continuous_breakthrough_operations (
--                 operation_id TEXT PRIMARY KEY,
--                 user_id TEXT NOT NULL,
--                 from_level TEXT NOT NULL,
--                 to_level TEXT NOT NULL,
--                 attempts INTEGER NOT NULL,
--                 fail_count INTEGER NOT NULL,
--                 exp_loss INTEGER NOT NULL,
--                 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
--             )
--             

-- CANDIDATE continuous_tribulation_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_base_breakthrough.py:104
-- 
--             CREATE TABLE IF NOT EXISTS continuous_tribulation_operations (
--                 operation_id TEXT PRIMARY KEY,
--                 user_id TEXT NOT NULL,
--                 from_level TEXT NOT NULL,
--                 to_level TEXT NOT NULL,
--                 attempts INTEGER NOT NULL,
--                 fail_count INTEGER NOT NULL,
--                 item_id INTEGER NOT NULL,
--                 item_count INTEGER NOT NULL,
--                 exp_gain INTEGER NOT NULL,
--                 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
--             )
--             

-- CANDIDATE cultivation_reset_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_lunhui/transaction_service.py:38
-- CREATE TABLE IF NOT EXISTS cultivation_reset_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,reset_exp INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_lunhui/transaction_service.py:68
-- CREATE TABLE IF NOT EXISTS cultivation_reset_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,reset_exp INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE destiny_tribulation_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_base_destiny_tribulation.py:89
-- CREATE TABLE IF NOT EXISTS destiny_tribulation_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,target_level TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE dungeon_reward_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_dungeon_reward.py:43
-- CREATE TABLE IF NOT EXISTS dungeon_reward_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE guishi_stone_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_guishi_stone.py:52
-- 
--             CREATE TABLE IF NOT EXISTS guishi_stone_operations (
--                 operation_id TEXT PRIMARY KEY,
--                 operation_type TEXT NOT NULL,
--                 user_id TEXT NOT NULL,
--                 amount INTEGER NOT NULL,
--                 fee INTEGER NOT NULL,
--                 actual_amount INTEGER NOT NULL,
--                 stored_balance INTEGER NOT NULL,
--                 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
--             )
--             

-- CANDIDATE heart_devil_tribulation_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_base_heart_devil_tribulation.py:128
-- CREATE TABLE IF NOT EXISTS heart_devil_tribulation_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,successful INTEGER NOT NULL,rate INTEGER NOT NULL,heart_devil_count INTEGER NOT NULL,item_used INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE lunhui_recall_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_lunhui/transaction_service.py:151
-- CREATE TABLE IF NOT EXISTS lunhui_recall_operations(operation_id TEXT PRIMARY KEY,payload TEXT,skill_id INTEGER)

-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_lunhui/transaction_service.py:178
-- CREATE TABLE IF NOT EXISTS lunhui_recall_operations(operation_id TEXT PRIMARY KEY,payload TEXT,skill_id INTEGER)

-- CANDIDATE lunhui_settlement_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_lunhui/transaction_service.py:319
-- CREATE TABLE IF NOT EXISTS lunhui_settlement_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,stone INTEGER NOT NULL,root_level INTEGER NOT NULL,wishing_stones INTEGER NOT NULL DEFAULT 0,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_lunhui/transaction_service.py:376
-- CREATE TABLE IF NOT EXISTS lunhui_settlement_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,stone INTEGER NOT NULL,root_level INTEGER NOT NULL,wishing_stones INTEGER NOT NULL DEFAULT 0,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE mentor_application_create_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:1487
-- CREATE TABLE IF NOT EXISTS mentor_application_create_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_status TEXT NOT NULL,result_invite_id TEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE mentor_application_resolution_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:1496
-- CREATE TABLE IF NOT EXISTS mentor_application_resolution_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_status TEXT NOT NULL,result_invite_id TEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE mentor_applications
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:1457
-- CREATE TABLE IF NOT EXISTS mentor_applications (invite_id TEXT PRIMARY KEY,mentor_id TEXT NOT NULL,apprentice_id TEXT NOT NULL,status TEXT NOT NULL,created_at REAL NOT NULL,expires_at REAL NOT NULL,resolved_at REAL)

-- CANDIDATE mentor_bind_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:1276
-- CREATE TABLE IF NOT EXISTS mentor_bind_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,bind_time TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE mentor_breakthrough_reward_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:2023
-- CREATE TABLE IF NOT EXISTS mentor_breakthrough_reward_operations (operation_id TEXT PRIMARY KEY,business_event_id TEXT UNIQUE NOT NULL,payload TEXT NOT NULL,reward_exp INTEGER NOT NULL,reward_count INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE mentor_expel_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:1948
-- CREATE TABLE IF NOT EXISTS mentor_expel_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE mentor_graduation_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:2157
-- CREATE TABLE IF NOT EXISTS mentor_graduation_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,apprentice_stone INTEGER NOT NULL,mentor_stone INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE mentor_protection_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:1709
-- CREATE TABLE IF NOT EXISTS mentor_protection_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,previous_status TEXT NOT NULL,current_status TEXT NOT NULL,rejected_applications TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE mentor_transmission_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:2248
-- CREATE TABLE IF NOT EXISTS mentor_transmission_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,reward_exp INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE mixelixir_recipe_save_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_mixelixir/transaction_service.py:47
-- CREATE TABLE IF NOT EXISTS mixelixir_recipe_save_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, recipe_set_id TEXT NOT NULL, recipes_json TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_mixelixir/transaction_service.py:90
-- CREATE TABLE IF NOT EXISTS mixelixir_recipe_save_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, recipe_set_id TEXT NOT NULL, recipes_json TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE mixelixir_recipe_sets
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_mixelixir/transaction_service.py:84
-- CREATE TABLE IF NOT EXISTS mixelixir_recipe_sets (user_id TEXT PRIMARY KEY, recipe_set_id TEXT UNIQUE NOT NULL, daily_count INTEGER NOT NULL, materials_json TEXT NOT NULL, furnaces_json TEXT NOT NULL, recipes_json TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE ordinary_tribulation_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_base_ordinary_tribulation.py:95
-- CREATE TABLE IF NOT EXISTS ordinary_tribulation_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,successful INTEGER NOT NULL,rate INTEGER NOT NULL,item_used INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE partner_bind_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:744
-- CREATE TABLE IF NOT EXISTS partner_bind_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,bind_time TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE partner_breakthrough_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:1134
-- CREATE TABLE IF NOT EXISTS partner_breakthrough_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,reward_exp INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE partner_protection_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:141
-- CREATE TABLE IF NOT EXISTS partner_protection_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,previous_status TEXT NOT NULL,current_status TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE partner_unbind_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py:877
-- CREATE TABLE IF NOT EXISTS partner_unbind_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,partner_id TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE pill_fusion_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_base_pill_fusion.py:36
-- 
--             CREATE TABLE IF NOT EXISTS pill_fusion_operations (
--                 operation_id TEXT PRIMARY KEY,
--                 user_id TEXT NOT NULL,
--                 source_item_id INTEGER NOT NULL,
--                 source_quantity INTEGER NOT NULL,
--                 target_item_id INTEGER NOT NULL,
--                 target_quantity INTEGER NOT NULL,
--                 successful INTEGER NOT NULL,
--                 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
--             )
--             

-- CANDIDATE sect_elixir_room_maintenance
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_sect_membership.py:336
-- 
--             CREATE TABLE IF NOT EXISTS sect_elixir_room_maintenance (
--                 maintenance_key TEXT NOT NULL,
--                 sect_id INTEGER NOT NULL,
--                 sect_name TEXT NOT NULL,
--                 room_level INTEGER NOT NULL,
--                 materials_cost INTEGER NOT NULL,
--                 outcome TEXT NOT NULL,
--                 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
--                 PRIMARY KEY (maintenance_key, sect_id)
--             )
--             

-- CANDIDATE sign_in_effect_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/sign_in_effects.py:52
-- CREATE TABLE IF NOT EXISTS sign_in_effect_operations (operation_id TEXT PRIMARY KEY, created_at TEXT NOT NULL)

-- CANDIDATE training_completion_operations
-- SOURCE nonebot_plugin_xiuxian_2/xiuxian/xiuxian_training/transaction_service.py:380
-- CREATE TABLE IF NOT EXISTS training_completion_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE tribulation_breakthrough_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_base_breakthrough.py:70
-- 
--             CREATE TABLE IF NOT EXISTS tribulation_breakthrough_operations (
--                 operation_id TEXT PRIMARY KEY,
--                 user_id TEXT NOT NULL,
--                 outcome TEXT NOT NULL,
--                 from_level TEXT NOT NULL,
--                 to_level TEXT NOT NULL,
--                 item_id INTEGER NOT NULL,
--                 item_count INTEGER NOT NULL,
--                 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
--             )
--             

-- CANDIDATE tribulation_state_migration_operations
-- SOURCE nonebot_plugin_xiuxian_2/compatibility/legacy_base_tribulation_state_migration.py:73
-- CREATE TABLE IF NOT EXISTS tribulation_state_migration_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL UNIQUE,payload TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)

-- CANDIDATE web_audit
-- SOURCE nonebot_plugin_xiuxian_2/infrastructure/observability/audit.py:40
-- CREATE TABLE IF NOT EXISTS web_audit (audit_id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT NOT NULL, operation_id TEXT NOT NULL DEFAULT '', job_id TEXT NOT NULL DEFAULT '', user_scope TEXT NOT NULL DEFAULT '', method TEXT NOT NULL, path TEXT NOT NULL, status INTEGER NOT NULL, duration_ms INTEGER NOT NULL DEFAULT 0, actor TEXT NOT NULL, created_at TEXT NOT NULL)

