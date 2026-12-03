-- SQLite schema metadata export, 2026-11-30. No player rows exported.
-- Source: independent xiuxian-local deployment; live per-database read snapshots, not a frozen data backup.
-- Each DATABASE section belongs to a DIFFERENT SQLite file. Do NOT execute all sections in one database.
-- Preserve original SQL; SQLite internal autoindexes/sequence are represented by constraints and metadata.
-- This is source evidence, not PostgreSQL DDL or a runnable data migration.

-- DATABASE data/xiuxian/message.db => OWNER message
-- tables=6 schema_sha256=a78be2d2ddb9bc843ef7293f7c93adc9bac4ffcaadeb7ee79a43912d9c188b62

-- table domain_outbox
CREATE TABLE domain_outbox (
                event_id TEXT PRIMARY KEY,
                aggregate_type TEXT NOT NULL,
                aggregate_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

-- table messages
CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            adapter TEXT,
            bot_id TEXT,

            direction TEXT NOT NULL,
            scene TEXT NOT NULL,

            message_id TEXT,
            reference_id TEXT,
            source_message_id TEXT,

            group_id TEXT,
            group_name TEXT,

            user_id TEXT,
            username TEXT,
            nickname TEXT,
            avatar TEXT,

            content TEXT,

            reply_used_count NUMERIC DEFAULT 0,

            created_at TEXT NOT NULL
        );

-- table operation_audit
CREATE TABLE operation_audit (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                operation_id TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL,
                before_json TEXT NOT NULL DEFAULT '{}',
                after_json TEXT NOT NULL DEFAULT '{}',
                consumed_json TEXT NOT NULL DEFAULT '{}',
                granted_json TEXT NOT NULL DEFAULT '{}',
                category TEXT NOT NULL DEFAULT '',
                occurred_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

-- table operation_ledger
CREATE TABLE operation_ledger (
                operation_id TEXT NOT NULL,
                action TEXT NOT NULL,
                request_hash TEXT NOT NULL,
                status TEXT NOT NULL,
                result_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(operation_id, action)
            );

-- table schema_migrations
CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL, applied_at TEXT NOT NULL, duration_ms INTEGER NOT NULL);

-- table user_nicknames
CREATE TABLE user_nicknames (
            user_id TEXT PRIMARY KEY,

            username TEXT NOT NULL,

            adapter TEXT,
            bot_id TEXT,

            source_scene TEXT,
            source_group_id TEXT,

            first_seen_at TEXT NOT NULL,
            last_seen_at TEXT NOT NULL
        );

-- index direct_breakthrough_pending_outbox
CREATE INDEX direct_breakthrough_pending_outbox ON domain_outbox(attempts,created_at,event_id) WHERE event_type='base.direct_breakthrough.effects' AND status='pending';

-- index idx_messages_created_at
CREATE INDEX idx_messages_created_at ON messages(created_at);

-- index idx_messages_direction
CREATE INDEX idx_messages_direction ON messages(direction);

-- index idx_messages_group_id
CREATE INDEX idx_messages_group_id ON messages(group_id);

-- index idx_messages_group_latest
CREATE INDEX idx_messages_group_latest ON messages(scene, adapter, group_id, id);

-- index idx_messages_group_time
CREATE INDEX idx_messages_group_time ON messages(scene, adapter, group_id, created_at, id);

-- index idx_messages_message_id
CREATE INDEX idx_messages_message_id ON messages(message_id);

-- index idx_messages_private_latest
CREATE INDEX idx_messages_private_latest ON messages(scene, adapter, user_id, id);

-- index idx_messages_private_time
CREATE INDEX idx_messages_private_time ON messages(scene, adapter, user_id, created_at, id);

-- index idx_messages_reference_id
CREATE INDEX idx_messages_reference_id ON messages(reference_id);

-- index idx_messages_scene
CREATE INDEX idx_messages_scene ON messages(scene);

-- index idx_messages_source_message_id
CREATE INDEX idx_messages_source_message_id ON messages(source_message_id);

-- index idx_messages_user_id
CREATE INDEX idx_messages_user_id ON messages(user_id);

-- index idx_user_nicknames_source_group_id
CREATE INDEX idx_user_nicknames_source_group_id ON user_nicknames(source_group_id);

-- index idx_user_nicknames_username
CREATE INDEX idx_user_nicknames_username ON user_nicknames(username);

-- DATABASE data/xiuxian/player.db => OWNER player
-- tables=100 schema_sha256=217e8e1b0ddd8fe7759452c30be31ea0a6b47d90147252381db4ae6296e99e89

-- table accessory_package_operations
CREATE TABLE accessory_package_operations (operation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, accessories_json TEXT NOT NULL, before_json TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table admin_id_swap_step_receipts
CREATE TABLE admin_id_swap_step_receipts(operation_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,updated_cells INTEGER NOT NULL,created_at TEXT NOT NULL);

-- table admin_id_update_step_receipts
CREATE TABLE admin_id_update_step_receipts(operation_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,updated_cells INTEGER NOT NULL,created_at TEXT NOT NULL);

-- table arena
CREATE TABLE arena (user_id TEXT PRIMARY KEY,score INTEGER DEFAULT 1000,rank TEXT DEFAULT '青铜',honor_points INTEGER DEFAULT 0,total_honor_earned INTEGER DEFAULT 0,daily_challenges_used INTEGER DEFAULT 0,daily_extra_challenges INTEGER DEFAULT 0,daily_challenge_buys INTEGER DEFAULT 0,last_reset_date TEXT DEFAULT '',last_buy_date TEXT DEFAULT '', "total_wins" INTEGER DEFAULT 0, "total_losses" INTEGER DEFAULT 0, "last_challenge_time" TEXT DEFAULT '', "win_streak" INTEGER DEFAULT 0, "max_win_streak" INTEGER DEFAULT 0, "weekly_purchases" TEXT DEFAULT NULL);

-- table arena_state_operations
CREATE TABLE arena_state_operations (operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,kind TEXT NOT NULL,period_key TEXT NOT NULL,snapshot TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table arena_weekly_rank_reduction_operations
CREATE TABLE arena_weekly_rank_reduction_operations(business_week TEXT PRIMARY KEY,reduce_steps INTEGER NOT NULL,total INTEGER NOT NULL,completed INTEGER NOT NULL DEFAULT 0,changed INTEGER NOT NULL DEFAULT 0,skipped INTEGER NOT NULL DEFAULT 0,conflicted INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'running',last_error TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL,updated_at TEXT NOT NULL);

-- table arena_weekly_rank_reduction_targets
CREATE TABLE arena_weekly_rank_reduction_targets(business_week TEXT NOT NULL,user_id TEXT NOT NULL,ordinal INTEGER NOT NULL,previous_score INTEGER NOT NULL,previous_rank TEXT NOT NULL,previous_win_streak INTEGER NOT NULL,target_score INTEGER NOT NULL,target_rank TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',error_text TEXT NOT NULL DEFAULT '',updated_at TEXT NOT NULL,PRIMARY KEY(business_week,user_id));

-- table attached_schema_migrations
CREATE TABLE attached_schema_migrations (version TEXT PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL, applied_at TEXT NOT NULL);

-- table auction_bid_statistics_events
CREATE TABLE auction_bid_statistics_events (operation_id TEXT NOT NULL,event_key TEXT NOT NULL,user_id TEXT NOT NULL,increment INTEGER NOT NULL,created_at TEXT NOT NULL,PRIMARY KEY(operation_id,event_key));

-- table auction_settlement_statistics_events
CREATE TABLE auction_settlement_statistics_events (event_id TEXT NOT NULL,event_key TEXT NOT NULL,user_id TEXT NOT NULL,increment INTEGER NOT NULL,created_at TEXT NOT NULL,PRIMARY KEY(event_id,event_key));

-- table avatar
CREATE TABLE avatar (user_id TEXT PRIMARY KEY, main_id TEXT, avatar_id TEXT, active_id TEXT, create_time TEXT);

-- table avatar_initialization_plans
CREATE TABLE avatar_initialization_plans (operation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, avatar_id TEXT NOT NULL, create_time TEXT NOT NULL, request_hash TEXT NOT NULL, created_at TEXT NOT NULL);

-- table avatar_operation_receipts
CREATE TABLE avatar_operation_receipts (operation_id TEXT NOT NULL, action TEXT NOT NULL, request_hash TEXT NOT NULL, result_json TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(operation_id, action));

-- table boss
CREATE TABLE boss(user_id TEXT PRIMARY KEY,boss_integral INTEGER DEFAULT 0,boss_stone INTEGER DEFAULT 0,boss_battle_count INTEGER DEFAULT 0);

-- table boss_limit
CREATE TABLE boss_limit(user_id TEXT PRIMARY KEY,integral INTEGER NOT NULL DEFAULT 0);

-- table boss_weekly_purchases
CREATE TABLE boss_weekly_purchases(user_id TEXT PRIMARY KEY,weekly_purchases TEXT NOT NULL DEFAULT '{}');

-- table closing_statistics_events
CREATE TABLE closing_statistics_events(event_id TEXT NOT NULL,event_key TEXT NOT NULL,user_id TEXT NOT NULL,increment INTEGER NOT NULL,created_at TEXT NOT NULL,PRIMARY KEY(event_id,event_key));

-- table dao_record
CREATE TABLE dao_record (user_id TEXT PRIMARY KEY, total INTEGER NOT NULL DEFAULT 0, win INTEGER NOT NULL DEFAULT 0, lose INTEGER NOT NULL DEFAULT 0);

-- table demon_attack_settlement_operations
CREATE TABLE demon_attack_settlement_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL);

-- table demon_event_lifecycle_operations
CREATE TABLE demon_event_lifecycle_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL);

-- table demon_wave_refresh_operations
CREATE TABLE demon_wave_refresh_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL);

-- table direct_breakthrough_relation_receipts
CREATE TABLE direct_breakthrough_relation_receipts(event_id TEXT PRIMARY KEY,intent TEXT NOT NULL,payload TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN ('prepared','applied','skipped')));

