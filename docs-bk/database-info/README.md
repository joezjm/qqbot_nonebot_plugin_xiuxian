# 修仙插件数据库总览（database-info）

本目录是对 `nonebot_plugin_xiuxian_2` 全部 SQLite 数据库、表、字段及依赖关系的完整梳理。
文档由脚本抽取全项目 997 条 `CREATE TABLE` 语句（542 个表名，去重并剔除 DDL 解析假阳性后 522 张真实表）后逐表标注生成。

## 1. 分册索引

| 分册 | 内容 | 表数 |
|---|---|---|
| [00-framework.md](00-framework.md) | 基础设施与迁移框架 | 公共表 12 张（含 5 库各一份的 schema_migrations） |
| [01-core.md](01-core.md) | 核心玩法：base、sect、buff、sign_in、work、tasks、title、training、lunhui、past_life、status、info | 165 |
| [02-economy-trade.md](02-economy-trade.md) | 经济与交易：bank、trade、auction、dufang、stone_gift、admin、admin_asset、compensation、package_reward、accessory_package | 105 |
| [03-combat.md](03-combat.md) | 战斗与活动：arena、boss、tower、tianti*、impart_pk、puppet、natal_treasure、rift、dungeon、world_events、game_events、activity*、entertainment | 144 |
| [04-items-world.md](04-items-world.md) | 物品与世界：back、pet、map、fusion、mixelixir、void_realm、illusion、interactive、daily_fortune、simulator、dongfu、impart | 108 |
| [05-legacy-compat.md](05-legacy-compat.md) | compatibility/legacy_* 层：156 张表的权威定义映射与列差异 | 156 |
| [06-mysql-migration-plan.md](06-mysql-migration-plan.md) | SQLite → MySQL 迁移方案（目标形态、分层改造清单、四个硬骨头、分阶段路线） | — |
| [09-code-refactor-plan.md](09-code-refactor-plan.md) | SQLite → MySQL 项目代码整改技术方案（待确认）：决策、步骤、迁移工具、验收、风险 |
| [08-table-relations.md](08-table-relations.md) | 主表关系图、单次写操作/跨库/批处理/奖励领取的数据流转图 | — |
| [07-schema-consolidation.md](07-schema-consolidation.md) | MySQL 专业表设计重新评估：操作基础设施收敛、实体边界、唯一性、分阶段优化与 DDL 风险 | — |

阅读顺序建议：先看 `00-framework.md` 了解分库规则、迁移框架与公共表，再按领域查对应分册；排查线上表结构问题时对照 `05-legacy-compat.md` 的列差异。

## 2. 数据库文件一览

路径由 `paths.py` 解析：优先 `config.xiuxian_data_dir`，其次环境变量 `XIUXIAN_DATA_DIR`，默认 `<cwd>/data/xiuxian`。`DatabaseCatalog.KEYS` 登记了 5 个库。

| 库文件 | catalog key | 表数（本目录统计） | 主要内容 |
|---|---|---|---|
| `xiuxian.db` | `game_db` | 403 | 核心游戏库：用户、宗门、背包、Buff、CD、经济日志、操作回执、绝大部分玩法表与 `*_operations` 回执表 |
| `player.db` | `player_db` | 86 | 玩家维度状态：修炼、副本进度、天梯、境界、Boss 周状态、地图状态、统计宽表等 |
| `trade.db` | `trade_db` | 11 | 鬼市订单、拍卖上传等交易表 |
| `xiuxian_impart.db` | `impart_db` | 8 | 虚神界 `xiuxian_impart`、传承卡、水晶抽奖/合成/分解、虚神界对战批次回执 |
| `message.db` | `message_db` | 2 | 消息存档、用户昵称等 |
| 跨库（同一张表在多个库中各建一份） | - | 12 | `operation_ledger`/`operation_audit`/`domain_outbox`/`schema_migrations` 在 5 个库各一份；`training`、`statistics`、`world_boss_full_refresh_operations` 等同时存在于 player.db 与 xiuxian.db |

另有 `<data>/activity/activity.db`（活动配置服务旧库）与 `<data>/config.json`（非数据库），详见 `00-framework.md` 与 `03-combat.md`。

## 3. 全局依赖关系

### 3.1 核心枢纽表

- `user_xiuxian`（xiuxian.db）：所有以 `user_id` 为键的表的事实外键目标，保存灵石 `stone`、修为 `exp`、境界 `level`、宗门 `sect_id` 等核心字段。
- `back` / `BuffInfo` / `sects` / `user_cd`（xiuxian.db）：背包、Buff、宗门、CD 四张核心表，与 `user_xiuxian` 一起构成基础校验表集（`config/main.py:274-300`）。
- `operation_ledger` + `operation_audit`（5 库各一份）：全插件统一的幂等与审计枢纽，各功能的 `*_operations` 回执表都是它的领域侧补充。
- `economy_log` / `economy_operations`（xiuxian.db）：全仓经济流水与转账幂等回执，所有增减灵石的功能都应写入。
- `domain_outbox`：跨库/对外投递（如 QQ 消息）的 outbox，配合 `CrossDatabaseCoordinator` 逐步提交与 `needs_reconcile` 对账。
- `statistics`（player.db）：跨功能共享的宽表，buff/base/past_life/rift/impart/mixelixir 等功能动态加列。

### 3.2 跨库交互方式

| 方式 | 机制 | 典型场景 |
|---|---|---|
| ATTACH DATABASE 单事务 | `AttachedDatabaseUnitOfWork` / `uow.attach_database`，SQL 中以 `player_data.xxx`、`game_data.xxx` 别名访问 | trade.db 与 xiuxian.db 之间的灵石交互、饰品包 `player_accessory`、legacy 事务 |
| 逐步提交 + 对账 | `CrossDatabaseCoordinator`：失败不回滚已提交步骤，标记 `needs_reconcile` 交 `ReconcileService` | outbox 投影、QQ 消息发送 |
| 只读投影 | `readonly.py` 只读连接 | 兼容层读取、Web 控制台 |

### 3.3 跨库依赖总图

```mermaid
flowchart LR
  subgraph G[xiuxian.db]
    UX[user_xiuxian] --- BACK[back] --- BUFF[BuffInfo] --- SECTS[sects]
    OL[operation_ledger / operation_audit] --- OB[domain_outbox]
    EL[economy_log / economy_operations]
    OPS[各功能 *_operations 回执表]
  end
  subgraph P[player.db]
    ST[statistics 宽表] --- TR[training / tower / arena / dungeon 进度] --- BS[boss / world_event_state]
  end
  subgraph T[trade.db]
  end
  subgraph I[xiuxian_impart.db]
    XI[xiuxian_impart] --- IC[impart_cards] --- IBO[impart_battle_batch_operations]
  end
  subgraph M[message.db]
    MSG[messages / user_nicknames]
  end
  OPS --> OL
  OPS --> EL
  TR -->|ATTACH 读用户灵石/背包| UX
  TR --> ST
  BS -->|ATTACH| UX
  XI -->|ATTACH 读 user_xiuxian| UX
  IBO --> OL
  MSG -.->|昵称映射| UX
  OB -.->|投影/投递| M
```

表级依赖图见各分册末尾的 mermaid 图；`operation_ledger`、`economy_log` 等公共表字段见 `00-framework.md` 第 5 节。

## 4. 全量表目录（按库分组）

列「定义位置」给出权威迁移版本或文件；「分册」指向该表的字段说明。同一表出现在多个分册时在「另见」列出。

### 4.1 xiuxian.db（403 张）

