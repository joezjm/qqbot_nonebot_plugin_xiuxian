# 生成复核清单

由 `tools/convert.py` 自动生成，请勿手工编辑。

## 1. 生成结果

| schema | 表数 |
| --- | ---: |
| game_data | 457 |
| player_data | 106 |
| trade_data | 17 |
| impart_data | 15 |
| message_data | 6 |
| legacy_activity | 4 |

- 表总数：**605**
- 字段总数：**3710**
- 注释来自人工文档：**2228**
- 注释由规则生成 `[auto]`：**1482**
- 注释缺失 `[TODO]`：**0**
- 索引：**128**
- 触发器：启动时实际创建 **1** 个，已移植 **1** 个，未移植 **0** 个（源码中另有 2 处 CREATE TRIGGER，启动不创建）

## 2. 无主键表

MySQL InnoDB 无主键会生成隐藏聚簇索引，且原 `rowid` 语义丢失。建议补 `id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY`：

- `game_data.back`
- `game_data.xiuxian_impart_duplicate_archive`
- `impart_data.xiuxian_impart_duplicate_archive`

### 表归属冲突

无。

### 主键修正

- game_data.user_xiuxian.id 补 AUTO_INCREMENT
- game_data.buffinfo.id 补 AUTO_INCREMENT
- game_data.sects.sect_id 补 AUTO_INCREMENT
- impart_data.xiuxian_impart 主键改为 user_id

### 按启动产物补全（`_build/observed.json`）

静态提取看不到运行时拼接的 SQL，且把每个表名只归到一个库；应用启动后实际在各库建出的表，以下为静态结果之外补上的部分：

- 补充的表：**44**
  - `game_data.accessory_package_operations`
  - `game_data.activity_boss_damage`
  - `game_data.activity_boss_fight_log`
  - `game_data.activity_boss_milestone`
  - `game_data.activity_boss_state`
  - `game_data.impart_cards`
  - `game_data.impart_pk_feature_migrations`
  - `game_data.natal_treasure_feature_migrations`
  - `game_data.title_feature_migrations`
  - `game_data.world_boss_state`
  - `game_data.xiuxian_impart`
  - `game_data.xiuxian_impart_duplicate_archive`
  - `player_data.admin_id_swap_step_receipts`
  - `player_data.admin_id_update_step_receipts`
  - `player_data.dufang_player_operation_receipts`
  - `player_data.dufang_share_player_receipts`
  - `player_data.dufang_sharing_preferences`
  - `player_data.impart_project_join_operations`
  - `player_data.impart_project_members`
  - `player_data.impart_project_meta`
  - `player_data.mentor`
  - `player_data.natal_awaken_operations`
  - `player_data.pet_active_switch_operations`
  - `player_data.pet_fusion_breakthrough_operations`
  - `player_data.pet_travel_start_operations`
  - `player_data.world_boss_full_refresh_operations`
  - `trade_data.admin_id_swap_step_receipts`
  - `trade_data.admin_id_update_step_receipts`
  - `impart_data.admin_id_swap_step_receipts`
  - `impart_data.admin_id_update_step_receipts`
  - `impart_data.impart_battle_batch_operations`
  - `impart_data.impart_card_compose_operations`
  - `impart_data.impart_card_disassemble_operations`
  - `impart_data.impart_crystal_draw_operations`
  - `impart_data.impart_pk_feature_migrations`
  - `message_data.messages`
  - `message_data.user_nicknames`
  - `trade_data.xianshi_item`
  - `trade_data.guishi_item`
  - `trade_data.auction_current`
  - `trade_data.auction_history`
  - `player_data.player_pet`
  - `player_data.player_pet_item`
  - `player_data.reincarnation_memory`
