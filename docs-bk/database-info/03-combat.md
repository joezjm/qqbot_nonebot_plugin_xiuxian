# 数据库文档 03：战斗与活动领域（combat）

本文覆盖分片 `/tmp/xiuxian_ddl_slices/03-combat.json` 中的全部表（源码包 `nonebot_plugin_xiuxian_2/`）。所有表均由启动期迁移创建；`features/*/migrations.py` 只导出 `apply_*` 函数，版本号与分库白名单定义在 `plugin.py`（迁移清单 `Migration("版本", "校验目标", apply_xxx)`，以及 `migrations_for_database()` 使用的 `_PLAYER_DATABASE_MIGRATION_VERSIONS` / `_IMPART_DATABASE_MIGRATION_VERSIONS` / `_GAME_DATABASE_EXCLUDED_MIGRATION_VERSIONS`）。

约定：标注「（推断）」表示含义由字段名、默认值和读写方式推断，未逐行核对调用处；标注「待确认」表示源码中无法定位。

## 分库判定规则

| 库文件 | catalog 键 | 本领域落入该库的迁移版本 |
| --- | --- | --- |
| `xiuxian.db` | `game_db` | 默认库：不在排除集合中的全部版本 |
| `player.db` | `player_db` | `arena.006/008/009/011`、`tower.004`、`combat_settlement.003/004`、`dungeon.003/005/006/007/009/010`、`tianti_settlement.002`、`tianti_training.003/004/005/008`、`natal_treasure.003`、`impart_pk.003/005/006`、`rift.003`、`world_events.002/004/005/006/007`、`game_events.001/002`、`boss.004/006/008` |
| `xiuxian_impart.db` | `impart_db` | 仅 `impart_pk.004` |
| `data/activity/activity.db` | 无（旧库） | 旧活动库：活动状态已由 `activity_state.001/002` 迁入 `xiuxian.db`，旧库仅作导入源；活动配置表所在库见对应小节 |

跨库写入方式：真正单事务只有 `ATTACH DATABASE ... AS player_data`（或 `AS impart_data`、`AS activity`）后 `BEGIN IMMEDIATE`；代码中写成 `player_data.xxx` 的表物理上位于 `player.db`。未使用 ATTACH 的跨库流程由 `CrossDatabaseCoordinator` 逐步提交并靠 `needs_reconcile` 对账，不回滚已提交步骤。

## 公共模式

### 1. 幂等回执表（`*_operations`）

本领域绝大多数写操作遵循同一契约：

- `operation_id TEXT PRIMARY KEY`：请求幂等键。事务开始先按 `operation_id` 查询，命中则比对 `payload`：相同返回 `duplicate` 并回放首次结果，不同返回 `state_changed` 并拒绝写入。
- `payload TEXT NOT NULL`：请求参数的规范化 JSON（通常为 `json.dumps(..., ensure_ascii=True, sort_keys=True)` 的数组），用于判断同一操作是否更换了参数。
- `result_json TEXT NOT NULL`：首次执行结果 JSON，供重复请求回放。
- `created_at`：`TIMESTAMP DEFAULT CURRENT_TIMESTAMP` 或 `TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`（SQLite 以 UTC 文本存储）。
- 其余列是该操作的业务结果快照（扣费、获得量、余额等），用于重复请求时直接重建回复。

这些回执表只是领域侧回执。幂等与审计的公共账本是 `xiuxian.db` 中的 `operation_ledger`（主键 `operation_id+action`，`status` 取值 `started/applied/rejected/failed/needs_reconcile`）与 `operation_audit`；跨库步骤依赖 `domain_outbox`；涉及灵石的变动同时写 `economy_log` 与 `economy_operations`。下文各回执表的「依赖」默认包含这三者，不再重复。

### 2. 迁移标记表（`*_feature_migrations`）

各功能用一张 `xxx_feature_migrations(version TEXT PRIMARY KEY)` 记录已应用的功能子版本，由对应 `migrations.py` 以 `INSERT OR IGNORE` 写入。它不同于迁移框架自身的 `schema_migrations(version,name,checksum,applied_at,duration_ms)`（每库一张）。

### 3. 玩家统计宽表 `statistics`（player.db）

多个功能的迁移都用 `CREATE TABLE IF NOT EXISTS statistics(user_id TEXT PRIMARY KEY)` 建表，再以 `ALTER TABLE ... ADD COLUMN "<中文列名>" INTEGER DEFAULT 0` 追加业务列。`features/impart_pk/statistics_columns.py` 提供统一兜底：先 `PRAGMA table_info` 检查列，缺列才 ALTER；写入时 `UPDATE ... SET col=COALESCE(col,0)+?`，`rowcount==0` 时再 `INSERT` 补行。本领域涉及的列：

| 列 | 来源迁移 | 含义 |
| --- | --- | --- |
| `讨伐世界BOSS`、`击败世界BOSS` | boss.004 | 世界 BOSS 讨伐次数、击杀次数 |
| `魔修入侵参与`、`魔修入侵伤害`、`魔修入侵击退` | world_events.002 | 魔修入侵参与次数、累计伤害、击退次数 |
| `魔修入侵领奖` | world_events.007 | 魔修入侵领奖次数 |
| `秘境打怪`、`秘境次数`、`rift_combat` | rift.003 | 秘境打怪次数、进入次数、秘境战斗计数 |
| `宠物游历领取`、`宠物游历次数`、`宠物游历时长`、`地图委托完成` | game_events.001 | 宠物游历与地图委托统计 |
| `洞府收获` | game_events.002 | 洞府收获次数 |
| `虚神界闭关时长`、`虚神界闭关修为`、`虚神界闭关祝福时长` | impart_pk.005 | 虚神界出关结算累计 |
| `虚神界闭关次数`、`虚神界投影次数` | impart_pk.006 | 进入闭关次数、投影加入次数 |

### 4. 周期性批处理回执

`arena_weekly_rank_reduction_*`、`world_boss_daily_limit_reset_*` 共用：主表以业务周期为主键，记录 `total/completed/changed/skipped`（及可选 `conflicted`）计数与 `status`（初值 `running`）；明细表以 `(周期, user_id)` 为主键，记录每个玩家的前值快照与处理状态，用于断点续跑和审计。`dungeon_reset_operations` 是单表版本（以 `operation_id` 为主键，附 `business_date + generation` 索引）。

## 概览

