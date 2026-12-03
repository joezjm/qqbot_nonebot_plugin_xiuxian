# 本机数据库表清单与建表语句索引

结构采集时间：`2026-11-30T21:22:44.468177+08:00`；源码基线：`fe8a8f54`。

## 1. 精确计数和边界

**本次本机独立部署实际发现5个SQLite数据库、535张应用表、110个显式索引、4个触发器、0个视图，共3268个已声明字段。**排除SQLite自动索引/sequence等内部对象，表以`(owner, table)`计数；同名表在不同库不能合并。

| 本机文件 | PostgreSQL schema | 表 | 显式索引 | 触发器 |
|---|---|---:|---:|---:|
| `data/xiuxian/message.db` | `message` | 6 | 15 | 0 |
| `data/xiuxian/player.db` | `player` | 100 | 21 | 0 |
| `data/xiuxian/trade.db` | `trade` | 17 | 1 | 0 |
| `data/xiuxian/xiuxian.db` | `game` | 397 | 71 | 3 |
| `data/xiuxian/xiuxian_impart.db` | `impart` | 15 | 2 | 1 |
| **合计** | | **535** | **110** | **4** |

- 535是**已部署物理表**，名字精确去重后是500，不能用500替代迁移表数。`operation_ledger`等同名表的owner不同，内容及职责也不同。
- 源码AST在排除测试/docstring后提取532个静态字面量名字，489个与本机同名匹配，另43个未出现在本次本机结构中；动态建表片段还有73处。532不是部署表数，动态片段不是73张新表。
- 本机现存535表是当前数据结构基线；全功能目标仍需确认43个源码候选的owner/可达性和动态表，再追加目标运行控制结构。不能将`535+43=578`宣称完整最终表数。
- 活动配置独立库本次运行目录扫描没有发现，不表示旧活动功能永远无需迁移。备份、.venv、日志和stage目录按清单排除。
- 读取的是`sqlite_master`及PRAGMA结构元数据，没有玩家行/余额/消息；每库只读事务取结构，**不是停机后一致的多库数据快照**。上线前要冻结全部写者重新确认结构。

## 2. 建表SQL在哪看

| 文件 | 内容及用途 |
|---|---|
| [sqlite_schema.sql](sqlite_schema.sql) | 535表原始CREATE及110显式索引、4触发器；每个DATABASE分段属于不同SQLite文件，不能全部执行到一个库 |
| [postgresql_schema_draft.sql](postgresql_schema_draft.sql) | 535表的PG17结构审阅稿，不包含数据、43个待确认候选或新运行控制表；未在PG引擎执行 |
| [schema_inventory.json](schema_inventory.json) | 每表DDL、3268字段、PK/索引/外键及每库结构hash；仅元数据 |
| [postgresql_conversion_notes.json](postgresql_conversion_notes.json) | rowid、空PK声明、整数资产、CHECK及跳过索引的逐表差异 |
| [sqlite_source_candidates.sql](sqlite_source_candidates.sql) | 43个源码未实例化表的原片段，全部注释化，不能执行；同表可能有多个旧版本 |
| [source_schema_candidates.json](source_schema_candidates.json) | 43个候选源码位置和73个动态片段，owner/可达性需实施时确认 |
| [generate_pg_schema.py](generate_pg_schema.py) | 离线审阅稿生成器，只读上述JSON，不访问DB；默认拒绝覆盖已有输出；不是应用PG兼容层 |
| [minimum_cost_plan.md](minimum_cost_plan.md) | 本次具体代码改造、DDL差异、最低成本取舍与验收方案 |

PG草案保留18个隐式UNIQUE约束、21个CHECK、7个NOT VALID外键和4个触发器；转换107个原显式索引，新增1个ASCII NOCASE索引，3个原CAST索引留待复核。PK/UNIQUE自动生成索引、rowid身份列及新索引也占空间，110不是目标总索引数。

INTEGER声明可能存小数甚至日期文本，不能只看DDL盲转；已显式保留角色`create_time`/`level_up_cd`为TEXT。草案通用整数声明先映射NUMERIC，15个明确资产字段使用精确整数domain，不代表完整字段精度合约已审核。原TEXT使用 `COLLATE "C"`，193个TIMESTAMP声明列的实际值/读回类型仍需审核；PG CURRENT_TIMESTAMP是事务起点，不等于SQLite语句时间。详细时间、序列高水位和参数合约见[最低成本方案](minimum_cost_plan.md)。

为不丢来源，草案对26个INTEGER PK表使用原ID alias、其余509表增加`__sqlite_rowid`身份列；**不是强制生产加509个冗余序列**。实际基线可按rowid调用分析收敛，将非业务来源映射移到staging，不能用ctid代替。420表的原非alias主键声明未显式NOT NULL，不等于发现420表有空数据；PG主键更严格，上线前需真实隔离数据校验。

## 3. 535张现存表逐项列表

### `message` — 6张