- 补充的列：**147**
  - `game_data.closing_settlement_operations.exp_time`
  - `game_data.closing_settlement_operations.effects_event_id`
  - `game_data.closing_settlement_operations.occurred_at`
  - `game_data.task_reward_claim_operations.request_json`
  - `game_data.task_reward_claim_operations.prepared_json`
  - `game_data.task_reward_claim_operations.result_status`
  - `game_data.task_reward_claim_operations.status`
  - `game_data.task_reward_claim_operations.updated_at`
  - `player_data.dongfu_status.array_level`
  - `player_data.dongfu_status.planting`
  - `player_data.dongfu_status.plant_seed_id`
  - `player_data.dongfu_status.plant_start`
  - `player_data.dongfu_status.harvest_settlement`
  - `player_data.dongfu_status.plant_finish`
  - `player_data.dongfu_status.plant_slots`
  - `player_data.dongfu_status.plot_count`
  - `player_data.dongfu_status.intrude_date`
  - `player_data.dongfu_status.intrude_count`
  - `player_data.dongfu_status.infiltrate_date`
  - `player_data.dongfu_status.infiltrate_active_count`
  - `player_data.dongfu_status.infiltrate_random_count`
  - `player_data.dongfu_status.patrol_date`
  - `player_data.dongfu_status.patrol_count`
  - `player_data.dongfu_status.patrol_guard`
  - `player_data.dungeon_global_state.total_layers`
  - `player_data.dungeon_global_state.dungeon_type`
  - `player_data.dungeon_global_state.description`
  - `player_data.dungeon_global_state.reset_generation`
  - `player_data.dungeon_global_state.reset_operation_id`
  - `player_data.dungeon_team_invites.bot_id`
  - `player_data.dungeon_team_invites.source_message_id`
  - `player_data.dungeon_team_invites.notification_scene`
  - `player_data.partner.partner_id`
  - `player_data.partner.affection`
  - `player_data.partner.bind_time`
  - `player_data.past_life.state`
  - `player_data.past_life.stage`
  - `player_data.past_life.revision`
  - `player_data.past_life.alloc`
  - `player_data.past_life.accumulated`
  - `player_data.past_life.talent`
  - `player_data.past_life.birth_scenario`
  - `player_data.past_life.total_score`
  - `player_data.past_life.score_breakdown`
  - `player_data.past_life.event_indices`
  - `player_data.past_life.event_snapshots`
  - `player_data.past_life.early_death_rolls`
  - `player_data.past_life.history`
  - `player_data.past_life.last_run_time`
  - `player_data.past_life.total_runs`
  - `player_data.past_life.best_ending`
  - `player_data.past_life.best_score`
  - `player_data.past_life.endings_log`
  - `player_data.past_life.achievement_points`
  - `player_data.player_dungeon_status.reset_generation`
  - `player_data.player_dungeon_status.reset_operation_id`
  - `player_data.statistics.突破次数`
  - `player_data.statistics.突破成功`
  - `player_data.statistics.突破失败`
  - `player_data.statistics.突破损失修为`
  - `player_data.statistics.师父突破返修`
  - `player_data.statistics.徒弟突破回馈`
  - `player_data.statistics.虚神界闭关时长`
  - `player_data.statistics.虚神界闭关修为`
  - `player_data.statistics.虚神界闭关祝福时长`
  - `player_data.statistics.虚神界闭关次数`
  - `player_data.statistics.前尘往事次数`
  - `player_data.teams.team_id`
  - `player_data.teams.team_name`
  - `player_data.teams.group_id`
  - `player_data.teams.leader`
  - `player_data.teams.members`
  - `player_data.teams.create_time`
  - `player_data.teams.max_members`
  - `player_data.teams.description`
  - `player_data.teams.version`
  - `impart_data.xiuxian_impart.stone_num_exact`
  - `impart_data.xiuxian_impart.stone_num_precision_state`
  - `impart_data.xiuxian_impart_duplicate_archive.__xiuxian_archive_source_rowid`
  - `impart_data.xiuxian_impart_duplicate_archive.id`
  - `impart_data.xiuxian_impart_duplicate_archive.user_id`
  - `impart_data.xiuxian_impart_duplicate_archive.impart_hp_per`
  - `impart_data.xiuxian_impart_duplicate_archive.impart_atk_per`
  - `impart_data.xiuxian_impart_duplicate_archive.impart_mp_per`
  - `impart_data.xiuxian_impart_duplicate_archive.impart_exp_up`
  - `impart_data.xiuxian_impart_duplicate_archive.boss_atk`
  - `impart_data.xiuxian_impart_duplicate_archive.impart_know_per`
  - `impart_data.xiuxian_impart_duplicate_archive.impart_burst_per`
  - `impart_data.xiuxian_impart_duplicate_archive.impart_mix_per`
  - `impart_data.xiuxian_impart_duplicate_archive.impart_reap_per`
  - `impart_data.xiuxian_impart_duplicate_archive.impart_two_exp`
  - `impart_data.xiuxian_impart_duplicate_archive.stone_num`
  - `impart_data.xiuxian_impart_duplicate_archive.impart_lv`
  - `impart_data.xiuxian_impart_duplicate_archive.impart_num`
  - `impart_data.xiuxian_impart_duplicate_archive.exp_day`
  - `impart_data.xiuxian_impart_duplicate_archive.wish`
  - `impart_data.xiuxian_impart_duplicate_archive.stone_num_exact`
  - `impart_data.xiuxian_impart_duplicate_archive.stone_num_precision_state`
  - `impart_data.xiuxian_impart_duplicate_archive.__xiuxian_archive_effective_rowid`
  - `impart_data.xiuxian_impart_duplicate_archive.__xiuxian_archive_classification`
  - `impart_data.xiuxian_impart_duplicate_archive.__xiuxian_archive_conflicting_fields`
  - `impart_data.xiuxian_impart_duplicate_archive.__xiuxian_archive_migration`
  - `impart_data.xiuxian_impart_duplicate_archive.__xiuxian_archive_created_at`
  - `impart_data.xiuxian_impart_duplicate_archive.__xiuxian_archive_restored_at`
  - `player_data.statistics.自废修为次数`
  - `player_data.statistics.轮回次数`
  - `player_data.statistics.普通轮回次数`
  - `player_data.statistics.无限轮回次数`
  - `player_data.statistics.回忆前世次数`
  - `player_data.statistics.回忆前世主功法`
  - `player_data.statistics.回忆前世辅修`
  - `player_data.statistics.回忆前世神通`
  - `player_data.statistics.回忆前世身法`
  - `player_data.statistics.回忆前世瞳术`
  - `player_data.mix_elixir_info.收取时间`
  - `player_data.mix_elixir_info.收取等级`
  - `player_data.mix_elixir_info.灵田数量`
  - `player_data.mix_elixir_info.药材速度`
  - `player_data.mix_elixir_info.灵田傀儡`
  - `player_data.mix_elixir_info.丹药控火`
  - `player_data.mix_elixir_info.丹药耐药性`
  - `player_data.mix_elixir_info.炼丹记录`
  - `player_data.mix_elixir_info.炼丹经验`
  - `player_data.natal_treasure.form`
  - `player_data.natal_treasure.name`
  - `player_data.natal_treasure.level`
  - `player_data.natal_treasure.exp`
  - `player_data.natal_treasure.max_exp`
  - `player_data.natal_treasure.effect1_type`
  - `player_data.natal_treasure.effect1_base_value`
  - `player_data.natal_treasure.effect1_level`
  - `player_data.natal_treasure.effect2_type`
  - `player_data.natal_treasure.effect2_base_value`
  - `player_data.natal_treasure.effect2_level`
  - `player_data.natal_treasure.effect3_type`
  - `player_data.natal_treasure.effect3_base_value`
  - `player_data.natal_treasure.effect3_level`
  - `player_data.natal_treasure.fate_revive_count`
  - `player_data.natal_treasure.immortal_revive_count`
  - `player_data.natal_treasure.invincible_gain_count`
  - `player_data.natal_treasure.nirvana_revive_count`
  - `player_data.natal_treasure.soul_return_revive_count`
  - `player_data.natal_treasure.charge_status`
  - `player_data.natal_treasure.soul_summon_count`
  - `player_data.natal_treasure.enlightenment_count`
  - `player_data.mentor.mentor_cd_until`
  - `player_data.mentor.apprentice_cd_until`

## 3. 被重复定义的表（已合并）

同表多处以「后定义优先 + 字段并集」合并。定义次数 ≥2 的清单：