| 表名 | 所在库 | 权威定义位置（迁移版本） | 用途一句话 |
| --- | --- | --- | --- |
| activity_feature_migrations | xiuxian.db | activity/migrations.py `apply_activity`（legacy.activity.001） | 活动功能迁移标记 |
| activity_user | xiuxian.db | activity/migrations.py:13（activity_state.001） | 玩家签到状态 |
| activity_sign_log | xiuxian.db | activity/migrations.py:14（activity_state.001） | 签到流水 |
| activity_collect_inventory | xiuxian.db | activity/migrations.py:15（activity_state.001） | 集字活动单字库存 |
| activity_collect_claim | xiuxian.db | activity/migrations.py:16（activity_state.001） | 集字短语兑换记录 |
| activity_collect_drop_log | xiuxian.db | activity/migrations.py:17（activity_state.001） | 集字掉落流水 |
| activity_collect_pity_state | xiuxian.db | activity/migrations.py:18（activity_state.001） | 集字保底状态 |
| activity_point_balance | xiuxian.db | activity/migrations.py:19（activity_state.001） | 活动积分余额 |
| activity_point_event_log | xiuxian.db | activity/migrations.py:20（activity_state.001） | 积分变动流水 |
| activity_point_purchase | xiuxian.db | activity/migrations.py:21（activity_state.001） | 积分商品购买计数 |
| activity_task_progress | xiuxian.db | activity/migrations.py:22（activity_state.001） | 活动任务进度 |
| activity_task_claim_log | xiuxian.db | activity/migrations.py:23（activity_state.001） | 任务奖励领取流水 |
| activity_pass_balance | xiuxian.db | activity/migrations.py:24（activity_state.001） | 通行证经验与等级 |
| activity_pass_event_log | xiuxian.db | activity/migrations.py:25（activity_state.001） | 通行证经验流水 |
| activity_pass_reward_claim | xiuxian.db | activity/migrations.py:26（activity_state.001） | 通行证等级奖励领取记录 |
| activity_item_inventory | xiuxian.db | activity/migrations.py:27（activity_state.001） | 活动道具库存 |
| activity_boss_state | xiuxian.db | activity/migrations.py:28（activity_state.001） | 活动 BOSS 血量 |
| activity_boss_damage | xiuxian.db | activity/migrations.py:29（activity_state.001） | 活动 BOSS 玩家伤害累计 |
| activity_boss_fight_log | xiuxian.db | activity/migrations.py:30（activity_state.001） | 活动 BOSS 战斗流水 |
| activity_boss_milestone | xiuxian.db | activity/migrations.py:31（activity_state.001） | 活动 BOSS 里程碑解锁 |
| activity_boss_milestone_claim | xiuxian.db | activity/migrations.py:32（activity_state.001） | 里程碑奖励领取记录 |
| activity_boss_rank_claim | xiuxian.db | activity/migrations.py:33（activity_state.001） | BOSS 排名奖励领取记录 |
| activity_stage_claim | xiuxian.db | activity/migrations.py:34（activity_state.001） | 阶段奖励领取记录 |
| activity_rank_claim | xiuxian.db | activity/migrations.py:35（activity_state.001） | 排行榜奖励领取记录 |
| activity_sign_settlement_operations | xiuxian.db | activity/migrations.py:36（activity_state.001） | 签到结算回执 |
| activity_point_purchase_operations | xiuxian.db | activity/migrations.py:37（activity_state.001） | 积分购买回执 |
| activity_collect_exchange_operations | xiuxian.db | activity/migrations.py:38（activity_state.001） | 集字兑换回执 |
| activity_boss_settlement_operations | xiuxian.db | activity/migrations.py:39（activity_state.001） | 活动 BOSS 战斗结算回执 |
| activity_state_migration_audit | xiuxian.db | activity/migrations.py:157（activity_state.002） | 旧活动库导入审计 |
| activity_event_operations | xiuxian.db | activity/migrations.py:170（activity_state.003） | 活动事件幂等回执 |
| activity_collect_synthesis_operations | xiuxian.db | activity/migrations.py:177（activity_state.004） | 集字合成回执 |
| activity_config_state | 待确认 | activity/config_event_service.py:44（请求路径懒建） | 活动配置版本状态 |
| activity_config_operations | 待确认 | activity/config_event_service.py:49（请求路径懒建） | 活动配置变更回执 |
| activity_boss_reward_claim_operations | xiuxian.db（推断） | activity/transaction_service.py:1311（请求路径懒建） | 活动 BOSS 奖励领取旧回执（现仅作导入源） |
| activity_claim_all_operations | xiuxian.db | activity_reward/migrations.py:14（activity_reward.002）；重复定义 activity/transaction_service.py:1014 | 一键领取回执 |
| activity_claim_all_steps | xiuxian.db | activity_reward/migrations.py:20（activity_reward.002）；重复定义 activity/transaction_service.py:1020 | 一键领取步骤明细 |
| activity_reward_feature_migrations | xiuxian.db | activity_reward/migrations.py:8（activity_reward.001） | 活动奖励功能迁移标记 |
| activity_task_reward_claim_operations | xiuxian.db | activity_reward/migrations.py:96（activity_reward.004） | 任务奖励领取回执 |
| activity_task_reward_claim_reservations | xiuxian.db | activity_reward/migrations.py:103（activity_reward.004） | 任务奖励领取预留 |
| activity_pass_reward_claim_operations | xiuxian.db | activity_reward/migrations.py:202（activity_reward.006） | 通行证奖励领取回执 |
| activity_pass_reward_claim_reservations | xiuxian.db | activity_reward/migrations.py:209（activity_reward.006） | 通行证奖励领取预留 |
| activity_boss_milestone_claim_operations | xiuxian.db | activity_reward/migrations.py:392（activity_reward.008） | 里程碑奖励领取回执 |
| activity_boss_milestone_claim_reservations | xiuxian.db | activity_reward/migrations.py:399（activity_reward.008） | 里程碑奖励领取预留 |
| activity_boss_rank_claim_operations | xiuxian.db | activity_reward/migrations.py:575（activity_reward.010） | BOSS 排名奖励领取回执 |
| activity_boss_rank_claim_reservations | xiuxian.db | activity_reward/migrations.py:582（activity_reward.010） | BOSS 排名奖励领取预留 |
| arena_feature_migrations | xiuxian.db | arena/migrations.py:6（arena.001） | 论剑功能迁移标记 |
| arena_challenge_purchase_operations | xiuxian.db | arena/migrations.py:11（arena.002） | 论剑挑战次数购买回执 |
| arena_purchase_operations | xiuxian.db | arena/migrations.py:15（arena.003；arena.010 补列） | 论剑商品购买回执 |
| arena_challenge_ticket_operations | xiuxian.db | arena/migrations.py:19（arena.004） | 论剑挑战券使用回执 |
| arena_challenge_settlement_operations | xiuxian.db | arena/migrations.py:32（arena.005） | 论剑挑战结算回执 |
| arena_weekly_rank_reduction_operations | player.db | arena/migrations.py:37（arena.006） | 周降段批处理回执 |
| arena_weekly_rank_reduction_targets | player.db | arena/migrations.py:45（arena.006） | 周降段目标明细 |
| arena_season_reward_operations | xiuxian.db | arena/migrations.py:56（arena.007） | 赛季奖励发放回执 |
| arena | player.db | arena/migrations.py:66（arena.008）、:91（arena.009） | 玩家论剑积分与段位 |
| arena_state_operations | player.db | arena/migrations.py:115（arena.009） | 论剑状态变更快照回执 |
| boss_feature_migrations | xiuxian.db | boss/migrations.py:5（boss.001） | 世界 BOSS 功能迁移标记 |
| boss_purchase_operations | xiuxian.db | boss/migrations.py:10（boss.002）；重复定义 boss/transaction_service.py:93 | 世界 BOSS 商品购买回执 |
| world_boss_battle_operations | xiuxian.db | boss/migrations.py:14（boss.003）；重复定义 transaction_service.py:242/495 | 世界 BOSS 战斗结算回执 |
| boss | player.db | boss/migrations.py:20（boss.004）；重复定义 transaction_service.py:1269 | 玩家世界 BOSS 累计积分/灵石/次数 |
| boss_limit | player.db | boss/migrations.py:29（boss.004） | 玩家每日 BOSS 积分计数 |
| boss_weekly_purchases | player.db | boss/migrations.py:35（boss.004） | 玩家 BOSS 周购买记录 |
| world_boss_state | player.db | boss/migrations.py:39（boss.004）、:107（boss.007）；重复定义 transaction_service.py:511/699/815/1070、presentation/old_boss_info.py:41/57 | 世界 BOSS 全局状态快照 |
| statistics | player.db | boss/migrations.py:46（boss.004）等多处 | 玩家统计宽表 |
| xiuxian_tasks | player.db | boss/migrations.py:51（boss.004） | 玩家任务周期投影 |
| world_boss_manual_spawn_operations | player.db | boss/migrations.py:57（boss.004）；重复定义 transaction_service.py:709 | 手动刷新 BOSS 回执 |
| world_boss_daily_limit_reset_operations | player.db | boss/migrations.py:63（boss.004）；重复定义 transaction_service.py:1278 | 每日限额重置批处理回执 |
| world_boss_daily_limit_reset_targets | player.db | boss/migrations.py:69（boss.004）；重复定义 transaction_service.py:1285 | 每日限额重置目标明细 |
| world_boss_full_refresh_operations | xiuxian.db 与 player.db | boss/migrations.py:93（boss.005 建于 game_db；经 boss.004 链式调用在 player_db 同建）；重复定义 transaction_service.py:825 | 世界 BOSS 全量刷新回执 |
| world_boss_punishment_operations | xiuxian.db | boss/migrations.py:112（boss.007）；重复定义 transaction_service.py:1080 | 世界 BOSS 惩罚结算回执 |
| boss_reward_operations | xiuxian.db | boss/transaction_service.py:1383（请求路径懒建，无迁移） | 世界 BOSS 奖励领取回执 |
| combat_settlement_feature_migrations | xiuxian.db | combat_settlement/migrations.py:7（combat_settlement.001） | 战斗结算功能迁移标记 |
| map_combat_settlement_operations | xiuxian.db | combat_settlement/migrations.py:13（combat_settlement.002） | 地图战斗结算回执 |
| map_dao_battle_operations | player.db | combat_settlement/migrations.py:21（combat_settlement.003） | 地图道童切磋回执（推断） |
| dao_record | player.db | combat_settlement/migrations.py:29（combat_settlement.004） | 玩家切磋胜负统计 |
| dungeon_feature_migrations | xiuxian.db | dungeon/migrations.py:14（dungeon.001） | 秘境功能迁移标记 |
| dungeon_purchase_operations | xiuxian.db | dungeon/migrations.py:19（dungeon.002） | 秘境商品购买回执 |
| dungeon_session_operations | player.db | dungeon/migrations.py:23（dungeon.003） | 秘境会话回执 |
| dungeon_explore_operations | xiuxian.db | dungeon/migrations.py:27（dungeon.004）、:33（dungeon.008 补 intent_json） | 秘境探索多阶段回执 |
| dungeon_team_operations | player.db | dungeon/migrations.py:50（dungeon.005）、:75（dungeon.006） | 秘境组队操作回执 |
| dungeon_team_invites | player.db | dungeon/migrations.py:51（dungeon.005）、:94（dungeon.006）、:180（dungeon.010 补列） | 秘境组队邀请 |
| team_cd | player.db | dungeon/migrations.py:53（dungeon.005）、:121（dungeon.006） | 玩家入队冷却 |
| teams | player.db | dungeon/migrations.py:58（dungeon.006） | 秘境队伍投影 |
| dungeon_team_exit_operations | player.db | dungeon/migrations.py:131（dungeon.006） | 秘境退队回执 |
| dungeon_team_members | player.db | dungeon/migrations.py:150（dungeon.009） | 队伍成员索引投影 |
| dungeon_global_state | player.db | dungeon/migrations.py:198（dungeon.007） | 当前秘境全局状态 |
| player_dungeon_status | player.db | dungeon/migrations.py:216（dungeon.007） | 玩家秘境进度 |
| dungeon_reset_operations | player.db | dungeon/migrations.py:236（dungeon.007） | 秘境重置批处理回执 |
| entertainment_feature_migrations | xiuxian.db | entertainment/migrations.py:170（legacy.entertainment.001） | 娱乐功能迁移标记 |
| entertainment_game_rooms | xiuxian.db | entertainment/migrations.py:181（legacy.entertainment.002） | 小游戏房间快照 |
| entertainment_game_room_migrations | xiuxian.db | entertainment/migrations.py:192（legacy.entertainment.002） | 房间快照导入回执 |
| entertainment_guess_sessions | xiuxian.db | entertainment/migrations.py:222（legacy.entertainment.004） | 猜数/猜谜会话 |
| entertainment_newapi_accounts | xiuxian.db | entertainment/migrations.py:374（legacy.entertainment.003） | NewAPI 账号绑定 |
| entertainment_newapi_checkin_history | xiuxian.db | entertainment/migrations.py:385（legacy.entertainment.003） | NewAPI 签到历史 |
| entertainment_newapi_migrations | xiuxian.db | entertainment/migrations.py:391（legacy.entertainment.003） | NewAPI 导入回执 |
| game_event_statistics_events | player.db | game_events/migrations.py:14（game_events.001） | 游戏事件统计幂等日志 |
| impart_pk_feature_migrations | xiuxian.db / player.db / xiuxian_impart.db | impart_pk/migrations.py:105 等 | 虚神界功能迁移标记 |
| impart_closing_enter_operations | xiuxian.db | impart_pk/migrations.py:19（impart_pk.002）；重复定义 transaction_service.py:264/291 | 进入虚神界闭关回执 |
| impart_closing_operations | xiuxian.db | impart_pk/migrations.py:22（impart_pk.002）；重复定义 transaction_service.py:387/447 | 虚神界出关回执 |
| impart_explore_operations | xiuxian.db | impart_pk/migrations.py:25（impart_pk.002）；重复定义 transaction_service.py:707/739 | 虚神界探索回执 |
| impart_training_operations | xiuxian.db | impart_pk/migrations.py:28（impart_pk.002）；重复定义 transaction_service.py:586/620 | 虚神界修炼回执 |
| impart_battle_batch_operations | xiuxian_impart.db | impart_pk/migrations.py:34（impart_pk.004）；重复定义 transaction_service.py:840/902 | 虚神界战斗批次回执 |
| impart_pk_state | player.db | impart_pk/migrations.py:40（impart_pk.003）；重复定义 transaction_service.py:42/820 | 玩家虚神界 PK 次数与胜场 |
| impart_project_members | player.db | impart_pk/migrations.py:43（impart_pk.003）；重复定义 transaction_service.py:47 | 虚神界投影成员 |
| impart_project_meta | player.db | impart_pk/migrations.py:45（impart_pk.003）；重复定义 transaction_service.py:51 | 虚神界投影元数据 |
| impart_project_join_operations | player.db | impart_pk/migrations.py:47（impart_pk.003）；重复定义 transaction_service.py:55 | 投影加入回执 |
| natal_treasure_feature_migrations | xiuxian.db / player.db | natal_treasure/migrations.py:80 | 本命法宝功能迁移标记 |
| natal_reawaken_operations | xiuxian.db | natal_treasure/migrations.py:12（natal_treasure.002）；重复定义 transaction_service.py:684/738 | 本命法宝重铸（再觉醒）回执 |
| natal_training_operations | xiuxian.db | natal_treasure/migrations.py:17（natal_treasure.002）；重复定义 transaction_service.py:39/76 | 本命法宝养成回执 |
| natal_effect_upgrade_operations | xiuxian.db | natal_treasure/migrations.py:21（natal_treasure.002）；重复定义 transaction_service.py:194/228 | 本命法宝效果升阶回执 |
| natal_engraving_operations | xiuxian.db | natal_treasure/migrations.py:25（natal_treasure.002）；重复定义 transaction_service.py:338/375 | 本命法宝铭刻回执 |
| natal_forget_operations | xiuxian.db | natal_treasure/migrations.py:28（natal_treasure.002）；重复定义 transaction_service.py:487/526 | 本命法宝遗忘回执 |
| natal_awaken_operations | player.db | natal_treasure/migrations.py:35（natal_treasure.003）；重复定义 transaction_service.py:903/944 | 本命法宝觉醒回执 |
| puppet_feature_migrations | xiuxian.db | puppet/migrations.py:5（puppet.001）、:28（puppet.003） | 傀儡功能迁移标记 |
| puppet_operations | xiuxian.db | puppet/migrations.py:30（puppet.003）；重复定义 transaction_service.py:49 | 傀儡升级回执 |
| puppet_harvest_operations | xiuxian.db | puppet/migrations.py:36（puppet.003）；重复定义 transaction_service.py:371/412 | 傀儡收获回执 |
| rift_feature_migrations | xiuxian.db | rift/migrations.py:5（rift.001） | 秘境（rift）功能迁移标记 |
| rift_demon_token_battle_operations | xiuxian.db | rift/migrations.py:11（rift.002） | 秘境 demon token 战斗回执 |
| rift | player.db | rift/migrations.py:18（rift.003） | 玩家秘境探索次数 |
| rift_speedup_operations | xiuxian.db | rift/migrations.py:34（rift.004） | 秘境加速回执 |
| rift_world_state | xiuxian.db | rift/migrations.py:54（rift.005） | 秘境世界代际状态 |
| rift_generation_operations | xiuxian.db | rift/migrations.py:60（rift.005） | 秘境刷新回执 |
| rift_termination_operations | xiuxian.db | rift/migrations.py:69（rift.006） | 秘境终止回执 |
| rift_key_event_operations | xiuxian.db | rift/migrations.py:77（rift.007） | 秘境关键事件回执 |
| rift_settlement_operations | xiuxian.db | rift/migrations.py:86（rift.008） | 秘境结算回执 |
| rift_entries | xiuxian.db | rift/migrations.py:101（rift.009） | 玩家秘境进入记录 |
| rift_entry_counts | xiuxian.db | rift/migrations.py:121（rift.009）；重复定义 transaction_service.py:100 | 玩家秘境进入次数 |
| rift_entry_operations | xiuxian.db | rift/migrations.py:125（rift.009）；重复定义 transaction_service.py:104 | 秘境进入回执 |
| tianti_feature_migrations | xiuxian.db | tianti/migrations.py:5（legacy.tianti.001） | 天梯功能迁移标记 |
| tianti_settlement_feature_migrations | xiuxian.db | tianti_settlement/migrations.py:5（tianti_settlement.001） | 天梯结算功能迁移标记 |
| tianti_training_feature_migrations | xiuxian.db / player.db | tianti_training/migrations.py:28（tianti_training.001） | 天梯修炼功能迁移标记 |
| tianti_settlement_operations | player.db | tianti_settlement/migrations.py:11（tianti_settlement.002）；重复定义 tianti/transaction_service.py:162 | 天梯收益结算回执 |
| tianti_info | player.db | tianti_training/migrations.py:5（tianti_training.003）；重复定义 tianti/transaction_service.py:167/275/437/589 | 玩家天梯信息 |
| tianti_stone_training_operations | xiuxian.db | tianti_training/migrations.py:36（tianti_training.002）；重复定义 tianti/transaction_service.py:270/293 | 灵石修炼回执 |
| tianti_breakthrough_operations | player.db | tianti_training/migrations.py:19（tianti_training.004）；重复定义 transaction_service.py:431 | 天梯突破回执 |
| tianti_qiaoxue_operations | player.db | tianti_training/migrations.py:46（tianti_training.005）；重复定义 transaction_service.py:583 | 天梯窍穴回执 |
| tianti_medicine_bath_operations | xiuxian.db | tianti_training/migrations.py:56（tianti_training.006）；重复定义 transaction_service.py:754/789 | 天梯药浴回执 |
| tianti_item_reward_operations | xiuxian.db | tianti_training/migrations.py:64（tianti_training.007）；重复定义 transaction_service.py:958 | 天梯道具奖励回执 |
| training | player.db | tianti_training/migrations.py:73（tianti_training.008） | 玩家修炼进度 |
| training_state_operations | player.db | tianti_training/migrations.py:88（tianti_training.008） | 修炼状态变更快照回执 |
| world_events_feature_migrations | xiuxian.db | world_events/migrations.py:5（world_events.001） | 世界事件功能迁移标记 |
| world_event_state | player.db | world_events/migrations.py:11（world_events.002） | 玩家世界事件状态 |
| demon_attack_settlement_operations | player.db | world_events/migrations.py:39（world_events.002） | 魔修入侵攻击结算回执 |
| demon_claim_operations | xiuxian.db | world_events/migrations.py:54（world_events.003） | 魔修入侵领奖回执 |
| demon_event_lifecycle_operations | player.db | world_events/migrations.py:71（world_events.004） | 魔修入侵事件生命周期回执 |
| demon_wave_refresh_operations | player.db | world_events/migrations.py:79（world_events.005） | 魔修入侵波次刷新回执 |
| spirit_vein_lifecycle_operations | player.db | world_events/migrations.py:87（world_events.006） | 灵脉事件生命周期回执 |
| tower_feature_migrations | xiuxian.db | tower/migrations.py:5（tower.001） | 爬塔功能迁移标记 |
| tower_purchase_operations | xiuxian.db | tower/migrations.py:10（tower.002）；重复定义 transaction_service.py:290 | 爬塔商品购买回执 |
| tower_settlement_operations | xiuxian.db | tower/migrations.py:14（tower.003）；重复定义 transaction_service.py:416 | 爬塔结算回执 |
| tower | player.db | tower/migrations.py:19（tower.004）；重复定义 transaction_service.py:120 | 玩家爬塔进度与积分 |
| tower_state_operations | player.db | tower/migrations.py:33（tower.004）；重复定义 transaction_service.py:129 | 爬塔状态变更快照回执 |

分片解析说明：分片中的 `IF`、`player_data`、`activity` 以及 `boss/schema.py:3`、`impart_pk/statistics_columns.py:4/5/49`、`rift/transaction_service.py:770` 等"表名"是 DDL 解析假阳性（`CREATE TABLE IF NOT EXISTS` 或 ATTACH 别名前缀），不是真实表，本文不单列。`entertainment_newapi_accounts` / `entertainment_newapi_checkin_history` 因表名由常量拼接未被分片识别，本文已补充。

## 各表详解

### A. 活动领域（features/activity）

活动状态表原先位于 `data/activity/activity.db`。`activity_state.001` 在 `xiuxian.db` 建表；`activity_state.002` 只读打开旧库逐行导入（按主键比对，冲突抛错）；`activity_state.003` 到 `.005` 新增回执表与索引。本节所有表 `user_id` 关联 `user_xiuxian.user_id`，`activity_key` 对应活动配置中的活动标识。

#### activity_feature_migrations

迁移标记表（公共模式 2）。定义：`features/activity/migrations.py:8`，`apply_activity`，版本 `legacy.activity.001`。字段：`version TEXT PRIMARY KEY`。

#### activity_user

玩家签到累计状态。定义：`features/activity/migrations.py:13`（activity_state.001）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| sign_days | INTEGER | NOT NULL DEFAULT 0 | 当前连续签到天数（推断） |
| last_sign_date | TEXT | DEFAULT '' | 最近签到日期 |
| total_sign_days | INTEGER | NOT NULL DEFAULT 0 | 累计签到天数；旧库缺列时取 `sign_days` |
| create_time | TEXT | DEFAULT '' | 创建时间 |
| update_time | TEXT | DEFAULT '' | 更新时间 |

索引：`idx_activity_user_sign_rank (sign_days DESC, total_sign_days DESC, last_sign_date ASC, user_id ASC)`（activity_state.005，签到排行榜）。依赖：上游 `user_xiuxian`；下游 `activity_sign_log`、`activity_sign_settlement_operations`。

#### activity_sign_log

签到流水，每次签到一行。定义：`features/activity/migrations.py:14`（activity_state.001）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 流水号 |
| user_id | TEXT | NOT NULL | 玩家 |
| sign_date | TEXT | NOT NULL | 签到日期 |
| day_index | INTEGER | NOT NULL DEFAULT 0 | 本次签到对应的活动第几天（推断） |
| reward | TEXT | DEFAULT '' | 普通签到奖励描述（推断） |
| milestone_reward | TEXT | DEFAULT '' | 里程碑奖励描述（推断） |
| reward_status | TEXT | DEFAULT '' | 奖励发放状态（推断） |
| reward_message | TEXT | DEFAULT '' | 奖励发放回执文本（推断） |
| create_time | TEXT | DEFAULT '' | 创建时间 |
| finish_time | TEXT | DEFAULT '' | 奖励发放完成时间（推断） |

