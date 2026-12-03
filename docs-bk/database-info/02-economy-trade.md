# 数据库文档：经济与交易领域（02-economy-trade）

本文件覆盖分片 `/tmp/xiuxian_ddl_slices/02-economy-trade.json` 中的全部 115 个表名，涉及 bank（钱庄）、trade（仙肆/鬼市）、auction（拍卖）、dufang（赌坊）、stone_gift（灵石赠礼）、compensation（补偿/邀请奖励）、package_reward（礼包）、accessory_package（饰品礼包）、admin / admin_asset（管理后台）。

## 阅读说明

- **所在库判定依据**：`nonebot_plugin_xiuxian_2/plugin.py` 的 `migrations_for_database()` 及 `_PLAYER_DATABASE_MIGRATION_VERSIONS`、`_TRADE_DATABASE_MIGRATION_VERSIONS` 等版本集合，以及各模块 `transaction_service.py` / `repository.py` 中的 `ATTACH DATABASE ... AS player_data / impart_data / guishi_trade` 语句。运行时数据库文件：
  - `xiuxian.db`（game_db）：除下列之外的全部表。
  - `player.db`（player_db）：`trade.016`、`legacy.admin.003`、`legacy.admin.005`、`auction.006`、`auction.008`、`legacy.dufang.003/006/007`，以及以 `player_data` 别名附加后创建的表。
  - `trade.db`（trade_db）：`trade.003/005/006/007/008/015`、`auction.004`。
  - `xiuxian_impart.db`（impart_db）：本分片仅 `xiuxian_impart`。
  - `message.db`：本分片不涉及。
- **权威定义位置**：以 `plugin.py` 注册的迁移函数（`features/*/migrations.py` 或 `schema.py`）为准，并标注迁移版本号。`transaction_service.py`、`repository.py` 中的 `CREATE TABLE IF NOT EXISTS` 为运行时兜底建表，列定义可能与迁移版本不同，差异处在各表「定义位置」中注明。
- **含义标注**：「（推断）」表示根据列名、默认值、读写方式推断；「待确认」表示源码信息不足，未编造。
- **通用列**（各表字段表只写差异，含义以此处为准）：
  - `operation_id TEXT PRIMARY KEY`：幂等键，由调用方传入；重复提交时返回已有回执而不重复扣费或发放。
  - `payload TEXT NOT NULL`：请求参数的 JSON 序列化；幂等命中时用于比对参数，不一致则返回 `state_changed`。
  - `result_json` / `result TEXT NOT NULL`：操作结果 JSON，重复请求时直接回放。
  - `created_at` / `updated_at`：行创建/更新时间。`TIMESTAMP DEFAULT CURRENT_TIMESTAMP` 为 SQLite UTC 时间；`TEXT NOT NULL`（无默认）由应用层写入。
- **同构回执表公共模式**：
  - 模式 A（单表回执）：`operation_id` 主键 + `payload` + `result_json`（或 `result`）+ `created_at`。
  - 模式 B（前后值回执）：在模式 A 基础上增加 `previous_x / final_x / applied_delta` 三列，记录调整前值、调整后值与实际变化量。
  - 模式 C（批量子操作主表）：`operation_id` 主键 + `payload` + `total` + `status`（默认 `running`）+ `created_at` + `updated_at`，可附带 `completed`、`affected_users` 等进度列。
  - 模式 D（批次目标/进度明细表）：`operation_id` + `user_id` 复合主键 + `status`（默认 `pending`）+ `result_json` + 时间列；复合主键保证同一批次内每个玩家只处理一次。
- **分片中的三个伪表名**：`player_data`、`impart_data`、`guishi_trade` 是 `ATTACH DATABASE ... AS <别名>` 的 schema 前缀，不是真实表名，分别对应 `attached_schema_migrations`（player.db）、`xiuxian_impart`（xiuxian_impart.db）、`guishi_order_create_operations`（trade.db）。本文为每个分片表名都保留一个小节。
- **公共表（均在 xiuxian.db）**：`operation_ledger`、`operation_audit`（幂等与审计，联合主键 `operation_id + action`，`status` 取值 `started/applied/rejected/failed/needs_reconcile`）、`domain_outbox`、`economy_log`、`economy_operations`。各功能的 `*_operations` 回执表只是领域侧回执，涉及幂等/审计时以 `operation_ledger` / `economy_log` 为准。
- **跨库一致性**：只有 `ATTACH DATABASE`（`AttachedDatabaseUnitOfWork`、`uow.attach_database`）是真正的单事务；`CrossDatabaseCoordinator` 为逐步提交，失败时标记 `needs_reconcile` 并交给 `ReconcileService` 对账，不回滚已提交步骤。
- **大整数**：超过 int64 的整数由 `number_binding.bind_sqlite_param` 绑定为 TEXT/BLOB，不截断；金额列在 SQLite 中可能以文本形式存储。

## 概览

| 表名 | 所在库 | 权威定义位置 | 用途一句话 |
|---|---|---|---|
| player_data（伪表名，实为 attached_schema_migrations） | player.db | features/accessory_package/attached_migrations.py | 附加库（player.db）迁移版本记录 |
| accessory_package_operations | xiuxian.db | features/accessory_package/migrations.py（accessory_package.001） | 饰品礼包开启操作的幂等回执 |
| player_accessory | player.db | features/accessory_package/attached_migrations.py | 玩家饰品栏与饰品背包 |
| package_reward_operations | xiuxian.db | features/package_reward/migrations.py（package_reward.001） | 礼包奖励发放的幂等回执 |
| stone_gift_operations | xiuxian.db | features/stone_gift/migrations.py（stone_gift.001） | 灵石赠礼操作的幂等回执 |
| stone_gift_limits | xiuxian.db | features/stone_gift/schema.py LIMITS_DDL（stone_gift.002） | 灵石赠礼每日额度统计 |
| bank_feature_migrations | xiuxian.db | features/bank/migrations.py（bank.001） | 钱庄功能迁移版本记录 |
| bank_accounts | xiuxian.db | features/bank/migrations.py（bank.002） | 玩家钱庄存款账户 |
| bank_account_operations | xiuxian.db | features/bank/migrations.py（bank.002） | 钱庄账户变动回执（含本金与利息） |
| bank_account_legacy_migration_audit | xiuxian.db | features/bank/migrations.py（bank.003/004） | 旧钱庄数据迁移审计 |
| bank_deposit_operations | xiuxian.db | features/bank/transaction_service.py（运行时兜底建表） | 钱庄存入操作的幂等回执 |
| bank_withdrawal_operations | xiuxian.db | features/bank/transaction_service.py（运行时兜底建表） | 钱庄取出操作的幂等回执 |

| trade_feature_migrations | xiuxian.db | features/trade/migrations.py（trade.001） | 交易功能迁移版本记录 |
| trade_migrations | xiuxian.db | features/trade/trade_repository.py:322 | TradeRepository 旧库数据迁移记录 |
| trade_guishi_deposit_operations | xiuxian.db | features/trade/migrations.py（trade.002） | 鬼市存入灵石操作的幂等回执 |
| trade_guishi_withdraw_operations | xiuxian.db | features/trade/migrations.py（trade.004） | 鬼市取出灵石操作的幂等回执 |
| guishi_info | trade.db | features/trade/migrations.py（trade.003） | 鬼市账户（暂存灵石与暂存物品） |
| guishi_order_create_operations | trade.db | features/trade/migrations.py（trade.005） | 鬼市求购/摆摊下单操作的幂等回执 |
| guishi_trade（伪表名，同上表） | trade.db | features/trade/trade_repository.py:1522 | 同 guishi_order_create_operations |
| guishi_order_cancel_operations | trade.db | features/trade/migrations.py（trade.006） | 鬼市撤单操作的幂等回执 |
| guishi_match_operations | trade.db | features/trade/migrations.py（trade.007） | 鬼市撮合操作的幂等回执 |
| guishi_expired_order_operations | trade.db | features/trade/migrations.py（trade.008） | 鬼市过期订单退款回执 |
| guishi_take_item_operations | xiuxian.db | features/trade/migrations.py（trade.009） | 鬼市取出暂存物品回执 |
| xianshi_listing_operations | xiuxian.db | features/trade/migrations.py（trade.010） | 仙肆上架操作的幂等回执 |
| xianshi_plan_listing_operations | xiuxian.db | features/trade/migrations.py（trade.011） | 仙肆计划上架操作的幂等回执 |
| xianshi_removal_operations | xiuxian.db | features/trade/migrations.py（trade.012） | 仙肆下架操作的幂等回执 |
| xianshi_clear_operations | xiuxian.db | features/trade/migrations.py（trade.012） | 仙肆一键清空上架回执 |
| xianshi_name_removal_operations | xiuxian.db | features/trade/migrations.py（trade.012） | 仙肆按名称下架回执 |
| xianshi_item | xiuxian.db | features/trade/trade_repository.py:1769（trade.013） | 仙肆当前在售商品 |
| xianshi_operations | xiuxian.db | features/trade/migrations.py（trade.013） | 仙肆购买操作的幂等回执 |
| xianshi_stamina_operations | xiuxian.db | features/trade/migrations.py（trade.013） | 仙肆购买体力扣减回执 |
| xianshi_watchlist | xiuxian.db | features/trade/migrations.py（trade.014） | 仙肆商品关注列表 |
| xianshi_watch_operations | xiuxian.db | features/trade/migrations.py（trade.014） | 仙肆关注/取消关注回执 |
| statistics | player.db | features/auction/migrations.py:81（auction.006）、features/trade/migrations.py:98（trade.016） | 玩家交易/拍卖统计投影 |

| guishi_immediate_match_requests | trade.db | features/trade/migrations.py（trade.015） | 鬼市即时撮合请求状态 |
| auction_feature_migrations | xiuxian.db | features/auction/migrations.py（auction.001） | 拍卖功能迁移版本记录 |
| auction_sessions | xiuxian.db | features/auction/migrations.py（auction.001/002） | 拍卖场次 |
| auction_session_operations | xiuxian.db | features/auction/migrations.py（auction.001） | 开拍/结拍操作的幂等回执 |
| auction_current | xiuxian.db | features/auction/migrations.py:35（auction.002） | 当前拍卖场次在拍物品 |
| auction_history | xiuxian.db | features/auction/migrations.py:41（auction.002） | 拍卖成交历史 |
| auction_queue_operations | xiuxian.db | features/auction/migrations.py（auction.003） | 玩家报名拍卖操作的幂等回执 |
| auction_player_upload | trade.db | features/auction/migrations.py（auction.004） | 玩家拍卖等待区（已报名待上拍） |
| auction_bid_operations | xiuxian.db | features/auction/migrations.py（auction.005） | 玩家出价操作的幂等回执 |
| auction_bid_statistics_events | player.db | features/auction/migrations.py（auction.006） | 出价统计事件回放账本 |
| season_rank_event_receipts | player.db | features/auction/migrations.py（auction.006） | 赛季排行事件回执（幂等去重） |
| auction_settlement_operations | xiuxian.db | features/trade/trade_repository.py:1859 | 拍卖结算回执（按拍卖 ID 幂等） |
| auction_settlement_statistics_events | player.db | features/auction/migrations.py（auction.008） | 结算统计事件回放账本 |
| auction_pending_items | xiuxian.db | features/auction/migrations.py（auction.009） | 拍卖待领取物品 |
| auction_pending_claim_operations | xiuxian.db | features/auction/migrations.py（auction.009） | 待领取物品领取操作的幂等回执 |
| dufang_feature_migrations | xiuxian.db | features/dufang/migrations.py（legacy.dufang.001） | 赌坊功能迁移版本记录 |
| dufang_share_operations | xiuxian.db | features/dufang/migrations.py（legacy.dufang.002） | 赌坊分红操作主表 |
| dufang_share_progress | xiuxian.db | features/dufang/migrations.py（legacy.dufang.002） | 赌坊分红逐玩家进度 |
| unseal_data | player.db | features/dufang/migrations.py（legacy.dufang.003） | 玩家解封（开箱）统计 |
| dufang_share_player_receipts | player.db | features/dufang/migrations.py（legacy.dufang.003） | 玩家侧分红入账回执 |
| dufang_bets | xiuxian.db | features/dufang/migrations.py（legacy.dufang.004） | 赌坊下注记录 |
| dufang_bet_operations | xiuxian.db | features/dufang/migrations.py（legacy.dufang.004） | 赌坊下注操作的幂等回执 |
| dufang_payout_operations | xiuxian.db | features/dufang/migrations.py（legacy.dufang.004） | 赌坊派彩操作的幂等回执 |
| dufang_bet_resolutions | xiuxian.db | features/dufang/migrations.py（legacy.dufang.005） | 赌坊结算计划（幂等） |
| dufang_player_outbox | xiuxian.db | features/dufang/migrations.py（legacy.dufang.005） | 待投递到 player.db 的赌坊事件发件箱 |
| dufang_player_operation_receipts | player.db | features/dufang/migrations.py（legacy.dufang.006） | player.db 侧赌坊事件处理回执 |
| dufang_sharing_preferences | player.db | features/dufang/migrations.py（legacy.dufang.007） | 玩家分红分享开关 |

