# compatibility/legacy 层表结构说明

> 数据来源：`/tmp/xiuxian_ddl_slices/05-compat.json`（148 张表名、174 条 DDL），源码包 `nonebot_plugin_xiuxian_2/`。列集合差异由脚本解析 DDL 后逐表比对，再人工核对关键表。

## 1. 设计意图与执行路径

`compatibility/__init__.py` 的模块说明为「Temporary compatibility shims retained until the legacy entry points age out」，即这些是**临时兼容垫片**，预期在旧入口淘汰后删除。`compatibility/release_gate.py` 进一步定义了一个「兼容入口退役门禁」：它不按时钟推断发布周期，而是要求运维人员在一个版本开启门禁、在后续版本依据运行日志、迁移回执和恢复回执人工关闭，用于证明旧入口已无流量。

实际代码路径与上述「临时」定位并不一致，需要特别注意：

1. `legacy_*.py` 并非仅做回退。`features/<功能>/transaction_service.py`、`repository.py` 大量直接 `from ...compatibility.legacy_xxx import ...`，再以 `from ... import *` 原样转出（如 `features/map/transaction_service.py`、`features/arena/transaction_service.py`、`features/sect/transaction_service.py`、`features/work/transaction_service.py`）。也就是说，legacy 模块里的 `*SettlementService` / `*Service` 类就是生产环境的事务实现。
2. 每个服务在自身事务内先执行 `_ensure_schema`：`CREATE TABLE IF NOT EXISTS` 加上 `PRAGMA table_info` 后对缺失列 `ALTER TABLE ADD COLUMN`。由于 `IF NOT EXISTS` 的语义，**哪一方先执行，哪一方的列定义就成为实际 schema**，后执行的一方只能补列，不能修改已有列的类型或默认值。
3. 权威定义位于 `features/<功能>/migrations.py` 或 `infrastructure/database/*.py`，由 `plugin.py` 中的 `Migration(...)` 列表在启动时按顺序执行。迁移先于命令处理运行，因此在正常升级路径下实际 schema 由迁移决定；legacy DDL 在表已存在时不产生效果。
4. 仍会在生产执行 DDL 的情形：
   - 新装或迁移表尚未覆盖的库（例如某些表只在 legacy 中定义，见第 3 节「仅 compatibility 定义」）；
   - 迁移列表未包含该表（例如 `arena_battle_settlement_operations`、`tribulation_breakthrough_operations` 等操作回执表没有任何迁移定义，完全依赖 legacy 服务在首次事务时创建）；
   - 迁移被跳过或失败后命令仍被处理。
5. 跨库写法：多数服务以主库连接执行 `ATTACH DATABASE ... AS player_data`，对 player.db 中的表使用 `player_data.<表名>` 前缀建表或补列；`legacy_guishi_stone.py` 以 `guishi_trade` 别名挂接 trade.db；`legacy_map_transactions.py` 同时挂接 `game_data` 与 `player_data`。
6. `legacy_xianshi_schema.py`、`legacy_work_offer_json.py` 等少数文件只是薄适配器，不包含 DDL，不在本文范围内。

## 2. 总览表

说明：「与权威差异」中「legacy 缺少列」指权威定义存在而 legacy DDL 没有的列；「legacy 多出列」反之。「定义不同」按 `列名 legacy=... / 权威=...` 给出。未列出差异列的表在列名集合上一致，但不代表约束、索引一致（本文未比对索引与 UNIQUE 约束）。