约束：`UNIQUE(user_id, sign_date)`，每日一次。依赖：上游 `activity_user`；下游 `activity_sign_settlement_operations`。

#### activity_collect_inventory

集字活动玩家持有的单字数量。定义：`features/activity/migrations.py:15`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| word_char | TEXT | NOT NULL, PK | 单个字 |
| count | INTEGER | NOT NULL DEFAULT 0 | 持有数量 |
| update_time | TEXT | DEFAULT '' | 更新时间 |

主键 `(activity_key, user_id, word_char)`。依赖：上游 `activity_collect_drop_log`、`activity_collect_pity_state`；下游 `activity_collect_claim`、`activity_collect_synthesis_operations`。

#### activity_collect_claim

集字活动已兑换短语及次数。定义：`features/activity/migrations.py:16`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| phrase | TEXT | NOT NULL, PK | 已兑换短语 |
| count | INTEGER | NOT NULL DEFAULT 0 | 兑换次数 |
| update_time | TEXT | DEFAULT '' | 更新时间 |

主键 `(activity_key, user_id, phrase)`。依赖：上游 `activity_collect_inventory`；下游 `activity_collect_exchange_operations`。

#### activity_collect_drop_log

集字掉落流水。定义：`features/activity/migrations.py:17`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 流水号 |
| activity_key | TEXT | NOT NULL | 活动标识 |
| user_id | TEXT | NOT NULL | 玩家 |
| event_key | TEXT | NOT NULL | 触发掉落的事件标识 |
| word_char | TEXT | NOT NULL | 掉落的字 |
| drop_date | TEXT | DEFAULT '' | 掉落日期 |
| create_time | TEXT | DEFAULT '' | 创建时间 |

索引：`idx_activity_collect_drop_daily (activity_key, user_id, drop_date)`。依赖：上游 `activity_event_operations`（事件去重）；下游 `activity_collect_inventory`。

#### activity_collect_pity_state

集字保底状态。定义：`features/activity/migrations.py:18`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| event_key | TEXT | NOT NULL, PK | 事件标识 |
| miss_count | INTEGER | NOT NULL DEFAULT 0 | 连续未命中次数（推断） |
| update_time | TEXT | DEFAULT '' | 更新时间 |

主键 `(activity_key, user_id, event_key)`。依赖：与 `activity_collect_drop_log` 配合。

#### activity_point_balance

活动积分余额。定义：`features/activity/migrations.py:19`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| points | INTEGER | NOT NULL DEFAULT 0 | 当前可用积分 |
| total_points | INTEGER | NOT NULL DEFAULT 0 | 累计获得积分 |
| update_time | TEXT | DEFAULT '' | 更新时间 |

主键 `(activity_key, user_id)`。依赖：上游 `activity_point_event_log`；下游 `activity_point_purchase`、`activity_point_purchase_operations`。

#### activity_point_event_log

积分变动流水。定义：`features/activity/migrations.py:20`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 流水号 |
| activity_key | TEXT | NOT NULL | 活动标识 |
| user_id | TEXT | NOT NULL | 玩家 |
| event_key | TEXT | NOT NULL | 产生积分的事件 |
| points | INTEGER | NOT NULL DEFAULT 0 | 本次变动积分 |
| record_date | TEXT | DEFAULT '' | 记录日期 |
| create_time | TEXT | DEFAULT '' | 创建时间 |

索引：`idx_activity_point_event_daily (activity_key, user_id, event_key, record_date)`，支持每日限次查询。依赖：下游 `activity_point_balance`。

#### activity_point_purchase

积分商品购买累计次数。定义：`features/activity/migrations.py:21`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| item_key | TEXT | NOT NULL, PK | 商品标识 |
| count | INTEGER | NOT NULL DEFAULT 0 | 已购次数 |
| update_time | TEXT | DEFAULT '' | 更新时间 |

主键 `(activity_key, user_id, item_key)`。依赖：上游 `activity_point_balance`；下游 `activity_point_purchase_operations`。

#### activity_task_progress

活动任务进度与领取标记。定义：`features/activity/migrations.py:22`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| scope_type | TEXT | NOT NULL, PK | 任务范围类型（每日/每周/全活动期，推断） |
| scope_key | TEXT | NOT NULL, PK | 范围实例键（日期或周键，推断） |
| task_key | TEXT | NOT NULL, PK | 任务标识 |
| progress | INTEGER | NOT NULL DEFAULT 0 | 当前进度 |
| target | INTEGER | NOT NULL DEFAULT 1 | 目标值 |
| claimed | INTEGER | NOT NULL DEFAULT 0 | 是否已领取（0/1） |
| claim_time | TEXT | DEFAULT '' | 领取时间 |
| update_time | TEXT | DEFAULT '' | 更新时间 |

主键 `(activity_key, user_id, scope_type, scope_key, task_key)`。依赖：上游 `activity_event_operations`；下游 `activity_task_claim_log`、`activity_task_reward_claim_reservations`。

#### activity_task_claim_log

任务奖励领取流水。定义：`features/activity/migrations.py:23`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 流水号 |
| activity_key | TEXT | NOT NULL | 活动标识 |
| user_id | TEXT | NOT NULL | 玩家 |
| scope_type | TEXT | NOT NULL | 任务范围类型 |
| scope_key | TEXT | NOT NULL | 范围实例键 |
| task_key | TEXT | NOT NULL | 任务标识 |
| reward | TEXT | DEFAULT '' | 奖励描述（推断） |
| create_time | TEXT | DEFAULT '' | 创建时间 |

依赖：上游 `activity_task_progress`。

#### activity_pass_balance

通行证经验与等级。定义：`features/activity/migrations.py:24`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| exp | INTEGER | NOT NULL DEFAULT 0 | 当前等级内经验（推断） |
| total_exp | INTEGER | NOT NULL DEFAULT 0 | 累计经验 |
| level | INTEGER | NOT NULL DEFAULT 0 | 当前通行证等级 |
| update_time | TEXT | DEFAULT '' | 更新时间 |

主键 `(activity_key, user_id)`。依赖：上游 `activity_pass_event_log`；下游 `activity_pass_reward_claim`。

#### activity_pass_event_log

通行证经验流水。定义：`features/activity/migrations.py:25`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 流水号 |
| activity_key | TEXT | NOT NULL | 活动标识 |
| user_id | TEXT | NOT NULL | 玩家 |
| event_key | TEXT | NOT NULL | 事件标识 |
| exp | INTEGER | NOT NULL DEFAULT 0 | 本次获得经验 |
| record_date | TEXT | DEFAULT '' | 记录日期 |
| create_time | TEXT | DEFAULT '' | 创建时间 |

索引：`idx_activity_pass_event_daily (activity_key, user_id, event_key, record_date)`。依赖：下游 `activity_pass_balance`。

#### activity_pass_reward_claim

通行证等级奖励领取记录。定义：`features/activity/migrations.py:26`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| level | INTEGER | NOT NULL, PK | 已领取的等级 |
| create_time | TEXT | DEFAULT '' | 领取时间 |

主键 `(activity_key, user_id, level)`。依赖：上游 `activity_pass_balance`；下游 `activity_pass_reward_claim_operations`。

#### activity_item_inventory

活动专属道具库存。定义：`features/activity/migrations.py:27`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| item_id | TEXT | NOT NULL, PK | 道具标识 |
| count | INTEGER | NOT NULL DEFAULT 0 | 持有数量 |
| update_time | TEXT | DEFAULT '' | 更新时间 |

主键 `(activity_key, user_id, item_id)`。依赖：下游活动奖励发放（推断）。

#### activity_boss_state

活动 BOSS 血量。定义：`features/activity/migrations.py:28`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | PRIMARY KEY | 活动标识 |
| hp_left | INTEGER | NOT NULL | 剩余血量 |
| max_hp | INTEGER | NOT NULL | 最大血量 |
| update_time | TEXT | DEFAULT '' | 更新时间 |

依赖：下游 `activity_boss_damage`、`activity_boss_fight_log`、`activity_boss_settlement_operations`、`activity_boss_milestone`。

#### activity_boss_damage

活动 BOSS 玩家伤害累计。定义：`features/activity/migrations.py:29`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| total_damage | INTEGER | NOT NULL DEFAULT 0 | 累计伤害 |
| update_time | TEXT | DEFAULT '' | 更新时间 |

主键 `(activity_key, user_id)`。索引：`idx_activity_boss_damage_rank (activity_key, total_damage DESC, user_id ASC) WHERE total_damage>0`（activity_state.005）。依赖：下游 `activity_boss_rank_claim`。

#### activity_boss_fight_log

活动 BOSS 战斗流水。定义：`features/activity/migrations.py:30`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 流水号 |
| activity_key | TEXT | NOT NULL | 活动标识 |
| user_id | TEXT | NOT NULL | 玩家 |
| damage | INTEGER | NOT NULL DEFAULT 0 | 本次伤害 |
| fight_date | TEXT | DEFAULT '' | 战斗日期 |
| source | TEXT | DEFAULT '' | 伤害来源（推断） |
| create_time | TEXT | DEFAULT '' | 创建时间 |

索引：`idx_activity_boss_fight_daily (activity_key, user_id, fight_date, source)`。依赖：上游 `activity_boss_settlement_operations`；下游 `activity_boss_damage`。

#### activity_boss_milestone

活动 BOSS 里程碑解锁状态。定义：`features/activity/migrations.py:31`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| milestone_key | TEXT | NOT NULL, PK | 里程碑标识 |
| unlocked_time | TEXT | DEFAULT '' | 解锁时间 |

主键 `(activity_key, milestone_key)`。依赖：上游 `activity_boss_state`；下游 `activity_boss_milestone_claim`。

#### activity_boss_milestone_claim

里程碑奖励领取记录。定义：`features/activity/migrations.py:32`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| milestone_key | TEXT | NOT NULL, PK | 里程碑标识 |
| create_time | TEXT | DEFAULT '' | 领取时间 |

主键 `(activity_key, user_id, milestone_key)`。依赖：上游 `activity_boss_milestone`；下游 `activity_boss_milestone_claim_reservations`。

#### activity_boss_rank_claim

BOSS 排名奖励领取记录。定义：`features/activity/migrations.py:33`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| tier_key | TEXT | NOT NULL, PK | 奖励档位标识 |
| create_time | TEXT | DEFAULT '' | 领取时间 |

主键 `(activity_key, user_id, tier_key)`。依赖：上游 `activity_boss_damage`；下游 `activity_boss_rank_claim_reservations`。

#### activity_stage_claim

阶段奖励领取记录。定义：`features/activity/migrations.py:34`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| stage_key | TEXT | NOT NULL, PK | 阶段标识 |
| reward | TEXT | DEFAULT '' | 奖励描述（推断） |
| create_time | TEXT | DEFAULT '' | 领取时间 |

主键 `(activity_key, user_id, stage_key)`。依赖：下游活动阶段发奖（推断）。

#### activity_rank_claim

排行榜奖励领取记录。定义：`features/activity/migrations.py:35`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| board_key | TEXT | NOT NULL, PK | 排行榜标识 |
| tier_key | TEXT | NOT NULL, PK | 奖励档位标识 |
| reward | TEXT | DEFAULT '' | 奖励描述（推断） |
| create_time | TEXT | DEFAULT '' | 领取时间 |

主键 `(activity_key, user_id, board_key, tier_key)`。依赖：上游活动排行榜数据（如 `activity_user`、`activity_boss_damage`，推断）。

#### activity_sign_settlement_operations

签到结算回执（公共模式 1）。定义：`features/activity/migrations.py:36`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| sign_days | INTEGER | NOT NULL | 结算后的连续签到天数 |
| total_sign_days | INTEGER | NOT NULL | 结算后的累计签到天数 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `activity_user`、`user_xiuxian`；下游 `activity_sign_log`。

#### activity_point_purchase_operations

积分购买回执（公共模式 1）。定义：`features/activity/migrations.py:37`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| quantity | INTEGER | NOT NULL | 购买数量 |
| cost | INTEGER | NOT NULL | 消耗积分 |
| points | INTEGER | NOT NULL | 购买后剩余积分 |
| personal_count | INTEGER | NOT NULL | 该玩家累计购买次数 |
| total_count | INTEGER | NOT NULL | 全服累计购买次数（推断） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `activity_point_balance`、`activity_point_purchase`。

#### activity_collect_exchange_operations