| compensation_feature_migrations | xiuxian.db | features/compensation/migrations.py:12（legacy.compensation.001，推断） | 补偿功能迁移版本记录 |
| reward_claims | xiuxian.db | features/compensation/migrations.py:19（legacy.compensation.002） | 补偿奖励领取记录（按玩家去重） |
| reward_claim_counters | xiuxian.db | features/compensation/migrations.py:25（legacy.compensation.002） | 补偿奖励领取人数计数 |
| invitation_reward_invites | xiuxian.db | features/compensation/migrations.py:34（legacy.compensation.003） | 邀请关系记录 |
| invitation_reward_claims | xiuxian.db | features/compensation/migrations.py:40（legacy.compensation.003） | 邀请奖励阶梯领取记录 |
| invitation_reward_operations | xiuxian.db | features/compensation/migrations.py:46（legacy.compensation.003） | 邀请奖励领取操作的幂等回执 |
| invitation_reward_definitions | xiuxian.db | features/compensation/migrations.py:56（legacy.compensation.004） | 邀请奖励阶梯定义 |
| compensation_definition_revisions | xiuxian.db | features/compensation/migrations.py:209（legacy.compensation.005） | 补偿定义版本号 |
| compensation_definitions | xiuxian.db | features/compensation/migrations.py:213（legacy.compensation.005） | 补偿定义（JSON） |
| compensation_definition_operations | xiuxian.db | features/compensation/migrations.py:218（legacy.compensation.005） | 补偿定义增删改操作的幂等回执 |
| compensation_legacy_migrations | xiuxian.db | features/compensation/migrations.py:235（迁移版本号待确认） | 旧补偿数据迁移快照 |
| compensation_reward_definition_revisions | xiuxian.db | features/compensation/migrations.py:364（legacy.compensation.006） | 奖励目录定义版本号 |
| compensation_reward_definitions | xiuxian.db | features/compensation/migrations.py:369（legacy.compensation.006） | 奖励目录定义（按奖励类型） |
| compensation_reward_catalog_migrations | xiuxian.db | features/compensation/migrations.py:375（legacy.compensation.006） | 旧礼包/兑换码数据迁移审计 |
| invitation_reward_migrations | xiuxian.db | features/compensation/migrations.py:98（legacy.compensation.007） | 旧邀请奖励数据迁移审计 |

| admin_feature_migrations | xiuxian.db | features/admin/migrations.py:10（legacy.admin.001，推断） | 管理后台功能迁移版本记录 |
| admin_id_swap_step_receipts | player.db（同时建于 trade.db、xiuxian_impart.db） | features/admin/migrations.py:14（legacy.admin.003） | QQ 交换分步回执（各库通用） |
| admin_id_swap_operations | xiuxian.db | features/admin/migrations.py:22（legacy.admin.004） | 两个 QQ 互换操作主表 |
| admin_id_update_step_receipts | player.db（同时建于 trade.db、xiuxian_impart.db） | features/admin/migrations.py:43（legacy.admin.005） | QQ 变更分步回执（各库通用） |
| admin_id_update_operations | xiuxian.db | features/admin/migrations.py:51（legacy.admin.006） | QQ 变更操作主表 |
| admin_qqid_batches | xiuxian.db | features/admin/migrations.py:71（legacy.admin.008） | QQ 批量变更批次 |
| admin_qqid_batch_requests | xiuxian.db | features/admin/migrations.py:82（legacy.admin.008） | 批次请求幂等回执 |
| admin_qqid_batch_entries | xiuxian.db | features/admin/migrations.py:86（legacy.admin.008） | 批次逐条目处理状态 |
| admin_player_status_reset_operations | xiuxian.db | features/admin/migrations.py:246（legacy.admin.001，推断） | 单玩家状态重置回执 |
| admin_player_status_batch_reset_operations | xiuxian.db | features/admin/migrations.py:251（legacy.admin.002） | 批量状态重置操作主表 |
| admin_player_status_batch_reset_progress | xiuxian.db | features/admin/migrations.py:267（legacy.admin.002） | 批量状态重置逐玩家进度 |
| admin_player_status_batch_reset_targets | xiuxian.db | features/admin/migrations.py:273（legacy.admin.002） | 批量状态重置目标清单 |
| admin_blackhouse_users | xiuxian.db | features/admin/migrations.py:429（legacy.admin.007） | 小黑屋名单 |
| admin_blackhouse_status_operations | xiuxian.db | features/admin/migrations.py:434（legacy.admin.007） | 小黑屋加入/移出回执 |
| admin_blackhouse_imports | xiuxian.db | features/admin/migrations.py:439（legacy.admin.007） | 小黑屋旧数据导入去重 |
| admin_level_change_operations | xiuxian.db | features/admin_asset/migrations.py:104 | 管理员调整境界的幂等回执 |
| admin_root_change_operations | xiuxian.db | features/admin_asset/migrations.py:109 | 管理员调整灵根的幂等回执 |
| admin_exp_adjustment_operations | xiuxian.db | features/admin_asset/migrations.py:67 | 管理员调整修为的回执 |
| economy_log | xiuxian.db | features/economy_ledger/migrations.py（economy_ledger.002） | 全仓经济变动审计日志 |
| admin_stone_adjustment_operations | xiuxian.db | features/admin_asset/migrations.py:11 | 管理员调整灵石的回执 |
| admin_item_grant_operations | xiuxian.db | features/admin_asset/migrations.py:94 | 管理员发放物品的回执 |
| admin_item_destroy_operations | xiuxian.db | features/admin_asset/migrations.py:85 | 管理员销毁物品的回执 |
| admin_item_batch_grant_operations | xiuxian.db | features/admin_asset/migrations.py:200 | 批量发放物品操作主表 |
| admin_item_batch_grant_progress | xiuxian.db | features/admin_asset/migrations.py:206 | 批量发放物品逐玩家进度 |
| admin_accessory_operations | xiuxian.db | features/admin_asset/migrations.py:126 | 管理员饰品操作的幂等回执 |
| admin_accessory_batch_operations | xiuxian.db | features/admin_asset/migrations.py:134 | 饰品批量操作主表 |
| admin_accessory_batch_progress | xiuxian.db | features/admin_asset/migrations.py:145 | 饰品批量操作逐玩家进度 |
| admin_accessory_batch_targets | xiuxian.db | features/admin_asset/migrations.py:152 | 饰品批量操作目标清单 |
| admin_impart_stone_operations | xiuxian.db | features/admin_asset/migrations.py:117 | 管理员调整传功灵石的回执 |
| impart_data（伪表名，实为 xiuxian_impart） | xiuxian_impart.db | features/admin/transaction_service.py:2040（兜底建表） | 传功录玩家灵石 |
| admin_impart_stone_batch_operations | xiuxian.db | features/admin_asset/migrations.py:167 | 传功灵石批量调整主表 |
| admin_impart_stone_batch_progress | xiuxian.db | features/admin_asset/migrations.py:178 | 传功灵石批量调整逐玩家进度 |
| admin_impart_stone_batch_targets | xiuxian.db | features/admin_asset/migrations.py:185 | 传功灵石批量调整目标清单 |
| admin_asset_feature_migrations | xiuxian.db | features/admin_asset/migrations.py:5 | 资产后台迁移版本记录 |
| admin_stone_batch_operations | xiuxian.db | features/admin_asset/migrations.py:34 | 灵石批量调整主表 |
| admin_stone_batch_progress | xiuxian.db | features/admin_asset/migrations.py:51 | 灵石批量调整逐玩家进度 |
| admin_exp_batch_adjustment_operations | xiuxian.db | features/admin_asset/migrations.py:76 | 修为批量调整回执 |
| admin_item_batch_operations | xiuxian.db | features/admin_asset/migrations.py:211 | 物品批量操作主表 |
| admin_item_batch_targets | xiuxian.db | features/admin_asset/migrations.py:221 | 物品批量操作目标清单 |

## 各表详解

说明：模式 A/B/C/D 的含义见「阅读说明」。字段表中「通用列」含义见「阅读说明 - 通用列」。

### 1. 饰品礼包（accessory_package）

#### player_data / attached_schema_migrations（player_data 为 ATTACH 别名前缀）

- 用途：记录通过 `ATTACH DATABASE player.db AS player_data` 方式对 player.db 执行的附加迁移版本及校验和，用于 `table_ready()` 之类的结构校验与幂等重放。
- 所在库：player.db。
- 定义位置：`features/accessory_package/attached_migrations.py:24/43/72`（同名表也被 `features/admin/transaction_service.py:1183`、`features/bank/transaction_service.py:140`、`features/dufang/transaction_service.py:99/293` 以 `CREATE TABLE IF NOT EXISTS player_data.attached_schema_migrations` 兜底创建）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 附加迁移版本号 |
| name | TEXT | NOT NULL | 迁移名称 |
| checksum | TEXT | NOT NULL | 迁移内容校验和（推断） |
| applied_at | TEXT | NOT NULL | 应用时间（应用层写入） |

- 索引：仅主键。
- 依赖：上游为各功能模块对 player.db 的附加迁移流程；下游为 `player_accessory` 等 player.db 中的附加表。

#### accessory_package_operations

- 用途：饰品礼包开启操作的幂等回执，记录发放的奖励、获得的饰品、开启前背包快照、状态与错误信息。
- 所在库：xiuxian.db。
- 定义位置：`features/accessory_package/migrations.py`（`accessory_package.001`）；运行时兜底 `features/accessory_package/repository.py:26/231`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 开启礼包的玩家 QQ |
| package_id | INTEGER | NOT NULL | 礼包 ID（对应礼包配置，推断） |
| quantity | INTEGER | NOT NULL | 开启数量 |
| rewards_json | TEXT | NOT NULL | 获得奖励的 JSON |
| accessories_json | TEXT | NOT NULL | 获得饰品的 JSON |
| before_json | TEXT | NOT NULL | 开启前饰品背包快照 JSON |
| status | TEXT | NOT NULL | 操作状态（取值待确认） |
| error | TEXT | NOT NULL DEFAULT '' | 错误信息，空串表示无错误 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| updated_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 更新时间 |

- 索引：仅主键。
- 依赖：上游为礼包配置（JSON 配置文件，具体文件待确认）；下游写入 player.db 的 `player_accessory`（跨库，经 ATTACH）。与 `operation_ledger`、`economy_log` 配合做幂等与审计。

#### player_accessory

- 用途：玩家饰品数据：已装备饰品与饰品背包。
- 所在库：player.db。
- 定义位置：`features/accessory_package/repository.py:245`（`CREATE TABLE player_accessory`，通过 `player_data` 别名附加后创建）；管理后台 `features/admin/transaction_service.py:1183` 以 `player_data.player_accessory` 兜底建表。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ |
| equipped | TEXT | 无 | 已装备饰品 JSON（推断） |
| bag | TEXT | 无 | 饰品背包 JSON（推断） |

- 索引：仅主键。
- 依赖：上游 `accessory_package_operations`、`admin_accessory_*`；下游为饰品战斗加成计算（具体模块待确认）。

### 2. 礼包奖励（package_reward）

#### package_reward_operations

- 用途：礼包奖励发放的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/package_reward/migrations.py`（`package_reward.001`）；运行时兜底 `features/package_reward/repository.py:20`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 QQ |
| package_id | INTEGER | NOT NULL | 礼包 ID |
| quantity | INTEGER | NOT NULL | 发放数量 |
| rewards_json | TEXT | NOT NULL | 实际发放奖励的 JSON |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：上游礼包配置；下游写入 `user_xiuxian.stone`、`back` 背包表（推断，按 rewards 内容而定）；与 `economy_log` 配合审计。

### 3. 灵石赠礼（stone_gift）

#### stone_gift_operations

- 用途：玩家之间赠送灵石的幂等回执，记录赠送总额、到账额与手续费。
- 所在库：xiuxian.db。
- 定义位置：`features/stone_gift/schema.py:33`（`stone_gift.001`，DDL 只在启动迁移执行，请求路径经 `table_ready()` 校验）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| sender_id | TEXT | NOT NULL | 赠送方 QQ |
| recipient_id | TEXT | NOT NULL | 接收方 QQ |
| gross_amount | INTEGER | NOT NULL | 赠送总额（含手续费） |
| net_amount | INTEGER | NOT NULL | 接收方到账金额 |
| fee_amount | INTEGER | NOT NULL | 手续费 |
| created_at | TEXT | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 xiuxian.db `user_xiuxian.stone`（扣赠送方、加接收方）；上游受 `stone_gift_limits` 额度约束；下游 `economy_log` 审计。

#### stone_gift_limits

- 用途：按日统计每个玩家的赠礼送出/接收金额，用于每日限额。
- 所在库：xiuxian.db。
- 定义位置：`features/stone_gift/schema.py:44` LIMITS_DDL（`stone_gift.002`）。分片 JSON 中该表的 `ddl` 字段是 docstring 片段，不是真实 DDL。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| limit_date | TEXT | NOT NULL, PK | 限额日期（与 user_id 组成主键） |
| user_id | TEXT | NOT NULL, PK | 玩家 QQ |
| sent_amount | INTEGER | NOT NULL DEFAULT 0 | 当日累计送出金额 |
| received_amount | INTEGER | NOT NULL DEFAULT 0 | 当日累计接收金额 |
| updated_at | TEXT | DEFAULT CURRENT_TIMESTAMP | 更新时间 |

- 索引：主键 `(limit_date, user_id)`。
- 依赖：上游 `stone_gift_operations` 的赠送请求；读取方式为按日期批量查询多个用户的额度。

### 4. 钱庄（bank）

钱庄模块的 `BankTransactionService` 打开 `_game_database`，在需要时 `ATTACH DATABASE player.db AS player_data`；存款与钱包之间通过 `user_xiuxian.stone` 结算。

#### bank_feature_migrations

- 用途：钱庄功能迁移版本记录。
- 所在库：xiuxian.db（注意：分片 `db_hints` 标为 player_db，但迁移注释明确为 game-db-owned，且 `migrations_for_database` 未把 bank.* 划入 player_db）。
- 定义位置：`features/bank/migrations.py:9`（`bank.001`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本号，如 `bank.001` |

- 索引：仅主键。
- 依赖：无。

#### bank_accounts

- 用途：玩家钱庄账户，记录存款与银行等级。
- 所在库：xiuxian.db。
- 定义位置：`features/bank/migrations.py:16`（`bank.002`，注释「game-db-owned」）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ |
| saved_stone | INTEGER | NOT NULL | 存款本金 |
| bank_level | TEXT | NOT NULL | 银行等级（取值来自钱庄配置，待确认） |
| updated_at | TEXT | NOT NULL | 更新时间（应用层写入） |

- 索引：仅主键。
- 依赖：上游 `bank_deposit_operations`、`bank_withdrawal_operations`；与 `user_xiuxian.stone` 互换资金。

#### bank_account_operations

- 用途：钱庄账户变动回执（存入/取出），记录本金、利息与变动后余额。
- 所在库：xiuxian.db。
- 定义位置：`features/bank/migrations.py:21`（`bank.002`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 QQ |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| deposited | INTEGER | NOT NULL | 本次存入金额（取出时含义待确认） |
| interest | INTEGER | NOT NULL | 利息金额 |
| wallet_after | INTEGER | NOT NULL | 变动后钱包灵石 |
| saved_after | INTEGER | NOT NULL | 变动后存款 |
| created_at | TEXT | NOT NULL | 创建时间（应用层写入） |

- 索引：仅主键。
- 依赖：上游 `bank_accounts`、`user_xiuxian.stone`；下游 `economy_log`。

#### bank_account_legacy_migration_audit

- 用途：旧版钱庄数据（旧表）迁移到 `bank_accounts` 的审计记录。
- 所在库：xiuxian.db。
- 定义位置：`features/bank/migrations.py:121/218`（`bank.003`、`bank.004`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| source_table | TEXT | PRIMARY KEY | 旧来源表名 |
| source_rows | INTEGER | NOT NULL | 旧表行数 |
| imported_rows | INTEGER | NOT NULL | 导入行数 |
| retained_rows | INTEGER | NOT NULL | 保留（未覆盖）的行数 |
| applied_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 执行时间 |

- 索引：仅主键。
- 依赖：上游旧钱庄表（已废弃）；下游 `bank_accounts`。

#### bank_deposit_operations

- 用途：钱庄存入操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/bank/transaction_service.py:49/106`（运行时兜底建表，无迁移版本）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| deposited | INTEGER | NOT NULL | 存入金额 |
| interest | INTEGER | NOT NULL | 利息 |
| wallet_stone | INTEGER | NOT NULL | 存入后钱包灵石 |
| saved_stone | INTEGER | NOT NULL | 存入后存款 |
| saved_at | TEXT | NOT NULL | 存入时间（应用层写入） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `user_xiuxian.stone`、`bank_accounts`；下游 `economy_log`。