| 表名 | 所在库 | legacy 文件 | 权威定义位置 | 与权威差异 |
|---|---|---|---|---|
| `arena` | xiuxian.db | `compatibility/legacy_arena_transactions.py:193` | features/arena/migrations.py:66<br>features/arena/migrations.py:91 | 定义不同：`score` legacy=TEXT DEFAULT '1000' / 权威=INTEGER DEFAULT 1000; `total_wins` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `total_losses` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `daily_challenges_used` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `daily_extra_challenges` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `daily_challenge_buys` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `win_streak` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `max_win_streak` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `honor_points` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `total_honor_earned` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0 |
| `arena_state_operations` | xiuxian.db | `compatibility/legacy_arena_transactions.py:207` | features/arena/migrations.py:115 | 一致 |
| `arena_purchase_operations` | xiuxian.db | `compatibility/legacy_arena_transactions.py:378` | features/arena/migrations.py:15 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `arena_challenge_purchase_operations` | xiuxian.db | `compatibility/legacy_arena_transactions.py:498` | features/arena/migrations.py:11 | legacy 缺少列：`created_at` |
| `arena_challenge_settlement_operations` | xiuxian.db | `compatibility/legacy_arena_transactions.py:588` | features/arena/migrations.py:32 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `arena_battle_settlement_operations` | xiuxian.db | `compatibility/legacy_arena_transactions.py:1060` | 无 | 仅 compatibility 定义 |
| `arena` | xiuxian.db | `compatibility/legacy_arena_transactions.py:1228` | features/arena/migrations.py:66<br>features/arena/migrations.py:91 | legacy 缺少列：`honor_points`, `total_honor_earned`, `daily_challenges_used`, `daily_extra_challenges`, `daily_challenge_buys`, `last_reset_date`, `last_buy_date`；legacy 多出列：`win_streak` |
| `arena_weekly_rank_reduction_operations` | xiuxian.db | `compatibility/legacy_arena_transactions.py:1243` | features/arena/migrations.py:37 | 一致 |
| `arena_weekly_rank_reduction_targets` | xiuxian.db | `compatibility/legacy_arena_transactions.py:1251` | features/arena/migrations.py:45 | 一致 |
| `arena_season_reward_operations` | xiuxian.db | `compatibility/legacy_arena_transactions.py:1555` | features/arena/migrations.py:56 | 一致 |
| `accessory_package_operations` | xiuxian.db | `compatibility/legacy_back_accessory_package.py:46` | features/accessory_package/repository.py:26<br>features/accessory_package/repository.py:231 | legacy 缺少列：`before_json`, `status`, `error`, `updated_at`；定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `player_accessory` | player.db（ATTACH 别名 player_data） | `compatibility/legacy_back_accessory_package.py:58` | features/accessory_package/repository.py:245<br>features/admin/transaction_service.py:1183 | 一致 |
| `accessory_transaction_operations` | xiuxian.db | `compatibility/legacy_back_accessory_transaction.py:48` | features/back/migrations.py:48 | 一致 |
| `player_accessory` | player.db（ATTACH 别名 player_data） | `compatibility/legacy_back_accessory_transaction.py:58` | features/accessory_package/repository.py:245<br>features/admin/transaction_service.py:1183 | 一致 |
| `alchemy_operations` | xiuxian.db | `compatibility/legacy_back_alchemy.py:37` | features/back/migrations.py:56 | 一致 |
| `blessed_flag_replace_operations` | xiuxian.db | `compatibility/legacy_back_blessed_flag_replace.py:47` | features/back/migrations.py:151 | 一致 |
| `breakthrough_rate_item_operations` | xiuxian.db | `compatibility/legacy_back_breakthrough_rate_item.py:35` | features/back/migrations.py:122 | 一致 |
| `cultivation_item_operations` | xiuxian.db | `compatibility/legacy_back_cultivation_item.py:33` | features/back/migrations.py:74 | 一致 |
| `equipment_operations` | xiuxian.db | `compatibility/legacy_back_equipment.py:39` | features/back/migrations.py:159 | 一致 |
| `lottery_talisman_operations` | xiuxian.db | `compatibility/legacy_back_lottery_talisman.py:41` | features/back/migrations.py:93 | 一致 |
| `package_reward_operations` | xiuxian.db | `compatibility/legacy_back_package_reward.py:46` | features/package_reward/repository.py:20 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `permanent_atk_item_operations` | xiuxian.db | `compatibility/legacy_back_permanent_atk_item.py:35` | features/back/migrations.py:142 | 一致 |
| `recovery_item_operations` | xiuxian.db | `compatibility/legacy_back_recovery_item.py:40` | features/back/migrations.py:131 | 一致 |
| `skill_learning_operations` | xiuxian.db | `compatibility/legacy_back_skill_learning.py:41` | features/back/migrations.py:84 | 一致 |
| `stone_item_reward_operations` | xiuxian.db | `compatibility/legacy_back_stone_reward.py:38` | features/back/migrations.py:102 | 一致 |
| `three_cultivation_pill_operations` | xiuxian.db | `compatibility/legacy_back_three_cultivation_pill.py:39` | features/back/migrations.py:111 | 一致 |
| `unbind_item_operations` | xiuxian.db | `compatibility/legacy_back_unbind.py:33` | features/back/migrations.py:65 | 一致 |
| `bank_upgrade_operations` | xiuxian.db | `compatibility/legacy_bank_upgrade_interest.py:43` | 无 | 仅 compatibility 定义 |
| `bank_upgrade_operations` | xiuxian.db | `compatibility/legacy_bank_upgrade_interest.py:76` | 无 | 仅 compatibility 定义 |
| `bankinfo` | player.db（ATTACH 别名 player_data） | `compatibility/legacy_bank_upgrade_interest.py:105` | 无 | 仅 compatibility 定义 |
| `bank_interest_operations` | xiuxian.db | `compatibility/legacy_bank_upgrade_interest.py:184` | 无 | 仅 compatibility 定义 |
| `bank_interest_operations` | xiuxian.db | `compatibility/legacy_bank_upgrade_interest.py:228` | 无 | 仅 compatibility 定义 |
| `bankinfo` | player.db（ATTACH 别名 player_data） | `compatibility/legacy_bank_upgrade_interest.py:254` | 无 | 仅 compatibility 定义 |
| `direct_breakthrough_operations` | xiuxian.db | `compatibility/legacy_base_breakthrough.py:55` | features/base/migrations.py:44 | legacy 缺少列：`payload` |
| `tribulation_breakthrough_operations` | xiuxian.db | `compatibility/legacy_base_breakthrough.py:71` | 无 | 仅 compatibility 定义 |
| `continuous_breakthrough_operations` | xiuxian.db | `compatibility/legacy_base_breakthrough.py:88` | 无 | 仅 compatibility 定义 |
| `continuous_tribulation_operations` | xiuxian.db | `compatibility/legacy_base_breakthrough.py:105` | 无 | 仅 compatibility 定义 |
| `destiny_tribulation_operations` | xiuxian.db | `compatibility/legacy_base_destiny_tribulation.py:89` | 无 | 仅 compatibility 定义 |
| `heart_devil_tribulation_operations` | xiuxian.db | `compatibility/legacy_base_heart_devil_tribulation.py:128` | 无 | 仅 compatibility 定义 |
| `lottery_pool_state` | xiuxian.db | `compatibility/legacy_base_lottery.py:99` | features/sign_in/lottery_repository.py:21 | 一致 |
| `lottery_settlement_operations` | xiuxian.db | `compatibility/legacy_base_lottery.py:104` | features/sign_in/lottery_repository.py:22 | 一致 |
| `lottery_participants` | xiuxian.db | `compatibility/legacy_base_lottery.py:113` | features/sign_in/lottery_repository.py:23 | 一致 |
| `lottery_winner_history` | xiuxian.db | `compatibility/legacy_base_lottery.py:118` | features/sign_in/lottery_repository.py:24 | 一致 |
| `lottery_legacy_migrations` | xiuxian.db | `compatibility/legacy_base_lottery.py:124` | features/sign_in/lottery_repository.py:25 | 一致 |
| `economy_log` | xiuxian.db | `compatibility/legacy_base_lottery.py:129` | features/dufang/transaction_service.py:279<br>features/dufang/migrations.py:34<br>features/tasks/migrations.py:34<br>features/auction/migrations.py:101<br>features/sign_in/migrations.py:74<br>features/sign_in/lottery_repository.py:26<br>features/admin_asset/migrations.py:17<br>features/admin/transaction_service.py:319<br>features/admin/transaction_service.py:458<br>features/admin/transaction_service.py:599<br>features/admin/transaction_service.py:781<br>features/admin/transaction_service.py:983<br>features/admin/transaction_service.py:1174<br>features/admin/transaction_service.py:2029<br>infrastructure/database/economy.py:34 | 一致 |
| `ordinary_tribulation_operations` | xiuxian.db | `compatibility/legacy_base_ordinary_tribulation.py:95` | 无 | 仅 compatibility 定义 |
| `pill_fusion_operations` | xiuxian.db | `compatibility/legacy_base_pill_fusion.py:37` | 无 | 仅 compatibility 定义 |
| `player_rename_operations` | xiuxian.db | `compatibility/legacy_base_player_rename.py:33` | features/base/migrations.py:11 | legacy 缺少列：`payload` |
| `stone_contest_operations` | xiuxian.db | `compatibility/legacy_base_stone_contest.py:63` | features/base/migrations.py:121 | 一致 |
| `stone_robbery_operations` | xiuxian.db | `compatibility/legacy_base_stone_robbery.py:53` | features/base/migrations.py:158 | 一致 |
| `tribulation_state_migration_operations` | xiuxian.db | `compatibility/legacy_base_tribulation_state_migration.py:73` | 无 | 仅 compatibility 定义 |
| `xiangyuan_groups` | xiuxian.db | `compatibility/legacy_base_xiangyuan.py:50` | features/base/migrations.py:184 | 一致 |
| `xiangyuan_gifts` | xiuxian.db | `compatibility/legacy_base_xiangyuan.py:55` | features/base/migrations.py:189 | 一致 |
| `xiangyuan_gift_items` | xiuxian.db | `compatibility/legacy_base_xiangyuan.py:62` | features/base/migrations.py:196 | 一致 |
| `xiangyuan_receivers` | xiuxian.db | `compatibility/legacy_base_xiangyuan.py:68` | features/base/migrations.py:202 | 一致 |
| `xiangyuan_create_operations` | xiuxian.db | `compatibility/legacy_base_xiangyuan.py:74` | features/base/migrations.py:208 | 一致 |
| `xiangyuan_claim_operations` | xiuxian.db | `compatibility/legacy_base_xiangyuan.py:79` | features/base/migrations.py:213 | 一致 |
| `xiangyuan_limit` | player.db（ATTACH 别名 player_data） | `compatibility/legacy_base_xiangyuan.py:84` | 无 | 仅 compatibility 定义 |
| `demon_attack_settlement_operations` | player.db | `compatibility/legacy_demon_attack_settlement.py:52` | features/world_events/migrations.py:39 | 一致 |
| `statistics` | player.db | `compatibility/legacy_demon_attack_settlement.py:88` | features/auction/migrations.py:81<br>features/auction/migrations.py:119<br>features/mixelixir/transaction_service.py:1137<br>features/mixelixir/migrations.py:94<br>features/rift/migrations.py:23<br>features/trade/migrations.py:98<br>features/training/transaction_service.py:325<br>features/training/migrations.py:54<br>features/past_life/transaction_service.py:320<br>features/impart_pk/statistics_columns.py:4<br>features/impart_pk/statistics_columns.py:5<br>features/impart_pk/transaction_service.py:79<br>features/impart_pk/transaction_service.py:223<br>features/impart_pk/transaction_service.py:357<br>features/boss/transaction_service.py:276<br>features/boss/migrations.py:46<br>features/buff/migrations.py:59<br>features/buff/migrations.py:91<br>features/buff/migrations.py:116<br>features/buff/migrations.py:138<br>features/buff/migrations.py:167<br>features/world_events/migrations.py:43<br>features/world_events/migrations.py:94<br>features/impart/transaction_service.py:548<br>features/impart/migrations.py:67<br>features/impart/migrations.py:83<br>features/impart/migrations.py:454<br>features/game_events/migrations.py:8<br>features/game_events/migrations.py:23<br>features/base/migrations.py:171 | 一致 |
| `demon_attack_settlement_operations` | player.db | `compatibility/legacy_demon_attack_settlement.py:140` | features/world_events/migrations.py:39 | 一致 |
| `demon_claim_operations` | xiuxian.db | `compatibility/legacy_demon_claim.py:33` | features/world_events/migrations.py:54 | 一致 |
| `world_event_state` | player.db | `compatibility/legacy_demon_event_lifecycle.py:51` | features/world_events/migrations.py:11 | legacy 缺少列：`active`, `status`, `event_id`, `event_type`, `name`, `period`, `manual`, `bosses`, `participants`, `claimed`, `started_at`, `ends_at`, `last_result` |
| `demon_event_lifecycle_operations` | player.db | `compatibility/legacy_demon_event_lifecycle.py:58` | features/world_events/migrations.py:71 | 一致 |
| `world_event_state` | player.db | `compatibility/legacy_demon_wave_refresh.py:54` | features/world_events/migrations.py:11 | legacy 缺少列：`active`, `status`, `event_id`, `event_type`, `name`, `period`, `manual`, `bosses`, `participants`, `claimed`, `started_at`, `ends_at`, `last_result` |
| `demon_wave_refresh_operations` | player.db | `compatibility/legacy_demon_wave_refresh.py:61` | features/world_events/migrations.py:79 | 一致 |
| `dongfu_plant_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:38` | features/dongfu/operation_schema.py:28 | 一致 |
| `dongfu_plant_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:69` | features/dongfu/operation_schema.py:28 | 一致 |
| `dongfu_accelerate_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:148` | features/dongfu/operation_schema.py:9 | 一致 |
| `dongfu_accelerate_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:179` | features/dongfu/operation_schema.py:9 | 一致 |
| `dongfu_fertilize_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:256` | features/dongfu/operation_schema.py:19 | 一致 |
| `dongfu_fertilize_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:277` | features/dongfu/operation_schema.py:19 | 一致 |
| `dongfu_expansion_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:333` | features/dongfu/operation_schema.py:15 | 一致 |
| `dongfu_array_upgrade_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:502` | features/dongfu/operation_schema.py:12 | 一致 |
| `dongfu_patrol_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:552` | features/dongfu/operation_schema.py:25 | 一致 |
| `dongfu_patrol_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:574` | features/dongfu/operation_schema.py:25 | 一致 |
| `dongfu_harvest_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:649` | features/dongfu/operation_schema.py:22 | 一致 |
| `dongfu_harvest_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:688` | features/dongfu/operation_schema.py:22 | 一致 |
| `dongfu_visit_reward_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:789` | features/dongfu/operation_schema.py:31 | legacy 缺少列：`gain` |
| `dongfu_infiltrate_success_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:851` | features/dongfu/migrations.py:12 | 一致 |
| `dongfu_infiltrate_failure_operations` | xiuxian.db | `compatibility/legacy_dongfu_transactions.py:945` | features/dongfu/migrations.py:20 | 一致 |
| `dungeon_explore_operations` | xiuxian.db | `compatibility/legacy_dungeon_explore.py:107` | features/dungeon/migrations.py:27<br>features/dungeon/migrations.py:33 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP; `updated_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `dungeon_purchase_operations` | xiuxian.db | `compatibility/legacy_dungeon_purchase.py:109` | features/dungeon/migrations.py:19 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `dungeon_global_state` | player.db | `compatibility/legacy_dungeon_reset.py:160` | features/dungeon/migrations.py:198 | 一致 |
| `player_dungeon_status` | player.db | `compatibility/legacy_dungeon_reset.py:166` | features/dungeon/migrations.py:216 | 一致 |
| `dungeon_reset_operations` | player.db | `compatibility/legacy_dungeon_reset.py:174` | features/dungeon/migrations.py:236 | 一致 |
| `dungeon_reward_operations` | xiuxian.db | `compatibility/legacy_dungeon_reward.py:43` | 无 | 仅 compatibility 定义 |
| `dungeon_session_operations` | player.db | `compatibility/legacy_dungeon_session.py:35` | features/dungeon/migrations.py:23 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `teams` | player.db | `compatibility/legacy_dungeon_team_transactions.py:82` | features/dungeon/migrations.py:58 | 一致 |
| `dungeon_team_operations` | player.db | `compatibility/legacy_dungeon_team_transactions.py:99` | features/dungeon/migrations.py:50<br>features/dungeon/migrations.py:75 | 一致 |
| `dungeon_team_invites` | player.db | `compatibility/legacy_dungeon_team_transactions.py:114` | features/dungeon/migrations.py:51<br>features/dungeon/migrations.py:94 | 一致 |
| `team_cd` | player.db | `compatibility/legacy_dungeon_team_transactions.py:142` | features/dungeon/migrations.py:53<br>features/dungeon/migrations.py:121 | 一致 |
| `dungeon_team_exit_operations` | player.db | `compatibility/legacy_dungeon_team_transactions.py:155` | features/dungeon/migrations.py:131 | 定义不同：`payload` legacy=TEXT NOT NULL / 权威=TEXT NOT NULL DEFAULT ''; `result_json` legacy=TEXT NOT NULL / 权威=TEXT NOT NULL DEFAULT '{}' |
| `guishi_stone_operations` | xiuxian.db | `compatibility/legacy_guishi_stone.py:53` | 无 | 仅 compatibility 定义 |
| `guishi_info` | trade.db（ATTACH 别名 guishi_trade） | `compatibility/legacy_guishi_stone.py:67` | features/trade/migrations.py:20<br>infrastructure/database/game_storage.py:3191 | 一致 |
| `map_seed_purchase_operations` | xiuxian.db | `compatibility/legacy_map_transactions.py:45` | features/map/migrations.py:73 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `map_dongfu_build_operations` | xiuxian.db | `compatibility/legacy_map_transactions.py:130` | features/map/migrations.py:77 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `map_home_return_operations` | xiuxian.db | `compatibility/legacy_map_transactions.py:225` | features/map/migrations.py:19 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `map_movement_operations` | xiuxian.db | `compatibility/legacy_map_transactions.py:452` | features/map/migrations.py:11 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `map_interactive_start_operations` | xiuxian.db | `compatibility/legacy_map_transactions.py:567` | features/map/migrations.py:29 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `map_interactive_actions` | player.db（ATTACH 别名 player_data） | `compatibility/legacy_map_transactions.py:578` | features/map/migrations.py:37 | 一致 |
| `map_interactive_terminal_operations` | player.db（ATTACH 别名 player_data） | `compatibility/legacy_map_transactions.py:586` | features/map/migrations.py:38 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `map_cooldown` | player.db（ATTACH 别名 player_data） | `compatibility/legacy_map_transactions.py:592` | features/map/migrations.py:39<br>features/map/migrations.py:145 | 一致 |
| `map_combat_start_operations` | xiuxian.db | `compatibility/legacy_map_transactions.py:1161` | features/map/migrations.py:119 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `map_combat_settlement` | player.db（ATTACH 别名 player_data） | `compatibility/legacy_map_transactions.py:1172` | features/map/migrations.py:123 | 一致 |
| `map_cooldown` | player.db（ATTACH 别名 player_data） | `compatibility/legacy_map_transactions.py:1176` | features/map/migrations.py:39<br>features/map/migrations.py:145 | legacy 缺少列：`gather_cd_until`；legacy 多出列：`combat_cd_until` |
| `map_combat_settlement_operations` | xiuxian.db | `compatibility/legacy_map_transactions.py:1590` | features/combat_settlement/migrations.py:13 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `map_dao_battle_operations` | xiuxian.db | `compatibility/legacy_map_transactions.py:1700` | features/combat_settlement/migrations.py:21 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `dao_record` | xiuxian.db | `compatibility/legacy_map_transactions.py:1731` | features/combat_settlement/migrations.py:29 | 定义不同：`total` legacy=INTEGER DEFAULT 0 / 权威=INTEGER NOT NULL DEFAULT 0; `win` legacy=INTEGER DEFAULT 0 / 权威=INTEGER NOT NULL DEFAULT 0; `lose` legacy=INTEGER DEFAULT 0 / 权威=INTEGER NOT NULL DEFAULT 0 |
| `map_explore_start_operations` | xiuxian.db | `compatibility/legacy_map_transactions.py:1835` | features/map/migrations.py:51 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `map_explore_settlement_operations` | xiuxian.db | `compatibility/legacy_map_transactions.py:1968` | features/map/migrations.py:65 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `map_mission_claim_operations` | xiuxian.db | `compatibility/legacy_map_transactions.py:2089` | features/map/migrations.py:69 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `map_resource_reward_operations` | xiuxian.db | `compatibility/legacy_map_transactions.py:2235` | features/map/migrations.py:44 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `pet_travel_claim_operations` | xiuxian.db | `compatibility/legacy_pet_transactions.py:59` | features/pet/migrations.py:31 | 一致 |
| `pet_feed_operations` | xiuxian.db | `compatibility/legacy_pet_transactions.py:161` | features/pet/migrations.py:53 | 一致 |
| `pet_skill_replace_operations` | xiuxian.db | `compatibility/legacy_pet_transactions.py:193` | features/pet/migrations.py:23 | legacy 缺少列：`created_at`；定义不同：`payload` legacy=TEXT / 权威=TEXT NOT NULL; `skill_id` legacy=TEXT / 权威=TEXT NOT NULL |
| `pet_travel_start_operations` | xiuxian.db | `compatibility/legacy_pet_transactions.py:231` | features/pet/migrations.py:44 | 一致 |
| `pet_hatch_operations` | xiuxian.db | `compatibility/legacy_pet_transactions.py:365` | features/pet/migrations.py:12 | 一致 |
| `pet_hatch_operations` | xiuxian.db | `compatibility/legacy_pet_transactions.py:401` | features/pet/migrations.py:12 | 一致 |
| `pet_release_operations` | xiuxian.db | `compatibility/legacy_pet_transactions.py:606` | features/pet/migrations.py:55 | 一致 |
| `pet_fusion_breakthrough_operations` | xiuxian.db | `compatibility/legacy_pet_transactions.py:745` | features/pet/migrations.py:47 | 定义不同：`payload` legacy=TEXT NOT NULL / 权威=TEXT; `stars` legacy=INTEGER NOT NULL / 权威=INTEGER; `exp` legacy=INTEGER NOT NULL / 权威=INTEGER |
| `pet_skill_reroll_operations` | xiuxian.db | `compatibility/legacy_pet_transactions.py:843` | features/pet/migrations.py:58 | 定义不同：`payload` legacy=TEXT NOT NULL / 权威=TEXT; `skill_id` legacy=TEXT NOT NULL / 权威=TEXT |
| `pet_active_switch_operations` | xiuxian.db | `compatibility/legacy_pet_transactions.py:930` | features/pet/migrations.py:41 | 一致 |
| `sect_close_mountain_operations` | xiuxian.db | `compatibility/legacy_sect_close_mountain.py:32` | features/sect/migrations.py:162 | 一致 |
| `sect_daily_reset_operations` | xiuxian.db | `compatibility/legacy_sect_daily_maintenance.py:45` | features/sect/migrations.py:169 | 一致 |
| `sect_disband_operations` | xiuxian.db | `compatibility/legacy_sect_disband.py:48` | features/sect/migrations.py:83 | 一致 |
| `sect_inactive_disband_operations` | xiuxian.db | `compatibility/legacy_sect_disband.py:62` | features/sect/migrations.py:172 | 一致 |
| `sect_elixir_claim_operations` | xiuxian.db | `compatibility/legacy_sect_elixir_claim.py:41` | features/sect/migrations.py:43 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `sect_fairyland_claim_operations` | player.db | `compatibility/legacy_sect_fairyland_claim.py:44` | features/sect_fairyland/migrations.py:13 | 一致 |
| `tianti_info` | player.db | `compatibility/legacy_sect_fairyland_claim.py:49` | features/tianti/transaction_service.py:167<br>features/tianti/transaction_service.py:275<br>features/tianti/transaction_service.py:437<br>features/tianti/transaction_service.py:589<br>features/tianti/transaction_service.py:758<br>features/tianti/transaction_service.py:964<br>features/tianti_training/migrations.py:5 | 一致 |
| `sect_fairyland_claim` | player.db | `compatibility/legacy_sect_fairyland_claim.py:57` | 无 | 仅 compatibility 定义 |
| `sect_open_join_operations` | xiuxian.db | `compatibility/legacy_sect_join_state.py:32` | features/sect/migrations.py:180 | 一致 |
| `sect_close_join_operations` | xiuxian.db | `compatibility/legacy_sect_join_state.py:147` | features/sect/migrations.py:183 | 一致 |
| `sect_mainbuff_learn_operations` | xiuxian.db | `compatibility/legacy_sect_main_buff_learn.py:36` | features/sect/migrations.py:35 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `sect_member_join_operations` | xiuxian.db | `compatibility/legacy_sect_member_join.py:40` | features/sect/migrations.py:14 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `sect_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:237` | features/sect/migrations.py:192 | 一致 |
| `sect_fairyland_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:252` | features/sect/migrations.py:92 | 一致 |
| `sect_elixir_room_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:269` | features/sect/migrations.py:176 | 一致 |
| `sect_buff_search_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:286` | features/sect/migrations.py:157 | 一致 |
| `sect_practice_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:304` | features/sect/migrations.py:196 | 一致 |
| `sect_scheduled_material_grants` | xiuxian.db | `compatibility/legacy_sect_membership.py:322` | features/sect/migrations.py:101 | 一致 |
| `sect_elixir_room_maintenance` | xiuxian.db | `compatibility/legacy_sect_membership.py:337` | 无 | 仅 compatibility 定义 |
| `sect_donation_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:354` | features/sect/migrations.py:26 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `sect_task_settlement_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:369` | features/sect/migrations.py:134 | 一致 |
| `sect_task_claim_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:394` | features/sect/migrations.py:125 | 一致 |
| `sect_creation_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:407` | features/sect/migrations.py:165 | 一致 |
| `sect_name_refresh_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:419` | features/sect/migrations.py:186 | 一致 |
| `sect_rename_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:432` | features/sect/migrations.py:10 | legacy 缺少列：`payload`；legacy 多出列：`actor_id`, `sect_id`, `stone_cost`, `rename_card_id`；定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `sect_member_removal_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:449` | features/sect/migrations.py:18 | 定义不同：`sect_id` legacy=INTEGER NOT NULL / 权威=INTEGER; `created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `sect_position_change_operations` | xiuxian.db | `compatibility/legacy_sect_membership.py:469` | features/sect/migrations.py:22 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `sect_owner_inherit_operations` | xiuxian.db | `compatibility/legacy_sect_owner_inherit.py:33` | features/sect/migrations.py:189 | 一致 |
| `sect_secbuff_learn_operations` | xiuxian.db | `compatibility/legacy_sect_secondary_buff_learn.py:36` | features/sect/migrations.py:39 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `sect_shop_weekly_purchases` | xiuxian.db | `compatibility/legacy_sect_shop_purchase.py:66` | features/sect/migrations.py:30 | 一致 |
| `sect_shop_purchase_operations` | xiuxian.db | `compatibility/legacy_sect_shop_purchase.py:71` | features/sect/migrations.py:31 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `sect_weekly_reward_operations` | xiuxian.db | `compatibility/legacy_sect_weekly_reward_claim.py:43` | features/sect/migrations.py:68 | 定义不同：`created_at` legacy=TEXT NOT NULL / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `boss_limit` | player.db（ATTACH 别名 player_data） | `compatibility/legacy_sect_weekly_reward_claim.py:48` | 无 | 仅 compatibility 定义 |
| `sign_in_operations` | xiuxian.db | `compatibility/legacy_sign_in.py:41` | features/sign_in/repository.py:16 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT DEFAULT CURRENT_TIMESTAMP |
| `world_event_state` | player.db | `compatibility/legacy_spirit_vein_lifecycle.py:51` | features/world_events/migrations.py:11 | legacy 缺少列：`active`, `status`, `event_id`, `event_type`, `name`, `period`, `manual`, `bosses`, `participants`, `claimed`, `started_at`, `ends_at`, `last_result` |
| `spirit_vein_lifecycle_operations` | player.db | `compatibility/legacy_spirit_vein_lifecycle.py:58` | features/world_events/migrations.py:87 | 一致 |
| `stone_gift_operations` | xiuxian.db | `compatibility/legacy_stone_gift.py:44` | features/stone_gift/schema.py:33 | 定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT DEFAULT CURRENT_TIMESTAMP |
| `xiuxian_tasks` | xiuxian.db | `compatibility/legacy_task_transactions.py:393` | features/tasks/migrations.py:10<br>features/boss/transaction_service.py:287<br>features/boss/migrations.py:51<br>features/buff/transaction_service.py:2853 | 一致 |
| `task_progress_event_operations` | xiuxian.db | `compatibility/legacy_task_transactions.py:405` | features/tasks/migrations.py:21 | 一致 |
| `work_offer_snapshots` | xiuxian.db | `compatibility/legacy_work_abort_cleanup.py:61` | features/work/migrations.py:36 | 一致 |
| `work_active_snapshots` | xiuxian.db | `compatibility/legacy_work_abort_cleanup.py:65` | features/work/transaction_service.py:117<br>features/work/migrations.py:53 | 一致 |
| `work_abort_cleanup_operations` | xiuxian.db | `compatibility/legacy_work_abort_cleanup.py:69` | features/work/migrations.py:57 | 一致 |
| `work_daily_refresh_reset_operations` | xiuxian.db | `compatibility/legacy_work_daily_refresh_reset.py:45` | features/work/migrations.py:11 | 一致 |
| `work_daily_refresh_reset_targets` | xiuxian.db | `compatibility/legacy_work_daily_refresh_reset.py:51` | features/work/migrations.py:17 | 一致 |
| `work_item_use_operations` | xiuxian.db | `compatibility/legacy_work_item_use.py:64` | features/work/migrations.py:26 | 一致 |
| `work_offer_snapshots` | xiuxian.db | `compatibility/legacy_work_item_use.py:121` | features/work/migrations.py:36 | 一致 |
| `work_refresh_operations` | xiuxian.db | `compatibility/legacy_work_refresh.py:45` | features/work/migrations.py:44 | 一致 |
| `work_offer_snapshots` | xiuxian.db | `compatibility/legacy_work_refresh.py:83` | features/work/migrations.py:36 | 一致 |
| `work_refresh_operations` | xiuxian.db | `compatibility/legacy_work_refresh.py:87` | features/work/migrations.py:44 | 一致 |
| `work_settlement_operations` | xiuxian.db | `compatibility/legacy_work_settlement.py:42` | features/work/migrations.py:77 | 一致 |
| `sign_in_effect_operations` | xiuxian.db | `compatibility/sign_in_effects.py:52` | 无 | 仅 compatibility 定义 |