源文件：`data/xiuxian/message.db`；结构SHA256：`a78be2d2ddb9bc843ef7293f7c93adc9bac4ffcaadeb7ee79a43912d9c188b62`。

| 表名 | 原字段数 | 原主键 | rowid/差异提醒 |
|---|---:|---|---|
| `domain_outbox` | 10 | `event_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `messages` | 17 | `id` | 原ID alias: `id` |
| `operation_audit` | 11 | `audit_id` | 原ID alias: `audit_id`；跨库同名不能合并 |
| `operation_ledger` | 7 | `operation_id`、`action` | 隐式rowid需来源映射；跨库同名不能合并 |
| `schema_migrations` | 5 | `version` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `user_nicknames` | 8 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |

### `player` — 100张

源文件：`data/xiuxian/player.db`；结构SHA256：`217e8e1b0ddd8fe7759452c30be31ea0a6b47d90147252381db4ae6296e99e89`。

| 表名 | 原字段数 | 原主键 | rowid/差异提醒 |
|---|---:|---|---|
| `accessory_package_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `admin_id_swap_step_receipts` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `admin_id_update_step_receipts` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `arena` | 16 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `arena_state_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `arena_weekly_rank_reduction_operations` | 11 | `business_week` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `arena_weekly_rank_reduction_targets` | 11 | `business_week`、`user_id` | 隐式rowid需来源映射 |
| `attached_schema_migrations` | 4 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `auction_bid_statistics_events` | 5 | `operation_id`、`event_key` | 隐式rowid需来源映射 |
| `auction_settlement_statistics_events` | 5 | `event_id`、`event_key` | 隐式rowid需来源映射 |
| `avatar` | 5 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `avatar_initialization_plans` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `avatar_operation_receipts` | 5 | `operation_id`、`action` | 隐式rowid需来源映射 |
| `boss` | 4 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `boss_limit` | 2 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `boss_weekly_purchases` | 2 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `closing_statistics_events` | 5 | `event_id`、`event_key` | 隐式rowid需来源映射 |
| `dao_record` | 4 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `demon_attack_settlement_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `demon_event_lifecycle_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `demon_wave_refresh_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `direct_breakthrough_relation_receipts` | 4 | `event_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `domain_outbox` | 10 | `event_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `dongfu_status` | 23 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dufang_player_operation_receipts` | 4 | `operation_id`、`event_type` | 隐式rowid需来源映射 |
| `dufang_share_player_receipts` | 6 | `operation_id`、`target_id` | 隐式rowid需来源映射 |
| `dufang_sharing_preferences` | 2 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dungeon_global_state` | 9 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dungeon_reset_operations` | 9 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dungeon_session_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dungeon_team_exit_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dungeon_team_invites` | 13 | `invite_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dungeon_team_members` | 3 | `team_id`、`member_id` | 隐式rowid需来源映射 |
| `dungeon_team_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `game_event_statistics_events` | 5 | `event_id`、`event_key` | 隐式rowid需来源映射 |
| `impart_pk_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `impart_pk_state` | 3 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_project_join_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_project_members` | 2 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_project_meta` | 2 | `meta_key` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_combat_plan_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_combat_settlement` | 2 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_cooldown` | 4 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_daily_limit` | 6 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_dao_battle_operations` | 3 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_explore_status` | 9 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_home_return_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_interactive_actions` | 10 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_interactive_terminal_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_mission` | 6 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_status` | 5 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `mentor` | 6 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `natal_awaken_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `natal_treasure_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `operation_audit` | 11 | `audit_id` | 原ID alias: `audit_id`；跨库同名不能合并 |
| `operation_ledger` | 7 | `operation_id`、`action` | 隐式rowid需来源映射；跨库同名不能合并 |
| `partner` | 4 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `partner_cultivation_invites` | 8 | `invite_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `partner_two_exp_usage` | 3 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `past_life` | 20 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `pet_active_switch_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `pet_fusion_breakthrough_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `pet_skill_replace_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `pet_travel_start_operations` | 3 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `player_accessory` | 6 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `player_dungeon_status` | 9 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `player_pet` | 7 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `player_pet_item` | 11 | `id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `rift` | 2 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `schema_migrations` | 5 | `version` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `sect_fairyland_claim_days` | 4 | `user_id`、`sect_id` | 隐式rowid需来源映射 |
| `sect_fairyland_claim_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `spirit_vein_lifecycle_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `statistics` | 73 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `status` | 2 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `task_progress_event_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `task_reward_claim_player_operations` | 9 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `task_reward_claim_reservations` | 6 | `user_id`、`cycle`、`period`、`task_key` | 隐式rowid需来源映射 |
| `team_cd` | 3 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `teams` | 10 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tianti_breakthrough_operations` | 10 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tianti_info` | 11 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tianti_qiaoxue_operations` | 9 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tianti_settlement_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `title` | 3 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `title_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `title_transaction_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tower` | 5 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tower_state_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `training` | 8 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `training_state_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `unseal_data` | 10 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `world_boss_daily_limit_reset_operations` | 8 | `business_date` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `world_boss_daily_limit_reset_targets` | 7 | `business_date`、`user_id` | 隐式rowid需来源映射 |
| `world_boss_full_refresh_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `world_boss_manual_spawn_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `world_boss_state` | 4 | `state_key` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `world_event_state` | 14 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xiangyuan_limit` | 4 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xiuxian_tasks` | 7 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |

### `trade` — 17张

源文件：`data/xiuxian/trade.db`；结构SHA256：`97826ea7012dc3d36b4de5fcf2d19f5d929848d533468ff92efd916361d67178`。

| 表名 | 原字段数 | 原主键 | rowid/差异提醒 |
|---|---:|---|---|
| `admin_id_swap_step_receipts` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `admin_id_update_step_receipts` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `auction_current` | 11 | `id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `auction_history` | 15 | `id` | 原ID alias: `id`；跨库同名不能合并 |
| `auction_player_upload` | 5 | `user_id`、`item_id` | 隐式rowid需来源映射 |
| `domain_outbox` | 10 | `event_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `guishi_expired_order_operations` | 9 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `guishi_immediate_match_requests` | 8 | `order_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `guishi_info` | 3 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `guishi_item` | 8 | `id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `guishi_match_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `guishi_order_cancel_operations` | 11 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `guishi_order_create_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `operation_audit` | 11 | `audit_id` | 原ID alias: `audit_id`；跨库同名不能合并 |
| `operation_ledger` | 7 | `operation_id`、`action` | 隐式rowid需来源映射；跨库同名不能合并 |
| `schema_migrations` | 5 | `version` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `xianshi_item` | 7 | `id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |

### `game` — 397张

源文件：`data/xiuxian/xiuxian.db`；结构SHA256：`a45ad1c668aeb691e47d5a241ce8917f8d8ceb6e9d4821f583ab4b64749b80aa`。

| 表名 | 原字段数 | 原主键 | rowid/差异提醒 |
|---|---:|---|---|
| `accessory_package_operations` | 13 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `accessory_transaction_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_boss_damage` | 4 | `activity_key`、`user_id` | 隐式rowid需来源映射 |
| `activity_boss_fight_log` | 7 | `id` | 原ID alias: `id` |
| `activity_boss_milestone` | 3 | `activity_key`、`milestone_key` | 隐式rowid需来源映射 |
| `activity_boss_milestone_claim` | 4 | `activity_key`、`user_id`、`milestone_key` | 隐式rowid需来源映射 |
| `activity_boss_milestone_claim_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_boss_milestone_claim_reservations` | 5 | `activity_key`、`user_id`、`milestone_key` | 隐式rowid需来源映射 |
| `activity_boss_rank_claim` | 4 | `activity_key`、`user_id`、`tier_key` | 隐式rowid需来源映射 |
| `activity_boss_rank_claim_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_boss_rank_claim_reservations` | 5 | `activity_key`、`user_id`、`tier_key` | 隐式rowid需来源映射 |
| `activity_boss_settlement_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_boss_state` | 4 | `activity_key` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_claim_all_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_claim_all_steps` | 9 | `operation_id`、`step_name` | 隐式rowid需来源映射 |
| `activity_collect_claim` | 5 | `activity_key`、`user_id`、`phrase` | 隐式rowid需来源映射 |
| `activity_collect_drop_log` | 7 | `id` | 原ID alias: `id` |
| `activity_collect_exchange_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_collect_inventory` | 5 | `activity_key`、`user_id`、`word_char` | 隐式rowid需来源映射 |
| `activity_collect_pity_state` | 5 | `activity_key`、`user_id`、`event_key` | 隐式rowid需来源映射 |
| `activity_collect_synthesis_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_event_operations` | 3 | `event_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_item_inventory` | 5 | `activity_key`、`user_id`、`item_id` | 隐式rowid需来源映射 |
| `activity_pass_balance` | 6 | `activity_key`、`user_id` | 隐式rowid需来源映射 |
| `activity_pass_event_log` | 7 | `id` | 原ID alias: `id` |
| `activity_pass_reward_claim` | 4 | `activity_key`、`user_id`、`level` | 隐式rowid需来源映射 |
| `activity_pass_reward_claim_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_pass_reward_claim_reservations` | 5 | `activity_key`、`user_id`、`level` | 隐式rowid需来源映射 |
| `activity_point_balance` | 5 | `activity_key`、`user_id` | 隐式rowid需来源映射 |
| `activity_point_event_log` | 7 | `id` | 原ID alias: `id` |
| `activity_point_purchase` | 5 | `activity_key`、`user_id`、`item_key` | 隐式rowid需来源映射 |
| `activity_point_purchase_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_rank_claim` | 6 | `activity_key`、`user_id`、`board_key`、`tier_key` | 隐式rowid需来源映射 |
| `activity_reward_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_sign_log` | 10 | `id` | 原ID alias: `id` |
| `activity_sign_settlement_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_stage_claim` | 5 | `activity_key`、`user_id`、`stage_key` | 隐式rowid需来源映射 |
| `activity_task_claim_log` | 8 | `id` | 原ID alias: `id` |
| `activity_task_progress` | 10 | `activity_key`、`user_id`、`scope_type`、`scope_key`、`task_key` | 隐式rowid需来源映射 |
| `activity_task_reward_claim_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `activity_task_reward_claim_reservations` | 7 | `activity_key`、`user_id`、`scope_type`、`scope_key`、`task_key` | 隐式rowid需来源映射 |
| `activity_user` | 6 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_accessory_batch_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_accessory_batch_progress` | 6 | `operation_id`、`user_id` | 隐式rowid需来源映射 |
| `admin_accessory_batch_targets` | 6 | `operation_id`、`user_id` | 隐式rowid需来源映射 |
| `admin_accessory_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_asset_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_blackhouse_imports` | 2 | `import_key` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_blackhouse_status_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_blackhouse_users` | 4 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_exp_adjustment_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_exp_batch_adjustment_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_id_swap_operations` | 13 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_id_swap_step_receipts` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `admin_id_update_operations` | 12 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_id_update_step_receipts` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `admin_impart_stone_batch_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_impart_stone_batch_progress` | 6 | `operation_id`、`user_id` | 隐式rowid需来源映射 |
| `admin_impart_stone_batch_targets` | 6 | `operation_id`、`user_id` | 隐式rowid需来源映射 |
| `admin_impart_stone_operations` | 12 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_item_batch_grant_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_item_batch_grant_progress` | 3 | `operation_id`、`user_id` | 隐式rowid需来源映射 |
| `admin_item_batch_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_item_batch_targets` | 7 | `operation_id`、`user_id` | 隐式rowid需来源映射 |
| `admin_item_destroy_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_item_grant_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_level_change_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_player_status_batch_reset_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_player_status_batch_reset_progress` | 6 | `operation_id`、`user_id` | 隐式rowid需来源映射 |
| `admin_player_status_batch_reset_targets` | 3 | `operation_id`、`user_id` | 隐式rowid需来源映射 |
| `admin_player_status_reset_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_qqid_batch_entries` | 8 | `batch_id`、`source_id` | 隐式rowid需来源映射 |
| `admin_qqid_batch_requests` | 2 | `request_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_qqid_batches` | 6 | `batch_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_root_change_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_stone_adjustment_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_stone_batch_operations` | 12 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_stone_batch_progress` | 7 | `operation_id`、`user_id` | 隐式rowid需来源映射 |
| `admin_training_reset_operations` | 10 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `admin_training_reset_targets` | 5 | `operation_id`、`user_id` | 隐式rowid需来源映射 |
| `alchemy_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `arena_challenge_purchase_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `arena_challenge_settlement_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `arena_challenge_ticket_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `arena_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `arena_purchase_operations` | 10 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `arena_season_reward_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `auction_bid_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `auction_current` | 11 | `id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `auction_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `auction_history` | 15 | `id` | 原ID alias: `id`；跨库同名不能合并 |
| `auction_pending_claim_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `auction_pending_items` | 12 | `id` | 原ID alias: `id` |
| `auction_queue_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `auction_session_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `auction_sessions` | 9 | `session_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `auction_settlement_operations` | 15 | `auction_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `back` | 13 | 无显式主键 | 隐式rowid需来源映射 |
| `back_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `back_item_use_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `backpack_repair_tasks` | 16 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `bank_account_legacy_migration_audit` | 5 | `source_table` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `bank_account_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `bank_accounts` | 4 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `bank_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `base_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `batch_pet_egg_use_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `beg_daily_reward_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `beg_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `blessed_flag_replace_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `blessed_spot_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `boss_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `boss_purchase_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `breakthrough_rate_item_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `buff_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `buffinfo` | 12 | `id` | 原ID alias: `id` |
| `closing_enter_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `closing_settlement_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `combat_settlement_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `compensation_definition_operations` | 10 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `compensation_definition_revisions` | 2 | `record_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `compensation_definitions` | 5 | `record_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `compensation_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `compensation_legacy_migrations` | 4 | `migration_key` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `compensation_reward_catalog_migrations` | 8 | `migration_key` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `compensation_reward_definition_revisions` | 3 | `reward_type`、`record_id` | 隐式rowid需来源映射 |
| `compensation_reward_definitions` | 6 | `reward_type`、`record_id` | 隐式rowid需来源映射 |
| `cultivation_item_operations` | 10 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `daily_fortune_claims` | 7 | `user_id`、`fortune_date` | 隐式rowid需来源映射 |
| `demon_claim_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `direct_breakthrough_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `direct_breakthrough_plans` | 3 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `direct_breakthrough_relation_rewards` | 2 | `event_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `domain_outbox` | 10 | `event_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `dongfu_accelerate_operations` | 3 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dongfu_array_upgrade_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dongfu_expansion_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dongfu_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dongfu_fertilize_operations` | 3 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dongfu_harvest_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dongfu_infiltrate_failure_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dongfu_infiltrate_success_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dongfu_infiltration_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dongfu_patrol_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dongfu_plant_operations` | 3 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dongfu_visit_reward_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dufang_bet_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dufang_bet_resolutions` | 3 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dufang_bets` | 6 | `bet_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dufang_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dufang_payout_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dufang_player_outbox` | 7 | `event_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dufang_share_operations` | 13 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dufang_share_progress` | 9 | `operation_id`、`target_id` | 隐式rowid需来源映射 |
| `dungeon_explore_operations` | 11 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dungeon_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `dungeon_purchase_operations` | 9 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `economy_log` | 15 | `id` | 原ID alias: `id` |
| `economy_operations` | 3 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `entertainment_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `entertainment_game_room_migrations` | 6 | `migration_key` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `entertainment_game_rooms` | 5 | `game_type`、`room_id` | 隐式rowid需来源映射 |
| `entertainment_guess_sessions` | 5 | `game_type`、`user_id` | 隐式rowid需来源映射 |
| `entertainment_newapi_accounts` | 10 | `account_id` | 原ID alias: `account_id` |
| `entertainment_newapi_checkin_history` | 8 | `user_id`、`position` | 隐式rowid需来源映射 |
| `entertainment_newapi_migrations` | 8 | `migration_key` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `equipment_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `fusion_batch_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `fusion_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `fusion_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `guishi_take_item_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `illusion_choice_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `illusion_choice_stats` | 4 | `period_key`、`question_index`、`choice_index` | 隐式rowid需来源映射 |
| `illusion_choices` | 6 | `user_id`、`period_key` | 隐式rowid需来源映射 |
| `illusion_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `illusion_legacy_imports` | 1 | `import_key` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `illusion_user_state` | 5 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_cards` | 3 | `user_id`、`card_name` | 隐式rowid需来源映射；跨库同名不能合并 |
| `impart_closing_enter_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_closing_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_draw_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_explore_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_pk_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `impart_prayer_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_training_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `info_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `interactive_daily_fortune_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `interactive_daily_fortunes` | 6 | `user_id`、`business_date` | 隐式rowid需来源映射 |
| `interactive_exp_daily_claims` | 4 | `user_id`、`business_date` | 隐式rowid需来源映射 |
| `interactive_exp_daily_reward_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `interactive_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `interactive_greeting_claims` | 5 | `kind`、`business_date`、`user_id` | 隐式rowid需来源映射 |
| `interactive_greeting_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `interactive_stone_daily_claims` | 4 | `user_id`、`business_date` | 隐式rowid需来源映射 |
| `interactive_stone_daily_reward_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `invitation_reward_claims` | 4 | `user_id`、`threshold` | 隐式rowid需来源映射 |
| `invitation_reward_definitions` | 4 | `threshold` | 原ID alias: `threshold` |
| `invitation_reward_invites` | 4 | `inviter_id`、`invited_id` | 隐式rowid需来源映射 |
| `invitation_reward_migrations` | 5 | `migration_key` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `invitation_reward_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `lottery_legacy_migrations` | 4 | `migration_key` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `lottery_participants` | 4 | `business_date`、`user_id` | 隐式rowid需来源映射 |
| `lottery_pool_state` | 3 | `state_id` | 原ID alias: `state_id` |
| `lottery_settlement_operations` | 13 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `lottery_talisman_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `lottery_winner_history` | 8 | `id` | 原ID alias: `id` |
| `love_sand_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `lunhui_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_combat_settlement_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_combat_start_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_dongfu_build_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_explore_settlement_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_explore_start_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_interactive_start_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_mission_claim_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_movement_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_resource_reward_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `map_seed_purchase_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `mentor_dissolution_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `mixelixir_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `mixelixir_fire_control_upgrade_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `mixelixir_harvest_level_upgrade_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `mixelixir_harvest_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `mixelixir_refine_cost_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `mixelixir_refine_reward_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `mixelixir_refine_tasks` | 13 | `task_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `mixelixir_settlement_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `natal_effect_upgrade_operations` | 10 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `natal_engraving_operations` | 9 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `natal_forget_operations` | 9 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `natal_reawaken_operations` | 11 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `natal_training_operations` | 13 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `natal_treasure_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `normal_pvp_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `normal_training_operations` | 9 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `novice_gift_claim_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `operation_audit` | 11 | `audit_id` | 原ID alias: `audit_id`；跨库同名不能合并 |
| `operation_ledger` | 7 | `operation_id`、`action` | 隐式rowid需来源映射；跨库同名不能合并 |
| `package_reward_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `partner_cultivation_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `partner_token_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `past_life_choice_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `past_life_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `past_life_final_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `past_life_reset_operations` | 14 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `past_life_reset_targets` | 8 | `operation_id`、`user_id` | 隐式rowid需来源映射 |
| `past_life_start_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `permanent_atk_item_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `pet_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `pet_feed_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `pet_hatch_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `pet_release_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `pet_skill_reroll_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `pet_travel_claim_operations` | 3 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `player_rename_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `player_root_reroll_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `player_stamina_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `puppet_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `puppet_harvest_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `puppet_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `recovery_item_operations` | 12 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `reward_claim_counters` | 3 | `reward_type`、`record_id` | 隐式rowid需来源映射 |
| `reward_claims` | 4 | `reward_type`、`record_id`、`user_id` | 隐式rowid需来源映射 |
| `rift_demon_token_battle_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `rift_entries` | 7 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `rift_entry_counts` | 2 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `rift_entry_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `rift_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `rift_generation_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `rift_key_event_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `rift_settlement_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `rift_speedup_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `rift_termination_operations` | 3 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `rift_world_state` | 6 | `rift_key` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `schema_migrations` | 5 | `version` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `season_rank` | 9 | `rank_key`、`user_id`、`sect_id` | 隐式rowid需来源映射 |
| `season_rank_event_receipts` | 3 | `event_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_buff_search_operations` | 9 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_close_join_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_close_mountain_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_creation_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_daily_reset_operations` | 5 | `business_date` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_disband_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_donation_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_elixir_claim_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_elixir_room_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_fairyland_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_fairyland_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_inactive_disband_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_mainbuff_learn_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_member_join_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_member_removal_operations` | 11 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_name_refresh_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_open_join_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_owner_inherit_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_position_change_operations` | 9 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_practice_operations` | 9 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_rename_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_scheduled_material_grants` | 5 | `grant_key`、`sect_id` | 隐式rowid需来源映射 |
| `sect_secbuff_learn_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_shop_purchase_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_shop_weekly_purchases` | 4 | `user_id`、`week_key`、`item_id` | 隐式rowid需来源映射 |
| `sect_task_claim_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_task_settlement_operations` | 11 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sect_task_state` | 11 | `user_id`、`period` | 隐式rowid需来源映射 |
| `sect_weekly_goal` | 8 | `sect_id`、`week_key`、`goal_key` | 隐式rowid需来源映射 |
| `sect_weekly_reward_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sects` | 13 | `sect_id` | 原ID alias: `sect_id` |
| `sign_in_daily` | 6 | `user_id`、`business_date` | 隐式rowid需来源映射 |
| `sign_in_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sign_in_statistics_events` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sign_in_statistics_projection` | 3 | `user_id`、`event_key` | 隐式rowid需来源映射 |
| `sign_in_task_events` | 3 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `sign_in_task_projection` | 5 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `simulator_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `skill_learning_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `status_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `stone_contest_operations` | 14 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `stone_gift_limits` | 5 | `limit_date`、`user_id` | 隐式rowid需来源映射 |
| `stone_gift_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `stone_item_reward_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `stone_robbery_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `stone_training_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `task_reward_claim_operations` | 9 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tasks_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `three_cultivation_pill_operations` | 12 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tianti_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tianti_item_reward_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tianti_medicine_bath_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tianti_settlement_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tianti_stone_training_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tianti_training_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `title_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `tower_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tower_purchase_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `tower_settlement_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `trade_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `trade_guishi_deposit_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `trade_guishi_withdraw_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `trade_migrations` | 2 | `migration_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `training_event_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `training_event_resolutions` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `training_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `training_purchase_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `unbind_item_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `user_cd` | 5 | `user_id` | 隐式rowid需来源映射 |
| `user_tribulation` | 5 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `user_xiuxian` | 34 | `id` | 原ID alias: `id` |
| `void_realm_builds` | 3 | `owner` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `void_realm_catalog` | 7 | `owner`、`kind`、`definition` | 隐式rowid需来源映射 |
| `void_realm_invites` | 6 | `invite_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `void_realm_matches` | 4 | `match_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `void_realm_operations` | 6 | `owner`、`operation` | 隐式rowid需来源映射 |
| `void_realm_profiles` | 2 | `owner` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `void_realm_pvp_active` | 2 | `owner` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `void_realm_runs` | 6 | `run_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `work_abort_cleanup_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `work_active_snapshots` | 3 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `work_claim_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `work_daily_refresh_reset_operations` | 8 | `business_date` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `work_daily_refresh_reset_targets` | 6 | `business_date`、`user_id` | 隐式rowid需来源映射 |
| `work_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `work_item_use_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `work_offer_snapshots` | 3 | `user_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `work_refresh_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `work_settlement_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `world_boss_battle_operations` | 10 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `world_boss_full_refresh_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `world_boss_punishment_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `world_boss_state` | 4 | `state_key` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `world_events_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xiangyuan_claim_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xiangyuan_create_operations` | 5 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xiangyuan_gift_items` | 6 | `group_id`、`gift_id`、`goods_id` | 隐式rowid需来源映射 |
| `xiangyuan_gifts` | 9 | `group_id`、`gift_id` | 隐式rowid需来源映射 |
| `xiangyuan_groups` | 3 | `group_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xiangyuan_receivers` | 6 | `group_id`、`gift_id`、`user_id` | 隐式rowid需来源映射 |
| `xianshi_clear_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xianshi_item` | 7 | `id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `xianshi_listing_operations` | 11 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xianshi_name_removal_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xianshi_operations` | 13 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xianshi_plan_listing_operations` | 7 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xianshi_removal_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xianshi_stamina_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xianshi_watch_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `xianshi_watchlist` | 3 | `user_id`、`goods_name` | 隐式rowid需来源映射 |
| `xiuxian_impart` | 17 | `id` | 原ID alias: `id`；跨库同名不能合并 |
| `xiuxian_impart_duplicate_archive` | 24 | 无显式主键 | 隐式rowid需来源映射；跨库同名不能合并 |
| `xiuxian_numeric_rank_generation` | 4 | `singleton` | 原ID alias: `singleton` |
| `xiuxian_schema_migrations` | 2 | `version` | 隐式rowid需来源映射；空PK声明需数据检查 |

### `impart` — 15张

源文件：`data/xiuxian/xiuxian_impart.db`；结构SHA256：`906ca50edba259ab11a3a8dd943214b4dd64b491b97e9016f7c458b2b96f6764`。

| 表名 | 原字段数 | 原主键 | rowid/差异提醒 |
|---|---:|---|---|
| `admin_id_swap_step_receipts` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `admin_id_update_step_receipts` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `domain_outbox` | 10 | `event_id` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `impart_battle_batch_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_card_compose_operations` | 4 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_card_disassemble_operations` | 6 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_cards` | 3 | `user_id`、`card_name` | 隐式rowid需来源映射；跨库同名不能合并 |
| `impart_crystal_draw_operations` | 8 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_legacy_crystal_operations` | 3 | `operation_id` | 隐式rowid需来源映射；空PK声明需数据检查 |
| `impart_pk_feature_migrations` | 1 | `version` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `operation_audit` | 11 | `audit_id` | 原ID alias: `audit_id`；跨库同名不能合并 |
| `operation_ledger` | 7 | `operation_id`、`action` | 隐式rowid需来源映射；跨库同名不能合并 |
| `schema_migrations` | 5 | `version` | 隐式rowid需来源映射；空PK声明需数据检查；跨库同名不能合并 |
| `xiuxian_impart` | 19 | `id` | 原ID alias: `id`；跨库同名不能合并 |
| `xiuxian_impart_duplicate_archive` | 26 | 无显式主键 | 隐式rowid需来源映射；跨库同名不能合并 |