集字兑换回执（公共模式 1）。定义：`features/activity/migrations.py:38`。字段：`operation_id TEXT PRIMARY KEY`、`payload TEXT NOT NULL`、`result_json TEXT NOT NULL`、`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。依赖：上游 `activity_collect_inventory`；下游 `activity_collect_claim`。

#### activity_boss_settlement_operations

活动 BOSS 战斗结算回执（公共模式 1）。定义：`features/activity/migrations.py:39`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| damage | INTEGER | NOT NULL | 本次伤害 |
| hp_left | INTEGER | NOT NULL | 结算后 BOSS 剩余血量 |
| max_hp | INTEGER | NOT NULL | BOSS 最大血量 |
| fight_count | INTEGER | NOT NULL | 结算后玩家战斗次数 |
| inventory | INTEGER | 可空 | 结算后道具库存；旧行可为 NULL |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `activity_boss_state`、`user_xiuxian`（体力）；下游 `activity_boss_damage`、`activity_boss_fight_log`。

#### activity_state_migration_audit

旧活动库导入审计，记录每张表从 `activity.db` 导入的行数。定义：`features/activity/migrations.py:157`（activity_state.002）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| table_name | TEXT | PRIMARY KEY | 被导入的表名 |
| source_rows | INTEGER | NOT NULL | 旧库源行数 |
| applied_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 导入时间 |

依赖：上游 `data/activity/activity.db` 中同名表；下游无。

#### activity_event_operations

活动事件幂等回执，以事件 ID 去重，防止同一玩法事件被重复计入活动进度。定义：`features/activity/migrations.py:170`（activity_state.003）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| event_id | TEXT | PRIMARY KEY | 事件唯一标识 |
| payload_hash | TEXT | NOT NULL | 事件内容哈希，用于识别同 ID 不同内容 |
| created_at | TEXT | NOT NULL | 创建时间 |

依赖：上游各玩法事件；下游 `activity_point_event_log`、`activity_pass_event_log`、`activity_task_progress`、`activity_collect_drop_log`。

#### activity_collect_synthesis_operations

集字合成回执（公共模式 1）。定义：`features/activity/migrations.py:177`（activity_state.004）。字段：`operation_id TEXT PRIMARY KEY`、`payload TEXT NOT NULL`、`result_json TEXT NOT NULL`、`created_at TEXT NOT NULL`。依赖：上游 `activity_collect_inventory`。

#### activity_config_state

活动配置的当前版本与内容快照。`ActivityConfigEventService`（`features/activity/config_event_service.py:32`，"Version activity configuration and replay administrative mutations"）以乐观锁方式更新：`revision` 每次变更递增。定义：`features/activity/config_event_service.py:44`（请求路径 `_ensure_schema` 懒建，无启动迁移）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| state_key | TEXT | PRIMARY KEY | 固定值 `runtime`（`_STATE_KEY`） |
| revision | INTEGER | NOT NULL | 配置版本号 |
| config_json | TEXT | NOT NULL | 规范化后的活动配置 JSON |
| updated_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 更新时间 |

所在库：待确认。`config_repository.py:36` 用注入的 `self.database` 构造服务；`presentation/activity_config.py:27` 默认传入 `CONFIG_DB_PATH = data/activity/activity.db`（旧活动库路径）。依赖：上游 `activity_config.json`；下游 `activity_config_operations` 及读取活动配置的所有活动表。

#### activity_config_operations

活动配置变更回执（公共模式 1）。定义：`features/activity/config_event_service.py:49`（请求路径懒建）。所在库同上：待确认。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 变更请求快照 |
| outcome | TEXT | NOT NULL | 结果状态（`applied/unchanged/duplicate` 等，见 `ActivityConfigMutationResult.succeeded`） |
| revision | INTEGER | NOT NULL | 变更后的配置版本 |
| result_json | TEXT | NOT NULL | 结果 JSON |
| result_text | TEXT | NOT NULL | 面向用户的结果文本 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `activity_config_state`。

#### activity_boss_reward_claim_operations

活动 BOSS 奖励领取的旧回执表，仅在旧库中存在；`activity_reward.009/.011` 的迁移把它和 `activity_boss_milestone_claim` / `activity_boss_rank_claim` 一起导入新表。定义：`features/activity/transaction_service.py:1311`（懒建）。字段（按导入代码读取列）：`operation_id`、`payload`（数组：3 元素为里程碑领取，5 元素为排名领取）、`result_json`、`created_at`；完整 DDL 未在 migrations 中定义，其余列待确认。依赖：下游 `activity_boss_milestone_claim_operations`、`activity_boss_rank_claim_operations`。

### B. 活动奖励领域（features/activity_reward）

本组四对「`*_claim_operations` + `*_reservations`」结构完全同构：回执表保存请求与结果，预留表以 `(activity_key, user_id, 领取对象键)` 为主键，把领取对象绑定到 `operation_id`，防止两个不同操作对同一对象重复发奖。迁移版本 `.005/.007/.009/.011` 负责从旧库导入回执并写入 `legacy-claimed:<sha256>` 哨兵 operation_id（表示旧库中已领取但无回执）。

#### activity_reward_feature_migrations

迁移标记表。定义：`features/activity_reward/migrations.py:8`（activity_reward.001）。字段：`version TEXT PRIMARY KEY`。

#### activity_claim_all_operations

一键领取（任务、通行证、BOSS 里程碑、BOSS 排名）总回执。定义：`features/activity_reward/migrations.py:14`（activity_reward.002）；重复定义 `features/activity/transaction_service.py:1014`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| status | TEXT | NOT NULL | 整体状态 |
| result_json | TEXT | NOT NULL DEFAULT '' | 汇总结果 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| updated_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 更新时间 |

依赖：下游 `activity_claim_all_steps`。

#### activity_claim_all_steps

一键领取的步骤明细，固定四步 `tasks / pass / boss_milestone / boss_rank`。定义：`features/activity_reward/migrations.py:20`（activity_reward.002）；重复定义 `activity/transaction_service.py:1020`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | NOT NULL, PK | 所属操作 |
| step_name | TEXT | NOT NULL, PK | 步骤名 |
| ordinal | INTEGER | NOT NULL | 步骤顺序 |
| status | TEXT | NOT NULL DEFAULT 'pending' | 步骤状态 |
| attempts | INTEGER | NOT NULL DEFAULT 0 | 尝试次数 |
| ok | INTEGER | 可空 | 是否成功 |
| result_text | TEXT | NOT NULL DEFAULT '' | 结果文本 |
| error_text | TEXT | NOT NULL DEFAULT '' | 错误文本 |
| updated_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 更新时间 |

主键 `(operation_id, step_name)`。依赖：上游 `activity_claim_all_operations`；下游四张领取回执表。

#### activity_task_reward_claim_operations

任务奖励领取回执。定义：`features/activity_reward/migrations.py:96`（activity_reward.004）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 旧格式请求数组（user_id, activity_key, tasks, ...） |
| request_json | TEXT | NOT NULL | 规范化请求 JSON |
| result_json | TEXT | NOT NULL DEFAULT '[]' | 每个任务的发奖结果数组 |
| result_status | TEXT | NOT NULL DEFAULT 'started' | 发奖结果状态 |
| status | TEXT | NOT NULL DEFAULT 'started' | 操作状态（`started/applied` 等） |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| updated_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 更新时间 |

依赖：上游 `activity_task_progress`；下游 `activity_task_reward_claim_reservations`。

#### activity_task_reward_claim_reservations

任务奖励领取预留。定义：`features/activity_reward/migrations.py:103`（activity_reward.004）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| scope_type | TEXT | NOT NULL, PK | 任务范围类型 |
| scope_key | TEXT | NOT NULL, PK | 范围实例键 |
| task_key | TEXT | NOT NULL, PK | 任务标识 |
| operation_id | TEXT | NOT NULL | 占用该任务的回执 ID |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

主键 `(activity_key, user_id, scope_type, scope_key, task_key)`；`UNIQUE(operation_id, scope_type, scope_key, task_key)`；索引 `idx_activity_task_claim_reservations_operation (operation_id)`。

#### activity_pass_reward_claim_operations

通行证奖励领取回执。定义：`features/activity_reward/migrations.py:202`（activity_reward.006）。字段与 `activity_task_reward_claim_operations` 完全相同（`operation_id, payload, request_json, result_json DEFAULT '[]', result_status, status, created_at, updated_at`）；`payload` 为 7 元素数组（user_id, activity_key, current_level, levels, stone, items, max_goods_num）。依赖：上游 `activity_pass_balance`、`activity_pass_reward_claim`。

#### activity_pass_reward_claim_reservations

通行证奖励领取预留。定义：`features/activity_reward/migrations.py:209`（activity_reward.006）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| level | INTEGER | NOT NULL, PK | 已领取的通行证等级 |
| operation_id | TEXT | NOT NULL | 占用该等级的回执 ID |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

主键 `(activity_key, user_id, level)`；`UNIQUE(operation_id, level)`；索引 `idx_activity_pass_claim_reservations_operation (operation_id)`。

#### activity_boss_milestone_claim_operations

BOSS 里程碑奖励领取回执。定义：`features/activity_reward/migrations.py:392`（activity_reward.008）。字段同任务领取回执，但 `result_json TEXT NOT NULL DEFAULT '{}'`（对象，含 `names`、`rank`）；`payload` 为 3 元素数组（user_id, activity_key, milestones）。依赖：上游 `activity_boss_milestone`、`activity_boss_milestone_claim`。

#### activity_boss_milestone_claim_reservations

里程碑奖励领取预留。定义：`features/activity_reward/migrations.py:399`（activity_reward.008）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| milestone_key | TEXT | NOT NULL, PK | 里程碑标识 |
| operation_id | TEXT | NOT NULL | 占用该里程碑的回执 ID |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

主键 `(activity_key, user_id, milestone_key)`；`UNIQUE(operation_id, milestone_key)`；索引 `idx_activity_boss_milestone_reservations_operation (operation_id)`。

#### activity_boss_rank_claim_operations

BOSS 排名奖励领取回执。定义：`features/activity_reward/migrations.py:575`（activity_reward.010）。字段同里程碑领取回执；`payload` 为 5 元素数组（user_id, activity_key, rank, tier_key, reward）。依赖：上游 `activity_boss_rank_claim`。

#### activity_boss_rank_claim_reservations

BOSS 排名奖励领取预留。定义：`features/activity_reward/migrations.py:582`（activity_reward.010）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| activity_key | TEXT | NOT NULL, PK | 活动标识 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| tier_key | TEXT | NOT NULL, PK | 奖励档位 |
| operation_id | TEXT | NOT NULL | 占用该档位的回执 ID |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

主键 `(activity_key, user_id, tier_key)`；`UNIQUE(operation_id, tier_key)`；索引 `idx_activity_boss_rank_reservations_operation (operation_id)`。

### C. 论剑（features/arena）

论剑回执表在 `xiuxian.db`；玩家段位表 `arena` 及其快照回执在 `player.db`。`arena` 表由两个迁移共同补齐列：`arena.008`（`apply_arena_daily_reward_player`）与 `arena.009`（`apply_arena_state`），二者都是 `CREATE TABLE IF NOT EXISTS` + 缺列 `ALTER TABLE`，因此最终列集为两者并集。

#### arena_feature_migrations

迁移标记表。定义：`features/arena/migrations.py:6`（arena.001）。字段：`version TEXT PRIMARY KEY`。

#### arena_challenge_purchase_operations

论剑挑战次数购买回执（公共模式 1）。定义：`features/arena/migrations.py:11`（arena.002）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| amount | INTEGER | NOT NULL | 购买次数 |
| cost | INTEGER | NOT NULL | 消耗灵石 |
| stone | INTEGER | NOT NULL | 购买后灵石余额 |
| bought | INTEGER | NOT NULL | 购买后当日已购次数（推断） |
| extra | INTEGER | NOT NULL | 购买后额外挑战次数（推断） |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `user_xiuxian`（stone）；下游 `player_data.arena.daily_challenge_buys / daily_extra_challenges`。

#### arena_purchase_operations

论剑商品购买回执（公共模式 1）。定义：`features/arena/migrations.py:15`（arena.003）；`arena.010`（`apply_arena_purchase_receipt`）追加 `status` 与 `result_json` 两列。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| quantity | INTEGER | NOT NULL | 购买数量 |
| cost | INTEGER | NOT NULL | 消耗货币 |
| honor_points | INTEGER | NOT NULL | 购买后荣誉点余额 |
| purchased | INTEGER | NOT NULL | 购买后该商品累计购买数（推断） |
| inventory | INTEGER | NOT NULL | 购买后背包数量 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| status | TEXT | NOT NULL DEFAULT 'needs_reconcile' | 回执状态；历史行无法区分拒绝与免费成功，故默认 needs_reconcile |
| result_json | TEXT | 可空 | 结果 JSON |

依赖：上游 `user_xiuxian`、`back`；下游 `player_data.arena.weekly_purchases`。

#### arena_challenge_ticket_operations

论剑挑战券使用回执（公共模式 1）。定义：`features/arena/migrations.py:19`（arena.004）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| used_tickets | INTEGER | NOT NULL | 本次使用券数 |
| item_remaining | INTEGER | NOT NULL | 使用后道具剩余 |
| challenges_used | INTEGER | NOT NULL | 使用后当日已用挑战次数 |
| challenges_remaining | INTEGER | NOT NULL | 使用后剩余挑战次数 |
| challenge_cap | INTEGER | NOT NULL | 每日挑战上限 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `back`（挑战券道具）；下游 `player_data.arena.daily_challenges_used`。

#### arena_challenge_settlement_operations

论剑挑战结算回执（公共模式 1）。定义：`features/arena/migrations.py:32`（arena.005）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| challenger_id | TEXT | NOT NULL | 发起挑战的玩家 |
| payload | TEXT | NOT NULL | 请求快照 |
| result_json | TEXT | NOT NULL | 胜负、积分变化等结果 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `player_data.arena`（双方积分）；下游 `arena_season_reward_operations`（赛季荣誉结算，推断）。

#### arena_weekly_rank_reduction_operations

每周段位降分批处理回执（公共模式 4）。定义：`features/arena/migrations.py:37`（arena.006）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| business_week | TEXT | PRIMARY KEY | 业务周键，每周一条 |
| reduce_steps | INTEGER | NOT NULL | 本次降分段数 |
| total | INTEGER | NOT NULL | 目标玩家总数 |
| completed | INTEGER | NOT NULL DEFAULT 0 | 已处理数 |
| changed | INTEGER | NOT NULL DEFAULT 0 | 实际修改数 |
| skipped | INTEGER | NOT NULL DEFAULT 0 | 跳过数 |
| conflicted | INTEGER | NOT NULL DEFAULT 0 | 版本冲突数 |
| status | TEXT | NOT NULL DEFAULT 'running' | 批处理状态 |
| last_error | TEXT | NOT NULL DEFAULT '' | 最近错误 |
| created_at | TEXT | NOT NULL | 创建时间 |
| updated_at | TEXT | NOT NULL | 更新时间 |

依赖：下游 `arena_weekly_rank_reduction_targets`、`arena`。

#### arena_weekly_rank_reduction_targets

周降段目标明细（公共模式 4）。定义：`features/arena/migrations.py:45`（arena.006）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| business_week | TEXT | NOT NULL, PK | 业务周键 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| ordinal | INTEGER | NOT NULL | 处理顺序 |
| previous_score | INTEGER | NOT NULL | 处理前积分 |
| previous_rank | TEXT | NOT NULL | 处理前段位 |
| previous_win_streak | INTEGER | NOT NULL | 处理前连胜 |
| target_score | INTEGER | NOT NULL | 目标积分 |
| target_rank | TEXT | NOT NULL | 目标段位 |
| status | TEXT | NOT NULL DEFAULT 'pending' | 处理状态 |
| error_text | TEXT | NOT NULL DEFAULT '' | 错误文本 |
| updated_at | TEXT | NOT NULL | 更新时间 |

主键 `(business_week, user_id)`。依赖：上游 `arena_weekly_rank_reduction_operations`；下游 `arena`。

#### arena_season_reward_operations

赛季奖励发放回执；每赛季每位玩家只发一次。定义：`features/arena/migrations.py:56`（arena.007）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| season_key | TEXT | NOT NULL, UNIQUE 一部分 | 赛季键 |
| user_id | TEXT | NOT NULL, UNIQUE 一部分 | 玩家 |
| honor | INTEGER | NOT NULL | 发放荣誉（推断） |
| honor_points | INTEGER | NOT NULL | 发放后荣誉点余额 |
| total_honor_earned | INTEGER | NOT NULL | 发放后累计荣誉 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

约束：`UNIQUE(season_key, user_id)`。依赖：上游 `player_data.arena`；下游 `user_xiuxian`。

#### arena

玩家论剑积分、段位与每日/每周计数。定义：`features/arena/migrations.py:66`（arena.008）、`:91`（arena.009）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| score | INTEGER | DEFAULT 1000 | 论剑积分，初始 1000 |
| rank | TEXT | DEFAULT '青铜' | 段位名 |
| honor_points | INTEGER | DEFAULT 0 | 可用荣誉点 |
| total_honor_earned | INTEGER | DEFAULT 0 | 累计获得荣誉 |
| daily_challenges_used | INTEGER | DEFAULT 0 | 当日已用挑战次数 |
| daily_extra_challenges | INTEGER | DEFAULT 0 | 当日额外挑战次数 |
| daily_challenge_buys | INTEGER | DEFAULT 0 | 当日购买次数 |
| last_reset_date | TEXT | DEFAULT '' | 每日计数最近重置日期 |
| last_buy_date | TEXT | DEFAULT '' | 最近购买日期 |
| total_wins | INTEGER | DEFAULT 0 | 累计胜场 |
| total_losses | INTEGER | DEFAULT 0 | 累计负场 |
| last_challenge_time | TEXT | DEFAULT '' | 最近挑战时间 |
| win_streak | INTEGER | DEFAULT 0 | 当前连胜 |
| max_win_streak | INTEGER | DEFAULT 0 | 最高连胜 |
| weekly_purchases | TEXT | DEFAULT NULL | 本周购买记录 JSON |

索引（arena.011，`apply_arena_exact_rank_indexes`，定义在 `features/base/indexed_ranking.py`）：`arena_score_exact_rank_v1`、`arena_score_exact_order_v1`，均为基于 `xiuxian_int_sort_key_compact(COALESCE(score,0))` 的表达式索引，用于精确整数排行。依赖：上游 `user_xiuxian`、各 arena 回执表；下游论剑排行榜、周降段、赛季奖励。

#### arena_state_operations

论剑状态变更快照回执，记录某玩家在某周期（`period_key`）的状态快照。定义：`features/arena/migrations.py:115`（arena.009）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| kind | TEXT | NOT NULL | 快照类型（如每日重置，推断） |
| period_key | TEXT | NOT NULL | 周期键 |
| snapshot | TEXT | NOT NULL | 变更前/后状态 JSON 快照 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `arena`。同构表：`tower_state_operations`、`training_state_operations`。

### D. 世界 BOSS（features/boss）

世界 BOSS 的战斗/购买/惩罚回执在 `xiuxian.db`；玩家投影（`boss`、`boss_limit`、`boss_weekly_purchases`）、全局状态（`world_boss_state`）及管理员批处理回执在 `player.db`（boss.004）。事务以 game_db 为主连接并 `ATTACH ... AS player_data`。旧 `boss_info.json` 由 `presentation/old_boss_info.py` 一次性迁入 `world_boss_state`。活动 BOSS 通过 `ATTACH ... AS activity` 读取 `activity.activity_boss_state`（活动库与 game_db 相同时不加前缀）。

#### boss_feature_migrations

迁移标记表。定义：`features/boss/migrations.py:5`（boss.001）。字段：`version TEXT PRIMARY KEY`。

#### boss_purchase_operations

世界 BOSS 商店购买回执（公共模式 1）。定义：`features/boss/migrations.py:10`（boss.002）；重复定义 `features/boss/transaction_service.py:93`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| quantity | INTEGER | NOT NULL | 购买数量 |
| cost | INTEGER | NOT NULL | 消耗货币 |
| integral | INTEGER | NOT NULL | 购买后 BOSS 积分余额（推断） |
| purchased | INTEGER | NOT NULL | 购买后累计购买数（推断） |
| inventory | INTEGER | NOT NULL | 购买后背包数量 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `user_xiuxian`、`player_data.boss.boss_integral`、`player_data.boss_weekly_purchases`；下游 `back`。

#### world_boss_battle_operations

世界 BOSS 战斗结算回执（公共模式 1）。定义：`features/boss/migrations.py:14`（boss.003）；重复定义 `transaction_service.py:242`、`:495`（后者 `created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| boss_hp | INTEGER | NOT NULL | 结算后 BOSS 血量 |
| stamina | INTEGER | NOT NULL | 结算后体力 |
| battle_count | INTEGER | NOT NULL | 结算后讨伐次数 |
| stone | INTEGER | NOT NULL | 结算后灵石 |
| exp | INTEGER | NOT NULL | 结算后经验 |
| integral | INTEGER | NOT NULL | 结算后累计 BOSS 积分 |
| activity_lines | TEXT | NOT NULL | 活动 BOSS 附带结算的文本行 JSON 数组 |
| created_at | TEXT/TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `user_xiuxian`（体力、灵石、经验）、`player_data.world_boss_state`、`player_data.boss`、`player_data.boss_limit`、`activity.activity_boss_state`；下游 `statistics`（讨伐/击败世界BOSS）、`boss_info` 展示。