#### bank_withdrawal_operations

- 用途：钱庄取出操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/bank/transaction_service.py:224/274`（运行时兜底建表）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| withdrawn | INTEGER | NOT NULL | 取出金额 |
| interest | INTEGER | NOT NULL | 利息 |
| wallet_stone | INTEGER | NOT NULL | 取出后钱包灵石 |
| saved_stone | INTEGER | NOT NULL | 取出后存款 |
| saved_at | TEXT | NOT NULL | 取出时间（应用层写入，列名沿用） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：同 `bank_deposit_operations`。

### 5. 交易：公共与鬼市（trade）

鬼市账户与订单存放在 trade.db（`guishi_info`、`guishi_item`、各 `guishi_*_operations`、`guishi_immediate_match_requests`），而玩家钱包在 xiuxian.db 的 `user_xiuxian.stone`。`TradeRepository` 以 xiuxian.db 为主连接，执行 `ATTACH DATABASE trade.db AS guishi_trade` 后在同一事务内同时写两个库（单事务，ATTACH 方式）；摆摊下单路径即如此（`trade_repository.py:1517-1518`）。求购下单与撮合路径则直接以 trade.db 为主连接（`trade_repository.py:1306/1407/1638`），只操作 trade.db 内的暂存灵石，不直接触碰 xiuxian.db。

#### trade_feature_migrations

- 用途：交易功能迁移版本记录。
- 所在库：xiuxian.db（`trade.001` 等非 trade.db 版本写入）；trade.db 中不创建此表。
- 定义位置：`features/trade/migrations.py:5/123/146/168/203/221`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本号，`trade.001` 至 `trade.016` |

- 索引：仅主键。
- 依赖：无。

#### trade_migrations

- 用途：`TradeRepository.initialize()` 把旧 trade.db 中的 `xianshi_item`、`auction_current`、`auction_history` 迁入 xiuxian.db 时的去重记录。
- 所在库：xiuxian.db（分片 `db_hints` 标为 trade_db，但 DDL 在 `self._database` 即 xiuxian.db 连接上执行）。
- 定义位置：`features/trade/trade_repository.py:322`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| migration_id | TEXT | PRIMARY KEY | 迁移标识，如 `xianshi_item_from_trade_db_v1` |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读取旧 trade.db（以 `legacy_trade` 别名附加）的 `xianshi_item`、`auction_current`、`auction_history`；写入 xiuxian.db 同名表。

#### trade_guishi_deposit_operations

- 用途：向鬼市账户存入灵石的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/trade/migrations.py:11`（`trade.002`）；另见 `features/trade/guishi_deposit_repository.py`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| user_id | TEXT | NOT NULL | 玩家 QQ |
| amount | INTEGER | NOT NULL | 存入金额 |
| stored_balance | INTEGER | NOT NULL | 存入后鬼市暂存灵石 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：扣减 xiuxian.db `user_xiuxian.stone`，增加 trade.db `guishi_info.stored_stone`（跨库）；下游 `economy_log`。

#### trade_guishi_withdraw_operations

- 用途：从鬼市账户取出灵石的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/trade/migrations.py:27`（`trade.004`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| user_id | TEXT | NOT NULL | 玩家 QQ |
| amount | INTEGER | NOT NULL | 取出金额 |
| fee | INTEGER | NOT NULL | 手续费 |
| actual_amount | INTEGER | NOT NULL | 实际到钱包金额 |
| stored_balance | INTEGER | NOT NULL | 取出后鬼市暂存灵石 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：减少 trade.db `guishi_info.stored_stone`，增加 xiuxian.db `user_xiuxian.stone`（跨库）；下游 `economy_log`。

#### guishi_info

- 用途：鬼市账户：暂存灵石与暂存物品（JSON）。
- 所在库：trade.db。
- 定义位置：`features/trade/migrations.py:20`（`trade.003`）；旧版 `infrastructure/database/game_storage.py:3191` 的 `TradeDataManager` 亦在 trade.db 创建同名表。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ |
| stored_stone | INTEGER | DEFAULT 0 | 暂存灵石（经 `xiuxian_int_store` 编码，大数可能为 TEXT） |
| items | TEXT | DEFAULT '{}' | 暂存物品 JSON，键为物品 ID（推断） |

- 索引：仅主键。
- 依赖：上游 `trade_guishi_deposit/withdraw_operations`、`guishi_order_create_operations`（下单冻结灵石）、撮合与取消退款；下游 `guishi_take_item_operations`。

#### guishi_trade / guishi_order_create_operations（guishi_trade 为 ATTACH 别名前缀）

- 用途：鬼市求购/摆摊下单操作的幂等回执，记录创建的订单号与冻结金额。
- 所在库：trade.db。
- 定义位置：`features/trade/migrations.py:36`（`trade.005`）；运行时兜底 `features/trade/trade_repository.py:1411`（直接连接 trade.db）与 `:1522`（`guishi_trade.` 前缀，ATTACH 方式）。分片名 `guishi_trade` 即后者，与本表相同。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | `[user_id, item_id, item_name, price, quantity, max_orders]` 的 JSON |
| order_id | TEXT | NOT NULL | 创建的订单号（`guishi_item.id`） |
| order_type | TEXT | NOT NULL | `qiugou`（求购）或 `baitan`（摆摊） |
| amount | INTEGER | NOT NULL | 冻结金额（求购为总价；摆摊时为 0 或手续费，推断） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 trade.db `guishi_item`、`guishi_info.stored_stone`；摆摊路径同时涉及 xiuxian.db 背包 `back`（跨库 ATTACH）。

#### guishi_order_cancel_operations

- 用途：鬼市撤单操作的幂等回执。
- 所在库：trade.db。
- 定义位置：`features/trade/migrations.py:45`（`trade.006`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| order_id | TEXT | NOT NULL | 被撤销的订单号 |
| order_type | TEXT | NOT NULL | 订单类型（qiugou/baitan） |
| user_id | TEXT | NOT NULL | 订单所有者 QQ |
| goods_id | INTEGER | NOT NULL | 物品 ID |
| item_name | TEXT | NOT NULL | 物品名称 |
| goods_type | TEXT | NOT NULL | 物品类型 |
| refunded_quantity | INTEGER | NOT NULL | 退回数量 |
| refunded_stone | INTEGER | NOT NULL | 退回灵石 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 trade.db `guishi_item`、`guishi_info`。

#### guishi_match_operations

- 用途：鬼市撮合操作的幂等回执（模式 A）。
- 所在库：trade.db。
- 定义位置：`features/trade/migrations.py:56`（`trade.007`）；运行时兜底 `features/trade/trade_repository.py:1642`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| result | TEXT | NOT NULL | 撮合结果 JSON（`result.__dict__` 序列化） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 trade.db `guishi_item`、`guishi_info`。

#### guishi_expired_order_operations

- 用途：鬼市过期订单自动退款回执。
- 所在库：trade.db。
- 定义位置：`features/trade/migrations.py:64`（`trade.008`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| order_id | TEXT | NOT NULL | 过期订单号 |
| user_id | TEXT | NOT NULL | 订单所有者 QQ |
| goods_id | INTEGER | NOT NULL | 物品 ID |
| item_name | TEXT | NOT NULL | 物品名称 |
| goods_type | TEXT | NOT NULL | 物品类型 |
| refunded_quantity | INTEGER | NOT NULL | 退回数量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 trade.db `guishi_item`、`guishi_info`。

#### guishi_take_item_operations

- 用途：玩家从鬼市暂存区取出物品的回执。
- 所在库：xiuxian.db。
- 定义位置：`features/trade/migrations.py:74`（`trade.009`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 QQ |
| goods_id | INTEGER | NOT NULL | 物品 ID |
| item_name | TEXT | NOT NULL | 物品名称 |
| goods_type | TEXT | NOT NULL | 物品类型 |
| quantity | INTEGER | NOT NULL | 取出数量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：上游 trade.db `guishi_info.items`（跨库）；下游 xiuxian.db 背包表 `back`（推断）。

#### guishi_immediate_match_requests

- 用途：鬼市即时撮合请求的状态记录，保留拒绝原因与关联订单。
- 所在库：trade.db。
- 定义位置：`features/trade/migrations.py:83`（`trade.015`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| order_id | TEXT | PRIMARY KEY | 发起即时撮合的订单号 |
| order_type | TEXT | NOT NULL | 订单类型 |
| user_id | TEXT | NOT NULL | 玩家 QQ |
| status | TEXT | NOT NULL DEFAULT 'pending' | 请求状态（其他取值待确认） |
| reason | TEXT | NOT NULL DEFAULT '' | 拒绝原因（业务失败契约中的 `reason`） |
| subject | TEXT | NOT NULL DEFAULT '' | 拒绝所针对的对象（业务失败契约中的 `subject`） |
| qiugou_order_id | TEXT | NOT NULL DEFAULT '' | 关联的求购订单号 |
| baitan_order_id | TEXT | NOT NULL DEFAULT '' | 关联的摆摊订单号 |

- 索引：仅主键。
- 依赖：trade.db `guishi_item` 中的求购/摆摊订单。

### 6. 交易：仙肆（xianshi）

仙肆表全部位于 xiuxian.db。`TradeRepository.ensure_schema()`（`trade_repository.py:1766`）在 xiuxian.db 连接上兜底创建 `xianshi_item`、`xianshi_operations`、`xianshi_stamina_operations`。上架时从背包 `back` 扣除物品并扣体力（`user_xiuxian.user_stamina`），购买时扣买家 `stone`、加上卖家 `stone`。

#### xianshi_listing_operations

- 用途：仙肆上架操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/trade/migrations.py:107`（`trade.010`）；运行时兜底 `features/trade/trade_repository.py:496`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| seller_id | TEXT | NOT NULL | 卖家 QQ |
| goods_id | INTEGER | NOT NULL | 物品 ID |
| name | TEXT | NOT NULL | 物品名称 |
| goods_type | TEXT | NOT NULL | 物品类型 |
| price | INTEGER | NOT NULL | 单价 |
| requested_quantity | INTEGER | NOT NULL | 请求上架数量 |
| listed_quantity | INTEGER | NOT NULL | 实际上架数量 |
| fee_charged | INTEGER | NOT NULL | 上架手续费 |
| stamina_cost | INTEGER | NOT NULL DEFAULT 0 | 体力消耗 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `back`、`user_xiuxian.user_stamina`；写入 `xianshi_item`；下游 `economy_log`。

#### xianshi_plan_listing_operations

- 用途：仙肆按计划批量上架操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/trade/migrations.py:129`（`trade.011`）；运行时兜底 `features/trade/trade_repository.py:712`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| seller_id | TEXT | NOT NULL | 卖家 QQ |
| listing_plan | TEXT | NOT NULL | 上架计划 JSON |
| listed_quantity | INTEGER | NOT NULL | 实际上架总数 |
| fee_charged | INTEGER | NOT NULL | 手续费合计 |
| stamina_cost | INTEGER | NOT NULL DEFAULT 0 | 体力消耗合计 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：同 `xianshi_listing_operations`。

#### xianshi_removal_operations

- 用途：仙肆下架操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/trade/migrations.py:152`（`trade.012`）；运行时兜底 `features/trade/trade_repository.py:913`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| listing_id | TEXT | NOT NULL | 上架记录 ID（`xianshi_item.id`） |
| seller_id | TEXT | NOT NULL | 卖家 QQ |
| goods_id | INTEGER | NOT NULL | 物品 ID |
| name | TEXT | NOT NULL | 物品名称 |
| goods_type | TEXT | NOT NULL | 物品类型 |
| refunded_quantity | INTEGER | NOT NULL | 退回背包的数量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `xianshi_item`、`back`。

#### xianshi_clear_operations

- 用途：一键清空个人全部上架的回执。
- 所在库：xiuxian.db。
- 定义位置：`features/trade/migrations.py:158`（`trade.012`）；运行时兜底 `features/trade/trade_repository.py:1005`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| listing_count | INTEGER | NOT NULL | 下架的上架记录数 |
| refunded_quantity | INTEGER | NOT NULL | 退回物品总数 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `xianshi_item`、`back`。

#### xianshi_name_removal_operations