- `player_data.statistics` — 100 处
- `player_data.world_event_state` — 32 处
- `game_data.economy_log` — 25 处
- `player_data.tianti_info` — 25 处
- `impart_data.xiuxian_impart` — 22 处
- `player_data.player_accessory` — 21 处
- `player_data.training` — 18 处
- `player_data.arena` — 16 处
- `player_data.xiuxian_tasks` — 15 处
- `player_data.map_cooldown` — 13 处
- `player_data.world_boss_state` — 12 处
- `game_data.admin_training_reset_operations` — 11 处
- `player_data.dongfu_status` — 9 处
- `player_data.past_life` — 9 处
- `game_data.training_purchase_operations` — 8 处
- `game_data.rift_speedup_operations` — 7 处
- `player_data.boss` — 7 处
- `player_data.tower` — 7 处
- `game_data.demon_claim_operations` — 6 处
- `game_data.impart_draw_operations` — 6 处
- `game_data.pet_hatch_operations` — 6 处
- `game_data.trade_feature_migrations` — 6 处
- `player_data.bankinfo` — 6 处
- `player_data.boss_limit` — 6 处
- `player_data.title` — 6 处
- `game_data.admin_training_reset_targets` — 5 处
- `player_data.accessory_package_operations` — 5 处
- `player_data.avatar` — 5 处
- `player_data.dao_record` — 5 处
- `game_data.arena_purchase_operations` — 4 处
- `game_data.auction_feature_migrations` — 4 处
- `game_data.closing_settlement_operations` — 4 处
- `game_data.dungeon_explore_operations` — 4 处
- `game_data.equipment_operations` — 4 处
- `game_data.mentor` — 4 处
- `game_data.rift_settlement_operations` — 4 处
- `game_data.sect_task_settlement_operations` — 4 处
- `game_data.stone_contest_operations` — 4 处
- `game_data.user_xiuxian` — 4 处
- `game_data.work_offer_snapshots` — 4 处
- `game_data.work_settlement_operations` — 4 处
- `game_data.xianshi_listing_operations` — 4 处
- `game_data.xianshi_operations` — 4 处
- `game_data.xianshi_plan_listing_operations` — 4 处
- `player_data.impart_pk_feature_migrations` — 4 处
- `player_data.impart_pk_state` — 4 处
- `player_data.map_explore_status` — 4 处
- `player_data.partner_two_exp_usage` — 4 处
- `player_data.unseal_data` — 4 处
- `player_data.xiangyuan_limit` — 4 处
- `game_data.auction_current` — 3 处
- `game_data.auction_history` — 3 处
- `game_data.auction_sessions` — 3 处
- `game_data.direct_breakthrough_operations` — 3 处
- `game_data.dongfu_accelerate_operations` — 3 处
- `game_data.dongfu_fertilize_operations` — 3 处
- `game_data.dongfu_harvest_operations` — 3 处
- `game_data.dongfu_patrol_operations` — 3 处
- `game_data.dongfu_plant_operations` — 3 处
- `game_data.dongfu_visit_reward_operations` — 3 处
- `game_data.dufang_bet_operations` — 3 处
- `game_data.dufang_payout_operations` — 3 处
- `game_data.dungeon_purchase_operations` — 3 处
- `game_data.impart_battle_batch_operations` — 3 处
- `game_data.impart_card_compose_operations` — 3 处
- `game_data.impart_card_disassemble_operations` — 3 处
- `game_data.impart_closing_enter_operations` — 3 处
- `game_data.impart_closing_operations` — 3 处
- `game_data.impart_explore_operations` — 3 处
- `game_data.impart_training_operations` — 3 处
- `game_data.love_sand_operations` — 3 处
- `game_data.mixelixir_fire_control_upgrade_operations` — 3 处
- `game_data.mixelixir_harvest_level_upgrade_operations` — 3 处
- `game_data.mixelixir_harvest_operations` — 3 处
- `game_data.mixelixir_refine_cost_operations` — 3 处
- `game_data.mixelixir_refine_reward_operations` — 3 处
- `game_data.mixelixir_refine_tasks` — 3 处
- `game_data.mixelixir_settlement_operations` — 3 处
- `game_data.natal_awaken_operations` — 3 处
- `game_data.natal_effect_upgrade_operations` — 3 处
- …… 其余 232 项见 `_build/ddl.json`

## 4. 表注释缺失 `[TODO]`

- `game_data.xiuxian_impart_duplicate_archive`
- `player_data.attached_schema_migrations`
- `player_data.impart_pk_daily`
- `player_data.mix_elixir_info`
- `player_data.natal_treasure`
- `player_data.player_pet`
- `player_data.player_pet_item`
- `player_data.reincarnation_memory`
- `impart_data.xiuxian_impart_duplicate_archive`

## 5. 未解析的语句（需人工确认）

共 137 条，多为兼容层动态拼接的 `ALTER TABLE ADD COLUMN`：

- `compatibility/legacy_arena_transactions.py:205` alter_add
  ```sql
  ALTER TABLE arena ADD COLUMN "{field}" {definition}
  ```
- `compatibility/legacy_arena_transactions.py:1240` alter_add
  ```sql
  ALTER TABLE arena ADD COLUMN {expr} {definition}
  ```
- `compatibility/legacy_bank_upgrade_interest.py:113` alter_add
  ```sql
  ALTER TABLE player_data.bankinfo ADD COLUMN {expr} {data_type}
  ```
- `compatibility/legacy_bank_upgrade_interest.py:262` alter_add
  ```sql
  ALTER TABLE player_data.bankinfo ADD COLUMN {expr} {data_type}
  ```
- `compatibility/legacy_base_stone_contest.py:83` alter_add
  ```sql
  ALTER TABLE stone_contest_operations ADD COLUMN {name} {definition}
  ```
- `compatibility/legacy_base_xiangyuan.py:99` alter_add
  ```sql
  ALTER TABLE player_data.xiangyuan_limit ADD COLUMN {expr} {sql_type} DEFAULT {default}
  ```
- `compatibility/legacy_demon_attack_settlement.py:91` alter_add
  ```sql
  ALTER TABLE statistics ADD COLUMN {key_sql} INTEGER
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "active" {data_type}
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "status" {data_type}
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "event_id" {data_type}
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "event_type" {data_type}
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "name" {data_type}
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "period" {data_type}
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "manual" {data_type}
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "bosses" {data_type}
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "participants" {data_type}
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "claimed" {data_type}
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "started_at" {data_type}
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "ends_at" {data_type}
  ```