#### boss

玩家世界 BOSS 累计投影。定义：`features/boss/migrations.py:20`（boss.004）；重复定义 `transaction_service.py:1269`；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| boss_integral | INTEGER | DEFAULT 0 | 累计 BOSS 积分 |
| boss_stone | INTEGER | DEFAULT 0 | 累计获得灵石 |
| boss_battle_count | INTEGER | DEFAULT 0 | 累计讨伐次数 |

依赖：上游 `world_boss_battle_operations`；下游 BOSS 积分排行、`boss_reward_operations`。

#### boss_limit

玩家每日 BOSS 积分计数（用于每日上限）。定义：`features/boss/migrations.py:29`（boss.004）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| integral | INTEGER | NOT NULL DEFAULT 0 | 当日累计积分 |

索引（boss.008，`apply_boss_exact_rank_indexes`，`features/base/indexed_ranking.py`）：`boss_integral_exact_rank_v1`、`boss_integral_exact_order_v1`，表达式索引，带部分条件 `user_id IS NOT NULL AND TRIM(CAST(user_id AS TEXT))<>''`。依赖：上游 `world_boss_battle_operations`、`world_boss_daily_limit_reset_targets`。

#### boss_weekly_purchases

玩家世界 BOSS 商店周购买记录。定义：`features/boss/migrations.py:35`（boss.004）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| weekly_purchases | TEXT | NOT NULL DEFAULT '{}' | 本周各商品购买次数 JSON |

依赖：上游 `boss_purchase_operations`。

#### world_boss_state

世界 BOSS 全局状态快照（当前 BOSS 列表）。定义：`features/boss/migrations.py:39`（boss.004）、`:107`（boss.007）；重复定义 `transaction_service.py:511`（旧版无 revision 列）、`:699`、`:815`、`:1070`、`presentation/old_boss_info.py:41/57`（旧版三列）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| state_key | TEXT | PRIMARY KEY | 固定值 `global` |
| bosses | TEXT | NOT NULL | BOSS 列表 JSON（`old_boss_info.py` 中 `GLOBAL_BOSS_KEY` 对应数据） |
| updated_at | TEXT | NOT NULL | 更新时间 |
| revision | INTEGER | NOT NULL DEFAULT 0 | 乐观锁版本号 |

依赖：上游 `data/boss_info.json`（旧快照一次性迁入）、`world_boss_full_refresh_operations`、`world_boss_manual_spawn_operations`；下游 `world_boss_battle_operations`、`world_boss_punishment_operations`。

#### statistics

见「公共模式 3」。本领域列由 boss.004 添加：`讨伐世界BOSS`、`击败世界BOSS`（INTEGER DEFAULT 0）。

#### xiuxian_tasks

玩家每日/每周任务周期投影（由 boss.004 顺带建表并补列，权威定义属于 tasks 功能）。定义：`features/boss/migrations.py:51`（boss.004）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| daily_period | TEXT | 可空 | 每日任务周期键 |
| daily_progress | TEXT | 可空 | 每日任务进度 JSON |
| daily_claimed | TEXT | 可空 | 每日已领取记录 JSON |
| weekly_period | TEXT | 可空 | 每周任务周期键 |
| weekly_progress | TEXT | 可空 | 每周任务进度 JSON |
| weekly_claimed | TEXT | 可空 | 每周已领取记录 JSON |

依赖：世界 BOSS 讨伐计入任务进度（推断）；权威功能见 tasks 领域文档。

#### world_boss_manual_spawn_operations

管理员手动刷新世界 BOSS 回执（公共模式 1）。定义：`features/boss/migrations.py:57`（boss.004）；重复定义 `transaction_service.py:709`；库：player.db。字段：`operation_id TEXT PRIMARY KEY`、`payload TEXT NOT NULL`、`result_json TEXT NOT NULL`、`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。依赖：下游 `world_boss_state`。

#### world_boss_daily_limit_reset_operations

每日 BOSS 积分上限重置批处理回执（公共模式 4）。定义：`features/boss/migrations.py:63`（boss.004）；重复定义 `transaction_service.py:1278`；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| business_date | TEXT | PRIMARY KEY | 业务日期 |
| total | INTEGER | NOT NULL | 目标玩家总数 |
| completed | INTEGER | NOT NULL DEFAULT 0 | 已处理数 |
| changed | INTEGER | NOT NULL DEFAULT 0 | 实际修改数 |
| skipped | INTEGER | NOT NULL DEFAULT 0 | 跳过数 |
| status | TEXT | NOT NULL DEFAULT 'running' | 批处理状态 |
| created_at | TEXT | NOT NULL | 创建时间 |
| updated_at | TEXT | NOT NULL | 更新时间 |

依赖：下游 `world_boss_daily_limit_reset_targets`、`boss_limit`。

#### world_boss_daily_limit_reset_targets

每日限额重置目标明细（公共模式 4）。定义：`features/boss/migrations.py:69`（boss.004）；重复定义 `transaction_service.py:1285`；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| business_date | TEXT | NOT NULL, PK | 业务日期 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| status | TEXT | NOT NULL DEFAULT 'pending' | 处理状态 |
| previous_integral | INTEGER | 可空 | 重置前 `boss_limit.integral` |
| previous_stone | INTEGER | 可空 | 重置前 `boss.boss_stone` |
| previous_battle_count | INTEGER | 可空 | 重置前 `boss.boss_battle_count` |
| updated_at | TEXT | NOT NULL | 更新时间 |

主键 `(business_date, user_id)`。依赖：上游 `world_boss_daily_limit_reset_operations`；下游 `boss_limit`、`boss`。

#### world_boss_full_refresh_operations

世界 BOSS 全量刷新回执（公共模式 1）。定义：`features/boss/migrations.py:93`（boss.005，在 game_db）；`apply_boss_player_schema` 末尾链式调用同函数，故 player_db 也有此表；重复定义 `transaction_service.py:825`（`created_at TEXT NOT NULL`）。字段：`operation_id TEXT PRIMARY KEY`、`payload TEXT NOT NULL`、`result_json TEXT NOT NULL`、`created_at`。写入目标库由调用方传入的数据库决定（推断为 player.db 侧）。依赖：下游 `world_boss_state`。

#### world_boss_punishment_operations

世界 BOSS 惩罚结算回执（公共模式 1）。定义：`features/boss/migrations.py:112`（boss.007）；重复定义 `transaction_service.py:1080`。字段：`operation_id TEXT PRIMARY KEY`、`payload TEXT NOT NULL`、`result_json TEXT NOT NULL`、`created_at TEXT NOT NULL`。依赖：上游 `world_boss_state`、`user_xiuxian`。

#### boss_reward_operations

世界 BOSS 奖励领取回执（公共模式 1）。定义：`features/boss/transaction_service.py:1383`（请求路径懒建，无迁移）；库：xiuxian.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求数组（user_id, 快照值..., item_name, item_type, item_bind） |
| exp | INTEGER | NOT NULL | 本次获得经验 |
| stone | INTEGER | NOT NULL | 本次获得灵石 |
| integral | INTEGER | NOT NULL | 本次获得 BOSS 积分 |
| item_quantity | INTEGER | NOT NULL | 本次获得道具数量 |
| total_exp | INTEGER | NOT NULL | 领取后总经验 |
| wallet_stone | INTEGER | NOT NULL | 领取后灵石余额 |
| daily_stone | INTEGER | NOT NULL | 领取后 `boss.boss_stone` |
| daily_integral | INTEGER | NOT NULL | 领取后 `boss_limit.integral` |
| total_integral | INTEGER | NOT NULL | 领取后 `boss.boss_integral` |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `user_xiuxian`、`player_data.boss`、`player_data.boss_limit`；下游 `back`。

### E. 战斗结算（features/combat_settlement）

`combat_settlement.001` 的注释说明：旧版 ATTACH 事务在请求内懒建回执表，该迁移只写入标记以证明功能已加载；真正的表由 `.002`（game_db）与 `.003/.004`（player_db）创建。

#### combat_settlement_feature_migrations

迁移标记表。定义：`features/combat_settlement/migrations.py:7`（combat_settlement.001）。字段：`version TEXT PRIMARY KEY`。

#### map_combat_settlement_operations

地图战斗结算回执（公共模式 1）。定义：`features/combat_settlement/migrations.py:13`（combat_settlement.002）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| stone | INTEGER | NOT NULL | 结算后灵石余额 |
| rewards | TEXT | NOT NULL | 奖励列表 JSON |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `user_xiuxian`；下游 `back`、`economy_log`。

#### map_dao_battle_operations

地图上与道童切磋（dao battle）的回执（公共模式 1）。定义：`features/combat_settlement/migrations.py:21`（combat_settlement.003）；库：player.db。字段：`operation_id TEXT PRIMARY KEY`、`payload TEXT NOT NULL`、`created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`。依赖：下游 `dao_record`。

#### dao_record

玩家切磋胜负统计。定义：`features/combat_settlement/migrations.py:29`（combat_settlement.004）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| total | INTEGER | NOT NULL DEFAULT 0 | 总场次 |
| win | INTEGER | NOT NULL DEFAULT 0 | 胜场 |
| lose | INTEGER | NOT NULL DEFAULT 0 | 负场 |

依赖：上游 `map_dao_battle_operations`。

### F. 秘境副本（features/dungeon）

购买与探索回执在 `xiuxian.db`；组队（teams、invites、team_cd）、会话、玩家秘境进度、重置回执在 `player.db`。`dungeon.005` 与 `dungeon.006` 对组队表给出两版 DDL（后者全部列带 DEFAULT，用于补齐旧库缺列），字段集相同。

#### dungeon_feature_migrations

迁移标记表。定义：`features/dungeon/migrations.py:14`（dungeon.001）。字段：`version TEXT PRIMARY KEY`。

#### dungeon_purchase_operations

秘境商品购买回执（公共模式 1）。定义：`features/dungeon/migrations.py:19`（dungeon.002）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| result_status | TEXT | NOT NULL DEFAULT 'applied' | 回执状态 |
| quantity | INTEGER | NOT NULL DEFAULT 0 | 购买数量 |
| cost | INTEGER | NOT NULL DEFAULT 0 | 消耗货币 |
| stone | INTEGER | NOT NULL DEFAULT 0 | 购买后灵石余额 |
| inventory | INTEGER | NOT NULL DEFAULT 0 | 购买后背包数量 |
| response | TEXT | NOT NULL DEFAULT '' | 玩家可见回复文本 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `user_xiuxian`；下游 `back`。

#### dungeon_session_operations

秘境会话回执（公共模式 1）。定义：`features/dungeon/migrations.py:23`（dungeon.003）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| result_status | TEXT | NOT NULL | 回执状态 |
| dungeon_status | TEXT | NOT NULL | 会话后秘境状态 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `player_dungeon_status`。

#### dungeon_explore_operations

秘境探索多阶段回执：`phase` 记录当前阶段，`prepared_json` 为准备阶段输出，`intent_json` 为结算前输入快照，`result_json` 为结算结果。定义：`features/dungeon/migrations.py:27`（dungeon.004）、`:33`（dungeon.008 追加 `intent_json`）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| request_identity | TEXT | NOT NULL | 请求身份键（玩家与请求内容标识，推断） |
| phase | TEXT | NOT NULL | 当前阶段 |
| prepared_json | TEXT | NOT NULL DEFAULT '{}' | 准备阶段结果 |
| intent_json | TEXT | NOT NULL DEFAULT '{}' | 结算前输入快照 |
| result_status | TEXT | NOT NULL DEFAULT '' | 结算状态 |
| result_json | TEXT | NOT NULL DEFAULT '{}' | 结算结果 |
| current_layer | INTEGER | NOT NULL DEFAULT 0 | 当前层数 |
| dungeon_status | TEXT | NOT NULL DEFAULT '' | 秘境状态 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| updated_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 更新时间 |

依赖：上游 `player_dungeon_status`、`user_xiuxian`；下游 `player_dungeon_status`。

#### dungeon_team_operations

秘境组队操作回执（创建/加入/踢人等，`action` 区分）。定义：`features/dungeon/migrations.py:50`（dungeon.005）、`:75`（dungeon.006）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL DEFAULT '' | 请求快照 |
| result_status | TEXT | NOT NULL DEFAULT '' | 回执状态 |
| team_id | TEXT | NOT NULL DEFAULT '' | 目标队伍 |
| result_json | TEXT | NOT NULL DEFAULT '' / '{}' | 结果 JSON |
| action | TEXT | NOT NULL DEFAULT '' | 操作类型 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `teams`、`team_cd`；下游 `dungeon_team_members`。

#### dungeon_team_invites

秘境组队邀请。定义：`features/dungeon/migrations.py:51`（dungeon.005）、`:94`（dungeon.006）、`:180`（dungeon.010 追加通知路由列）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| invite_id | TEXT | PRIMARY KEY | 邀请 ID |
| team_id | TEXT | NOT NULL | 目标队伍 |
| inviter_id | TEXT | NOT NULL | 邀请人 |
| invitee_id | TEXT | NOT NULL | 被邀请人 |
| group_id | TEXT | NOT NULL | 群号 |
| expires_at | REAL | NOT NULL | 过期时间（Unix 秒） |
| consumed_at | TIMESTAMP | DEFAULT NULL | 被接受/拒绝时间，NULL 表示未处理 |
| status | TEXT | NOT NULL DEFAULT 'pending' | 邀请状态 |
| created_at | REAL | NOT NULL | 创建时间（Unix 秒） |
| resolved_operation_id | TEXT | DEFAULT NULL | 处理该邀请的回执 ID |
| bot_id | TEXT | NOT NULL DEFAULT '' | 发出通知的机器人 ID |
| source_message_id | TEXT | NOT NULL DEFAULT '' | 触发邀请的消息 ID |
| notification_scene | TEXT | NOT NULL DEFAULT '' | 通知场景 |

索引：`idx_dungeon_team_invites_pending (invitee_id, status, expires_at)`；`dungeon_team_invites_expiry_idx (expires_at, invite_id) WHERE status='pending' AND consumed_at IS NULL`。依赖：上游 `teams`、`dungeon_team_operations`。

#### team_cd

玩家入队冷却。定义：`features/dungeon/migrations.py:53`（dungeon.005）、`:121`（dungeon.006）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| join_cd_until | TEXT | DEFAULT '' | 入队冷却截止时间 |
| had_first_join | INTEGER | DEFAULT 0 | 是否已加入过队伍（首次免冷却，推断） |

依赖：上游 `dungeon_team_operations`。

#### teams

秘境队伍投影，以队长行保存队伍信息（`user_id` 为成员，`members` 为成员 JSON 数组）。定义：`features/dungeon/migrations.py:58`（dungeon.006）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| team_id | TEXT | DEFAULT NULL | 队伍 ID |
| team_name | TEXT | DEFAULT NULL | 队伍名 |
| group_id | TEXT | DEFAULT NULL | 群号 |
| leader | TEXT | DEFAULT NULL | 队长 ID |
| members | TEXT | DEFAULT NULL | 成员 ID JSON 数组 |
| create_time | TEXT | DEFAULT NULL | 创建时间 |
| max_members | INTEGER | DEFAULT 4 | 最大人数 |
| description | TEXT | DEFAULT NULL | 描述 |
| version | INTEGER | NOT NULL DEFAULT 0 | 乐观锁版本 |

索引：`dungeon_teams_leader_idx (leader, user_id)`（dungeon.009，仅当存在 `leader` 列）。依赖：下游 `dungeon_team_members`、`dungeon_team_invites`。

#### dungeon_team_exit_operations

秘境退队回执（公共模式 1）。定义：`features/dungeon/migrations.py:131`（dungeon.006）；库：player.db。字段：`operation_id TEXT PRIMARY KEY`、`payload TEXT NOT NULL DEFAULT ''`、`result_json TEXT NOT NULL DEFAULT '{}'`、`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。依赖：上游 `teams`。