- 用途：按物品名称下架的回执。
- 所在库：xiuxian.db。
- 定义位置：`features/trade/migrations.py:163`（`trade.012`）；运行时兜底 `features/trade/trade_repository.py:1104`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| seller_id | TEXT | NOT NULL | 卖家 QQ |
| item_name | TEXT | NOT NULL | 物品名称 |
| requested_quantity | INTEGER | NOT NULL | 请求下架数量 |
| removed_quantity | INTEGER | NOT NULL | 实际下架数量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `xianshi_item`、`back`。

#### xianshi_item

- 用途：仙肆当前在售商品列表。`user_id='0'` 表示系统无限商品（`game_storage.py:3256`）。
- 所在库：xiuxian.db（分片 `db_hints` 标为 trade_db，是旧版位置；旧 trade.db 中可能残留同名旧表，运行时权威在 xiuxian.db）。
- 定义位置：`features/trade/migrations.py:175`（`trade.013`）；运行时兜底 `features/trade/trade_repository.py:1769`；旧版 `infrastructure/database/game_storage.py:3164`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | TEXT | PRIMARY KEY | 上架记录 ID |
| user_id | TEXT | 无 | 卖家 QQ，`'0'` 为系统商品 |
| goods_id | INTEGER | 无 | 物品 ID |
| name | TEXT | 无 | 物品名称 |
| type | TEXT | 无 | 物品类型 |
| price | INTEGER | 无 | 单价 |
| quantity | INTEGER | 无 | 在售数量 |

- 索引：仅主键。
- 依赖：上游各上架/下架回执表；下游 `xianshi_operations` 购买、`xianshi_watchlist` 关注提醒。

#### xianshi_operations

- 用途：仙肆购买操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/trade/migrations.py:180`（`trade.013`）；运行时兜底 `features/trade/trade_repository.py:1782`（并对旧表补加三个 stamina 列）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| listing_id | TEXT | NOT NULL | 被购买的上架记录 ID |
| buyer_id | TEXT | NOT NULL | 买家 QQ |
| seller_id | TEXT | NOT NULL | 卖家 QQ |
| goods_id | INTEGER | NOT NULL | 物品 ID |
| name | TEXT | NOT NULL | 物品名称 |
| goods_type | TEXT | NOT NULL | 物品类型 |
| quantity | INTEGER | NOT NULL | 购买数量 |
| total_cost | INTEGER | NOT NULL | 总价 |
| stamina_operation_id | TEXT | NOT NULL DEFAULT '' | 对应的体力扣减回执 ID |
| stamina_cost | INTEGER | NOT NULL DEFAULT 0 | 体力消耗 |
| stamina_charged | INTEGER | NOT NULL DEFAULT 0 | 是否已扣体力（0/1，推断） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `xianshi_item`、`user_xiuxian.stone`（买卖双方）、`user_stamina`、`back`；关联 `xianshi_stamina_operations`；下游 `economy_log`。

#### xianshi_stamina_operations

- 用途：仙肆购买时体力扣减的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/trade/migrations.py:199`（`trade.013`）；运行时兜底 `features/trade/trade_repository.py:1811`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| buyer_id | TEXT | NOT NULL | 买家 QQ |
| stamina_cost | INTEGER | NOT NULL | 体力消耗 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `user_xiuxian.user_stamina`。

#### xianshi_watchlist

- 用途：玩家的仙肆商品关注列表。
- 所在库：xiuxian.db。
- 定义位置：`features/trade/migrations.py:211`（`trade.014`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | NOT NULL, PK | 玩家 QQ |
| goods_name | TEXT | NOT NULL COLLATE NOCASE, PK | 关注的物品名称（不区分大小写） |
| created_at | TEXT | NOT NULL | 关注时间（应用层写入） |

- 索引：主键 `(user_id, goods_name)`。
- 依赖：上游 `xianshi_watch_operations`；下游与 `xianshi_item.name` 比对做上架提醒。

#### xianshi_watch_operations

- 用途：关注/取消关注操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/trade/migrations.py:216`（`trade.014`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 QQ |
| action | TEXT | NOT NULL | 动作（关注/取消关注，取值待确认） |
| goods_name | TEXT | NOT NULL | 物品名称 |
| result | TEXT | NOT NULL | 结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `xianshi_watchlist`。

### 7. 拍卖（auction）

拍卖的场次、在拍物品、历史、出价回执在 xiuxian.db；玩家报名等待区 `auction_player_upload` 在 trade.db；统计投影在 player.db。出价在 xiuxian.db 内直接扣/退 `user_xiuxian.stone`（`trade_repository.py:1964-1969`），单库事务。

#### auction_feature_migrations

- 用途：拍卖功能迁移版本记录。
- 所在库：xiuxian.db。
- 定义位置：`features/auction/migrations.py:8/47/74/153`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本号，`auction.001` 至 `auction.009` |

- 索引：仅主键。
- 依赖：无。

#### auction_sessions

- 用途：拍卖场次，记录状态、起止时间、物品数与结算信息。
- 所在库：xiuxian.db。
- 定义位置：`features/auction/migrations.py:15`（`auction.001` 建，`auction.002` 补 `settled_at` 列）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| session_id | TEXT | PRIMARY KEY | 场次 ID |
| status | TEXT | NOT NULL | 场次状态，含 `active`（其余取值待确认） |
| start_time | REAL | NOT NULL | 开拍时间（Unix 时间戳） |
| end_time | REAL | NOT NULL | 结拍时间（Unix 时间戳） |
| items_count | INTEGER | NOT NULL | 本场物品数 |
| start_operation_id | TEXT | NOT NULL UNIQUE | 开拍操作 ID（关联 `auction_session_operations`） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| finish_operation_id | TEXT | 无 | 结拍操作 ID |
| settled_at | REAL | 无 | 结算完成时间（`auction.002` 补加） |

- 索引：主键；`start_operation_id` 唯一；部分唯一索引 `auction_one_active_session ON auction_sessions(status) WHERE status='active'`（同一时间只能有一个进行中场次）。
- 依赖：上游 `auction_session_operations`；下游 `auction_current`、`auction_history`、`auction_settlement_operations`。

#### auction_session_operations

- 用途：开拍/结拍操作的幂等回执（模式 A，结果列名为 `result`）。
- 所在库：xiuxian.db。
- 定义位置：`features/auction/migrations.py:30`（`auction.001`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| action | TEXT | NOT NULL | 动作（开拍/结拍，取值待确认） |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| result | TEXT | NOT NULL | 结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `auction_sessions`。

#### auction_current

- 用途：当前拍卖场次在拍物品及当前出价。
- 所在库：xiuxian.db（分片 `db_hints` 标为 trade_db 是旧版位置；`trade_migrations` 记录的迁移即把旧 trade.db 数据迁入 xiuxian.db）。
- 定义位置：`features/auction/migrations.py:35`（`auction.002`）；运行时兜底 `features/trade/trade_repository.py:1821`；旧版 `infrastructure/database/game_storage.py:3212`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | TEXT | PRIMARY KEY | 拍卖品 ID |
| item_id | INTEGER | NOT NULL | 物品 ID |
| name | TEXT | NOT NULL | 物品名称 |
| start_price | INTEGER | NOT NULL | 起拍价 |
| current_price | INTEGER | NOT NULL | 当前价 |
| seller_id | TEXT | NOT NULL | 卖家 QQ（系统拍卖为系统账号，推断） |
| seller_name | TEXT | NOT NULL | 卖家名称 |
| bids | TEXT | DEFAULT '{}' | 出价记录 JSON（出价人 QQ 到金额） |
| bid_times | TEXT | DEFAULT '{}' | 出价时间 JSON（出价人 QQ 到时间） |
| is_system | INTEGER | DEFAULT 0 | 是否系统拍卖品（0/1） |
| last_bid_time | REAL | DEFAULT NULL | 最后出价时间 |

- 索引：仅主键。
- 依赖：上游 `auction_sessions`、`auction_player_upload`（trade.db，跨库读取后写入）、`auction_bid_operations`；下游 `auction_history`、`auction_settlement_operations`。

#### auction_history

- 用途：拍卖成交/流拍历史。
- 所在库：xiuxian.db（同 `auction_current`，旧版在 trade.db）。
- 定义位置：`features/auction/migrations.py:41`（`auction.002`）；运行时兜底 `features/trade/trade_repository.py:1838`；旧版 `infrastructure/database/game_storage.py:3229`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 自增主键 |
| auction_id | TEXT | NOT NULL | 拍卖品 ID |
| item_id | INTEGER | NOT NULL | 物品 ID |
| item_name | TEXT | NOT NULL | 物品名称 |
| start_price | INTEGER | NOT NULL | 起拍价 |
| final_price | INTEGER | 无 | 成交价（流拍可为空） |
| seller_id | TEXT | NOT NULL | 卖家 QQ |
| seller_name | TEXT | NOT NULL | 卖家名称 |
| winner_id | TEXT | 无 | 得标者 QQ（流拍为空） |
| winner_name | TEXT | 无 | 得标者名称 |
| status | TEXT | NOT NULL | 结果状态（成交/流拍，取值待确认） |
| fee | INTEGER | 无 | 手续费 |
| seller_earnings | INTEGER | 无 | 卖家所得 |
| start_time | REAL | NOT NULL | 开拍时间 |
| end_time | REAL | NOT NULL | 结拍时间 |

- 索引：仅主键。
- 依赖：上游 `auction_current`、`auction_settlement_operations`。

#### auction_queue_operations

- 用途：玩家报名拍卖操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/auction/migrations.py:53`（`auction.003`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| action | TEXT | NOT NULL | 动作（报名/取消报名，推断） |
| user_id | TEXT | NOT NULL | 玩家 QQ |
| item_id | INTEGER | NOT NULL | 物品 ID |
| item_name | TEXT | NOT NULL | 物品名称 |
| start_price | INTEGER | NOT NULL | 起拍价 |
| user_name | TEXT | NOT NULL | 玩家名称 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 trade.db `auction_player_upload`（跨库）与 xiuxian.db `back`。

#### auction_player_upload

- 用途：玩家拍卖等待区（已报名、待进入场次的物品）。
- 所在库：trade.db。
- 定义位置：`features/auction/migrations.py:62`（`auction.004`）；旧版 `infrastructure/database/game_storage.py:3200`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | NOT NULL, PK | 玩家 QQ |
| item_id | INTEGER | NOT NULL, PK | 物品 ID（同一玩家同一物品只能登记一条） |
| item_name | TEXT | NOT NULL | 物品名称 |
| start_price | INTEGER | NOT NULL | 起拍价 |
| user_name | TEXT | NOT NULL | 玩家名称 |

- 索引：主键 `(user_id, item_id)`。
- 依赖：上游 `auction_queue_operations`；下游开拍时迁入 xiuxian.db `auction_current`。

#### auction_bid_operations

- 用途：玩家出价操作的幂等回执，记录本次出价、实际扣款与被退还的上一位出价人。
- 所在库：xiuxian.db。
- 定义位置：`features/auction/migrations.py:70`（`auction.005`）；运行时兜底 `features/trade/trade_repository.py:1944`（分片 `db_hints` 标为 trade_db 有误）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | `[auction_id, bidder_id, bid_price, expected_price, expected_bids]` JSON |
| auction_id | TEXT | 无 | 拍卖品 ID |
| bidder_id | TEXT | 无 | 出价人 QQ |
| bid_price | INTEGER | 无 | 出价金额 |
| debit | INTEGER | 无 | 本次实际扣款（出价减去该玩家此前出价） |
| refunded_bidder | TEXT | 无 | 被退还的上一位出价人 QQ（无则空串） |
| refunded_amount | INTEGER | 无 | 退还金额（无则 0） |

- 索引：仅主键。
- 依赖：读写 `auction_current`、`user_xiuxian.stone`；下游 `economy_log`、player.db 统计投影。

#### statistics

- 用途：玩家交易/拍卖统计投影（player.db），以玩家为主键，各统计项通过 `ALTER TABLE ADD COLUMN` 逐步补加，默认 0。
- 所在库：player.db。
- 定义位置：`features/auction/migrations.py:81`（`auction.006`，建表并补加出价统计列）、`features/trade/migrations.py:98`（`trade.016`，补加鬼市撮合统计列 `GUISHI_MATCH_STATISTICS`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ |
| 其余统计列 | INTEGER | DEFAULT 0 | 由 `GUISHI_MATCH_STATISTICS` 与拍卖统计列清单动态补加，具体列名待确认 |

- 索引：仅主键。
- 依赖：上游 `auction_bid_statistics_events`、`auction_settlement_statistics_events`、鬼市撮合统计（trade.016）；数据来源为 xiuxian.db/trade.db 的业务表（跨库投影，非单事务）。

#### auction_bid_statistics_events

- 用途：出价统计事件回放账本，按操作与事件键去重，保证统计只累加一次。
- 所在库：player.db。
- 定义位置：`features/auction/migrations.py:88`（`auction.006`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK | 操作 ID |
| event_key | TEXT | NOT NULL, PK | 事件键（统计项名，推断） |
| user_id | TEXT | NOT NULL | 玩家 QQ |
| increment | INTEGER | NOT NULL | 累加值 |
| created_at | TEXT | NOT NULL | 创建时间（应用层写入） |

- 索引：主键 `(operation_id, event_key)`。
- 依赖：上游 xiuxian.db `auction_bid_operations`；下游 `statistics`。

#### season_rank_event_receipts

- 用途：赛季排行事件回执，防止同一事件重复计入。
- 所在库：player.db。
- 定义位置：`features/auction/migrations.py:97`（`auction.006`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| event_id | TEXT | PRIMARY KEY | 事件 ID |
| payload_hash | TEXT | NOT NULL | 事件内容哈希 |
| created_at | TEXT | NOT NULL | 创建时间（应用层写入） |

- 索引：仅主键。
- 依赖：上游拍卖出价/结算事件；下游赛季排行模块（具体表待确认）。

#### auction_settlement_statistics_events