- `compatibility/legacy_demon_event_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "last_result" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "active" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "status" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "event_id" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "event_type" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "name" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "period" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "manual" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "bosses" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "participants" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "claimed" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "started_at" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "ends_at" {data_type}
  ```
- `compatibility/legacy_demon_wave_refresh.py:59` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "last_result" {data_type}
  ```
- `compatibility/legacy_dungeon_explore.py:131` alter_add
  ```sql
  ALTER TABLE dungeon_explore_operations ADD COLUMN {column} {definition}
  ```
- `compatibility/legacy_dungeon_purchase.py:123` alter_add
  ```sql
  ALTER TABLE dungeon_purchase_operations ADD COLUMN {name} {definition}
  ```
- `compatibility/legacy_dungeon_reset.py:153` unclassified
  ```sql
  ALTER TABLE {expr} ADD COLUMN {expr} {definition}
  ```
- `compatibility/legacy_dungeon_team_transactions.py:78` alter_add
  ```sql
  ALTER TABLE "{table}" ADD COLUMN "{name}" {definition}
  ```
- `compatibility/legacy_map_transactions.py:170` alter_add
  ```sql
  ALTER TABLE player_data.dongfu_status ADD COLUMN "{key}" TEXT DEFAULT NULL
  ```
- `compatibility/legacy_sect_fairyland_claim.py:54` alter_add
  ```sql
  ALTER TABLE tianti_info ADD COLUMN {expr} TEXT
  ```
- `compatibility/legacy_sect_fairyland_claim.py:57` unclassified
  ```sql
  CREATE TABLE IF NOT EXISTS {expr} (user_id TEXT PRIMARY KEY)
  ```
- `compatibility/legacy_sect_fairyland_claim.py:63` unclassified
  ```sql
  ALTER TABLE {expr} ADD COLUMN {expr} TEXT
  ```
- `compatibility/legacy_spirit_vein_lifecycle.py:56` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "{field}" {data_type}
  ```
- `compatibility/legacy_task_transactions.py:401` alter_add
  ```sql
  ALTER TABLE xiuxian_tasks ADD COLUMN {expr} TEXT
  ```
- `features/accessory_package/repository.py:52` alter_add
  ```sql
  ALTER TABLE accessory_package_operations ADD COLUMN {name} {declaration}
  ```
- `features/admin/migrations.py:121` alter_add
  ```sql
  ALTER TABLE "{table}" ADD COLUMN "{name}" {definition}
  ```
- `features/arena/migrations.py:113` alter_add
  ```sql
  ALTER TABLE arena ADD COLUMN "{name}" {definition}
  ```
- `features/bank/transaction_service.py:148` alter_add
  ```sql
  ALTER TABLE player_data.bankinfo ADD COLUMN {expr} {data_type}
  ```
- `features/base/indexed_ranking.py:40` create_index
  ```sql
  CREATE INDEX IF NOT EXISTS "{name}" ON "{table}" ({expr})
  ```
- `features/base/migrations.py:94` create_table
  ```sql
  CREATE TABLE IF NOT EXISTS "{table}"(user_id TEXT PRIMARY KEY)
  ```
- `features/base/migrations.py:98` alter_add
  ```sql
  ALTER TABLE "{table}" ADD COLUMN "{name}" {datatype}
  ```
- `features/base/migrations.py:152` alter_add
  ```sql
  ALTER TABLE stone_contest_operations ADD COLUMN {name} {definition}
  ```
- `features/base/migrations.py:236` alter_add
  ```sql
  ALTER TABLE xiangyuan_limit ADD COLUMN "{name}" {definition}
  ```
- `features/boss/transaction_service.py:270` unclassified
  ```sql
  ALTER TABLE {schema}.{expr} ADD COLUMN {expr} {data_type} DEFAULT NULL
  ```
- `features/boss/transaction_service.py:1274` alter_add
  ```sql
  ALTER TABLE boss ADD COLUMN {expr} INTEGER DEFAULT 0
  ```
- `features/buff/migrations.py:50` alter_add
  ```sql
  ALTER TABLE partner ADD COLUMN "{name}" {data_type}
  ```
- `features/buff/migrations.py:112` alter_add
  ```sql
  ALTER TABLE closing_settlement_operations ADD COLUMN "{field}" {definition}
  ```
- `features/buff/relation_transaction_utils.py:12` unclassified
  ```sql
  CREATE TABLE IF NOT EXISTS player_data.{table_sql} (user_id TEXT PRIMARY KEY)
  ```
- `features/buff/relation_transaction_utils.py:14` unclassified
  ```sql
  ALTER TABLE player_data.{table_sql} ADD COLUMN {field_sql} {data_type}
  ```
- `features/buff/transaction_service.py:72` unclassified
  ```sql
  CREATE TABLE IF NOT EXISTS {table} (user_id TEXT PRIMARY KEY)
  ```
- `features/buff/transaction_service.py:77` unclassified
  ```sql
  ALTER TABLE {table} ADD COLUMN {expr} TEXT
  ```
- `features/buff/transaction_service.py:274` unclassified
  ```sql
  CREATE TABLE IF NOT EXISTS {prefix}partner_cultivation_invites (invite_id TEXT PRIMARY KEY,inviter_id TEXT NOT NULL,target_id TEXT NOT NULL,count INTEGER NOT NULL,status TEXT NOT NULL,created_at REAL 
  ```
- `features/buff/transaction_service.py:279` unclassified
  ```sql
  CREATE UNIQUE INDEX IF NOT EXISTS {prefix}partner_invite_pending_inviter ON partner_cultivation_invites(inviter_id) WHERE status='pending'
  ```
- `features/buff/transaction_service.py:283` unclassified
  ```sql
  CREATE UNIQUE INDEX IF NOT EXISTS {prefix}partner_invite_pending_target ON partner_cultivation_invites(target_id) WHERE status='pending'
  ```
- `features/buff/transaction_service.py:2337` alter_add
  ```sql
  ALTER TABLE player_data.mix_elixir_info ADD COLUMN {expr} TEXT
  ```
- `features/dufang/migrations.py:63` alter_add
  ```sql
  ALTER TABLE economy_log ADD COLUMN "{name}" {definition}
  ```
- `features/dufang/migrations.py:93` alter_add
  ```sql
  ALTER TABLE unseal_data ADD COLUMN "{name}" {definition}
  ```