## 3. 逐表说明（按 legacy 文件分组）

字段说明约定：有权威定义的表只列出差异列，其余字段含义见权威定义处的文档；「仅 compatibility 定义」的表给出完整字段说明。`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP` 与 `created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP` 的差异在 SQLite 中不影响取值（均为 UTC 文本时间戳），但约束强度不同（后者禁止 NULL）。
### compatibility/legacy_arena_transactions.py

#### `arena`（compatibility/legacy_arena_transactions.py:193）

- 所在库：xiuxian.db
- 用途：竞技场玩家状态（积分、段位、胜场、每日挑战次数、荣誉点）
- 同文件内另有定义：行 1228
- 权威定义：`features/arena/migrations.py:91`（另有 `features/arena/migrations.py:66`）
- 差异：定义不同：`score` legacy=TEXT DEFAULT '1000' / 权威=INTEGER DEFAULT 1000; `total_wins` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `total_losses` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `daily_challenges_used` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `daily_extra_challenges` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `daily_challenge_buys` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `win_streak` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `max_win_streak` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `honor_points` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0; `total_honor_earned` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0
- 差异列说明：定义不同的列：`score` legacy=TEXT DEFAULT '1000' / 权威=INTEGER DEFAULT 1000；`total_wins` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0；`total_losses` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0；`daily_challenges_used` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0；`daily_extra_challenges` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0；`daily_challenge_buys` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0；`win_streak` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0；`max_win_streak` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0；`honor_points` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0；`total_honor_earned` legacy=TEXT DEFAULT '0' / 权威=INTEGER DEFAULT 0