- 用途：拍卖结算统计事件回放账本，按事件与事件键去重。
- 所在库：player.db。
- 定义位置：`features/auction/migrations.py:128`（`auction.008`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| event_id | TEXT | NOT NULL, PK | 事件 ID |
| event_key | TEXT | NOT NULL, PK | 事件键 |
| user_id | TEXT | NOT NULL | 玩家 QQ |
| increment | INTEGER | NOT NULL | 累加值 |
| created_at | TEXT | NOT NULL | 创建时间（应用层写入） |

- 索引：主键 `(event_id, event_key)`。
- 依赖：上游 xiuxian.db `auction_settlement_operations`；下游 `statistics`。

#### auction_settlement_operations

- 用途：拍卖结算回执，按拍卖品 ID 幂等，记录成交价、手续费与卖家所得。
- 所在库：xiuxian.db（`TradeRepository.ensure_schema` 在 xiuxian.db 连接创建；分片 `db_hints` 标为 trade_db 有误）。
- 定义位置：`features/trade/trade_repository.py:1859`（运行时兜底建表；对应迁移 `auction.007` 的游戏侧结算回执）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| auction_id | TEXT | PRIMARY KEY | 拍卖品 ID（幂等键） |
| item_id | INTEGER | NOT NULL | 物品 ID |
| item_name | TEXT | NOT NULL | 物品名称 |
| seller_id | TEXT | NOT NULL | 卖家 QQ |
| seller_name | TEXT | NOT NULL | 卖家名称 |
| winner_id | TEXT | 无 | 得标者 QQ |
| winner_name | TEXT | 无 | 得标者名称 |
| final_price | INTEGER | 无 | 成交价 |
| fee | INTEGER | NOT NULL | 手续费 |
| seller_earnings | INTEGER | NOT NULL | 卖家所得 |
| start_price | INTEGER | NOT NULL | 起拍价 |
| start_time | REAL | NOT NULL | 开拍时间 |
| end_time | REAL | NOT NULL | 结拍时间 |
| is_system | INTEGER | NOT NULL | 是否系统拍卖品 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：上游 `auction_current`、`auction_history`；结算涉及 `user_xiuxian.stone`（卖家所得）与 `back`；下游 `auction_pending_items`、`economy_log`（`auction.007` 同时为 `economy_log` 补加 `event_id` 列）。

#### auction_pending_items

- 用途：拍卖结算后因故未能直接交付的物品（待领取）。
- 所在库：xiuxian.db。
- 定义位置：`features/auction/migrations.py:139`（`auction.009`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 自增主键 |
| auction_id | TEXT | NOT NULL, UNIQUE(与 role) | 拍卖品 ID |
| item_id | INTEGER | NOT NULL | 物品 ID |
| item_name | TEXT | NOT NULL | 物品名称 |
| item_type | TEXT | NOT NULL | 物品类型 |
| owner_id | TEXT | NOT NULL | 物品归属玩家 QQ |
| owner_name | TEXT | NOT NULL | 归属玩家名称 |
| role | TEXT | NOT NULL, UNIQUE(与 auction_id) | 归属角色（卖家/买家，取值待确认） |
| reason | TEXT | NOT NULL | 未直接交付的原因 |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| claimed_at | TEXT | 无 | 领取时间（未领取为空） |
| claim_operation_id | TEXT | 无 | 领取操作 ID |

- 索引：主键；唯一约束 `(auction_id, role)`。
- 依赖：上游 `auction_settlement_operations`；下游 `auction_pending_claim_operations`、`back`。

#### auction_pending_claim_operations

- 用途：待领取物品领取操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/auction/migrations.py:147`（`auction.009`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| user_id | TEXT | NOT NULL | 玩家 QQ |
| claimed_count | INTEGER | NOT NULL DEFAULT 0 | 成功领取数 |
| blocked_count | INTEGER | NOT NULL DEFAULT 0 | 被阻止（背包满等）的领取数 |
| result | TEXT | NOT NULL | 结果 JSON |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `auction_pending_items`、`back`。

### 8. 赌坊（dufang）

赌坊的下注、派彩、结算计划、发件箱在 xiuxian.db；玩家侧统计与回执在 player.db。`transaction_service.py` 以 `_game_database` 为主连接并 `ATTACH DATABASE player.db AS player_data`（单事务）；`dufang_player_outbox` 到 `dufang_player_operation_receipts` 为跨库事件投递路径。

#### dufang_feature_migrations

- 用途：赌坊功能迁移版本记录。
- 所在库：xiuxian.db。
- 定义位置：`features/dufang/migrations.py:7`（`legacy.dufang.001`，推断）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本号 |

- 索引：仅主键。
- 依赖：无。

#### dufang_share_operations

- 用途：赌坊分红操作主表（模式 C），记录事件信息、总人数、已完成数与累计发放金额。
- 所在库：xiuxian.db。
- 定义位置：`features/dufang/migrations.py:14`（`legacy.dufang.002`）；运行时兜底 `features/dufang/transaction_service.py:263`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| source_id | TEXT | NOT NULL | 事件来源 ID（推断） |
| event_type | TEXT | NOT NULL | 事件类型 |
| event_title | TEXT | NOT NULL | 事件标题 |
| event_description | TEXT | NOT NULL | 事件描述 |
| effect_amount | INTEGER | NOT NULL | 事件影响金额 |
| bonus_percent | INTEGER | NOT NULL | 分红比例（百分比） |
| total | INTEGER | NOT NULL | 目标玩家总数 |
| completed | INTEGER | NOT NULL DEFAULT 0 | 已处理数 |
| total_amount | INTEGER | NOT NULL DEFAULT 0 | 累计发放金额 |
| status | TEXT | NOT NULL DEFAULT 'running' | 批次状态 |
| created_at / updated_at | TEXT | NOT NULL | 创建/更新时间（应用层写入） |

- 索引：仅主键。
- 依赖：下游 `dufang_share_progress`；写入 `user_xiuxian.stone`、`economy_log`（`legacy.dufang.002` 同步创建 `economy_log` 兜底表）。

#### dufang_share_progress

- 用途：分红逐玩家进度（模式 D 变体），记录每个目标玩家的实发金额与处理后钱包。
- 所在库：xiuxian.db。
- 定义位置：`features/dufang/migrations.py:22`（`legacy.dufang.002`）；运行时兜底 `features/dufang/transaction_service.py:271`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK | 所属分红操作 |
| ordinal | INTEGER | NOT NULL, UNIQUE(与 operation_id) | 目标序号 |
| target_id | TEXT | NOT NULL, PK | 目标玩家 QQ |
| target_name | TEXT | NOT NULL | 目标玩家名称 |
| status | TEXT | NOT NULL DEFAULT 'pending' | 处理状态 |
| actual_amount | INTEGER | NOT NULL DEFAULT 0 | 实发金额 |
| wallet_stone | INTEGER | NOT NULL DEFAULT 0 | 处理后钱包灵石 |
| reason | TEXT | NOT NULL DEFAULT '' | 未发放原因 |
| updated_at | TEXT | NOT NULL | 更新时间（应用层写入） |

- 索引：主键 `(operation_id, target_id)`；唯一 `(operation_id, ordinal)`；`dufang_share_progress_pending_idx (operation_id, status, ordinal)`。
- 依赖：上游 `dufang_share_operations`；读写 `user_xiuxian.stone`。

#### unseal_data

- 用途：玩家解封（开箱/开密封物品）统计，含成本、盈亏与分享/接收的盈亏。
- 所在库：player.db。
- 定义位置：`features/dufang/migrations.py:69`（`legacy.dufang.003`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ |
| count | INTEGER | 无 | 解封次数 |
| total_cost | INTEGER | 无 | 累计花费 |
| profit | INTEGER | 无 | 累计盈利 |
| loss | INTEGER | 无 | 累计亏损 |
| shared_profit | INTEGER | 无 | 分享给他人的盈利 |
| shared_loss | INTEGER | 无 | 分享给他人的亏损 |
| received_profit | INTEGER | 无 | 从他人分享收到的盈利 |
| received_loss | INTEGER | 无 | 从他人分享收到的亏损 |
| last_update | TEXT | 无 | 最后更新时间 |

- 索引：仅主键。
- 依赖：上游赌坊下注/派彩事件（经 `dufang_player_outbox` 投递）；下游 `dufang_sharing_preferences`。

#### dufang_share_player_receipts

- 用途：player.db 侧分红入账回执，按操作与目标玩家去重。
- 所在库：player.db。
- 定义位置：`features/dufang/migrations.py:95`（`legacy.dufang.003`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK | 分红操作 ID |
| target_id | TEXT | NOT NULL, PK | 目标玩家 QQ |
| source_id | TEXT | NOT NULL | 事件来源 ID |
| event_type | TEXT | NOT NULL | 事件类型 |
| amount | INTEGER | NOT NULL | 入账金额 |
| updated_at | TEXT | NOT NULL | 更新时间 |

- 索引：主键 `(operation_id, target_id)`。
- 依赖：上游 xiuxian.db `dufang_share_operations`（跨库）；下游 `unseal_data`。

#### dufang_bets

- 用途：赌坊下注记录。
- 所在库：xiuxian.db。
- 定义位置：`features/dufang/migrations.py:105`（`legacy.dufang.004`）；运行时兜底 `features/dufang/transaction_service.py:68`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| bet_id | TEXT | PRIMARY KEY | 下注 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ |
| cost | INTEGER | NOT NULL | 下注金额 |
| status | TEXT | NOT NULL | 下注状态（取值待确认） |
| placed_at | TEXT | NOT NULL | 下注时间 |
| settled_at | TEXT | 无 | 结算时间（未结算为空） |

- 索引：主键；`dufang_bets_user_idx (user_id, placed_at, bet_id)`。
- 依赖：上游 `dufang_bet_operations`；下游 `dufang_bet_resolutions`、`dufang_payout_operations`。

#### dufang_bet_operations

- 用途：下注操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/dufang/migrations.py:110`（`legacy.dufang.004`）；运行时兜底 `features/dufang/transaction_service.py:36/73`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| cost | INTEGER | NOT NULL | 下注金额 |
| wallet_stone | INTEGER | NOT NULL | 下注后钱包灵石 |
| bet_id | TEXT | NOT NULL | 创建的下注 ID |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：扣减 `user_xiuxian.stone`；写入 `dufang_bets`；下游 `economy_log`。

#### dufang_payout_operations

- 用途：派彩操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/dufang/migrations.py:116`（`legacy.dufang.004`）；运行时兜底 `features/dufang/transaction_service.py:160/187`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| wallet_stone | INTEGER | NOT NULL | 派彩后钱包灵石 |
| gain | INTEGER | NOT NULL | 盈利金额 |
| loss | INTEGER | NOT NULL | 亏损金额 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：增加 `user_xiuxian.stone`；更新 `dufang_bets.status/settled_at`；下游 `economy_log`、`dufang_player_outbox`。

#### dufang_bet_resolutions

- 用途：赌坊结算计划，按操作 ID 幂等，保存结算方案 JSON 供重放。
- 所在库：xiuxian.db。
- 定义位置：`features/dufang/migrations.py:146`（`legacy.dufang.005`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| plan_json | TEXT | NOT NULL | 结算计划 JSON |
| created_at | TEXT | NOT NULL | 创建时间（应用层写入） |

- 索引：仅主键。
- 依赖：上游 `dufang_bets`；下游 `dufang_payout_operations`、`dufang_player_outbox`。

#### dufang_player_outbox

- 用途：发件箱模式，保存待投递到 player.db 的赌坊事件（结算/分红结果），投递后更新状态。
- 所在库：xiuxian.db。
- 定义位置：`features/dufang/migrations.py:150`（`legacy.dufang.005`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| event_id | TEXT | PRIMARY KEY | 事件 ID |
| operation_id | TEXT | NOT NULL, UNIQUE(与 event_type) | 来源操作 ID |
| event_type | TEXT | NOT NULL, UNIQUE(与 operation_id) | 事件类型 |
| payload_json | TEXT | NOT NULL | 事件内容 JSON |
| status | TEXT | NOT NULL DEFAULT 'pending' | 投递状态（其他取值待确认） |
| created_at / updated_at | TEXT | NOT NULL | 创建/更新时间（应用层写入） |

- 索引：主键；唯一 `(operation_id, event_type)`；`dufang_player_outbox_pending_idx (status, created_at, event_id)`。
- 依赖：上游 `dufang_bet_resolutions`、`dufang_payout_operations`；下游 player.db `dufang_player_operation_receipts`、`unseal_data`（跨库投递，非单事务）。

#### dufang_player_operation_receipts

- 用途：player.db 侧赌坊事件处理回执，按操作与事件类型去重。
- 所在库：player.db。
- 定义位置：`features/dufang/migrations.py:185`（`legacy.dufang.006`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK | 操作 ID |
| event_type | TEXT | NOT NULL, PK | 事件类型 |
| payload_json | TEXT | NOT NULL | 事件内容 JSON |
| created_at | TEXT | NOT NULL | 创建时间（应用层写入） |

- 索引：主键 `(operation_id, event_type)`。
- 依赖：上游 xiuxian.db `dufang_player_outbox`（跨库）；下游 `unseal_data`、`dufang_share_player_receipts`。

#### dufang_sharing_preferences

- 用途：玩家分红分享开关。
- 所在库：player.db。
- 定义位置：`features/dufang/migrations.py:204`（`legacy.dufang.007`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ |
| enabled_at | TEXT | NOT NULL | 开启分享的时间（推断：存在记录即开启） |

- 索引：仅主键。
- 依赖：下游 `dufang_share_operations`、`unseal_data` 的分享统计。

### 9. 补偿与邀请奖励（compensation）

全部位于 xiuxian.db。

#### compensation_feature_migrations

- 用途：补偿功能迁移版本记录。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:12`（`legacy.compensation.001`，推断）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本号 |

- 索引：仅主键。
- 依赖：无。

#### reward_claims