| 表名 | 所在库 | 定义位置（权威） | 用途 | 分册 | 另见 |
|---|---|---|---|---|---|
| `accessory_package_operations` | xiuxian.db | features/accessory_package/migrations.py（accessory_package.001） | 饰品礼包开启操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `accessory_transaction_operations` | xiuxian.db | features/back/migrations.py:48（back.017） | 饰品升级/分解/词缀锁/快捷佩戴的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `activity_boss_damage` | xiuxian.db | activity/migrations.py:29（activity_state.001） | 活动 BOSS 玩家伤害累计 | [03-combat.md](03-combat.md) |  |
| `activity_boss_fight_log` | xiuxian.db | activity/migrations.py:30（activity_state.001） | 活动 BOSS 战斗流水 | [03-combat.md](03-combat.md) |  |
| `activity_boss_milestone` | xiuxian.db | activity/migrations.py:31（activity_state.001） | 活动 BOSS 里程碑解锁 | [03-combat.md](03-combat.md) |  |
| `activity_boss_milestone_claim` | xiuxian.db | activity/migrations.py:32（activity_state.001） | 里程碑奖励领取记录 | [03-combat.md](03-combat.md) |  |
| `activity_boss_milestone_claim_operations` | xiuxian.db | activity_reward/migrations.py:392（activity_reward.008） | 里程碑奖励领取回执 | [03-combat.md](03-combat.md) |  |
| `activity_boss_milestone_claim_reservations` | xiuxian.db | activity_reward/migrations.py:399（activity_reward.008） | 里程碑奖励领取预留 | [03-combat.md](03-combat.md) |  |
| `activity_boss_rank_claim` | xiuxian.db | activity/migrations.py:33（activity_state.001） | BOSS 排名奖励领取记录 | [03-combat.md](03-combat.md) |  |
| `activity_boss_rank_claim_operations` | xiuxian.db | activity_reward/migrations.py:575（activity_reward.010） | BOSS 排名奖励领取回执 | [03-combat.md](03-combat.md) |  |
| `activity_boss_rank_claim_reservations` | xiuxian.db | activity_reward/migrations.py:582（activity_reward.010） | BOSS 排名奖励领取预留 | [03-combat.md](03-combat.md) |  |
| `activity_boss_reward_claim_operations` | xiuxian.db | activity/transaction_service.py:1311（请求路径懒建） | 活动 BOSS 奖励领取旧回执（现仅作导入源） | [03-combat.md](03-combat.md) |  |
| `activity_boss_settlement_operations` | xiuxian.db | activity/migrations.py:39（activity_state.001） | 活动 BOSS 战斗结算回执 | [03-combat.md](03-combat.md) |  |
| `activity_boss_state` | xiuxian.db | activity/migrations.py:28（activity_state.001） | 活动 BOSS 血量 | [03-combat.md](03-combat.md) |  |
| `activity_claim_all_operations` | xiuxian.db | activity_reward/migrations.py:14（activity_reward.002）；重复定义 activity/transaction_service.py:1014 | 一键领取回执 | [03-combat.md](03-combat.md) |  |
| `activity_claim_all_steps` | xiuxian.db | activity_reward/migrations.py:20（activity_reward.002）；重复定义 activity/transaction_service.py:1020 | 一键领取步骤明细 | [03-combat.md](03-combat.md) |  |
| `activity_collect_claim` | xiuxian.db | activity/migrations.py:16（activity_state.001） | 集字短语兑换记录 | [03-combat.md](03-combat.md) |  |
| `activity_collect_drop_log` | xiuxian.db | activity/migrations.py:17（activity_state.001） | 集字掉落流水 | [03-combat.md](03-combat.md) |  |
| `activity_collect_exchange_operations` | xiuxian.db | activity/migrations.py:38（activity_state.001） | 集字兑换回执 | [03-combat.md](03-combat.md) |  |
| `activity_collect_inventory` | xiuxian.db | activity/migrations.py:15（activity_state.001） | 集字活动单字库存 | [03-combat.md](03-combat.md) |  |
| `activity_collect_pity_state` | xiuxian.db | activity/migrations.py:18（activity_state.001） | 集字保底状态 | [03-combat.md](03-combat.md) |  |
| `activity_collect_synthesis_operations` | xiuxian.db | activity/migrations.py:177（activity_state.004） | 集字合成回执 | [03-combat.md](03-combat.md) |  |
| `activity_event_operations` | xiuxian.db | activity/migrations.py:170（activity_state.003） | 活动事件幂等回执 | [03-combat.md](03-combat.md) |  |
| `activity_feature_migrations` | xiuxian.db | activity/migrations.py `apply_activity`（legacy.activity.001） | 活动功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `activity_item_inventory` | xiuxian.db | activity/migrations.py:27（activity_state.001） | 活动道具库存 | [03-combat.md](03-combat.md) |  |
| `activity_pass_balance` | xiuxian.db | activity/migrations.py:24（activity_state.001） | 通行证经验与等级 | [03-combat.md](03-combat.md) |  |
| `activity_pass_event_log` | xiuxian.db | activity/migrations.py:25（activity_state.001） | 通行证经验流水 | [03-combat.md](03-combat.md) |  |
| `activity_pass_reward_claim` | xiuxian.db | activity/migrations.py:26（activity_state.001） | 通行证等级奖励领取记录 | [03-combat.md](03-combat.md) |  |
| `activity_pass_reward_claim_operations` | xiuxian.db | activity_reward/migrations.py:202（activity_reward.006） | 通行证奖励领取回执 | [03-combat.md](03-combat.md) |  |
| `activity_pass_reward_claim_reservations` | xiuxian.db | activity_reward/migrations.py:209（activity_reward.006） | 通行证奖励领取预留 | [03-combat.md](03-combat.md) |  |
| `activity_point_balance` | xiuxian.db | activity/migrations.py:19（activity_state.001） | 活动积分余额 | [03-combat.md](03-combat.md) |  |
| `activity_point_event_log` | xiuxian.db | activity/migrations.py:20（activity_state.001） | 积分变动流水 | [03-combat.md](03-combat.md) |  |
| `activity_point_purchase` | xiuxian.db | activity/migrations.py:21（activity_state.001） | 积分商品购买计数 | [03-combat.md](03-combat.md) |  |
| `activity_point_purchase_operations` | xiuxian.db | activity/migrations.py:37（activity_state.001） | 积分购买回执 | [03-combat.md](03-combat.md) |  |
| `activity_rank_claim` | xiuxian.db | activity/migrations.py:35（activity_state.001） | 排行榜奖励领取记录 | [03-combat.md](03-combat.md) |  |
| `activity_reward_feature_migrations` | xiuxian.db | activity_reward/migrations.py:8（activity_reward.001） | 活动奖励功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `activity_sign_log` | xiuxian.db | activity/migrations.py:14（activity_state.001） | 签到流水 | [03-combat.md](03-combat.md) |  |
| `activity_sign_settlement_operations` | xiuxian.db | activity/migrations.py:36（activity_state.001） | 签到结算回执 | [03-combat.md](03-combat.md) |  |
| `activity_stage_claim` | xiuxian.db | activity/migrations.py:34（activity_state.001） | 阶段奖励领取记录 | [03-combat.md](03-combat.md) |  |
| `activity_state_migration_audit` | xiuxian.db | activity/migrations.py:157（activity_state.002） | 旧活动库导入审计 | [03-combat.md](03-combat.md) |  |
| `activity_task_claim_log` | xiuxian.db | activity/migrations.py:23（activity_state.001） | 任务奖励领取流水 | [03-combat.md](03-combat.md) |  |
| `activity_task_progress` | xiuxian.db | activity/migrations.py:22（activity_state.001） | 活动任务进度 | [03-combat.md](03-combat.md) |  |
| `activity_task_reward_claim_operations` | xiuxian.db | activity_reward/migrations.py:96（activity_reward.004） | 任务奖励领取回执 | [03-combat.md](03-combat.md) |  |
| `activity_task_reward_claim_reservations` | xiuxian.db | activity_reward/migrations.py:103（activity_reward.004） | 任务奖励领取预留 | [03-combat.md](03-combat.md) |  |
| `activity_user` | xiuxian.db | activity/migrations.py:13（activity_state.001） | 玩家签到状态 | [03-combat.md](03-combat.md) |  |
| `admin_accessory_batch_operations` | xiuxian.db | features/admin_asset/migrations.py:134 | 饰品批量操作主表 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_accessory_batch_progress` | xiuxian.db | features/admin_asset/migrations.py:145 | 饰品批量操作逐玩家进度 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_accessory_batch_targets` | xiuxian.db | features/admin_asset/migrations.py:152 | 饰品批量操作目标清单 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_accessory_operations` | xiuxian.db | features/admin_asset/migrations.py:126 | 管理员饰品操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_asset_feature_migrations` | xiuxian.db | features/admin_asset/migrations.py:5 | 资产后台迁移版本记录 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_blackhouse_imports` | xiuxian.db | features/admin/migrations.py:439（legacy.admin.007） | 小黑屋旧数据导入去重 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_blackhouse_status_operations` | xiuxian.db | features/admin/migrations.py:434（legacy.admin.007） | 小黑屋加入/移出回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_blackhouse_users` | xiuxian.db | features/admin/migrations.py:429（legacy.admin.007） | 小黑屋名单 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_exp_adjustment_operations` | xiuxian.db | features/admin_asset/migrations.py:67 | 管理员调整修为的回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_exp_batch_adjustment_operations` | xiuxian.db | features/admin_asset/migrations.py:76 | 修为批量调整回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_feature_migrations` | xiuxian.db | features/admin/migrations.py:10（legacy.admin.001，推断） | 管理后台功能迁移版本记录 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_id_swap_operations` | xiuxian.db | features/admin/migrations.py:22（legacy.admin.004） | 两个 QQ 互换操作主表 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_id_update_operations` | xiuxian.db | features/admin/migrations.py:51（legacy.admin.006） | QQ 变更操作主表 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_impart_stone_batch_operations` | xiuxian.db | features/admin_asset/migrations.py:167 | 传功灵石批量调整主表 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_impart_stone_batch_progress` | xiuxian.db | features/admin_asset/migrations.py:178 | 传功灵石批量调整逐玩家进度 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_impart_stone_batch_targets` | xiuxian.db | features/admin_asset/migrations.py:185 | 传功灵石批量调整目标清单 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_impart_stone_operations` | xiuxian.db | features/admin_asset/migrations.py:117 | 管理员调整传功灵石的回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_item_batch_grant_operations` | xiuxian.db | features/admin_asset/migrations.py:200 | 批量发放物品操作主表 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_item_batch_grant_progress` | xiuxian.db | features/admin_asset/migrations.py:206 | 批量发放物品逐玩家进度 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_item_batch_operations` | xiuxian.db | features/admin_asset/migrations.py:211 | 物品批量操作主表 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_item_batch_targets` | xiuxian.db | features/admin_asset/migrations.py:221 | 物品批量操作目标清单 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_item_destroy_operations` | xiuxian.db | features/admin_asset/migrations.py:85 | 管理员销毁物品的回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_item_grant_operations` | xiuxian.db | features/admin_asset/migrations.py:94 | 管理员发放物品的回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_level_change_operations` | xiuxian.db | features/admin_asset/migrations.py:104 | 管理员调整境界的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_player_status_batch_reset_operations` | xiuxian.db | features/admin/migrations.py:251（legacy.admin.002） | 批量状态重置操作主表 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_player_status_batch_reset_progress` | xiuxian.db | features/admin/migrations.py:267（legacy.admin.002） | 批量状态重置逐玩家进度 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_player_status_batch_reset_targets` | xiuxian.db | features/admin/migrations.py:273（legacy.admin.002） | 批量状态重置目标清单 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_player_status_reset_operations` | xiuxian.db | features/admin/migrations.py:246（legacy.admin.001，推断） | 单玩家状态重置回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_qqid_batch_entries` | xiuxian.db | features/admin/migrations.py:86（legacy.admin.008） | 批次逐条目处理状态 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_qqid_batch_requests` | xiuxian.db | features/admin/migrations.py:82（legacy.admin.008） | 批次请求幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_qqid_batches` | xiuxian.db | features/admin/migrations.py:71（legacy.admin.008） | QQ 批量变更批次 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_root_change_operations` | xiuxian.db | features/admin_asset/migrations.py:109 | 管理员调整灵根的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_stone_adjustment_operations` | xiuxian.db | features/admin_asset/migrations.py:11 | 管理员调整灵石的回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_stone_batch_operations` | xiuxian.db | features/admin_asset/migrations.py:34 | 灵石批量调整主表 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_stone_batch_progress` | xiuxian.db | features/admin_asset/migrations.py:51 | 灵石批量调整逐玩家进度 | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_training_reset_operations` | xiuxian.db | training.004 | 管理员重置修炼回执 | [01-core.md](01-core.md) |  |
| `admin_training_reset_targets` | xiuxian.db | training.004 | 管理员重置目标 | [01-core.md](01-core.md) |  |
| `alchemy_operations` | xiuxian.db | features/back/migrations.py:56（back.002） | 炼丹物品使用的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `apprentice_leave_operations` | xiuxian.db | transaction_service.py:2094（仅此处定义） | 徒弟叛离回执 | [01-core.md](01-core.md) |  |
| `arena_challenge_purchase_operations` | xiuxian.db | arena/migrations.py:11（arena.002） | 论剑挑战次数购买回执 | [03-combat.md](03-combat.md) |  |
| `arena_challenge_settlement_operations` | xiuxian.db | arena/migrations.py:32（arena.005） | 论剑挑战结算回执 | [03-combat.md](03-combat.md) |  |
| `arena_challenge_ticket_operations` | xiuxian.db | arena/migrations.py:19（arena.004） | 论剑挑战券使用回执 | [03-combat.md](03-combat.md) |  |
| `arena_feature_migrations` | xiuxian.db | arena/migrations.py:6（arena.001） | 论剑功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `arena_purchase_operations` | xiuxian.db | arena/migrations.py:15（arena.003；arena.010 补列） | 论剑商品购买回执 | [03-combat.md](03-combat.md) |  |
| `arena_season_reward_operations` | xiuxian.db | arena/migrations.py:56（arena.007） | 赛季奖励发放回执 | [03-combat.md](03-combat.md) |  |
| `auction_bid_operations` | xiuxian.db | features/auction/migrations.py（auction.005） | 玩家出价操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `auction_feature_migrations` | xiuxian.db | features/auction/migrations.py（auction.001） | 拍卖功能迁移版本记录 | [02-economy-trade.md](02-economy-trade.md) |  |
| `auction_pending_claim_operations` | xiuxian.db | features/auction/migrations.py（auction.009） | 待领取物品领取操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `auction_pending_items` | xiuxian.db | features/auction/migrations.py（auction.009） | 拍卖待领取物品 | [02-economy-trade.md](02-economy-trade.md) |  |
| `auction_queue_operations` | xiuxian.db | features/auction/migrations.py（auction.003） | 玩家报名拍卖操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `auction_session_operations` | xiuxian.db | features/auction/migrations.py（auction.001） | 开拍/结拍操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `auction_sessions` | xiuxian.db | features/auction/migrations.py（auction.001/002） | 拍卖场次 | [02-economy-trade.md](02-economy-trade.md) |  |
| `auction_settlement_operations` | xiuxian.db | features/trade/trade_repository.py:1859 | 拍卖结算回执（按拍卖 ID 幂等） | [02-economy-trade.md](02-economy-trade.md) |  |
| `back` | xiuxian.db | game_storage.py:299 | 背包 | [01-core.md](01-core.md) |  |
| `back_feature_migrations` | xiuxian.db | features/back/migrations.py:5（back.001） | 背包功能旧版迁移版本标记表 | [04-items-world.md](04-items-world.md) |  |
| `back_item_use_operations` | xiuxian.db | features/back/migrations.py:39（back.016） | 通用物品使用的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `backpack_repair_tasks` | xiuxian.db | features/back/migrations.py:11（back.014） | 背包批量修复任务进度与结果 | [04-items-world.md](04-items-world.md) |  |
| `bank_account_legacy_migration_audit` | xiuxian.db | features/bank/migrations.py（bank.003/004） | 旧钱庄数据迁移审计 | [02-economy-trade.md](02-economy-trade.md) |  |
| `bank_account_operations` | xiuxian.db | features/bank/migrations.py（bank.002） | 钱庄账户变动回执（含本金与利息） | [02-economy-trade.md](02-economy-trade.md) |  |
| `bank_accounts` | xiuxian.db | features/bank/migrations.py（bank.002） | 玩家钱庄存款账户 | [02-economy-trade.md](02-economy-trade.md) |  |
| `bank_deposit_operations` | xiuxian.db | features/bank/transaction_service.py（运行时兜底建表） | 钱庄存入操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `bank_feature_migrations` | xiuxian.db | features/bank/migrations.py（bank.001） | 钱庄功能迁移版本记录 | [02-economy-trade.md](02-economy-trade.md) |  |
| `bank_withdrawal_operations` | xiuxian.db | features/bank/transaction_service.py（运行时兜底建表） | 钱庄取出操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `base_feature_migrations` | xiuxian.db | base.001 features/base/migrations.py:5 | base 领域迁移版本 | [01-core.md](01-core.md) |  |
| `batch_pet_egg_use_operations` | xiuxian.db | features/back/migrations.py:30（back.015） | 批量使用宠物蛋的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `beg_daily_reward_operations` | xiuxian.db | beg.001 features/beg/repository.py:40 | 乞讨每日奖励回执 | [01-core.md](01-core.md) |  |
| `beg_feature_migrations` | xiuxian.db | beg.001 | beg 领域迁移版本 | [01-core.md](01-core.md) |  |
| `blessed_flag_replace_operations` | xiuxian.db | features/back/migrations.py:151（back.012） | 福地标记替换的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `blessed_spot_operations` | xiuxian.db | buff.014 features/buff/operation_schema.py:15 | 福地操作回执 | [01-core.md](01-core.md) |  |
| `boss_feature_migrations` | xiuxian.db | boss/migrations.py:5（boss.001） | 世界 BOSS 功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `boss_purchase_operations` | xiuxian.db | boss/migrations.py:10（boss.002）；重复定义 boss/transaction_service.py:93 | 世界 BOSS 商品购买回执 | [03-combat.md](03-combat.md) |  |
| `boss_reward_operations` | xiuxian.db | boss/transaction_service.py:1383（请求路径懒建，无迁移） | 世界 BOSS 奖励领取回执 | [03-combat.md](03-combat.md) |  |
| `breakthrough_rate_item_operations` | xiuxian.db | features/back/migrations.py:122（back.009） | 突破率物品使用的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `buff_feature_migrations` | xiuxian.db | buff.001 | buff 领域迁移版本 | [01-core.md](01-core.md) |  |
| `buffinfo` | xiuxian.db | game_storage.py:307 | 玩家 Buff | [01-core.md](01-core.md) |  |
| `closing_enter_operations` | xiuxian.db | buff.012 | 进入闭关回执 | [01-core.md](01-core.md) |  |
| `closing_settlement_operations` | xiuxian.db | buff.008 | 闭关结算回执 | [01-core.md](01-core.md) |  |
| `combat_settlement_feature_migrations` | xiuxian.db | combat_settlement/migrations.py:7（combat_settlement.001） | 战斗结算功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `compensation_definition_operations` | xiuxian.db | features/compensation/migrations.py:218（legacy.compensation.005） | 补偿定义增删改操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `compensation_definition_revisions` | xiuxian.db | features/compensation/migrations.py:209（legacy.compensation.005） | 补偿定义版本号 | [02-economy-trade.md](02-economy-trade.md) |  |
| `compensation_definitions` | xiuxian.db | features/compensation/migrations.py:213（legacy.compensation.005） | 补偿定义（JSON） | [02-economy-trade.md](02-economy-trade.md) |  |
| `compensation_feature_migrations` | xiuxian.db | features/compensation/migrations.py:12（legacy.compensation.001，推断） | 补偿功能迁移版本记录 | [02-economy-trade.md](02-economy-trade.md) |  |
| `compensation_legacy_migrations` | xiuxian.db | features/compensation/migrations.py:235（迁移版本号待确认） | 旧补偿数据迁移快照 | [02-economy-trade.md](02-economy-trade.md) |  |
| `compensation_reward_catalog_migrations` | xiuxian.db | features/compensation/migrations.py:375（legacy.compensation.006） | 旧礼包/兑换码数据迁移审计 | [02-economy-trade.md](02-economy-trade.md) |  |
| `compensation_reward_definition_revisions` | xiuxian.db | features/compensation/migrations.py:364（legacy.compensation.006） | 奖励目录定义版本号 | [02-economy-trade.md](02-economy-trade.md) |  |
| `compensation_reward_definitions` | xiuxian.db | features/compensation/migrations.py:369（legacy.compensation.006） | 奖励目录定义（按奖励类型） | [02-economy-trade.md](02-economy-trade.md) |  |
| `cultivation_item_operations` | xiuxian.db | features/back/migrations.py:74（back.004） | 修为物品使用的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `cultivation_reset_operations` | xiuxian.db | features/lunhui/transaction_service.py（仅此处定义） | 轮回重置回执 | [01-core.md](01-core.md) |  |
| `daily_fortune_claims` | xiuxian.db | features/daily_fortune/repository.py:12（daily_fortune.001） | 每日运势领取记录 | [04-items-world.md](04-items-world.md) |  |
| `demon_claim_operations` | xiuxian.db | world_events/migrations.py:54（world_events.003） | 魔修入侵领奖回执 | [03-combat.md](03-combat.md) |  |
| `direct_breakthrough_operations` | xiuxian.db | base.009 | 直接突破回执 | [01-core.md](01-core.md) |  |
| `direct_breakthrough_plans` | xiuxian.db | base.010 | 突破效果计划快照 | [01-core.md](01-core.md) |  |
| `direct_breakthrough_relation_rewards` | xiuxian.db | base.010 | 突破关系奖励事件回执 | [01-core.md](01-core.md) |  |
| `dongfu_accelerate_operations` | xiuxian.db | features/dongfu/operation_schema.py:9（dongfu.004） | 洞府加速回执 | [04-items-world.md](04-items-world.md) |  |
| `dongfu_array_upgrade_operations` | xiuxian.db | features/dongfu/operation_schema.py:12（dongfu.004） | 洞府阵法升级回执 | [04-items-world.md](04-items-world.md) |  |
| `dongfu_expansion_operations` | xiuxian.db | features/dongfu/operation_schema.py:15（dongfu.004） | 洞府扩建回执 | [04-items-world.md](04-items-world.md) |  |
| `dongfu_feature_migrations` | xiuxian.db | features/dongfu/migrations.py:6（dongfu.001） | 洞府功能旧版迁移版本标记表 | [04-items-world.md](04-items-world.md) |  |
| `dongfu_fertilize_operations` | xiuxian.db | features/dongfu/operation_schema.py:19（dongfu.004） | 洞府施肥回执 | [04-items-world.md](04-items-world.md) |  |
| `dongfu_harvest_operations` | xiuxian.db | features/dongfu/operation_schema.py:22（dongfu.004） | 洞府收获回执 | [04-items-world.md](04-items-world.md) |  |
| `dongfu_infiltrate_failure_operations` | xiuxian.db | features/dongfu/migrations.py:20（dongfu.003） | 洞府潜入失败回执 | [04-items-world.md](04-items-world.md) |  |
| `dongfu_infiltrate_success_operations` | xiuxian.db | features/dongfu/migrations.py:12（dongfu.002） | 洞府潜入成功回执 | [04-items-world.md](04-items-world.md) |  |
| `dongfu_infiltration_operations` | xiuxian.db | features/dongfu/migrations.py:50（dongfu.005） | 洞府潜入事件重放计划回执 | [04-items-world.md](04-items-world.md) |  |
| `dongfu_patrol_operations` | xiuxian.db | features/dongfu/operation_schema.py:25（dongfu.004） | 洞府巡逻回执 | [04-items-world.md](04-items-world.md) |  |
| `dongfu_plant_operations` | xiuxian.db | features/dongfu/operation_schema.py:28（dongfu.004） | 洞府种植回执 | [04-items-world.md](04-items-world.md) |  |
| `dongfu_visit_reward_operations` | xiuxian.db | features/dongfu/operation_schema.py:31（dongfu.004；gain 列由 dongfu.005 补齐） | 洞府拜访奖励回执 | [04-items-world.md](04-items-world.md) |  |
| `dufang_bet_operations` | xiuxian.db | features/dufang/migrations.py（legacy.dufang.004） | 赌坊下注操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `dufang_bet_resolutions` | xiuxian.db | features/dufang/migrations.py（legacy.dufang.005） | 赌坊结算计划（幂等） | [02-economy-trade.md](02-economy-trade.md) |  |
| `dufang_bets` | xiuxian.db | features/dufang/migrations.py（legacy.dufang.004） | 赌坊下注记录 | [02-economy-trade.md](02-economy-trade.md) |  |
| `dufang_feature_migrations` | xiuxian.db | features/dufang/migrations.py（legacy.dufang.001） | 赌坊功能迁移版本记录 | [02-economy-trade.md](02-economy-trade.md) |  |
| `dufang_payout_operations` | xiuxian.db | features/dufang/migrations.py（legacy.dufang.004） | 赌坊派彩操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `dufang_player_outbox` | xiuxian.db | features/dufang/migrations.py（legacy.dufang.005） | 待投递到 player.db 的赌坊事件发件箱 | [02-economy-trade.md](02-economy-trade.md) |  |
| `dufang_share_operations` | xiuxian.db | features/dufang/migrations.py（legacy.dufang.002） | 赌坊分红操作主表 | [02-economy-trade.md](02-economy-trade.md) |  |
| `dufang_share_progress` | xiuxian.db | features/dufang/migrations.py（legacy.dufang.002） | 赌坊分红逐玩家进度 | [02-economy-trade.md](02-economy-trade.md) |  |
| `dungeon_explore_operations` | xiuxian.db | dungeon/migrations.py:27（dungeon.004）、:33（dungeon.008 补 intent_json） | 秘境探索多阶段回执 | [03-combat.md](03-combat.md) |  |
| `dungeon_feature_migrations` | xiuxian.db | dungeon/migrations.py:14（dungeon.001） | 秘境功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `dungeon_purchase_operations` | xiuxian.db | dungeon/migrations.py:19（dungeon.002） | 秘境商品购买回执 | [03-combat.md](03-combat.md) |  |
| `economy_log` | xiuxian.db | economy_ledger.002 | 全仓经济审计流水 | [01-core.md](01-core.md) | 02-economy-trade.md |
| `economy_operations` | xiuxian.db | economy_ledger.003 | 转账幂等回执 | [01-core.md](01-core.md) |  |
| `entertainment_feature_migrations` | xiuxian.db | entertainment/migrations.py:170（legacy.entertainment.001） | 娱乐功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `entertainment_game_room_migrations` | xiuxian.db | entertainment/migrations.py:192（legacy.entertainment.002） | 房间快照导入回执 | [03-combat.md](03-combat.md) |  |
| `entertainment_game_rooms` | xiuxian.db | entertainment/migrations.py:181（legacy.entertainment.002） | 小游戏房间快照 | [03-combat.md](03-combat.md) |  |
| `entertainment_guess_sessions` | xiuxian.db | entertainment/migrations.py:222（legacy.entertainment.004） | 猜数/猜谜会话 | [03-combat.md](03-combat.md) |  |
| `entertainment_newapi_accounts` | xiuxian.db | entertainment/migrations.py:374（legacy.entertainment.003） | NewAPI 账号绑定 | [03-combat.md](03-combat.md) |  |
| `entertainment_newapi_checkin_history` | xiuxian.db | entertainment/migrations.py:385（legacy.entertainment.003） | NewAPI 签到历史 | [03-combat.md](03-combat.md) |  |
| `entertainment_newapi_migrations` | xiuxian.db | entertainment/migrations.py:391（legacy.entertainment.003） | NewAPI 导入回执 | [03-combat.md](03-combat.md) |  |
| `equipment_operations` | xiuxian.db | features/back/migrations.py:159（back.013） | 装备穿/脱的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `fusion_batch_operations` | xiuxian.db | features/fusion/migrations.py:16（fusion.002） | 批量饰品融合回执 | [04-items-world.md](04-items-world.md) |  |
| `fusion_feature_migrations` | xiuxian.db | features/fusion/migrations.py:5（fusion.001） | 饰品融合旧版迁移版本标记表 | [04-items-world.md](04-items-world.md) |  |
| `fusion_operations` | xiuxian.db | features/fusion/migrations.py:11（fusion.002） | 单次饰品融合回执 | [04-items-world.md](04-items-world.md) |  |
| `guishi_take_item_operations` | xiuxian.db | features/trade/migrations.py（trade.009） | 鬼市取出暂存物品回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `illusion_choice_operations` | xiuxian.db | features/illusion/repository.py:39（illusion.001/002） | 幻境选择的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `illusion_choice_stats` | xiuxian.db | features/illusion/repository.py:34（illusion.001/002） | 幻境当期各选项选择计数 | [04-items-world.md](04-items-world.md) |  |
| `illusion_choices` | xiuxian.db | features/illusion/repository.py:28（illusion.001/002） | 幻境用户当期选择记录 | [04-items-world.md](04-items-world.md) |  |
| `illusion_feature_migrations` | xiuxian.db | features/illusion/migrations.py:7（illusion.001/002） | 幻境旧版迁移版本标记表 | [04-items-world.md](04-items-world.md) |  |
| `illusion_legacy_imports` | xiuxian.db | features/illusion/repository.py:25（illusion.001/002） | 幻境旧 JSON 数据一次性导入标记 | [04-items-world.md](04-items-world.md) |  |
| `illusion_user_state` | xiuxian.db | features/illusion/repository.py:20（illusion.001/002） | 幻境每日题目与当日选择的用户投影 | [04-items-world.md](04-items-world.md) |  |
| `impart_closing_enter_operations` | xiuxian.db | impart_pk/migrations.py:19（impart_pk.002）；重复定义 transaction_service.py:264/291 | 进入虚神界闭关回执 | [03-combat.md](03-combat.md) |  |
| `impart_closing_operations` | xiuxian.db | impart_pk/migrations.py:22（impart_pk.002）；重复定义 transaction_service.py:387/447 | 虚神界出关回执 | [03-combat.md](03-combat.md) |  |
| `impart_draw_operations` | xiuxian.db | features/impart/migrations.py:94（impart.006） | 灵石传承抽卡的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `impart_explore_operations` | xiuxian.db | impart_pk/migrations.py:25（impart_pk.002）；重复定义 transaction_service.py:707/739 | 虚神界探索回执 | [03-combat.md](03-combat.md) |  |
| `impart_prayer_operations` | xiuxian.db | features/impart/migrations.py:59（impart.002） | 祈愿石使用的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `impart_training_operations` | xiuxian.db | impart_pk/migrations.py:28（impart_pk.002）；重复定义 transaction_service.py:586/620 | 虚神界修炼回执 | [03-combat.md](03-combat.md) |  |
| `info_feature_migrations` | xiuxian.db | legacy.info.001 features/info/migrations.py:5 | info 领域迁移版本 | [01-core.md](01-core.md) |  |
| `interactive_daily_fortune_operations` | xiuxian.db | features/interactive/repository.py:34（interactive.001） | 互动版每日运势回执 | [04-items-world.md](04-items-world.md) |  |
| `interactive_daily_fortunes` | xiuxian.db | features/interactive/repository.py:33（interactive.001） | 互动版每日运势记录 | [04-items-world.md](04-items-world.md) |  |
| `interactive_exp_daily_claims` | xiuxian.db | features/interactive/repository.py:27（interactive.001） | 每日修为奖励领取记录 | [04-items-world.md](04-items-world.md) |  |
| `interactive_exp_daily_reward_operations` | xiuxian.db | features/interactive/repository.py:28（interactive.001） | 每日修为奖励回执 | [04-items-world.md](04-items-world.md) |  |
| `interactive_feature_migrations` | xiuxian.db | features/interactive/migrations.py:9（interactive.001） | 互动奖励功能迁移版本标记表 | [04-items-world.md](04-items-world.md) |  |
| `interactive_greeting_claims` | xiuxian.db | features/interactive/repository.py:31（interactive.001） | 早安/晚安问候占位领取记录 | [04-items-world.md](04-items-world.md) |  |
| `interactive_greeting_operations` | xiuxian.db | features/interactive/repository.py:32（interactive.001） | 早安/晚安问候回执 | [04-items-world.md](04-items-world.md) |  |
| `interactive_stone_daily_claims` | xiuxian.db | features/interactive/repository.py:29（interactive.001） | 每日灵石奖励领取记录 | [04-items-world.md](04-items-world.md) |  |
| `interactive_stone_daily_reward_operations` | xiuxian.db | features/interactive/repository.py:30（interactive.001） | 每日灵石奖励回执 | [04-items-world.md](04-items-world.md) |  |
| `invitation_reward_claims` | xiuxian.db | features/compensation/migrations.py:40（legacy.compensation.003） | 邀请奖励阶梯领取记录 | [02-economy-trade.md](02-economy-trade.md) |  |
| `invitation_reward_definitions` | xiuxian.db | features/compensation/migrations.py:56（legacy.compensation.004） | 邀请奖励阶梯定义 | [02-economy-trade.md](02-economy-trade.md) |  |
| `invitation_reward_invites` | xiuxian.db | features/compensation/migrations.py:34（legacy.compensation.003） | 邀请关系记录 | [02-economy-trade.md](02-economy-trade.md) |  |
| `invitation_reward_migrations` | xiuxian.db | features/compensation/migrations.py:98（legacy.compensation.007） | 旧邀请奖励数据迁移审计 | [02-economy-trade.md](02-economy-trade.md) |  |
| `invitation_reward_operations` | xiuxian.db | features/compensation/migrations.py:46（legacy.compensation.003） | 邀请奖励领取操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `lottery_legacy_migrations` | xiuxian.db | lottery.001 | 抽奖迁移版本 | [01-core.md](01-core.md) |  |
| `lottery_participants` | xiuxian.db | lottery.002 | 抽奖参与者 | [01-core.md](01-core.md) |  |
| `lottery_pool_state` | xiuxian.db | lottery.001 | 抽奖池状态 | [01-core.md](01-core.md) |  |
| `lottery_settlement_operations` | xiuxian.db | lottery.002 | 抽奖结算回执 | [01-core.md](01-core.md) |  |
| `lottery_talisman_operations` | xiuxian.db | features/back/migrations.py:93（back.006） | 抽奖符使用的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `lottery_winner_history` | xiuxian.db | lottery.002 | 中奖历史 | [01-core.md](01-core.md) |  |
| `love_sand_operations` | xiuxian.db | features/impart/migrations.py:76（impart.004；精确列由 impart.010 补齐） | 思恋流沙使用的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `lunhui_feature_migrations` | xiuxian.db | legacy.lunhui.001 | lunhui 领域迁移版本 | [01-core.md](01-core.md) |  |
| `lunhui_recall_operations` | xiuxian.db | features/lunhui/transaction_service.py（仅此处定义） | 轮回追忆回执 | [01-core.md](01-core.md) |  |
| `lunhui_settlement_operations` | xiuxian.db | features/lunhui/transaction_service.py（仅此处定义） | 轮回结算回执 | [01-core.md](01-core.md) |  |
| `map_combat_settlement_operations` | xiuxian.db | combat_settlement/migrations.py:13（combat_settlement.002） | 地图战斗结算回执 | [03-combat.md](03-combat.md) |  |
| `map_combat_start_operations` | xiuxian.db | features/map/migrations.py:119（map.014） | 地图战斗开始回执 | [04-items-world.md](04-items-world.md) |  |
| `map_dongfu_build_operations` | xiuxian.db | features/map/migrations.py:77（map.012） | 地图洞府建造回执 | [04-items-world.md](04-items-world.md) |  |
| `map_explore_settlement_operations` | xiuxian.db | features/map/migrations.py:65（map.009） | 地图探索结算回执 | [04-items-world.md](04-items-world.md) |  |
| `map_explore_start_operations` | xiuxian.db | features/map/migrations.py:51（map.007） | 地图探索开始回执 | [04-items-world.md](04-items-world.md) |  |
| `map_feature_migrations` | xiuxian.db | features/map/migrations.py:5（map.001） | 地图功能迁移版本标记表 | [04-items-world.md](04-items-world.md) |  |
| `map_interactive_start_operations` | xiuxian.db | features/map/migrations.py:29（map.004） | 地图互动动作开始回执 | [04-items-world.md](04-items-world.md) |  |
| `map_mission_claim_operations` | xiuxian.db | features/map/migrations.py:69（map.010） | 地图任务奖励领取回执 | [04-items-world.md](04-items-world.md) |  |
| `map_movement_operations` | xiuxian.db | features/map/migrations.py:11（map.002） | 地图移动回执 | [04-items-world.md](04-items-world.md) |  |
| `map_resource_reward_operations` | xiuxian.db | features/map/migrations.py:44（map.006） | 地图采集奖励回执 | [04-items-world.md](04-items-world.md) |  |
| `map_seed_purchase_operations` | xiuxian.db | features/map/migrations.py:73（map.011） | 地图种子购买回执 | [04-items-world.md](04-items-world.md) |  |
| `mentor_application_create_operations` | xiuxian.db | transaction_service.py:1487（仅此处定义） | 发起拜师申请回执 | [01-core.md](01-core.md) |  |
| `mentor_application_resolution_operations` | xiuxian.db | transaction_service.py:1496（仅此处定义） | 处理拜师申请回执 | [01-core.md](01-core.md) |  |
| `mentor_bind_operations` | xiuxian.db | transaction_service.py:1276（仅此处定义） | 师徒绑定回执 | [01-core.md](01-core.md) |  |
| `mentor_breakthrough_reward_operations` | xiuxian.db | transaction_service.py:2023（仅此处定义） | 师傅突破返修回执 | [01-core.md](01-core.md) |  |
| `mentor_dissolution_operations` | xiuxian.db | buff.016 | 解除师徒回执 | [01-core.md](01-core.md) |  |
| `mentor_expel_operations` | xiuxian.db | transaction_service.py:1948（仅此处定义） | 逐出徒弟回执 | [01-core.md](01-core.md) |  |
| `mentor_graduation_operations` | xiuxian.db | transaction_service.py:2157（仅此处定义） | 徒弟出师回执 | [01-core.md](01-core.md) |  |
| `mentor_protection_operations` | xiuxian.db | transaction_service.py:1709（仅此处定义） | 师徒保护状态变更回执 | [01-core.md](01-core.md) |  |
| `mentor_transmission_operations` | xiuxian.db | transaction_service.py:2248（仅此处定义） | 师徒传功回执 | [01-core.md](01-core.md) |  |
| `mixelixir_feature_migrations` | xiuxian.db | features/mixelixir/migrations.py:5/87（mixelixir.001/004） | 炼丹功能迁移版本标记表 | [04-items-world.md](04-items-world.md) |  |
| `mixelixir_fire_control_upgrade_operations` | xiuxian.db | features/mixelixir/migrations.py:56（mixelixir.004） | 控火等级升级回执 | [04-items-world.md](04-items-world.md) |  |
| `mixelixir_harvest_level_upgrade_operations` | xiuxian.db | features/mixelixir/migrations.py:52（mixelixir.004） | 采集等级升级回执 | [04-items-world.md](04-items-world.md) |  |
| `mixelixir_harvest_operations` | xiuxian.db | features/mixelixir/migrations.py:46（mixelixir.004） | 炼丹采集收获回执 | [04-items-world.md](04-items-world.md) |  |
| `mixelixir_recipe_save_operations` | xiuxian.db | features/mixelixir/transaction_service.py:47（启动迁移未收录，见详解） | 配方保存回执 | [04-items-world.md](04-items-world.md) |  |
| `mixelixir_recipe_sets` | xiuxian.db | features/mixelixir/transaction_service.py:84（启动迁移未收录，见详解） | 用户丹方配置集 | [04-items-world.md](04-items-world.md) |  |
| `mixelixir_refine_cost_operations` | xiuxian.db | features/mixelixir/migrations.py:33（mixelixir.002） | 精炼材料扣除回执 | [04-items-world.md](04-items-world.md) |  |
| `mixelixir_refine_reward_operations` | xiuxian.db | features/mixelixir/migrations.py:38（mixelixir.002） | 精炼奖励领取回执 | [04-items-world.md](04-items-world.md) |  |
| `mixelixir_refine_tasks` | xiuxian.db | features/mixelixir/migrations.py:11（mixelixir.002）；transaction_service.py:784 重复定义 | 炼丹精炼任务（材料与奖励快照） | [04-items-world.md](04-items-world.md) |  |
| `mixelixir_settlement_operations` | xiuxian.db | features/mixelixir/migrations.py:49（mixelixir.004） | 炼丹结算回执 | [04-items-world.md](04-items-world.md) |  |
| `natal_effect_upgrade_operations` | xiuxian.db | natal_treasure/migrations.py:21（natal_treasure.002）；重复定义 transaction_service.py:194/228 | 本命法宝效果升阶回执 | [03-combat.md](03-combat.md) |  |
| `natal_engraving_operations` | xiuxian.db | natal_treasure/migrations.py:25（natal_treasure.002）；重复定义 transaction_service.py:338/375 | 本命法宝铭刻回执 | [03-combat.md](03-combat.md) |  |
| `natal_forget_operations` | xiuxian.db | natal_treasure/migrations.py:28（natal_treasure.002）；重复定义 transaction_service.py:487/526 | 本命法宝遗忘回执 | [03-combat.md](03-combat.md) |  |
| `natal_reawaken_operations` | xiuxian.db | natal_treasure/migrations.py:12（natal_treasure.002）；重复定义 transaction_service.py:684/738 | 本命法宝重铸（再觉醒）回执 | [03-combat.md](03-combat.md) |  |
| `natal_training_operations` | xiuxian.db | natal_treasure/migrations.py:17（natal_treasure.002）；重复定义 transaction_service.py:39/76 | 本命法宝养成回执 | [03-combat.md](03-combat.md) |  |
| `normal_pvp_operations` | xiuxian.db | buff.006 | 切磋回执 | [01-core.md](01-core.md) |  |
| `normal_training_operations` | xiuxian.db | buff.010 | 修炼/挖矿定时任务 | [01-core.md](01-core.md) |  |
| `novice_gift_claim_operations` | xiuxian.db | beg.001 features/beg/repository.py:46 | 新手礼包领取回执 | [01-core.md](01-core.md) |  |
| `package_reward_operations` | xiuxian.db | features/package_reward/migrations.py（package_reward.001） | 礼包奖励发放的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `partner_bind_operations` | xiuxian.db | transaction_service.py:744（仅此处定义） | 道侣绑定回执 | [01-core.md](01-core.md) |  |
| `partner_breakthrough_operations` | xiuxian.db | transaction_service.py:1134（仅此处定义） | 道侣突破回执 | [01-core.md](01-core.md) |  |
| `partner_cultivation_operations` | xiuxian.db | buff.004 | 双修回执 | [01-core.md](01-core.md) |  |
| `partner_protection_operations` | xiuxian.db | features/buff/transaction_service.py:141（仅此处定义） | 道侣保护状态变更回执 | [01-core.md](01-core.md) |  |
| `partner_token_operations` | xiuxian.db | buff.002 | 双修道具使用回执 | [01-core.md](01-core.md) |  |
| `partner_unbind_operations` | xiuxian.db | transaction_service.py:877（仅此处定义） | 道侣解绑回执 | [01-core.md](01-core.md) |  |
| `past_life_choice_operations` | xiuxian.db | past_life.003 | 前世选择回执 | [01-core.md](01-core.md) |  |
| `past_life_feature_migrations` | xiuxian.db | legacy.past_life.001 | past_life 领域迁移版本 | [01-core.md](01-core.md) |  |
| `past_life_final_operations` | xiuxian.db | past_life.003 | 前世结算回执 | [01-core.md](01-core.md) |  |
| `past_life_reset_operations` | xiuxian.db | past_life.003 | 前世重置回执 | [01-core.md](01-core.md) |  |
| `past_life_reset_targets` | xiuxian.db | past_life.003 | 前世重置目标明细 | [01-core.md](01-core.md) |  |
| `past_life_start_operations` | xiuxian.db | past_life.003 | 前世开始回执 | [01-core.md](01-core.md) |  |
| `permanent_atk_item_operations` | xiuxian.db | features/back/migrations.py:142（back.011） | 永久攻击物品使用的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `pet_feature_migrations` | xiuxian.db | features/pet/migrations.py:6（pet.001） | 宠物功能迁移版本标记表 | [04-items-world.md](04-items-world.md) |  |
| `pet_feed_operations` | xiuxian.db | features/pet/migrations.py:53（pet.006） | 宠物喂养回执 | [04-items-world.md](04-items-world.md) |  |
| `pet_hatch_operations` | xiuxian.db | features/pet/migrations.py:12（pet.002） | 宠物蛋孵化回执 | [04-items-world.md](04-items-world.md) |  |
| `pet_release_operations` | xiuxian.db | features/pet/migrations.py:55（pet.006） | 宠物放生回执 | [04-items-world.md](04-items-world.md) |  |
| `pet_skill_reroll_operations` | xiuxian.db | features/pet/migrations.py:58（pet.006） | 宠物技能重抽回执 | [04-items-world.md](04-items-world.md) |  |
| `pet_travel_claim_operations` | xiuxian.db | features/pet/migrations.py:31（pet.004） | 宠物游历领取回执 | [04-items-world.md](04-items-world.md) |  |
| `player_rename_operations` | xiuxian.db | base.002 | 改名回执 | [01-core.md](01-core.md) |  |
| `player_root_reroll_operations` | xiuxian.db | base.008 | 灵根重抽回执 | [01-core.md](01-core.md) |  |
| `player_stamina_operations` | xiuxian.db | base.012 | 体力变更回执 | [01-core.md](01-core.md) |  |
| `puppet_feature_migrations` | xiuxian.db | puppet/migrations.py:5（puppet.001）、:28（puppet.003） | 傀儡功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `puppet_harvest_operations` | xiuxian.db | puppet/migrations.py:36（puppet.003）；重复定义 transaction_service.py:371/412 | 傀儡收获回执 | [03-combat.md](03-combat.md) |  |
| `puppet_operations` | xiuxian.db | puppet/migrations.py:30（puppet.003）；重复定义 transaction_service.py:49 | 傀儡升级回执 | [03-combat.md](03-combat.md) |  |
| `recovery_item_operations` | xiuxian.db | features/back/migrations.py:131（back.010） | 恢复类物品使用的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `reward_claim_counters` | xiuxian.db | features/compensation/migrations.py:25（legacy.compensation.002） | 补偿奖励领取人数计数 | [02-economy-trade.md](02-economy-trade.md) |  |
| `reward_claims` | xiuxian.db | features/compensation/migrations.py:19（legacy.compensation.002） | 补偿奖励领取记录（按玩家去重） | [02-economy-trade.md](02-economy-trade.md) |  |
| `rift_demon_token_battle_operations` | xiuxian.db | rift/migrations.py:11（rift.002） | 秘境 demon token 战斗回执 | [03-combat.md](03-combat.md) |  |
| `rift_entries` | xiuxian.db | rift/migrations.py:101（rift.009） | 玩家秘境进入记录 | [03-combat.md](03-combat.md) |  |
| `rift_entry_counts` | xiuxian.db | rift/migrations.py:121（rift.009）；重复定义 transaction_service.py:100 | 玩家秘境进入次数 | [03-combat.md](03-combat.md) |  |
| `rift_entry_operations` | xiuxian.db | rift/migrations.py:125（rift.009）；重复定义 transaction_service.py:104 | 秘境进入回执 | [03-combat.md](03-combat.md) |  |
| `rift_feature_migrations` | xiuxian.db | rift/migrations.py:5（rift.001） | 秘境（rift）功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `rift_generation_operations` | xiuxian.db | rift/migrations.py:60（rift.005） | 秘境刷新回执 | [03-combat.md](03-combat.md) |  |
| `rift_key_event_operations` | xiuxian.db | rift/migrations.py:77（rift.007） | 秘境关键事件回执 | [03-combat.md](03-combat.md) |  |
| `rift_settlement_operations` | xiuxian.db | rift/migrations.py:86（rift.008） | 秘境结算回执 | [03-combat.md](03-combat.md) |  |
| `rift_speedup_operations` | xiuxian.db | rift/migrations.py:34（rift.004） | 秘境加速回执 | [03-combat.md](03-combat.md) |  |
| `rift_termination_operations` | xiuxian.db | rift/migrations.py:69（rift.006） | 秘境终止回执 | [03-combat.md](03-combat.md) |  |
| `rift_world_state` | xiuxian.db | rift/migrations.py:54（rift.005） | 秘境世界代际状态 | [03-combat.md](03-combat.md) |  |
| `season_rank` | xiuxian.db | season_rank.001 message_store.py | 赛季排行 | [01-core.md](01-core.md) |  |
| `sect_buff_search_operations` | xiuxian.db | sect.019 | 宗门 Buff 搜索回执 | [01-core.md](01-core.md) |  |
| `sect_close_join_operations` | xiuxian.db | sect.019 | 关闭招募回执 | [01-core.md](01-core.md) |  |
| `sect_close_mountain_operations` | xiuxian.db | sect.019 | 闭山回执 | [01-core.md](01-core.md) |  |
| `sect_creation_operations` | xiuxian.db | sect.019 | 创建宗门回执 | [01-core.md](01-core.md) |  |
| `sect_daily_reset_operations` | xiuxian.db | sect.019 | 宗门每日重置回执 | [01-core.md](01-core.md) |  |
| `sect_disband_operations` | xiuxian.db | sect.013 | 手动解散宗门回执 | [01-core.md](01-core.md) |  |
| `sect_donation_operations` | xiuxian.db | sect.006 | 宗门捐献回执 | [01-core.md](01-core.md) |  |
| `sect_elixir_claim_operations` | xiuxian.db | sect.010 | 领取宗门丹药回执 | [01-core.md](01-core.md) |  |
| `sect_elixir_room_operations` | xiuxian.db | sect.019 | 丹房操作回执 | [01-core.md](01-core.md) |  |
| `sect_fairyland_feature_migrations` | xiuxian.db | sect_fairyland.001 | sect_fairyland 领域迁移版本 | [01-core.md](01-core.md) |  |
| `sect_fairyland_operations` | xiuxian.db | sect.014 | 宗门仙府升级回执 | [01-core.md](01-core.md) |  |
| `sect_feature_migrations` | xiuxian.db | sect.001 | sect 领域迁移版本 | [01-core.md](01-core.md) |  |
| `sect_inactive_disband_operations` | xiuxian.db | sect.019 | 不活跃宗门解散回执 | [01-core.md](01-core.md) |  |
| `sect_mainbuff_learn_operations` | xiuxian.db | sect.008 | 学习主 Buff 回执 | [01-core.md](01-core.md) |  |
| `sect_member_join_operations` | xiuxian.db | sect.003 | 入宗回执 | [01-core.md](01-core.md) |  |
| `sect_member_removal_operations` | xiuxian.db | sect.004 | 成员移除回执 | [01-core.md](01-core.md) |  |
| `sect_name_refresh_operations` | xiuxian.db | sect.019 | 宗门名称刷新回执 | [01-core.md](01-core.md) |  |
| `sect_open_join_operations` | xiuxian.db | sect.019 | 开启招募回执 | [01-core.md](01-core.md) |  |
| `sect_operations` | xiuxian.db | sect.019 features/sect/schema.py | 宗门通用操作回执 | [01-core.md](01-core.md) |  |
| `sect_owner_inherit_operations` | xiuxian.db | sect.019 | 宗主继承回执 | [01-core.md](01-core.md) |  |
| `sect_position_change_operations` | xiuxian.db | sect.005 | 职位变更回执 | [01-core.md](01-core.md) |  |
| `sect_practice_operations` | xiuxian.db | sect.019 | 宗门修炼回执 | [01-core.md](01-core.md) |  |
| `sect_rename_operations` | xiuxian.db | sect.002 | 宗门改名回执 | [01-core.md](01-core.md) |  |
| `sect_scheduled_material_grants` | xiuxian.db | sect.015 | 宗门材料定时发放记录 | [01-core.md](01-core.md) |  |
| `sect_secbuff_learn_operations` | xiuxian.db | sect.009 | 学习副 Buff 回执 | [01-core.md](01-core.md) |  |
| `sect_shop_purchase_operations` | xiuxian.db | sect.007 | 宗门商店购买回执 | [01-core.md](01-core.md) |  |
| `sect_shop_weekly_purchases` | xiuxian.db | sect.007 | 宗门商店每周限购计数 | [01-core.md](01-core.md) |  |
| `sect_task_claim_operations` | xiuxian.db | sect.017 | 宗门任务领取回执 | [01-core.md](01-core.md) |  |
| `sect_task_settlement_operations` | xiuxian.db | sect.018（列由 sect.020 追加） | 宗门任务结算回执 | [01-core.md](01-core.md) |  |
| `sect_task_state` | xiuxian.db | sect.016 | 宗门任务状态 | [01-core.md](01-core.md) |  |
| `sect_weekly_goal` | xiuxian.db | sect.011 | 宗门周目标进度 | [01-core.md](01-core.md) |  |
| `sect_weekly_reward_operations` | xiuxian.db | sect.011 | 周目标奖励回执 | [01-core.md](01-core.md) |  |
| `sects` | xiuxian.db | game_storage.py:315 | 宗门主表 | [01-core.md](01-core.md) |  |
| `sign_in_daily` | xiuxian.db | sign_in.004（列由 sign_in.005 追加） | 每日签到回执 | [01-core.md](01-core.md) |  |
| `sign_in_effect_operations` | xiuxian.db | compatibility/sign_in_effects.py:52（兼容层自建） | 旧版签到效果幂等回执 | [01-core.md](01-core.md) |  |
| `sign_in_operations` | xiuxian.db | sign_in.001 | 签到回执 | [01-core.md](01-core.md) |  |
| `sign_in_statistics_events` | xiuxian.db | sign_in.002 | 签到统计事件 | [01-core.md](01-core.md) |  |
| `sign_in_statistics_projection` | xiuxian.db | sign_in.002 | 签到统计投影 | [01-core.md](01-core.md) |  |
| `sign_in_task_events` | xiuxian.db | sign_in.003 | 签到任务事件 | [01-core.md](01-core.md) |  |
| `sign_in_task_projection` | xiuxian.db | sign_in.003 | 签到任务投影 | [01-core.md](01-core.md) |  |
| `simulator_feature_migrations` | xiuxian.db | features/simulator/migrations.py:5（simulator.001） | 模拟器功能旧版迁移版本标记表 | [04-items-world.md](04-items-world.md) |  |
| `skill_learning_operations` | xiuxian.db | features/back/migrations.py:84（back.005） | 技能书学习的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `status_feature_migrations` | xiuxian.db | legacy.status.001 | status 领域迁移版本 | [01-core.md](01-core.md) |  |
| `stone_contest_operations` | xiuxian.db | base.003 | 灵石转账/切磋回执 | [01-core.md](01-core.md) |  |
| `stone_gift_limits` | xiuxian.db | features/stone_gift/schema.py LIMITS_DDL（stone_gift.002） | 灵石赠礼每日额度统计 | [02-economy-trade.md](02-economy-trade.md) |  |
| `stone_gift_operations` | xiuxian.db | features/stone_gift/migrations.py（stone_gift.001） | 灵石赠礼操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `stone_item_reward_operations` | xiuxian.db | features/back/migrations.py:102（back.007） | 灵石奖励类物品使用的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `stone_robbery_operations` | xiuxian.db | base.004 | 抢夺灵石回执 | [01-core.md](01-core.md) |  |
| `stone_training_operations` | xiuxian.db | buff.015 operation_schema.py:28 | 灵石修炼回执 | [01-core.md](01-core.md) |  |
| `task_reward_claim_operations` | xiuxian.db | tasks.002（列由 tasks.003 追加） | 任务奖励领取回执 | [01-core.md](01-core.md) |  |
| `task_reward_claim_reservations` | xiuxian.db | tasks.002 | 任务奖励领取预留 | [01-core.md](01-core.md) |  |
| `tasks_feature_migrations` | xiuxian.db | legacy.tasks.001 | tasks 领域迁移版本 | [01-core.md](01-core.md) |  |
| `three_cultivation_pill_operations` | xiuxian.db | features/back/migrations.py:111（back.008） | 三修丹使用的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `tianti_feature_migrations` | xiuxian.db | tianti/migrations.py:5（legacy.tianti.001） | 天梯功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `tianti_item_reward_operations` | xiuxian.db | tianti_training/migrations.py:64（tianti_training.007）；重复定义 transaction_service.py:958 | 天梯道具奖励回执 | [03-combat.md](03-combat.md) |  |
| `tianti_medicine_bath_operations` | xiuxian.db | tianti_training/migrations.py:56（tianti_training.006）；重复定义 transaction_service.py:754/789 | 天梯药浴回执 | [03-combat.md](03-combat.md) |  |
| `tianti_settlement_feature_migrations` | xiuxian.db | tianti_settlement/migrations.py:5（tianti_settlement.001） | 天梯结算功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `tianti_stone_training_operations` | xiuxian.db | tianti_training/migrations.py:36（tianti_training.002）；重复定义 tianti/transaction_service.py:270/293 | 灵石修炼回执 | [03-combat.md](03-combat.md) |  |
| `tower_feature_migrations` | xiuxian.db | tower/migrations.py:5（tower.001） | 爬塔功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `tower_purchase_operations` | xiuxian.db | tower/migrations.py:10（tower.002）；重复定义 transaction_service.py:290 | 爬塔商品购买回执 | [03-combat.md](03-combat.md) |  |
| `tower_settlement_operations` | xiuxian.db | tower/migrations.py:14（tower.003）；重复定义 transaction_service.py:416 | 爬塔结算回执 | [03-combat.md](03-combat.md) |  |
| `trade_feature_migrations` | xiuxian.db | features/trade/migrations.py（trade.001） | 交易功能迁移版本记录 | [02-economy-trade.md](02-economy-trade.md) |  |
| `trade_guishi_deposit_operations` | xiuxian.db | features/trade/migrations.py（trade.002） | 鬼市存入灵石操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `trade_guishi_withdraw_operations` | xiuxian.db | features/trade/migrations.py（trade.004） | 鬼市取出灵石操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `trade_migrations` | xiuxian.db | features/trade/trade_repository.py:322 | TradeRepository 旧库数据迁移记录 | [02-economy-trade.md](02-economy-trade.md) |  |
| `training_event_operations` | xiuxian.db | training.001 | 天梯修炼事件回执 | [01-core.md](01-core.md) |  |
| `training_event_resolutions` | xiuxian.db | training.005 | 修炼事件裁决 | [01-core.md](01-core.md) |  |
| `training_feature_migrations` | xiuxian.db | legacy.training.001 | training 领域迁移版本 | [01-core.md](01-core.md) |  |
| `training_purchase_operations` | xiuxian.db | training.003 | 天梯修炼购买回执 | [01-core.md](01-core.md) |  |
| `unbind_item_operations` | xiuxian.db | features/back/migrations.py:65（back.003） | 解绑物品使用的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `user_cd` | xiuxian.db | game_storage.py:290 | 玩家冷却时间 | [01-core.md](01-core.md) |  |
| `user_tribulation` | xiuxian.db | game_storage.py:323 | 天劫记录 | [01-core.md](01-core.md) |  |
| `user_xiuxian` | xiuxian.db | infrastructure/database/game_storage.py:245（建表）+ 多个迁移追加列 | 修仙玩家主表 | [01-core.md](01-core.md) |  |
| `void_realm_builds` | xiuxian.db | features/void_realm/migrations.py:14（feature.void_realm.001） | 虚神界玩家预设构筑 | [04-items-world.md](04-items-world.md) |  |
| `void_realm_catalog` | xiuxian.db | features/void_realm/migrations.py:11（feature.void_realm.001） | 虚神界玩家已遇词条图鉴 | [04-items-world.md](04-items-world.md) |  |
| `void_realm_invites` | xiuxian.db | features/void_realm/migrations.py:15（feature.void_realm.001） | 虚神界 PVP 邀请 | [04-items-world.md](04-items-world.md) |  |
| `void_realm_matches` | xiuxian.db | features/void_realm/migrations.py:17（feature.void_realm.001） | 虚神界 PVP 对局状态 | [04-items-world.md](04-items-world.md) |  |
| `void_realm_operations` | xiuxian.db | features/void_realm/migrations.py:12（feature.void_realm.001） | 虚神界按 owner+operation 的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `void_realm_previews` | xiuxian.db | features/void_realm/interaction_migration.py:7（feature.void_realm.002） | 虚神界待确认操作的临时预览上下文 | [04-items-world.md](04-items-world.md) |  |
| `void_realm_profiles` | xiuxian.db | features/void_realm/migrations.py:13（feature.void_realm.001） | 虚神界玩家展示称号 | [04-items-world.md](04-items-world.md) |  |
| `void_realm_pvp_active` | xiuxian.db | features/void_realm/migrations.py:18（feature.void_realm.001） | 玩家当前进行中的 PVP 对局指针 | [04-items-world.md](04-items-world.md) |  |
| `void_realm_runs` | xiuxian.db | features/void_realm/migrations.py:8（feature.void_realm.001） | 虚神界单局运行状态 | [04-items-world.md](04-items-world.md) |  |
| `web_audit` | xiuxian.db | infrastructure/observability/audit.py:39（惰性建表） | Web 管理端审计 | [01-core.md](01-core.md) |  |
| `work_abort_cleanup_operations` | xiuxian.db | work.006 | 放弃打工清理回执 | [01-core.md](01-core.md) |  |
| `work_active_snapshots` | xiuxian.db | work.004 | 打工进行中快照 | [01-core.md](01-core.md) |  |
| `work_claim_operations` | xiuxian.db | work.007 | 打工领取回执 | [01-core.md](01-core.md) |  |
| `work_daily_refresh_reset_operations` | xiuxian.db | work.002 | 每日刷新重置回执 | [01-core.md](01-core.md) |  |
| `work_daily_refresh_reset_targets` | xiuxian.db | work.002 | 每日刷新重置目标 | [01-core.md](01-core.md) |  |
| `work_feature_migrations` | xiuxian.db | work.001 | work 领域迁移版本 | [01-core.md](01-core.md) |  |
| `work_item_use_operations` | xiuxian.db | work.003 | 打工道具使用回执 | [01-core.md](01-core.md) |  |
| `work_offer_snapshots` | xiuxian.db | work.004 | 打工邀约快照 | [01-core.md](01-core.md) |  |
| `work_refresh_operations` | xiuxian.db | work.005 | 打工刷新回执 | [01-core.md](01-core.md) |  |
| `work_settlement_operations` | xiuxian.db | work.008 | 打工结算回执 | [01-core.md](01-core.md) |  |
| `world_boss_battle_operations` | xiuxian.db | boss/migrations.py:14（boss.003）；重复定义 transaction_service.py:242/495 | 世界 BOSS 战斗结算回执 | [03-combat.md](03-combat.md) |  |
| `world_boss_punishment_operations` | xiuxian.db | boss/migrations.py:112（boss.007）；重复定义 transaction_service.py:1080 | 世界 BOSS 惩罚结算回执 | [03-combat.md](03-combat.md) |  |
| `world_events_feature_migrations` | xiuxian.db | world_events/migrations.py:5（world_events.001） | 世界事件功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `xiangyuan_claim_operations` | xiuxian.db | base.006 | 领红包回执 | [01-core.md](01-core.md) |  |
| `xiangyuan_create_operations` | xiuxian.db | base.006 | 发红包回执 | [01-core.md](01-core.md) |  |
| `xiangyuan_gift_items` | xiuxian.db | base.006 | 仙缘红包附带物品 | [01-core.md](01-core.md) |  |
| `xiangyuan_gifts` | xiuxian.db | base.006 | 仙缘红包主表 | [01-core.md](01-core.md) |  |
| `xiangyuan_groups` | xiuxian.db | base.006 | 仙缘红包群计数器 | [01-core.md](01-core.md) |  |
| `xiangyuan_receivers` | xiuxian.db | base.006 | 仙缘红包领取记录 | [01-core.md](01-core.md) |  |
| `xianshi_clear_operations` | xiuxian.db | features/trade/migrations.py（trade.012） | 仙肆一键清空上架回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `xianshi_listing_operations` | xiuxian.db | features/trade/migrations.py（trade.010） | 仙肆上架操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `xianshi_name_removal_operations` | xiuxian.db | features/trade/migrations.py（trade.012） | 仙肆按名称下架回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `xianshi_operations` | xiuxian.db | features/trade/migrations.py（trade.013） | 仙肆购买操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `xianshi_plan_listing_operations` | xiuxian.db | features/trade/migrations.py（trade.011） | 仙肆计划上架操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `xianshi_removal_operations` | xiuxian.db | features/trade/migrations.py（trade.012） | 仙肆下架操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `xianshi_stamina_operations` | xiuxian.db | features/trade/migrations.py（trade.013） | 仙肆购买体力扣减回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `xianshi_watch_operations` | xiuxian.db | features/trade/migrations.py（trade.014） | 仙肆关注/取消关注回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `xianshi_watchlist` | xiuxian.db | features/trade/migrations.py（trade.014） | 仙肆商品关注列表 | [02-economy-trade.md](02-economy-trade.md) |  |
| `xiuxian_numeric_rank_generation` | xiuxian.db | game_migrations.py:244 | 数值排行代数 | [01-core.md](01-core.md) |  |

### 4.2 player.db（86 张）

| 表名 | 所在库 | 定义位置（权威） | 用途 | 分册 | 另见 |
|---|---|---|---|---|---|
| `arena` | player.db | arena/migrations.py:66（arena.008）、:91（arena.009） | 玩家论剑积分与段位 | [03-combat.md](03-combat.md) |  |
| `arena_state_operations` | player.db | arena/migrations.py:115（arena.009） | 论剑状态变更快照回执 | [03-combat.md](03-combat.md) |  |
| `arena_weekly_rank_reduction_operations` | player.db | arena/migrations.py:37（arena.006） | 周降段批处理回执 | [03-combat.md](03-combat.md) |  |
| `arena_weekly_rank_reduction_targets` | player.db | arena/migrations.py:45（arena.006） | 周降段目标明细 | [03-combat.md](03-combat.md) |  |
| `auction_bid_statistics_events` | player.db | features/auction/migrations.py（auction.006） | 出价统计事件回放账本 | [02-economy-trade.md](02-economy-trade.md) |  |
| `auction_settlement_statistics_events` | player.db | features/auction/migrations.py（auction.008） | 结算统计事件回放账本 | [02-economy-trade.md](02-economy-trade.md) |  |
| `avatar` | player.db | info.avatar.001 | 玩家头像 | [01-core.md](01-core.md) |  |
| `avatar_initialization_plans` | player.db | info.avatar.002 | 头像初始化计划 | [01-core.md](01-core.md) |  |
| `avatar_operation_receipts` | player.db | info.avatar.001 | 头像操作回执 | [01-core.md](01-core.md) |  |
| `boss` | player.db | boss/migrations.py:20（boss.004）；重复定义 transaction_service.py:1269 | 玩家世界 BOSS 累计积分/灵石/次数 | [03-combat.md](03-combat.md) |  |
| `boss_limit` | player.db | sect.012 | 周目标个人领取上限 | [01-core.md](01-core.md) | 03-combat.md |
| `boss_weekly_purchases` | player.db | boss/migrations.py:35（boss.004） | 玩家 BOSS 周购买记录 | [03-combat.md](03-combat.md) |  |
| `closing_statistics_events` | player.db | buff.009 | 闭关统计增量事件 | [01-core.md](01-core.md) |  |
| `dao_record` | player.db | combat_settlement/migrations.py:29（combat_settlement.004） | 玩家切磋胜负统计 | [03-combat.md](03-combat.md) |  |
| `demon_attack_settlement_operations` | player.db | world_events/migrations.py:39（world_events.002） | 魔修入侵攻击结算回执 | [03-combat.md](03-combat.md) |  |
| `demon_event_lifecycle_operations` | player.db | world_events/migrations.py:71（world_events.004） | 魔修入侵事件生命周期回执 | [03-combat.md](03-combat.md) |  |
| `demon_wave_refresh_operations` | player.db | world_events/migrations.py:79（world_events.005） | 魔修入侵波次刷新回执 | [03-combat.md](03-combat.md) |  |
| `direct_breakthrough_relation_receipts` | player.db | base.011 | 突破关系奖励 player 侧回执 | [01-core.md](01-core.md) |  |
| `dongfu_status` | player.db | features/map/migrations.py:81/90（map.013/017） | 用户洞府状态投影（位置、阵法、种植、巡逻、潜入计数） | [04-items-world.md](04-items-world.md) |  |
| `dufang_player_operation_receipts` | player.db | features/dufang/migrations.py（legacy.dufang.006） | player.db 侧赌坊事件处理回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `dufang_share_player_receipts` | player.db | features/dufang/migrations.py（legacy.dufang.003） | 玩家侧分红入账回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `dufang_sharing_preferences` | player.db | features/dufang/migrations.py（legacy.dufang.007） | 玩家分红分享开关 | [02-economy-trade.md](02-economy-trade.md) |  |
| `dungeon_global_state` | player.db | dungeon/migrations.py:198（dungeon.007） | 当前秘境全局状态 | [03-combat.md](03-combat.md) |  |
| `dungeon_reset_operations` | player.db | dungeon/migrations.py:236（dungeon.007） | 秘境重置批处理回执 | [03-combat.md](03-combat.md) |  |
| `dungeon_session_operations` | player.db | dungeon/migrations.py:23（dungeon.003） | 秘境会话回执 | [03-combat.md](03-combat.md) |  |
| `dungeon_team_exit_operations` | player.db | dungeon/migrations.py:131（dungeon.006） | 秘境退队回执 | [03-combat.md](03-combat.md) |  |
| `dungeon_team_invites` | player.db | dungeon/migrations.py:51（dungeon.005）、:94（dungeon.006）、:180（dungeon.010 补列） | 秘境组队邀请 | [03-combat.md](03-combat.md) |  |
| `dungeon_team_members` | player.db | dungeon/migrations.py:150（dungeon.009） | 队伍成员索引投影 | [03-combat.md](03-combat.md) |  |
| `dungeon_team_operations` | player.db | dungeon/migrations.py:50（dungeon.005）、:75（dungeon.006） | 秘境组队操作回执 | [03-combat.md](03-combat.md) |  |
| `game_event_statistics_events` | player.db | game_events/migrations.py:14（game_events.001） | 游戏事件统计幂等日志 | [03-combat.md](03-combat.md) |  |
| `impart_pk_state` | player.db | impart_pk/migrations.py:40（impart_pk.003）；重复定义 transaction_service.py:42/820 | 玩家虚神界 PK 次数与胜场 | [03-combat.md](03-combat.md) |  |
| `impart_project_join_operations` | player.db | impart_pk/migrations.py:47（impart_pk.003）；重复定义 transaction_service.py:55 | 投影加入回执 | [03-combat.md](03-combat.md) |  |
| `impart_project_members` | player.db | impart_pk/migrations.py:43（impart_pk.003）；重复定义 transaction_service.py:47 | 虚神界投影成员 | [03-combat.md](03-combat.md) |  |
| `impart_project_meta` | player.db | impart_pk/migrations.py:45（impart_pk.003）；重复定义 transaction_service.py:51 | 虚神界投影元数据 | [03-combat.md](03-combat.md) |  |
| `map_combat_plan_operations` | player.db | features/map/migrations.py:129（map.016） | 地图战斗计划回执 | [04-items-world.md](04-items-world.md) |  |
| `map_combat_settlement` | player.db | features/map/migrations.py:123（map.015） | 用户地图战斗结算快照 | [04-items-world.md](04-items-world.md) |  |
| `map_cooldown` | player.db | features/map/migrations.py:39/145（map.005/008/015/018） | 地图采集/探索/战斗冷却截止时间 | [04-items-world.md](04-items-world.md) |  |
| `map_daily_limit` | player.db | features/map/migrations.py:139（map.018） | 用户每日采集/战斗/探索次数限制 | [04-items-world.md](04-items-world.md) |  |
| `map_dao_battle_operations` | player.db | combat_settlement/migrations.py:21（combat_settlement.003） | 地图道童切磋回执（推断） | [03-combat.md](03-combat.md) |  |
| `map_explore_status` | player.db | features/map/migrations.py:55/155（map.008/018） | 用户探索进行状态 | [04-items-world.md](04-items-world.md) |  |
| `map_home_return_operations` | player.db | features/map/migrations.py:19（map.003） | 回城回执 | [04-items-world.md](04-items-world.md) |  |
| `map_interactive_actions` | player.db | features/map/migrations.py:37（map.005） | 用户当前进行中的地图互动动作 | [04-items-world.md](04-items-world.md) |  |
| `map_interactive_terminal_operations` | player.db | features/map/migrations.py:38（map.005） | 地图互动动作结算回执 | [04-items-world.md](04-items-world.md) |  |
| `map_mission` | player.db | features/map/migrations.py:163（map.018） | 用户当日地图任务进度 | [04-items-world.md](04-items-world.md) |  |
| `map_status` | player.db | features/map/migrations.py:150（map.018） | 用户当前地图位置与已访问节点 | [04-items-world.md](04-items-world.md) |  |
| `mentor` | player.db | base.011 features/base/migrations.py:76；transaction_service.py:1476 | 师徒关系（师傅视角） | [01-core.md](01-core.md) |  |
| `mentor_applications` | player.db | transaction_service.py:1457（仅此处定义） | 拜师申请 | [01-core.md](01-core.md) |  |
| `natal_awaken_operations` | player.db | natal_treasure/migrations.py:35（natal_treasure.003）；重复定义 transaction_service.py:903/944 | 本命法宝觉醒回执 | [03-combat.md](03-combat.md) |  |
| `partner` | player.db | buff.005 | 道侣关系 | [01-core.md](01-core.md) |  |
| `partner_cultivation_invites` | player.db | buff.005 | 双修邀请 | [01-core.md](01-core.md) |  |
| `partner_two_exp_usage` | player.db | buff.003 | 双修经验次数计数 | [01-core.md](01-core.md) |  |
| `past_life` | player.db | past_life.002 | 前世数据 | [01-core.md](01-core.md) |  |
| `pet_active_switch_operations` | player.db | features/pet/migrations.py:41（pet.005） | 出战宠物切换回执 | [04-items-world.md](04-items-world.md) |  |
| `pet_fusion_breakthrough_operations` | player.db | features/pet/migrations.py:47（pet.005） | 宠物融合/突破回执 | [04-items-world.md](04-items-world.md) |  |
| `pet_skill_replace_operations` | player.db | features/pet/migrations.py:23（pet.003） | 宠物技能替换回执 | [04-items-world.md](04-items-world.md) |  |
| `pet_travel_start_operations` | player.db | features/pet/migrations.py:44（pet.005） | 宠物游历开始回执 | [04-items-world.md](04-items-world.md) |  |
| `player_accessory` | player.db | features/accessory_package/attached_migrations.py | 玩家饰品栏与饰品背包 | [02-economy-trade.md](02-economy-trade.md) |  |
| `player_dungeon_status` | player.db | dungeon/migrations.py:216（dungeon.007） | 玩家秘境进度 | [03-combat.md](03-combat.md) |  |
| `rift` | player.db | rift/migrations.py:18（rift.003） | 玩家秘境探索次数 | [03-combat.md](03-combat.md) |  |
| `season_rank_event_receipts` | player.db | features/auction/migrations.py（auction.006） | 赛季排行事件回执（幂等去重） | [02-economy-trade.md](02-economy-trade.md) |  |
| `sect_fairyland_claim_days` | player.db | sect_fairyland.002 | 仙府领取天数 | [01-core.md](01-core.md) |  |
| `sect_fairyland_claim_operations` | player.db | sect_fairyland.002 | 仙府领取回执 | [01-core.md](01-core.md) |  |
| `spirit_vein_lifecycle_operations` | player.db | world_events/migrations.py:87（world_events.006） | 灵脉事件生命周期回执 | [03-combat.md](03-combat.md) |  |
| `statistics` | player.db | base.005 / base.011 及 buff.003~.017 逐列追加 | 玩家统计宽表（中文列名） | [01-core.md](01-core.md) | 02-economy-trade.md、03-combat.md、04-items-world.md |
| `status` | player.db | buff.005 | 玩家状态标记 | [01-core.md](01-core.md) |  |
| `task_progress_event_operations` | player.db | tasks.001 | 任务进度事件回执 | [01-core.md](01-core.md) |  |
| `task_reward_claim_player_operations` | player.db | tasks.004 | 任务奖励领取 player 侧回执 | [01-core.md](01-core.md) |  |
| `team_cd` | player.db | dungeon/migrations.py:53（dungeon.005）、:121（dungeon.006） | 玩家入队冷却 | [03-combat.md](03-combat.md) |  |
| `teams` | player.db | dungeon/migrations.py:58（dungeon.006） | 秘境队伍投影 | [03-combat.md](03-combat.md) |  |
| `tianti_breakthrough_operations` | player.db | tianti_training/migrations.py:19（tianti_training.004）；重复定义 transaction_service.py:431 | 天梯突破回执 | [03-combat.md](03-combat.md) |  |
| `tianti_info` | player.db | tianti_training/migrations.py:5（tianti_training.003）；重复定义 tianti/transaction_service.py:167/275/437/589 | 玩家天梯信息 | [03-combat.md](03-combat.md) |  |
| `tianti_qiaoxue_operations` | player.db | tianti_training/migrations.py:46（tianti_training.005）；重复定义 transaction_service.py:583 | 天梯窍穴回执 | [03-combat.md](03-combat.md) |  |
| `tianti_settlement_operations` | player.db | tianti_settlement/migrations.py:11（tianti_settlement.002）；重复定义 tianti/transaction_service.py:162 | 天梯收益结算回执 | [03-combat.md](03-combat.md) |  |
| `title` | player.db | title.001（列由 title.002 追加） | 玩家称号 | [01-core.md](01-core.md) |  |
| `title_feature_migrations` | player.db | title.001 | title 领域迁移版本 | [01-core.md](01-core.md) |  |
| `title_transaction_operations` | player.db | title.001（列由 title.002 追加） | 称号变更回执 | [01-core.md](01-core.md) |  |
| `tower` | player.db | tower/migrations.py:19（tower.004）；重复定义 transaction_service.py:120 | 玩家爬塔进度与积分 | [03-combat.md](03-combat.md) |  |
| `tower_state_operations` | player.db | tower/migrations.py:33（tower.004）；重复定义 transaction_service.py:129 | 爬塔状态变更快照回执 | [03-combat.md](03-combat.md) |  |
| `unseal_data` | player.db | features/dufang/migrations.py（legacy.dufang.003） | 玩家解封（开箱）统计 | [02-economy-trade.md](02-economy-trade.md) |  |
| `world_boss_daily_limit_reset_operations` | player.db | boss/migrations.py:63（boss.004）；重复定义 transaction_service.py:1278 | 每日限额重置批处理回执 | [03-combat.md](03-combat.md) |  |
| `world_boss_daily_limit_reset_targets` | player.db | boss/migrations.py:69（boss.004）；重复定义 transaction_service.py:1285 | 每日限额重置目标明细 | [03-combat.md](03-combat.md) |  |
| `world_boss_manual_spawn_operations` | player.db | boss/migrations.py:57（boss.004）；重复定义 transaction_service.py:709 | 手动刷新 BOSS 回执 | [03-combat.md](03-combat.md) |  |
| `world_boss_state` | player.db | boss/migrations.py:39（boss.004）、:107（boss.007）；重复定义 transaction_service.py:511/699/815/1070、presentation/old_boss_info.py:41/57 | 世界 BOSS 全局状态快照 | [03-combat.md](03-combat.md) |  |
| `world_event_state` | player.db | world_events/migrations.py:11（world_events.002） | 玩家世界事件状态 | [03-combat.md](03-combat.md) |  |
| `xiangyuan_limit` | player.db | base.007 | 仙缘每日发送/领取次数 | [01-core.md](01-core.md) |  |
| `xiuxian_tasks` | player.db | tasks.001（legacy.tasks.001 亦建） | 修仙任务进度 | [01-core.md](01-core.md) | 03-combat.md |

### 4.3 trade.db（11 张）

| 表名 | 所在库 | 定义位置（权威） | 用途 | 分册 | 另见 |
|---|---|---|---|---|---|
| `auction_current` | trade.db | trade.001 | 当前拍卖 | [01-core.md](01-core.md) | 02-economy-trade.md |
| `auction_history` | trade.db | trade.001 | 拍卖历史 | [01-core.md](01-core.md) | 02-economy-trade.md |
| `auction_player_upload` | trade.db | trade.001 / auction.004 | 拍卖上架 | [01-core.md](01-core.md) | 02-economy-trade.md |
| `guishi_expired_order_operations` | trade.db | features/trade/migrations.py（trade.008） | 鬼市过期订单退款回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `guishi_immediate_match_requests` | trade.db | features/trade/migrations.py（trade.015） | 鬼市即时撮合请求状态 | [02-economy-trade.md](02-economy-trade.md) |  |
| `guishi_info` | trade.db | trade.003 | 柜市信息 | [01-core.md](01-core.md) | 02-economy-trade.md |
| `guishi_item` | trade.db | trade.003 | 柜市物品 | [01-core.md](01-core.md) |  |
| `guishi_match_operations` | trade.db | features/trade/migrations.py（trade.007） | 鬼市撮合操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `guishi_order_cancel_operations` | trade.db | features/trade/migrations.py（trade.006） | 鬼市撤单操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `guishi_order_create_operations` | trade.db | features/trade/migrations.py（trade.005） | 鬼市求购/摆摊下单操作的幂等回执 | [02-economy-trade.md](02-economy-trade.md) |  |
| `xianshi_item` | trade.db | trade.010 | 闲市挂单 | [01-core.md](01-core.md) | 02-economy-trade.md |

### 4.4 xiuxian_impart.db（8 张）

| 表名 | 所在库 | 定义位置（权威） | 用途 | 分册 | 另见 |
|---|---|---|---|---|---|
| `impart_battle_batch_operations` | xiuxian_impart.db | impart_pk/migrations.py:34（impart_pk.004）；重复定义 transaction_service.py:840/902 | 虚神界战斗批次回执 | [03-combat.md](03-combat.md) |  |
| `impart_card_compose_operations` | xiuxian_impart.db | features/impart/migrations.py:118（impart.007）；transaction_service.py:198/241 重复定义 | 传承卡合成回执 | [04-items-world.md](04-items-world.md) |  |
| `impart_card_disassemble_operations` | xiuxian_impart.db | features/impart/migrations.py:123（impart.007；精确列由 impart.011 补齐） | 传承卡分解回执 | [04-items-world.md](04-items-world.md) |  |
| `impart_cards` | xiuxian_impart.db | features/impart/migrations.py:47（impart.009）；features/impart/impart_data.py:42 重复定义 | 用户持有传承卡及数量 | [04-items-world.md](04-items-world.md) |  |
| `impart_crystal_draw_operations` | xiuxian_impart.db | features/impart/migrations.py:110（impart.007；精确列由 impart.011 补齐） | 结晶传承抽卡的幂等回执 | [04-items-world.md](04-items-world.md) |  |
| `impart_feature_migrations` | xiuxian_impart.db | features/impart/migrations.py:53（apply_impart，未列入 build_migrations） | 传承功能旧版迁移版本标记表 | [04-items-world.md](04-items-world.md) |  |
| `impart_legacy_crystal_operations` | xiuxian_impart.db | features/impart/migrations.py:173（impart.011） | 旧版结晶余额迁移回执 | [04-items-world.md](04-items-world.md) |  |
| `xiuxian_impart` | xiuxian_impart.db | impart.009（列由 impart.010 等追加） | 传音/水晶数据 | [01-core.md](01-core.md) | 04-items-world.md |

### 4.5 message.db（2 张）

| 表名 | 所在库 | 定义位置（权威） | 用途 | 分册 | 另见 |
|---|---|---|---|---|---|
| `messages` | message.db | message.001 infrastructure/database/message_store.py | 消息缓存 | [01-core.md](01-core.md) |  |
| `user_nicknames` | message.db | message.001 | 用户昵称缓存 | [01-core.md](01-core.md) |  |

### 4.6 跨库表（同一张表在多个库各建一份）（12 张）

| 表名 | 所在库 | 定义位置（权威） | 用途 | 分册 | 另见 |
|---|---|---|---|---|---|
| `admin_id_swap_step_receipts` | player.db（同时建于 trade.db 与 xiuxian_impart.db） | features/admin/migrations.py:14（legacy.admin.003） | QQ 交换分步回执（各库通用） | [02-economy-trade.md](02-economy-trade.md) |  |
| `admin_id_update_step_receipts` | player.db（同时建于 trade.db 与 xiuxian_impart.db） | features/admin/migrations.py:43（legacy.admin.005） | QQ 变更分步回执（各库通用） | [02-economy-trade.md](02-economy-trade.md) |  |
| `domain_outbox` | 5 个库均有 | platform.001 | 领域事件发件箱 | [01-core.md](01-core.md) |  |
| `impart_pk_feature_migrations` | xiuxian.db 与 player.db 与 xiuxian_impart.db | impart_pk/migrations.py:105 等 | 虚神界功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `natal_treasure_feature_migrations` | xiuxian.db 与 player.db | natal_treasure/migrations.py:80 | 本命法宝功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `operation_audit` | 5 个库均有 | platform.001 | 操作审计流水 | [01-core.md](01-core.md) |  |
| `operation_ledger` | 5 个库均有 | platform.001 infrastructure/database/migrations.py | 幂等台账 | [01-core.md](01-core.md) |  |
| `schema_migrations` | 5 个库各一张 | platform.001 game_migrations.py:25 | 迁移版本记录 | [01-core.md](01-core.md) |  |
| `tianti_training_feature_migrations` | xiuxian.db 与 player.db | tianti_training/migrations.py:28（tianti_training.001） | 天梯修炼功能迁移标记 | [03-combat.md](03-combat.md) |  |
| `training` | player.db 与 xiuxian.db | legacy.training.001（player）；tianti_training.008（game） | 天梯修炼状态 | [01-core.md](01-core.md) | 03-combat.md |
| `training_state_operations` | player.db 与 xiuxian.db | 同上 | 修炼状态变更回执 | [01-core.md](01-core.md) | 03-combat.md |
| `world_boss_full_refresh_operations` | xiuxian.db 与 player.db | boss/migrations.py:93（boss.005 建于 game_db；经 boss.004 链式调用在 player_db 同建）；重复定义 transaction_service.py:825 | 世界 BOSS 全量刷新回执 | [03-combat.md](03-combat.md) |  |

## 5. 梳理过程中发现的问题与待确认项

以下为各分册标注的事实性发现，供后续整改参考（详见对应分册）：

1. **迁移未收录**：`impart_feature_migrations`（`apply_impart` 不在 `build_migrations()` 清单）、`mixelixir_recipe_save_operations`、`mixelixir_recipe_sets`、partner/mentor 系列、lunhui 三张回执表、`training_completion_operations`、`boss_reward_operations` 等只在请求路径懒建，没有启动迁移。
2. **legacy 层即生产实现**：`compatibility/legacy_*.py` 被 `features/*/transaction_service.py` 直接导入转出，`_ensure_schema` 在每次事务内执行 `CREATE TABLE IF NOT EXISTS` + `ALTER`。156 张表中 44 张与权威定义列集合或列定义不同（如 `arena` 数值列在 legacy 中为 `TEXT DEFAULT '1000'`，权威为 `INTEGER`；`economy_log` legacy 缺 `event_id`），19 张仅有 legacy 定义。详见 `05-legacy-compat.md`。
3. **同一表多库并存**：`training`/`training_state_operations`（player.db 与 xiuxian.db）、`world_boss_full_refresh_operations`（boss.004 链式同时写两库）、`statistics`（player.db 为主，player/trade/impart 各有建表语句）。
4. **分库归属与代码提示不一致**：`xianshi_item`、`auction_current`、`auction_history` 等旧版在 trade.db，现权威迁移落在 xiuxian.db；`season_rank` 定义在 `message_store.py` 但实际落在 xiuxian.db。
5. **兜底 DDL 漂移**：`admin_item_grant_operations` 在 `admin/transaction_service.py:593` 的兜底 DDL 缺 `user_id`/`item_id`；`map_cooldown` 同文件两条 DDL 列不同。
6. **待确认项**：`activity_config_state`/`activity_config_operations` 所在库；`activity_boss_reward_claim_operations` 完整 DDL；各表 `status`/`action`/`role` 枚举取值（DDL 无 CHECK 约束）；`impart_project_meta.meta_key`、`impart_two_exp`、`reward_type` 等字段含义。各分册内以「待确认」标注。

## 6. 维护说明

- 本目录由 `docs-bk/` 承载，不在 `docs/` 公开玩法文档中；新增表时请在对应分册补充小节并更新本文件第 4 节目录。
- 重新抽取 DDL 清单可参考 `/tmp/xiuxian_ddl_extract.py` 的做法：正则匹配 `CREATE TABLE`，按括号配平截取完整语句，剔除 `IF`/`player_data` 等解析假阳性。
- 索引与 UNIQUE 约束的差异仅在 `05-legacy-compat.md` 中按列集合比对，未逐一比对索引，需要时请对照源码。