#### `arena_state_operations`（compatibility/legacy_arena_transactions.py:207）

- 所在库：xiuxian.db
- 用途：竞技场状态操作的幂等回执
- 权威定义：`features/arena/migrations.py:115`
- 差异：一致
- 其余字段含义见权威定义。

#### `arena_purchase_operations`（compatibility/legacy_arena_transactions.py:378）

- 所在库：xiuxian.db
- 用途：竞技场荣誉商店购买的幂等回执
- 权威定义：`features/arena/migrations.py:15`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `arena_challenge_purchase_operations`（compatibility/legacy_arena_transactions.py:498）

- 所在库：xiuxian.db
- 用途：竞技场额外挑战次数购买的幂等回执
- 权威定义：`features/arena/migrations.py:11`
- 差异：legacy 缺少列：`created_at`

#### `arena_challenge_settlement_operations`（compatibility/legacy_arena_transactions.py:588）

- 所在库：xiuxian.db
- 用途：竞技场挑战结算的幂等回执
- 权威定义：`features/arena/migrations.py:32`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `arena_battle_settlement_operations`（compatibility/legacy_arena_transactions.py:1060）

- 所在库：xiuxian.db
- 用途：竞技场战斗结算的幂等回执
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `payload` TEXT NOT NULL; `challenger_score` INTEGER NOT NULL; `challenger_rank` TEXT NOT NULL; `opponent_score` INTEGER; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

#### `arena`（compatibility/legacy_arena_transactions.py:1228）

- 所在库：xiuxian.db
- 用途：竞技场玩家状态（积分、段位、胜场、每日挑战次数、荣誉点）
- 同文件内另有定义：行 193
- 权威定义：`features/arena/migrations.py:66`（另有 `features/arena/migrations.py:91`）
- 差异：legacy 缺少列：`honor_points`, `total_honor_earned`, `daily_challenges_used`, `daily_extra_challenges`, `daily_challenge_buys`, `last_reset_date`, `last_buy_date`；legacy 多出列：`win_streak`
- 差异列说明：legacy 多出列：`win_streak` INTEGER DEFAULT 0

#### `arena_weekly_rank_reduction_operations`（compatibility/legacy_arena_transactions.py:1243）

- 所在库：xiuxian.db
- 用途：竞技场周段位衰减批处理状态
- 权威定义：`features/arena/migrations.py:37`
- 差异：一致
- 其余字段含义见权威定义。

#### `arena_weekly_rank_reduction_targets`（compatibility/legacy_arena_transactions.py:1251）

- 所在库：xiuxian.db
- 用途：竞技场周段位衰减目标明细
- 权威定义：`features/arena/migrations.py:45`
- 差异：一致
- 其余字段含义见权威定义。

#### `arena_season_reward_operations`（compatibility/legacy_arena_transactions.py:1555）

- 所在库：xiuxian.db
- 用途：竞技场赛季奖励发放的幂等回执
- 权威定义：`features/arena/migrations.py:56`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_accessory_package.py

#### `accessory_package_operations`（compatibility/legacy_back_accessory_package.py:46）

- 所在库：xiuxian.db
- 用途：饰品礼包兑换的幂等回执
- 权威定义：`features/accessory_package/repository.py:26`（另有 `features/accessory_package/repository.py:231`）
- 差异：legacy 缺少列：`before_json`, `status`, `error`, `updated_at`；定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `player_accessory`（compatibility/legacy_back_accessory_package.py:58）

- 所在库：player.db（ATTACH 别名 player_data）
- 用途：玩家饰品（已装备、背包）
- 权威定义：`features/accessory_package/repository.py:245`（另有 `features/admin/transaction_service.py:1183`）
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_accessory_transaction.py

#### `accessory_transaction_operations`（compatibility/legacy_back_accessory_transaction.py:48）

- 所在库：xiuxian.db
- 用途：饰品穿脱事务的幂等回执
- 权威定义：`features/back/migrations.py:48`
- 差异：一致
- 其余字段含义见权威定义。

#### `player_accessory`（compatibility/legacy_back_accessory_transaction.py:58）

- 所在库：player.db（ATTACH 别名 player_data）
- 用途：玩家饰品（已装备、背包）
- 权威定义：`features/accessory_package/repository.py:245`（另有 `features/admin/transaction_service.py:1183`）
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_alchemy.py

#### `alchemy_operations`（compatibility/legacy_back_alchemy.py:37）

- 所在库：xiuxian.db
- 用途：炼丹物品使用的幂等回执
- 权威定义：`features/back/migrations.py:56`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_blessed_flag_replace.py

#### `blessed_flag_replace_operations`（compatibility/legacy_back_blessed_flag_replace.py:47）

- 所在库：xiuxian.db
- 用途：祝福词条替换的幂等回执
- 权威定义：`features/back/migrations.py:151`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_breakthrough_rate_item.py

#### `breakthrough_rate_item_operations`（compatibility/legacy_back_breakthrough_rate_item.py:35）

- 所在库：xiuxian.db
- 用途：突破概率道具使用的幂等回执
- 权威定义：`features/back/migrations.py:122`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_cultivation_item.py

#### `cultivation_item_operations`（compatibility/legacy_back_cultivation_item.py:33）

- 所在库：xiuxian.db
- 用途：修炼道具使用的幂等回执
- 权威定义：`features/back/migrations.py:74`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_equipment.py

#### `equipment_operations`（compatibility/legacy_back_equipment.py:39）

- 所在库：xiuxian.db
- 用途：装备穿脱的幂等回执
- 权威定义：`features/back/migrations.py:159`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_lottery_talisman.py

#### `lottery_talisman_operations`（compatibility/legacy_back_lottery_talisman.py:41）

- 所在库：xiuxian.db
- 用途：抽奖符使用的幂等回执
- 权威定义：`features/back/migrations.py:93`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_package_reward.py

#### `package_reward_operations`（compatibility/legacy_back_package_reward.py:46）

- 所在库：xiuxian.db
- 用途：礼包奖励发放的幂等回执
- 权威定义：`features/package_reward/repository.py:20`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_back_permanent_atk_item.py

#### `permanent_atk_item_operations`（compatibility/legacy_back_permanent_atk_item.py:35）

- 所在库：xiuxian.db
- 用途：永久攻击道具使用的幂等回执
- 权威定义：`features/back/migrations.py:142`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_recovery_item.py

#### `recovery_item_operations`（compatibility/legacy_back_recovery_item.py:40）

- 所在库：xiuxian.db
- 用途：恢复类道具使用的幂等回执
- 权威定义：`features/back/migrations.py:131`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_skill_learning.py

#### `skill_learning_operations`（compatibility/legacy_back_skill_learning.py:41）

- 所在库：xiuxian.db
- 用途：技能书学习的幂等回执
- 权威定义：`features/back/migrations.py:84`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_stone_reward.py

#### `stone_item_reward_operations`（compatibility/legacy_back_stone_reward.py:38）

- 所在库：xiuxian.db
- 用途：灵石道具奖励发放的幂等回执
- 权威定义：`features/back/migrations.py:102`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_three_cultivation_pill.py

#### `three_cultivation_pill_operations`（compatibility/legacy_back_three_cultivation_pill.py:39）

- 所在库：xiuxian.db
- 用途：三修丹使用的幂等回执
- 权威定义：`features/back/migrations.py:111`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_back_unbind.py

#### `unbind_item_operations`（compatibility/legacy_back_unbind.py:33）

- 所在库：xiuxian.db
- 用途：解绑符使用的幂等回执
- 权威定义：`features/back/migrations.py:65`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_bank_upgrade_interest.py

#### `bank_upgrade_operations`（compatibility/legacy_bank_upgrade_interest.py:43）

- 所在库：xiuxian.db
- 用途：钱庄升级的幂等回执
- 同文件内另有定义：行 76
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `payload` TEXT NOT NULL; `cost` INTEGER NOT NULL; `wallet_stone` INTEGER NOT NULL; `bank_level` TEXT NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

#### `bank_upgrade_operations`（compatibility/legacy_bank_upgrade_interest.py:76）

- 所在库：xiuxian.db
- 用途：钱庄升级的幂等回执
- 同文件内另有定义：行 43
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `payload` TEXT NOT NULL; `cost` INTEGER NOT NULL; `wallet_stone` INTEGER NOT NULL; `bank_level` TEXT NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

#### `bankinfo`（compatibility/legacy_bank_upgrade_interest.py:105）

- 所在库：player.db（ATTACH 别名 player_data）
- 用途：钱庄存款（存款额、存储时间、钱庄等级）
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`user_id` TEXT PRIMARY KEY; `savestone` INTEGER; `savetime` TEXT; `banklevel` TEXT

#### `bank_interest_operations`（compatibility/legacy_bank_upgrade_interest.py:184）

- 所在库：xiuxian.db
- 用途：钱庄利息结算的幂等回执
- 同文件内另有定义：行 228
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `payload` TEXT NOT NULL; `interest` INTEGER NOT NULL; `wallet_stone` INTEGER NOT NULL; `saved_at` TEXT NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

#### `bank_interest_operations`（compatibility/legacy_bank_upgrade_interest.py:228）

- 所在库：xiuxian.db
- 用途：钱庄利息结算的幂等回执
- 同文件内另有定义：行 184
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `payload` TEXT NOT NULL; `interest` INTEGER NOT NULL; `wallet_stone` INTEGER NOT NULL; `saved_at` TEXT NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

#### `bankinfo`（compatibility/legacy_bank_upgrade_interest.py:254）

- 所在库：player.db（ATTACH 别名 player_data）
- 用途：钱庄存款（存款额、存储时间、钱庄等级）
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`user_id` TEXT PRIMARY KEY; `savestone` INTEGER; `savetime` TEXT; `banklevel` TEXT

### compatibility/legacy_base_breakthrough.py

#### `direct_breakthrough_operations`（compatibility/legacy_base_breakthrough.py:55）

- 所在库：xiuxian.db
- 用途：直接突破的幂等回执
- 权威定义：`features/base/migrations.py:44`
- 差异：legacy 缺少列：`payload`

#### `tribulation_breakthrough_operations`（compatibility/legacy_base_breakthrough.py:71）

- 所在库：xiuxian.db
- 用途：渡劫突破的幂等回执
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `user_id` TEXT NOT NULL; `outcome` TEXT NOT NULL; `from_level` TEXT NOT NULL; `to_level` TEXT NOT NULL; `item_id` INTEGER NOT NULL; `item_count` INTEGER NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

#### `continuous_breakthrough_operations`（compatibility/legacy_base_breakthrough.py:88）

- 所在库：xiuxian.db
- 用途：连续突破的幂等回执
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `user_id` TEXT NOT NULL; `from_level` TEXT NOT NULL; `to_level` TEXT NOT NULL; `attempts` INTEGER NOT NULL; `fail_count` INTEGER NOT NULL; `exp_loss` INTEGER NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

#### `continuous_tribulation_operations`（compatibility/legacy_base_breakthrough.py:105）