- `features/dungeon/migrations.py:10` alter_add
  ```sql
  ALTER TABLE "{table}" ADD COLUMN "{name}" {definition}
  ```
- `features/impart/migrations.py:147` alter_add
  ```sql
  ALTER TABLE "{table}" ADD COLUMN "{exact_field}" TEXT
  ```
- `features/impart/migrations.py:151` alter_add
  ```sql
  ALTER TABLE "{table}" ADD COLUMN "{state_field}" TEXT NOT NULL DEFAULT 'exact'
  ```
- `features/impart/migrations.py:263` alter_add
  ```sql
  ALTER TABLE "xiuxian_impart_duplicate_archive" ADD COLUMN "{name}" {declaration}
  ```
- `features/impart_pk/statistics_columns.py:49` unclassified
  ```sql
  CREATE TABLE IF NOT EXISTS {prefix}statistics(user_id TEXT PRIMARY KEY)
  ```
- `features/impart_pk/statistics_columns.py:55` unclassified
  ```sql
  ALTER TABLE {prefix}statistics ADD COLUMN "{field}" INTEGER DEFAULT 0
  ```
- `features/impart_pk/transaction_service.py:231` alter_add
  ```sql
  ALTER TABLE player_data.statistics ADD COLUMN {expr} INTEGER DEFAULT 0
  ```
- `features/impart_pk/transaction_service.py:361` alter_add
  ```sql
  ALTER TABLE player_data.statistics ADD COLUMN {expr} INTEGER DEFAULT 0
  ```
- `features/lunhui/transaction_service.py:251` unclassified
  ```sql
  CREATE TABLE IF NOT EXISTS player_data.{table_sql} (user_id TEXT PRIMARY KEY)
  ```
- `features/lunhui/transaction_service.py:259` unclassified
  ```sql
  ALTER TABLE player_data.{table_sql} ADD COLUMN {expr} {data_type}
  ```
- `features/map/migrations.py:115` alter_add
  ```sql
  ALTER TABLE dongfu_status ADD COLUMN "{name}" {definition}
  ```
- `features/map/migrations.py:180` alter_add
  ```sql
  ALTER TABLE "{table}" ADD COLUMN "{field}" {declaration}
  ```
- `features/mixelixir/migrations.py:31` alter_add
  ```sql
  ALTER TABLE mixelixir_refine_tasks ADD COLUMN "{name}" {definition}
  ```
- `features/mixelixir/transaction_service.py:1144` alter_add
  ```sql
  ALTER TABLE player_data.statistics ADD COLUMN {expr} INTEGER DEFAULT NULL
  ```
- `features/natal_treasure/transaction_service.py:91` alter_add
  ```sql
  ALTER TABLE player_data.natal_treasure ADD COLUMN {expr} INTEGER
  ```
- `features/past_life/transaction_service.py:118` alter_add
  ```sql
  ALTER TABLE player_data.past_life ADD COLUMN {expr} {data_type} DEFAULT NULL
  ```
- `features/past_life/transaction_service.py:315` alter_add
  ```sql
  ALTER TABLE player_data.past_life ADD COLUMN {expr} {data_type} DEFAULT NULL
  ```
- `features/past_life/transaction_service.py:328` alter_add
  ```sql
  ALTER TABLE player_data.statistics ADD COLUMN {expr} INTEGER DEFAULT 0
  ```
- `features/past_life/transaction_service.py:609` alter_add
  ```sql
  ALTER TABLE player_data.past_life ADD COLUMN {expr} {data_type} DEFAULT NULL
  ```
- `features/past_life/transaction_service.py:871` alter_add
  ```sql
  ALTER TABLE player_data.past_life ADD COLUMN {expr} {data_type} DEFAULT NULL
  ```
- `features/pet/storage.py:341` unclassified
  ```sql
  CREATE TABLE {item_table_sql} (                     {expr} TEXT PRIMARY KEY,                     {expr} TEXT NOT NULL,                     {expr} TEXT NOT NULL,                     {expr} INTEGER DEFA
  ```
- `features/pet/storage.py:374` unclassified
  ```sql
  ALTER TABLE {item_table_sql} ADD COLUMN {expr} {data_type}
  ```
- `features/pet/storage.py:377` unclassified
  ```sql
  CREATE UNIQUE INDEX IF NOT EXISTS {expr} ON {item_table_sql} ({expr}, {expr})
  ```
- `features/pet/storage.py:381` unclassified
  ```sql
  CREATE INDEX IF NOT EXISTS {expr} ON {item_table_sql} ({expr}, {expr})
  ```
- `features/pet/storage.py:765` unclassified
  ```sql
  ALTER TABLE {expr} ADD COLUMN {expr} TEXT DEFAULT NULL
  ```
- `features/pet/storage.py:769` unclassified
  ```sql
  CREATE TABLE {expr} (                 {expr} TEXT PRIMARY KEY,                 {expr} TEXT NOT NULL,                 {expr} TEXT NOT NULL,                 {expr} INTEGER DEFAULT 0,                 {ex
  ```
- `features/pet/storage.py:802` unclassified
  ```sql
  ALTER TABLE {expr} ADD COLUMN {expr} {data_type}
  ```
- `features/pet/storage.py:805` unclassified
  ```sql
  CREATE UNIQUE INDEX IF NOT EXISTS {expr} ON {expr} ({expr}, {expr})
  ```
- `features/pet/storage.py:809` unclassified
  ```sql
  CREATE INDEX IF NOT EXISTS {expr} ON {expr} ({expr}, {expr})
  ```
- `features/rift/migrations.py:118` alter_add
  ```sql
  ALTER TABLE rift_entries ADD COLUMN {column} {definition}
  ```
- `features/rift/migrations.py:138` alter_add
  ```sql
  ALTER TABLE rift_entry_operations ADD COLUMN {column} {definition}
  ```
- `features/rift/transaction_service.py:72` unclassified
  ```sql
  ALTER TABLE {table} ADD COLUMN {column} {definition}
  ```
- `features/rift/transaction_service.py:646` unclassified
  ```sql
  CREATE TABLE IF NOT EXISTS player_data.{table_sql}(user_id TEXT PRIMARY KEY)
  ```