#### dungeon_team_members

队伍成员索引投影，由 `teams.members` JSON 展开而来；迁移每次重建（`DELETE` 后 `INSERT ... json_each`）。定义：`features/dungeon/migrations.py:150`（dungeon.009）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| team_id | TEXT | NOT NULL, PK | 队伍 ID（取自 `teams.user_id`） |
| member_id | TEXT | NOT NULL, PK | 成员 ID |
| version | INTEGER | NOT NULL DEFAULT 0 | 来源队伍行的 `version` |

主键 `(team_id, member_id)`；索引 `dungeon_team_members_member_idx (member_id, team_id)`。依赖：上游 `teams`；下游按玩家查队伍。

#### dungeon_global_state

当前秘境的全局状态（每个用户一行，列名沿用旧结构）。定义：`features/dungeon/migrations.py:198`（dungeon.007）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| dungeon_id | TEXT | DEFAULT NULL | 秘境 ID |
| dungeon_name | TEXT | DEFAULT NULL | 秘境名 |
| date | TEXT | DEFAULT NULL | 日期 |
| total_layers | INTEGER | NOT NULL DEFAULT 0 | 总层数 |
| dungeon_type | TEXT | NOT NULL DEFAULT 'explore' | 秘境类型 |
| description | TEXT | NOT NULL DEFAULT '' | 描述 |
| reset_generation | INTEGER | NOT NULL DEFAULT 0 | 最近一次重置的代际号 |
| reset_operation_id | TEXT | NOT NULL DEFAULT '' | 最近一次重置的回执 ID |

依赖：上游 `dungeon_reset_operations`；下游 `player_dungeon_status`、`dungeon_explore_operations`。

#### player_dungeon_status

玩家秘境进度。定义：`features/dungeon/migrations.py:216`（dungeon.007）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| dungeon_id | TEXT | DEFAULT NULL | 秘境 ID |
| dungeon_name | TEXT | DEFAULT NULL | 秘境名 |
| dungeon_status | TEXT | DEFAULT 'not_started' | 状态 |
| current_layer | INTEGER | DEFAULT 0 | 当前层 |
| total_layers | INTEGER | DEFAULT 0 | 总层数 |
| last_reset_date | TEXT | DEFAULT NULL | 最近重置日期 |
| reset_generation | INTEGER | NOT NULL DEFAULT 0 | 最近应用的重置代际号 |
| reset_operation_id | TEXT | NOT NULL DEFAULT '' | 最近应用的重置回执 ID |

依赖：上游 `dungeon_global_state`、`dungeon_explore_operations`、`dungeon_session_operations`。

#### dungeon_reset_operations

秘境重置批处理回执（公共模式 4 单表版）。定义：`features/dungeon/migrations.py:236`（dungeon.007）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| business_date | TEXT | NOT NULL | 业务日期 |
| generation | INTEGER | NOT NULL | 重置代际号 |
| source | TEXT | NOT NULL | 触发来源（默认 `legacy`） |
| dungeon_snapshot | TEXT | NOT NULL | 新秘境快照 JSON |
| result_json | TEXT | NOT NULL | 结果 JSON |
| status | TEXT | NOT NULL | 状态 |
| created_at | TEXT | NOT NULL | 创建时间 |
| updated_at | TEXT | NOT NULL | 更新时间 |

索引：`dungeon_reset_operation_id_uq (operation_id)` UNIQUE；`dungeon_reset_business_date_idx (business_date, generation)`。依赖：上游 `dungeon_config`（秘境配置，推断）；下游 `dungeon_global_state`、`player_dungeon_status`。

### G. 娱乐小游戏（features/entertainment）

全部表在 `xiuxian.db`，由 `features/_legacy_migrated.py` 中的 `legacy.entertainment.001` 到 `.004` 创建。房间与 NewAPI 数据从 `features/entertainment/presentation/mod/data/` 下的旧 JSON 一次性导入，导入后记录迁移回执；若表中已有数据但无回执则抛错，防止重复导入。该模块与 `OperationLedger`（`operation_ledger`）配合记录操作。

#### entertainment_feature_migrations

迁移标记表。定义：`features/entertainment/migrations.py:170`（legacy.entertainment.001）。字段：`version TEXT PRIMARY KEY`。

#### entertainment_game_rooms

小游戏（五子棋 `gomoku`、half_ten、扫雷 `minesweeper`）房间快照，重启后据此恢复对局。定义：`features/entertainment/migrations.py:181`（legacy.entertainment.002）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| game_type | TEXT | NOT NULL, PK | 游戏类型 |
| room_id | TEXT | NOT NULL, PK | 房间 ID |
| status | TEXT | NOT NULL | 房间状态（按游戏类型校验，如 waiting/playing/finished） |
| state_json | TEXT | NOT NULL | 房间完整状态 JSON（按键排序压缩） |
| updated_at | TEXT | NOT NULL | 更新时间 |

主键 `(game_type, room_id)`；索引 `entertainment_game_rooms_status_idx (game_type, status, room_id)`。依赖：上游旧目录 `presentation/mod/data/rooms/*.json`；下游 `entertainment_game_room_migrations`、各游戏模块的房间恢复逻辑。

#### entertainment_game_room_migrations

房间快照导入回执。定义：`features/entertainment/migrations.py:192`（legacy.entertainment.002）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| migration_key | TEXT | PRIMARY KEY | 固定值 `legacy.entertainment.rooms-json-v1` |
| snapshot_sha256 | TEXT | NOT NULL | 导入源目录内容哈希 |
| imported_count | INTEGER | NOT NULL | 导入房间数 |
| ignored_count | INTEGER | NOT NULL | 忽略的无效文件数 |
| snapshot_bytes | INTEGER | NOT NULL | 源文件总字节数 |
| migrated_at | TEXT | NOT NULL | 导入时间 |

#### entertainment_guess_sessions

猜数/猜谜会话。定义：`features/entertainment/migrations.py:222`（legacy.entertainment.004）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| game_type | TEXT | NOT NULL, CHECK IN ('number','puzzle') | 游戏类型 |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| state_json | TEXT | NOT NULL | 会话状态 JSON |
| session_token | TEXT | NOT NULL | 会话令牌，校验回复归属（推断） |
| expires_at | REAL | NOT NULL | 过期时间（Unix 秒） |

主键 `(game_type, user_id)`；索引 `entertainment_guess_sessions_expiry_idx (expires_at)`。

#### entertainment_newapi_accounts

NewAPI 账号绑定。定义：`features/entertainment/migrations.py:374`（legacy.entertainment.003）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| account_id | INTEGER | PRIMARY KEY AUTOINCREMENT | 账号记录 ID |
| user_id | TEXT | NOT NULL | 玩家 |
| position | INTEGER | NOT NULL | 用户内的账号序号（从 1 起） |
| api_user_id | TEXT | NOT NULL | NewAPI 用户 ID（纯数字） |
| mode | TEXT | NOT NULL | 模式（最长 16） |
| secret | TEXT | NOT NULL | 访问令牌（敏感） |
| base_url | TEXT | NOT NULL | 站点地址 |
| label | TEXT | NOT NULL | 备注 |
| auto_checkin | INTEGER | NOT NULL | 是否自动签到（0/1） |
| extra_json | TEXT | NOT NULL DEFAULT '{}' | 旧数据中未识别字段的 JSON |

约束 `UNIQUE(user_id, position)`；索引 `entertainment_newapi_auto_idx (auto_checkin, account_id)`。依赖：上游旧目录 `newapi_bindings/<user_id>.json`；下游自动签到任务。

#### entertainment_newapi_checkin_history

NewAPI 签到历史。定义：`features/entertainment/migrations.py:385`（legacy.entertainment.003）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | NOT NULL, PK | 玩家 |
| position | INTEGER | NOT NULL, PK | 用户内的记录序号 |
| at | TEXT | NOT NULL | 签到时间文本 |
| account_index | INTEGER | NOT NULL | 对应账号序号 |
| api_user_id | TEXT | NOT NULL | NewAPI 用户 ID |
| base_url | TEXT | NOT NULL | 站点地址（规范化） |
| summary | TEXT | NOT NULL | 结果摘要 |
| source | TEXT | NOT NULL | 来源（`manual`/`auto`） |

主键 `(user_id, position)`。依赖：上游旧目录 `newapi_checkin_history/<user_id>.json`。

#### entertainment_newapi_migrations

NewAPI 数据导入回执。定义：`features/entertainment/migrations.py:391`（legacy.entertainment.003）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| migration_key | TEXT | PRIMARY KEY | 固定值 `legacy.entertainment.newapi-json-v1` |
| snapshot_sha256 | TEXT | NOT NULL | 导入源内容哈希 |
| account_files | INTEGER | NOT NULL | 账号源文件数 |
| history_files | INTEGER | NOT NULL | 历史源文件数 |
| account_rows | INTEGER | NOT NULL | 导入账号行数 |
| history_rows | INTEGER | NOT NULL | 导入历史行数 |
| snapshot_bytes | INTEGER | NOT NULL | 源文件总字节数 |
| migrated_at | TEXT | NOT NULL | 导入时间 |

### H. 游戏事件统计（features/game_events）

#### game_event_statistics_events

游戏事件统计的幂等日志：每个 `(event_id, event_key)` 只计一次，`increment` 为当时累加到 `statistics` 的值。定义：`features/game_events/migrations.py:14`（game_events.001）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| event_id | TEXT | NOT NULL, PK | 事件 ID |
| event_key | TEXT | NOT NULL, PK | 统计项键 |
| user_id | TEXT | NOT NULL | 玩家 |
| increment | INTEGER | NOT NULL | 累加值 |
| created_at | TEXT | NOT NULL | 创建时间 |

主键 `(event_id, event_key)`。依赖：下游 `statistics`（`宠物游历领取`、`宠物游历次数`、`宠物游历时长`、`地图委托完成`、`洞府收获`）。

### I. 虚神界（features/impart_pk）

`features/impart_pk/migrations.py` 的注释明确了分库：四张回执表以 game_db 为主连接，战斗批次回执写入 impart_db，投影命令持有的投影表在 player_db。`operations_ready()` 在请求路径只校验表与必需列是否存在，缺失则返回 `schema_missing` 而不执行 DDL。事务中 impart_db 以 `ATTACH ... AS impart_data` 挂载。

#### impart_pk_feature_migrations

迁移标记表。定义：`features/impart_pk/migrations.py:105/114/145/157`；版本：`legacy.impart_pk.001`（game_db）、`impart_pk.002`（game_db）、`impart_pk.003`、`.005`、`.006`（player_db）、`impart_pk.004`（impart_db）。字段：`version TEXT PRIMARY KEY`。

#### impart_closing_enter_operations