- 所在库：xiuxian.db
- 用途：连续渡劫突破的幂等回执
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `user_id` TEXT NOT NULL; `from_level` TEXT NOT NULL; `to_level` TEXT NOT NULL; `attempts` INTEGER NOT NULL; `fail_count` INTEGER NOT NULL; `item_id` INTEGER NOT NULL; `item_count` INTEGER NOT NULL; `exp_gain` INTEGER NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_base_destiny_tribulation.py

#### `destiny_tribulation_operations`（compatibility/legacy_base_destiny_tribulation.py:89）

- 所在库：xiuxian.db
- 用途：天命渡劫的幂等回执
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `payload` TEXT NOT NULL; `target_level` TEXT NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_base_heart_devil_tribulation.py

#### `heart_devil_tribulation_operations`（compatibility/legacy_base_heart_devil_tribulation.py:128）

- 所在库：xiuxian.db
- 用途：心魔劫渡劫的幂等回执
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `payload` TEXT NOT NULL; `successful` INTEGER NOT NULL; `rate` INTEGER NOT NULL; `heart_devil_count` INTEGER NOT NULL; `item_used` INTEGER NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_base_lottery.py

#### `lottery_pool_state`（compatibility/legacy_base_lottery.py:99）

- 所在库：xiuxian.db
- 用途：抽奖奖池状态（奖池金额）
- 权威定义：`features/sign_in/lottery_repository.py:21`
- 差异：一致
- 其余字段含义见权威定义。

#### `lottery_settlement_operations`（compatibility/legacy_base_lottery.py:104）

- 所在库：xiuxian.db
- 用途：抽奖结算的幂等回执
- 权威定义：`features/sign_in/lottery_repository.py:22`
- 差异：一致
- 其余字段含义见权威定义。

#### `lottery_participants`（compatibility/legacy_base_lottery.py:113）

- 所在库：xiuxian.db
- 用途：抽奖参与者记录
- 权威定义：`features/sign_in/lottery_repository.py:23`
- 差异：一致
- 其余字段含义见权威定义。

#### `lottery_winner_history`（compatibility/legacy_base_lottery.py:118）

- 所在库：xiuxian.db
- 用途：抽奖中奖历史
- 权威定义：`features/sign_in/lottery_repository.py:24`
- 差异：一致
- 其余字段含义见权威定义。

#### `lottery_legacy_migrations`（compatibility/legacy_base_lottery.py:124）

- 所在库：xiuxian.db
- 用途：抽奖旧数据迁移标记
- 权威定义：`features/sign_in/lottery_repository.py:25`
- 差异：一致
- 其余字段含义见权威定义。

#### `economy_log`（compatibility/legacy_base_lottery.py:129）

- 所在库：xiuxian.db
- 用途：经济流水日志（灵石、经验、宗门资源变动）
- 权威定义：`features/dufang/transaction_service.py:279`（另有 `features/dufang/migrations.py:34`、`features/tasks/migrations.py:34`、`features/auction/migrations.py:101`、`features/sign_in/migrations.py:74`、`features/sign_in/lottery_repository.py:26`、`features/admin_asset/migrations.py:17`、`features/admin/transaction_service.py:319`、`features/admin/transaction_service.py:458`、`features/admin/transaction_service.py:599`、`features/admin/transaction_service.py:781`、`features/admin/transaction_service.py:983`、`features/admin/transaction_service.py:1174`、`features/admin/transaction_service.py:2029`、`infrastructure/database/economy.py:34`）
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_base_ordinary_tribulation.py

#### `ordinary_tribulation_operations`（compatibility/legacy_base_ordinary_tribulation.py:95）

- 所在库：xiuxian.db
- 用途：普通渡劫的幂等回执
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `payload` TEXT NOT NULL; `successful` INTEGER NOT NULL; `rate` INTEGER NOT NULL; `item_used` INTEGER NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_base_pill_fusion.py

#### `pill_fusion_operations`（compatibility/legacy_base_pill_fusion.py:37）

- 所在库：xiuxian.db
- 用途：丹药合成的幂等回执
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `user_id` TEXT NOT NULL; `source_item_id` INTEGER NOT NULL; `source_quantity` INTEGER NOT NULL; `target_item_id` INTEGER NOT NULL; `target_quantity` INTEGER NOT NULL; `successful` INTEGER NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_base_player_rename.py

#### `player_rename_operations`（compatibility/legacy_base_player_rename.py:33）

- 所在库：xiuxian.db
- 用途：玩家改名的幂等回执
- 权威定义：`features/base/migrations.py:11`
- 差异：legacy 缺少列：`payload`

### compatibility/legacy_base_stone_contest.py

#### `stone_contest_operations`（compatibility/legacy_base_stone_contest.py:63）

- 所在库：xiuxian.db
- 用途：斗石转账的幂等回执
- 权威定义：`features/base/migrations.py:121`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_base_stone_robbery.py

#### `stone_robbery_operations`（compatibility/legacy_base_stone_robbery.py:53）

- 所在库：xiuxian.db
- 用途：劫石的幂等回执
- 权威定义：`features/base/migrations.py:158`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_base_tribulation_state_migration.py

#### `tribulation_state_migration_operations`（compatibility/legacy_base_tribulation_state_migration.py:73）

- 所在库：xiuxian.db
- 用途：渡劫状态迁移的幂等回执
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `user_id` TEXT NOT NULL UNIQUE; `payload` TEXT NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_base_xiangyuan.py

#### `xiangyuan_groups`（compatibility/legacy_base_xiangyuan.py:50）

- 所在库：xiuxian.db
- 用途：仙缘红包群组计数器
- 权威定义：`features/base/migrations.py:184`
- 差异：一致
- 其余字段含义见权威定义。

#### `xiangyuan_gifts`（compatibility/legacy_base_xiangyuan.py:55）

- 所在库：xiuxian.db
- 用途：仙缘红包主记录
- 权威定义：`features/base/migrations.py:189`
- 差异：一致
- 其余字段含义见权威定义。

#### `xiangyuan_gift_items`（compatibility/legacy_base_xiangyuan.py:62）

- 所在库：xiuxian.db
- 用途：仙缘红包物品明细
- 权威定义：`features/base/migrations.py:196`
- 差异：一致
- 其余字段含义见权威定义。

#### `xiangyuan_receivers`（compatibility/legacy_base_xiangyuan.py:68）

- 所在库：xiuxian.db
- 用途：仙缘红包领取记录
- 权威定义：`features/base/migrations.py:202`
- 差异：一致
- 其余字段含义见权威定义。

#### `xiangyuan_create_operations`（compatibility/legacy_base_xiangyuan.py:74）

- 所在库：xiuxian.db
- 用途：仙缘红包创建的幂等回执
- 权威定义：`features/base/migrations.py:208`
- 差异：一致
- 其余字段含义见权威定义。

#### `xiangyuan_claim_operations`（compatibility/legacy_base_xiangyuan.py:79）

- 所在库：xiuxian.db
- 用途：仙缘红包领取的幂等回执
- 权威定义：`features/base/migrations.py:213`
- 差异：一致
- 其余字段含义见权威定义。

#### `xiangyuan_limit`（compatibility/legacy_base_xiangyuan.py:84）

- 所在库：player.db（ATTACH 别名 player_data）
- 用途：仙缘红包每日发送/领取次数限制
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`user_id` TEXT PRIMARY KEY; `send_count` INTEGER DEFAULT 0; `receive_count` INTEGER DEFAULT 0; `last_reset_date` TEXT DEFAULT ''

### compatibility/legacy_demon_attack_settlement.py

#### `demon_attack_settlement_operations`（compatibility/legacy_demon_attack_settlement.py:52）

- 所在库：player.db
- 用途：魔物攻击结算的幂等回执
- 同文件内另有定义：行 140
- 权威定义：`features/world_events/migrations.py:39`
- 差异：一致
- 其余字段含义见权威定义。

#### `statistics`（compatibility/legacy_demon_attack_settlement.py:88）

- 所在库：player.db
- 用途：玩家统计信息基础表（各功能按需追加列）
- 权威定义：`features/auction/migrations.py:81`（另有 `features/auction/migrations.py:119`、`features/mixelixir/transaction_service.py:1137`、`features/mixelixir/migrations.py:94`、`features/rift/migrations.py:23`、`features/trade/migrations.py:98`、`features/training/transaction_service.py:325`、`features/training/migrations.py:54`、`features/past_life/transaction_service.py:320`、`features/impart_pk/statistics_columns.py:4`、`features/impart_pk/statistics_columns.py:5`、`features/impart_pk/transaction_service.py:79`、`features/impart_pk/transaction_service.py:223`、`features/impart_pk/transaction_service.py:357`、`features/boss/transaction_service.py:276`、`features/boss/migrations.py:46`、`features/buff/migrations.py:59`、`features/buff/migrations.py:91`、`features/buff/migrations.py:116`、`features/buff/migrations.py:138`、`features/buff/migrations.py:167`、`features/world_events/migrations.py:43`、`features/world_events/migrations.py:94`、`features/impart/transaction_service.py:548`、`features/impart/migrations.py:67`、`features/impart/migrations.py:83`、`features/impart/migrations.py:454`、`features/game_events/migrations.py:8`、`features/game_events/migrations.py:23`、`features/base/migrations.py:171`）
- 差异：一致
- 其余字段含义见权威定义。

#### `demon_attack_settlement_operations`（compatibility/legacy_demon_attack_settlement.py:140）

- 所在库：player.db
- 用途：魔物攻击结算的幂等回执
- 同文件内另有定义：行 52
- 权威定义：`features/world_events/migrations.py:39`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_demon_claim.py

#### `demon_claim_operations`（compatibility/legacy_demon_claim.py:33）

- 所在库：xiuxian.db
- 用途：魔物事件奖励领取的幂等回执
- 权威定义：`features/world_events/migrations.py:54`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_demon_event_lifecycle.py

#### `world_event_state`（compatibility/legacy_demon_event_lifecycle.py:51）

- 所在库：player.db
- 用途：世界事件（魔物潮、灵脉）玩家状态
- compatibility 内其他定义：`compatibility/legacy_demon_wave_refresh.py:54`, `compatibility/legacy_spirit_vein_lifecycle.py:51`
- 权威定义：`features/world_events/migrations.py:11`
- 差异：legacy 缺少列：`active`, `status`, `event_id`, `event_type`, `name`, `period`, `manual`, `bosses`, `participants`, `claimed`, `started_at`, `ends_at`, `last_result`

#### `demon_event_lifecycle_operations`（compatibility/legacy_demon_event_lifecycle.py:58）

- 所在库：player.db
- 用途：魔物事件生命周期操作的幂等回执
- 权威定义：`features/world_events/migrations.py:71`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_demon_wave_refresh.py

#### `world_event_state`（compatibility/legacy_demon_wave_refresh.py:54）

- 所在库：player.db
- 用途：世界事件（魔物潮、灵脉）玩家状态
- compatibility 内其他定义：`compatibility/legacy_spirit_vein_lifecycle.py:51`, `compatibility/legacy_demon_event_lifecycle.py:51`
- 权威定义：`features/world_events/migrations.py:11`
- 差异：legacy 缺少列：`active`, `status`, `event_id`, `event_type`, `name`, `period`, `manual`, `bosses`, `participants`, `claimed`, `started_at`, `ends_at`, `last_result`

#### `demon_wave_refresh_operations`（compatibility/legacy_demon_wave_refresh.py:61）

- 所在库：player.db
- 用途：魔物波次刷新的幂等回执
- 权威定义：`features/world_events/migrations.py:79`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_dongfu_transactions.py

#### `dongfu_plant_operations`（compatibility/legacy_dongfu_transactions.py:38）

- 所在库：xiuxian.db
- 用途：洞府种植操作的幂等回执
- 同文件内另有定义：行 69
- 权威定义：`features/dongfu/operation_schema.py:28`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_plant_operations`（compatibility/legacy_dongfu_transactions.py:69）

- 所在库：xiuxian.db
- 用途：洞府种植操作的幂等回执
- 同文件内另有定义：行 38
- 权威定义：`features/dongfu/operation_schema.py:28`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_accelerate_operations`（compatibility/legacy_dongfu_transactions.py:148）