- `features/rift/transaction_service.py:649` unclassified
  ```sql
  ALTER TABLE player_data.{table_sql} ADD COLUMN {field_sql} {data_type}
  ```
- `features/rift/transaction_service.py:770` unclassified
  ```sql
  CREATE TABLE IF NOT EXISTS {table} (operation_id TEXT PRIMARY KEY,payload TEXT NOT NULL,explore_count INTEGER NOT NULL,message TEXT NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)
  ```
- `features/sect/migrations.py:62` alter_add
  ```sql
  ALTER TABLE sect_weekly_goal ADD COLUMN "{field}" {definition}
  ```
- `features/tasks/migrations.py:19` alter_add
  ```sql
  ALTER TABLE xiuxian_tasks ADD COLUMN "{field}" TEXT
  ```
- `features/tasks/migrations.py:65` alter_add
  ```sql
  ALTER TABLE economy_log ADD COLUMN "{field}" {definition}
  ```
- `features/tasks/migrations.py:83` alter_add
  ```sql
  ALTER TABLE task_reward_claim_operations ADD COLUMN "{field}" {definition}
  ```
- `features/tianti/transaction_service.py:171` alter_add
  ```sql
  ALTER TABLE tianti_info ADD COLUMN {expr} TEXT
  ```
- `features/tianti/transaction_service.py:284` alter_add
  ```sql
  ALTER TABLE player_data.tianti_info ADD COLUMN {expr} TEXT
  ```
- `features/tianti/transaction_service.py:444` alter_add
  ```sql
  ALTER TABLE tianti_info ADD COLUMN {expr} TEXT
  ```
- `features/tianti/transaction_service.py:596` alter_add
  ```sql
  ALTER TABLE tianti_info ADD COLUMN {expr} TEXT
  ```
- `features/tianti/transaction_service.py:767` alter_add
  ```sql
  ALTER TABLE player_data.tianti_info ADD COLUMN {expr} TEXT
  ```
- `features/tianti/transaction_service.py:974` alter_add
  ```sql
  ALTER TABLE player_data.tianti_info ADD COLUMN {expr} TEXT
  ```
- `features/tower/transaction_service.py:127` alter_add
  ```sql
  ALTER TABLE tower ADD COLUMN "{field}" {definition}
  ```
- `features/trade/migrations.py:197` alter_add
  ```sql
  ALTER TABLE xianshi_operations ADD COLUMN {name} {definition}
  ```
- `features/trade/trade_repository.py:1806` alter_add
  ```sql
  ALTER TABLE xianshi_operations ADD COLUMN {column_name} {column_sql}
  ```
- `features/training/transaction_service.py:158` alter_add
  ```sql
  ALTER TABLE training ADD COLUMN "{field}" {definition}
  ```
- `features/world_events/migrations.py:36` alter_add
  ```sql
  ALTER TABLE world_event_state ADD COLUMN "{name}" {data_type}
  ```
- `infrastructure/database/backend.py:496` unclassified
  ```sql
  ALTER TABLE {expr} ADD COLUMN {expr} {definition}
  ```
- `infrastructure/database/game_migrations.py:24` unclassified
  ```sql
  CREATE TABLE IF NOT EXISTS {expr} (             version TEXT PRIMARY KEY,             applied_at TEXT NOT NULL         )
  ```
- `infrastructure/database/game_migrations.py:62` unclassified
  ```sql
  CREATE INDEX IF NOT EXISTS {expr}         ON {expr} ({column_sql})
  ```
- `infrastructure/database/game_migrations.py:89` unclassified
  ```sql
  CREATE INDEX IF NOT EXISTS {expr}             ON {expr} ({expression})
  ```

## 6. 跳过的表

- `player_data.{table}（表名含非 ASCII 或非法字符）`

## 7. 索引清单