进入虚神界闭关回执（公共模式 1）。定义：`features/impart_pk/migrations.py:19`（impart_pk.002）；重复定义 `transaction_service.py:264/291`。字段：`operation_id TEXT PRIMARY KEY`、`payload TEXT NOT NULL`、`result_json TEXT NOT NULL`、`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。依赖：上游 `player_data.statistics`（虚神界闭关次数）；下游 `impart_closing_operations`。

#### impart_closing_operations

虚神界出关结算回执（公共模式 1）。定义：`features/impart_pk/migrations.py:22`（impart_pk.002）；重复定义 `transaction_service.py:387/447`。字段同上。依赖：上游 `player_data.statistics`（闭关时长/修为/祝福时长）、`user_xiuxian`（修为）。

#### impart_explore_operations

虚神界探索回执（公共模式 1）。定义：`features/impart_pk/migrations.py:25`（impart_pk.002）；重复定义 `transaction_service.py:707/739`。字段同上。依赖：上游 `user_xiuxian`、`back`。

#### impart_training_operations

虚神界修炼回执（公共模式 1）。定义：`features/impart_pk/migrations.py:28`（impart_pk.002）；重复定义 `transaction_service.py:586/620`。字段同上。依赖：上游 `user_xiuxian`。

#### impart_battle_batch_operations

虚神界战斗批次回执（公共模式 1）。定义：`features/impart_pk/migrations.py:34`（impart_pk.004）；重复定义 `transaction_service.py:840/902`；库：xiuxian_impart.db。字段同上。依赖：上游 impart_db 中的修为/功法数据（见 impart 领域文档）、`player_data.impart_pk_state`。

#### impart_pk_state

玩家虚神界 PK 次数与胜场。定义：`features/impart_pk/migrations.py:40`（impart_pk.003）；重复定义 `transaction_service.py:42/820`；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| pk_num | INTEGER | NOT NULL DEFAULT 7 | 剩余 PK 次数（初始 7） |
| win_num | INTEGER | NOT NULL DEFAULT 0 | 胜场 |

依赖：上游 `impart_battle_batch_operations`。

#### impart_project_members

虚神界投影成员。定义：`features/impart_pk/migrations.py:43`（impart_pk.003）；重复定义 `transaction_service.py:47`；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| joined_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 加入时间 |

依赖：上游 `impart_project_join_operations`；下游 `statistics`（虚神界投影次数）。

#### impart_project_meta

虚神界投影元数据键值表。定义：`features/impart_pk/migrations.py:45`（impart_pk.003）；重复定义 `transaction_service.py:51`；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| meta_key | TEXT | PRIMARY KEY | 元数据键 |
| meta_value | TEXT | NOT NULL | 元数据值 |

依赖：具体键名待确认。

#### impart_project_join_operations

投影加入回执（公共模式 1）。定义：`features/impart_pk/migrations.py:47`（impart_pk.003）；重复定义 `transaction_service.py:55`；库：player.db。字段：`operation_id TEXT PRIMARY KEY`、`payload TEXT NOT NULL`、`result_json TEXT NOT NULL`、`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。依赖：下游 `impart_project_members`。

### J. 本命法宝（features/natal_treasure）

`features/natal_treasure/migrations.py` 注释：觉醒（awaken）回执直接写 player_db；重铸（reawaken）、养成（training）、效果升阶、铭刻、遗忘在 game_db 事务中挂载 player_db 执行，回执在 game_db。注意回执表没有 `payload/result_json`，而是把随机选择的输入（`choice_seed`、`max_slots`）和输出（`form`、`name`、`effect_type`、`base_value` 等）分列保存，用于重复请求时复现同一随机结果。

#### natal_treasure_feature_migrations

迁移标记表。定义：`features/natal_treasure/migrations.py:80/91/99`；版本 `natal_treasure.001`、`.002`（game_db）、`natal_treasure.003`（player_db）。字段：`version TEXT PRIMARY KEY`。

#### natal_reawaken_operations

本命法宝重铸回执。定义：`features/natal_treasure/migrations.py:12`（natal_treasure.002）；重复定义 `transaction_service.py:684/738`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| scripture_id | INTEGER | NOT NULL | 消耗的功法 ID |
| scripture_cost | INTEGER | NOT NULL | 消耗功法数量 |
| max_slots | INTEGER | NOT NULL | 随机选择时的槽位数上限 |
| choice_seed | INTEGER | NOT NULL | 随机种子 |
| form | INTEGER | NOT NULL | 重铸后的形态 |
| name | TEXT | NOT NULL | 重铸后的法宝名 |
| effect_type | INTEGER | NOT NULL | 效果类型 |
| base_value | REAL | NOT NULL | 效果基础值 |
| scripture_change | INTEGER | NOT NULL | 功法库存变化 |

依赖：上游 `user_xiuxian`、`back`（功法道具）、`player_data` 中的本命法宝状态。

#### natal_training_operations

本命法宝养成回执（可空列表示该次请求未涉及的属性）。定义：`features/natal_treasure/migrations.py:17`（natal_treasure.002）；重复定义 `transaction_service.py:39/76`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | 可空 | 玩家 |
| requested_exp | INTEGER | 可空 | 请求注入的经验 |
| base_cost | INTEGER | 可空 | 基础灵石消耗 |
| growth_rate | REAL | 可空 | 消耗增长率 |
| max_level | INTEGER | 可空 | 等级上限 |
| max_exp_base | INTEGER | 可空 | 升级经验基数 |
| max_exp_growth | INTEGER | 可空 | 升级经验增长 |
| exp_added | INTEGER | 可空 | 实际注入经验 |
| stone_cost | INTEGER | 可空 | 实际灵石消耗 |
| level | INTEGER | 可空 | 养成后等级 |
| exp | INTEGER | 可空 | 养成后经验 |
| max_exp | INTEGER | 可空 | 当前等级所需经验 |

依赖：上游 `user_xiuxian`（stone）。

#### natal_effect_upgrade_operations

本命法宝效果升阶回执。定义：`features/natal_treasure/migrations.py:21`（natal_treasure.002）；重复定义 `transaction_service.py:194/228`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | 可空 | 玩家 |
| scripture_id | INTEGER | 可空 | 消耗的功法 ID |
| scripture_cost | INTEGER | 可空 | 消耗数量 |
| max_slots | INTEGER | 可空 | 随机选择槽位上限 |
| max_effect_level | INTEGER | 可空 | 效果等级上限 |
| choice_seed | INTEGER | 可空 | 随机种子 |
| slot | INTEGER | 可空 | 被升阶的槽位 |
| effect_type | INTEGER | 可空 | 效果类型 |
| level | INTEGER | 可空 | 升阶后等级 |

依赖：上游 `user_xiuxian`、`back`。

#### natal_engraving_operations

本命法宝铭刻回执。定义：`features/natal_treasure/migrations.py:25`（natal_treasure.002）；重复定义 `transaction_service.py:338/375`。字段：`operation_id TEXT PRIMARY KEY`、`user_id TEXT`、`scripture_id INTEGER`、`scripture_cost INTEGER`、`max_slots INTEGER`、`choice_seed INTEGER`、`slot INTEGER`、`effect_type INTEGER`、`base_value REAL`（均可空，含义同上两表）。依赖：上游 `user_xiuxian`、`back`。

#### natal_forget_operations

本命法宝遗忘回执。定义：`features/natal_treasure/migrations.py:28`（natal_treasure.002）；重复定义 `transaction_service.py:487/526`。字段：`operation_id TEXT PRIMARY KEY`、`user_id TEXT`、`effect_type INTEGER`（被遗忘效果类型）、`scripture_id INTEGER`、`scripture_cost INTEGER`、`max_slots INTEGER`、`slot INTEGER`（被遗忘槽位）、`effect_level INTEGER`（被遗忘效果等级）、`scripture_change INTEGER`。依赖：上游 `user_xiuxian`、`back`。

#### natal_awaken_operations

本命法宝觉醒回执。定义：`features/natal_treasure/migrations.py:35`（natal_treasure.003）；重复定义 `transaction_service.py:903/944`；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| max_slots | INTEGER | NOT NULL | 随机选择槽位上限 |
| choice_seed | INTEGER | NOT NULL | 随机种子 |
| form | INTEGER | NOT NULL | 觉醒形态 |
| name | TEXT | NOT NULL | 法宝名 |
| effect_type | INTEGER | NOT NULL | 效果类型 |
| base_value | REAL | NOT NULL | 效果基础值 |

依赖：上游 `user_xiuxian`；下游本命法宝状态表（natal_treasure 领域）。

### K. 傀儡（features/puppet）

傀儡状态列 `puppet_status` 由 `puppet.002` 追加到 `xiuxian.db` 的 `user_xiuxian`；两张回执表在 game_db 事务中挂载 `player_data`。

#### puppet_feature_migrations

迁移标记表。定义：`features/puppet/migrations.py:5/28`（puppet.001、puppet.003）。字段：`version TEXT PRIMARY KEY`。

#### puppet_operations

傀儡升级回执。定义：`features/puppet/migrations.py:30`（puppet.003）；重复定义 `transaction_service.py:49`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| action | TEXT | NOT NULL | 操作类型 |
| previous_level | INTEGER | NOT NULL | 升级前等级 |
| current_level | INTEGER | NOT NULL | 升级后等级 |
| stone_cost | INTEGER | NOT NULL | 灵石消耗 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `user_xiuxian`（stone、puppet_status）。

#### puppet_harvest_operations

傀儡收获回执。定义：`features/puppet/migrations.py:36`（puppet.003）；重复定义 `transaction_service.py:371/412`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| payload | TEXT | NOT NULL | 请求快照 |
| rewards_json | TEXT | NOT NULL | 收获奖励 JSON |
| stone_cost | INTEGER | NOT NULL | 灵石消耗 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `user_xiuxian`；下游 `back`。

### L. 秘境 rift（features/rift）

除 `rift` 表（player.db，rift.003）外全部在 `xiuxian.db`。`rift/transaction_service.py:770` 以 `self._operation_table` 动态建表，对应 `rift_key_event_operations`。

#### rift_feature_migrations

迁移标记表。定义：`features/rift/migrations.py:5`（rift.001）。字段：`version TEXT PRIMARY KEY`。

#### rift_demon_token_battle_operations

秘境 demon token 战斗回执（公共模式 1）。定义：`features/rift/migrations.py:11`（rift.002）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| explore_count | INTEGER | NOT NULL | 结算后探索次数 |
| message | TEXT | NOT NULL | 玩家可见结果文本 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `player_data.rift`、`statistics`（秘境打怪/次数/rift_combat）。

#### rift

玩家秘境探索次数。定义：`features/rift/migrations.py:18`（rift.003）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| explore_count | INTEGER | DEFAULT 0 | 累计探索次数 |

依赖：上游各 rift 回执表。

#### rift_speedup_operations

秘境加速回执（公共模式 1）。定义：`features/rift/migrations.py:34`（rift.004）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| new_time | INTEGER | NOT NULL | 加速后的剩余时间 |
| rift_data | TEXT | NOT NULL DEFAULT '{}' | 加速后的秘境数据 JSON |
| create_time | TEXT | 可空 | 秘境开始时间 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `user_cd`（冷却）、`rift_entries`。

#### rift_world_state

秘境世界代际状态（每个 `rift_key` 一行）。定义：`features/rift/migrations.py:54`（rift.005）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| rift_key | TEXT | PRIMARY KEY | 秘境键 |
| generation_id | TEXT | NOT NULL | 当前代际 ID |
| rift_data | TEXT | NOT NULL | 秘境数据 JSON |
| participants | TEXT | NOT NULL | 参与者 JSON 数组 |
| revision | INTEGER | NOT NULL | 乐观锁版本 |
| updated_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 更新时间 |

依赖：上游 `rift_generation_operations`；下游 `rift_entries`、`rift_termination_operations`。

#### rift_generation_operations

秘境刷新（新代际）回执。定义：`features/rift/migrations.py:60`（rift.005）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| rift_key | TEXT | NOT NULL | 秘境键 |
| generation_id | TEXT | NOT NULL | 新代际 ID |
| rift_data | TEXT | NOT NULL | 新秘境数据 JSON |
| revision | INTEGER | NOT NULL | 写入时的版本号 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：下游 `rift_world_state`。

#### rift_termination_operations