- 所在库：xiuxian.db
- 用途：洞府加速操作的幂等回执
- 同文件内另有定义：行 179
- 权威定义：`features/dongfu/operation_schema.py:9`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_accelerate_operations`（compatibility/legacy_dongfu_transactions.py:179）

- 所在库：xiuxian.db
- 用途：洞府加速操作的幂等回执
- 同文件内另有定义：行 148
- 权威定义：`features/dongfu/operation_schema.py:9`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_fertilize_operations`（compatibility/legacy_dongfu_transactions.py:256）

- 所在库：xiuxian.db
- 用途：洞府施肥操作的幂等回执
- 同文件内另有定义：行 277
- 权威定义：`features/dongfu/operation_schema.py:19`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_fertilize_operations`（compatibility/legacy_dongfu_transactions.py:277）

- 所在库：xiuxian.db
- 用途：洞府施肥操作的幂等回执
- 同文件内另有定义：行 256
- 权威定义：`features/dongfu/operation_schema.py:19`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_expansion_operations`（compatibility/legacy_dongfu_transactions.py:333）

- 所在库：xiuxian.db
- 用途：洞府扩建的幂等回执
- 权威定义：`features/dongfu/operation_schema.py:15`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_array_upgrade_operations`（compatibility/legacy_dongfu_transactions.py:502）

- 所在库：xiuxian.db
- 用途：洞府阵法升级的幂等回执
- 权威定义：`features/dongfu/operation_schema.py:12`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_patrol_operations`（compatibility/legacy_dongfu_transactions.py:552）

- 所在库：xiuxian.db
- 用途：洞府巡逻的幂等回执
- 同文件内另有定义：行 574
- 权威定义：`features/dongfu/operation_schema.py:25`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_patrol_operations`（compatibility/legacy_dongfu_transactions.py:574）

- 所在库：xiuxian.db
- 用途：洞府巡逻的幂等回执
- 同文件内另有定义：行 552
- 权威定义：`features/dongfu/operation_schema.py:25`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_harvest_operations`（compatibility/legacy_dongfu_transactions.py:649）

- 所在库：xiuxian.db
- 用途：洞府收获的幂等回执
- 同文件内另有定义：行 688
- 权威定义：`features/dongfu/operation_schema.py:22`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_harvest_operations`（compatibility/legacy_dongfu_transactions.py:688）

- 所在库：xiuxian.db
- 用途：洞府收获的幂等回执
- 同文件内另有定义：行 649
- 权威定义：`features/dongfu/operation_schema.py:22`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_visit_reward_operations`（compatibility/legacy_dongfu_transactions.py:789）

- 所在库：xiuxian.db
- 用途：洞府拜访奖励的幂等回执
- 权威定义：`features/dongfu/operation_schema.py:31`
- 差异：legacy 缺少列：`gain`

#### `dongfu_infiltrate_success_operations`（compatibility/legacy_dongfu_transactions.py:851）

- 所在库：xiuxian.db
- 用途：洞府潜入成功的幂等回执
- 权威定义：`features/dongfu/migrations.py:12`
- 差异：一致
- 其余字段含义见权威定义。

#### `dongfu_infiltrate_failure_operations`（compatibility/legacy_dongfu_transactions.py:945）

- 所在库：xiuxian.db
- 用途：洞府潜入失败的幂等回执
- 权威定义：`features/dongfu/migrations.py:20`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_dungeon_explore.py

#### `dungeon_explore_operations`（compatibility/legacy_dungeon_explore.py:107）

- 所在库：xiuxian.db
- 用途：副本探索操作的幂等回执（含阶段与结果）
- 权威定义：`features/dungeon/migrations.py:27`（另有 `features/dungeon/migrations.py:33`）
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP; `updated_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP；`updated_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_dungeon_purchase.py

#### `dungeon_purchase_operations`（compatibility/legacy_dungeon_purchase.py:109）

- 所在库：xiuxian.db
- 用途：副本道具购买的幂等回执
- 权威定义：`features/dungeon/migrations.py:19`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_dungeon_reset.py

#### `dungeon_global_state`（compatibility/legacy_dungeon_reset.py:160）

- 所在库：player.db
- 用途：副本全局状态（副本 ID、名称、日期）
- 权威定义：`features/dungeon/migrations.py:198`
- 差异：一致
- 其余字段含义见权威定义。

#### `player_dungeon_status`（compatibility/legacy_dungeon_reset.py:166）

- 所在库：player.db
- 用途：玩家副本状态（当前层、总层数、重置日期）
- 权威定义：`features/dungeon/migrations.py:216`
- 差异：一致
- 其余字段含义见权威定义。

#### `dungeon_reset_operations`（compatibility/legacy_dungeon_reset.py:174）

- 所在库：player.db
- 用途：副本每日重置的幂等回执
- 权威定义：`features/dungeon/migrations.py:236`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_dungeon_reward.py

#### `dungeon_reward_operations`（compatibility/legacy_dungeon_reward.py:43）

- 所在库：xiuxian.db
- 用途：副本奖励发放的幂等回执
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `payload` TEXT NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_dungeon_session.py

#### `dungeon_session_operations`（compatibility/legacy_dungeon_session.py:35）

- 所在库：player.db
- 用途：副本会话操作的幂等回执
- 权威定义：`features/dungeon/migrations.py:23`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_dungeon_team_transactions.py

#### `teams`（compatibility/legacy_dungeon_team_transactions.py:82）

- 所在库：player.db
- 用途：队伍基础表（仅 user_id 主键，其余列由 ALTER 追加）
- 权威定义：`features/dungeon/migrations.py:58`
- 差异：一致
- 其余字段含义见权威定义。

#### `dungeon_team_operations`（compatibility/legacy_dungeon_team_transactions.py:99）

- 所在库：player.db
- 用途：副本队伍操作的幂等回执
- 权威定义：`features/dungeon/migrations.py:50`（另有 `features/dungeon/migrations.py:75`）
- 差异：一致
- 其余字段含义见权威定义。

#### `dungeon_team_invites`（compatibility/legacy_dungeon_team_transactions.py:114）

- 所在库：player.db
- 用途：副本组队邀请
- 权威定义：`features/dungeon/migrations.py:51`（另有 `features/dungeon/migrations.py:94`）
- 差异：一致
- 其余字段含义见权威定义。

#### `team_cd`（compatibility/legacy_dungeon_team_transactions.py:142）

- 所在库：player.db
- 用途：组队加入冷却
- 权威定义：`features/dungeon/migrations.py:53`（另有 `features/dungeon/migrations.py:121`）
- 差异：一致
- 其余字段含义见权威定义。

#### `dungeon_team_exit_operations`（compatibility/legacy_dungeon_team_transactions.py:155）

- 所在库：player.db
- 用途：退出副本队伍的幂等回执
- 权威定义：`features/dungeon/migrations.py:131`
- 差异：定义不同：`payload` legacy=TEXT NOT NULL / 权威=TEXT NOT NULL DEFAULT ''; `result_json` legacy=TEXT NOT NULL / 权威=TEXT NOT NULL DEFAULT '{}'
- 差异列说明：定义不同的列：`payload` legacy=TEXT NOT NULL / 权威=TEXT NOT NULL DEFAULT ''；`result_json` legacy=TEXT NOT NULL / 权威=TEXT NOT NULL DEFAULT '{}'

### compatibility/legacy_guishi_stone.py

#### `guishi_stone_operations`（compatibility/legacy_guishi_stone.py:53）

- 所在库：xiuxian.db
- 用途：鬼市灵石存取的幂等回执
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `operation_type` TEXT NOT NULL; `user_id` TEXT NOT NULL; `amount` INTEGER NOT NULL; `fee` INTEGER NOT NULL; `actual_amount` INTEGER NOT NULL; `stored_balance` INTEGER NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

#### `guishi_info`（compatibility/legacy_guishi_stone.py:67）

- 所在库：trade.db（ATTACH 别名 guishi_trade）
- 用途：鬼市账户（暂存灵石与物品）
- 权威定义：`features/trade/migrations.py:20`（另有 `infrastructure/database/game_storage.py:3191`）
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_map_transactions.py

#### `map_seed_purchase_operations`（compatibility/legacy_map_transactions.py:45）

- 所在库：xiuxian.db
- 用途：地图种子购买的幂等回执
- 权威定义：`features/map/migrations.py:73`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `map_dongfu_build_operations`（compatibility/legacy_map_transactions.py:130）

- 所在库：xiuxian.db
- 用途：地图洞府建造的幂等回执
- 权威定义：`features/map/migrations.py:77`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `map_home_return_operations`（compatibility/legacy_map_transactions.py:225）

- 所在库：xiuxian.db
- 用途：回城操作的幂等回执
- 权威定义：`features/map/migrations.py:19`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `map_movement_operations`（compatibility/legacy_map_transactions.py:452）

- 所在库：xiuxian.db
- 用途：地图移动的幂等回执
- 权威定义：`features/map/migrations.py:11`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `map_interactive_start_operations`（compatibility/legacy_map_transactions.py:567）

- 所在库：xiuxian.db
- 用途：地图交互动作开始的幂等回执
- 权威定义：`features/map/migrations.py:29`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `map_interactive_actions`（compatibility/legacy_map_transactions.py:578）

- 所在库：player.db（ATTACH 别名 player_data）
- 用途：地图进行中的交互动作状态
- 权威定义：`features/map/migrations.py:37`
- 差异：一致
- 其余字段含义见权威定义。

#### `map_interactive_terminal_operations`（compatibility/legacy_map_transactions.py:586）

- 所在库：player.db（ATTACH 别名 player_data）
- 用途：地图交互动作终结的幂等回执
- 权威定义：`features/map/migrations.py:38`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `map_cooldown`（compatibility/legacy_map_transactions.py:592）

- 所在库：player.db（ATTACH 别名 player_data）
- 用途：地图采集/探索/战斗冷却
- 权威定义：`features/map/migrations.py:39`（另有 `features/map/migrations.py:145`）
- 差异：一致
- 其余字段含义见权威定义。

#### `map_combat_start_operations`（compatibility/legacy_map_transactions.py:1161）

- 所在库：xiuxian.db
- 用途：地图战斗开始的幂等回执
- 权威定义：`features/map/migrations.py:119`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `map_combat_settlement`（compatibility/legacy_map_transactions.py:1172）

- 所在库：player.db（ATTACH 别名 player_data）
- 用途：地图战斗结算快照
- 权威定义：`features/map/migrations.py:123`
- 差异：一致
- 其余字段含义见权威定义。

#### `map_cooldown`（compatibility/legacy_map_transactions.py:1176）

- 所在库：player.db（ATTACH 别名 player_data）
- 用途：地图采集/探索/战斗冷却
- 权威定义：`features/map/migrations.py:39`（另有 `features/map/migrations.py:145`）
- 差异：legacy 缺少列：`gather_cd_until`；legacy 多出列：`combat_cd_until`
- 差异列说明：legacy 多出列：`combat_cd_until` TEXT DEFAULT NULL

#### `map_combat_settlement_operations`（compatibility/legacy_map_transactions.py:1590）

- 所在库：xiuxian.db
- 用途：地图战斗结算的幂等回执
- 权威定义：`features/combat_settlement/migrations.py:13`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `map_dao_battle_operations`（compatibility/legacy_map_transactions.py:1700）

- 所在库：xiuxian.db
- 用途：论道战斗的幂等回执
- 权威定义：`features/combat_settlement/migrations.py:21`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `dao_record`（compatibility/legacy_map_transactions.py:1731）