- 用途：补偿奖励领取记录，按奖励类型、记录 ID、玩家三元组去重。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:19`（`legacy.compensation.002`）；运行时兜底 `features/compensation/transaction_service.py:709`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| reward_type | TEXT | NOT NULL, PK | 奖励类型 |
| record_id | TEXT | NOT NULL, PK | 奖励记录 ID |
| user_id | TEXT | NOT NULL, PK | 领取玩家 QQ |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 领取时间 |

- 索引：主键 `(reward_type, record_id, user_id)`。
- 依赖：上游 `compensation_reward_definitions`；下游 `reward_claim_counters`、`economy_log`。

#### reward_claim_counters

- 用途：每个奖励记录的领取人数基线计数。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:25`（`legacy.compensation.002`）；运行时兜底 `features/compensation/transaction_service.py:720`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| reward_type | TEXT | NOT NULL, PK | 奖励类型 |
| record_id | TEXT | NOT NULL, PK | 奖励记录 ID |
| baseline_count | INTEGER | NOT NULL DEFAULT 0 | 领取人数（推断：迁移导入的历史基线加上后续领取） |

- 索引：主键 `(reward_type, record_id)`。
- 依赖：上游 `reward_claims`；用于名额上限判断。

#### invitation_reward_invites

- 用途：邀请关系记录（邀请人、被邀请人、来源）。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:34`（`legacy.compensation.003`）；运行时兜底 `features/compensation/transaction_service.py:972`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| inviter_id | TEXT | NOT NULL, PK | 邀请人 QQ |
| invited_id | TEXT | NOT NULL, PK | 被邀请人 QQ |
| source | TEXT | NOT NULL | 邀请来源 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：主键 `(inviter_id, invited_id)`。
- 依赖：下游 `invitation_reward_claims`、`invitation_reward_operations`。

#### invitation_reward_claims

- 用途：邀请奖励阶梯领取记录，按玩家与阶梯去重。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:40`（`legacy.compensation.003`）；运行时兜底 `features/compensation/transaction_service.py:978`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | NOT NULL, PK | 玩家 QQ |
| threshold | INTEGER | NOT NULL, PK | 已领取的邀请人数阶梯 |
| source | TEXT | NOT NULL | 领取来源 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 领取时间 |

- 索引：主键 `(user_id, threshold)`。
- 依赖：上游 `invitation_reward_invites`、`invitation_reward_definitions`；下游 `economy_log`。

#### invitation_reward_operations

- 用途：邀请奖励领取操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:46`（`legacy.compensation.003`）；运行时兜底 `features/compensation/transaction_service.py:984`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| thresholds_json | TEXT | NOT NULL | 本次领取的阶梯列表 JSON |
| invitation_count | INTEGER | NOT NULL | 领取时的邀请人数 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `invitation_reward_claims`；下游 `economy_log`。

#### invitation_reward_definitions

- 用途：邀请奖励阶梯定义。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:56`（`legacy.compensation.004`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| threshold | INTEGER | PRIMARY KEY | 邀请人数阶梯 |
| rewards_json | TEXT | NOT NULL | 奖励内容 JSON |
| created_at / updated_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建/更新时间 |

- 索引：仅主键。
- 依赖：下游 `invitation_reward_claims`、`invitation_reward_operations`。

#### invitation_reward_migrations

- 用途：旧邀请奖励数据迁移审计，记录记录、领取、奖励三份数据的哈希。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:98`（`legacy.compensation.007`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| migration_key | TEXT | PRIMARY KEY | 迁移标识 |
| records_sha256 | TEXT | NOT NULL | 邀请记录数据哈希 |
| claimed_sha256 | TEXT | NOT NULL | 领取数据哈希 |
| rewards_sha256 | TEXT | NOT NULL | 奖励定义哈希 |
| migrated_at | TEXT | NOT NULL | 迁移时间 |

- 索引：仅主键。
- 依赖：上游旧邀请数据（JSON 文件，具体路径待确认）；下游 `invitation_reward_*` 表。

#### compensation_definition_revisions

- 用途：补偿定义的版本号表。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:209`（`legacy.compensation.005`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| record_id | TEXT | PRIMARY KEY | 补偿记录 ID |
| last_version | INTEGER | NOT NULL | 最新版本号 |

- 索引：仅主键。
- 依赖：下游 `compensation_definitions`。

#### compensation_definitions

- 用途：补偿定义内容（JSON），主键为记录 ID，`version` 为当前版本。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:213`（`legacy.compensation.005`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| record_id | TEXT | PRIMARY KEY | 补偿记录 ID |
| version | INTEGER | NOT NULL | 版本号 |
| record_json | TEXT | NOT NULL | 定义内容 JSON |
| created_at / updated_at | TEXT | NOT NULL | 创建/更新时间 |

- 索引：仅主键。
- 依赖：上游 `compensation_definition_operations`；下游 `reward_claims`。

#### compensation_definition_operations

- 用途：补偿定义增删改操作的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:218`（`legacy.compensation.005`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| action | TEXT | NOT NULL | 动作（增/删/改，取值待确认） |
| record_id | TEXT | NOT NULL DEFAULT '' | 目标记录 ID |
| version | INTEGER | NOT NULL DEFAULT 0 | 目标版本 |
| outcome | TEXT | NOT NULL | 处理结果 |
| removed_definitions | INTEGER | NOT NULL DEFAULT 0 | 删除的定义数 |
| removed_claims | INTEGER | NOT NULL DEFAULT 0 | 删除的领取记录数 |
| created_at | TEXT | NOT NULL | 创建时间 |
| result_json | TEXT | NOT NULL DEFAULT '{}' | 结果 JSON |

- 索引：仅主键。
- 依赖：读写 `compensation_definitions`、`compensation_definition_revisions`、`reward_claims`。

#### compensation_legacy_migrations

- 用途：旧补偿数据迁移快照（定义与领取的原始载荷）。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:235`（迁移版本号待确认）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| migration_key | TEXT | PRIMARY KEY | 迁移标识 |
| definitions_payload | TEXT | NOT NULL | 旧定义数据载荷 |
| claims_payload | TEXT | NOT NULL | 旧领取数据载荷 |
| migrated_at | TEXT | NOT NULL | 迁移时间 |

- 索引：仅主键。
- 依赖：下游 `compensation_definitions`、`reward_claims`。

#### compensation_reward_definition_revisions

- 用途：按奖励类型区分的奖励目录定义版本号。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:364`（`legacy.compensation.006`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| reward_type | TEXT | NOT NULL, PK | 奖励类型 |
| record_id | TEXT | NOT NULL, PK | 记录 ID |
| last_version | INTEGER | NOT NULL | 最新版本号 |

- 索引：主键 `(reward_type, record_id)`。
- 依赖：下游 `compensation_reward_definitions`。

#### compensation_reward_definitions

- 用途：奖励目录定义（按奖励类型与记录 ID）。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:369`（`legacy.compensation.006`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| reward_type | TEXT | NOT NULL, PK | 奖励类型 |
| record_id | TEXT | NOT NULL, PK | 记录 ID |
| version | INTEGER | NOT NULL | 版本号 |
| record_json | TEXT | NOT NULL | 定义内容 JSON |
| created_at / updated_at | TEXT | NOT NULL | 创建/更新时间 |

- 索引：主键 `(reward_type, record_id)`。
- 依赖：下游 `reward_claims`。

#### compensation_reward_catalog_migrations

- 用途：旧礼包/兑换码奖励目录迁移审计。
- 所在库：xiuxian.db。
- 定义位置：`features/compensation/migrations.py:375`（`legacy.compensation.006`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| migration_key | TEXT | PRIMARY KEY | 迁移标识 |
| gift_definitions_sha256 | TEXT | NOT NULL | 礼包定义哈希 |
| gift_claims_sha256 | TEXT | NOT NULL | 礼包领取数据哈希 |
| redeem_definitions_sha256 | TEXT | NOT NULL | 兑换码定义哈希 |
| redeem_claims_sha256 | TEXT | NOT NULL | 兑换码领取数据哈希 |
| definitions_imported | INTEGER | NOT NULL | 导入的定义数 |
| claims_imported | INTEGER | NOT NULL | 导入的领取数 |
| migrated_at | TEXT | NOT NULL | 迁移时间 |

- 索引：仅主键。
- 依赖：下游 `compensation_reward_definitions`、`reward_claims`。

### 10. 管理后台：账号与状态（admin）

`AdminTransactionService(database=xiuxian.db)` 以 xiuxian.db 为主连接。QQ 交换/变更属于跨库操作：操作主表在 xiuxian.db，分步回执表在 player.db、trade.db、xiuxian_impart.db 各建一份（`legacy.admin.003/005` 同时列入三个库的迁移集合），通过 `CrossDatabaseCoordinator` 逐步提交，失败标记 `needs_reconcile`，由 `ReconcileService` 对账，不回滚已提交步骤。

#### admin_feature_migrations

- 用途：管理后台功能迁移版本记录。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:10`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本号 |

- 索引：仅主键。
- 依赖：无。

#### admin_id_swap_step_receipts

- 用途：QQ 交换的分步回执，记录每个库中该步骤已更新的单元格数，用于断点续做与幂等。
- 所在库：player.db（同时建于 trade.db、xiuxian_impart.db）。
- 定义位置：`features/admin/migrations.py:14`（`legacy.admin.003`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload_hash | TEXT | NOT NULL | 请求参数哈希 |
| updated_cells | INTEGER | NOT NULL | 本步更新的单元格数 |
| created_at | TEXT | NOT NULL | 创建时间 |

- 索引：仅主键。
- 依赖：上游 xiuxian.db `admin_id_swap_operations`（跨库，逐步提交）。

#### admin_id_swap_operations

- 用途：两个 QQ 互换操作主表，记录临时 ID、通讯录中是否存在以及通讯录阶段。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:22`（`legacy.admin.004`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload_hash | TEXT | NOT NULL | 请求参数哈希 |
| id1 / id2 | TEXT | NOT NULL | 待互换的两个 QQ |
| temp_id | TEXT | NOT NULL | 中转用临时 ID |
| directory_id1_present / directory_id2_present | INTEGER | NOT NULL | 通讯录中是否存在该 QQ（0/1） |
| directory_phase | TEXT | NOT NULL DEFAULT 'pending' | 通讯录阶段：pending/first_moved/second_moved/completed |
| status | TEXT | NOT NULL DEFAULT 'started' | 状态：started/needs_reconcile/applied/rejected |
| completed_databases | TEXT | NOT NULL DEFAULT '[]' | 已完成的数据库名列表 JSON |
| last_error | TEXT | NOT NULL DEFAULT '' | 最后错误 |
| created_at / updated_at | TEXT | NOT NULL | 创建/更新时间 |

- 索引：主键；部分索引 `admin_id_swap_pending_operations (status, created_at) WHERE status IN ('started','needs_reconcile')`。
- 依赖：下游各库中的 `admin_id_swap_step_receipts`，以及各库所有含用户 ID 列的表。

#### admin_id_update_step_receipts

- 用途：QQ 变更的分步回执，结构同 `admin_id_swap_step_receipts`。
- 所在库：player.db（同时建于 trade.db、xiuxian_impart.db）。
- 定义位置：`features/admin/migrations.py:43`（`legacy.admin.005`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload_hash | TEXT | NOT NULL | 请求参数哈希 |
| updated_cells | INTEGER | NOT NULL | 本步更新的单元格数 |
| created_at | TEXT | NOT NULL | 创建时间 |

- 索引：仅主键。
- 依赖：上游 xiuxian.db `admin_id_update_operations`（跨库，逐步提交）。

#### admin_id_update_operations

- 用途：QQ 变更操作主表，记录旧 QQ、新 QQ 与目标列清单。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:51`（`legacy.admin.006`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload_hash | TEXT | NOT NULL | 请求参数哈希 |
| old_id / new_id | TEXT | NOT NULL | 旧 QQ、新 QQ |
| target_columns_json | TEXT | NOT NULL | 需要更新的列清单 JSON |
| directory_old_present | INTEGER | NOT NULL | 通讯录中是否存在旧 QQ（0/1） |
| directory_phase | TEXT | NOT NULL DEFAULT 'pending' | 通讯录阶段：pending/completed |
| status | TEXT | NOT NULL DEFAULT 'started' | 状态：started/needs_reconcile/applied/rejected |
| completed_databases | TEXT | NOT NULL DEFAULT '[]' | 已完成的数据库名列表 JSON |
| last_error | TEXT | NOT NULL DEFAULT '' | 最后错误 |
| created_at / updated_at | TEXT | NOT NULL | 创建/更新时间 |

- 索引：主键；部分索引 `admin_id_update_pending_operations (status, created_at) WHERE status IN ('started','needs_reconcile')`。
- 依赖：下游各库 `admin_id_update_step_receipts` 及目标列所在表。

#### admin_qqid_batches

- 用途：QQ 批量变更批次。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:71`（`legacy.admin.008`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| batch_id | TEXT | PRIMARY KEY | 批次 ID |
| operator_id | TEXT | NOT NULL | 操作管理员 QQ |
| status | TEXT | NOT NULL DEFAULT 'active' | 状态：active/completed |
| total | INTEGER | NOT NULL CHECK(total>=0) | 条目总数 |
| created_at / updated_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建/更新时间 |

- 索引：主键；部分唯一索引 `admin_qqid_single_active ON admin_qqid_batches(status) WHERE status='active'`（同一时间只能有一个活动批次）。
- 依赖：下游 `admin_qqid_batch_requests`、`admin_qqid_batch_entries`。

#### admin_qqid_batch_requests

- 用途：批次请求幂等回执，记录请求 ID 对应的批次。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:82`（`legacy.admin.008`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| request_id | TEXT | PRIMARY KEY | 请求 ID |
| batch_id | TEXT | NOT NULL, FOREIGN KEY → admin_qqid_batches | 所属批次 |

- 索引：主键；外键 `batch_id`。
- 依赖：上游 `admin_qqid_batches`。

#### admin_qqid_batch_entries