- game_data.activity_boss_damage.idx_activity_boss_damage_rank ← observed:sqlite-startup:0
- game_data.activity_boss_fight_log.idx_activity_boss_fight_daily ← observed:sqlite-startup:0
- game_data.activity_boss_milestone_claim_reservations.idx_activity_boss_milestone_reservations_operation ← features/activity_reward/migrations.py:405
- game_data.activity_boss_rank_claim_reservations.idx_activity_boss_rank_reservations_operation ← features/activity_reward/migrations.py:588
- game_data.activity_collect_drop_log.idx_activity_collect_drop_daily ← features/activity/migrations.py:42
- game_data.activity_pass_event_log.idx_activity_pass_event_daily ← features/activity/migrations.py:41
- game_data.activity_pass_reward_claim_reservations.idx_activity_pass_claim_reservations_operation ← features/activity_reward/migrations.py:215
- game_data.activity_point_event_log.idx_activity_point_event_daily ← features/activity/migrations.py:40
- game_data.activity_task_reward_claim_reservations.idx_activity_task_claim_reservations_operation ← features/activity_reward/migrations.py:110
- game_data.activity_user.idx_activity_user_sign_rank ← features/activity/migrations.py:184
- game_data.admin_accessory_batch_operations.admin_accessory_batch_running_idx ← features/admin_asset/migrations.py:141
- game_data.admin_accessory_batch_targets.admin_accessory_batch_targets_pending_idx ← features/admin_asset/migrations.py:160
- game_data.admin_id_swap_operations.admin_id_swap_pending_operations ← features/admin/migrations.py:37
- game_data.admin_id_update_operations.admin_id_update_pending_operations ← features/admin/migrations.py:63
- game_data.admin_impart_stone_batch_operations.admin_impart_stone_batch_running_idx ← features/admin_asset/migrations.py:174
- game_data.admin_impart_stone_batch_targets.admin_impart_stone_batch_targets_pending_idx ← features/admin_asset/migrations.py:193
- game_data.admin_item_batch_operations.admin_item_batch_running_idx ← features/admin_asset/migrations.py:217
- game_data.admin_item_batch_targets.admin_item_batch_targets_pending_idx ← features/admin_asset/migrations.py:229
- game_data.admin_player_status_batch_reset_operations.admin_player_status_batch_reset_running_idx ← features/admin/migrations.py:323
- game_data.admin_player_status_batch_reset_targets.admin_player_status_batch_reset_pending_idx ← features/admin/migrations.py:319
- game_data.admin_qqid_batch_entries.admin_qqid_batch_target ← features/admin/migrations.py:94
- game_data.admin_qqid_batches.admin_qqid_single_active ← features/admin/migrations.py:78
- game_data.admin_stone_batch_operations.admin_stone_batch_running_idx ← features/admin_asset/migrations.py:43
- game_data.admin_stone_batch_operations.admin_stone_batch_single_running_idx ← features/admin_asset/migrations.py:47
- game_data.admin_stone_batch_progress.admin_stone_batch_progress_pending_idx ← features/admin_asset/migrations.py:59
- game_data.auction_sessions.auction_one_active_session ← features/auction/migrations.py:26
- game_data.back.idx_back_user_goods_unique ← infrastructure/database/game_storage.py:485
- game_data.domain_outbox.direct_breakthrough_pending_outbox ← plugin.py:339
- game_data.dufang_bets.dufang_bets_user_idx ← features/dufang/migrations.py:161
- game_data.dufang_player_outbox.dufang_player_outbox_pending_idx ← features/dufang/migrations.py:157
- game_data.dufang_share_progress.dufang_share_progress_pending_idx ← features/dufang/migrations.py:30
- game_data.economy_log.idx_economy_log_created_at ← features/economy_ledger/migrations.py:27
- game_data.economy_log.idx_economy_log_event_id ← features/auction/migrations.py:113
- game_data.economy_log.idx_economy_log_event_id ← infrastructure/database/economy.py:54
- game_data.economy_log.idx_economy_log_sect_time ← infrastructure/database/economy.py:51
- game_data.economy_log.idx_economy_log_source_action ← infrastructure/database/economy.py:52
- game_data.economy_log.idx_economy_log_source_action_time ← features/economy_ledger/migrations.py:32
- game_data.economy_log.idx_economy_log_stone_delta ← features/economy_ledger/migrations.py:47
- game_data.economy_log.idx_economy_log_trace_id ← features/economy_ledger/migrations.py:42
- game_data.economy_log.idx_economy_log_trace_id ← infrastructure/database/economy.py:53
- game_data.economy_log.idx_economy_log_user_source_time ← features/economy_ledger/migrations.py:37
- game_data.economy_log.idx_economy_log_user_time ← infrastructure/database/economy.py:50
- game_data.entertainment_game_rooms.entertainment_game_rooms_status_idx ← features/entertainment/migrations.py:188
- game_data.entertainment_guess_sessions.entertainment_guess_sessions_expiry_idx ← features/entertainment/migrations.py:228
- game_data.entertainment_newapi_accounts.entertainment_newapi_auto_idx ← features/entertainment/migrations.py:381
- game_data.lottery_participants.idx_lottery_participants_date ← compatibility/legacy_base_lottery.py:140
- game_data.lottery_winner_history.idx_lottery_winners_time ← compatibility/legacy_base_lottery.py:144
- game_data.messages.idx_messages_created_at ← infrastructure/database/message_store.py:112
- game_data.messages.idx_messages_direction ← infrastructure/database/message_store.py:105
- game_data.messages.idx_messages_group_id ← infrastructure/database/message_store.py:110
- game_data.messages.idx_messages_group_latest ← infrastructure/database/message_store.py:113
- game_data.messages.idx_messages_group_time ← infrastructure/database/message_store.py:115
- game_data.messages.idx_messages_message_id ← infrastructure/database/message_store.py:107
- game_data.messages.idx_messages_private_latest ← infrastructure/database/message_store.py:114
- game_data.messages.idx_messages_private_time ← infrastructure/database/message_store.py:116
- game_data.messages.idx_messages_reference_id ← infrastructure/database/message_store.py:108
- game_data.messages.idx_messages_scene ← infrastructure/database/message_store.py:106
- game_data.messages.idx_messages_source_message_id ← infrastructure/database/message_store.py:109
- game_data.messages.idx_messages_user_id ← infrastructure/database/message_store.py:111
- game_data.season_rank.idx_season_rank_query ← infrastructure/database/message_store.py:125
- game_data.season_rank.season_score_exact_order_v1 — 跳过表达式列 ['xiuxian_int_sort_key_compact("score"']（MySQL 函数索引需改写为 ((expr)) 语法）
- game_data.season_rank.season_score_exact_order_v1 ← observed:sqlite-startup:0
- game_data.season_rank.season_score_exact_rank_v1 — 跳过表达式列 ['CASE WHEN xiuxian_int_cmp("score",0']（MySQL 函数索引需改写为 ((expr)) 语法）
- game_data.season_rank.season_score_exact_rank_v1 ← observed:sqlite-startup:0
- game_data.sect_task_state.idx_sect_task_state_sect_period ← features/sect/migrations.py:118
- game_data.sect_weekly_goal.idx_sect_weekly_goal_week ← features/sect/migrations.py:64
- game_data.sign_in_daily.sign_in_daily_date ← features/sign_in/migrations.py:35
- game_data.user_nicknames.idx_user_nicknames_source_group_id ← infrastructure/database/message_store.py:121
- game_data.user_nicknames.idx_user_nicknames_username ← infrastructure/database/message_store.py:120
- game_data.user_xiuxian.idx_user_xiuxian_realm_rank_v1 — 跳过表达式列 ['xiuxian_int_sort_key_compact("exp"']（MySQL 函数索引需改写为 ((expr)) 语法）
- game_data.user_xiuxian.idx_user_xiuxian_root_rank_v1 ← infrastructure/database/game_migrations.py:173
- game_data.user_xiuxian.idx_user_xiuxian_user_id ← infrastructure/database/game_storage.py:358
- game_data.user_xiuxian.idx_user_xiuxian_user_id_numeric_v1 — 跳过表达式列 ['CAST(user_id AS NUMERIC']（MySQL 函数索引需改写为 ((expr)) 语法）
- game_data.user_xiuxian.idx_user_xiuxian_user_id_unique ← infrastructure/database/game_migrations.py:333
- game_data.user_xiuxian.idx_user_xiuxian_user_name ← infrastructure/database/game_storage.py:359
- game_data.user_xiuxian.idx_user_xiuxian_user_stamina ← infrastructure/database/game_storage.py:360
- game_data.user_xiuxian.map_nearby_profile_text_uid — 跳过表达式列 ['CAST(user_id AS TEXT']（MySQL 函数索引需改写为 ((expr)) 语法）
- game_data.void_realm_invites.void_realm_incoming_invites ← features/void_realm/migrations.py:16
- game_data.void_realm_previews.void_realm_preview_expiry ← features/void_realm/interaction_migration.py:8
- game_data.void_realm_runs.void_realm_one_active_run ← features/void_realm/migrations.py:9
- game_data.void_realm_runs.void_realm_owner_records ← features/void_realm/migrations.py:10
- game_data.xiuxian_impart.xiuxian_impart_user_id_unique ← observed:sqlite-startup:0
- player_data.arena.arena_score_exact_order_v1 — 跳过表达式列 ['xiuxian_int_sort_key_compact(COALESCE("score",0']（MySQL 函数索引需改写为 ((expr)) 语法）
- player_data.arena.arena_score_exact_rank_v1 — 跳过表达式列 ['CASE WHEN xiuxian_int_cmp(COALESCE("score",0']（MySQL 函数索引需改写为 ((expr)) 语法）
- player_data.boss_limit.boss_integral_exact_order_v1 — 跳过表达式列 ['xiuxian_int_sort_key_compact(COALESCE("integral",0']（MySQL 函数索引需改写为 ((expr)) 语法）
- player_data.boss_limit.boss_integral_exact_rank_v1 — 跳过表达式列 ['CASE WHEN xiuxian_int_cmp(COALESCE("integral",0']（MySQL 函数索引需改写为 ((expr)) 语法）
- player_data.domain_outbox.direct_breakthrough_pending_outbox ← observed:sqlite-startup:0
- player_data.dungeon_reset_operations.dungeon_reset_business_date_idx ← compatibility/legacy_dungeon_reset.py:188
- player_data.dungeon_reset_operations.dungeon_reset_business_date_idx ← features/dungeon/migrations.py:261
- player_data.dungeon_reset_operations.dungeon_reset_operation_id_uq ← compatibility/legacy_dungeon_reset.py:184
- player_data.dungeon_reset_operations.dungeon_reset_operation_id_uq ← features/dungeon/migrations.py:257
- player_data.dungeon_team_invites.dungeon_team_invites_expiry_idx ← features/dungeon/migrations.py:189
- player_data.dungeon_team_invites.idx_dungeon_team_invites_pending ← compatibility/legacy_dungeon_team_transactions.py:138
- player_data.dungeon_team_invites.idx_dungeon_team_invites_pending ← features/dungeon/migrations.py:52
- player_data.dungeon_team_invites.idx_dungeon_team_invites_pending 名称重复，已跳过
- player_data.dungeon_team_members.dungeon_team_members_member_idx ← features/dungeon/migrations.py:155
- player_data.map_status.map_nearby_position_text_uid — 跳过表达式列 ['CAST(user_id AS TEXT']（MySQL 函数索引需改写为 ((expr)) 语法）
- player_data.map_status.map_nearby_position_text_uid ← features/map/migrations.py:202
- player_data.mentor_applications.mentor_application_pending_apprentice ← features/buff/transaction_service.py:1462
- player_data.mentor_applications.mentor_application_pending_expiry ← features/buff/transaction_service.py:1466
- player_data.mentor_applications.mentor_application_pending_mentor ← features/buff/transaction_service.py:1470
- player_data.partner_cultivation_invites.partner_invite_pending_inviter ← features/buff/migrations.py:73
- player_data.partner_cultivation_invites.partner_invite_pending_target ← features/buff/migrations.py:77
- player_data.player_pet_item.idx_player_pet_item_user_active ← features/pet/storage.py:376
- player_data.player_pet_item.idx_player_pet_item_user_uid ← features/pet/storage.py:376
- player_data.task_reward_claim_reservations.idx_task_reward_claim_reservations_operation ← features/tasks/migrations.py:102
- player_data.teams.dungeon_teams_leader_idx ← features/dungeon/migrations.py:160
- player_data.training.training_completed_exact_rank_v1 — 跳过表达式列 ['CASE WHEN xiuxian_int_cmp(COALESCE("completed",0']（MySQL 函数索引需改写为 ((expr)) 语法）
- player_data.training.training_completed_rank_idx — 跳过表达式列 ['CAST(COALESCE(completed,0']（MySQL 函数索引需改写为 ((expr)) 语法）
- player_data.training.training_points_exact_rank_v1 — 跳过表达式列 ['CASE WHEN xiuxian_int_cmp(COALESCE("points",0']（MySQL 函数索引需改写为 ((expr)) 语法）
- player_data.training.training_points_rank_idx — 跳过表达式列 ['CAST(COALESCE(points,0']（MySQL 函数索引需改写为 ((expr)) 语法）
- trade_data.domain_outbox.direct_breakthrough_pending_outbox ← observed:sqlite-startup:0
- impart_data.domain_outbox.direct_breakthrough_pending_outbox ← observed:sqlite-startup:0
- impart_data.xiuxian_impart.xiuxian_impart_user_id_unique ← features/impart/migrations.py:339
- message_data.domain_outbox.direct_breakthrough_pending_outbox ← observed:sqlite-startup:0
- message_data.messages.idx_messages_created_at ← observed:sqlite-startup:0
- message_data.messages.idx_messages_direction ← observed:sqlite-startup:0
- message_data.messages.idx_messages_group_id ← observed:sqlite-startup:0
- message_data.messages.idx_messages_group_latest ← observed:sqlite-startup:0
- message_data.messages.idx_messages_group_time ← observed:sqlite-startup:0
- message_data.messages.idx_messages_message_id ← observed:sqlite-startup:0
- message_data.messages.idx_messages_private_latest ← observed:sqlite-startup:0
- message_data.messages.idx_messages_private_time ← observed:sqlite-startup:0
- message_data.messages.idx_messages_reference_id ← observed:sqlite-startup:0
- message_data.messages.idx_messages_scene ← observed:sqlite-startup:0
- message_data.messages.idx_messages_source_message_id ← observed:sqlite-startup:0
- message_data.messages.idx_messages_user_id ← observed:sqlite-startup:0
- message_data.user_nicknames.idx_user_nicknames_source_group_id ← observed:sqlite-startup:0
- message_data.user_nicknames.idx_user_nicknames_username ← observed:sqlite-startup:0