-- table domain_outbox
CREATE TABLE domain_outbox (
                event_id TEXT PRIMARY KEY,
                aggregate_type TEXT NOT NULL,
                aggregate_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

-- table dongfu_status
CREATE TABLE dongfu_status (user_id TEXT PRIMARY KEY,built INTEGER NOT NULL DEFAULT 0,realm TEXT,heaven TEXT,node_id TEXT,node_name TEXT,node_type TEXT, "array_level" INTEGER DEFAULT 0, "planting" INTEGER DEFAULT 0, "plant_seed_id" INTEGER DEFAULT 0, "plant_start" TEXT DEFAULT '', "harvest_settlement" TEXT DEFAULT '', "plant_finish" TEXT DEFAULT '', "plant_slots" TEXT DEFAULT '', "plot_count" INTEGER DEFAULT 3, "intrude_date" TEXT DEFAULT '', "intrude_count" INTEGER DEFAULT 0, "infiltrate_date" TEXT DEFAULT '', "infiltrate_active_count" INTEGER DEFAULT 0, "infiltrate_random_count" INTEGER DEFAULT 0, "patrol_date" TEXT DEFAULT '', "patrol_count" INTEGER DEFAULT 0, "patrol_guard" INTEGER DEFAULT 0);

-- table dufang_player_operation_receipts
CREATE TABLE dufang_player_operation_receipts(operation_id TEXT NOT NULL,event_type TEXT NOT NULL,payload_json TEXT NOT NULL,created_at TEXT NOT NULL,PRIMARY KEY(operation_id,event_type));

-- table dufang_share_player_receipts
CREATE TABLE dufang_share_player_receipts(operation_id TEXT NOT NULL,target_id TEXT NOT NULL,source_id TEXT NOT NULL,event_type TEXT NOT NULL,amount INTEGER NOT NULL,updated_at TEXT NOT NULL,PRIMARY KEY(operation_id,target_id));

-- table dufang_sharing_preferences
CREATE TABLE dufang_sharing_preferences(user_id TEXT PRIMARY KEY,enabled_at TEXT NOT NULL);

-- table dungeon_global_state
CREATE TABLE dungeon_global_state(user_id TEXT PRIMARY KEY,dungeon_id TEXT,dungeon_name TEXT,date TEXT, "total_layers" INTEGER NOT NULL DEFAULT 0, "dungeon_type" TEXT NOT NULL DEFAULT 'explore', "description" TEXT NOT NULL DEFAULT '', "reset_generation" INTEGER NOT NULL DEFAULT 0, "reset_operation_id" TEXT NOT NULL DEFAULT '');

-- table dungeon_reset_operations
CREATE TABLE dungeon_reset_operations(operation_id TEXT PRIMARY KEY,business_date TEXT NOT NULL,generation INTEGER NOT NULL,source TEXT NOT NULL,dungeon_snapshot TEXT NOT NULL,result_json TEXT NOT NULL,status TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);

-- table dungeon_session_operations
CREATE TABLE dungeon_session_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_status TEXT NOT NULL,dungeon_status TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table dungeon_team_exit_operations
CREATE TABLE dungeon_team_exit_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL DEFAULT '',result_json TEXT NOT NULL DEFAULT '{}',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dungeon_team_invites
CREATE TABLE dungeon_team_invites(invite_id TEXT PRIMARY KEY,team_id TEXT NOT NULL DEFAULT '',inviter_id TEXT NOT NULL DEFAULT '',invitee_id TEXT NOT NULL DEFAULT '',group_id TEXT NOT NULL DEFAULT '',expires_at REAL NOT NULL DEFAULT 0,consumed_at TIMESTAMP DEFAULT NULL,status TEXT NOT NULL DEFAULT 'pending',created_at REAL NOT NULL DEFAULT 0,resolved_operation_id TEXT DEFAULT NULL, "bot_id" TEXT NOT NULL DEFAULT '', "source_message_id" TEXT NOT NULL DEFAULT '', "notification_scene" TEXT NOT NULL DEFAULT '');

-- table dungeon_team_members
CREATE TABLE dungeon_team_members(team_id TEXT NOT NULL,member_id TEXT NOT NULL,version INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(team_id,member_id));

-- table dungeon_team_operations
CREATE TABLE dungeon_team_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL DEFAULT '',result_status TEXT NOT NULL DEFAULT '',team_id TEXT NOT NULL DEFAULT '',result_json TEXT NOT NULL DEFAULT '{}',action TEXT NOT NULL DEFAULT '',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table game_event_statistics_events
CREATE TABLE game_event_statistics_events(event_id TEXT NOT NULL,event_key TEXT NOT NULL,user_id TEXT NOT NULL,increment INTEGER NOT NULL,created_at TEXT NOT NULL,PRIMARY KEY(event_id,event_key));

-- table impart_pk_feature_migrations
CREATE TABLE impart_pk_feature_migrations (version TEXT PRIMARY KEY);

-- table impart_pk_state
CREATE TABLE impart_pk_state(user_id TEXT PRIMARY KEY,pk_num INTEGER NOT NULL DEFAULT 7,win_num INTEGER NOT NULL DEFAULT 0);

-- table impart_project_join_operations
CREATE TABLE impart_project_join_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table impart_project_members
CREATE TABLE impart_project_members(user_id TEXT PRIMARY KEY,joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table impart_project_meta
CREATE TABLE impart_project_meta(meta_key TEXT PRIMARY KEY,meta_value TEXT NOT NULL);

-- table map_combat_plan_operations
CREATE TABLE map_combat_plan_operations (operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,task_id TEXT NOT NULL,payload TEXT NOT NULL,snapshot TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_combat_settlement
CREATE TABLE map_combat_settlement (user_id TEXT PRIMARY KEY,snapshot TEXT NOT NULL DEFAULT '');

-- table map_cooldown
CREATE TABLE map_cooldown (user_id TEXT PRIMARY KEY, gather_cd_until TEXT DEFAULT NULL, explore_start_cd_until TEXT DEFAULT NULL, combat_cd_until TEXT DEFAULT NULL);

-- table map_daily_limit
CREATE TABLE map_daily_limit(user_id TEXT PRIMARY KEY,date TEXT NOT NULL DEFAULT '',gather_count INTEGER DEFAULT 0,combat_count INTEGER DEFAULT 0,explore_count INTEGER DEFAULT 0,resource_total_count INTEGER DEFAULT 0);

-- table map_dao_battle_operations
CREATE TABLE map_dao_battle_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_explore_status
CREATE TABLE map_explore_status (user_id TEXT PRIMARY KEY,running INTEGER NOT NULL DEFAULT 0,node_type TEXT NOT NULL DEFAULT '',node_name TEXT NOT NULL DEFAULT '',start_time TEXT NOT NULL DEFAULT '',duration_min INTEGER NOT NULL DEFAULT 0,settlement TEXT NOT NULL DEFAULT '',max_duration_min INTEGER NOT NULL DEFAULT 0,interval_min INTEGER NOT NULL DEFAULT 0);

-- table map_home_return_operations
CREATE TABLE map_home_return_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, result_status TEXT NOT NULL, realm TEXT NOT NULL DEFAULT '', heaven TEXT NOT NULL DEFAULT '', node_id TEXT NOT NULL DEFAULT '', node_name TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_interactive_actions
CREATE TABLE map_interactive_actions (user_id TEXT PRIMARY KEY, action_id TEXT NOT NULL UNIQUE, action_type TEXT NOT NULL, status TEXT NOT NULL, state_json TEXT NOT NULL, settlement_json TEXT NOT NULL DEFAULT '', ready_at TEXT NOT NULL, expires_at TEXT NOT NULL, cooldown_seconds INTEGER NOT NULL, updated_at TEXT NOT NULL);

-- table map_interactive_terminal_operations
CREATE TABLE map_interactive_terminal_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, result_status TEXT NOT NULL, action_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_mission
CREATE TABLE map_mission(user_id TEXT PRIMARY KEY,date TEXT NOT NULL DEFAULT '',mission_type TEXT, target INTEGER DEFAULT 0,claimed INTEGER DEFAULT 0,settlement TEXT DEFAULT '');

-- table map_status
CREATE TABLE map_status(user_id TEXT PRIMARY KEY,realm TEXT DEFAULT '',heaven TEXT DEFAULT '',node_id TEXT DEFAULT '',visited_nodes TEXT DEFAULT '[]');

-- table mentor
CREATE TABLE "mentor"(user_id TEXT PRIMARY KEY, "mentor_id" TEXT, "apprentice_ids" TEXT, "bind_time" TEXT, "breakthrough_reward_count" INTEGER, "mentor_history" TEXT);

-- table natal_awaken_operations
CREATE TABLE natal_awaken_operations (operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,max_slots INTEGER NOT NULL,choice_seed INTEGER NOT NULL,form INTEGER NOT NULL,name TEXT NOT NULL,effect_type INTEGER NOT NULL,base_value REAL NOT NULL);

-- table natal_treasure_feature_migrations
CREATE TABLE natal_treasure_feature_migrations (version TEXT PRIMARY KEY);

-- table operation_audit
CREATE TABLE operation_audit (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                operation_id TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL,
                before_json TEXT NOT NULL DEFAULT '{}',
                after_json TEXT NOT NULL DEFAULT '{}',
                consumed_json TEXT NOT NULL DEFAULT '{}',
                granted_json TEXT NOT NULL DEFAULT '{}',
                category TEXT NOT NULL DEFAULT '',
                occurred_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

-- table operation_ledger
CREATE TABLE operation_ledger (
                operation_id TEXT NOT NULL,
                action TEXT NOT NULL,
                request_hash TEXT NOT NULL,
                status TEXT NOT NULL,
                result_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(operation_id, action)
            );

-- table partner
CREATE TABLE "partner"(user_id TEXT PRIMARY KEY, "partner_id" TEXT, "affection" INTEGER, "bind_time" TEXT);

-- table partner_cultivation_invites
CREATE TABLE partner_cultivation_invites(invite_id TEXT PRIMARY KEY,inviter_id TEXT NOT NULL,target_id TEXT NOT NULL,count INTEGER NOT NULL,status TEXT NOT NULL,created_at REAL NOT NULL,expires_at REAL NOT NULL,resolved_at REAL);

-- table partner_two_exp_usage
CREATE TABLE partner_two_exp_usage(user_id TEXT PRIMARY KEY,used_count INTEGER NOT NULL DEFAULT 0,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table past_life
CREATE TABLE past_life(user_id TEXT PRIMARY KEY,"state" INTEGER DEFAULT NULL,"stage" INTEGER DEFAULT NULL,"revision" INTEGER DEFAULT NULL,"alloc" TEXT DEFAULT NULL,"accumulated" TEXT DEFAULT NULL,"talent" TEXT DEFAULT NULL,"birth_scenario" TEXT DEFAULT NULL,"total_score" INTEGER DEFAULT NULL,"score_breakdown" TEXT DEFAULT NULL,"event_indices" TEXT DEFAULT NULL,"event_snapshots" TEXT DEFAULT NULL,"early_death_rolls" TEXT DEFAULT NULL,"history" TEXT DEFAULT NULL,"last_run_time" TEXT DEFAULT NULL,"total_runs" INTEGER DEFAULT NULL,"best_ending" TEXT DEFAULT NULL,"best_score" INTEGER DEFAULT NULL,"endings_log" TEXT DEFAULT NULL,"achievement_points" INTEGER DEFAULT NULL);

-- table pet_active_switch_operations
CREATE TABLE pet_active_switch_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,active_uid TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table pet_fusion_breakthrough_operations
CREATE TABLE pet_fusion_breakthrough_operations(operation_id TEXT PRIMARY KEY,payload TEXT,stars INTEGER,exp INTEGER,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table pet_skill_replace_operations
CREATE TABLE pet_skill_replace_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,skill_id TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table pet_travel_start_operations
CREATE TABLE pet_travel_start_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table player_accessory
CREATE TABLE player_accessory (user_id TEXT PRIMARY KEY, equipped TEXT, bag TEXT, preset_1 TEXT, preset_2 TEXT, preset_3 TEXT);

-- table player_dungeon_status
CREATE TABLE player_dungeon_status(user_id TEXT PRIMARY KEY,dungeon_id TEXT,dungeon_name TEXT,dungeon_status TEXT,current_layer INTEGER,total_layers INTEGER,last_reset_date TEXT, "reset_generation" INTEGER NOT NULL DEFAULT 0, "reset_operation_id" TEXT NOT NULL DEFAULT '');

-- table player_pet
CREATE TABLE "player_pet" (user_id TEXT PRIMARY KEY, "active_uid" TEXT DEFAULT NULL, "egg_pity_count" TEXT DEFAULT NULL, "egg_pity_no_mythic_count" TEXT DEFAULT NULL, "travel" TEXT DEFAULT NULL, "active" TEXT DEFAULT NULL, "bag" TEXT DEFAULT NULL);

-- table player_pet_item
CREATE TABLE "player_pet_item" (
                    "id" TEXT PRIMARY KEY,
                    "user_id" TEXT NOT NULL,
                    "uid" TEXT NOT NULL,
                    "is_active" INTEGER DEFAULT 0,
                    "pet_id" TEXT DEFAULT NULL,
                    "stars" INTEGER DEFAULT 1,
                    "exp" INTEGER DEFAULT 0,
                    "total_exp" INTEGER DEFAULT 0,
                    "skill_id" TEXT DEFAULT NULL,
                    "created_at" INTEGER DEFAULT 0,
                    "updated_at" INTEGER DEFAULT 0
                );

-- table rift
CREATE TABLE rift(user_id TEXT PRIMARY KEY, "explore_count" INTEGER DEFAULT 0);

-- table schema_migrations
CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL, applied_at TEXT NOT NULL, duration_ms INTEGER NOT NULL);

-- table sect_fairyland_claim_days
CREATE TABLE sect_fairyland_claim_days(user_id TEXT NOT NULL,sect_id TEXT NOT NULL,claim_day TEXT NOT NULL,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(user_id,sect_id));

-- table sect_fairyland_claim_operations
CREATE TABLE sect_fairyland_claim_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,sect_id TEXT NOT NULL,claim_day TEXT NOT NULL,level INTEGER NOT NULL,minutes INTEGER NOT NULL,detail_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table spirit_vein_lifecycle_operations
CREATE TABLE spirit_vein_lifecycle_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL);

-- table statistics
CREATE TABLE statistics (user_id TEXT PRIMARY KEY, "拍卖出价次数" INTEGER DEFAULT 0, "拍卖出价灵石" INTEGER DEFAULT 0, "拍卖成交次数" INTEGER DEFAULT 0, "拍卖消费灵石" INTEGER DEFAULT 0, "拍卖售出次数" INTEGER DEFAULT 0, "拍卖收入灵石" INTEGER DEFAULT 0, "拍卖手续费消耗" INTEGER DEFAULT 0, "拍卖流拍次数" INTEGER DEFAULT 0, "交易购买" INTEGER DEFAULT 0, "交易出售" INTEGER DEFAULT 0, "拍卖成交" INTEGER DEFAULT 0, "抢灵石成功" INTEGER DEFAULT 0, "抢灵石失败" INTEGER DEFAULT 0, "突破次数" INTEGER DEFAULT 0, "突破成功" INTEGER DEFAULT 0, "突破失败" INTEGER DEFAULT 0, "突破损失修为" INTEGER DEFAULT 0, "师父突破返修" INTEGER DEFAULT 0, "徒弟突破回馈" INTEGER DEFAULT 0, "讨伐世界BOSS" INTEGER DEFAULT 0, "击败世界BOSS" INTEGER DEFAULT 0, "双修次数" INTEGER DEFAULT 0, "切磋胜利" INTEGER DEFAULT 0, "切磋失败" INTEGER DEFAULT 0, "闭关时长" INTEGER DEFAULT 0, "闭关修为" INTEGER DEFAULT 0, "闭关灵石消耗" INTEGER DEFAULT 0, "修炼次数" INTEGER DEFAULT 0, "修炼修为" INTEGER DEFAULT 0, "凡人挖矿次数" INTEGER DEFAULT 0, "灵石获取" INTEGER DEFAULT 0, "闭关次数" INTEGER DEFAULT 0, "师徒清退修为" INTEGER DEFAULT 0, "宠物游历领取" INTEGER DEFAULT 0, "宠物游历次数" INTEGER DEFAULT 0, "宠物游历时长" INTEGER DEFAULT 0, "地图委托完成" INTEGER DEFAULT 0, "洞府收获" INTEGER DEFAULT 0, "祈愿石使用" INTEGER DEFAULT 0, "传承新卡" INTEGER DEFAULT 0, "传承重复卡" INTEGER DEFAULT 0, "思恋流沙使用" INTEGER DEFAULT 0, "思恋结晶获取" INTEGER DEFAULT 0, "传承抽卡" INTEGER DEFAULT 0, "传承抽卡次数" INTEGER DEFAULT 0, "传承抽卡灵石消耗" INTEGER DEFAULT 0, "传承祈愿" INTEGER DEFAULT 0, "传承祈愿次数" INTEGER DEFAULT 0, "思恋结晶消耗" INTEGER DEFAULT 0, "虚神界时间获取" INTEGER DEFAULT 0, "传承保底次数" INTEGER DEFAULT 0, "虚神界闭关时长" INTEGER DEFAULT 0, "虚神界闭关修为" INTEGER DEFAULT 0, "虚神界闭关祝福时长" INTEGER DEFAULT 0, "虚神界闭关次数" INTEGER DEFAULT 0, "虚神界投影次数" INTEGER DEFAULT 0, "炼丹次数" INTEGER DEFAULT NULL, "前尘往事次数" INTEGER DEFAULT 0, "秘境打怪" INTEGER DEFAULT 0, "秘境次数" INTEGER DEFAULT 0, "rift_combat" INTEGER DEFAULT 0, "鬼市购买次数" INTEGER DEFAULT 0, "鬼市购买数量" INTEGER DEFAULT 0, "鬼市消费灵石" INTEGER DEFAULT 0, "鬼市售出次数" INTEGER DEFAULT 0, "鬼市售出数量" INTEGER DEFAULT 0, "鬼市收入灵石" INTEGER DEFAULT 0, "历练次数" INTEGER DEFAULT 0, "魔修入侵参与" INTEGER, "魔修入侵伤害" INTEGER, "魔修入侵击退" INTEGER, "魔修入侵领奖" INTEGER);

-- table status
CREATE TABLE status(user_id TEXT PRIMARY KEY, two_exp_protect TEXT);

-- table task_progress_event_operations
CREATE TABLE task_progress_event_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table task_reward_claim_player_operations
CREATE TABLE task_reward_claim_player_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,payload TEXT NOT NULL,prepared_json TEXT NOT NULL,status TEXT NOT NULL,result_status TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table task_reward_claim_reservations
CREATE TABLE task_reward_claim_reservations(user_id TEXT NOT NULL,cycle TEXT NOT NULL,period TEXT NOT NULL,task_key TEXT NOT NULL,operation_id TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(user_id,cycle,period,task_key),UNIQUE(operation_id,cycle,task_key));

-- table team_cd
CREATE TABLE team_cd(user_id TEXT PRIMARY KEY,join_cd_until TEXT DEFAULT '',had_first_join INTEGER DEFAULT 0);

-- table teams
CREATE TABLE teams(user_id TEXT PRIMARY KEY, "team_id" TEXT DEFAULT NULL, "team_name" TEXT DEFAULT NULL, "group_id" TEXT DEFAULT NULL, "leader" TEXT DEFAULT NULL, "members" TEXT DEFAULT NULL, "create_time" TEXT DEFAULT NULL, "max_members" INTEGER DEFAULT 4, "description" TEXT DEFAULT NULL, "version" INTEGER NOT NULL DEFAULT 0);

-- table tianti_breakthrough_operations
CREATE TABLE tianti_breakthrough_operations (operation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, cultivation_rank INTEGER NOT NULL, roll_success INTEGER NOT NULL, old_level TEXT NOT NULL, new_level TEXT NOT NULL, hp_cost INTEGER NOT NULL, new_hp INTEGER NOT NULL, success INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table tianti_info
CREATE TABLE tianti_info (user_id TEXT PRIMARY KEY, "tianti_level" TEXT, "tianti_hp" TEXT, "last_settle_time" TEXT, "medicine_last_time" TEXT, "medicine_end_time" TEXT, "medicine_effect" TEXT, "medicine_name" TEXT, "opened_qiaoxue" TEXT, "opened_qiaoxue_detail" TEXT, "qiaoxue_stage_opened" TEXT);

-- table tianti_qiaoxue_operations
CREATE TABLE tianti_qiaoxue_operations (operation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, roll INTEGER NOT NULL, qiaoxue_json TEXT NOT NULL, hp_cost INTEGER NOT NULL, new_hp INTEGER NOT NULL, opened_count INTEGER NOT NULL, unlock_limit INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table tianti_settlement_operations
CREATE TABLE tianti_settlement_operations (operation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, sect_level INTEGER NOT NULL, result_status TEXT NOT NULL, detail_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table title
CREATE TABLE title(user_id TEXT PRIMARY KEY, unlocked TEXT, equipped TEXT);

-- table title_feature_migrations
CREATE TABLE title_feature_migrations (version TEXT PRIMARY KEY);

-- table title_transaction_operations
CREATE TABLE title_transaction_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_status TEXT NOT NULL,title_id TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table tower
CREATE TABLE tower (user_id TEXT PRIMARY KEY,current_floor INTEGER DEFAULT 0,max_floor INTEGER DEFAULT 0,score INTEGER DEFAULT 0,weekly_purchases TEXT DEFAULT NULL);

-- table tower_state_operations
CREATE TABLE tower_state_operations (operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,kind TEXT NOT NULL,period_key TEXT NOT NULL,snapshot TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table training
CREATE TABLE training (user_id TEXT PRIMARY KEY,progress INTEGER DEFAULT 0,last_time TEXT DEFAULT NULL,points INTEGER DEFAULT 0,completed INTEGER DEFAULT 0,max_progress INTEGER DEFAULT 0,last_event TEXT DEFAULT '',weekly_purchases TEXT DEFAULT NULL);

-- table training_state_operations
CREATE TABLE training_state_operations (operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,kind TEXT NOT NULL,period_key TEXT NOT NULL,snapshot TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table unseal_data
CREATE TABLE unseal_data(user_id TEXT PRIMARY KEY,count INTEGER,total_cost INTEGER,profit INTEGER,loss INTEGER,shared_profit INTEGER,shared_loss INTEGER,received_profit INTEGER,received_loss INTEGER,last_update TEXT);

-- table world_boss_daily_limit_reset_operations
CREATE TABLE world_boss_daily_limit_reset_operations(business_date TEXT PRIMARY KEY,total INTEGER NOT NULL,completed INTEGER NOT NULL DEFAULT 0,changed INTEGER NOT NULL DEFAULT 0,skipped INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'running',created_at TEXT NOT NULL,updated_at TEXT NOT NULL);

-- table world_boss_daily_limit_reset_targets
CREATE TABLE world_boss_daily_limit_reset_targets(business_date TEXT NOT NULL,user_id TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',previous_integral INTEGER,previous_stone INTEGER,previous_battle_count INTEGER,updated_at TEXT NOT NULL,PRIMARY KEY(business_date,user_id));

-- table world_boss_full_refresh_operations
CREATE TABLE world_boss_full_refresh_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table world_boss_manual_spawn_operations
CREATE TABLE world_boss_manual_spawn_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table world_boss_state
CREATE TABLE world_boss_state(state_key TEXT PRIMARY KEY,bosses TEXT NOT NULL,updated_at TEXT NOT NULL,revision INTEGER NOT NULL DEFAULT 0);

-- table world_event_state
CREATE TABLE world_event_state (user_id TEXT PRIMARY KEY,active INTEGER,status TEXT,event_id TEXT,event_type TEXT,name TEXT,period TEXT,manual INTEGER,bosses TEXT,participants TEXT,claimed TEXT,started_at TEXT,ends_at TEXT,last_result TEXT);

-- table xiangyuan_limit
CREATE TABLE xiangyuan_limit (user_id TEXT PRIMARY KEY,send_count INTEGER NOT NULL DEFAULT 0,receive_count INTEGER NOT NULL DEFAULT 0,last_reset_date TEXT NOT NULL DEFAULT '');

-- table xiuxian_tasks
CREATE TABLE xiuxian_tasks(user_id TEXT PRIMARY KEY, "daily_period" TEXT, "daily_progress" TEXT, "daily_claimed" TEXT, "weekly_period" TEXT, "weekly_progress" TEXT, "weekly_claimed" TEXT);

-- index arena_score_exact_order_v1
CREATE INDEX "arena_score_exact_order_v1" ON "arena" (xiuxian_int_sort_key_compact(COALESCE("score",0)) DESC);

-- index arena_score_exact_rank_v1
CREATE INDEX "arena_score_exact_rank_v1" ON "arena" (CASE WHEN xiuxian_int_cmp(COALESCE("score",0),0) IS NOT NULL THEN xiuxian_int_sort_key_compact(COALESCE("score",0)) END DESC);

-- index boss_integral_exact_order_v1
CREATE INDEX "boss_integral_exact_order_v1" ON "boss_limit" (xiuxian_int_sort_key_compact(COALESCE("integral",0)) DESC) WHERE user_id IS NOT NULL AND TRIM(CAST(user_id AS TEXT))<>'';

-- index boss_integral_exact_rank_v1
CREATE INDEX "boss_integral_exact_rank_v1" ON "boss_limit" (CASE WHEN xiuxian_int_cmp(COALESCE("integral",0),0) IS NOT NULL THEN xiuxian_int_sort_key_compact(COALESCE("integral",0)) END DESC) WHERE user_id IS NOT NULL AND TRIM(CAST(user_id AS TEXT))<>'';

-- index direct_breakthrough_pending_outbox
CREATE INDEX direct_breakthrough_pending_outbox ON domain_outbox(attempts,created_at,event_id) WHERE event_type='base.direct_breakthrough.effects' AND status='pending';

-- index dungeon_reset_business_date_idx
CREATE INDEX dungeon_reset_business_date_idx ON dungeon_reset_operations(business_date,generation);

-- index dungeon_reset_operation_id_uq
CREATE UNIQUE INDEX dungeon_reset_operation_id_uq ON dungeon_reset_operations(operation_id);

-- index dungeon_team_invites_expiry_idx
CREATE INDEX dungeon_team_invites_expiry_idx ON dungeon_team_invites(expires_at,invite_id) WHERE status='pending' AND consumed_at IS NULL;

-- index dungeon_team_members_member_idx
CREATE INDEX dungeon_team_members_member_idx ON dungeon_team_members(member_id,team_id);

-- index dungeon_teams_leader_idx
CREATE INDEX dungeon_teams_leader_idx ON teams(leader,user_id);

-- index idx_dungeon_team_invites_pending
CREATE INDEX idx_dungeon_team_invites_pending ON dungeon_team_invites(invitee_id,status,expires_at);

-- index idx_player_pet_item_user_active
CREATE INDEX "idx_player_pet_item_user_active" ON "player_pet_item" ("user_id", "is_active");

-- index idx_player_pet_item_user_uid
CREATE UNIQUE INDEX "idx_player_pet_item_user_uid" ON "player_pet_item" ("user_id", "uid");

-- index idx_task_reward_claim_reservations_operation
CREATE INDEX idx_task_reward_claim_reservations_operation ON task_reward_claim_reservations(operation_id);

-- index map_nearby_position_text_uid
CREATE INDEX map_nearby_position_text_uid ON map_status(realm,heaven,node_id,CAST(user_id AS TEXT));

-- index partner_invite_pending_inviter
CREATE UNIQUE INDEX partner_invite_pending_inviter ON partner_cultivation_invites(inviter_id) WHERE status='pending';

-- index partner_invite_pending_target
CREATE UNIQUE INDEX partner_invite_pending_target ON partner_cultivation_invites(target_id) WHERE status='pending';

-- index training_completed_exact_rank_v1
CREATE INDEX "training_completed_exact_rank_v1" ON "training" (CASE WHEN xiuxian_int_cmp(COALESCE("completed",0),0) IS NOT NULL THEN xiuxian_int_sort_key_compact(COALESCE("completed",0)) END DESC) WHERE user_id IS NOT NULL AND TRIM(CAST(user_id AS TEXT))<>'';

-- index training_completed_rank_idx
CREATE INDEX training_completed_rank_idx ON training(CAST(COALESCE(completed,0) AS INTEGER) DESC);

-- index training_points_exact_rank_v1
CREATE INDEX "training_points_exact_rank_v1" ON "training" (CASE WHEN xiuxian_int_cmp(COALESCE("points",0),0) IS NOT NULL THEN xiuxian_int_sort_key_compact(COALESCE("points",0)) END DESC) WHERE user_id IS NOT NULL AND TRIM(CAST(user_id AS TEXT))<>'';

-- index training_points_rank_idx
CREATE INDEX training_points_rank_idx ON training(CAST(COALESCE(points,0) AS INTEGER) DESC);

-- DATABASE data/xiuxian/trade.db => OWNER trade
-- tables=17 schema_sha256=97826ea7012dc3d36b4de5fcf2d19f5d929848d533468ff92efd916361d67178

-- table admin_id_swap_step_receipts
CREATE TABLE admin_id_swap_step_receipts(operation_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,updated_cells INTEGER NOT NULL,created_at TEXT NOT NULL);

-- table admin_id_update_step_receipts
CREATE TABLE admin_id_update_step_receipts(operation_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,updated_cells INTEGER NOT NULL,created_at TEXT NOT NULL);

-- table auction_current
CREATE TABLE auction_current (
                    id TEXT PRIMARY KEY,
                    item_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    start_price INTEGER NOT NULL,
                    current_price INTEGER NOT NULL,
                    seller_id TEXT NOT NULL,
                    seller_name TEXT NOT NULL,
                    bids TEXT DEFAULT '{}',
                    bid_times TEXT DEFAULT '{}',
                    is_system INTEGER DEFAULT 0,
                    last_bid_time REAL DEFAULT NULL
                );

-- table auction_history
CREATE TABLE auction_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    auction_id TEXT NOT NULL,
                    item_id INTEGER NOT NULL,
                    item_name TEXT NOT NULL,
                    start_price INTEGER NOT NULL,
                    final_price INTEGER,
                    seller_id TEXT NOT NULL,
                    seller_name TEXT NOT NULL,
                    winner_id TEXT,
                    winner_name TEXT,
                    status TEXT NOT NULL,
                    fee INTEGER,
                    seller_earnings INTEGER,
                    start_time REAL NOT NULL,
                    end_time REAL NOT NULL
                );

-- table auction_player_upload
CREATE TABLE auction_player_upload (
                    user_id TEXT NOT NULL,
                    item_id INTEGER NOT NULL,
                    item_name TEXT NOT NULL,
                    start_price INTEGER NOT NULL,
                    user_name TEXT NOT NULL,
                    PRIMARY KEY (user_id, item_id)
                );

-- table domain_outbox
CREATE TABLE domain_outbox (
                event_id TEXT PRIMARY KEY,
                aggregate_type TEXT NOT NULL,
                aggregate_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

-- table guishi_expired_order_operations
CREATE TABLE guishi_expired_order_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,order_id TEXT NOT NULL,user_id TEXT NOT NULL,goods_id INTEGER NOT NULL,item_name TEXT NOT NULL,goods_type TEXT NOT NULL,refunded_quantity INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table guishi_immediate_match_requests
CREATE TABLE guishi_immediate_match_requests (order_id TEXT PRIMARY KEY,order_type TEXT NOT NULL,user_id TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',reason TEXT NOT NULL DEFAULT '',subject TEXT NOT NULL DEFAULT '',qiugou_order_id TEXT NOT NULL DEFAULT '',baitan_order_id TEXT NOT NULL DEFAULT '');

-- table guishi_info
CREATE TABLE guishi_info (
                    user_id TEXT PRIMARY KEY,
                    stored_stone INTEGER DEFAULT 0,
                    items TEXT DEFAULT '{}'
                );

-- table guishi_item
CREATE TABLE guishi_item (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    item_id INTEGER,
                    item_name TEXT,
                    item_type TEXT,
                    price INTEGER,
                    quantity INTEGER,
                    filled_quantity INTEGER DEFAULT 0
                );

-- table guishi_match_operations
CREATE TABLE guishi_match_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table guishi_order_cancel_operations
CREATE TABLE guishi_order_cancel_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,order_id TEXT NOT NULL,order_type TEXT NOT NULL,user_id TEXT NOT NULL,goods_id INTEGER NOT NULL,item_name TEXT NOT NULL,goods_type TEXT NOT NULL,refunded_quantity INTEGER NOT NULL,refunded_stone INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table guishi_order_create_operations
CREATE TABLE guishi_order_create_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,order_id TEXT NOT NULL,order_type TEXT NOT NULL,amount INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table operation_audit
CREATE TABLE operation_audit (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                operation_id TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL,
                before_json TEXT NOT NULL DEFAULT '{}',
                after_json TEXT NOT NULL DEFAULT '{}',
                consumed_json TEXT NOT NULL DEFAULT '{}',
                granted_json TEXT NOT NULL DEFAULT '{}',
                category TEXT NOT NULL DEFAULT '',
                occurred_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

-- table operation_ledger
CREATE TABLE operation_ledger (
                operation_id TEXT NOT NULL,
                action TEXT NOT NULL,
                request_hash TEXT NOT NULL,
                status TEXT NOT NULL,
                result_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(operation_id, action)
            );

-- table schema_migrations
CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL, applied_at TEXT NOT NULL, duration_ms INTEGER NOT NULL);

-- table xianshi_item
CREATE TABLE xianshi_item (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    goods_id INTEGER,
                    name TEXT,
                    type TEXT,
                    price INTEGER,
                    quantity INTEGER
                );

-- index direct_breakthrough_pending_outbox
CREATE INDEX direct_breakthrough_pending_outbox ON domain_outbox(attempts,created_at,event_id) WHERE event_type='base.direct_breakthrough.effects' AND status='pending';

-- DATABASE data/xiuxian/xiuxian.db => OWNER game
-- tables=397 schema_sha256=a45ad1c668aeb691e47d5a241ce8917f8d8ceb6e9d4821f583ab4b64749b80aa

-- table accessory_package_operations
CREATE TABLE accessory_package_operations (
                operation_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                package_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                rewards_json TEXT NOT NULL,
                accessories_json TEXT NOT NULL,
                before_json TEXT NOT NULL,
                status TEXT NOT NULL,
                error TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            , max_goods_num INTEGER NOT NULL DEFAULT 0, accessory_limit INTEGER NOT NULL DEFAULT 0);

-- table accessory_transaction_operations
CREATE TABLE accessory_transaction_operations(operation_id TEXT PRIMARY KEY,action TEXT NOT NULL,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table activity_boss_damage
CREATE TABLE activity_boss_damage (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,total_damage INTEGER NOT NULL DEFAULT 0,update_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id));

-- table activity_boss_fight_log
CREATE TABLE activity_boss_fight_log (id INTEGER PRIMARY KEY AUTOINCREMENT,activity_key TEXT NOT NULL,user_id TEXT NOT NULL,damage INTEGER NOT NULL DEFAULT 0,fight_date TEXT DEFAULT '',source TEXT DEFAULT '',create_time TEXT DEFAULT '');

-- table activity_boss_milestone
CREATE TABLE activity_boss_milestone (activity_key TEXT NOT NULL,milestone_key TEXT NOT NULL,unlocked_time TEXT DEFAULT '',PRIMARY KEY(activity_key,milestone_key));

-- table activity_boss_milestone_claim
CREATE TABLE activity_boss_milestone_claim (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,milestone_key TEXT NOT NULL,create_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id,milestone_key));

-- table activity_boss_milestone_claim_operations
CREATE TABLE activity_boss_milestone_claim_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,request_json TEXT NOT NULL,result_json TEXT NOT NULL DEFAULT '{}',result_status TEXT NOT NULL DEFAULT 'started',status TEXT NOT NULL DEFAULT 'started',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table activity_boss_milestone_claim_reservations
CREATE TABLE activity_boss_milestone_claim_reservations(activity_key TEXT NOT NULL,user_id TEXT NOT NULL,milestone_key TEXT NOT NULL,operation_id TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(activity_key,user_id,milestone_key),UNIQUE(operation_id,milestone_key));

-- table activity_boss_rank_claim
CREATE TABLE activity_boss_rank_claim (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,tier_key TEXT NOT NULL,create_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id,tier_key));

-- table activity_boss_rank_claim_operations
CREATE TABLE activity_boss_rank_claim_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,request_json TEXT NOT NULL,result_json TEXT NOT NULL DEFAULT '{}',result_status TEXT NOT NULL DEFAULT 'started',status TEXT NOT NULL DEFAULT 'started',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table activity_boss_rank_claim_reservations
CREATE TABLE activity_boss_rank_claim_reservations(activity_key TEXT NOT NULL,user_id TEXT NOT NULL,tier_key TEXT NOT NULL,operation_id TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(activity_key,user_id,tier_key),UNIQUE(operation_id,tier_key));

-- table activity_boss_settlement_operations
CREATE TABLE activity_boss_settlement_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,damage INTEGER NOT NULL,hp_left INTEGER NOT NULL,max_hp INTEGER NOT NULL,fight_count INTEGER NOT NULL,inventory INTEGER,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table activity_boss_state
CREATE TABLE activity_boss_state (activity_key TEXT PRIMARY KEY,hp_left INTEGER NOT NULL,max_hp INTEGER NOT NULL,update_time TEXT DEFAULT '');

-- table activity_claim_all_operations
CREATE TABLE activity_claim_all_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,status TEXT NOT NULL,result_json TEXT NOT NULL DEFAULT '',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table activity_claim_all_steps
CREATE TABLE activity_claim_all_steps(operation_id TEXT NOT NULL,step_name TEXT NOT NULL,ordinal INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'pending',attempts INTEGER NOT NULL DEFAULT 0,ok INTEGER,result_text TEXT NOT NULL DEFAULT '',error_text TEXT NOT NULL DEFAULT '',updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(operation_id,step_name));

-- table activity_collect_claim
CREATE TABLE activity_collect_claim (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,phrase TEXT NOT NULL,count INTEGER NOT NULL DEFAULT 0,update_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id,phrase));

-- table activity_collect_drop_log
CREATE TABLE activity_collect_drop_log (id INTEGER PRIMARY KEY AUTOINCREMENT,activity_key TEXT NOT NULL,user_id TEXT NOT NULL,event_key TEXT NOT NULL,word_char TEXT NOT NULL,drop_date TEXT DEFAULT '',create_time TEXT DEFAULT '');

-- table activity_collect_exchange_operations
CREATE TABLE activity_collect_exchange_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table activity_collect_inventory
CREATE TABLE activity_collect_inventory (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,word_char TEXT NOT NULL,count INTEGER NOT NULL DEFAULT 0,update_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id,word_char));

-- table activity_collect_pity_state
CREATE TABLE activity_collect_pity_state (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,event_key TEXT NOT NULL,miss_count INTEGER NOT NULL DEFAULT 0,update_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id,event_key));

-- table activity_collect_synthesis_operations
CREATE TABLE activity_collect_synthesis_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL);

-- table activity_event_operations
CREATE TABLE activity_event_operations(event_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,created_at TEXT NOT NULL);

-- table activity_feature_migrations
CREATE TABLE activity_feature_migrations (version TEXT PRIMARY KEY);

-- table activity_item_inventory
CREATE TABLE activity_item_inventory (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,item_id TEXT NOT NULL,count INTEGER NOT NULL DEFAULT 0,update_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id,item_id));

-- table activity_pass_balance
CREATE TABLE activity_pass_balance (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,exp INTEGER NOT NULL DEFAULT 0,total_exp INTEGER NOT NULL DEFAULT 0,level INTEGER NOT NULL DEFAULT 0,update_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id));

-- table activity_pass_event_log
CREATE TABLE activity_pass_event_log (id INTEGER PRIMARY KEY AUTOINCREMENT,activity_key TEXT NOT NULL,user_id TEXT NOT NULL,event_key TEXT NOT NULL,exp INTEGER NOT NULL DEFAULT 0,record_date TEXT DEFAULT '',create_time TEXT DEFAULT '');

-- table activity_pass_reward_claim
CREATE TABLE activity_pass_reward_claim (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,level INTEGER NOT NULL,create_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id,level));

-- table activity_pass_reward_claim_operations
CREATE TABLE activity_pass_reward_claim_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,request_json TEXT NOT NULL,result_json TEXT NOT NULL DEFAULT '[]',result_status TEXT NOT NULL DEFAULT 'started',status TEXT NOT NULL DEFAULT 'started',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table activity_pass_reward_claim_reservations
CREATE TABLE activity_pass_reward_claim_reservations(activity_key TEXT NOT NULL,user_id TEXT NOT NULL,level INTEGER NOT NULL,operation_id TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(activity_key,user_id,level),UNIQUE(operation_id,level));

-- table activity_point_balance
CREATE TABLE activity_point_balance (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,points INTEGER NOT NULL DEFAULT 0,total_points INTEGER NOT NULL DEFAULT 0,update_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id));

-- table activity_point_event_log
CREATE TABLE activity_point_event_log (id INTEGER PRIMARY KEY AUTOINCREMENT,activity_key TEXT NOT NULL,user_id TEXT NOT NULL,event_key TEXT NOT NULL,points INTEGER NOT NULL DEFAULT 0,record_date TEXT DEFAULT '',create_time TEXT DEFAULT '');

-- table activity_point_purchase
CREATE TABLE activity_point_purchase (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,item_key TEXT NOT NULL,count INTEGER NOT NULL DEFAULT 0,update_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id,item_key));