- 用途：批次逐条目的解析结果与处理状态。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:86`（`legacy.admin.008`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| batch_id | TEXT | NOT NULL, PK, FOREIGN KEY → admin_qqid_batches | 所属批次 |
| source_id | TEXT | NOT NULL, PK | 源 QQ |
| ordinal | INTEGER | NOT NULL, UNIQUE(与 batch_id) | 条目序号 |
| target_id | TEXT | 无 | 解析出的目标 QQ |
| child_operation_id | TEXT | NOT NULL UNIQUE | 子操作 ID（关联 `admin_id_update_operations`，推断） |
| attempt | INTEGER | NOT NULL DEFAULT 0 | 尝试次数 |
| status | TEXT | NOT NULL DEFAULT 'pending' | pending/resolved/applied/unchanged/resolve_failed/conflict/failed |
| result_json | TEXT | NOT NULL DEFAULT '{}' | 结果 JSON |

- 索引：主键 `(batch_id, source_id)`；唯一 `(batch_id, ordinal)`；唯一 `child_operation_id`；`admin_qqid_batch_target (batch_id, target_id)`。
- 依赖：上游 `admin_qqid_batches`；下游 `admin_id_update_operations`。

#### admin_player_status_reset_operations

- 用途：单玩家状态重置回执，保存重置前后的状态快照。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:246`；运行时兜底 `features/admin/transaction_service.py:2575`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| previous_state | TEXT | NOT NULL | 重置前状态 JSON |
| final_state | TEXT | NOT NULL | 重置后状态 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `user_xiuxian` 等玩家状态表（具体表待确认）。

#### admin_player_status_batch_reset_operations

- 用途：批量状态重置操作主表（模式 C）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:251`（`legacy.admin.002`）；运行时兜底 `features/admin/transaction_service.py:2750`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| total | INTEGER | NOT NULL | 目标玩家总数 |
| status | TEXT | NOT NULL DEFAULT 'running' | 批次状态 |
| created_at / updated_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建/更新时间 |
| operator_id | TEXT | NOT NULL DEFAULT '' | 操作管理员 QQ |
| max_stamina | INTEGER | NOT NULL DEFAULT 0 | 重置后的体力上限 |

- 索引：主键；`admin_player_status_batch_reset_running_idx (status, operator_id, max_stamina, created_at)`。
- 依赖：下游 `admin_player_status_batch_reset_targets`、`admin_player_status_batch_reset_progress`。

#### admin_player_status_batch_reset_progress

- 用途：批量状态重置逐玩家进度（模式 D）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:267`（`legacy.admin.002`）；运行时兜底 `features/admin/transaction_service.py:2757`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK | 所属批次 |
| user_id | TEXT | NOT NULL, PK | 玩家 QQ |
| status | TEXT | NOT NULL | 处理状态（取值待确认） |
| reset_applied | INTEGER | NOT NULL | 是否已应用重置（0/1） |
| result_json | TEXT | NOT NULL | 结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：主键 `(operation_id, user_id)`。
- 依赖：上游 `admin_player_status_batch_reset_operations`。

#### admin_player_status_batch_reset_targets

- 用途：批量状态重置的目标玩家清单及顺序。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:273`（`legacy.admin.002`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK | 所属批次 |
| user_id | TEXT | NOT NULL, PK | 目标玩家 QQ |
| ordinal | INTEGER | NOT NULL | 处理顺序 |

- 索引：主键 `(operation_id, user_id)`；`admin_player_status_batch_reset_pending_idx (operation_id, ordinal, user_id)`。
- 依赖：上游 `admin_player_status_batch_reset_operations`；下游 `admin_player_status_batch_reset_progress`。

#### admin_blackhouse_users

- 用途：小黑屋名单。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:429`（`legacy.admin.007`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 被封禁玩家 QQ |
| name | TEXT | NOT NULL DEFAULT '' | 玩家名称 |
| reason | TEXT | NOT NULL DEFAULT '' | 封禁原因 |
| updated_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 更新时间 |

- 索引：仅主键。
- 依赖：上游 `admin_blackhouse_status_operations`、`admin_blackhouse_imports`；下游各游戏指令的封禁检查。

#### admin_blackhouse_status_operations

- 用途：加入/移出小黑屋操作的幂等回执（模式 A）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:434`（`legacy.admin.007`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| result_json | TEXT | NOT NULL | 结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `admin_blackhouse_users`。

#### admin_blackhouse_imports

- 用途：旧小黑屋数据导入去重记录。
- 所在库：xiuxian.db。
- 定义位置：`features/admin/migrations.py:439`（`legacy.admin.007`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| import_key | TEXT | PRIMARY KEY | 导入标识 |
| imported_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 导入时间 |

- 索引：仅主键。
- 依赖：下游 `admin_blackhouse_users`。

### 11. 管理后台：资产调整（admin_asset）

所有资产调整操作均以 `operation_id` 幂等，并在同一事务内写 `economy_log`。

#### admin_asset_feature_migrations

- 用途：资产后台迁移版本记录。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:5`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本号 |

- 索引：仅主键。
- 依赖：无。

#### admin_level_change_operations

- 用途：管理员调整玩家境界的幂等回执（模式 A）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:104`；运行时兜底 `features/admin/transaction_service.py:45`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| result_json | TEXT | NOT NULL | 结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `user_xiuxian.level`（推断）；写 `economy_log`。

#### admin_root_change_operations

- 用途：管理员调整玩家灵根的幂等回执（模式 A）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:109`；运行时兜底 `features/admin/transaction_service.py:189`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| result_json | TEXT | NOT NULL | 结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `user_xiuxian.root`（推断）。

#### admin_exp_adjustment_operations

- 用途：管理员调整修为的回执（模式 B）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:67`；运行时兜底 `features/admin/transaction_service.py:313`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| previous_exp | INTEGER | NOT NULL | 调整前修为 |
| final_exp | INTEGER | NOT NULL | 调整后修为 |
| applied_delta | INTEGER | NOT NULL | 实际变化量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `user_xiuxian.exp`；写 `economy_log`。

#### admin_stone_adjustment_operations

- 用途：管理员调整灵石的回执（模式 B）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:11`；运行时兜底 `features/admin/transaction_service.py:452`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| previous_stone | INTEGER | NOT NULL | 调整前灵石 |
| final_stone | INTEGER | NOT NULL | 调整后灵石 |
| applied_delta | INTEGER | NOT NULL | 实际变化量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `user_xiuxian.stone`；写 `economy_log`。

#### admin_item_grant_operations

- 用途：管理员发放物品的回执（模式 B）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:94`（含 `user_id`、`item_id` 两列）；运行时兜底 `features/admin/transaction_service.py:593` 的 DDL 缺少这两列。以迁移版本为权威。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| user_id | TEXT | NOT NULL | 目标玩家 QQ（仅迁移版本有） |
| item_id | INTEGER | NOT NULL | 物品 ID（仅迁移版本有） |
| previous_quantity | INTEGER | NOT NULL | 发放前数量 |
| final_quantity | INTEGER | NOT NULL | 发放后数量 |
| granted_quantity | INTEGER | NOT NULL | 发放数量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写背包表 `back`；写 `economy_log`。

#### admin_item_destroy_operations

- 用途：管理员销毁物品的回执（模式 B）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:85`；运行时兜底 `features/admin/transaction_service.py:775`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| previous_quantity | INTEGER | NOT NULL | 销毁前数量 |
| final_quantity | INTEGER | NOT NULL | 销毁后数量 |
| removed_quantity | INTEGER | NOT NULL | 销毁数量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `back`；写 `economy_log`。

#### economy_log

- 用途：全仓经济变动审计日志，记录灵石、修为、宗门贡献/规模/材料及物品的增减。由 `log_economy_change()` 写入。
- 所在库：xiuxian.db。
- 定义位置：权威为 `features/economy_ledger/migrations.py`（`economy_ledger.001` 建表，`economy_ledger.002` 规范列）与 `infrastructure/database/economy.py` 的 `ECONOMY_LOG_DDL`（含 `event_id`）；另有多处兜底建表：`features/admin/transaction_service.py:319/458/599/781/983/1174/2029`、`features/admin_asset/migrations.py:17`、`features/auction/migrations.py:101`、`features/dufang/migrations.py:34`、`features/dufang/transaction_service.py:279`（兜底版本不含 `event_id`）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 自增主键 |
| user_id | TEXT | 无 | 玩家 QQ |
| sect_id | INTEGER | 无 | 宗门 ID（宗门级变动时填写） |
| source | TEXT | NOT NULL | 变动来源模块（如 admin、bank、trade） |
| action | TEXT | NOT NULL | 动作名 |
| stone_delta | INTEGER | NOT NULL DEFAULT 0 | 灵石增减 |
| exp_delta | INTEGER | NOT NULL DEFAULT 0 | 修为增减 |
| sect_contribution_delta | INTEGER | NOT NULL DEFAULT 0 | 宗门贡献增减 |
| sect_scale_delta | INTEGER | NOT NULL DEFAULT 0 | 宗门规模增减 |
| sect_materials_delta | INTEGER | NOT NULL DEFAULT 0 | 宗门材料增减 |
| item_delta | TEXT | NOT NULL DEFAULT '[]' | 物品增减 JSON |
| detail | TEXT | NOT NULL DEFAULT '{}' | 明细 JSON |
| trace_id | TEXT | 无 | 追踪 ID |
| event_id | TEXT | 无 | 事件 ID（`auction.007`/`economy_ledger.002` 补加） |
| created_at | TEXT | NOT NULL | 创建时间（应用层写入） |

- 索引：`idx_economy_log_created_at (created_at)`、`idx_economy_log_source_action_time (source, action, created_at)`、`idx_economy_log_user_source_time (user_id, source, created_at)`、`idx_economy_log_trace_id (trace_id)`、`idx_economy_log_stone_delta (stone_delta)`（`economy_ledger.001`）；`idx_economy_log_user_time (user_id, created_at)`、`idx_economy_log_sect_time (sect_id, created_at)`、`idx_economy_log_source_action (source, action)`（`economy.py`）；部分唯一索引 `idx_economy_log_event_id ON economy_log(event_id) WHERE event_id IS NOT NULL`。
- 依赖：上游为本领域全部经济类操作表；关联 `user_xiuxian`、宗门表（`sect_*`，具体表待确认）、`back`。

#### admin_impart_stone_operations

- 用途：管理员调整传功录灵石的回执，附带精确值文本与精度状态（支持超大整数）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:117`；运行时兜底 `features/admin/transaction_service.py:2019`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| previous_stone / final_stone / applied_delta | INTEGER | NOT NULL | 调整前值、调整后值、实际变化量（可能因超 int64 而不精确） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| previous_stone_exact / final_stone_exact / applied_delta_exact | TEXT | 无 | 对应数值的精确文本 |
| previous_stone_precision_state / final_stone_precision_state / applied_delta_precision_state | TEXT | NOT NULL DEFAULT 'exact' | 精度状态（exact 或其他取值待确认） |

- 索引：仅主键。
- 依赖：读写 xiuxian_impart.db `xiuxian_impart.stone_num`（跨库，`ATTACH DATABASE AS impart_data`，推断为单事务）；写 `economy_log`。

#### impart_data（伪表名，实为 xiuxian_impart）

- 用途：传功录玩家的灵石数。
- 所在库：xiuxian_impart.db。
- 定义位置：本分片内只有 `features/admin/transaction_service.py:2040` 的兜底 DDL（`CREATE TABLE IF NOT EXISTS impart_data.xiuxian_impart`）；权威定义在传功录模块迁移（`impart.007/009/011/012/013`，不在本分片）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | 无 | 玩家 QQ（兜底 DDL 未声明主键；权威定义中的约束待确认） |
| stone_num | INTEGER | DEFAULT 0 | 传功录灵石数 |

- 索引：本分片 DDL 未声明；权威定义待确认。
- 依赖：上游 `admin_impart_stone_operations`、`admin_impart_stone_batch_*`；下游传功录模块。

#### admin_exp_batch_adjustment_operations

- 用途：修为批量调整回执，记录影响人数与每次变化量。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:76`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| affected_users | INTEGER | NOT NULL | 受影响玩家数 |
| applied_delta | INTEGER | NOT NULL | 每个玩家的修为变化量（推断） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 `user_xiuxian.exp`；写 `economy_log`。

#### admin_item_batch_grant_operations

- 用途：批量发放物品操作主表（模式 C，带 `completed`、`added` 进度列）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:200`；运行时兜底 `features/admin/transaction_service.py:972`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| total | INTEGER | NOT NULL | 目标玩家总数 |
| completed | INTEGER | NOT NULL DEFAULT 0 | 已处理数 |
| added | INTEGER | NOT NULL DEFAULT 0 | 已发放物品总数 |
| status | TEXT | NOT NULL DEFAULT 'running' | 批次状态 |
| created_at / updated_at | TEXT | NOT NULL | 创建/更新时间 |

- 索引：仅主键。
- 依赖：下游 `admin_item_batch_grant_progress`；读写 `back`；写 `economy_log`。

#### admin_item_batch_grant_progress

- 用途：批量发放物品逐玩家进度（模式 D）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:206`；运行时兜底 `features/admin/transaction_service.py:978`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK | 所属批次 |
| user_id | TEXT | NOT NULL, PK | 玩家 QQ |
| added | INTEGER | NOT NULL | 发放数量 |

- 索引：主键 `(operation_id, user_id)`。
- 依赖：上游 `admin_item_batch_grant_operations`。

#### admin_accessory_operations

- 用途：管理员饰品操作（发放/收回/设置）的幂等回执。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:126`；运行时兜底 `features/admin/transaction_service.py:1169`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| action | TEXT | NOT NULL | 动作（取值待确认） |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| result_json | TEXT | NOT NULL | 结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：仅主键。
- 依赖：读写 player.db `player_accessory`（跨库，`ATTACH DATABASE AS player_data`）；写 `economy_log`。

#### admin_accessory_batch_operations

- 用途：饰品批量操作主表（模式 C，带 `action`）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:134`；运行时兜底 `features/admin/transaction_service.py:1646`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| action | TEXT | NOT NULL | 动作 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| total | INTEGER | NOT NULL | 目标玩家总数 |
| status | TEXT | NOT NULL DEFAULT 'running' | 批次状态 |
| created_at / updated_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建/更新时间 |