- 所在库：xiuxian.db
- 用途：论道胜负统计
- 权威定义：`features/combat_settlement/migrations.py:29`
- 差异：定义不同：`total` legacy=INTEGER DEFAULT 0 / 权威=INTEGER NOT NULL DEFAULT 0; `win` legacy=INTEGER DEFAULT 0 / 权威=INTEGER NOT NULL DEFAULT 0; `lose` legacy=INTEGER DEFAULT 0 / 权威=INTEGER NOT NULL DEFAULT 0
- 差异列说明：定义不同的列：`total` legacy=INTEGER DEFAULT 0 / 权威=INTEGER NOT NULL DEFAULT 0；`win` legacy=INTEGER DEFAULT 0 / 权威=INTEGER NOT NULL DEFAULT 0；`lose` legacy=INTEGER DEFAULT 0 / 权威=INTEGER NOT NULL DEFAULT 0

#### `map_explore_start_operations`（compatibility/legacy_map_transactions.py:1835）

- 所在库：xiuxian.db
- 用途：地图探索开始的幂等回执
- 权威定义：`features/map/migrations.py:51`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `map_explore_settlement_operations`（compatibility/legacy_map_transactions.py:1968）

- 所在库：xiuxian.db
- 用途：地图探索结算的幂等回执
- 权威定义：`features/map/migrations.py:65`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `map_mission_claim_operations`（compatibility/legacy_map_transactions.py:2089）

- 所在库：xiuxian.db
- 用途：地图任务奖励领取的幂等回执
- 权威定义：`features/map/migrations.py:69`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `map_resource_reward_operations`（compatibility/legacy_map_transactions.py:2235）

- 所在库：xiuxian.db
- 用途：地图资源奖励发放的幂等回执
- 权威定义：`features/map/migrations.py:44`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_pet_transactions.py

#### `pet_travel_claim_operations`（compatibility/legacy_pet_transactions.py:59）

- 所在库：xiuxian.db
- 用途：灵宠游历奖励领取的幂等回执
- 权威定义：`features/pet/migrations.py:31`
- 差异：一致
- 其余字段含义见权威定义。

#### `pet_feed_operations`（compatibility/legacy_pet_transactions.py:161）

- 所在库：xiuxian.db
- 用途：灵宠喂养的幂等回执
- 权威定义：`features/pet/migrations.py:53`
- 差异：一致
- 其余字段含义见权威定义。

#### `pet_skill_replace_operations`（compatibility/legacy_pet_transactions.py:193）

- 所在库：xiuxian.db
- 用途：灵宠技能替换的幂等回执
- 权威定义：`features/pet/migrations.py:23`
- 差异：legacy 缺少列：`created_at`；定义不同：`payload` legacy=TEXT / 权威=TEXT NOT NULL; `skill_id` legacy=TEXT / 权威=TEXT NOT NULL
- 差异列说明：定义不同的列：`payload` legacy=TEXT / 权威=TEXT NOT NULL；`skill_id` legacy=TEXT / 权威=TEXT NOT NULL

#### `pet_travel_start_operations`（compatibility/legacy_pet_transactions.py:231）

- 所在库：xiuxian.db
- 用途：灵宠游历开始的幂等回执
- 权威定义：`features/pet/migrations.py:44`
- 差异：一致
- 其余字段含义见权威定义。

#### `pet_hatch_operations`（compatibility/legacy_pet_transactions.py:365）

- 所在库：xiuxian.db
- 用途：灵宠孵化的幂等回执
- 同文件内另有定义：行 401
- 权威定义：`features/pet/migrations.py:12`
- 差异：一致
- 其余字段含义见权威定义。

#### `pet_hatch_operations`（compatibility/legacy_pet_transactions.py:401）

- 所在库：xiuxian.db
- 用途：灵宠孵化的幂等回执
- 同文件内另有定义：行 365
- 权威定义：`features/pet/migrations.py:12`
- 差异：一致
- 其余字段含义见权威定义。

#### `pet_release_operations`（compatibility/legacy_pet_transactions.py:606）

- 所在库：xiuxian.db
- 用途：灵宠放生的幂等回执
- 权威定义：`features/pet/migrations.py:55`
- 差异：一致
- 其余字段含义见权威定义。

#### `pet_fusion_breakthrough_operations`（compatibility/legacy_pet_transactions.py:745）

- 所在库：xiuxian.db
- 用途：灵宠融合突破的幂等回执
- 权威定义：`features/pet/migrations.py:47`
- 差异：定义不同：`payload` legacy=TEXT NOT NULL / 权威=TEXT; `stars` legacy=INTEGER NOT NULL / 权威=INTEGER; `exp` legacy=INTEGER NOT NULL / 权威=INTEGER
- 差异列说明：定义不同的列：`payload` legacy=TEXT NOT NULL / 权威=TEXT；`stars` legacy=INTEGER NOT NULL / 权威=INTEGER；`exp` legacy=INTEGER NOT NULL / 权威=INTEGER

#### `pet_skill_reroll_operations`（compatibility/legacy_pet_transactions.py:843）

- 所在库：xiuxian.db
- 用途：灵宠技能重置的幂等回执
- 权威定义：`features/pet/migrations.py:58`
- 差异：定义不同：`payload` legacy=TEXT NOT NULL / 权威=TEXT; `skill_id` legacy=TEXT NOT NULL / 权威=TEXT
- 差异列说明：定义不同的列：`payload` legacy=TEXT NOT NULL / 权威=TEXT；`skill_id` legacy=TEXT NOT NULL / 权威=TEXT

#### `pet_active_switch_operations`（compatibility/legacy_pet_transactions.py:930）

- 所在库：xiuxian.db
- 用途：出战灵宠切换的幂等回执
- 权威定义：`features/pet/migrations.py:41`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_sect_close_mountain.py

#### `sect_close_mountain_operations`（compatibility/legacy_sect_close_mountain.py:32）

- 所在库：xiuxian.db
- 用途：宗门闭山的幂等回执
- 权威定义：`features/sect/migrations.py:162`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_sect_daily_maintenance.py

#### `sect_daily_reset_operations`（compatibility/legacy_sect_daily_maintenance.py:45）

- 所在库：xiuxian.db
- 用途：宗门每日维护重置的幂等回执
- 权威定义：`features/sect/migrations.py:169`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_sect_disband.py

#### `sect_disband_operations`（compatibility/legacy_sect_disband.py:48）

- 所在库：xiuxian.db
- 用途：宗门解散的幂等回执
- 权威定义：`features/sect/migrations.py:83`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_inactive_disband_operations`（compatibility/legacy_sect_disband.py:62）

- 所在库：xiuxian.db
- 用途：不活跃宗门自动解散的幂等回执
- 权威定义：`features/sect/migrations.py:172`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_sect_elixir_claim.py

#### `sect_elixir_claim_operations`（compatibility/legacy_sect_elixir_claim.py:41）

- 所在库：xiuxian.db
- 用途：宗门丹房领取的幂等回执
- 权威定义：`features/sect/migrations.py:43`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_sect_fairyland_claim.py

#### `sect_fairyland_claim_operations`（compatibility/legacy_sect_fairyland_claim.py:44）

- 所在库：player.db
- 用途：宗门福地领取的幂等回执
- 权威定义：`features/sect_fairyland/migrations.py:13`
- 差异：一致
- 其余字段含义见权威定义。

#### `tianti_info`（compatibility/legacy_sect_fairyland_claim.py:49）

- 所在库：player.db
- 用途：天梯信息基础表（列由 ALTER 追加）
- 权威定义：`features/tianti/transaction_service.py:167`（另有 `features/tianti/transaction_service.py:275`、`features/tianti/transaction_service.py:437`、`features/tianti/transaction_service.py:589`、`features/tianti/transaction_service.py:758`、`features/tianti/transaction_service.py:964`、`features/tianti_training/migrations.py:5`）
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_fairyland_claim`（compatibility/legacy_sect_fairyland_claim.py:57）

- 所在库：player.db
- 用途：宗门福地领取状态基础表（列由 ALTER 追加）
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`user_id TEXT PRIMARY KEY`（分片 DDL 截断；其余列由 _ensure_schema 按需 ALTER 追加）

### compatibility/legacy_sect_join_state.py

#### `sect_open_join_operations`（compatibility/legacy_sect_join_state.py:32）

- 所在库：xiuxian.db
- 用途：宗门开放加入的幂等回执
- 权威定义：`features/sect/migrations.py:180`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_close_join_operations`（compatibility/legacy_sect_join_state.py:147）

- 所在库：xiuxian.db
- 用途：宗门关闭加入的幂等回执
- 权威定义：`features/sect/migrations.py:183`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_sect_main_buff_learn.py

#### `sect_mainbuff_learn_operations`（compatibility/legacy_sect_main_buff_learn.py:36）

- 所在库：xiuxian.db
- 用途：宗门主修功法学习的幂等回执
- 权威定义：`features/sect/migrations.py:35`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_sect_member_join.py

#### `sect_member_join_operations`（compatibility/legacy_sect_member_join.py:40）

- 所在库：xiuxian.db
- 用途：加入宗门的幂等回执
- 权威定义：`features/sect/migrations.py:14`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_sect_membership.py

#### `sect_operations`（compatibility/legacy_sect_membership.py:237）

- 所在库：xiuxian.db
- 用途：宗门通用操作的幂等回执
- 权威定义：`features/sect/migrations.py:192`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_fairyland_operations`（compatibility/legacy_sect_membership.py:252）

- 所在库：xiuxian.db
- 用途：宗门福地升级的幂等回执
- 权威定义：`features/sect/migrations.py:92`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_elixir_room_operations`（compatibility/legacy_sect_membership.py:269）

- 所在库：xiuxian.db
- 用途：宗门丹房升级的幂等回执
- 权威定义：`features/sect/migrations.py:176`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_buff_search_operations`（compatibility/legacy_sect_membership.py:286）

- 所在库：xiuxian.db
- 用途：宗门功法搜寻的幂等回执
- 权威定义：`features/sect/migrations.py:157`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_practice_operations`（compatibility/legacy_sect_membership.py:304）

- 所在库：xiuxian.db
- 用途：宗门修炼的幂等回执
- 权威定义：`features/sect/migrations.py:196`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_scheduled_material_grants`（compatibility/legacy_sect_membership.py:322）

- 所在库：xiuxian.db
- 用途：宗门定时材料发放记录
- 权威定义：`features/sect/migrations.py:101`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_elixir_room_maintenance`（compatibility/legacy_sect_membership.py:337）

- 所在库：xiuxian.db
- 用途：宗门丹房维护记录
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`maintenance_key` TEXT NOT NULL; `sect_id` INTEGER NOT NULL; `sect_name` TEXT NOT NULL; `room_level` INTEGER NOT NULL; `materials_cost` INTEGER NOT NULL; `outcome` TEXT NOT NULL; `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP

#### `sect_donation_operations`（compatibility/legacy_sect_membership.py:354）

- 所在库：xiuxian.db
- 用途：宗门捐献的幂等回执
- 权威定义：`features/sect/migrations.py:26`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `sect_task_settlement_operations`（compatibility/legacy_sect_membership.py:369）

- 所在库：xiuxian.db
- 用途：宗门任务结算的幂等回执
- 权威定义：`features/sect/migrations.py:134`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_task_claim_operations`（compatibility/legacy_sect_membership.py:394）

- 所在库：xiuxian.db
- 用途：宗门任务奖励领取的幂等回执
- 权威定义：`features/sect/migrations.py:125`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_creation_operations`（compatibility/legacy_sect_membership.py:407）

- 所在库：xiuxian.db
- 用途：创建宗门的幂等回执
- 权威定义：`features/sect/migrations.py:165`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_name_refresh_operations`（compatibility/legacy_sect_membership.py:419）

- 所在库：xiuxian.db
- 用途：宗门名称刷新的幂等回执
- 权威定义：`features/sect/migrations.py:186`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_rename_operations`（compatibility/legacy_sect_membership.py:432）