秘境终止回执（公共模式 1）。定义：`features/rift/migrations.py:69`（rift.006）。字段：`operation_id TEXT PRIMARY KEY`、`payload TEXT NOT NULL`、`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。依赖：上游 `rift_world_state`、`rift_entries`。

#### rift_key_event_operations

秘境关键事件回执。定义：`features/rift/migrations.py:77`（rift.007）；重复定义 `transaction_service.py:770`。字段同 `rift_demon_token_battle_operations`。依赖：上游 `rift_entries`、`user_cd`。

#### rift_settlement_operations

秘境结算回执。定义：`features/rift/migrations.py:86`（rift.008）。字段同上，`message TEXT NOT NULL DEFAULT ''`。依赖：上游 `rift_entries`、`user_xiuxian`。

#### rift_entries

玩家秘境进入记录。定义：`features/rift/migrations.py:101`（rift.009）。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| rift_key | TEXT | NOT NULL DEFAULT '' | 秘境键 |
| rift_data | TEXT | NOT NULL DEFAULT '{}' | 进入时的秘境数据 JSON |
| status | TEXT | NOT NULL DEFAULT 'active' | 进入状态 |
| duration | INTEGER | NOT NULL DEFAULT 0 | 持续时长（秒） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 进入时间 |
| generation_id | TEXT | NOT NULL DEFAULT '' | 进入时的世界代际 ID |

依赖：上游 `rift_world_state`、`rift_entry_operations`；下游各 rift 结算回执。

#### rift_entry_counts

玩家秘境进入次数。定义：`features/rift/migrations.py:121`（rift.009）；重复定义 `transaction_service.py:100`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| entry_count | INTEGER | NOT NULL DEFAULT 0 | 累计进入次数 |

#### rift_entry_operations

秘境进入回执。定义：`features/rift/migrations.py:125`（rift.009）；重复定义 `transaction_service.py:104`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| entry_count | INTEGER | NOT NULL | 进入后累计次数 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| generation_id | TEXT | NOT NULL DEFAULT '' | 进入时的世界代际 ID |
| rift_data | TEXT | NOT NULL DEFAULT '{}' | 进入时的秘境数据 JSON |
| global_revision | INTEGER | NOT NULL DEFAULT 0 | 进入时的 `rift_world_state.revision` |

依赖：上游 `rift_world_state`；下游 `rift_entries`、`rift_entry_counts`。

### M. 天梯与修炼（features/tianti、tianti_settlement、tianti_training）

`tianti_info`、结算/突破/窍穴回执在 `player.db`（直接以 player_db 为主连接，或以 game_db 为主连接并写 `player_data.tianti_info`）；灵石修炼、药浴、道具奖励回执在 `xiuxian.db`。`tianti_info` 的业务列全部为 TEXT，列表/字典值以 JSON 字符串存储（`settle` 中对 list/dict 做 `json.dumps`）。

#### tianti_feature_migrations

迁移标记表。定义：`features/tianti/migrations.py:5`（legacy.tianti.001）。字段：`version TEXT PRIMARY KEY`。

#### tianti_settlement_feature_migrations

迁移标记表。定义：`features/tianti_settlement/migrations.py:5`（tianti_settlement.001）。字段：`version TEXT PRIMARY KEY`。

#### tianti_training_feature_migrations

迁移标记表。定义：`features/tianti_training/migrations.py:28`（tianti_training.001）；每个应用该迁移的库各一张。字段：`version TEXT PRIMARY KEY`。

#### tianti_settlement_operations

天梯离线收益结算回执：`TiantiSettlementService.settle` 读取 `tianti_info`，按经过时间结算收益并写回。定义：`features/tianti_settlement/migrations.py:11`（tianti_settlement.002）；重复定义 `features/tianti/transaction_service.py:162`；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| sect_level | INTEGER | NOT NULL | 结算时的仙府等级（`sect_fairyland_level`） |
| result_status | TEXT | NOT NULL | 结算明细中的 status |
| detail_json | TEXT | NOT NULL | 结算明细 JSON |
| created_at | TEXT/TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `tianti_info`、仙府等级；下游 `tianti_info`。

#### tianti_info

玩家天梯信息。定义：`features/tianti_training/migrations.py:5`（tianti_training.003）；重复定义 `features/tianti/transaction_service.py:167/275/437/589`；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| tianti_level | TEXT | 可空 | 天梯等级 |
| tianti_hp | TEXT | 可空 | 天梯血量 |
| last_settle_time | TEXT | 可空 | 上次结算时间 |
| medicine_last_time | TEXT | 可空 | 上次药浴时间 |
| medicine_end_time | TEXT | 可空 | 药浴效果结束时间 |
| medicine_effect | TEXT | 可空 | 当前药浴效果 |
| medicine_name | TEXT | 可空 | 当前药浴名称 |
| opened_qiaoxue | TEXT | 可空 | 已开启窍穴（JSON） |
| opened_qiaoxue_detail | TEXT | 可空 | 已开启窍穴明细（JSON） |
| qiaoxue_stage_opened | TEXT | 可空 | 已开启的窍穴阶段（JSON） |

依赖：上游全部天梯回执表；下游天梯属性计算。

#### tianti_stone_training_operations

灵石修炼（灵石换天梯血量）回执。定义：`features/tianti_training/migrations.py:36`（tianti_training.002）；重复定义 `features/tianti/transaction_service.py:270/293`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| requested_stone | INTEGER | NOT NULL | 请求投入灵石 |
| stone_cost | INTEGER | NOT NULL | 实际消耗灵石 |
| hp_gain | INTEGER | NOT NULL | 获得天梯血量 |
| new_hp | INTEGER | NOT NULL | 修炼后天梯血量 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `user_xiuxian`（stone）；下游 `player_data.tianti_info`。

#### tianti_breakthrough_operations

天梯突破回执。定义：`features/tianti_training/migrations.py:19`（tianti_training.004）；重复定义 `transaction_service.py:431`；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| cultivation_rank | INTEGER | NOT NULL | 突破时的境界排名值 |
| roll_success | INTEGER | NOT NULL | 随机判定是否成功 |
| old_level | TEXT | NOT NULL | 突破前等级 |
| new_level | TEXT | NOT NULL | 突破后等级 |
| hp_cost | INTEGER | NOT NULL | 消耗天梯血量 |
| new_hp | INTEGER | NOT NULL | 突破后天梯血量 |
| success | INTEGER | NOT NULL | 最终是否成功 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `user_xiuxian`（境界）；下游 `tianti_info`。

#### tianti_qiaoxue_operations

天梯窍穴开启回执。定义：`features/tianti_training/migrations.py:46`（tianti_training.005）；重复定义 `transaction_service.py:583`；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| roll | INTEGER | NOT NULL | 随机结果 |
| qiaoxue_json | TEXT | NOT NULL | 开启的窍穴数据 JSON |
| hp_cost | INTEGER | NOT NULL | 消耗天梯血量 |
| new_hp | INTEGER | NOT NULL | 开启后天梯血量 |
| opened_count | INTEGER | NOT NULL | 开启后已开启窍穴数 |
| unlock_limit | INTEGER | NOT NULL | 当前解锁上限 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：下游 `tianti_info`。

#### tianti_medicine_bath_operations

天梯药浴回执。定义：`features/tianti_training/migrations.py:56`（tianti_training.006）；重复定义 `transaction_service.py:754/789`。字段：`operation_id TEXT PRIMARY KEY`、`user_id TEXT NOT NULL`、`request_json TEXT NOT NULL`、`result_json TEXT NOT NULL`、`created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`。依赖：上游 `back`（药材）；下游 `player_data.tianti_info`。

#### tianti_item_reward_operations

天梯道具奖励回执。定义：`features/tianti_training/migrations.py:64`（tianti_training.007）；重复定义 `transaction_service.py:958`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| item_id | INTEGER | NOT NULL | 道具 ID |
| quantity | INTEGER | NOT NULL | 发放数量 |
| minutes | INTEGER | NOT NULL | 关联的时长（分钟，推断） |
| detail_json | TEXT | NOT NULL | 结果明细 JSON |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：下游 `back`。

#### training

玩家修炼进度（由 tianti_training.008 建表；`training.002/006/007` 等版本亦在 player_db，权威定义属 training 功能）。定义：`features/tianti_training/migrations.py:73`（tianti_training.008）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| progress | INTEGER | DEFAULT 0 | 当前修炼进度 |
| last_time | TEXT | DEFAULT NULL | 上次修炼时间 |
| points | INTEGER | DEFAULT 0 | 修炼点数 |
| completed | INTEGER | DEFAULT 0 | 已完成次数 |
| max_progress | INTEGER | DEFAULT 0 | 进度上限 |
| last_event | TEXT | DEFAULT '' | 最近事件 |
| weekly_purchases | TEXT | DEFAULT NULL | 本周购买记录 JSON |

索引（`features/base/indexed_ranking.py`）：`training_completed_exact_rank_v1`、`training_points_exact_rank_v1`，部分索引条件 `user_id IS NOT NULL AND TRIM(CAST(user_id AS TEXT))<>''`。依赖：上游 `training_state_operations`。

#### training_state_operations

修炼状态变更快照回执，结构同 `arena_state_operations`。定义：`features/tianti_training/migrations.py:88`（tianti_training.008）；库：player.db。字段：`operation_id TEXT PRIMARY KEY`、`user_id TEXT NOT NULL`、`kind TEXT NOT NULL`、`period_key TEXT NOT NULL`、`snapshot TEXT NOT NULL`、`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。依赖：上游 `training`。

### N. 世界事件（features/world_events）

玩家事件状态与生命周期回执在 `player.db`（world_events.002/004/005/006/007）；领奖回执 `demon_claim_operations` 在 `xiuxian.db`（world_events.003）。

#### world_events_feature_migrations

迁移标记表。定义：`features/world_events/migrations.py:5`（world_events.001）。字段：`version TEXT PRIMARY KEY`。

#### world_event_state

玩家当前世界事件状态。定义：`features/world_events/migrations.py:11`（world_events.002）；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| active | INTEGER | 可空 | 是否有进行中事件 |
| status | TEXT | 可空 | 事件状态 |
| event_id | TEXT | 可空 | 事件 ID |
| event_type | TEXT | 可空 | 事件类型 |
| name | TEXT | 可空 | 事件名 |
| period | TEXT | 可空 | 事件周期键 |
| manual | INTEGER | 可空 | 是否手动触发 |
| bosses | TEXT | 可空 | 事件 BOSS 列表 JSON |
| participants | TEXT | 可空 | 参与者 JSON |
| claimed | TEXT | 可空 | 已领取奖励记录 JSON |
| started_at | TEXT | 可空 | 开始时间 |
| ends_at | TEXT | 可空 | 结束时间 |
| last_result | TEXT | 可空 | 最近一次结算结果 JSON |

依赖：上游 `demon_event_lifecycle_operations`、`demon_wave_refresh_operations`、`spirit_vein_lifecycle_operations`、`demon_attack_settlement_operations`；下游 `demon_claim_operations`。

#### demon_attack_settlement_operations

魔修入侵攻击结算回执（公共模式 1）。定义：`features/world_events/migrations.py:39`（world_events.002）；库：player.db。字段：`operation_id TEXT PRIMARY KEY`、`payload TEXT NOT NULL`、`result_json TEXT NOT NULL`、`created_at TEXT NOT NULL`。依赖：上游 `world_event_state`；下游 `statistics`（魔修入侵参与/伤害/击退）。

#### demon_claim_operations

魔修入侵领奖回执。定义：`features/world_events/migrations.py:54`（world_events.003）；库：xiuxian.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| stone | INTEGER | NOT NULL DEFAULT 0 | 本次获得灵石 |
| exp | INTEGER | NOT NULL DEFAULT 0 | 本次获得经验 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `player_data.world_event_state`；下游 `user_xiuxian`、`statistics`（魔修入侵领奖）。

#### demon_event_lifecycle_operations

魔修入侵事件生命周期（开始/结束）回执。定义：`features/world_events/migrations.py:71`（world_events.004）；库：player.db。字段同 `demon_attack_settlement_operations`。依赖：下游 `world_event_state`。

#### demon_wave_refresh_operations

魔修入侵波次刷新回执。定义：`features/world_events/migrations.py:79`（world_events.005）；库：player.db。字段同上。依赖：下游 `world_event_state.bosses`。

#### spirit_vein_lifecycle_operations

灵脉事件生命周期回执。定义：`features/world_events/migrations.py:87`（world_events.006）；库：player.db。字段同上。依赖：下游 `world_event_state`。

### O. 爬塔（features/tower）

购买与结算回执在 `xiuxian.db`；玩家进度 `tower` 与快照回执在 `player.db`（tower.004）。

#### tower_feature_migrations

迁移标记表。定义：`features/tower/migrations.py:5`（tower.001）。字段：`version TEXT PRIMARY KEY`。

#### tower_purchase_operations

爬塔商品购买回执（公共模式 1）。定义：`features/tower/migrations.py:10`（tower.002）；重复定义 `transaction_service.py:290`。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求快照 |
| quantity | INTEGER | NOT NULL | 购买数量 |
| cost | INTEGER | NOT NULL | 消耗货币 |
| score | INTEGER | NOT NULL | 购买后爬塔积分 |
| purchased | INTEGER | NOT NULL | 购买后累计购买数（推断） |
| inventory | INTEGER | NOT NULL | 购买后背包数量 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

依赖：上游 `user_xiuxian`、`player_data.tower`；下游 `back`。

#### tower_settlement_operations

爬塔结算回执（公共模式 1）。定义：`features/tower/migrations.py:14`（tower.003）；重复定义 `transaction_service.py:416`。字段：`operation_id TEXT PRIMARY KEY`、`payload TEXT NOT NULL`、`result_json TEXT NOT NULL`、`created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`。依赖：上游 `player_data.tower`、`user_xiuxian`。

#### tower

玩家爬塔进度与积分。定义：`features/tower/migrations.py:19`（tower.004）；重复定义 `transaction_service.py:120`；库：player.db。

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| current_floor | INTEGER | DEFAULT 0 | 当前层 |
| max_floor | INTEGER | DEFAULT 0 | 历史最高层 |
| score | INTEGER | DEFAULT 0 | 爬塔积分 |
| weekly_purchases | TEXT | DEFAULT NULL | 本周购买记录 JSON |

依赖：上游 `tower_settlement_operations`；下游爬塔排行榜。

#### tower_state_operations

爬塔状态变更快照回执，结构同 `arena_state_operations`。定义：`features/tower/migrations.py:33`（tower.004）；重复定义 `transaction_service.py:129`；库：player.db。字段：`operation_id TEXT PRIMARY KEY`、`user_id TEXT NOT NULL`、`kind TEXT NOT NULL`、`period_key TEXT NOT NULL`、`snapshot TEXT NOT NULL`、`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。依赖：上游 `tower`。

## 本领域依赖关系图

```mermaid
flowchart TB
  subgraph common[公共账本 xiuxian.db]
    OL[operation_ledger / operation_audit]
    EL[economy_log / economy_operations]
    UX[user_xiuxian]
    BACK[back 背包]
    UCD[user_cd]
  end

  subgraph arena[论剑]
    A_OPS[arena_*_operations]
    A[arena]
    A_RED[arena_weekly_rank_reduction_*]
    A_STATE[arena_state_operations]
  end

  subgraph boss[世界 BOSS]
    B_OPS[boss_purchase/world_boss_battle/world_boss_punishment/boss_reward_operations]
    B[boss / boss_limit / boss_weekly_purchases]
    B_STATE[world_boss_state]
    B_RESET[world_boss_daily_limit_reset_*]
    B_ADMIN[world_boss_manual_spawn / full_refresh_operations]
  end

  subgraph activity[活动]
    ACT_CFG[activity_config_state / activity_config_operations]
    ACT_ST[activity_user / activity_sign_log]
    ACT_COL[activity_collect_*]
    ACT_PT[activity_point_*]
    ACT_TASK[activity_task_*]
    ACT_PASS[activity_pass_*]
    ACT_BOSS[activity_boss_state / damage / fight_log / milestone]
    ACT_OPS[activity_*_operations]
    ACT_RS[activity_*_claim_operations / _reservations]
    ACT_CLAIM[activity_stage_claim / activity_rank_claim / activity_boss_rank_claim]
  end

  subgraph dungeon[秘境副本]
    D_OPS[dungeon_purchase / dungeon_explore_operations]
    D_TEAM[teams / dungeon_team_members / dungeon_team_invites / team_cd]
    D_ST[player_dungeon_status / dungeon_global_state]
    D_RESET[dungeon_reset_operations]
  end

  subgraph rift[秘境 rift]
    R_WORLD[rift_world_state / rift_generation_operations]
    R_ENT[rift_entries / rift_entry_counts / rift_entry_operations]
    R_OPS[rift_*_operations]
    R[rift]
  end

  subgraph pk[虚神界 / 本命法宝 / 傀儡]
    PK_OPS[impart_*_operations]
    PK_ST[impart_pk_state / impart_project_*]
    NT_OPS[natal_*_operations]
    P_OPS[puppet_operations / puppet_harvest_operations]
  end

  subgraph tianti[天梯 / 修炼 / 爬塔]
    T_OPS[tianti_*_operations]
    T_INFO[tianti_info]
    TR[training / training_state_operations]
    TW[tower / tower_state_operations]
    TW_OPS[tower_purchase / tower_settlement_operations]
  end

  subgraph we[世界事件]
    WE_ST[world_event_state]
    WE_OPS[demon_*_operations / spirit_vein_lifecycle_operations]
  end

  subgraph misc[其他]
    CS[map_combat_settlement / map_dao_battle_operations]
    DAO[dao_record]
    ENT[entertainment_*]
    GE[game_event_statistics_events]
  end

  subgraph pstat[玩家投影 player.db]
    STAT[statistics]
    TASKS[xiuxian_tasks]
  end

  OL --> A_OPS & B_OPS & ACT_OPS & ACT_RS & D_OPS & R_OPS & R_ENT & PK_OPS & NT_OPS & P_OPS & T_OPS & TW_OPS & WE_OPS & CS & ENT
  UX --> A_OPS & B_OPS & ACT_OPS & D_OPS & R_OPS & PK_OPS & NT_OPS & P_OPS & T_OPS & TW_OPS & WE_OPS & CS
  BACK --> A_OPS & B_OPS & ACT_OPS & D_OPS & PK_OPS & NT_OPS & P_OPS & T_OPS & TW_OPS
  A_OPS --> A
  A_STATE --> A
  A_RED --> A
  B_OPS --> B
  B_OPS --> B_STATE
  B_STATE --> B_OPS
  B_ADMIN --> B_STATE
  B_RESET --> B
  ACT_CFG -.配置.-> ACT_ST & ACT_COL & ACT_PT & ACT_TASK & ACT_PASS & ACT_BOSS
  ACT_OPS --> ACT_ST & ACT_COL & ACT_PT & ACT_TASK & ACT_PASS & ACT_BOSS
  ACT_RS --> ACT_CLAIM
  ACT_BOSS --> ACT_CLAIM
  D_OPS --> D_ST
  D_RESET --> D_ST
  D_TEAM --> D_TEAM
  R_WORLD --> R_ENT
  R_ENT --> R_OPS
  R_OPS --> R
  PK_OPS --> PK_ST
  T_OPS --> T_INFO
  T_INFO --> T_OPS
  TW_OPS --> TW
  TW_STATE[tower_state_operations] --> TW
  WE_OPS --> WE_ST
  WE_ST --> WE_OPS
  CS --> DAO
  GE --> STAT
  B_OPS --> STAT
  WE_OPS --> STAT
  R_OPS --> STAT
  PK_OPS --> STAT
  B_OPS --> TASKS
```

说明：图中 `-->` 表示写入或因果依赖，`-.->` 表示配置依赖；`OL` 为公共幂等/审计账本，所有回执表均依赖它，为避免连线过密仅画一条汇总线。跨库边（如 `A_OPS --> A`）在代码中通过 ATTACH 单事务或协调器分步提交实现。