-- table activity_point_purchase_operations
CREATE TABLE activity_point_purchase_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,quantity INTEGER NOT NULL,cost INTEGER NOT NULL,points INTEGER NOT NULL,personal_count INTEGER NOT NULL,total_count INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table activity_rank_claim
CREATE TABLE activity_rank_claim (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,board_key TEXT NOT NULL,tier_key TEXT NOT NULL,reward TEXT DEFAULT '',create_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id,board_key,tier_key));

-- table activity_reward_feature_migrations
CREATE TABLE activity_reward_feature_migrations (version TEXT PRIMARY KEY);

-- table activity_sign_log
CREATE TABLE activity_sign_log (id INTEGER PRIMARY KEY AUTOINCREMENT,user_id TEXT NOT NULL,sign_date TEXT NOT NULL,day_index INTEGER NOT NULL DEFAULT 0,reward TEXT DEFAULT '',milestone_reward TEXT DEFAULT '',reward_status TEXT DEFAULT '',reward_message TEXT DEFAULT '',create_time TEXT DEFAULT '',finish_time TEXT DEFAULT '',UNIQUE(user_id,sign_date));

-- table activity_sign_settlement_operations
CREATE TABLE activity_sign_settlement_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,sign_days INTEGER NOT NULL,total_sign_days INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table activity_stage_claim
CREATE TABLE activity_stage_claim (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,stage_key TEXT NOT NULL,reward TEXT DEFAULT '',create_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id,stage_key));

-- table activity_task_claim_log
CREATE TABLE activity_task_claim_log (id INTEGER PRIMARY KEY AUTOINCREMENT,activity_key TEXT NOT NULL,user_id TEXT NOT NULL,scope_type TEXT NOT NULL,scope_key TEXT NOT NULL,task_key TEXT NOT NULL,reward TEXT DEFAULT '',create_time TEXT DEFAULT '');

-- table activity_task_progress
CREATE TABLE activity_task_progress (activity_key TEXT NOT NULL,user_id TEXT NOT NULL,scope_type TEXT NOT NULL,scope_key TEXT NOT NULL,task_key TEXT NOT NULL,progress INTEGER NOT NULL DEFAULT 0,target INTEGER NOT NULL DEFAULT 1,claimed INTEGER NOT NULL DEFAULT 0,claim_time TEXT DEFAULT '',update_time TEXT DEFAULT '',PRIMARY KEY(activity_key,user_id,scope_type,scope_key,task_key));

-- table activity_task_reward_claim_operations
CREATE TABLE activity_task_reward_claim_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,request_json TEXT NOT NULL,result_json TEXT NOT NULL DEFAULT '[]',result_status TEXT NOT NULL DEFAULT 'started',status TEXT NOT NULL DEFAULT 'started',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table activity_task_reward_claim_reservations
CREATE TABLE activity_task_reward_claim_reservations(activity_key TEXT NOT NULL,user_id TEXT NOT NULL,scope_type TEXT NOT NULL,scope_key TEXT NOT NULL,task_key TEXT NOT NULL,operation_id TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(activity_key,user_id,scope_type,scope_key,task_key),UNIQUE(operation_id,scope_type,scope_key,task_key));

-- table activity_user
CREATE TABLE activity_user (user_id TEXT PRIMARY KEY,sign_days INTEGER NOT NULL DEFAULT 0,last_sign_date TEXT DEFAULT '',total_sign_days INTEGER NOT NULL DEFAULT 0,create_time TEXT DEFAULT '',update_time TEXT DEFAULT '');