- 所在库：xiuxian.db
- 用途：宗门改名的幂等回执
- 权威定义：`features/sect/migrations.py:10`
- 差异：legacy 缺少列：`payload`；legacy 多出列：`actor_id`, `sect_id`, `stone_cost`, `rename_card_id`；定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：legacy 多出列：`actor_id` TEXT NOT NULL；`sect_id` INTEGER NOT NULL；`stone_cost` INTEGER NOT NULL；`rename_card_id` INTEGER NOT NULL；定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `sect_member_removal_operations`（compatibility/legacy_sect_membership.py:449）

- 所在库：xiuxian.db
- 用途：宗门成员移除的幂等回执
- 权威定义：`features/sect/migrations.py:18`
- 差异：定义不同：`sect_id` legacy=INTEGER NOT NULL / 权威=INTEGER; `created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`sect_id` legacy=INTEGER NOT NULL / 权威=INTEGER；`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `sect_position_change_operations`（compatibility/legacy_sect_membership.py:469）

- 所在库：xiuxian.db
- 用途：宗门职位变更的幂等回执
- 权威定义：`features/sect/migrations.py:22`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_sect_owner_inherit.py

#### `sect_owner_inherit_operations`（compatibility/legacy_sect_owner_inherit.py:33）

- 所在库：xiuxian.db
- 用途：宗主继承的幂等回执
- 权威定义：`features/sect/migrations.py:189`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_sect_secondary_buff_learn.py

#### `sect_secbuff_learn_operations`（compatibility/legacy_sect_secondary_buff_learn.py:36）

- 所在库：xiuxian.db
- 用途：宗门辅修功法学习的幂等回执
- 权威定义：`features/sect/migrations.py:39`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_sect_shop_purchase.py

#### `sect_shop_weekly_purchases`（compatibility/legacy_sect_shop_purchase.py:66）

- 所在库：xiuxian.db
- 用途：宗门商店每周购买计数
- 权威定义：`features/sect/migrations.py:30`
- 差异：一致
- 其余字段含义见权威定义。

#### `sect_shop_purchase_operations`（compatibility/legacy_sect_shop_purchase.py:71）

- 所在库：xiuxian.db
- 用途：宗门商店购买的幂等回执
- 权威定义：`features/sect/migrations.py:31`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_sect_weekly_reward_claim.py

#### `sect_weekly_reward_operations`（compatibility/legacy_sect_weekly_reward_claim.py:43）

- 所在库：xiuxian.db
- 用途：宗门周奖励领取的幂等回执
- 权威定义：`features/sect/migrations.py:68`
- 差异：定义不同：`created_at` legacy=TEXT NOT NULL / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TEXT NOT NULL / 权威=TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP

#### `boss_limit`（compatibility/legacy_sect_weekly_reward_claim.py:48）

- 所在库：player.db（ATTACH 别名 player_data）
- 用途：Boss 挑战次数限制（积分）
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`user_id` TEXT PRIMARY KEY; `integral` INTEGER DEFAULT 0

### compatibility/legacy_sign_in.py

#### `sign_in_operations`（compatibility/legacy_sign_in.py:41）

- 所在库：xiuxian.db
- 用途：签到的幂等回执
- 权威定义：`features/sign_in/repository.py:16`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_spirit_vein_lifecycle.py

#### `world_event_state`（compatibility/legacy_spirit_vein_lifecycle.py:51）

- 所在库：player.db
- 用途：世界事件（魔物潮、灵脉）玩家状态
- compatibility 内其他定义：`compatibility/legacy_demon_wave_refresh.py:54`, `compatibility/legacy_demon_event_lifecycle.py:51`
- 权威定义：`features/world_events/migrations.py:11`
- 差异：legacy 缺少列：`active`, `status`, `event_id`, `event_type`, `name`, `period`, `manual`, `bosses`, `participants`, `claimed`, `started_at`, `ends_at`, `last_result`

#### `spirit_vein_lifecycle_operations`（compatibility/legacy_spirit_vein_lifecycle.py:58）

- 所在库：player.db
- 用途：灵脉事件生命周期操作的幂等回执
- 权威定义：`features/world_events/migrations.py:87`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_stone_gift.py

#### `stone_gift_operations`（compatibility/legacy_stone_gift.py:44）

- 所在库：xiuxian.db
- 用途：灵石赠送的幂等回执
- 权威定义：`features/stone_gift/schema.py:33`
- 差异：定义不同：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT DEFAULT CURRENT_TIMESTAMP
- 差异列说明：定义不同的列：`created_at` legacy=TIMESTAMP DEFAULT CURRENT_TIMESTAMP / 权威=TEXT DEFAULT CURRENT_TIMESTAMP

### compatibility/legacy_task_transactions.py

#### `xiuxian_tasks`（compatibility/legacy_task_transactions.py:393）

- 所在库：xiuxian.db
- 用途：玩家任务数据基础表（列由 ALTER 追加）
- 权威定义：`features/tasks/migrations.py:10`（另有 `features/boss/transaction_service.py:287`、`features/boss/migrations.py:51`、`features/buff/transaction_service.py:2853`）
- 差异：一致
- 其余字段含义见权威定义。

#### `task_progress_event_operations`（compatibility/legacy_task_transactions.py:405）

- 所在库：xiuxian.db
- 用途：任务进度事件的幂等回执
- 权威定义：`features/tasks/migrations.py:21`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_work_abort_cleanup.py

#### `work_offer_snapshots`（compatibility/legacy_work_abort_cleanup.py:61）

- 所在库：xiuxian.db
- 用途：挂机招募快照
- compatibility 内其他定义：`compatibility/legacy_work_item_use.py:121`, `compatibility/legacy_work_refresh.py:83`
- 权威定义：`features/work/migrations.py:36`
- 差异：一致
- 其余字段含义见权威定义。

#### `work_active_snapshots`（compatibility/legacy_work_abort_cleanup.py:65）

- 所在库：xiuxian.db
- 用途：挂机进行中快照
- 权威定义：`features/work/transaction_service.py:117`（另有 `features/work/migrations.py:53`）
- 差异：一致
- 其余字段含义见权威定义。

#### `work_abort_cleanup_operations`（compatibility/legacy_work_abort_cleanup.py:69）

- 所在库：xiuxian.db
- 用途：挂机中止清理的幂等回执
- 权威定义：`features/work/migrations.py:57`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_work_daily_refresh_reset.py

#### `work_daily_refresh_reset_operations`（compatibility/legacy_work_daily_refresh_reset.py:45）

- 所在库：xiuxian.db
- 用途：挂机每日刷新重置批处理状态
- 权威定义：`features/work/migrations.py:11`
- 差异：一致
- 其余字段含义见权威定义。

#### `work_daily_refresh_reset_targets`（compatibility/legacy_work_daily_refresh_reset.py:51）

- 所在库：xiuxian.db
- 用途：挂机每日刷新重置目标明细
- 权威定义：`features/work/migrations.py:17`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_work_item_use.py

#### `work_item_use_operations`（compatibility/legacy_work_item_use.py:64）

- 所在库：xiuxian.db
- 用途：挂机道具使用的幂等回执
- 权威定义：`features/work/migrations.py:26`
- 差异：一致
- 其余字段含义见权威定义。

#### `work_offer_snapshots`（compatibility/legacy_work_item_use.py:121）

- 所在库：xiuxian.db
- 用途：挂机招募快照
- compatibility 内其他定义：`compatibility/legacy_work_refresh.py:83`, `compatibility/legacy_work_abort_cleanup.py:61`
- 权威定义：`features/work/migrations.py:36`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_work_refresh.py

#### `work_refresh_operations`（compatibility/legacy_work_refresh.py:45）

- 所在库：xiuxian.db
- 用途：挂机刷新的幂等回执
- 同文件内另有定义：行 87
- 权威定义：`features/work/migrations.py:44`
- 差异：一致
- 其余字段含义见权威定义。

#### `work_offer_snapshots`（compatibility/legacy_work_refresh.py:83）

- 所在库：xiuxian.db
- 用途：挂机招募快照
- compatibility 内其他定义：`compatibility/legacy_work_item_use.py:121`, `compatibility/legacy_work_abort_cleanup.py:61`
- 权威定义：`features/work/migrations.py:36`
- 差异：一致
- 其余字段含义见权威定义。

#### `work_refresh_operations`（compatibility/legacy_work_refresh.py:87）

- 所在库：xiuxian.db
- 用途：挂机刷新的幂等回执
- 同文件内另有定义：行 45
- 权威定义：`features/work/migrations.py:44`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/legacy_work_settlement.py

#### `work_settlement_operations`（compatibility/legacy_work_settlement.py:42）

- 所在库：xiuxian.db
- 用途：挂机结算的幂等回执
- 权威定义：`features/work/migrations.py:77`
- 差异：一致
- 其余字段含义见权威定义。

### compatibility/sign_in_effects.py

#### `sign_in_effect_operations`（compatibility/sign_in_effects.py:52）

- 所在库：xiuxian.db
- 用途：签到非抽奖效果领取的幂等回执
- 权威定义：无（仅 compatibility 定义）
- 字段说明：`operation_id` TEXT PRIMARY KEY; `created_at` TEXT NOT NULL

## 4. 风险与建议

以下仅陈述由代码比对得到的事实：

1. **双重定义数量大**：174 条 legacy DDL 中，绝大多数表在 `features/*/migrations.py` 或 `infrastructure/database/` 中另有一条权威 CREATE TABLE，两处需要同步维护。
2. **类型漂移**：`arena` 表的 `score`、`total_wins` 等数值列在 legacy `_ensure_schema`（`legacy_arena_transactions.py:193`）中为 `TEXT DEFAULT '1000'`，而权威迁移 `features/arena/migrations.py` 为 `INTEGER DEFAULT 1000`。若 legacy 先于迁移建表，列类型将为 TEXT。
3. **列集合漂移**：详见第 2 节。差异主要集中在三类：
   - 操作回执表缺少 `created_at` 或 `payload` 等列（如 `arena_challenge_purchase_operations`、`direct_breakthrough_operations`、`player_rename_operations`）；
   - 权威定义比 legacy 多出协议列（如 `accessory_package_operations` 的 `before_json/status/error/updated_at`、`economy_log` 的 `event_id`、`world_event_state` 的全部事件列）；
   - legacy 在同一文件内对同一表给出两条不同 DDL（如 `legacy_dungeon_team_transactions.py:75/94`、`legacy_pet_transactions.py` 多处），哪条生效取决于调用顺序。
4. **仅 compatibility 定义的表**（19 张）没有任何迁移记录，schema 完全由首次事务决定：`arena_battle_settlement_operations`、`bank_interest_operations`、`bank_upgrade_operations`、`bankinfo`、`boss_limit`、`continuous_breakthrough_operations`、`continuous_tribulation_operations`、`destiny_tribulation_operations`、`dungeon_reward_operations`、`guishi_stone_operations`、`heart_devil_tribulation_operations`、`ordinary_tribulation_operations`、`pill_fusion_operations`、`sect_elixir_room_maintenance`、`sect_fairyland_claim`、`sign_in_effect_operations`、`tribulation_breakthrough_operations`、`tribulation_state_migration_operations`、`xiangyuan_limit`。
5. **`created_at` 约束不一致**：部分权威定义为 `TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`，legacy 为 `TIMESTAMP DEFAULT CURRENT_TIMESTAMP`；若 legacy 先建表，列将允许 NULL。
6. **约束未比对**：本文只比对列名与列定义文本，未比对 PRIMARY KEY、UNIQUE、索引；例如 `lottery_participants.operation_id UNIQUE` 等约束需要在修改前另行核对。
7. `compatibility/release_gate.py` 提供了退役门禁，但在门禁关闭前这些 DDL 仍会在生产事务路径中执行；删除任一 legacy DDL 前应确认对应表已由迁移列表覆盖。