## 4. 源码存在但本机未实例化的43个候选

以下不是43张已丢失的数据表，也不是全部必须新增的生产表：可能为惰性、旧兼容、未启用或新结构。确认owner/启用路径/最终列定义后才纳入PG基线，不直接执行旧片段。

| 候选名 | 源码位置 |
|---|---|
| `activity_boss_reward_claim_operations` | [xiuxian/xiuxian_activity/transaction_service.py:1311](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_activity/transaction_service.py#L1311) |
| `activity_config_operations` | [xiuxian/xiuxian_activity/config_event_service.py:49](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_activity/config_event_service.py#L49) |
| `activity_config_state` | [xiuxian/xiuxian_activity/config_event_service.py:44](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_activity/config_event_service.py#L44) |
| `activity_state_migration_audit` | [features/activity/migrations.py:157](../../nonebot_plugin_xiuxian_2/features/activity/migrations.py#L157) |
| `apprentice_leave_operations` | [xiuxian/xiuxian_buff/transaction_service.py:2094](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L2094) |
| `arena_battle_settlement_operations` | [compatibility/legacy_arena_transactions.py:1060](../../nonebot_plugin_xiuxian_2/compatibility/legacy_arena_transactions.py#L1060) |
| `bank_deposit_operations` | [xiuxian/xiuxian_bank/transaction_service.py:49](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_bank/transaction_service.py#L49) |
| `bank_interest_operations` | [compatibility/legacy_bank_upgrade_interest.py:184](../../nonebot_plugin_xiuxian_2/compatibility/legacy_bank_upgrade_interest.py#L184) |
| `bank_upgrade_operations` | [compatibility/legacy_bank_upgrade_interest.py:43](../../nonebot_plugin_xiuxian_2/compatibility/legacy_bank_upgrade_interest.py#L43) |
| `bank_withdrawal_operations` | [xiuxian/xiuxian_bank/transaction_service.py:224](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_bank/transaction_service.py#L224) |
| `boss_reward_operations` | [xiuxian/xiuxian_boss/transaction_service.py:1383](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_boss/transaction_service.py#L1383) |
| `continuous_breakthrough_operations` | [compatibility/legacy_base_breakthrough.py:87](../../nonebot_plugin_xiuxian_2/compatibility/legacy_base_breakthrough.py#L87) |
| `continuous_tribulation_operations` | [compatibility/legacy_base_breakthrough.py:104](../../nonebot_plugin_xiuxian_2/compatibility/legacy_base_breakthrough.py#L104) |
| `cultivation_reset_operations` | [xiuxian/xiuxian_lunhui/transaction_service.py:38](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_lunhui/transaction_service.py#L38) |
| `destiny_tribulation_operations` | [compatibility/legacy_base_destiny_tribulation.py:89](../../nonebot_plugin_xiuxian_2/compatibility/legacy_base_destiny_tribulation.py#L89) |
| `dungeon_reward_operations` | [compatibility/legacy_dungeon_reward.py:43](../../nonebot_plugin_xiuxian_2/compatibility/legacy_dungeon_reward.py#L43) |
| `guishi_stone_operations` | [compatibility/legacy_guishi_stone.py:52](../../nonebot_plugin_xiuxian_2/compatibility/legacy_guishi_stone.py#L52) |
| `heart_devil_tribulation_operations` | [compatibility/legacy_base_heart_devil_tribulation.py:128](../../nonebot_plugin_xiuxian_2/compatibility/legacy_base_heart_devil_tribulation.py#L128) |
| `lunhui_recall_operations` | [xiuxian/xiuxian_lunhui/transaction_service.py:151](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_lunhui/transaction_service.py#L151) |
| `lunhui_settlement_operations` | [xiuxian/xiuxian_lunhui/transaction_service.py:319](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_lunhui/transaction_service.py#L319) |
| `mentor_application_create_operations` | [xiuxian/xiuxian_buff/transaction_service.py:1487](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L1487) |
| `mentor_application_resolution_operations` | [xiuxian/xiuxian_buff/transaction_service.py:1496](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L1496) |
| `mentor_applications` | [xiuxian/xiuxian_buff/transaction_service.py:1457](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L1457) |
| `mentor_bind_operations` | [xiuxian/xiuxian_buff/transaction_service.py:1276](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L1276) |
| `mentor_breakthrough_reward_operations` | [xiuxian/xiuxian_buff/transaction_service.py:2023](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L2023) |
| `mentor_expel_operations` | [xiuxian/xiuxian_buff/transaction_service.py:1948](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L1948) |
| `mentor_graduation_operations` | [xiuxian/xiuxian_buff/transaction_service.py:2157](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L2157) |
| `mentor_protection_operations` | [xiuxian/xiuxian_buff/transaction_service.py:1709](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L1709) |
| `mentor_transmission_operations` | [xiuxian/xiuxian_buff/transaction_service.py:2248](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L2248) |
| `mixelixir_recipe_save_operations` | [xiuxian/xiuxian_mixelixir/transaction_service.py:47](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_mixelixir/transaction_service.py#L47) |
| `mixelixir_recipe_sets` | [xiuxian/xiuxian_mixelixir/transaction_service.py:84](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_mixelixir/transaction_service.py#L84) |
| `ordinary_tribulation_operations` | [compatibility/legacy_base_ordinary_tribulation.py:95](../../nonebot_plugin_xiuxian_2/compatibility/legacy_base_ordinary_tribulation.py#L95) |
| `partner_bind_operations` | [xiuxian/xiuxian_buff/transaction_service.py:744](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L744) |
| `partner_breakthrough_operations` | [xiuxian/xiuxian_buff/transaction_service.py:1134](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L1134) |
| `partner_protection_operations` | [xiuxian/xiuxian_buff/transaction_service.py:141](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L141) |
| `partner_unbind_operations` | [xiuxian/xiuxian_buff/transaction_service.py:877](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/transaction_service.py#L877) |
| `pill_fusion_operations` | [compatibility/legacy_base_pill_fusion.py:36](../../nonebot_plugin_xiuxian_2/compatibility/legacy_base_pill_fusion.py#L36) |
| `sect_elixir_room_maintenance` | [compatibility/legacy_sect_membership.py:336](../../nonebot_plugin_xiuxian_2/compatibility/legacy_sect_membership.py#L336) |
| `sign_in_effect_operations` | [compatibility/sign_in_effects.py:52](../../nonebot_plugin_xiuxian_2/compatibility/sign_in_effects.py#L52) |
| `training_completion_operations` | [xiuxian/xiuxian_training/transaction_service.py:380](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_training/transaction_service.py#L380) |
| `tribulation_breakthrough_operations` | [compatibility/legacy_base_breakthrough.py:70](../../nonebot_plugin_xiuxian_2/compatibility/legacy_base_breakthrough.py#L70) |
| `tribulation_state_migration_operations` | [compatibility/legacy_base_tribulation_state_migration.py:73](../../nonebot_plugin_xiuxian_2/compatibility/legacy_base_tribulation_state_migration.py#L73) |
| `web_audit` | [infrastructure/observability/audit.py:40](../../nonebot_plugin_xiuxian_2/infrastructure/observability/audit.py#L40) |

本次只采集/生成技术资料，不执行CREATE、ALTER、数据导入或项目切换。