- 索引：主键；`admin_accessory_batch_running_idx (action, status, created_at)`。
- 依赖：下游 `admin_accessory_batch_targets`、`admin_accessory_batch_progress`；读写 player.db `player_accessory`。

#### admin_accessory_batch_progress

- 用途：饰品批量操作逐玩家进度（模式 D，无 `status` 默认值）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:145`；运行时兜底 `features/admin/transaction_service.py:1653`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK | 所属批次 |
| user_id | TEXT | NOT NULL, PK | 玩家 QQ |
| status | TEXT | NOT NULL | 处理状态 |
| affected_quantity | INTEGER | NOT NULL | 受影响饰品数量 |
| result_json | TEXT | NOT NULL | 结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：主键 `(operation_id, user_id)`。
- 依赖：上游 `admin_accessory_batch_operations`。

#### admin_accessory_batch_targets

- 用途：饰品批量操作目标清单（模式 D，状态默认 `pending`）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:152`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK, FOREIGN KEY → admin_accessory_batch_operations | 所属批次 |
| user_id | TEXT | NOT NULL, PK | 目标玩家 QQ |
| status | TEXT | NOT NULL DEFAULT 'pending' | 处理状态 |
| affected_quantity | INTEGER | NOT NULL DEFAULT 0 | 受影响饰品数量 |
| result_json | TEXT | NOT NULL DEFAULT '{}' | 结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：主键 `(operation_id, user_id)`；`admin_accessory_batch_targets_pending_idx (operation_id, status, user_id)`。
- 依赖：上游 `admin_accessory_batch_operations`。

#### admin_impart_stone_batch_operations

- 用途：传功录灵石批量调整主表（模式 C）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:167`；运行时兜底 `features/admin/transaction_service.py:2312`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| total | INTEGER | NOT NULL | 目标玩家总数 |
| status | TEXT | NOT NULL DEFAULT 'running' | 批次状态 |
| created_at / updated_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建/更新时间 |

- 索引：主键；`admin_impart_stone_batch_running_idx (status, created_at)`。
- 依赖：下游 `admin_impart_stone_batch_targets`、`admin_impart_stone_batch_progress`；读写 xiuxian_impart.db `xiuxian_impart`。

#### admin_impart_stone_batch_progress

- 用途：传功录灵石批量调整逐玩家进度（模式 D，记录实际变化量）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:178`；运行时兜底 `features/admin/transaction_service.py:2319`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK | 所属批次 |
| user_id | TEXT | NOT NULL, PK | 玩家 QQ |
| status | TEXT | NOT NULL | 处理状态 |
| applied_delta | INTEGER | NOT NULL | 实际变化量 |
| result_json | TEXT | NOT NULL | 结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：主键 `(operation_id, user_id)`。
- 依赖：上游 `admin_impart_stone_batch_operations`。

#### admin_impart_stone_batch_targets

- 用途：传功录灵石批量调整目标清单（模式 D）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:185`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK, FOREIGN KEY → admin_impart_stone_batch_operations | 所属批次 |
| user_id | TEXT | NOT NULL, PK | 目标玩家 QQ |
| status | TEXT | NOT NULL DEFAULT 'pending' | 处理状态 |
| applied_delta | INTEGER | NOT NULL DEFAULT 0 | 实际变化量 |
| result_json | TEXT | NOT NULL DEFAULT '{}' | 结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：主键 `(operation_id, user_id)`；`admin_impart_stone_batch_targets_pending_idx (operation_id, status, user_id)`。
- 依赖：上游 `admin_impart_stone_batch_operations`。

#### admin_stone_batch_operations

- 用途：灵石批量调整主表（模式 C，带操作者、请求变化量与多项进度列；金额列为 REAL 以容纳超大数值的近似值）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:34`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| operator_id | TEXT | NOT NULL | 操作管理员 QQ |
| requested_delta | INTEGER | NOT NULL | 请求的每玩家变化量 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| total | INTEGER | NOT NULL | 目标玩家总数 |
| completed | INTEGER | NOT NULL DEFAULT 0 | 已处理数 |
| applied_delta | REAL | NOT NULL DEFAULT 0 | 实际累计变化量 |
| affected_users | INTEGER | NOT NULL DEFAULT 0 | 实际受影响玩家数 |
| skipped_users | INTEGER | NOT NULL DEFAULT 0 | 跳过玩家数 |
| status | TEXT | NOT NULL DEFAULT 'running' | 批次状态 |
| created_at / updated_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建/更新时间 |

- 索引：主键；`admin_stone_batch_running_idx (operator_id, requested_delta, status, created_at)`；部分唯一索引 `admin_stone_batch_single_running_idx (operator_id, requested_delta) WHERE status='running'`（同一管理员同一变化量只能有一个运行中批次）。
- 依赖：下游 `admin_stone_batch_progress`；读写 `user_xiuxian.stone`；写 `economy_log`。

#### admin_stone_batch_progress

- 用途：灵石批量调整逐玩家进度（模式 D，金额列为 REAL，无 `created_at`）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:51`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK, FOREIGN KEY → admin_stone_batch_operations | 所属批次 |
| user_id | TEXT | NOT NULL, PK | 玩家 QQ |
| status | TEXT | NOT NULL | 处理状态 |
| previous_stone | REAL | 无 | 调整前灵石 |
| final_stone | REAL | 无 | 调整后灵石 |
| applied_delta | REAL | NOT NULL DEFAULT 0 | 实际变化量 |
| updated_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 更新时间 |

- 索引：主键 `(operation_id, user_id)`；`admin_stone_batch_progress_pending_idx (operation_id, status, user_id)`。
- 依赖：上游 `admin_stone_batch_operations`。

#### admin_item_batch_operations

- 用途：物品批量操作（批量发放/销毁）主表（模式 C，带 `action`）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:211`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| action | TEXT | NOT NULL | 动作 |
| payload | TEXT | NOT NULL | 请求参数 JSON |
| total | INTEGER | NOT NULL | 目标玩家总数 |
| status | TEXT | NOT NULL DEFAULT 'running' | 批次状态 |
| created_at / updated_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建/更新时间 |

- 索引：主键；`admin_item_batch_running_idx (action, status, created_at)`。
- 依赖：下游 `admin_item_batch_targets`；读写 `back`。

#### admin_item_batch_targets

- 用途：物品批量操作目标清单（模式 D，记录新增与移除数量）。
- 所在库：xiuxian.db。
- 定义位置：`features/admin_asset/migrations.py:221`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | NOT NULL, PK, FOREIGN KEY → admin_item_batch_operations | 所属批次 |
| user_id | TEXT | NOT NULL, PK | 目标玩家 QQ |
| status | TEXT | NOT NULL DEFAULT 'pending' | 处理状态 |
| added_quantity | INTEGER | NOT NULL DEFAULT 0 | 新增数量 |
| removed_quantity | INTEGER | NOT NULL DEFAULT 0 | 移除数量 |
| result_json | TEXT | NOT NULL DEFAULT '{}' | 结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：主键 `(operation_id, user_id)`；`admin_item_batch_targets_pending_idx (operation_id, status, user_id)`。
- 依赖：上游 `admin_item_batch_operations`。

## 本领域依赖关系图（表级）

说明：`xiuxian.db` 中的 `user_xiuxian`、`back`、`operation_ledger`、`economy_operations` 为本领域外部表（非本分片定义），在图中作为依赖节点出现。实线为同库关系，带 `[跨库]` 标签的边为跨库关系。

```mermaid
flowchart LR
  subgraph G[xiuxian.db]
    UX[user_xiuxian.stone/exp/level/user_stamina]
    BK[back 背包]
    OL[operation_ledger / operation_audit]
    EO[economy_operations]
    EL[economy_log]
    APG[accessory_package_operations]
    PKG[package_reward_operations]
    SGO[stone_gift_operations]
    SGL[stone_gift_limits]
    BA[bank_accounts]
    BAO[bank_account_operations]
    BLD[bank_account_legacy_migration_audit]
    BDO[bank_deposit_operations]
    BWO[bank_withdrawal_operations]
    TGD[trade_guishi_deposit_operations]
    TGW[trade_guishi_withdraw_operations]
    GTO[guishi_take_item_operations]
    XLO[xianshi_listing_operations]
    XPO[xianshi_plan_listing_operations]
    XRO[xianshi_removal_operations]
    XCO[xianshi_clear_operations]
    XNO[xianshi_name_removal_operations]
    XI[xianshi_item]
    XO[xianshi_operations]
    XSO[xianshi_stamina_operations]
    XWL[xianshi_watchlist]
    XWO[xianshi_watch_operations]
    AS[auction_sessions]
    AC[auction_current]
    AH[auction_history]
    AQO[auction_queue_operations]
    ABO[auction_bid_operations]
    ASO[auction_settlement_operations]
    API[auction_pending_items]
    APC[auction_pending_claim_operations]
    DSO[dufang_share_operations]
    DSP[dufang_share_progress]
    DB[dufang_bets]
    DBO[dufang_bet_operations]
    DPO[dufang_payout_operations]
    DBR[dufang_bet_resolutions]
    DOB[dufang_player_outbox]
    RC[reward_claims]
    RCA[compensation_reward_definitions]
    ADSO[admin_id_swap_operations]
    ADUO[admin_id_update_operations]
    AQB[admin_qqid_batches]
    AQE[admin_qqid_batch_entries]
    BH[admin_blackhouse_users]
    AAS[admin_* 单次/批量调整回执表]
  end
  subgraph P[player.db]
    PA[player_accessory]
    ASM[attached_schema_migrations]
    ST[statistics]
    ABSE[auction_bid_statistics_events]
    ASSE[auction_settlement_statistics_events]
    SRR[season_rank_event_receipts]
    UD[unseal_data]
    DSPR[dufang_share_player_receipts]
    DPOR[dufang_player_operation_receipts]
    DSPF[dufang_sharing_preferences]
    ISSR[admin_id_swap_step_receipts]
    IUSR[admin_id_update_step_receipts]
  end
  subgraph T[trade.db]
    GI[guishi_info]
    GOC[guishi_order_create_operations]
    GCN[guishi_order_cancel_operations]
    GM[guishi_match_operations]
    GE[guishi_expired_order_operations]
    GIM[guishi_immediate_match_requests]
    APU[auction_player_upload]
  end
  subgraph I[xiuxian_impart.db]
    XI2[xiuxian_impart]
  end

  APG --> PA
  PKG --> UX
  PKG --> BK
  SGL --> SGO
  SGO --> UX
  SGO --> SGL
  BDO --> BA
  BDO --> UX
  BWO --> BA
  BWO --> UX
  BAO --> BA
  BLD --> BA
  TGD -->|跨库 ATTACH| UX
  TGD -->|跨库 ATTACH| GI
  TGW -->|跨库 ATTACH| UX
  TGW -->|跨库 ATTACH| GI
  GOC --> GI
  GCN --> GI
  GM --> GI
  GE --> GI
  GIM --> GI
  GTO -->|跨库| GI
  GTO --> BK
  XLO --> XI
  XLO --> BK
  XLO --> UX
  XPO --> XI
  XPO --> BK
  XRO --> XI
  XRO --> BK
  XCO --> XI
  XCO --> BK
  XNO --> XI
  XNO --> BK
  XO --> XI
  XO --> UX
  XO --> BK
  XSO --> UX
  XWL --> XI
  XWO --> XWL
  AS --> AC
  AQO -->|跨库| APU
  AQO --> BK
  APU -->|跨库 开拍迁入| AC
  ABO --> AC
  ABO --> UX
  AC --> AH
  AC --> ASO
  ASO --> UX
  ASO --> BK
  ASO --> API
  API --> APC
  APC --> BK
  ABO -->|跨库 投影| ABSE
  ABSE --> ST
  ASO -->|跨库 投影| ASSE
  ASSE --> ST
  DBO --> DB
  DBO --> UX
  DPO --> UX
  DPO --> DB
  DBR --> DPO
  DPO --> DOB
  DBR --> DOB
  DOB -->|跨库 发件箱投递 非单事务| DPOR
  DPOR --> UD
  DSO --> DSP
  DSP --> UX
  DSO -->|跨库| DSPR
  DSPR --> UD
  DSPF --> DSO
  ASM --> PA
  RCA --> RC
  ADSO -->|跨库 逐步提交| ISSR
  ADUO -->|跨库 逐步提交| IUSR
  AQB --> AQE
  AQE --> ADUO
  AAS --> UX
  AAS --> BK
  AAS -->|跨库 ATTACH| PA
  AAS -->|跨库 ATTACH| XI2
  AAS --> OL
  APG --> OL
  PKG --> OL
  SGO --> OL
  BDO --> EL
  BWO --> EL
  TGD --> EL
  TGW --> EL
  XO --> EL
  ABO --> EL
  ASO --> EL
  DBO --> EL
  DPO --> EL
  DSP --> EL
  AAS --> EL
  EO --> UX
```

跨库要点小结：

| 跨库边 | 方式 | 是否单事务 |
|---|---|---|
| xiuxian.db `user_xiuxian.stone` 与 trade.db `guishi_info`（鬼市存取、摆摊下单） | `ATTACH DATABASE trade.db AS guishi_trade` | 是 |
| trade.db `auction_player_upload` 与 xiuxian.db `auction_queue_operations` | `ATTACH`（推断，以 xiuxian.db 为主连接） | 是（推断） |
| xiuxian.db `dufang_player_outbox` 与 player.db `dufang_player_operation_receipts` | 发件箱模式，逐步提交 | 否，靠回执去重与对账 |
| xiuxian.db 拍卖出价/结算与 player.db 统计投影 | 事件回放账本（`*_statistics_events`） | 否，靠事件键去重 |
| xiuxian.db 与 player.db `player_accessory`（饰品礼包、后台饰品操作） | `ATTACH DATABASE player.db AS player_data` | 是 |
| xiuxian.db 与 xiuxian_impart.db `xiuxian_impart` | `ATTACH DATABASE ... AS impart_data` | 是 |
| xiuxian.db `admin_id_swap/update_operations` 与各库分步回执 | `CrossDatabaseCoordinator` 逐步提交 + `needs_reconcile` + `ReconcileService` | 否 |