-- table admin_accessory_batch_operations
CREATE TABLE admin_accessory_batch_operations(operation_id TEXT PRIMARY KEY,action TEXT NOT NULL,payload TEXT NOT NULL,total INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'running',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_accessory_batch_progress
CREATE TABLE admin_accessory_batch_progress(operation_id TEXT NOT NULL,user_id TEXT NOT NULL,status TEXT NOT NULL,affected_quantity INTEGER NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(operation_id,user_id));

-- table admin_accessory_batch_targets
CREATE TABLE admin_accessory_batch_targets(operation_id TEXT NOT NULL,user_id TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',affected_quantity INTEGER NOT NULL DEFAULT 0,result_json TEXT NOT NULL DEFAULT '{}',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(operation_id,user_id),FOREIGN KEY(operation_id) REFERENCES admin_accessory_batch_operations(operation_id));

-- table admin_accessory_operations
CREATE TABLE admin_accessory_operations(operation_id TEXT PRIMARY KEY,action TEXT NOT NULL,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_asset_feature_migrations
CREATE TABLE admin_asset_feature_migrations (version TEXT PRIMARY KEY);

-- table admin_blackhouse_imports
CREATE TABLE admin_blackhouse_imports(import_key TEXT PRIMARY KEY,imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table admin_blackhouse_status_operations
CREATE TABLE admin_blackhouse_status_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_blackhouse_users
CREATE TABLE admin_blackhouse_users(user_id TEXT PRIMARY KEY,name TEXT NOT NULL DEFAULT '',reason TEXT NOT NULL DEFAULT '',updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table admin_exp_adjustment_operations
CREATE TABLE admin_exp_adjustment_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,previous_exp INTEGER NOT NULL,final_exp INTEGER NOT NULL,applied_delta INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_exp_batch_adjustment_operations
CREATE TABLE admin_exp_batch_adjustment_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,affected_users INTEGER NOT NULL,applied_delta INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_feature_migrations
CREATE TABLE admin_feature_migrations (version TEXT PRIMARY KEY);

-- table admin_id_swap_operations
CREATE TABLE admin_id_swap_operations(operation_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,id1 TEXT NOT NULL,id2 TEXT NOT NULL,temp_id TEXT NOT NULL,directory_id1_present INTEGER NOT NULL,directory_id2_present INTEGER NOT NULL,directory_phase TEXT NOT NULL DEFAULT 'pending',status TEXT NOT NULL DEFAULT 'started',completed_databases TEXT NOT NULL DEFAULT '[]',last_error TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL,updated_at TEXT NOT NULL,CHECK(directory_phase IN ('pending','first_moved','second_moved','completed')) ,CHECK(status IN ('started','needs_reconcile','applied','rejected')));

-- table admin_id_swap_step_receipts
CREATE TABLE admin_id_swap_step_receipts(operation_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,updated_cells INTEGER NOT NULL,created_at TEXT NOT NULL);

-- table admin_id_update_operations
CREATE TABLE admin_id_update_operations(operation_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,old_id TEXT NOT NULL,new_id TEXT NOT NULL,target_columns_json TEXT NOT NULL,directory_old_present INTEGER NOT NULL,directory_phase TEXT NOT NULL DEFAULT 'pending',status TEXT NOT NULL DEFAULT 'started',completed_databases TEXT NOT NULL DEFAULT '[]',last_error TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL,updated_at TEXT NOT NULL,CHECK(directory_phase IN ('pending','completed')),CHECK(status IN ('started','needs_reconcile','applied','rejected')));

-- table admin_id_update_step_receipts
CREATE TABLE admin_id_update_step_receipts(operation_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,updated_cells INTEGER NOT NULL,created_at TEXT NOT NULL);

-- table admin_impart_stone_batch_operations
CREATE TABLE admin_impart_stone_batch_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,total INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'running',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_impart_stone_batch_progress
CREATE TABLE admin_impart_stone_batch_progress(operation_id TEXT NOT NULL,user_id TEXT NOT NULL,status TEXT NOT NULL,applied_delta INTEGER NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(operation_id,user_id));

-- table admin_impart_stone_batch_targets
CREATE TABLE admin_impart_stone_batch_targets(operation_id TEXT NOT NULL,user_id TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',applied_delta INTEGER NOT NULL DEFAULT 0,result_json TEXT NOT NULL DEFAULT '{}',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(operation_id,user_id),FOREIGN KEY(operation_id) REFERENCES admin_impart_stone_batch_operations(operation_id));

-- table admin_impart_stone_operations
CREATE TABLE admin_impart_stone_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,previous_stone INTEGER NOT NULL,final_stone INTEGER NOT NULL,applied_delta INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, "previous_stone_exact" TEXT, "previous_stone_precision_state" TEXT NOT NULL DEFAULT 'exact', "final_stone_exact" TEXT, "final_stone_precision_state" TEXT NOT NULL DEFAULT 'exact', "applied_delta_exact" TEXT, "applied_delta_precision_state" TEXT NOT NULL DEFAULT 'exact');

-- table admin_item_batch_grant_operations
CREATE TABLE admin_item_batch_grant_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,total INTEGER NOT NULL,completed INTEGER NOT NULL DEFAULT 0,added INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'running',created_at TEXT NOT NULL,updated_at TEXT NOT NULL);

-- table admin_item_batch_grant_progress
CREATE TABLE admin_item_batch_grant_progress(operation_id TEXT NOT NULL,user_id TEXT NOT NULL,added INTEGER NOT NULL,PRIMARY KEY(operation_id,user_id));

-- table admin_item_batch_operations
CREATE TABLE admin_item_batch_operations(operation_id TEXT PRIMARY KEY,action TEXT NOT NULL,payload TEXT NOT NULL,total INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'running',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_item_batch_targets
CREATE TABLE admin_item_batch_targets(operation_id TEXT NOT NULL,user_id TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',added_quantity INTEGER NOT NULL DEFAULT 0,removed_quantity INTEGER NOT NULL DEFAULT 0,result_json TEXT NOT NULL DEFAULT '{}',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(operation_id,user_id),FOREIGN KEY(operation_id) REFERENCES admin_item_batch_operations(operation_id));

-- table admin_item_destroy_operations
CREATE TABLE admin_item_destroy_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,previous_quantity INTEGER NOT NULL,final_quantity INTEGER NOT NULL,removed_quantity INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_item_grant_operations
CREATE TABLE admin_item_grant_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,user_id TEXT NOT NULL,item_id INTEGER NOT NULL,previous_quantity INTEGER NOT NULL,final_quantity INTEGER NOT NULL,granted_quantity INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_level_change_operations
CREATE TABLE admin_level_change_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_player_status_batch_reset_operations
CREATE TABLE admin_player_status_batch_reset_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,total INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'running',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,operator_id TEXT NOT NULL DEFAULT '',max_stamina INTEGER NOT NULL DEFAULT 0);

-- table admin_player_status_batch_reset_progress
CREATE TABLE admin_player_status_batch_reset_progress(operation_id TEXT NOT NULL,user_id TEXT NOT NULL,status TEXT NOT NULL,reset_applied INTEGER NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(operation_id,user_id));

-- table admin_player_status_batch_reset_targets
CREATE TABLE admin_player_status_batch_reset_targets(operation_id TEXT NOT NULL,user_id TEXT NOT NULL,ordinal INTEGER NOT NULL,PRIMARY KEY(operation_id,user_id));

-- table admin_player_status_reset_operations
CREATE TABLE admin_player_status_reset_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,previous_state TEXT NOT NULL,final_state TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_qqid_batch_entries
CREATE TABLE admin_qqid_batch_entries(batch_id TEXT NOT NULL REFERENCES admin_qqid_batches(batch_id),source_id TEXT NOT NULL,ordinal INTEGER NOT NULL,target_id TEXT,child_operation_id TEXT NOT NULL UNIQUE,attempt INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'pending',result_json TEXT NOT NULL DEFAULT '{}',PRIMARY KEY(batch_id,source_id),UNIQUE(batch_id,ordinal),CHECK(status IN ('pending','resolved','applied','unchanged','resolve_failed','conflict','failed')));

-- table admin_qqid_batch_requests
CREATE TABLE admin_qqid_batch_requests(request_id TEXT PRIMARY KEY,batch_id TEXT NOT NULL REFERENCES admin_qqid_batches(batch_id));

-- table admin_qqid_batches
CREATE TABLE admin_qqid_batches(batch_id TEXT PRIMARY KEY,operator_id TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'active',total INTEGER NOT NULL CHECK(total>=0),created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,CHECK(status IN ('active','completed')));

-- table admin_root_change_operations
CREATE TABLE admin_root_change_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_stone_adjustment_operations
CREATE TABLE admin_stone_adjustment_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,previous_stone INTEGER NOT NULL,final_stone INTEGER NOT NULL,applied_delta INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table admin_stone_batch_operations
CREATE TABLE admin_stone_batch_operations(operation_id TEXT PRIMARY KEY,operator_id TEXT NOT NULL,requested_delta INTEGER NOT NULL,payload TEXT NOT NULL,total INTEGER NOT NULL,completed INTEGER NOT NULL DEFAULT 0,applied_delta REAL NOT NULL DEFAULT 0,affected_users INTEGER NOT NULL DEFAULT 0,skipped_users INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'running',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table admin_stone_batch_progress
CREATE TABLE admin_stone_batch_progress(operation_id TEXT NOT NULL,user_id TEXT NOT NULL,status TEXT NOT NULL,previous_stone REAL,final_stone REAL,applied_delta REAL NOT NULL DEFAULT 0,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(operation_id,user_id),FOREIGN KEY(operation_id) REFERENCES admin_stone_batch_operations(operation_id));

-- table admin_training_reset_operations
CREATE TABLE admin_training_reset_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,reset_date TEXT NOT NULL,total INTEGER NOT NULL,completed INTEGER NOT NULL DEFAULT 0,changed INTEGER NOT NULL DEFAULT 0,skipped INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'running',created_at TEXT NOT NULL,updated_at TEXT NOT NULL);

-- table admin_training_reset_targets
CREATE TABLE admin_training_reset_targets(operation_id TEXT NOT NULL,user_id TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',previous_state TEXT,updated_at TEXT NOT NULL,PRIMARY KEY(operation_id,user_id));

-- table alchemy_operations
CREATE TABLE alchemy_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,user_id TEXT NOT NULL,reward_stone INTEGER NOT NULL,consumed TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table arena_challenge_purchase_operations
CREATE TABLE arena_challenge_purchase_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,amount INTEGER NOT NULL,cost INTEGER NOT NULL,stone INTEGER NOT NULL,bought INTEGER NOT NULL,extra INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table arena_challenge_settlement_operations
CREATE TABLE arena_challenge_settlement_operations(operation_id TEXT PRIMARY KEY,challenger_id TEXT NOT NULL,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table arena_challenge_ticket_operations
CREATE TABLE arena_challenge_ticket_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,used_tickets INTEGER NOT NULL,item_remaining INTEGER NOT NULL,challenges_used INTEGER NOT NULL,challenges_remaining INTEGER NOT NULL,challenge_cap INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table arena_feature_migrations
CREATE TABLE arena_feature_migrations (version TEXT PRIMARY KEY);

-- table arena_purchase_operations
CREATE TABLE arena_purchase_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,quantity INTEGER NOT NULL,cost INTEGER NOT NULL,honor_points INTEGER NOT NULL,purchased INTEGER NOT NULL,inventory INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, status TEXT NOT NULL DEFAULT 'needs_reconcile', result_json TEXT);

-- table arena_season_reward_operations
CREATE TABLE arena_season_reward_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,season_key TEXT NOT NULL,user_id TEXT NOT NULL,honor INTEGER NOT NULL,honor_points INTEGER NOT NULL,total_honor_earned INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,UNIQUE(season_key,user_id));

-- table auction_bid_operations
CREATE TABLE auction_bid_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,auction_id TEXT,bidder_id TEXT,bid_price INTEGER,debit INTEGER,refunded_bidder TEXT,refunded_amount INTEGER);

-- table auction_current
CREATE TABLE auction_current (id TEXT PRIMARY KEY,item_id INTEGER NOT NULL,name TEXT NOT NULL,start_price INTEGER NOT NULL,current_price INTEGER NOT NULL,seller_id TEXT NOT NULL,seller_name TEXT NOT NULL,bids TEXT DEFAULT '{}',bid_times TEXT DEFAULT '{}',is_system INTEGER DEFAULT 0,last_bid_time REAL DEFAULT NULL);

-- table auction_feature_migrations
CREATE TABLE auction_feature_migrations (version TEXT PRIMARY KEY);

-- table auction_history
CREATE TABLE auction_history (id INTEGER PRIMARY KEY AUTOINCREMENT,auction_id TEXT NOT NULL,item_id INTEGER NOT NULL,item_name TEXT NOT NULL,start_price INTEGER NOT NULL,final_price INTEGER,seller_id TEXT NOT NULL,seller_name TEXT NOT NULL,winner_id TEXT,winner_name TEXT,status TEXT NOT NULL,fee INTEGER,seller_earnings INTEGER,start_time REAL NOT NULL,end_time REAL NOT NULL);

-- table auction_pending_claim_operations
CREATE TABLE auction_pending_claim_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,user_id TEXT NOT NULL,claimed_count INTEGER NOT NULL DEFAULT 0,blocked_count INTEGER NOT NULL DEFAULT 0,result TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table auction_pending_items
CREATE TABLE auction_pending_items (id INTEGER PRIMARY KEY AUTOINCREMENT,auction_id TEXT NOT NULL,item_id INTEGER NOT NULL,item_name TEXT NOT NULL,item_type TEXT NOT NULL,owner_id TEXT NOT NULL,owner_name TEXT NOT NULL,role TEXT NOT NULL,reason TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,claimed_at TEXT,claim_operation_id TEXT,UNIQUE(auction_id,role));

-- table auction_queue_operations
CREATE TABLE auction_queue_operations (operation_id TEXT PRIMARY KEY,action TEXT NOT NULL,user_id TEXT NOT NULL,item_id INTEGER NOT NULL,item_name TEXT NOT NULL,start_price INTEGER NOT NULL,user_name TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table auction_session_operations
CREATE TABLE auction_session_operations (operation_id TEXT PRIMARY KEY,action TEXT NOT NULL,payload TEXT NOT NULL,result TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table auction_sessions
CREATE TABLE auction_sessions (session_id TEXT PRIMARY KEY,status TEXT NOT NULL,start_time REAL NOT NULL,end_time REAL NOT NULL,items_count INTEGER NOT NULL,start_operation_id TEXT NOT NULL UNIQUE,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,finish_operation_id TEXT,settled_at REAL);

-- table auction_settlement_operations
CREATE TABLE auction_settlement_operations (
                auction_id TEXT PRIMARY KEY,
                item_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                seller_id TEXT NOT NULL,
                seller_name TEXT NOT NULL,
                winner_id TEXT,
                winner_name TEXT,
                final_price INTEGER,
                fee INTEGER NOT NULL,
                seller_earnings INTEGER NOT NULL,
                start_price INTEGER NOT NULL,
                start_time REAL NOT NULL,
                end_time REAL NOT NULL,
                is_system INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

-- table back
CREATE TABLE "back" (
      "user_id" TEXT NOT NULL,
      "goods_id" INTEGER NOT NULL,
      "goods_name" TEXT,
      "goods_type" TEXT,
      "goods_num" INTEGER,
      "create_time" TEXT,
      "update_time" TEXT,
      "remake" TEXT,
      "day_num" INTEGER DEFAULT 0,
      "all_num" INTEGER DEFAULT 0,
      "action_time" TEXT,
      "state" INTEGER DEFAULT 0
    , bind_num INTEGER DEFAULT 0);

-- table back_feature_migrations
CREATE TABLE back_feature_migrations (version TEXT PRIMARY KEY);

-- table back_item_use_operations
CREATE TABLE back_item_use_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,user_id TEXT NOT NULL,item_id INTEGER NOT NULL,quantity INTEGER NOT NULL,item_remaining INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table backpack_repair_tasks
CREATE TABLE backpack_repair_tasks(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,catalog_json TEXT NOT NULL,max_goods_num INTEGER NOT NULL,targets_json TEXT NOT NULL,next_index INTEGER NOT NULL DEFAULT 0,total INTEGER NOT NULL,quantity_fixed INTEGER NOT NULL DEFAULT 0,bind_fixed INTEGER NOT NULL DEFAULT 0,name_fixed INTEGER NOT NULL DEFAULT 0,equipment_fixed INTEGER NOT NULL DEFAULT 0,missing_definitions INTEGER NOT NULL DEFAULT 0,details_json TEXT NOT NULL DEFAULT '[]',status TEXT NOT NULL DEFAULT 'running',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table bank_account_legacy_migration_audit
CREATE TABLE bank_account_legacy_migration_audit (source_table TEXT PRIMARY KEY,source_rows INTEGER NOT NULL,imported_rows INTEGER NOT NULL,retained_rows INTEGER NOT NULL,applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table bank_account_operations
CREATE TABLE bank_account_operations (operation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, payload TEXT NOT NULL, deposited INTEGER NOT NULL, interest INTEGER NOT NULL, wallet_after INTEGER NOT NULL, saved_after INTEGER NOT NULL, created_at TEXT NOT NULL);

-- table bank_accounts
CREATE TABLE bank_accounts (user_id TEXT PRIMARY KEY, saved_stone INTEGER NOT NULL, bank_level TEXT NOT NULL, updated_at TEXT NOT NULL);

-- table bank_feature_migrations
CREATE TABLE bank_feature_migrations (version TEXT PRIMARY KEY);

-- table base_feature_migrations
CREATE TABLE base_feature_migrations (version TEXT PRIMARY KEY);

-- table batch_pet_egg_use_operations
CREATE TABLE batch_pet_egg_use_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,item_id INTEGER NOT NULL,quantity INTEGER NOT NULL,pets_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table beg_daily_reward_operations
CREATE TABLE beg_daily_reward_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,stone_reward INTEGER NOT NULL,stone INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table beg_feature_migrations
CREATE TABLE beg_feature_migrations (version TEXT PRIMARY KEY);

-- table blessed_flag_replace_operations
CREATE TABLE blessed_flag_replace_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table blessed_spot_operations
CREATE TABLE blessed_spot_operations (operation_id TEXT PRIMARY KEY,action TEXT NOT NULL,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table boss_feature_migrations
CREATE TABLE boss_feature_migrations (version TEXT PRIMARY KEY);

-- table boss_purchase_operations
CREATE TABLE boss_purchase_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,quantity INTEGER NOT NULL,cost INTEGER NOT NULL,integral INTEGER NOT NULL,purchased INTEGER NOT NULL,inventory INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table breakthrough_rate_item_operations
CREATE TABLE breakthrough_rate_item_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,item_id INTEGER NOT NULL,quantity INTEGER NOT NULL,rate_gain INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table buff_feature_migrations
CREATE TABLE buff_feature_migrations (version TEXT PRIMARY KEY);

-- table buffinfo
CREATE TABLE buffinfo (
      "id" INTEGER PRIMARY KEY,
      "user_id" TEXT DEFAULT 0,
      "main_buff" integer DEFAULT 0,
      "sec_buff" integer DEFAULT 0,
      "effect1_buff" integer DEFAULT 0,
      "effect2_buff" integer DEFAULT 0,
      "faqi_buff" integer DEFAULT 0,
      "fabao_weapon" integer DEFAULT 0,
      "sub_buff" integer DEFAULT 0
    , armor_buff INTEGER DEFAULT 0, atk_buff INTEGER DEFAULT 0, blessed_spot INTEGER DEFAULT 0);

-- table closing_enter_operations
CREATE TABLE closing_enter_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table closing_settlement_operations
CREATE TABLE closing_settlement_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, "exp_time" INTEGER NOT NULL DEFAULT 0, "effects_event_id" TEXT, "occurred_at" TEXT);

-- table combat_settlement_feature_migrations
CREATE TABLE combat_settlement_feature_migrations (version TEXT PRIMARY KEY);

-- table compensation_definition_operations
CREATE TABLE compensation_definition_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,action TEXT NOT NULL,record_id TEXT NOT NULL DEFAULT '',version INTEGER NOT NULL DEFAULT 0,outcome TEXT NOT NULL,removed_definitions INTEGER NOT NULL DEFAULT 0,removed_claims INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL,result_json TEXT NOT NULL DEFAULT '{}');

-- table compensation_definition_revisions
CREATE TABLE compensation_definition_revisions(record_id TEXT PRIMARY KEY,last_version INTEGER NOT NULL);

-- table compensation_definitions
CREATE TABLE compensation_definitions(record_id TEXT PRIMARY KEY,version INTEGER NOT NULL,record_json TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);

-- table compensation_feature_migrations
CREATE TABLE compensation_feature_migrations (version TEXT PRIMARY KEY);

-- table compensation_legacy_migrations
CREATE TABLE compensation_legacy_migrations(migration_key TEXT PRIMARY KEY,definitions_payload TEXT NOT NULL,claims_payload TEXT NOT NULL,migrated_at TEXT NOT NULL);

-- table compensation_reward_catalog_migrations
CREATE TABLE compensation_reward_catalog_migrations(migration_key TEXT PRIMARY KEY,gift_definitions_sha256 TEXT NOT NULL,gift_claims_sha256 TEXT NOT NULL,redeem_definitions_sha256 TEXT NOT NULL,redeem_claims_sha256 TEXT NOT NULL,definitions_imported INTEGER NOT NULL,claims_imported INTEGER NOT NULL,migrated_at TEXT NOT NULL);

-- table compensation_reward_definition_revisions
CREATE TABLE compensation_reward_definition_revisions(reward_type TEXT NOT NULL,record_id TEXT NOT NULL,last_version INTEGER NOT NULL,PRIMARY KEY(reward_type,record_id));

-- table compensation_reward_definitions
CREATE TABLE compensation_reward_definitions(reward_type TEXT NOT NULL,record_id TEXT NOT NULL,version INTEGER NOT NULL,record_json TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,PRIMARY KEY(reward_type,record_id));

-- table cultivation_item_operations
CREATE TABLE cultivation_item_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,item_id INTEGER NOT NULL,quantity INTEGER NOT NULL,exp_gain INTEGER NOT NULL,hp_gain INTEGER NOT NULL,mp_gain INTEGER NOT NULL,atk_gain INTEGER NOT NULL,power_multiplier REAL NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table daily_fortune_claims
CREATE TABLE daily_fortune_claims (
                user_id TEXT NOT NULL,
                fortune_date TEXT NOT NULL,
                score INTEGER NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                operation_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY(user_id, fortune_date)
            );

-- table demon_claim_operations
CREATE TABLE demon_claim_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,stone INTEGER NOT NULL DEFAULT 0,exp INTEGER NOT NULL DEFAULT 0,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table direct_breakthrough_operations
CREATE TABLE direct_breakthrough_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,outcome TEXT NOT NULL,from_level TEXT NOT NULL,to_level TEXT NOT NULL,exp_loss INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,payload TEXT NOT NULL DEFAULT '');

-- table direct_breakthrough_plans
CREATE TABLE direct_breakthrough_plans(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,effects_message TEXT NOT NULL DEFAULT '');

-- table direct_breakthrough_relation_rewards
CREATE TABLE direct_breakthrough_relation_rewards(event_id TEXT PRIMARY KEY,payload TEXT NOT NULL);

-- table domain_outbox
CREATE TABLE domain_outbox (
                event_id TEXT PRIMARY KEY,
                aggregate_type TEXT NOT NULL,
                aggregate_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

-- table dongfu_accelerate_operations
CREATE TABLE dongfu_accelerate_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dongfu_array_upgrade_operations
CREATE TABLE dongfu_array_upgrade_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, level INTEGER NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dongfu_expansion_operations
CREATE TABLE dongfu_expansion_operations (operation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, previous_count INTEGER NOT NULL, current_count INTEGER NOT NULL, deed_cost INTEGER NOT NULL, stone_cost INTEGER NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dongfu_feature_migrations
CREATE TABLE dongfu_feature_migrations (version TEXT PRIMARY KEY);

-- table dongfu_fertilize_operations
CREATE TABLE dongfu_fertilize_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dongfu_harvest_operations
CREATE TABLE dongfu_harvest_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, rewards TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dongfu_infiltrate_failure_operations
CREATE TABLE dongfu_infiltrate_failure_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,infiltrate_left INTEGER NOT NULL,intrude_left INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dongfu_infiltrate_success_operations
CREATE TABLE dongfu_infiltrate_success_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,infiltrate_left INTEGER NOT NULL,intrude_left INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dongfu_infiltration_operations
CREATE TABLE dongfu_infiltration_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,payload TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dongfu_patrol_operations
CREATE TABLE dongfu_patrol_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, patrol_count INTEGER NOT NULL, patrol_guard INTEGER NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dongfu_plant_operations
CREATE TABLE dongfu_plant_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dongfu_visit_reward_operations
CREATE TABLE dongfu_visit_reward_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, gain INTEGER NOT NULL DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dufang_bet_operations
CREATE TABLE dufang_bet_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,cost INTEGER NOT NULL,wallet_stone INTEGER NOT NULL,bet_id TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dufang_bet_resolutions
CREATE TABLE dufang_bet_resolutions(operation_id TEXT PRIMARY KEY,plan_json TEXT NOT NULL,created_at TEXT NOT NULL);

-- table dufang_bets
CREATE TABLE dufang_bets(bet_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,cost INTEGER NOT NULL,status TEXT NOT NULL,placed_at TEXT NOT NULL,settled_at TEXT);

-- table dufang_feature_migrations
CREATE TABLE dufang_feature_migrations (version TEXT PRIMARY KEY);

-- table dufang_payout_operations
CREATE TABLE dufang_payout_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,wallet_stone INTEGER NOT NULL,gain INTEGER NOT NULL,loss INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table dufang_player_outbox
CREATE TABLE dufang_player_outbox(event_id TEXT PRIMARY KEY,operation_id TEXT NOT NULL,event_type TEXT NOT NULL,payload_json TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',created_at TEXT NOT NULL,updated_at TEXT NOT NULL,UNIQUE(operation_id,event_type));

-- table dufang_share_operations
CREATE TABLE dufang_share_operations(operation_id TEXT PRIMARY KEY,source_id TEXT NOT NULL,event_type TEXT NOT NULL,event_title TEXT NOT NULL,event_description TEXT NOT NULL,effect_amount INTEGER NOT NULL,bonus_percent INTEGER NOT NULL,total INTEGER NOT NULL,completed INTEGER NOT NULL DEFAULT 0,total_amount INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'running',created_at TEXT NOT NULL,updated_at TEXT NOT NULL);

-- table dufang_share_progress
CREATE TABLE dufang_share_progress(operation_id TEXT NOT NULL,ordinal INTEGER NOT NULL,target_id TEXT NOT NULL,target_name TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',actual_amount INTEGER NOT NULL DEFAULT 0,wallet_stone INTEGER NOT NULL DEFAULT 0,reason TEXT NOT NULL DEFAULT '',updated_at TEXT NOT NULL,PRIMARY KEY(operation_id,target_id),UNIQUE(operation_id,ordinal));

-- table dungeon_explore_operations
CREATE TABLE dungeon_explore_operations(operation_id TEXT PRIMARY KEY,request_identity TEXT NOT NULL,phase TEXT NOT NULL,prepared_json TEXT NOT NULL DEFAULT '{}',result_status TEXT NOT NULL DEFAULT '',result_json TEXT NOT NULL DEFAULT '{}',current_layer INTEGER NOT NULL DEFAULT 0,dungeon_status TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, "intent_json" TEXT NOT NULL DEFAULT '{}');

-- table dungeon_feature_migrations
CREATE TABLE dungeon_feature_migrations (version TEXT PRIMARY KEY);

-- table dungeon_purchase_operations
CREATE TABLE dungeon_purchase_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_status TEXT NOT NULL DEFAULT 'applied',quantity INTEGER NOT NULL DEFAULT 0,cost INTEGER NOT NULL DEFAULT 0,stone INTEGER NOT NULL DEFAULT 0,inventory INTEGER NOT NULL DEFAULT 0,response TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table economy_log
CREATE TABLE economy_log(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id TEXT,sect_id INTEGER,source TEXT NOT NULL,action TEXT NOT NULL,stone_delta INTEGER NOT NULL DEFAULT 0,exp_delta INTEGER NOT NULL DEFAULT 0,sect_contribution_delta INTEGER NOT NULL DEFAULT 0,sect_scale_delta INTEGER NOT NULL DEFAULT 0,sect_materials_delta INTEGER NOT NULL DEFAULT 0,item_delta TEXT NOT NULL DEFAULT '[]',detail TEXT NOT NULL DEFAULT '{}',trace_id TEXT,created_at TEXT NOT NULL, event_id TEXT);

-- table economy_operations
CREATE TABLE economy_operations (operation_id TEXT PRIMARY KEY,operation_type TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table entertainment_feature_migrations
CREATE TABLE entertainment_feature_migrations (version TEXT PRIMARY KEY);

-- table entertainment_game_room_migrations
CREATE TABLE entertainment_game_room_migrations(migration_key TEXT PRIMARY KEY,snapshot_sha256 TEXT NOT NULL,imported_count INTEGER NOT NULL,ignored_count INTEGER NOT NULL,snapshot_bytes INTEGER NOT NULL,migrated_at TEXT NOT NULL);

-- table entertainment_game_rooms
CREATE TABLE entertainment_game_rooms(game_type TEXT NOT NULL,room_id TEXT NOT NULL,status TEXT NOT NULL,state_json TEXT NOT NULL,updated_at TEXT NOT NULL,PRIMARY KEY(game_type,room_id));

-- table entertainment_guess_sessions
CREATE TABLE entertainment_guess_sessions(game_type TEXT NOT NULL CHECK(game_type IN ('number','puzzle')),user_id TEXT NOT NULL,state_json TEXT NOT NULL,session_token TEXT NOT NULL,expires_at REAL NOT NULL,PRIMARY KEY(game_type,user_id));

-- table entertainment_newapi_accounts
CREATE TABLE entertainment_newapi_accounts(account_id INTEGER PRIMARY KEY AUTOINCREMENT,user_id TEXT NOT NULL,position INTEGER NOT NULL,api_user_id TEXT NOT NULL,mode TEXT NOT NULL,secret TEXT NOT NULL,base_url TEXT NOT NULL,label TEXT NOT NULL,auto_checkin INTEGER NOT NULL,extra_json TEXT NOT NULL DEFAULT '{}',UNIQUE(user_id,position));

-- table entertainment_newapi_checkin_history
CREATE TABLE entertainment_newapi_checkin_history(user_id TEXT NOT NULL,position INTEGER NOT NULL,at TEXT NOT NULL,account_index INTEGER NOT NULL,api_user_id TEXT NOT NULL,base_url TEXT NOT NULL,summary TEXT NOT NULL,source TEXT NOT NULL,PRIMARY KEY(user_id,position));

-- table entertainment_newapi_migrations
CREATE TABLE entertainment_newapi_migrations(migration_key TEXT PRIMARY KEY,snapshot_sha256 TEXT NOT NULL,account_files INTEGER NOT NULL,history_files INTEGER NOT NULL,account_rows INTEGER NOT NULL,history_rows INTEGER NOT NULL,snapshot_bytes INTEGER NOT NULL,migrated_at TEXT NOT NULL);

-- table equipment_operations
CREATE TABLE equipment_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,goods_id INTEGER NOT NULL,action TEXT NOT NULL,previous_id INTEGER NOT NULL DEFAULT 0,payload TEXT NOT NULL DEFAULT '',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table fusion_batch_operations
CREATE TABLE fusion_batch_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, outcomes TEXT NOT NULL, successful_count INTEGER NOT NULL, failed_count INTEGER NOT NULL, protected_count INTEGER NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table fusion_feature_migrations
CREATE TABLE fusion_feature_migrations (version TEXT PRIMARY KEY);

-- table fusion_operations
CREATE TABLE fusion_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, successful INTEGER NOT NULL, protected INTEGER NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table guishi_take_item_operations
CREATE TABLE guishi_take_item_operations (operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,goods_id INTEGER NOT NULL,item_name TEXT NOT NULL,goods_type TEXT NOT NULL,quantity INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table illusion_choice_operations
CREATE TABLE illusion_choice_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, choice_count INTEGER NOT NULL, result_json TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table illusion_choice_stats
CREATE TABLE illusion_choice_stats (period_key TEXT NOT NULL, question_index INTEGER NOT NULL, choice_index INTEGER NOT NULL, choice_count INTEGER NOT NULL, PRIMARY KEY(period_key, question_index, choice_index));

-- table illusion_choices
CREATE TABLE illusion_choices (user_id TEXT NOT NULL, period_key TEXT NOT NULL, question_index INTEGER NOT NULL, choice_index INTEGER NOT NULL, selected_option TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(user_id, period_key));

-- table illusion_feature_migrations
CREATE TABLE illusion_feature_migrations (version TEXT PRIMARY KEY);

-- table illusion_legacy_imports
CREATE TABLE illusion_legacy_imports (import_key TEXT PRIMARY KEY);

-- table illusion_user_state
CREATE TABLE illusion_user_state (user_id TEXT PRIMARY KEY, period_key TEXT NOT NULL, question_index INTEGER NOT NULL, today_choice TEXT, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table impart_cards
CREATE TABLE impart_cards(user_id TEXT NOT NULL,card_name TEXT NOT NULL,quantity INTEGER DEFAULT 1,PRIMARY KEY(user_id,card_name));

-- table impart_closing_enter_operations
CREATE TABLE impart_closing_enter_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table impart_closing_operations
CREATE TABLE impart_closing_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table impart_draw_operations
CREATE TABLE impart_draw_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,wish INTEGER NOT NULL,draw_count INTEGER NOT NULL,cards_json TEXT NOT NULL);

-- table impart_explore_operations
CREATE TABLE impart_explore_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table impart_feature_migrations
CREATE TABLE impart_feature_migrations (version TEXT PRIMARY KEY);

-- table impart_pk_feature_migrations
CREATE TABLE impart_pk_feature_migrations (version TEXT PRIMARY KEY);

-- table impart_prayer_operations
CREATE TABLE impart_prayer_operations(operation_id TEXT PRIMARY KEY,identity_json TEXT NOT NULL,cards_json TEXT NOT NULL,new_cards_json TEXT NOT NULL,card_counts_json TEXT NOT NULL,item_remaining INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table impart_training_operations
CREATE TABLE impart_training_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table info_feature_migrations
CREATE TABLE info_feature_migrations (version TEXT PRIMARY KEY);

-- table interactive_daily_fortune_operations
CREATE TABLE interactive_daily_fortune_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,business_date TEXT NOT NULL,fortune_type TEXT NOT NULL,description TEXT NOT NULL,stars TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table interactive_daily_fortunes
CREATE TABLE interactive_daily_fortunes(user_id TEXT NOT NULL,business_date TEXT NOT NULL,fortune_type TEXT NOT NULL,description TEXT NOT NULL,stars TEXT NOT NULL,operation_id TEXT NOT NULL,PRIMARY KEY(user_id,business_date));

-- table interactive_exp_daily_claims
CREATE TABLE interactive_exp_daily_claims(user_id TEXT NOT NULL,business_date TEXT NOT NULL,operation_id TEXT NOT NULL,exp_reward INTEGER NOT NULL,PRIMARY KEY(user_id,business_date));

-- table interactive_exp_daily_reward_operations
CREATE TABLE interactive_exp_daily_reward_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,granted INTEGER NOT NULL,exp_reward INTEGER NOT NULL,exp INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table interactive_feature_migrations
CREATE TABLE interactive_feature_migrations (version TEXT PRIMARY KEY);

-- table interactive_greeting_claims
CREATE TABLE interactive_greeting_claims(kind TEXT NOT NULL,business_date TEXT NOT NULL,user_id TEXT NOT NULL,position INTEGER NOT NULL,operation_id TEXT NOT NULL,PRIMARY KEY(kind,business_date,user_id),UNIQUE(kind,business_date,position));

-- table interactive_greeting_operations
CREATE TABLE interactive_greeting_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,business_date TEXT NOT NULL,claimed INTEGER NOT NULL,position INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table interactive_stone_daily_claims
CREATE TABLE interactive_stone_daily_claims(user_id TEXT NOT NULL,business_date TEXT NOT NULL,operation_id TEXT NOT NULL,stone_reward INTEGER NOT NULL,PRIMARY KEY(user_id,business_date));

-- table interactive_stone_daily_reward_operations
CREATE TABLE interactive_stone_daily_reward_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,granted INTEGER NOT NULL,stone_reward INTEGER NOT NULL,stone INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table invitation_reward_claims
CREATE TABLE invitation_reward_claims(user_id TEXT NOT NULL,threshold INTEGER NOT NULL,source TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(user_id,threshold));

-- table invitation_reward_definitions
CREATE TABLE invitation_reward_definitions(threshold INTEGER PRIMARY KEY,rewards_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table invitation_reward_invites
CREATE TABLE invitation_reward_invites(inviter_id TEXT NOT NULL,invited_id TEXT NOT NULL,source TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(inviter_id,invited_id));

-- table invitation_reward_migrations
CREATE TABLE invitation_reward_migrations(migration_key TEXT PRIMARY KEY,records_sha256 TEXT NOT NULL,claimed_sha256 TEXT NOT NULL,rewards_sha256 TEXT NOT NULL,migrated_at TEXT NOT NULL);

-- table invitation_reward_operations
CREATE TABLE invitation_reward_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,thresholds_json TEXT NOT NULL,invitation_count INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table lottery_legacy_migrations
CREATE TABLE lottery_legacy_migrations(migration_key TEXT PRIMARY KEY,source_path TEXT NOT NULL,payload TEXT NOT NULL,migrated_at TEXT NOT NULL);

-- table lottery_participants
CREATE TABLE lottery_participants(business_date TEXT NOT NULL,user_id TEXT NOT NULL,operation_id TEXT NOT NULL UNIQUE,participated_at TEXT NOT NULL,PRIMARY KEY(business_date,user_id));

-- table lottery_pool_state
CREATE TABLE lottery_pool_state(state_id INTEGER PRIMARY KEY,pool_amount INTEGER NOT NULL DEFAULT 0,updated_at TEXT NOT NULL);

-- table lottery_settlement_operations
CREATE TABLE lottery_settlement_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,user_name TEXT NOT NULL,business_date TEXT NOT NULL,deposit_amount INTEGER NOT NULL,lottery_number INTEGER NOT NULL,prize_tier TEXT NOT NULL,prize_amount INTEGER NOT NULL,pool_before INTEGER NOT NULL,pool_after INTEGER NOT NULL,participant_count INTEGER NOT NULL,wallet_stone INTEGER NOT NULL,created_at TEXT NOT NULL);

-- table lottery_talisman_operations
CREATE TABLE lottery_talisman_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,talisman_id INTEGER NOT NULL,quantity INTEGER NOT NULL,rewards_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table lottery_winner_history
CREATE TABLE lottery_winner_history(id INTEGER PRIMARY KEY AUTOINCREMENT,operation_id TEXT NOT NULL UNIQUE,user_id TEXT NOT NULL,user_name TEXT NOT NULL,prize_tier TEXT NOT NULL,lottery_number INTEGER NOT NULL,prize_amount INTEGER NOT NULL,won_at TEXT NOT NULL);

-- table love_sand_operations
CREATE TABLE love_sand_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,gained INTEGER NOT NULL,stone_num INTEGER NOT NULL,item_remaining INTEGER NOT NULL, "stone_num_exact" TEXT, "stone_num_precision_state" TEXT NOT NULL DEFAULT 'exact');

-- table lunhui_feature_migrations
CREATE TABLE lunhui_feature_migrations (version TEXT PRIMARY KEY);

-- table map_combat_settlement_operations
CREATE TABLE map_combat_settlement_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, stone INTEGER NOT NULL, rewards TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_combat_start_operations
CREATE TABLE map_combat_start_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_status TEXT NOT NULL,stamina INTEGER NOT NULL DEFAULT 0,task_json TEXT NOT NULL DEFAULT '{}',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_dongfu_build_operations
CREATE TABLE map_dongfu_build_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,stone INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_explore_settlement_operations
CREATE TABLE map_explore_settlement_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,stone INTEGER NOT NULL,rewards TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_explore_start_operations
CREATE TABLE map_explore_start_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,stamina INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_feature_migrations
CREATE TABLE map_feature_migrations (version TEXT PRIMARY KEY);

-- table map_interactive_start_operations
CREATE TABLE map_interactive_start_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, result_status TEXT NOT NULL, stamina INTEGER NOT NULL DEFAULT 0, action_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_mission_claim_operations
CREATE TABLE map_mission_claim_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,stone INTEGER NOT NULL,rewards TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_movement_operations
CREATE TABLE map_movement_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, stamina INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_resource_reward_operations
CREATE TABLE map_resource_reward_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, stone INTEGER NOT NULL, rewards TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table map_seed_purchase_operations
CREATE TABLE map_seed_purchase_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,quantity INTEGER NOT NULL,cost INTEGER NOT NULL,stone INTEGER NOT NULL,inventory INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table mentor_dissolution_operations
CREATE TABLE mentor_dissolution_operations (operation_id TEXT PRIMARY KEY, payload TEXT NOT NULL, gained_exp INTEGER NOT NULL, charge INTEGER NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table mixelixir_feature_migrations
CREATE TABLE mixelixir_feature_migrations (version TEXT PRIMARY KEY);

-- table mixelixir_fire_control_upgrade_operations
CREATE TABLE mixelixir_fire_control_upgrade_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,cost INTEGER NOT NULL,wallet_stone INTEGER NOT NULL,level INTEGER NOT NULL,experience INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table mixelixir_harvest_level_upgrade_operations
CREATE TABLE mixelixir_harvest_level_upgrade_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,cost INTEGER NOT NULL,wallet_stone INTEGER NOT NULL,level INTEGER NOT NULL,experience INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table mixelixir_harvest_operations
CREATE TABLE mixelixir_harvest_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,harvested_at TEXT NOT NULL,rewards_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table mixelixir_refine_cost_operations
CREATE TABLE mixelixir_refine_cost_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,task_id TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table mixelixir_refine_reward_operations
CREATE TABLE mixelixir_refine_reward_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,task_id TEXT NOT NULL,reward_id INTEGER NOT NULL,reward_name TEXT NOT NULL,reward_quantity INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table mixelixir_refine_tasks
CREATE TABLE mixelixir_refine_tasks (task_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,recipe_set_id TEXT NOT NULL,recipe_key TEXT NOT NULL DEFAULT '',status TEXT NOT NULL,materials_json TEXT NOT NULL,reward_id INTEGER NOT NULL DEFAULT 0,reward_name TEXT NOT NULL DEFAULT '',reward_quantity INTEGER NOT NULL,expected_mix_state TEXT NOT NULL DEFAULT '{}',updated_mix_state TEXT NOT NULL DEFAULT '{}',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,claimed_at TIMESTAMP);

-- table mixelixir_settlement_operations
CREATE TABLE mixelixir_settlement_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,reward_quantity INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table natal_effect_upgrade_operations
CREATE TABLE natal_effect_upgrade_operations (operation_id TEXT PRIMARY KEY,user_id TEXT,scripture_id INTEGER,scripture_cost INTEGER,max_slots INTEGER,max_effect_level INTEGER,choice_seed INTEGER,slot INTEGER,effect_type INTEGER,level INTEGER);

-- table natal_engraving_operations
CREATE TABLE natal_engraving_operations (operation_id TEXT PRIMARY KEY,user_id TEXT,scripture_id INTEGER,scripture_cost INTEGER,max_slots INTEGER,choice_seed INTEGER,slot INTEGER,effect_type INTEGER,base_value REAL);

-- table natal_forget_operations
CREATE TABLE natal_forget_operations (operation_id TEXT PRIMARY KEY,user_id TEXT,effect_type INTEGER,scripture_id INTEGER,scripture_cost INTEGER,max_slots INTEGER,slot INTEGER,effect_level INTEGER,scripture_change INTEGER);

-- table natal_reawaken_operations
CREATE TABLE natal_reawaken_operations (operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,scripture_id INTEGER NOT NULL,scripture_cost INTEGER NOT NULL,max_slots INTEGER NOT NULL,choice_seed INTEGER NOT NULL,form INTEGER NOT NULL,name TEXT NOT NULL,effect_type INTEGER NOT NULL,base_value REAL NOT NULL,scripture_change INTEGER NOT NULL);

-- table natal_training_operations
CREATE TABLE natal_training_operations (operation_id TEXT PRIMARY KEY,user_id TEXT,requested_exp INTEGER,base_cost INTEGER,growth_rate REAL,max_level INTEGER,max_exp_base INTEGER,max_exp_growth INTEGER,exp_added INTEGER,stone_cost INTEGER,level INTEGER,exp INTEGER,max_exp INTEGER);

-- table natal_treasure_feature_migrations
CREATE TABLE natal_treasure_feature_migrations (version TEXT PRIMARY KEY);

-- table normal_pvp_operations
CREATE TABLE normal_pvp_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table normal_training_operations
CREATE TABLE normal_training_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,payload TEXT NOT NULL,kind TEXT NOT NULL,create_time TEXT NOT NULL,scheduled_time TEXT NOT NULL,status TEXT NOT NULL,result_json TEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table novice_gift_claim_operations
CREATE TABLE novice_gift_claim_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,stone INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table operation_audit
CREATE TABLE operation_audit (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                operation_id TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL,
                before_json TEXT NOT NULL DEFAULT '{}',
                after_json TEXT NOT NULL DEFAULT '{}',
                consumed_json TEXT NOT NULL DEFAULT '{}',
                granted_json TEXT NOT NULL DEFAULT '{}',
                category TEXT NOT NULL DEFAULT '',
                occurred_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

-- table operation_ledger
CREATE TABLE operation_ledger (
                operation_id TEXT NOT NULL,
                action TEXT NOT NULL,
                request_hash TEXT NOT NULL,
                status TEXT NOT NULL,
                result_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(operation_id, action)
            );

-- table package_reward_operations
CREATE TABLE package_reward_operations (
                operation_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                package_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                rewards_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

-- table partner_cultivation_operations
CREATE TABLE partner_cultivation_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,exp_1 INTEGER NOT NULL,exp_2 INTEGER NOT NULL,used_count INTEGER NOT NULL,affection_1 INTEGER NOT NULL,affection_2 INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table partner_token_operations
CREATE TABLE partner_token_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,used_tokens INTEGER NOT NULL,used_count INTEGER NOT NULL,item_remaining INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table past_life_choice_operations
CREATE TABLE past_life_choice_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL,response_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table past_life_feature_migrations
CREATE TABLE past_life_feature_migrations (version TEXT PRIMARY KEY);

-- table past_life_final_operations
CREATE TABLE past_life_final_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table past_life_reset_operations
CREATE TABLE past_life_reset_operations(operation_id TEXT PRIMARY KEY,mode TEXT NOT NULL DEFAULT 'single',user_id TEXT NOT NULL DEFAULT '',clear_history INTEGER NOT NULL DEFAULT 0,payload TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'completed',total INTEGER NOT NULL DEFAULT 0,processed INTEGER NOT NULL DEFAULT 0,applied INTEGER NOT NULL DEFAULT 0,conflicted INTEGER NOT NULL DEFAULT 0,missing INTEGER NOT NULL DEFAULT 0,last_error TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL DEFAULT '',updated_at TEXT NOT NULL DEFAULT '');

-- table past_life_reset_targets
CREATE TABLE past_life_reset_targets(operation_id TEXT NOT NULL,ordinal INTEGER NOT NULL,user_id TEXT NOT NULL,expected_json TEXT NOT NULL,final_json TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',error_text TEXT NOT NULL DEFAULT '',updated_at TEXT NOT NULL,PRIMARY KEY(operation_id,user_id));

-- table past_life_start_operations
CREATE TABLE past_life_start_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table permanent_atk_item_operations
CREATE TABLE permanent_atk_item_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,item_id INTEGER NOT NULL,quantity INTEGER NOT NULL,atk_gain INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table pet_feature_migrations
CREATE TABLE pet_feature_migrations (version TEXT PRIMARY KEY);

-- table pet_feed_operations
CREATE TABLE pet_feed_operations(operation_id TEXT PRIMARY KEY,payload TEXT,stars INTEGER,exp INTEGER,total_exp INTEGER);

-- table pet_hatch_operations
CREATE TABLE pet_hatch_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table pet_release_operations
CREATE TABLE pet_release_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,refund INTEGER NOT NULL,released_uids TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table pet_skill_reroll_operations
CREATE TABLE pet_skill_reroll_operations(operation_id TEXT PRIMARY KEY,payload TEXT,skill_id TEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table pet_travel_claim_operations
CREATE TABLE pet_travel_claim_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table player_rename_operations
CREATE TABLE player_rename_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,rename_type TEXT NOT NULL,new_name TEXT NOT NULL,previous_name TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,payload TEXT);

-- table player_root_reroll_operations
CREATE TABLE player_root_reroll_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table player_stamina_operations
CREATE TABLE player_stamina_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,stamina_after INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table puppet_feature_migrations
CREATE TABLE puppet_feature_migrations (version TEXT PRIMARY KEY);

-- table puppet_harvest_operations
CREATE TABLE puppet_harvest_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,payload TEXT NOT NULL,rewards_json TEXT NOT NULL,stone_cost INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table puppet_operations
CREATE TABLE puppet_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,action TEXT NOT NULL,previous_level INTEGER NOT NULL,current_level INTEGER NOT NULL,stone_cost INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table recovery_item_operations
CREATE TABLE recovery_item_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,item_id INTEGER NOT NULL,quantity INTEGER NOT NULL,mode TEXT NOT NULL,hp_before INTEGER NOT NULL,hp_after INTEGER NOT NULL,mp_before INTEGER NOT NULL,mp_after INTEGER NOT NULL,stamina_before INTEGER NOT NULL,stamina_after INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table reward_claim_counters
CREATE TABLE reward_claim_counters(reward_type TEXT NOT NULL,record_id TEXT NOT NULL,baseline_count INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(reward_type,record_id));

-- table reward_claims
CREATE TABLE reward_claims(reward_type TEXT NOT NULL,record_id TEXT NOT NULL,user_id TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(reward_type,record_id,user_id));

-- table rift_demon_token_battle_operations
CREATE TABLE rift_demon_token_battle_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,explore_count INTEGER NOT NULL,message TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table rift_entries
CREATE TABLE rift_entries(user_id TEXT PRIMARY KEY,rift_key TEXT NOT NULL DEFAULT '',rift_data TEXT NOT NULL DEFAULT '{}',status TEXT NOT NULL DEFAULT 'active',duration INTEGER NOT NULL DEFAULT 0,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,generation_id TEXT NOT NULL DEFAULT '');

-- table rift_entry_counts
CREATE TABLE rift_entry_counts(user_id TEXT PRIMARY KEY,entry_count INTEGER NOT NULL DEFAULT 0);

-- table rift_entry_operations
CREATE TABLE rift_entry_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,entry_count INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,generation_id TEXT NOT NULL DEFAULT '',rift_data TEXT NOT NULL DEFAULT '{}',global_revision INTEGER NOT NULL DEFAULT 0);

-- table rift_feature_migrations
CREATE TABLE rift_feature_migrations (version TEXT PRIMARY KEY);

-- table rift_generation_operations
CREATE TABLE rift_generation_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,rift_key TEXT NOT NULL,generation_id TEXT NOT NULL,rift_data TEXT NOT NULL,revision INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table rift_key_event_operations
CREATE TABLE rift_key_event_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,explore_count INTEGER NOT NULL,message TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table rift_settlement_operations
CREATE TABLE rift_settlement_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,explore_count INTEGER NOT NULL,message TEXT NOT NULL DEFAULT '',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table rift_speedup_operations
CREATE TABLE rift_speedup_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,new_time INTEGER NOT NULL,rift_data TEXT NOT NULL DEFAULT '{}',create_time TEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table rift_termination_operations
CREATE TABLE rift_termination_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table rift_world_state
CREATE TABLE rift_world_state(rift_key TEXT PRIMARY KEY,generation_id TEXT NOT NULL,rift_data TEXT NOT NULL,participants TEXT NOT NULL,revision INTEGER NOT NULL,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table schema_migrations
CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL, applied_at TEXT NOT NULL, duration_ms INTEGER NOT NULL);

-- table season_rank
CREATE TABLE season_rank (
                rank_key TEXT NOT NULL,
                mode TEXT NOT NULL,
                period_key TEXT NOT NULL,
                rank_type TEXT NOT NULL,
                user_id TEXT NOT NULL DEFAULT '',
                sect_id INTEGER NOT NULL DEFAULT 0,
                score INTEGER NOT NULL DEFAULT 0,
                extra TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT NOT NULL,
                PRIMARY KEY (rank_key, user_id, sect_id)
            );

-- table season_rank_event_receipts
CREATE TABLE season_rank_event_receipts (event_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,created_at TEXT NOT NULL);

-- table sect_buff_search_operations
CREATE TABLE sect_buff_search_operations(operation_id TEXT PRIMARY KEY,actor_id TEXT NOT NULL,sect_id INTEGER NOT NULL,buff_type TEXT NOT NULL,previous_value TEXT NOT NULL,new_value TEXT NOT NULL,stone_cost INTEGER NOT NULL,materials_cost INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_close_join_operations
CREATE TABLE sect_close_join_operations(operation_id TEXT PRIMARY KEY,actor_id TEXT NOT NULL,sect_id INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_close_mountain_operations
CREATE TABLE sect_close_mountain_operations(operation_id TEXT PRIMARY KEY,actor_id TEXT NOT NULL,sect_id INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_creation_operations
CREATE TABLE sect_creation_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,sect_id INTEGER NOT NULL,sect_name TEXT NOT NULL,stone_cost INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_daily_reset_operations
CREATE TABLE sect_daily_reset_operations(business_date TEXT PRIMARY KEY,payload TEXT NOT NULL,user_count INTEGER NOT NULL,outcomes TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_disband_operations
CREATE TABLE sect_disband_operations(operation_id TEXT PRIMARY KEY,actor_id TEXT NOT NULL,sect_id INTEGER NOT NULL,sect_name TEXT NOT NULL DEFAULT '',member_count INTEGER NOT NULL DEFAULT 0,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_donation_operations
CREATE TABLE sect_donation_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,sect_id INTEGER NOT NULL,stone INTEGER NOT NULL,materials INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table sect_elixir_claim_operations
CREATE TABLE sect_elixir_claim_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,rewards TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table sect_elixir_room_operations
CREATE TABLE sect_elixir_room_operations(operation_id TEXT PRIMARY KEY,actor_id TEXT NOT NULL,sect_id INTEGER NOT NULL,from_level INTEGER NOT NULL,to_level INTEGER NOT NULL,stone_cost INTEGER NOT NULL,scale_cost INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_fairyland_feature_migrations
CREATE TABLE sect_fairyland_feature_migrations (version TEXT PRIMARY KEY);

-- table sect_fairyland_operations
CREATE TABLE sect_fairyland_operations(operation_id TEXT PRIMARY KEY,actor_id TEXT NOT NULL,sect_id INTEGER NOT NULL,from_level INTEGER NOT NULL,to_level INTEGER NOT NULL,stone_cost INTEGER NOT NULL,materials_cost INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_feature_migrations
CREATE TABLE sect_feature_migrations (version TEXT PRIMARY KEY);

-- table sect_inactive_disband_operations
CREATE TABLE sect_inactive_disband_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,sect_id INTEGER NOT NULL,sect_name TEXT NOT NULL,reason TEXT NOT NULL,member_count INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_mainbuff_learn_operations
CREATE TABLE sect_mainbuff_learn_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,sect_id INTEGER NOT NULL,buff_id INTEGER NOT NULL,materials_cost INTEGER NOT NULL,materials_left INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table sect_member_join_operations
CREATE TABLE sect_member_join_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,sect_id INTEGER NOT NULL,member_count INTEGER NOT NULL,member_limit INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table sect_member_removal_operations
CREATE TABLE sect_member_removal_operations(operation_id TEXT PRIMARY KEY,operation_type TEXT NOT NULL,actor_id TEXT NOT NULL,target_id TEXT NOT NULL,sect_id INTEGER,sect_name TEXT NOT NULL,actor_name TEXT NOT NULL,target_name TEXT NOT NULL,actor_position INTEGER,target_position INTEGER,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table sect_name_refresh_operations
CREATE TABLE sect_name_refresh_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,stone_cost INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_open_join_operations
CREATE TABLE sect_open_join_operations(operation_id TEXT PRIMARY KEY,actor_id TEXT NOT NULL,sect_id INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_operations
CREATE TABLE sect_operations(operation_id TEXT PRIMARY KEY,operation_type TEXT NOT NULL,actor_id TEXT NOT NULL,target_id TEXT NOT NULL,sect_id INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_owner_inherit_operations
CREATE TABLE sect_owner_inherit_operations(operation_id TEXT PRIMARY KEY,actor_id TEXT NOT NULL,sect_id INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_position_change_operations
CREATE TABLE sect_position_change_operations(operation_id TEXT PRIMARY KEY,actor_id TEXT NOT NULL,target_id TEXT NOT NULL,sect_id INTEGER NOT NULL,actor_name TEXT NOT NULL,target_name TEXT NOT NULL,old_position INTEGER NOT NULL,new_position INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table sect_practice_operations
CREATE TABLE sect_practice_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,sect_id INTEGER NOT NULL,practice_type TEXT NOT NULL,from_level INTEGER NOT NULL,to_level INTEGER NOT NULL,stone_cost INTEGER NOT NULL,materials_cost INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_rename_operations
CREATE TABLE sect_rename_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,previous_name TEXT NOT NULL,new_name TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table sect_scheduled_material_grants
CREATE TABLE sect_scheduled_material_grants(grant_key TEXT NOT NULL,sect_id INTEGER NOT NULL,materials INTEGER NOT NULL,combat_power INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(grant_key,sect_id));

-- table sect_secbuff_learn_operations
CREATE TABLE sect_secbuff_learn_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,sect_id INTEGER NOT NULL,buff_id INTEGER NOT NULL,materials_cost INTEGER NOT NULL,materials_left INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table sect_shop_purchase_operations
CREATE TABLE sect_shop_purchase_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,quantity INTEGER NOT NULL,cost INTEGER NOT NULL,contribution INTEGER NOT NULL,materials INTEGER NOT NULL,purchased INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table sect_shop_weekly_purchases
CREATE TABLE sect_shop_weekly_purchases(user_id TEXT NOT NULL,week_key TEXT NOT NULL,item_id INTEGER NOT NULL,quantity INTEGER NOT NULL,PRIMARY KEY(user_id,week_key,item_id));

-- table sect_task_claim_operations
CREATE TABLE sect_task_claim_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,sect_id INTEGER NOT NULL,period TEXT NOT NULL,task_key TEXT NOT NULL,task_data TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table sect_task_settlement_operations
CREATE TABLE sect_task_settlement_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,sect_id INTEGER NOT NULL,period TEXT NOT NULL,cost_type TEXT NOT NULL,cost INTEGER NOT NULL,exp_reward INTEGER NOT NULL,sect_reward INTEGER NOT NULL,materials_reward INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, weekly_event_status TEXT NOT NULL DEFAULT 'legacy');

-- table sect_task_state
CREATE TABLE sect_task_state(user_id TEXT NOT NULL,sect_id INTEGER NOT NULL,task_key TEXT NOT NULL,task_data TEXT NOT NULL,period TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'accepted',progress INTEGER NOT NULL DEFAULT 0,target INTEGER NOT NULL DEFAULT 1,accepted_at TEXT NOT NULL,updated_at TEXT NOT NULL,completed_at TEXT,PRIMARY KEY(user_id,period));

-- table sect_weekly_goal
CREATE TABLE sect_weekly_goal(sect_id INTEGER NOT NULL,week_key TEXT NOT NULL,goal_key TEXT NOT NULL,progress INTEGER NOT NULL DEFAULT 0,target INTEGER NOT NULL,participants TEXT NOT NULL DEFAULT '{}',claimed_users TEXT NOT NULL DEFAULT '[]',updated_at TEXT NOT NULL DEFAULT '',PRIMARY KEY(sect_id,week_key,goal_key));

-- table sect_weekly_reward_operations
CREATE TABLE sect_weekly_reward_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table sects
CREATE TABLE "sects" (
      "sect_id" INTEGER PRIMARY KEY,
      "sect_name" TEXT NOT NULL,
      "sect_owner" integer,
      "sect_scale" integer NOT NULL,
      "sect_used_stone" integer,
      "join_open" integer DEFAULT 1,
      "closed" integer DEFAULT 0,
      "combat_power" integer DEFAULT 0,
      "sect_fairyland" integer
    , sect_materials INTEGER DEFAULT 0, mainbuff INTEGER DEFAULT 0, secbuff INTEGER DEFAULT 0, elixir_room_level INTEGER DEFAULT 0);

-- table sign_in_daily
CREATE TABLE sign_in_daily (user_id TEXT NOT NULL,business_date TEXT NOT NULL,stone INTEGER NOT NULL,operation_id TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, source TEXT NOT NULL DEFAULT 'claim',PRIMARY KEY(user_id,business_date));

-- table sign_in_operations
CREATE TABLE sign_in_operations (
                operation_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                stone INTEGER NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

-- table sign_in_statistics_events
CREATE TABLE sign_in_statistics_events (operation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, event_key TEXT NOT NULL, created_at TEXT NOT NULL);

-- table sign_in_statistics_projection
CREATE TABLE sign_in_statistics_projection (user_id TEXT NOT NULL, event_key TEXT NOT NULL, value INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id, event_key));

-- table sign_in_task_events
CREATE TABLE sign_in_task_events(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,occurred_at TEXT NOT NULL);

-- table sign_in_task_projection
CREATE TABLE sign_in_task_projection(user_id TEXT PRIMARY KEY,daily_period TEXT NOT NULL,daily_progress INTEGER NOT NULL,weekly_period TEXT NOT NULL,weekly_progress INTEGER NOT NULL);

-- table simulator_feature_migrations
CREATE TABLE simulator_feature_migrations (version TEXT PRIMARY KEY);

-- table skill_learning_operations
CREATE TABLE skill_learning_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,skill_item_id INTEGER NOT NULL,skill_type TEXT NOT NULL,previous_item_id INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table status_feature_migrations
CREATE TABLE status_feature_migrations (version TEXT PRIMARY KEY);

-- table stone_contest_operations
CREATE TABLE stone_contest_operations(operation_id TEXT PRIMARY KEY,payer_id TEXT NOT NULL,receiver_id TEXT NOT NULL,requested_amount INTEGER NOT NULL,transferred_amount INTEGER NOT NULL,payer_balance INTEGER NOT NULL,operation_type TEXT NOT NULL DEFAULT 'transfer',thief_id TEXT NOT NULL DEFAULT '',victim_id TEXT NOT NULL DEFAULT '',outcome TEXT NOT NULL DEFAULT '',penalty_amount INTEGER NOT NULL DEFAULT 0,stamina_cost INTEGER NOT NULL DEFAULT 0,thief_stamina INTEGER NOT NULL DEFAULT 0,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table stone_gift_limits
CREATE TABLE stone_gift_limits (limit_date TEXT NOT NULL,user_id TEXT NOT NULL,sent_amount INTEGER NOT NULL DEFAULT 0,received_amount INTEGER NOT NULL DEFAULT 0,updated_at TEXT DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(limit_date, user_id));

-- table stone_gift_operations
CREATE TABLE stone_gift_operations (operation_id TEXT PRIMARY KEY,sender_id TEXT NOT NULL,recipient_id TEXT NOT NULL,gross_amount INTEGER NOT NULL,net_amount INTEGER NOT NULL,fee_amount INTEGER NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);

-- table stone_item_reward_operations
CREATE TABLE stone_item_reward_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,reward_type TEXT NOT NULL,item_id INTEGER NOT NULL,quantity INTEGER NOT NULL,rewards_json TEXT NOT NULL,total_stone INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table stone_robbery_operations
CREATE TABLE stone_robbery_operations(operation_id TEXT PRIMARY KEY,robber_id TEXT NOT NULL,victim_id TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table stone_training_operations
CREATE TABLE stone_training_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table task_reward_claim_operations
CREATE TABLE task_reward_claim_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, "request_json" TEXT NOT NULL DEFAULT '{}', "prepared_json" TEXT NOT NULL DEFAULT '{}', "result_status" TEXT NOT NULL DEFAULT 'applied', "status" TEXT NOT NULL DEFAULT 'applied', "updated_at" TEXT NOT NULL DEFAULT '');

-- table tasks_feature_migrations
CREATE TABLE tasks_feature_migrations (version TEXT PRIMARY KEY);

-- table three_cultivation_pill_operations
CREATE TABLE three_cultivation_pill_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,item_id INTEGER NOT NULL,quantity INTEGER NOT NULL,requested_exp INTEGER NOT NULL,exp_gain INTEGER NOT NULL,hp_before INTEGER NOT NULL,hp_after INTEGER NOT NULL,mp_before INTEGER NOT NULL,mp_after INTEGER NOT NULL,power_multiplier REAL NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table tianti_feature_migrations
CREATE TABLE tianti_feature_migrations (version TEXT PRIMARY KEY);

-- table tianti_item_reward_operations
CREATE TABLE tianti_item_reward_operations (operation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, item_id INTEGER NOT NULL, quantity INTEGER NOT NULL, minutes INTEGER NOT NULL, detail_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table tianti_medicine_bath_operations
CREATE TABLE tianti_medicine_bath_operations (operation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, request_json TEXT NOT NULL, result_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table tianti_settlement_feature_migrations
CREATE TABLE tianti_settlement_feature_migrations (version TEXT PRIMARY KEY);

-- table tianti_stone_training_operations
CREATE TABLE tianti_stone_training_operations (operation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, requested_stone INTEGER NOT NULL, stone_cost INTEGER NOT NULL, hp_gain INTEGER NOT NULL, new_hp INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table tianti_training_feature_migrations
CREATE TABLE tianti_training_feature_migrations (version TEXT PRIMARY KEY);

-- table title_feature_migrations
CREATE TABLE title_feature_migrations (version TEXT PRIMARY KEY);

-- table tower_feature_migrations
CREATE TABLE tower_feature_migrations (version TEXT PRIMARY KEY);

-- table tower_purchase_operations
CREATE TABLE tower_purchase_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,quantity INTEGER NOT NULL,cost INTEGER NOT NULL,score INTEGER NOT NULL,purchased INTEGER NOT NULL,inventory INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table tower_settlement_operations
CREATE TABLE tower_settlement_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table trade_feature_migrations
CREATE TABLE trade_feature_migrations (version TEXT PRIMARY KEY);

-- table trade_guishi_deposit_operations
CREATE TABLE trade_guishi_deposit_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,user_id TEXT NOT NULL,amount INTEGER NOT NULL,stored_balance INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table trade_guishi_withdraw_operations
CREATE TABLE trade_guishi_withdraw_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,user_id TEXT NOT NULL,amount INTEGER NOT NULL,fee INTEGER NOT NULL,actual_amount INTEGER NOT NULL,stored_balance INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table trade_migrations
CREATE TABLE trade_migrations (
                    migration_id TEXT PRIMARY KEY,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

-- table training_event_operations
CREATE TABLE training_event_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL DEFAULT '',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table training_event_resolutions
CREATE TABLE training_event_resolutions(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,plan_json TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table training_feature_migrations
CREATE TABLE training_feature_migrations (version TEXT PRIMARY KEY);

-- table training_purchase_operations
CREATE TABLE training_purchase_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,quantity INTEGER NOT NULL,cost INTEGER NOT NULL,points INTEGER NOT NULL,purchased INTEGER NOT NULL,inventory INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table unbind_item_operations
CREATE TABLE unbind_item_operations(operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,charm_item_id INTEGER NOT NULL,target_item_id INTEGER NOT NULL,quantity INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table user_cd
CREATE TABLE "user_cd" (
      "user_id" TEXT NOT NULL PRIMARY KEY,
      "type" integer DEFAULT 0,
      "create_time" TEXT DEFAULT NULL,
      "scheduled_time" TEXT,
      "last_check_info_time" TEXT DEFAULT NULL
    );

-- table user_tribulation
CREATE TABLE user_tribulation (
                user_id TEXT PRIMARY KEY,
                current_rate INTEGER DEFAULT 30,
                heart_devil_count INTEGER DEFAULT 0,
                last_time TEXT DEFAULT NULL,
                next_level TEXT DEFAULT NULL
            );

-- table user_xiuxian
CREATE TABLE "user_xiuxian" (
      "id" INTEGER PRIMARY KEY,
      "user_id" TEXT NOT NULL,
      "sect_id" INTEGER DEFAULT NULL,
      "sect_position" INTEGER DEFAULT NULL,
      "stone" integer DEFAULT 0,
      "root" TEXT,
      "root_type" TEXT,
      "root_level" integer DEFAULT 0,
      "level" TEXT,
      "power" integer DEFAULT 0,
      "create_time" integer,
      "is_sign" integer DEFAULT 0,
      "is_beg" integer DEFAULT 0,
      "is_novice" integer DEFAULT 0,
      "is_ban" integer DEFAULT 0,
      "exp" integer DEFAULT 0,
      "work_num" integer DEFAULT 5,
      "user_name" TEXT DEFAULT NULL,
      "level_up_cd" integer DEFAULT NULL,
      "level_up_rate" integer DEFAULT 0,
      "mixelixir_num" integer DEFAULT 0,
      "puppet_status" integer DEFAULT 0
    , hp INTEGER DEFAULT 0, mp INTEGER DEFAULT 0, atk INTEGER DEFAULT 0, atkpractice INTEGER DEFAULT 0, hppractice INTEGER DEFAULT 0, mppractice INTEGER DEFAULT 0, sect_task INTEGER DEFAULT 0, sect_contribution INTEGER DEFAULT 0, sect_elixir_get INTEGER DEFAULT 0, blessed_spot_flag INTEGER DEFAULT 0, blessed_spot_name TEXT DEFAULT NULL, user_stamina INTEGER DEFAULT 0);

-- table void_realm_builds
CREATE TABLE void_realm_builds (owner TEXT PRIMARY KEY, version INTEGER NOT NULL CHECK(version>0), build_json TEXT NOT NULL CHECK(json_valid(build_json)));

-- table void_realm_catalog
CREATE TABLE void_realm_catalog (owner TEXT NOT NULL, kind TEXT NOT NULL, definition TEXT NOT NULL, rank INTEGER NOT NULL CHECK(rank BETWEEN 1 AND 5), first_run TEXT NOT NULL, first_operation TEXT NOT NULL, highest_operation TEXT NOT NULL, PRIMARY KEY(owner,kind,definition));

-- table void_realm_invites
CREATE TABLE void_realm_invites (invite_id TEXT PRIMARY KEY, inviter TEXT NOT NULL, target TEXT NOT NULL, version INTEGER NOT NULL CHECK(version>0), expires_at INTEGER NOT NULL, state_json TEXT NOT NULL CHECK(json_valid(state_json)));

-- table void_realm_matches
CREATE TABLE void_realm_matches (match_id TEXT PRIMARY KEY, version INTEGER NOT NULL CHECK(version>0), state_json TEXT NOT NULL CHECK(json_valid(state_json)), updated_at INTEGER NOT NULL);

-- table void_realm_operations
CREATE TABLE void_realm_operations (owner TEXT NOT NULL, operation TEXT NOT NULL, request_hash TEXT NOT NULL, request_json TEXT NOT NULL CHECK(json_valid(request_json)), result_json TEXT NOT NULL CHECK(json_valid(result_json)), created_at INTEGER NOT NULL, PRIMARY KEY(owner,operation));

-- table void_realm_profiles
CREATE TABLE void_realm_profiles (owner TEXT PRIMARY KEY, display_title TEXT NOT NULL DEFAULT '');

-- table void_realm_pvp_active
CREATE TABLE void_realm_pvp_active (owner TEXT PRIMARY KEY, match_id TEXT NOT NULL REFERENCES void_realm_matches(match_id));

-- table void_realm_runs
CREATE TABLE void_realm_runs (run_id TEXT PRIMARY KEY, owner TEXT NOT NULL, version INTEGER NOT NULL CHECK(version>0), state_json TEXT NOT NULL CHECK(json_valid(state_json)), created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL);

-- table work_abort_cleanup_operations
CREATE TABLE work_abort_cleanup_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,reason TEXT NOT NULL,penalty INTEGER NOT NULL,stone_remaining INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table work_active_snapshots
CREATE TABLE work_active_snapshots(user_id TEXT PRIMARY KEY,snapshot TEXT NOT NULL,updated_at TEXT NOT NULL);

-- table work_claim_operations
CREATE TABLE work_claim_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,task_name TEXT NOT NULL,started_at TEXT NOT NULL,remaining_count INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table work_daily_refresh_reset_operations
CREATE TABLE work_daily_refresh_reset_operations(business_date TEXT PRIMARY KEY,reset_count INTEGER NOT NULL,total INTEGER NOT NULL,completed INTEGER NOT NULL DEFAULT 0,changed INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'running',created_at TEXT NOT NULL,updated_at TEXT NOT NULL);

-- table work_daily_refresh_reset_targets
CREATE TABLE work_daily_refresh_reset_targets(business_date TEXT NOT NULL,user_id TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',previous_count INTEGER,final_count INTEGER,updated_at TEXT NOT NULL,PRIMARY KEY(business_date,user_id));

-- table work_feature_migrations
CREATE TABLE work_feature_migrations (version TEXT PRIMARY KEY);

-- table work_item_use_operations
CREATE TABLE work_item_use_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,action TEXT NOT NULL,item_remaining INTEGER NOT NULL,result_snapshot TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table work_offer_snapshots
CREATE TABLE work_offer_snapshots(user_id TEXT PRIMARY KEY,snapshot TEXT NOT NULL,updated_at TEXT NOT NULL);

-- table work_refresh_operations
CREATE TABLE work_refresh_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,remaining_count INTEGER NOT NULL,offer_snapshot TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table work_settlement_operations
CREATE TABLE work_settlement_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,exp INTEGER NOT NULL,item_awarded INTEGER NOT NULL,result_json TEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table world_boss_battle_operations
CREATE TABLE world_boss_battle_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,boss_hp INTEGER NOT NULL,stamina INTEGER NOT NULL,battle_count INTEGER NOT NULL,stone INTEGER NOT NULL,exp INTEGER NOT NULL,integral INTEGER NOT NULL,activity_lines TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table world_boss_full_refresh_operations
CREATE TABLE world_boss_full_refresh_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

-- table world_boss_punishment_operations
CREATE TABLE world_boss_punishment_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL);

-- table world_boss_state
CREATE TABLE world_boss_state(state_key TEXT PRIMARY KEY,bosses TEXT NOT NULL,updated_at TEXT NOT NULL,revision INTEGER NOT NULL DEFAULT 0);

-- table world_events_feature_migrations
CREATE TABLE world_events_feature_migrations (version TEXT PRIMARY KEY);

-- table xiangyuan_claim_operations
CREATE TABLE xiangyuan_claim_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table xiangyuan_create_operations
CREATE TABLE xiangyuan_create_operations (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,gift_id INTEGER NOT NULL,send_count INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table xiangyuan_gift_items
CREATE TABLE xiangyuan_gift_items (group_id TEXT NOT NULL,gift_id INTEGER NOT NULL,goods_id INTEGER NOT NULL,goods_name TEXT NOT NULL,goods_type TEXT NOT NULL,quantity INTEGER NOT NULL,PRIMARY KEY(group_id,gift_id,goods_id));

-- table xiangyuan_gifts
CREATE TABLE xiangyuan_gifts (group_id TEXT NOT NULL,gift_id INTEGER NOT NULL,giver_id TEXT NOT NULL,giver_name TEXT NOT NULL,stone_amount INTEGER NOT NULL,remaining_stone INTEGER NOT NULL,receiver_count INTEGER NOT NULL,received INTEGER NOT NULL DEFAULT 0,create_time TEXT NOT NULL,PRIMARY KEY(group_id,gift_id));

-- table xiangyuan_groups
CREATE TABLE xiangyuan_groups (group_id TEXT PRIMARY KEY,next_gift_id INTEGER NOT NULL DEFAULT 1,legacy_imported INTEGER NOT NULL DEFAULT 0);

-- table xiangyuan_receivers
CREATE TABLE xiangyuan_receivers (group_id TEXT NOT NULL,gift_id INTEGER NOT NULL,user_id TEXT NOT NULL,stone INTEGER NOT NULL,items TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(group_id,gift_id,user_id));

-- table xianshi_clear_operations
CREATE TABLE xianshi_clear_operations (operation_id TEXT PRIMARY KEY,listing_count INTEGER NOT NULL,refunded_quantity INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table xianshi_item
CREATE TABLE xianshi_item (id TEXT PRIMARY KEY,user_id TEXT,goods_id INTEGER,name TEXT,type TEXT,price INTEGER,quantity INTEGER);

-- table xianshi_listing_operations
CREATE TABLE xianshi_listing_operations (operation_id TEXT PRIMARY KEY,seller_id TEXT NOT NULL,goods_id INTEGER NOT NULL,name TEXT NOT NULL,goods_type TEXT NOT NULL,price INTEGER NOT NULL,requested_quantity INTEGER NOT NULL,listed_quantity INTEGER NOT NULL,fee_charged INTEGER NOT NULL,stamina_cost INTEGER NOT NULL DEFAULT 0,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table xianshi_name_removal_operations
CREATE TABLE xianshi_name_removal_operations (operation_id TEXT PRIMARY KEY,seller_id TEXT NOT NULL,item_name TEXT NOT NULL,requested_quantity INTEGER NOT NULL,removed_quantity INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table xianshi_operations
CREATE TABLE xianshi_operations (operation_id TEXT PRIMARY KEY,listing_id TEXT NOT NULL,buyer_id TEXT NOT NULL,seller_id TEXT NOT NULL,goods_id INTEGER NOT NULL,name TEXT NOT NULL,goods_type TEXT NOT NULL,quantity INTEGER NOT NULL,total_cost INTEGER NOT NULL,stamina_operation_id TEXT NOT NULL DEFAULT '',stamina_cost INTEGER NOT NULL DEFAULT 0,stamina_charged INTEGER NOT NULL DEFAULT 0,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table xianshi_plan_listing_operations
CREATE TABLE xianshi_plan_listing_operations (operation_id TEXT PRIMARY KEY,seller_id TEXT NOT NULL,listing_plan TEXT NOT NULL,listed_quantity INTEGER NOT NULL,fee_charged INTEGER NOT NULL,stamina_cost INTEGER NOT NULL DEFAULT 0,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table xianshi_removal_operations
CREATE TABLE xianshi_removal_operations (operation_id TEXT PRIMARY KEY,listing_id TEXT NOT NULL,seller_id TEXT NOT NULL,goods_id INTEGER NOT NULL,name TEXT NOT NULL,goods_type TEXT NOT NULL,refunded_quantity INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table xianshi_stamina_operations
CREATE TABLE xianshi_stamina_operations (operation_id TEXT PRIMARY KEY,buyer_id TEXT NOT NULL,stamina_cost INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table xianshi_watch_operations
CREATE TABLE xianshi_watch_operations (operation_id TEXT PRIMARY KEY,user_id TEXT NOT NULL,action TEXT NOT NULL,goods_name TEXT NOT NULL,result TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table xianshi_watchlist
CREATE TABLE xianshi_watchlist (user_id TEXT NOT NULL,goods_name TEXT NOT NULL COLLATE NOCASE,created_at TEXT NOT NULL,PRIMARY KEY(user_id,goods_name));

-- table xiuxian_impart
CREATE TABLE xiuxian_impart(id INTEGER PRIMARY KEY,user_id TEXT DEFAULT 0, "impart_hp_per" INTEGER DEFAULT 0, "impart_atk_per" INTEGER DEFAULT 0, "impart_mp_per" INTEGER DEFAULT 0, "impart_exp_up" INTEGER DEFAULT 0, "boss_atk" INTEGER DEFAULT 0, "impart_know_per" INTEGER DEFAULT 0, "impart_burst_per" INTEGER DEFAULT 0, "impart_mix_per" INTEGER DEFAULT 0, "impart_reap_per" INTEGER DEFAULT 0, "impart_two_exp" INTEGER DEFAULT 0, "stone_num" INTEGER DEFAULT 0, "impart_lv" INTEGER DEFAULT 0, "impart_num" INTEGER DEFAULT 0, "exp_day" INTEGER DEFAULT 0, "wish" INTEGER DEFAULT 0);

-- table xiuxian_impart_duplicate_archive
CREATE TABLE xiuxian_impart_duplicate_archive(
  __xiuxian_archive_source_rowid INT,
  id INT,
  user_id TEXT,
  impart_hp_per INT,
  impart_atk_per INT,
  impart_mp_per INT,
  impart_exp_up INT,
  boss_atk INT,
  impart_know_per INT,
  impart_burst_per INT,
  impart_mix_per INT,
  impart_reap_per INT,
  impart_two_exp INT,
  stone_num INT,
  impart_lv INT,
  impart_num INT,
  exp_day INT,
  wish INT
, "__xiuxian_archive_effective_rowid" INTEGER, "__xiuxian_archive_classification" TEXT, "__xiuxian_archive_conflicting_fields" TEXT, "__xiuxian_archive_migration" TEXT, "__xiuxian_archive_created_at" TEXT, "__xiuxian_archive_restored_at" TEXT);

-- table xiuxian_numeric_rank_generation
CREATE TABLE xiuxian_numeric_rank_generation (singleton INTEGER PRIMARY KEY CHECK(singleton=1), generation INTEGER NOT NULL DEFAULT 0, exp_generation INTEGER NOT NULL DEFAULT 0, stone_generation INTEGER NOT NULL DEFAULT 0);

-- table xiuxian_schema_migrations
CREATE TABLE "xiuxian_schema_migrations" (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL
        );

-- index admin_accessory_batch_running_idx
CREATE INDEX admin_accessory_batch_running_idx ON admin_accessory_batch_operations(action,status,created_at);

-- index admin_accessory_batch_targets_pending_idx
CREATE INDEX admin_accessory_batch_targets_pending_idx ON admin_accessory_batch_targets(operation_id,status,user_id);

-- index admin_id_swap_pending_operations
CREATE INDEX admin_id_swap_pending_operations ON admin_id_swap_operations(status,created_at) WHERE status IN ('started','needs_reconcile');

-- index admin_id_update_pending_operations
CREATE INDEX admin_id_update_pending_operations ON admin_id_update_operations(status,created_at) WHERE status IN ('started','needs_reconcile');

-- index admin_impart_stone_batch_running_idx
CREATE INDEX admin_impart_stone_batch_running_idx ON admin_impart_stone_batch_operations(status,created_at);

-- index admin_impart_stone_batch_targets_pending_idx
CREATE INDEX admin_impart_stone_batch_targets_pending_idx ON admin_impart_stone_batch_targets(operation_id,status,user_id);

-- index admin_item_batch_running_idx
CREATE INDEX admin_item_batch_running_idx ON admin_item_batch_operations(action,status,created_at);

-- index admin_item_batch_targets_pending_idx
CREATE INDEX admin_item_batch_targets_pending_idx ON admin_item_batch_targets(operation_id,status,user_id);

-- index admin_player_status_batch_reset_pending_idx
CREATE INDEX admin_player_status_batch_reset_pending_idx ON admin_player_status_batch_reset_targets(operation_id,ordinal,user_id);

-- index admin_player_status_batch_reset_running_idx
CREATE INDEX admin_player_status_batch_reset_running_idx ON admin_player_status_batch_reset_operations(status,operator_id,max_stamina,created_at);

-- index admin_qqid_batch_target
CREATE INDEX admin_qqid_batch_target ON admin_qqid_batch_entries(batch_id,target_id);

-- index admin_qqid_single_active
CREATE UNIQUE INDEX admin_qqid_single_active ON admin_qqid_batches(status) WHERE status='active';

-- index admin_stone_batch_progress_pending_idx
CREATE INDEX admin_stone_batch_progress_pending_idx ON admin_stone_batch_progress(operation_id,status,user_id);

-- index admin_stone_batch_running_idx
CREATE INDEX admin_stone_batch_running_idx ON admin_stone_batch_operations(operator_id,requested_delta,status,created_at);

-- index admin_stone_batch_single_running_idx
CREATE UNIQUE INDEX admin_stone_batch_single_running_idx ON admin_stone_batch_operations(operator_id,requested_delta) WHERE status='running';

-- index auction_one_active_session
CREATE UNIQUE INDEX auction_one_active_session ON auction_sessions(status) WHERE status='active';

-- index direct_breakthrough_pending_outbox
CREATE INDEX direct_breakthrough_pending_outbox ON domain_outbox(attempts,created_at,event_id) WHERE event_type='base.direct_breakthrough.effects' AND status='pending';

-- index dufang_bets_user_idx
CREATE INDEX dufang_bets_user_idx ON dufang_bets(user_id,placed_at,bet_id);

-- index dufang_player_outbox_pending_idx
CREATE INDEX dufang_player_outbox_pending_idx ON dufang_player_outbox(status,created_at,event_id);

-- index dufang_share_progress_pending_idx
CREATE INDEX dufang_share_progress_pending_idx ON dufang_share_progress(operation_id,status,ordinal);

-- index entertainment_game_rooms_status_idx
CREATE INDEX entertainment_game_rooms_status_idx ON entertainment_game_rooms(game_type,status,room_id);

-- index entertainment_guess_sessions_expiry_idx
CREATE INDEX entertainment_guess_sessions_expiry_idx ON entertainment_guess_sessions(expires_at);

-- index entertainment_newapi_auto_idx
CREATE INDEX entertainment_newapi_auto_idx ON entertainment_newapi_accounts(auto_checkin,account_id);

-- index idx_activity_boss_damage_rank
CREATE INDEX idx_activity_boss_damage_rank ON activity_boss_damage(activity_key,total_damage DESC,user_id ASC) WHERE total_damage>0;

-- index idx_activity_boss_fight_daily
CREATE INDEX idx_activity_boss_fight_daily ON activity_boss_fight_log(activity_key,user_id,fight_date,source);

-- index idx_activity_boss_milestone_reservations_operation
CREATE INDEX idx_activity_boss_milestone_reservations_operation ON activity_boss_milestone_claim_reservations(operation_id);

-- index idx_activity_boss_rank_reservations_operation
CREATE INDEX idx_activity_boss_rank_reservations_operation ON activity_boss_rank_claim_reservations(operation_id);

-- index idx_activity_collect_drop_daily
CREATE INDEX idx_activity_collect_drop_daily ON activity_collect_drop_log(activity_key,user_id,drop_date);

-- index idx_activity_pass_claim_reservations_operation
CREATE INDEX idx_activity_pass_claim_reservations_operation ON activity_pass_reward_claim_reservations(operation_id);

-- index idx_activity_pass_event_daily
CREATE INDEX idx_activity_pass_event_daily ON activity_pass_event_log(activity_key,user_id,event_key,record_date);

-- index idx_activity_point_event_daily
CREATE INDEX idx_activity_point_event_daily ON activity_point_event_log(activity_key,user_id,event_key,record_date);

-- index idx_activity_task_claim_reservations_operation
CREATE INDEX idx_activity_task_claim_reservations_operation ON activity_task_reward_claim_reservations(operation_id);

-- index idx_activity_user_sign_rank
CREATE INDEX idx_activity_user_sign_rank ON activity_user(sign_days DESC,total_sign_days DESC,last_sign_date ASC,user_id ASC);

-- index idx_back_goods_id
CREATE INDEX "idx_back_goods_id"
        ON "back" ("goods_id");

-- index idx_back_user_goods_unique
CREATE UNIQUE INDEX idx_back_user_goods_unique ON back(user_id, goods_id);

-- index idx_buffinfo_user_id
CREATE INDEX "idx_buffinfo_user_id"
        ON "buffinfo" ("user_id");

-- index idx_economy_log_created_at
CREATE INDEX idx_economy_log_created_at ON economy_log(created_at);

-- index idx_economy_log_event_id
CREATE UNIQUE INDEX idx_economy_log_event_id ON economy_log(event_id) WHERE event_id IS NOT NULL;

-- index idx_economy_log_sect_time
CREATE INDEX idx_economy_log_sect_time ON economy_log(sect_id, created_at);

-- index idx_economy_log_source_action
CREATE INDEX idx_economy_log_source_action ON economy_log(source, action);

-- index idx_economy_log_source_action_time
CREATE INDEX idx_economy_log_source_action_time ON economy_log(source, action, created_at);

-- index idx_economy_log_stone_delta
CREATE INDEX idx_economy_log_stone_delta ON economy_log(stone_delta);

-- index idx_economy_log_trace_id
CREATE INDEX idx_economy_log_trace_id ON economy_log(trace_id);

-- index idx_economy_log_user_source_time
CREATE INDEX idx_economy_log_user_source_time ON economy_log(user_id, source, created_at);

-- index idx_economy_log_user_time
CREATE INDEX idx_economy_log_user_time ON economy_log(user_id, created_at);

-- index idx_season_rank_query
CREATE INDEX idx_season_rank_query ON season_rank(mode, period_key, rank_type, score);

-- index idx_sect_task_state_sect_period
CREATE INDEX idx_sect_task_state_sect_period ON sect_task_state(sect_id,period,status);

-- index idx_sect_weekly_goal_week
CREATE INDEX idx_sect_weekly_goal_week ON sect_weekly_goal(week_key,goal_key,progress);

-- index idx_sects_owner
CREATE INDEX "idx_sects_owner"
        ON "sects" ("sect_owner");

-- index idx_user_cd_create_time
CREATE INDEX "idx_user_cd_create_time"
        ON "user_cd" ("create_time");

-- index idx_user_cd_user_id
CREATE INDEX "idx_user_cd_user_id"
        ON "user_cd" ("user_id");

-- index idx_user_xiuxian_exp_numeric_rank
CREATE INDEX "idx_user_xiuxian_exp_numeric_rank"
            ON "user_xiuxian" (xiuxian_int_text("exp") COLLATE xiuxian_integer);

-- index idx_user_xiuxian_exp_rank_key_v2
CREATE INDEX "idx_user_xiuxian_exp_rank_key_v2"
            ON "user_xiuxian" (xiuxian_int_sort_key_compact("exp"));

-- index idx_user_xiuxian_power_rank_key_v1
CREATE INDEX "idx_user_xiuxian_power_rank_key_v1"
            ON "user_xiuxian" (xiuxian_int_sort_key_compact("power"));

-- index idx_user_xiuxian_realm_rank_v1
CREATE INDEX idx_user_xiuxian_realm_rank_v1 ON user_xiuxian (xiuxian_int_sort_key_compact("exp") DESC, (CASE level WHEN '至高' THEN '76' WHEN '永恒境圆满' THEN '75' WHEN '永恒境中期' THEN '74' WHEN '永恒境初期' THEN '73' WHEN '造化境圆满' THEN '72' WHEN '造化境中期' THEN '71' WHEN '造化境初期' THEN '70' WHEN '混元境圆满' THEN '69' WHEN '混元境中期' THEN '68' WHEN '混元境初期' THEN '67' WHEN '无界境圆满' THEN '66' WHEN '无界境中期' THEN '65' WHEN '无界境初期' THEN '64' WHEN '破虚境圆满' THEN '63' WHEN '破虚境中期' THEN '62' WHEN '破虚境初期' THEN '61' WHEN '自在境圆满' THEN '60' WHEN '自在境中期' THEN '59' WHEN '自在境初期' THEN '58' WHEN '祭道境圆满' THEN '57' WHEN '祭道境中期' THEN '56' WHEN '祭道境初期' THEN '55' WHEN '耀日境圆满' THEN '54' WHEN '耀日境中期' THEN '53' WHEN '耀日境初期' THEN '52' WHEN '月华境圆满' THEN '51' WHEN '月华境中期' THEN '50' WHEN '月华境初期' THEN '49' WHEN '星芒境圆满' THEN '48' WHEN '星芒境中期' THEN '47' WHEN '星芒境初期' THEN '46' WHEN '微光境圆满' THEN '45' WHEN '微光境中期' THEN '44' WHEN '微光境初期' THEN '43' WHEN '至尊境圆满' THEN '42' WHEN '至尊境中期' THEN '41' WHEN '至尊境初期' THEN '40' WHEN '遁一境圆满' THEN '39' WHEN '遁一境中期' THEN '38' WHEN '遁一境初期' THEN '37' WHEN '斩我境圆满' THEN '36' WHEN '斩我境中期' THEN '35' WHEN '斩我境初期' THEN '34' WHEN '虚道境圆满' THEN '33' WHEN '虚道境中期' THEN '32' WHEN '虚道境初期' THEN '31' WHEN '大乘境圆满' THEN '30' WHEN '大乘境中期' THEN '29' WHEN '大乘境初期' THEN '28' WHEN '返虚境圆满' THEN '27' WHEN '返虚境中期' THEN '26' WHEN '返虚境初期' THEN '25' WHEN '炼神境圆满' THEN '24' WHEN '炼神境中期' THEN '23' WHEN '炼神境初期' THEN '22' WHEN '化神境圆满' THEN '21' WHEN '化神境中期' THEN '20' WHEN '化神境初期' THEN '19' WHEN '元神境圆满' THEN '18' WHEN '元神境中期' THEN '17' WHEN '元神境初期' THEN '16' WHEN '金丹境圆满' THEN '15' WHEN '金丹境中期' THEN '14' WHEN '金丹境初期' THEN '13' WHEN '结丹境圆满' THEN '12' WHEN '结丹境中期' THEN '11' WHEN '结丹境初期' THEN '10' WHEN '筑基境圆满' THEN '09' WHEN '筑基境中期' THEN '08' WHEN '筑基境初期' THEN '07' WHEN '练气境圆满' THEN '06' WHEN '练气境中期' THEN '05' WHEN '练气境初期' THEN '04' WHEN '感气境圆满' THEN '03' WHEN '感气境中期' THEN '02' WHEN '感气境初期' THEN '01' WHEN '江湖好手' THEN '00' ELSE level END) ASC) WHERE user_name IS NOT NULL;

-- index idx_user_xiuxian_root_rank_v1
CREATE INDEX idx_user_xiuxian_root_rank_v1 ON user_xiuxian (root_level DESC) WHERE user_name IS NOT NULL;

-- index idx_user_xiuxian_sect_id
CREATE INDEX "idx_user_xiuxian_sect_id"
        ON "user_xiuxian" ("sect_id");

-- index idx_user_xiuxian_stone_numeric_rank
CREATE INDEX "idx_user_xiuxian_stone_numeric_rank"
            ON "user_xiuxian" (xiuxian_int_text("stone") COLLATE xiuxian_integer);

-- index idx_user_xiuxian_stone_rank_key_v2
CREATE INDEX "idx_user_xiuxian_stone_rank_key_v2"
            ON "user_xiuxian" (xiuxian_int_sort_key_compact("stone"));

-- index idx_user_xiuxian_user_id
CREATE INDEX idx_user_xiuxian_user_id ON user_xiuxian(user_id);

-- index idx_user_xiuxian_user_id_numeric_v1
CREATE INDEX idx_user_xiuxian_user_id_numeric_v1 ON user_xiuxian(CAST(user_id AS NUMERIC));

-- index idx_user_xiuxian_user_id_unique
CREATE UNIQUE INDEX idx_user_xiuxian_user_id_unique
            ON user_xiuxian (user_id);

-- index idx_user_xiuxian_user_name
CREATE INDEX idx_user_xiuxian_user_name ON user_xiuxian(user_name);

-- index idx_user_xiuxian_user_stamina
CREATE INDEX idx_user_xiuxian_user_stamina ON user_xiuxian(user_stamina);

-- index season_score_exact_order_v1
CREATE INDEX "season_score_exact_order_v1" ON "season_rank" ("rank_key",xiuxian_int_sort_key_compact("score") DESC,"updated_at" ASC,"user_id" ASC,"sect_id" ASC);

-- index season_score_exact_rank_v1
CREATE INDEX "season_score_exact_rank_v1" ON "season_rank" ("rank_key",CASE WHEN xiuxian_int_cmp("score",0) IS NOT NULL THEN xiuxian_int_sort_key_compact("score") END DESC);

-- index sign_in_daily_date
CREATE INDEX sign_in_daily_date ON sign_in_daily(business_date);

-- index void_realm_incoming_invites
CREATE INDEX void_realm_incoming_invites ON void_realm_invites(target,expires_at);

-- index void_realm_one_active_run
CREATE UNIQUE INDEX void_realm_one_active_run ON void_realm_runs(owner) WHERE json_extract(state_json,'$.phase')<>'terminal';

-- index void_realm_owner_records
CREATE INDEX void_realm_owner_records ON void_realm_runs(owner,updated_at DESC);

-- index xiuxian_impart_user_id_unique
CREATE UNIQUE INDEX xiuxian_impart_user_id_unique ON "xiuxian_impart"(user_id) WHERE user_id IS NOT NULL AND length(trim(CAST(user_id AS TEXT)))>0;

-- trigger xiuxian_numeric_rank_generation_delete
CREATE TRIGGER xiuxian_numeric_rank_generation_delete AFTER DELETE ON user_xiuxian BEGIN UPDATE xiuxian_numeric_rank_generation SET generation=generation+1, exp_generation=exp_generation+1, stone_generation=stone_generation+1 WHERE singleton=1; END;

-- trigger xiuxian_numeric_rank_generation_insert
CREATE TRIGGER xiuxian_numeric_rank_generation_insert AFTER INSERT ON user_xiuxian BEGIN UPDATE xiuxian_numeric_rank_generation SET generation=generation+1, exp_generation=exp_generation+1, stone_generation=stone_generation+1 WHERE singleton=1; END;

-- trigger xiuxian_numeric_rank_generation_update
CREATE TRIGGER xiuxian_numeric_rank_generation_update AFTER UPDATE ON user_xiuxian WHEN NEW.user_id IS NOT OLD.user_id OR NEW.exp IS NOT OLD.exp OR NEW.stone IS NOT OLD.stone BEGIN UPDATE xiuxian_numeric_rank_generation SET generation=generation+1, exp_generation=exp_generation+(NEW.exp IS NOT OLD.exp), stone_generation=stone_generation+(NEW.stone IS NOT OLD.stone) WHERE singleton=1; END;

-- DATABASE data/xiuxian/xiuxian_impart.db => OWNER impart
-- tables=15 schema_sha256=906ca50edba259ab11a3a8dd943214b4dd64b491b97e9016f7c458b2b96f6764

-- table admin_id_swap_step_receipts
CREATE TABLE admin_id_swap_step_receipts(operation_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,updated_cells INTEGER NOT NULL,created_at TEXT NOT NULL);

-- table admin_id_update_step_receipts
CREATE TABLE admin_id_update_step_receipts(operation_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,updated_cells INTEGER NOT NULL,created_at TEXT NOT NULL);

-- table domain_outbox
CREATE TABLE domain_outbox (
                event_id TEXT PRIMARY KEY,
                aggregate_type TEXT NOT NULL,
                aggregate_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

-- table impart_battle_batch_operations
CREATE TABLE impart_battle_batch_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

-- table impart_card_compose_operations
CREATE TABLE impart_card_compose_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,source_quantity INTEGER NOT NULL,target_quantity INTEGER NOT NULL);

-- table impart_card_disassemble_operations
CREATE TABLE impart_card_disassemble_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,card_quantity INTEGER NOT NULL,stone_quantity INTEGER NOT NULL, "stone_quantity_exact" TEXT, "stone_quantity_precision_state" TEXT NOT NULL DEFAULT 'exact');

-- table impart_cards
CREATE TABLE impart_cards(user_id TEXT NOT NULL,card_name TEXT NOT NULL,quantity INTEGER DEFAULT 1,PRIMARY KEY(user_id,card_name));

-- table impart_crystal_draw_operations
CREATE TABLE impart_crystal_draw_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,wish INTEGER NOT NULL,stone_num INTEGER NOT NULL,exp_day INTEGER NOT NULL,cards_json TEXT NOT NULL, "stone_num_exact" TEXT, "stone_num_precision_state" TEXT NOT NULL DEFAULT 'exact');

-- table impart_legacy_crystal_operations
CREATE TABLE impart_legacy_crystal_operations(operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,result_json TEXT NOT NULL);

-- table impart_pk_feature_migrations
CREATE TABLE impart_pk_feature_migrations (version TEXT PRIMARY KEY);

-- table operation_audit
CREATE TABLE operation_audit (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                operation_id TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL,
                before_json TEXT NOT NULL DEFAULT '{}',
                after_json TEXT NOT NULL DEFAULT '{}',
                consumed_json TEXT NOT NULL DEFAULT '{}',
                granted_json TEXT NOT NULL DEFAULT '{}',
                category TEXT NOT NULL DEFAULT '',
                occurred_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

-- table operation_ledger
CREATE TABLE operation_ledger (
                operation_id TEXT NOT NULL,
                action TEXT NOT NULL,
                request_hash TEXT NOT NULL,
                status TEXT NOT NULL,
                result_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(operation_id, action)
            );

-- table schema_migrations
CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL, applied_at TEXT NOT NULL, duration_ms INTEGER NOT NULL);

-- table xiuxian_impart
CREATE TABLE "xiuxian_impart" (
        "id" INTEGER PRIMARY KEY,
        "user_id" TEXT DEFAULT 0,
        "impart_hp_per" integer DEFAULT 0,
        "impart_atk_per" integer DEFAULT 0,
        "impart_mp_per" integer DEFAULT 0,
        "impart_exp_up" integer DEFAULT 0,
        "boss_atk" integer DEFAULT 0,
        "impart_know_per" integer DEFAULT 0,
        "impart_burst_per" integer DEFAULT 0,
        "impart_mix_per" integer DEFAULT 0,
        "impart_reap_per" integer DEFAULT 0,
        "impart_two_exp" integer DEFAULT 0,
        "stone_num" integer DEFAULT 0,
        "impart_lv" integer DEFAULT 0,
        "impart_num" integer DEFAULT 0,
        "exp_day" integer DEFAULT 0,
        "wish" integer DEFAULT 0
        , "stone_num_exact" TEXT, "stone_num_precision_state" TEXT NOT NULL DEFAULT 'exact');

-- table xiuxian_impart_duplicate_archive
CREATE TABLE xiuxian_impart_duplicate_archive(
  __xiuxian_archive_source_rowid INT,
  id INT,
  user_id TEXT,
  impart_hp_per INT,
  impart_atk_per INT,
  impart_mp_per INT,
  impart_exp_up INT,
  boss_atk INT,
  impart_know_per INT,
  impart_burst_per INT,
  impart_mix_per INT,
  impart_reap_per INT,
  impart_two_exp INT,
  stone_num INT,
  impart_lv INT,
  impart_num INT,
  exp_day INT,
  wish INT,
  stone_num_exact TEXT,
  stone_num_precision_state TEXT
, "__xiuxian_archive_effective_rowid" INTEGER, "__xiuxian_archive_classification" TEXT, "__xiuxian_archive_conflicting_fields" TEXT, "__xiuxian_archive_migration" TEXT, "__xiuxian_archive_created_at" TEXT, "__xiuxian_archive_restored_at" TEXT);

-- index direct_breakthrough_pending_outbox
CREATE INDEX direct_breakthrough_pending_outbox ON domain_outbox(attempts,created_at,event_id) WHERE event_type='base.direct_breakthrough.effects' AND status='pending';

-- index xiuxian_impart_user_id_unique
CREATE UNIQUE INDEX xiuxian_impart_user_id_unique ON "xiuxian_impart"(user_id) WHERE user_id IS NOT NULL AND length(trim(CAST(user_id AS TEXT)))>0;

-- trigger impart_crystal_exact_write_guard
CREATE TRIGGER impart_crystal_exact_write_guard BEFORE UPDATE OF stone_num ON xiuxian_impart WHEN NEW.stone_num IS NOT OLD.stone_num AND NEW.stone_num_exact IS OLD.stone_num_exact BEGIN SELECT RAISE(ABORT,'crystal balance write requires exact shadow'); END;

