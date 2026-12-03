# 数据库文档：核心领域（01-core）

本文覆盖分片 `/tmp/xiuxian_ddl_slices/01-core.json` 中全部 168 张表（分片 226 条记录，重复定义与 `IF`/`player_data` 误识别项已合并）。

## 阅读说明

- 运行时共 5 个 SQLite 文件（`paths.py`、`infrastructure/database/catalog.py`）：`xiuxian.db`（game_db）、`player.db`、`trade.db`、`xiuxian_impart.db`、`message.db`。
- 分库规则：`features/*/migrations.py` 只导出 `apply_*` 函数；迁移清单与分库白名单在 `plugin.py::build_migrations()` 的 `migrations_for_database()`。未列入任何白名单的版本默认落在 `xiuxian.db`；`_PLAYER_DATABASE_MIGRATION_VERSIONS` 落在 `player.db`；`_TRADE_DATABASE_MIGRATION_VERSIONS` 落在 `trade.db`；`_IMPART_DATABASE_MIGRATION_VERSIONS` 落在 `xiuxian_impart.db`；`_MESSAGE_DATABASE_MIGRATION_VERSIONS` 为 `platform.001` 与 `message.001`，落在 `message.db`。`platform.001` 在 5 个库都执行。
- 跨库：真正的单事务只有 `ATTACH DATABASE`（各 `transaction_service.py` 中 `ATTACH DATABASE ... AS player_data`）；`CrossDatabaseCoordinator` 是逐步提交加 `needs_reconcile` 对账，不回滚已提交步骤。
- 「权威定义位置」指启动迁移中创建该表的 `apply_*` 函数及版本号（版本号见 `plugin.py` 迁移清单）；`transaction_service.py` / `repository.py` 中的 `CREATE TABLE IF NOT EXISTS` 为兼容性重复定义。
- `game_migrations.py` 的 `xiuxian_schema_migrations` 只管索引/去重/排行触发器，版本号为日期风格，与各库的 `schema_migrations` 不是同一张表。
- 字段说明标注「（推断）」表示来自 DDL 默认值、读写方式或命名的推断；标注「待确认」表示无法从代码确定。
- 各功能的 `*_operations` 表只是领域侧回执；涉及幂等/审计的依赖均指向 `xiuxian.db` 的 `operation_ledger` + `operation_audit`（联合主键 `operation_id+action`，`status` 取值 `started/applied/rejected/failed/needs_reconcile`）。

### 回执表公共模式

本领域绝大多数 `*_operations` 表遵循同一模式，后文各表只列差异列：

| 公共列 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 操作幂等键，由应用层生成；重复提交返回同一回执 |
| payload | TEXT | NOT NULL | 请求快照（JSON），重放比对与审计用 |
| result_json | TEXT | 多数 NOT NULL | 业务结果快照（JSON），用于向玩家回显 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 写入时间 |

请求路径不执行 DDL，写入前校验「表存在 + 所需列齐全」，缺失返回 `schema_missing`。

## 概览

| 表名 | 所在库 | 权威定义位置 | 用途 |
| --- | --- | --- | --- |
| operation_ledger | 5 个库均有 | platform.001 infrastructure/database/migrations.py | 幂等台账 |
| operation_audit | 5 个库均有 | platform.001 | 操作审计流水 |
| domain_outbox | 5 个库均有 | platform.001 | 领域事件发件箱 |
| schema_migrations | 5 个库各一张 | platform.001 game_migrations.py:25 | 迁移版本记录 |
| sign_in_effect_operations | xiuxian.db | compatibility/sign_in_effects.py:52（兼容层自建） | 旧版签到效果幂等回执 |
| base_feature_migrations | xiuxian.db | base.001 features/base/migrations.py:5 | base 领域迁移版本 |
| player_rename_operations | xiuxian.db | base.002 | 改名回执 |
| player_root_reroll_operations | xiuxian.db | base.008 | 灵根重抽回执 |
| direct_breakthrough_operations | xiuxian.db | base.009 | 直接突破回执 |
| direct_breakthrough_plans | xiuxian.db | base.010 | 突破效果计划快照 |
| direct_breakthrough_relation_rewards | xiuxian.db | base.010 | 突破关系奖励事件回执 |
| direct_breakthrough_relation_receipts | player.db | base.011 | 突破关系奖励 player 侧回执 |
| player_stamina_operations | xiuxian.db | base.012 | 体力变更回执 |
| stone_contest_operations | xiuxian.db | base.003 | 灵石转账/切磋回执 |
| stone_robbery_operations | xiuxian.db | base.004 | 抢夺灵石回执 |
| statistics | player.db | base.005 / base.011 及 buff.003~.017 逐列追加 | 玩家统计宽表（中文列名） |
| xiangyuan_groups | xiuxian.db | base.006 | 仙缘红包群计数器 |
| xiangyuan_gifts | xiuxian.db | base.006 | 仙缘红包主表 |
| xiangyuan_gift_items | xiuxian.db | base.006 | 仙缘红包附带物品 |
| xiangyuan_receivers | xiuxian.db | base.006 | 仙缘红包领取记录 |
| xiangyuan_create_operations | xiuxian.db | base.006 | 发红包回执 |
| xiangyuan_claim_operations | xiuxian.db | base.006 | 领红包回执 |
| xiangyuan_limit | player.db | base.007 | 仙缘每日发送/领取次数 |
| beg_feature_migrations | xiuxian.db | beg.001 | beg 领域迁移版本 |
| beg_daily_reward_operations | xiuxian.db | beg.001 features/beg/repository.py:40 | 乞讨每日奖励回执 |
| novice_gift_claim_operations | xiuxian.db | beg.001 features/beg/repository.py:46 | 新手礼包领取回执 |
| buff_feature_migrations | xiuxian.db | buff.001 | buff 领域迁移版本 |
| partner_token_operations | xiuxian.db | buff.002 | 双修道具使用回执 |
| partner_two_exp_usage | player.db | buff.003 | 双修经验次数计数 |
| partner_cultivation_operations | xiuxian.db | buff.004 | 双修回执 |
| partner | player.db | buff.005 | 道侣关系 |
| status | player.db | buff.005 | 玩家状态标记 |
| partner_cultivation_invites | player.db | buff.005 | 双修邀请 |
| normal_pvp_operations | xiuxian.db | buff.006 | 切磋回执 |
| closing_settlement_operations | xiuxian.db | buff.008 | 闭关结算回执 |
| closing_statistics_events | player.db | buff.009 | 闭关统计增量事件 |
| normal_training_operations | xiuxian.db | buff.010 | 修炼/挖矿定时任务 |
| closing_enter_operations | xiuxian.db | buff.012 | 进入闭关回执 |
| blessed_spot_operations | xiuxian.db | buff.014 features/buff/operation_schema.py:15 | 福地操作回执 |
| stone_training_operations | xiuxian.db | buff.015 operation_schema.py:28 | 灵石修炼回执 |
| mentor_dissolution_operations | xiuxian.db | buff.016 | 解除师徒回执 |
| partner_protection_operations | xiuxian.db | features/buff/transaction_service.py:141（仅此处定义） | 道侣保护状态变更回执 |
| partner_bind_operations | xiuxian.db | transaction_service.py:744（仅此处定义） | 道侣绑定回执 |
| partner_unbind_operations | xiuxian.db | transaction_service.py:877（仅此处定义） | 道侣解绑回执 |
| partner_breakthrough_operations | xiuxian.db | transaction_service.py:1134（仅此处定义） | 道侣突破回执 |
| mentor_bind_operations | xiuxian.db | transaction_service.py:1276（仅此处定义） | 师徒绑定回执 |
| mentor_applications | player.db | transaction_service.py:1457（仅此处定义） | 拜师申请 |
| mentor | player.db | base.011 features/base/migrations.py:76；transaction_service.py:1476 | 师徒关系（师傅视角） |
| mentor_application_create_operations | xiuxian.db | transaction_service.py:1487（仅此处定义） | 发起拜师申请回执 |
| mentor_application_resolution_operations | xiuxian.db | transaction_service.py:1496（仅此处定义） | 处理拜师申请回执 |
| mentor_protection_operations | xiuxian.db | transaction_service.py:1709（仅此处定义） | 师徒保护状态变更回执 |
| mentor_expel_operations | xiuxian.db | transaction_service.py:1948（仅此处定义） | 逐出徒弟回执 |
| mentor_breakthrough_reward_operations | xiuxian.db | transaction_service.py:2023（仅此处定义） | 师傅突破返修回执 |
| apprentice_leave_operations | xiuxian.db | transaction_service.py:2094（仅此处定义） | 徒弟叛离回执 |
| mentor_graduation_operations | xiuxian.db | transaction_service.py:2157（仅此处定义） | 徒弟出师回执 |
| mentor_transmission_operations | xiuxian.db | transaction_service.py:2248（仅此处定义） | 师徒传功回执 |
| info_feature_migrations | xiuxian.db | legacy.info.001 features/info/migrations.py:5 | info 领域迁移版本 |
| avatar | player.db | info.avatar.001 | 玩家头像 |
| avatar_operation_receipts | player.db | info.avatar.001 | 头像操作回执 |
| avatar_initialization_plans | player.db | info.avatar.002 | 头像初始化计划 |
| lunhui_feature_migrations | xiuxian.db | legacy.lunhui.001 | lunhui 领域迁移版本 |
| cultivation_reset_operations | xiuxian.db | features/lunhui/transaction_service.py（仅此处定义） | 轮回重置回执 |
| lunhui_recall_operations | xiuxian.db | features/lunhui/transaction_service.py（仅此处定义） | 轮回追忆回执 |
| lunhui_settlement_operations | xiuxian.db | features/lunhui/transaction_service.py（仅此处定义） | 轮回结算回执 |
| past_life_feature_migrations | xiuxian.db | legacy.past_life.001 | past_life 领域迁移版本 |
| past_life | player.db | past_life.002 | 前世数据 |
| past_life_start_operations | xiuxian.db | past_life.003 | 前世开始回执 |
| past_life_choice_operations | xiuxian.db | past_life.003 | 前世选择回执 |
| past_life_final_operations | xiuxian.db | past_life.003 | 前世结算回执 |
| past_life_reset_operations | xiuxian.db | past_life.003 | 前世重置回执 |
| past_life_reset_targets | xiuxian.db | past_life.003 | 前世重置目标明细 |
| sect_feature_migrations | xiuxian.db | sect.001 | sect 领域迁移版本 |
| sect_rename_operations | xiuxian.db | sect.002 | 宗门改名回执 |
| sect_member_join_operations | xiuxian.db | sect.003 | 入宗回执 |
| sect_member_removal_operations | xiuxian.db | sect.004 | 成员移除回执 |
| sect_position_change_operations | xiuxian.db | sect.005 | 职位变更回执 |
| sect_donation_operations | xiuxian.db | sect.006 | 宗门捐献回执 |
| sect_shop_weekly_purchases | xiuxian.db | sect.007 | 宗门商店每周限购计数 |
| sect_shop_purchase_operations | xiuxian.db | sect.007 | 宗门商店购买回执 |
| sect_mainbuff_learn_operations | xiuxian.db | sect.008 | 学习主 Buff 回执 |
| sect_secbuff_learn_operations | xiuxian.db | sect.009 | 学习副 Buff 回执 |
| sect_elixir_claim_operations | xiuxian.db | sect.010 | 领取宗门丹药回执 |
| sect_weekly_goal | xiuxian.db | sect.011 | 宗门周目标进度 |
| sect_weekly_reward_operations | xiuxian.db | sect.011 | 周目标奖励回执 |
| boss_limit | player.db | sect.012 | 周目标个人领取上限 |
| sect_disband_operations | xiuxian.db | sect.013 | 手动解散宗门回执 |
| sect_fairyland_operations | xiuxian.db | sect.014 | 宗门仙府升级回执 |
| sect_scheduled_material_grants | xiuxian.db | sect.015 | 宗门材料定时发放记录 |
| sect_task_state | xiuxian.db | sect.016 | 宗门任务状态 |
| sect_task_claim_operations | xiuxian.db | sect.017 | 宗门任务领取回执 |
| sect_task_settlement_operations | xiuxian.db | sect.018（列由 sect.020 追加） | 宗门任务结算回执 |
| sect_operations | xiuxian.db | sect.019 features/sect/schema.py | 宗门通用操作回执 |
| sect_close_mountain_operations | xiuxian.db | sect.019 | 闭山回执 |
| sect_creation_operations | xiuxian.db | sect.019 | 创建宗门回执 |
| sect_daily_reset_operations | xiuxian.db | sect.019 | 宗门每日重置回执 |
| sect_inactive_disband_operations | xiuxian.db | sect.019 | 不活跃宗门解散回执 |
| sect_elixir_room_operations | xiuxian.db | sect.019 | 丹房操作回执 |
| sect_open_join_operations | xiuxian.db | sect.019 | 开启招募回执 |
| sect_close_join_operations | xiuxian.db | sect.019 | 关闭招募回执 |
| sect_name_refresh_operations | xiuxian.db | sect.019 | 宗门名称刷新回执 |
| sect_owner_inherit_operations | xiuxian.db | sect.019 | 宗主继承回执 |
| sect_practice_operations | xiuxian.db | sect.019 | 宗门修炼回执 |
| sect_buff_search_operations | xiuxian.db | sect.019 | 宗门 Buff 搜索回执 |
| sect_fairyland_feature_migrations | xiuxian.db | sect_fairyland.001 | sect_fairyland 领域迁移版本 |
| sect_fairyland_claim_operations | player.db | sect_fairyland.002 | 仙府领取回执 |
| sect_fairyland_claim_days | player.db | sect_fairyland.002 | 仙府领取天数 |
| lottery_pool_state | xiuxian.db | lottery.001 | 抽奖池状态 |
| lottery_legacy_migrations | xiuxian.db | lottery.001 | 抽奖迁移版本 |
| lottery_settlement_operations | xiuxian.db | lottery.002 | 抽奖结算回执 |
| lottery_participants | xiuxian.db | lottery.002 | 抽奖参与者 |
| lottery_winner_history | xiuxian.db | lottery.002 | 中奖历史 |
| sign_in_operations | xiuxian.db | sign_in.001 | 签到回执 |
| sign_in_statistics_events | xiuxian.db | sign_in.002 | 签到统计事件 |
| sign_in_statistics_projection | xiuxian.db | sign_in.002 | 签到统计投影 |
| sign_in_task_events | xiuxian.db | sign_in.003 | 签到任务事件 |
| sign_in_task_projection | xiuxian.db | sign_in.003 | 签到任务投影 |
| sign_in_daily | xiuxian.db | sign_in.004（列由 sign_in.005 追加） | 每日签到回执 |
| status_feature_migrations | xiuxian.db | legacy.status.001 | status 领域迁移版本 |
| tasks_feature_migrations | xiuxian.db | legacy.tasks.001 | tasks 领域迁移版本 |
| xiuxian_tasks | player.db | tasks.001（legacy.tasks.001 亦建） | 修仙任务进度 |
| task_progress_event_operations | player.db | tasks.001 | 任务进度事件回执 |
| task_reward_claim_operations | xiuxian.db | tasks.002（列由 tasks.003 追加） | 任务奖励领取回执 |
| task_reward_claim_reservations | xiuxian.db | tasks.002 | 任务奖励领取预留 |
| task_reward_claim_player_operations | player.db | tasks.004 | 任务奖励领取 player 侧回执 |
| economy_log | xiuxian.db | economy_ledger.002 | 全仓经济审计流水 |
| economy_operations | xiuxian.db | economy_ledger.003 | 转账幂等回执 |
| title_feature_migrations | player.db | title.001 | title 领域迁移版本 |
| title | player.db | title.001（列由 title.002 追加） | 玩家称号 |
| title_transaction_operations | player.db | title.001（列由 title.002 追加） | 称号变更回执 |
| training_feature_migrations | xiuxian.db | legacy.training.001 | training 领域迁移版本 |
| training | player.db 与 xiuxian.db | legacy.training.001（player）；tianti_training.008（game） | 天梯修炼状态 |
| training_state_operations | player.db 与 xiuxian.db | 同上 | 修炼状态变更回执 |
| training_event_operations | xiuxian.db | training.001 | 天梯修炼事件回执 |
| training_purchase_operations | xiuxian.db | training.003 | 天梯修炼购买回执 |
| admin_training_reset_operations | xiuxian.db | training.004 | 管理员重置修炼回执 |
| admin_training_reset_targets | xiuxian.db | training.004 | 管理员重置目标 |
| training_event_resolutions | xiuxian.db | training.005 | 修炼事件裁决 |
| work_feature_migrations | xiuxian.db | work.001 | work 领域迁移版本 |
| work_daily_refresh_reset_operations | xiuxian.db | work.002 | 每日刷新重置回执 |
| work_daily_refresh_reset_targets | xiuxian.db | work.002 | 每日刷新重置目标 |
| work_item_use_operations | xiuxian.db | work.003 | 打工道具使用回执 |
| work_offer_snapshots | xiuxian.db | work.004 | 打工邀约快照 |
| work_active_snapshots | xiuxian.db | work.004 | 打工进行中快照 |
| work_refresh_operations | xiuxian.db | work.005 | 打工刷新回执 |
| work_abort_cleanup_operations | xiuxian.db | work.006 | 放弃打工清理回执 |
| work_claim_operations | xiuxian.db | work.007 | 打工领取回执 |
| work_settlement_operations | xiuxian.db | work.008 | 打工结算回执 |
| user_xiuxian | xiuxian.db | infrastructure/database/game_storage.py:245（建表）+ 多个迁移追加列 | 修仙玩家主表 |
| user_cd | xiuxian.db | game_storage.py:290 | 玩家冷却时间 |
| sects | xiuxian.db | game_storage.py:315 | 宗门主表 |
| back | xiuxian.db | game_storage.py:299 | 背包 |
| buffinfo | xiuxian.db | game_storage.py:307 | 玩家 Buff |
| user_tribulation | xiuxian.db | game_storage.py:323 | 天劫记录 |
| xiuxian_numeric_rank_generation | xiuxian.db | game_migrations.py:244 | 数值排行代数 |
| xianshi_item | trade.db | trade.010 | 闲市挂单 |
| guishi_item | trade.db | trade.003 | 柜市物品 |
| guishi_info | trade.db | trade.003 | 柜市信息 |
| auction_player_upload | trade.db | trade.001 / auction.004 | 拍卖上架 |
| auction_current | trade.db | trade.001 | 当前拍卖 |
| auction_history | trade.db | trade.001 | 拍卖历史 |
| xiuxian_impart | xiuxian_impart.db | impart.009（列由 impart.010 等追加） | 传音/水晶数据 |
| messages | message.db | message.001 infrastructure/database/message_store.py | 消息缓存 |
| user_nicknames | message.db | message.001 | 用户昵称缓存 |
| season_rank | xiuxian.db | season_rank.001 message_store.py | 赛季排行 |
| web_audit | xiuxian.db | infrastructure/observability/audit.py:39（惰性建表） | Web 管理端审计 |

## 各表详解

### 1. base 领域（features/base）

本组表均在 `xiuxian.db`（`base.005 / 007 / 011` 三个版本例外，落在 `player.db`）。仓储写事务开在 game 库，再 `ATTACH` player 库。

#### sign_in_effect_operations
- 用途：兼容层 `LegacySignInEffects` 的签到效果幂等回执，防止旧入口重复发放。
- 定义位置：`compatibility/sign_in_effects.py:52`（请求时惰性 `CREATE TABLE IF NOT EXISTS`，无启动迁移版本）。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| created_at | TIMESTAMP | NOT NULL | 回执写入时间 |

- 依赖：上游为签到效果应用层；下游无。

#### base_feature_migrations
- 用途：记录 base 领域已应用的迁移版本。
- 定义位置：base.001 `features/base/migrations.py:5`。
- 字段：`version TEXT PRIMARY KEY`，取值如 `base.001`。
- 依赖：写入者为迁移运行器；与 `schema_migrations` 的区别是它记录的是领域内版本号。

#### player_rename_operations
- 用途：玩家改名回执（含道号改名）。
- 定义位置：base.002 `features/base/migrations.py:11`。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| rename_type | TEXT | NOT NULL | 改名类型（推断：区分改名/改道号等） |
| new_name | TEXT | NOT NULL | 新名字 |
| previous_name | TEXT | NOT NULL | 旧名字 |
| payload | TEXT | 可空 | 请求快照 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 写入时间 |

- 依赖：上游 `user_xiuxian`（读取并更新名字），下游回复展示。

#### player_root_reroll_operations
- 用途：灵根重抽回执。
- 定义位置：base.008 `features/base/migrations.py:29`。
- 字段：公共列 `operation_id`、`created_at`；`user_id TEXT NOT NULL`；`payload TEXT NOT NULL`（请求快照）；`result_json TEXT NOT NULL`（重抽结果）。
- 依赖：上游 `user_xiuxian`（灵根字段）、`user_cd`（重抽冷却，推断）。

#### direct_breakthrough_operations
- 用途：直接突破回执，记录突破前后等级与修为损失。
- 定义位置：base.009 `features/base/migrations.py:44`；`payload` 列由同文件约第 60 行的 `ALTER TABLE` 补加。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| outcome | TEXT | NOT NULL | 突破结果（成功/失败，推断） |
| from_level / to_level | TEXT | NOT NULL | 突破前后境界 |
| exp_loss | INTEGER | NOT NULL | 失败损失修为 |
| payload | TEXT | NOT NULL DEFAULT '' | 请求快照 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 写入时间 |

- 依赖：上游 `user_xiuxian`、`user_cd`；下游 `statistics`（突破次数/成功/失败列）、道侣/师徒奖励链路（`direct_breakthrough_relation_rewards`）。

#### direct_breakthrough_plans
- 用途：突破效果执行计划快照，用于重放时核对效果文案。
- 定义位置：base.010 `features/base/migrations.py:67`。
- 字段：`operation_id TEXT PRIMARY KEY`；`payload TEXT NOT NULL`（计划内容）；`effects_message TEXT NOT NULL DEFAULT ''`（效果提示文案）。
- 依赖：与 `direct_breakthrough_operations` 同一 `operation_id`。

#### direct_breakthrough_relation_rewards
- 用途：突破触发的道侣/师徒奖励事件回执（game 侧）。
- 定义位置：base.010 `features/base/migrations.py:71`。
- 字段：`event_id TEXT PRIMARY KEY`；`payload TEXT NOT NULL`（奖励事件内容）。
- 依赖：下游为 `player.db` 的 `direct_breakthrough_relation_receipts`（同一 `event_id`）。

#### direct_breakthrough_relation_receipts（player.db）
- 用途：关系奖励在 player 库的落地状态，三阶段 `prepared -> applied / skipped`。
- 定义位置：base.011 `features/base/migrations.py:78`。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| event_id | TEXT | PRIMARY KEY | 对应 game 侧奖励事件 |
| intent | TEXT | NOT NULL | 奖励意图（给道侣/师傅/徒弟，推断） |
| payload | TEXT | NOT NULL | 奖励内容 |
| status | TEXT | NOT NULL CHECK IN ('prepared','applied','skipped') | 落地状态 |

- 依赖：上游 `direct_breakthrough_relation_rewards`；下游 `partner`、`mentor`、`statistics`。

#### player_stamina_operations
- 用途：体力消耗/恢复回执。
- 定义位置：base.012 `features/base/migrations.py:103`。
- 字段：公共列；`payload TEXT NOT NULL`；`stamina_after INTEGER NOT NULL`（操作后体力）。
- 依赖：上游 `user_xiuxian.user_stamina`（由 `game_migrations.py` 追加）。

#### stone_contest_operations
- 用途：灵石转账与「切磋付灵石」回执。
- 定义位置：base.003 `features/base/migrations.py:121`。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| payer_id / receiver_id | TEXT | NOT NULL | 付款方/收款方 |
| requested_amount | INTEGER | NOT NULL | 请求金额 |
| transferred_amount | INTEGER | NOT NULL | 实际转账金额 |
| payer_balance | INTEGER | NOT NULL | 付款方转后余额 |
| operation_type | TEXT | NOT NULL DEFAULT 'transfer' | 操作类型 |
| thief_id / victim_id | TEXT | NOT NULL DEFAULT '' | 抢夺场景的双方（推断） |
| outcome | TEXT | NOT NULL DEFAULT '' | 结果 |
| penalty_amount | INTEGER | NOT NULL DEFAULT 0 | 罚款金额（推断） |
| stamina_cost | INTEGER | NOT NULL DEFAULT 0 | 消耗体力 |
| thief_stamina | INTEGER | NOT NULL DEFAULT 0 | 抢夺方剩余体力 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 写入时间 |

- 依赖：上游 `user_xiuxian`（stone、user_stamina）、`operation_ledger`；下游 `economy_log`。

#### stone_robbery_operations
- 用途：抢夺灵石回执。
- 定义位置：base.004 `features/base/migrations.py:158`。
- 字段：公共列；`robber_id TEXT NOT NULL`；`victim_id TEXT NOT NULL`；`result_json TEXT NOT NULL`（抢夺结果）。
- 依赖：上游 `user_xiuxian`；下游 `statistics`（base.005 追加列）、`economy_log`。

#### statistics（player.db）
- 用途：玩家统计数据宽表，列名直接使用中文，由多个领域迁移逐列追加。
- 定义位置：base.005 `features/base/migrations.py:171`（`CREATE TABLE ... (user_id TEXT PRIMARY KEY)` 模板）；base.011、buff.003/005/007/009/011/013/017、past_life.002 等通过 `ALTER TABLE ADD COLUMN` 追加列。请求路径不执行 DDL。
- 字段：

| 字段 | 类型 | 约束 | 来源 | 说明 |
| --- | --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | base.005 | 玩家 |
| 突破次数 | INTEGER | DEFAULT 0 | base.011 | 突破总次数 |
| 突破成功 | INTEGER | DEFAULT 0 | base.011 | 成功次数 |
| 突破失败 | INTEGER | DEFAULT 0 | base.011 | 失败次数 |
| 突破损失修为 | INTEGER | DEFAULT 0 | base.011 | 失败损失修为累计 |
| 师父突破返修 | INTEGER | DEFAULT 0 | base.011 | 师傅获得的返修 |
| 徒弟突破回馈 | INTEGER | DEFAULT 0 | base.011 | 徒弟获得的回馈 |
| 双修次数 | INTEGER | DEFAULT 0 | buff.005 | 双修次数 |
| 切磋胜利 / 切磋失败 | INTEGER | DEFAULT 0 | buff.007 | 切磋胜负 |
| 闭关时长 | INTEGER | DEFAULT 0 | buff.009 | 闭关累计时长 |
| 闭关修为 | INTEGER | DEFAULT 0 | buff.009 | 闭关获得修为 |
| 闭关灵石消耗 | INTEGER | DEFAULT 0 | buff.009 | 闭关消耗灵石 |
| 修炼次数 / 修炼修为 | INTEGER | DEFAULT 0 | buff.011 | 修炼统计 |
| 凡人挖矿次数 | INTEGER | DEFAULT 0 | buff.011 | 挖矿次数 |
| 灵石获取 | INTEGER | DEFAULT 0 | buff.011 | 获得灵石 |
| 闭关次数 | INTEGER | DEFAULT 0 | buff.013 | 进入闭关次数 |
| 师徒清退修为 | INTEGER | DEFAULT 0 | buff.017 | 师徒清退时修为 |
| 前尘往事次数 | INTEGER | DEFAULT 0 | past_life.002 | 前世次数 |

  其余由本分片外领域（arena、auction、training 等）追加的列，见对应分片文档。
- 依赖：上游为各业务回执写入；下游为排行榜/个人统计展示。

#### xiangyuan_groups
- 用途：仙缘红包按 QQ 群维护的发包计数器。
- 定义位置：base.006 `features/base/migrations.py:184`。
- 字段：`group_id TEXT PRIMARY KEY`；`next_gift_id INTEGER NOT NULL DEFAULT 1`（下一个红包编号）；`legacy_imported INTEGER NOT NULL DEFAULT 0`（是否已导入旧 JSON 数据，推断）。
- 依赖：下游 `xiangyuan_gifts`。

#### xiangyuan_gifts
- 用途：仙缘红包主表。
- 定义位置：base.006 `features/base/migrations.py:189`。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| group_id / gift_id | TEXT / INTEGER | 联合主键 | 群号与红包编号 |
| giver_id / giver_name | TEXT | NOT NULL | 发送者 |
| stone_amount | INTEGER | NOT NULL | 红包总灵石 |
| remaining_stone | INTEGER | NOT NULL | 剩余灵石 |
| receiver_count | INTEGER | NOT NULL | 可领取人数 |
| received | INTEGER | NOT NULL DEFAULT 0 | 已领取人数 |
| create_time | TEXT | NOT NULL | 创建时间 |

- 依赖：上游 `xiangyuan_groups`、`user_xiuxian`（扣灵石）；下游 `xiangyuan_gift_items`、`xiangyuan_receivers`、`economy_log`。

#### xiangyuan_gift_items
- 用途：红包附带的物品。
- 定义位置：base.006 `features/base/migrations.py:196`。
- 字段：`group_id + gift_id + goods_id` 联合主键；`goods_name TEXT NOT NULL`；`goods_type TEXT NOT NULL`；`quantity INTEGER NOT NULL`。物品含义对应 `data/` 下物品 JSON（推断）。
- 依赖：上游 `xiangyuan_gifts`；下游 `back`（入背包）。

#### xiangyuan_receivers
- 用途：红包领取明细。
- 定义位置：base.006 `features/base/migrations.py:202`。
- 字段：`group_id + gift_id + user_id` 联合主键；`stone INTEGER NOT NULL`（领取灵石）；`items TEXT NOT NULL`（领取物品 JSON）；`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。
- 依赖：上游 `xiangyuan_gifts`；下游 `user_xiuxian`、`back`。

#### xiangyuan_create_operations / xiangyuan_claim_operations
- 用途：发红包 / 领红包回执。
- 定义位置：base.006 `features/base/migrations.py:208 / :213`。
- 字段：create 表为公共列加 `gift_id INTEGER NOT NULL`（生成的红包编号）、`send_count INTEGER NOT NULL`（发送份数）；claim 表为公共列加 `result TEXT NOT NULL`（领取结果）。
- 依赖：上游 `operation_ledger`；下游见 `xiangyuan_gifts`。

#### xiangyuan_limit（player.db）
- 用途：每玩家每日发送/领取红包次数。
- 定义位置：base.007 `features/base/migrations.py:222`。
- 字段：`user_id TEXT PRIMARY KEY`；`send_count INTEGER NOT NULL DEFAULT 0`；`receive_count INTEGER NOT NULL DEFAULT 0`；`last_reset_date TEXT NOT NULL DEFAULT ''`（上次重置日期）。
- 依赖：上游 `xiangyuan_create_operations / claim_operations`。

### 2. beg 领域（features/beg，xiuxian.db）

#### beg_feature_migrations
- 定义位置：beg.001 `features/beg/migrations.py:8`；字段 `version TEXT PRIMARY KEY`。

#### beg_daily_reward_operations
- 用途：乞讨每日奖励回执。
- 定义位置：`features/beg/repository.py:40`（由 apply_beg 调用链使用）。
- 字段：公共列（`payload`）；`stone_reward INTEGER NOT NULL`（本次奖励）；`stone INTEGER NOT NULL`（奖励后灵石，推断）。
- 依赖：上游 `user_xiuxian`；下游 `economy_log`。

#### novice_gift_claim_operations
- 用途：新手礼包领取回执。
- 定义位置：`features/beg/repository.py:46`。
- 字段：公共列（`payload`）；`stone INTEGER NOT NULL`（领取后灵石，推断）。
- 依赖：上游 `user_xiuxian`、`back`。

### 3. buff 领域（道侣/师徒/闭关/修炼/切磋/福地）

除特别标注外均在 `xiuxian.db`；`partner`、`status`、`statistics`、`partner_two_exp_usage`、`partner_cultivation_invites`、`mentor`、`mentor_applications`、`closing_statistics_events` 在 `player.db`。

#### buff_feature_migrations
- 定义位置：buff.001 `features/buff/migrations.py:9`；字段 `version TEXT PRIMARY KEY`。

#### partner_token_operations
- 用途：双修令牌（道具）使用回执。
- 定义位置：buff.002 `features/buff/migrations.py:15`；重复定义 `transaction_service.py:1016`。
- 字段：公共列；`used_tokens INTEGER NOT NULL`（消耗令牌数）；`used_count INTEGER NOT NULL`（累计使用次数）；`item_remaining INTEGER NOT NULL`（道具剩余数量）。
- 依赖：上游 `back`（扣道具）；下游 `partner_two_exp_usage`。

#### partner_two_exp_usage（player.db）
- 用途：每玩家双修经验加成已用次数。
- 定义位置：buff.003 `features/buff/migrations.py:24`；重复定义 `presentation/two_exp_cd.py:33`、`transaction_service.py:586/1022`。
- 字段：`user_id TEXT PRIMARY KEY`；`used_count INTEGER NOT NULL DEFAULT 0`；`updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。
- 依赖：上游 `partner_token_operations`。

#### partner_cultivation_operations
- 用途：双修回执，记录双方修为、好感变化。
- 定义位置：buff.004 `features/buff/migrations.py:32`；重复定义 `transaction_service.py:547`。
- 字段：公共列；`exp_1 / exp_2 INTEGER NOT NULL`（双方获得修为）；`used_count INTEGER NOT NULL`（本次使用次数）；`affection_1 / affection_2 INTEGER NOT NULL`（双方好感变化）。
- 依赖：上游 `partner`（校验关系）、`user_xiuxian`（修为）；下游 `statistics.双修次数`。

#### partner（player.db）
- 用途：道侣关系表，每玩家一行。
- 定义位置：buff.005 `features/buff/migrations.py:40`（基表），列由同文件约第 44 行与 base.011 追加。
- 字段：`user_id TEXT PRIMARY KEY`；`partner_id TEXT`（道侣 QQ 号）；`bind_time TEXT`（绑定时间）；`affection INTEGER DEFAULT 0`（好感度）。
- 依赖：上游 `partner_bind/unbind_operations`；下游双修、道侣突破。

#### status（player.db）
- 用途：玩家状态标记表。
- 定义位置：buff.005 `features/buff/migrations.py:52`。
- 字段：`user_id TEXT PRIMARY KEY`；`two_exp_protect TEXT`（双修经验保护状态，推断为到期时间或标记）。
- 依赖：由道侣保护操作写入（`partner_protection_operations`、`mentor_protection_operations`，推断）。

#### partner_cultivation_invites（player.db）
- 用途：双修邀请。
- 定义位置：buff.005 `features/buff/migrations.py:67`；重复定义 `transaction_service.py:274`（带 `{prefix}` 模板）。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| invite_id | TEXT | PRIMARY KEY | 邀请编号 |
| inviter_id / target_id | TEXT | NOT NULL | 发起方/目标 |
| count | INTEGER | NOT NULL | 邀请的双修次数 |
| status | TEXT | NOT NULL | 邀请状态（待处理/接受/拒绝/过期，推断） |
| created_at / expires_at | REAL | NOT NULL | 创建与过期时间（Unix 秒，推断） |
| resolved_at | REAL | 可空 | 处理时间 |

- 依赖：上游 `partner`；下游 `partner_cultivation_operations`。

#### normal_pvp_operations
- 用途：切磋回执。
- 定义位置：buff.006 `features/buff/migrations.py:84`；重复定义 `transaction_service.py:3026`。
- 字段：公共列（`payload`、`result_json`）。
- 依赖：上游 `user_xiuxian`、`user_cd`；下游 `statistics.切磋胜利/失败`。

#### closing_settlement_operations
- 用途：闭关结算回执。
- 定义位置：buff.008 `features/buff/migrations.py:100`；列由同文件约第 104 行追加；重复定义 `transaction_service.py:2567/2630`。
- 字段：公共列（`payload`、`result_json`）；`exp_time INTEGER NOT NULL DEFAULT 0`（闭关有效时长，推断）；`effects_event_id TEXT`（对应 `closing_statistics_events.event_id`）；`occurred_at TEXT`（结算发生时间）。
- 依赖：上游 `closing_enter_operations`、`user_xiuxian`；下游 `closing_statistics_events`（player.db）。

#### closing_statistics_events（player.db）
- 用途：闭关统计增量事件，保证同一事件同一统计键只累加一次。
- 定义位置：buff.009 `features/buff/migrations.py:122`。
- 字段：`event_id + event_key` 联合主键；`user_id TEXT NOT NULL`；`increment INTEGER NOT NULL`（增量）；`created_at TEXT NOT NULL`。`event_key` 对应 `statistics` 中的中文列名（推断）。
- 依赖：上游 `closing_settlement_operations`；下游 `statistics`。

#### normal_training_operations
- 用途：修炼/凡人挖矿的定时任务记录，既作回执也作调度状态。
- 定义位置：buff.010 `features/buff/migrations.py:130`；重复定义 `transaction_service.py:2673`。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| user_id | TEXT | NOT NULL | 玩家 |
| payload | TEXT | NOT NULL | 请求快照 |
| kind | TEXT | NOT NULL | 任务种类（修炼/挖矿等，推断） |
| create_time / scheduled_time | TEXT | NOT NULL | 创建时间与计划结算时间 |
| status | TEXT | NOT NULL | 任务状态 |
| result_json | TEXT | 可空 | 结算结果，未结算时为空 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 写入时间 |

- 依赖：上游 `user_xiuxian`、`user_cd`；下游 `statistics`（修炼/挖矿列）、`economy_log`。

#### closing_enter_operations
- 用途：进入闭关回执。
- 定义位置：buff.012 `features/buff/migrations.py:148`。
- 字段：公共列；此处 `created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`。
- 依赖：上游 `user_xiuxian`；下游 `closing_settlement_operations`、`statistics.闭关次数`。

#### blessed_spot_operations
- 用途：福地（blessed spot）操作回执。
- 定义位置：buff.014 `features/buff/operation_schema.py:15`（唯一启动创建者）；重复定义 `transaction_service.py:2322`（legacy `BlessedSpotService._ensure_operation_table`，唯一允许在请求路径建表的例外）。
- 字段：公共列（`payload`、`result_json`）加 `action TEXT NOT NULL`（操作类型）。
- 依赖：上游 `user_xiuxian`、`back`。

#### stone_training_operations
- 用途：灵石修炼回执。
- 定义位置：buff.015 `features/buff/operation_schema.py:28`；重复定义 `transaction_service.py:3144`。
- 字段：公共列（`payload`、`result_json`）。
- 依赖：上游 `user_xiuxian`（扣灵石）；下游 `economy_log`。

#### mentor_dissolution_operations
- 用途：解除师徒关系回执。
- 定义位置：buff.016 `features/buff/migrations.py:199`。
- 字段：公共列；`gained_exp INTEGER NOT NULL`（清退获得的修为）；`charge INTEGER NOT NULL`（花费灵石）。
- 依赖：上游 `mentor`；下游 `statistics.师徒清退修为`。

#### partner_protection_operations
- 用途：道侣保护状态变更回执。
- 定义位置：仅 `features/buff/transaction_service.py:141`。
- 字段：公共列（`payload`）；`previous_status / current_status TEXT NOT NULL`（变更前后状态）。
- 依赖：下游 `status.two_exp_protect`。

#### partner_bind_operations / partner_unbind_operations / partner_breakthrough_operations
- 用途：道侣绑定 / 解绑 / 突破回执。
- 定义位置：仅 `transaction_service.py:744 / :877 / :1134`。
- 字段：bind 表加 `bind_time TEXT NOT NULL`；unbind 表加 `partner_id TEXT NOT NULL`；breakthrough 表加 `reward_exp INTEGER NOT NULL`（道侣获得的修为奖励）。
- 依赖：上游 `user_xiuxian`；下游 `partner`。

#### mentor_bind_operations
- 用途：师徒绑定回执。定义位置：仅 `transaction_service.py:1276`。字段：公共列加 `bind_time TEXT NOT NULL`。
- 依赖：下游 `mentor`。

#### mentor_applications（player.db）
- 用途：拜师申请。定义位置：仅 `features/buff/transaction_service.py:1457`（另有 `player_data.mentor_applications` 模板 `:1291`）。
- 字段：`invite_id TEXT PRIMARY KEY`；`mentor_id / apprentice_id TEXT NOT NULL`；`status TEXT NOT NULL`；`created_at / expires_at REAL NOT NULL`；`resolved_at REAL` 可空。语义同 `partner_cultivation_invites`。
- 依赖：上游 `mentor_application_create_operations`；下游 `mentor`。

#### mentor（player.db）
- 用途：师傅视角的师徒关系。定义位置：base.011 `features/base/migrations.py:76` 逐列追加；基表由 `transaction_service.py:1476` 创建。
- 字段：`user_id TEXT PRIMARY KEY`（师傅）；`mentor_id TEXT`（推断：师傅 QQ 号，可能用于历史记录）；`apprentice_ids TEXT`（徒弟列表 JSON）；`bind_time TEXT`；`breakthrough_reward_count INTEGER`（已发突破奖励次数）；`mentor_history TEXT`（师徒历史 JSON）。
- 依赖：下游 `mentor_breakthrough_reward_operations`。

#### mentor_application_create_operations / mentor_application_resolution_operations
- 用途：发起 / 处理拜师申请回执。定义位置：仅 `transaction_service.py:1487 / :1496`。
- 字段：公共列（`payload`）；`result_status TEXT NOT NULL`（处理结果）；`result_invite_id TEXT` 可空（对应申请编号）。
- 依赖：下游 `mentor_applications`。

#### mentor_protection_operations
- 用途：师徒保护状态变更回执。定义位置：仅 `transaction_service.py:1709`。
- 字段：公共列（`payload`）；`previous_status / current_status TEXT NOT NULL`；`rejected_applications TEXT NOT NULL`（被拒绝的申请列表 JSON）。
- 依赖：下游 `status`、`mentor_applications`。

#### mentor_expel_operations / apprentice_leave_operations
- 用途：师傅逐出徒弟 / 徒弟叛离回执。定义位置：仅 `transaction_service.py:1948 / :2094`。字段：公共列（`payload`）。

#### mentor_breakthrough_reward_operations
- 用途：徒弟突破时给师傅的返修回执。
- 定义位置：仅 `transaction_service.py:2023`。
- 字段：公共列（`payload`）；`business_event_id TEXT UNIQUE NOT NULL`（业务事件去重键）；`reward_exp INTEGER NOT NULL`；`reward_count INTEGER NOT NULL`（累计奖励次数）。
- 依赖：上游 `direct_breakthrough_relation_rewards`；下游 `mentor`、`statistics.师父突破返修`。

#### mentor_graduation_operations
- 用途：徒弟出师回执。定义位置：仅 `transaction_service.py:2157`。
- 字段：公共列（`payload`）；`apprentice_stone / mentor_stone INTEGER NOT NULL`（出师后双方灵石）。

#### mentor_transmission_operations
- 用途：师徒传功回执。定义位置：仅 `transaction_service.py:2248`。字段：公共列（`payload`）加 `reward_exp INTEGER NOT NULL`。

### 4. info 领域（头像，player.db）

#### info_feature_migrations（xiuxian.db）
- 定义位置：legacy.info.001 `features/info/migrations.py:5`；字段 `version TEXT PRIMARY KEY`。

#### avatar
- 用途：玩家头像信息。定义位置：info.avatar.001 `features/info/migrations.py:16`。
- 字段：`user_id TEXT PRIMARY KEY`；`main_id TEXT`（主头像编号）；`avatar_id TEXT`（当前头像）；`active_id TEXT`（当前生效头像）；`create_time TEXT`。

#### avatar_operation_receipts
- 用途：头像操作回执，按操作 + 动作幂等。定义位置：info.avatar.001 `features/info/migrations.py:27`。
- 字段：`operation_id + action` 联合主键（均 TEXT NOT NULL）；`request_hash TEXT NOT NULL`（请求哈希，重放比对）；`result_json TEXT NOT NULL`；`created_at TEXT NOT NULL`。
- 依赖：上游 `operation_ledger`（game.db）。

#### avatar_initialization_plans
- 用途：头像初始化计划。定义位置：info.avatar.002 `features/info/migrations.py:36`。
- 字段：`operation_id TEXT PRIMARY KEY`；`user_id TEXT NOT NULL`；`avatar_id TEXT NOT NULL`；`create_time TEXT NOT NULL`；`request_hash TEXT NOT NULL`；`created_at TEXT NOT NULL`。
- 依赖：下游 `avatar`。

### 5. lunhui 领域（轮回，xiuxian.db）

#### lunhui_feature_migrations
- 定义位置：legacy.lunhui.001 `features/lunhui/migrations.py:5`；字段 `version TEXT PRIMARY KEY`。

#### cultivation_reset_operations
- 用途：轮回重置回执。定义位置：仅 `features/lunhui/transaction_service.py:38 / :68`。
- 字段：公共列（`payload`）；`reset_exp INTEGER NOT NULL`（重置后的修为）。
- 依赖：上游 `user_xiuxian`；下游 `player.db` 中玩家状态表（通过 ATTACH）。

#### lunhui_recall_operations
- 用途：轮回追忆（找回技能）回执。定义位置：仅 `transaction_service.py:151 / :178`。
- 字段：`operation_id TEXT PRIMARY KEY`；`payload TEXT` 可空；`skill_id INTEGER` 可空（追忆的技能编号）。此表无 `created_at`。

#### lunhui_settlement_operations
- 用途：轮回结算回执。定义位置：仅 `transaction_service.py:319 / :376`。
- 字段：公共列（`payload`）；`stone INTEGER NOT NULL`（结算后灵石）；`root_level INTEGER NOT NULL`（重置后灵根等级）；`wishing_stones INTEGER NOT NULL DEFAULT 0`（许愿石数量）。

### 6. past_life 领域（前世）

#### past_life_feature_migrations（xiuxian.db）
- 定义位置：legacy.past_life.001 `features/past_life/migrations.py:7`；字段 `version TEXT PRIMARY KEY`。

#### past_life（player.db）
- 用途：前世状态表，每玩家一行。
- 定义位置：past_life.002 `features/past_life/migrations.py:16`（列来自 `schema.py` 的 `PAST_LIFE_FIELDS`）；兼容定义 `transaction_service.py` 的 `player_data.past_life` 模板。
- 字段：`user_id TEXT PRIMARY KEY`；其余列由 `PAST_LIFE_FIELDS` 动态生成，本分片未包含其列清单，具体列「待确认」。

#### past_life_start_operations / past_life_final_operations（xiuxian.db）
- 用途：开始前世 / 前世结算回执。定义位置：past_life.003 `features/past_life/migrations.py:36 / :47`；重复定义 `transaction_service.py:333 / :417 / :613`。
- 字段：`operation_id TEXT PRIMARY KEY`；`user_id TEXT NOT NULL`（final 表在 transaction_service 版本中可空）；`payload TEXT NOT NULL`；`result_json TEXT NOT NULL`；`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。

#### past_life_choice_operations（xiuxian.db）
- 用途：前世抉择回执。定义位置：past_life.003 `migrations.py:41`；重复定义 `transaction_service.py:66`。
- 字段：公共列；`user_id TEXT NOT NULL`；`kind TEXT NOT NULL`（抉择类型）；`response_json TEXT NOT NULL`（抉择响应）。

#### past_life_reset_operations（xiuxian.db）
- 用途：管理员重置前世数据，支持单人或批量，记录逐目标进度。
- 定义位置：past_life.003 `migrations.py:52`；重复定义 `transaction_service.py:875`（此版本无 DEFAULT）。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | PRIMARY KEY | 幂等键 |
| mode | TEXT | NOT NULL DEFAULT 'single' | single / batch |
| user_id | TEXT | NOT NULL DEFAULT '' | 单人模式的目标 |
| clear_history | INTEGER | NOT NULL DEFAULT 0 | 是否清除历史回执 |
| payload | TEXT | NOT NULL DEFAULT '' | 请求快照 |
| status | TEXT | NOT NULL DEFAULT 'completed' | 整体状态 |
| total / processed / applied / conflicted / missing | INTEGER | NOT NULL DEFAULT 0 | 目标总数、已处理、已应用、冲突、缺失计数 |
| last_error | TEXT | NOT NULL DEFAULT '' | 最后错误 |
| created_at / updated_at | TEXT | NOT NULL DEFAULT '' | 时间 |

#### past_life_reset_targets（xiuxian.db）
- 用途：重置操作的目标明细。定义位置：past_life.003 `migrations.py:62`；重复定义 `transaction_service.py:884`。
- 字段：`operation_id + user_id` 联合主键；`ordinal INTEGER NOT NULL`（顺序号）；`expected_json TEXT NOT NULL`（预期状态）；`final_json TEXT NOT NULL`（重置后状态）；`status TEXT NOT NULL DEFAULT 'pending'`；`error_text TEXT NOT NULL DEFAULT ''`；`updated_at TEXT NOT NULL`。

### 7. sect 领域（宗门，除 `boss_limit` 外均在 xiuxian.db）

宗门仓储只持有一个 game 库连接，不使用附库（`features/sect/schema.py`）。所有回执表 `created_at` 为 `TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP` 或 `TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。下表未列出的列均为公共列。

#### sect_feature_migrations
- 定义位置：sect.001 `features/sect/migrations.py:5`；字段 `version TEXT PRIMARY KEY`。

#### sect_rename_operations（sect.002）
- 用途：宗门改名回执。字段：公共列（`payload`）加 `previous_name / new_name TEXT NOT NULL`。

#### sect_member_join_operations（sect.003）
- 用途：入宗回执。字段：`operation_id`；`user_id TEXT NOT NULL`；`sect_id INTEGER NOT NULL`；`member_count INTEGER NOT NULL`（入宗后人数）；`member_limit INTEGER NOT NULL`（人数上限）；`created_at`。
- 依赖：上游 `sects`（人数/上限）、`user_xiuxian`。

#### sect_member_removal_operations（sect.004）
- 用途：成员移除（退宗/踢出）回执。
- 字段：`operation_id`；`operation_type TEXT NOT NULL`（退宗/踢出等）；`actor_id / target_id TEXT NOT NULL`（操作者/被移除者）；`sect_id INTEGER` 可空；`sect_name TEXT NOT NULL`；`actor_name / target_name TEXT NOT NULL`；`actor_position INTEGER`、`target_position INTEGER` 可空（移除时职位）；`created_at`。

#### sect_position_change_operations（sect.005）
- 用途：职位变更回执。字段：`operation_id`；`actor_id / target_id TEXT NOT NULL`；`sect_id INTEGER NOT NULL`；`actor_name / target_name TEXT NOT NULL`；`old_position / new_position INTEGER NOT NULL`；`created_at`。

#### sect_donation_operations（sect.006）
- 用途：宗门捐献回执。字段：`operation_id`；`user_id / sect_id`；`stone INTEGER NOT NULL`（捐献灵石）；`materials INTEGER NOT NULL`（捐献材料）；`created_at`。
- 依赖：上游 `user_xiuxian`（扣灵石）、`sects`（宗门材料/资金）；下游 `economy_log`。

#### sect_shop_weekly_purchases（sect.007）
- 用途：宗门商店每周限购计数，非回执表。
- 字段：`user_id + week_key + item_id` 联合主键；`quantity INTEGER NOT NULL`（本周已购数量）。

#### sect_shop_purchase_operations（sect.007）
- 用途：宗门商店购买回执。字段：公共列（`payload`）加 `quantity INTEGER NOT NULL`；`cost INTEGER NOT NULL`（花费贡献，推断）；`contribution INTEGER NOT NULL`（购买后贡献）；`materials INTEGER NOT NULL`（购买后宗门材料）；`purchased INTEGER NOT NULL`（本周累计购买数）；`created_at`。

#### sect_mainbuff_learn_operations / sect_secbuff_learn_operations（sect.008 / sect.009）
- 用途：学习宗门主/副 Buff 回执。字段：`operation_id`；`user_id / sect_id`；`buff_id INTEGER NOT NULL`；`materials_cost INTEGER NOT NULL`；`materials_left INTEGER NOT NULL`；`created_at`。

#### sect_elixir_claim_operations（sect.010）
- 用途：领取宗门丹药回执。字段：公共列（`payload`）加 `rewards TEXT NOT NULL`（奖励 JSON）。

#### sect_weekly_goal（sect.011）
- 用途：宗门周目标进度。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| sect_id / week_key / goal_key | INTEGER / TEXT / TEXT | 联合主键 | 宗门、周标识、目标键 |
| progress | INTEGER | NOT NULL DEFAULT 0 | 当前进度 |
| target | INTEGER | NOT NULL | 目标值 |
| participants | TEXT | NOT NULL DEFAULT '{}' | 参与者贡献 JSON |
| claimed_users | TEXT | NOT NULL DEFAULT '[]' | 已领取奖励的玩家 JSON 数组 |
| updated_at | TEXT | NOT NULL DEFAULT '' | 更新时间 |

#### sect_weekly_reward_operations（sect.011）
- 用途：周目标奖励领取回执。字段：公共列（`payload`、`result_json`）。

#### boss_limit（player.db，sect.012）
- 用途：周目标奖励的个人积分/领取额度。
- 字段：`user_id TEXT PRIMARY KEY`；`integral INTEGER DEFAULT 0`（积分，具体含义待确认）。

#### sect_disband_operations（sect.013）
- 用途：手动解散宗门回执。字段：`operation_id`；`actor_id TEXT NOT NULL`；`sect_id INTEGER NOT NULL`；`sect_name TEXT NOT NULL DEFAULT ''`；`member_count INTEGER NOT NULL DEFAULT 0`；`created_at`。

#### sect_fairyland_operations（sect.014）
- 用途：宗门仙府升级回执。字段：`operation_id`；`actor_id / sect_id`；`from_level / to_level INTEGER NOT NULL`；`stone_cost INTEGER NOT NULL`；`materials_cost INTEGER NOT NULL`；`created_at`。

#### sect_scheduled_material_grants（sect.015）
- 用途：按计划给宗门发放材料，`grant_key` 保证每次发放幂等。
- 字段：`grant_key + sect_id` 联合主键；`materials INTEGER NOT NULL`；`combat_power INTEGER NOT NULL`（发放时战力，推断）；`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。

#### sect_task_state（sect.016）
- 用途：成员每期宗门任务状态。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id + period | TEXT | 联合主键 | 每人每期一条 |
| sect_id | INTEGER | NOT NULL | 宗门 |
| task_key | TEXT | NOT NULL | 任务键 |
| task_data | TEXT | NOT NULL | 任务参数 JSON |
| period | TEXT | NOT NULL | 周期标识 |
| status | TEXT | NOT NULL DEFAULT 'accepted' | accepted / completed 等 |
| progress / target | INTEGER | NOT NULL DEFAULT 0 / NOT NULL DEFAULT 1 | 进度与目标 |
| accepted_at / updated_at | TEXT | NOT NULL | 接取与更新时间 |
| completed_at | TEXT | 可空 | 完成时间 |

#### sect_task_claim_operations（sect.017）
- 用途：领取宗门任务回执。字段：`operation_id`；`user_id / sect_id`；`period / task_key / task_data TEXT NOT NULL`；`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。

#### sect_task_settlement_operations（sect.018，列由 sect.020 追加）
- 用途：宗门任务结算回执。字段：`operation_id`；`user_id / sect_id`；`period TEXT NOT NULL`；`cost_type TEXT NOT NULL`（消耗类型）；`cost INTEGER NOT NULL`；`exp_reward / sect_reward / materials_reward INTEGER NOT NULL`（修为、宗门、材料奖励）；`created_at`；`weekly_event_status TEXT`（sect.020 追加，周事件状态）。

#### sect.019 建立的回执表（features/sect/migrations.py:157-196，由 `apply_sect_operations` 统一建立）
- sect_buff_search_operations：公共列加 `actor_id / sect_id`；`buff_type TEXT NOT NULL`；`previous_value / new_value TEXT NOT NULL`；`stone_cost / materials_cost INTEGER NOT NULL`。
- sect_close_mountain_operations：`operation_id`；`actor_id / sect_id INTEGER NOT NULL`；`created_at`。
- sect_creation_operations：`operation_id`；`user_id / sect_id`；`sect_name TEXT NOT NULL`；`stone_cost INTEGER NOT NULL`；`created_at`。
- sect_daily_reset_operations：主键为 `business_date TEXT PRIMARY KEY`（每日一条）；`payload TEXT NOT NULL`；`user_count INTEGER NOT NULL`（处理玩家数）；`outcomes TEXT NOT NULL`（结果 JSON）；`created_at`。
- sect_inactive_disband_operations：`operation_id`；`payload TEXT NOT NULL`；`sect_id / sect_name`；`reason TEXT NOT NULL`；`member_count INTEGER NOT NULL`；`created_at`。
- sect_elixir_room_operations：`operation_id`；`actor_id / sect_id`；`from_level / to_level INTEGER NOT NULL`；`stone_cost INTEGER NOT NULL`；`scale_cost INTEGER NOT NULL`（推断：消耗的宗门规模值）；`created_at`。
- sect_open_join_operations / sect_close_join_operations：`operation_id`；`actor_id / sect_id`；`created_at`。
- sect_name_refresh_operations：`operation_id`；`user_id TEXT NOT NULL`；`stone_cost INTEGER NOT NULL`；`created_at`。
- sect_owner_inherit_operations：`operation_id`；`actor_id / sect_id`；`created_at`。
- sect_operations：`operation_id`；`operation_type TEXT NOT NULL`；`actor_id / target_id TEXT NOT NULL`；`sect_id INTEGER NOT NULL`；`created_at`（宗主转让等通用操作）。
- sect_practice_operations：`operation_id`；`user_id / sect_id`；`practice_type TEXT NOT NULL`；`from_level / to_level INTEGER NOT NULL`；`stone_cost / materials_cost INTEGER NOT NULL`；`created_at`。
- 依赖：上游均为 `sects`、`user_xiuxian`，以及 `operation_ledger`。

### 8. sect_fairyland 领域

#### sect_fairyland_feature_migrations（xiuxian.db）
- 定义位置：sect_fairyland.001；字段 `version TEXT PRIMARY KEY`。

#### sect_fairyland_claim_operations（player.db，sect_fairyland.002）
- 用途：仙府收益领取回执。定义位置：`features/sect_fairyland/migrations.py:13`。
- 字段：`operation_id TEXT PRIMARY KEY`；`user_id / sect_id TEXT NOT NULL`（此处 `sect_id` 为 TEXT）；`claim_day TEXT NOT NULL`（领取日）；`level INTEGER NOT NULL`（仙府等级）；`minutes INTEGER NOT NULL`（累计分钟）；`detail_json TEXT NOT NULL`；`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。

#### sect_fairyland_claim_days（player.db，sect_fairyland.002）
- 用途：每玩家每宗门的最近领取日。字段：`user_id + sect_id` 联合主键；`claim_day TEXT NOT NULL`；`updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`。

### 9. lottery 领域（抽奖，xiuxian.db）

定义位置：`features/sign_in/lottery_repository.py:21-25`，由 lottery.001（pool_state、legacy_migrations）与 lottery.002（其余）建立。

#### lottery_pool_state
- 用途：奖池金额。字段：`state_id INTEGER PRIMARY KEY`（单行，推断为 1）；`pool_amount INTEGER NOT NULL DEFAULT 0`；`updated_at TEXT NOT NULL`。

#### lottery_legacy_migrations
- 用途：旧 JSON 数据导入记录。字段：`migration_key TEXT PRIMARY KEY`；`source_path TEXT NOT NULL`（来源文件）；`payload TEXT NOT NULL`；`migrated_at TEXT NOT NULL`。

#### lottery_settlement_operations
- 用途：抽奖结算回执。字段：`operation_id TEXT PRIMARY KEY`；`user_id / user_name TEXT NOT NULL`；`business_date TEXT NOT NULL`；`deposit_amount INTEGER NOT NULL`（投入）；`lottery_number INTEGER NOT NULL`（抽奖号码）；`prize_tier TEXT NOT NULL`（奖项等级）；`prize_amount INTEGER NOT NULL`；`pool_before / pool_after INTEGER NOT NULL`；`participant_count INTEGER NOT NULL`；`wallet_stone INTEGER NOT NULL`（结算后钱包）；`created_at TEXT NOT NULL`。

#### lottery_participants
- 用途：每日参与者。字段：`business_date + user_id` 联合主键；`operation_id TEXT NOT NULL UNIQUE`；`participated_at TEXT NOT NULL`。

#### lottery_winner_history
- 用途：中奖历史。字段：`id INTEGER PRIMARY KEY AUTOINCREMENT`；`operation_id TEXT NOT NULL UNIQUE`；`user_id / user_name TEXT NOT NULL`；`prize_tier TEXT NOT NULL`；`lottery_number INTEGER NOT NULL`；`prize_amount INTEGER NOT NULL`；`won_at TEXT NOT NULL`。

### 10. sign_in 领域（签到，xiuxian.db）

#### sign_in_operations（sign_in.001）
- 用途：签到回执。定义位置：`features/sign_in/repository.py:16`。
- 字段：`operation_id TEXT PRIMARY KEY`；`user_id TEXT NOT NULL`；`stone INTEGER NOT NULL`（签到所得灵石）；`created_at TEXT DEFAULT CURRENT_TIMESTAMP`。

#### sign_in_statistics_events / sign_in_statistics_projection（sign_in.002）
- 定义位置：`features/sign_in/statistics.py:17 / :21`。
- events：`operation_id TEXT PRIMARY KEY`；`user_id TEXT NOT NULL`；`event_key TEXT NOT NULL`（统计键）；`created_at TEXT NOT NULL`。
- projection：`user_id + event_key` 联合主键；`value INTEGER NOT NULL DEFAULT 0`（累计值）。

#### sign_in_task_events / sign_in_task_projection（sign_in.003）
- 定义位置：`features/sign_in/tasks.py:18 / :19`。
- events：`operation_id TEXT PRIMARY KEY`；`user_id TEXT NOT NULL`；`occurred_at TEXT NOT NULL`。
- projection：`user_id TEXT PRIMARY KEY`；`daily_period / weekly_period TEXT NOT NULL`（当前日/周期标识）；`daily_progress / weekly_progress INTEGER NOT NULL`。

#### sign_in_daily（sign_in.004，列由 sign_in.005 追加）
- 用途：每日签到回执，兼做补签来源记录。
- 定义位置：`features/sign_in/migrations.py:26 / :48`。
- 字段：`user_id + business_date` 联合主键；`stone INTEGER NOT NULL`；`operation_id TEXT NOT NULL`；`created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`；`source TEXT NOT NULL DEFAULT 'claim'`（sign_in.005 追加，claim / makeup 等）。

### 11. status 领域

#### status_feature_migrations（xiuxian.db）
- 定义位置：legacy.status.001 `features/status/migrations.py:5`；字段 `version TEXT PRIMARY KEY`。

### 12. tasks 领域（修仙任务）

#### tasks_feature_migrations（xiuxian.db）
- 定义位置：legacy.tasks.001 `features/tasks/migrations.py:5`；字段 `version TEXT PRIMARY KEY`。

#### xiuxian_tasks（player.db，tasks.001）
- 用途：玩家每日/每周任务进度；兼容定义 `features/buff/transaction_service.py:2853`（`player_data.xiuxian_tasks`）。
- 字段：`user_id TEXT PRIMARY KEY`；`daily_period / daily_progress / daily_claimed TEXT`；`weekly_period / weekly_progress / weekly_claimed TEXT`（均为 tasks.001 追加，JSON 文本）。

#### task_progress_event_operations（player.db，tasks.001）
- 用途：任务进度事件回执。字段：公共列（`payload`、`result_json`）。

#### task_reward_claim_operations（xiuxian.db，tasks.002；列由 tasks.003 追加）
- 用途：任务奖励领取回执（game 侧）。
- 字段：公共列；tasks.003 追加 `request_json TEXT NOT NULL DEFAULT '{}'`、`prepared_json TEXT NOT NULL DEFAULT '{}'`、`result_status TEXT NOT NULL DEFAULT 'applied'`、`status TEXT NOT NULL DEFAULT 'applied'`、`updated_at TEXT NOT NULL DEFAULT ''`。
- 依赖：上游 `xiuxian_tasks`（player.db，经 ATTACH）、`operation_ledger`；下游 `economy_log`。

#### task_reward_claim_reservations（xiuxian.db，tasks.002）
- 用途：领取预留，防止同一周期同一任务重复领取。
- 字段：`user_id + cycle + period + task_key` 联合主键；`operation_id TEXT NOT NULL`，并与 `cycle, task_key` 组成 UNIQUE；`created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`。

#### task_reward_claim_player_operations（player.db，tasks.004）
- 用途：领取在 player 侧的回执。
- 字段：`operation_id TEXT PRIMARY KEY`；`user_id / payload TEXT NOT NULL`；`prepared_json TEXT NOT NULL`；`status / result_status / result_json TEXT NOT NULL`；`created_at / updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`。

#### economy_log（xiuxian.db，权威：economy_ledger.002 `infrastructure/database/economy.py:34`）
- 用途：全仓经济审计流水。
- 定义位置：权威 `economy.py:34`；重复定义 `features/tasks/migrations.py:34`、`features/sign_in/migrations.py:74`、`features/sign_in/lottery_repository.py:26`（旧版，无宗门列）。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | INTEGER | PRIMARY KEY AUTOINCREMENT | 流水号 |
| user_id | TEXT | 可空 | 玩家；系统级流水可为空 |
| sect_id | INTEGER | 可空 | 宗门（宗门相关流水） |
| source | TEXT | NOT NULL | 来源模块（如 sect、sign_in） |
| action | TEXT | NOT NULL | 动作名 |
| stone_delta | INTEGER | NOT NULL DEFAULT 0 | 灵石增减 |
| exp_delta | INTEGER | NOT NULL DEFAULT 0 | 修为增减 |
| sect_contribution_delta | INTEGER | NOT NULL DEFAULT 0 | 宗门贡献增减 |
| sect_scale_delta | INTEGER | NOT NULL DEFAULT 0 | 宗门规模增减 |
| sect_materials_delta | INTEGER | NOT NULL DEFAULT 0 | 宗门材料增减 |
| item_delta | TEXT | NOT NULL DEFAULT '[]' | 物品增减 JSON |
| detail | TEXT | NOT NULL DEFAULT '{}' | 明细 JSON |
| trace_id | TEXT | 可空 | 链路追踪号 |
| event_id | TEXT | 可空（权威定义追加） | 对应领域事件 |
| created_at | TEXT | NOT NULL | 时间 |

- 索引：economy_ledger.001 建立（名称与列见 infrastructure/database/ledger.py，推断为按 user_id / created_at 的查询索引，具体名称待确认）。
- 依赖：上游为所有涉及灵石/物品变动的回执表；下游为经济审计查询。

#### economy_operations（xiuxian.db，economy_ledger.003 `infrastructure/database/economy_operations.py:23`）
- 用途：转账幂等回执。
- 字段：`operation_id TEXT PRIMARY KEY`；`operation_type TEXT NOT NULL`；`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。

### 13. title 领域（称号，player.db）

#### title_feature_migrations（title.001）
- 字段：`version TEXT PRIMARY KEY`。

#### title（title.001，列由 title.002 追加）
- 用途：玩家称号解锁与装备状态。重复定义 `features/title/repository.py:169`。
- 字段：`user_id TEXT PRIMARY KEY`；`unlocked TEXT`（已解锁称号 JSON）；`equipped TEXT`（当前装备称号）。

#### title_transaction_operations（title.001 / title.002）
- 用途：称号变更回执。重复定义 `repository.py:176`。
- 字段：公共列（`payload`）；`result_status TEXT NOT NULL`；`title_id TEXT NOT NULL`；`created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP`。

### 14. training 领域（天梯修炼）

#### training_feature_migrations（xiuxian.db，legacy.training.001）
- 字段：`version TEXT PRIMARY KEY`。

#### training（player.db 由 legacy.training.001 建立；xiuxian.db 由 tianti_training.008 `apply_training_state` 建立；training.002 在 player 库再次调用）
- 用途：天梯修炼进度、点数与每周购买记录。
- 定义位置：`features/training/migrations.py:11`（INTEGER 列）；`transaction_service.py:150`（TEXT 列的旧版本，兼容）。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| user_id | TEXT | PRIMARY KEY | 玩家 |
| progress | INTEGER | DEFAULT 0 | 当前修炼进度 |
| last_time | TEXT | DEFAULT NULL | 上次修炼时间 |
| points | INTEGER | DEFAULT 0 | 修炼点数 |
| completed | INTEGER | DEFAULT 0 | 已完成次数 |
| max_progress | INTEGER | DEFAULT 0 | 最大进度 |
| last_event | TEXT | DEFAULT '' | 最近事件 |
| weekly_purchases | TEXT | DEFAULT NULL | 每周购买记录 JSON |

#### training_state_operations（player.db 与 xiuxian.db，同上）
- 用途：修炼状态变更回执。字段：`operation_id`；`user_id TEXT NOT NULL`；`kind TEXT NOT NULL`（变更类型）；`period_key TEXT NOT NULL`（周期键）；`snapshot TEXT NOT NULL`（状态快照 JSON）；`created_at`。
- 依赖：下游 `training`。

#### training_event_operations（xiuxian.db，training.001）
- 用途：修炼事件回执。定义位置：`features/training/migrations.py:36`；兼容定义 `transaction_service.py:297`（无 `result_json`）。
- 字段：公共列；`result_json TEXT NOT NULL DEFAULT ''`。

#### training_purchase_operations（xiuxian.db，training.003）
- 用途：购买修炼次数回执。字段：公共列（`payload`）加 `quantity INTEGER NOT NULL`；`cost INTEGER NOT NULL`；`points INTEGER NOT NULL`；`purchased INTEGER NOT NULL`（本期已购）；`inventory INTEGER NOT NULL`；`created_at`。

#### admin_training_reset_operations / admin_training_reset_targets（xiuxian.db，training.004）
- 用途：管理员按日期重置修炼数据，记录进度。
- operations 字段：`operation_id`；`payload TEXT NOT NULL`；`reset_date TEXT NOT NULL`；`total INTEGER NOT NULL`；`completed / changed / skipped INTEGER NOT NULL DEFAULT 0`；`status TEXT NOT NULL DEFAULT 'running'`；`created_at / updated_at TEXT NOT NULL`。
- targets 字段：`operation_id + user_id` 联合主键；`status TEXT NOT NULL DEFAULT 'pending'`；`previous_state TEXT` 可空；`updated_at TEXT NOT NULL`。

#### training_event_resolutions（xiuxian.db，training.005）
- 用途：修炼事件裁决记录。字段：`operation_id TEXT PRIMARY KEY`；`user_id TEXT NOT NULL`；`plan_json TEXT NOT NULL`；`created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`。

#### training_completion_operations（仅 `transaction_service.py:380`，xiuxian.db）
- 用途：修炼完成回执。字段：公共列（`payload`）。无启动迁移创建，是否仍在使用待确认。

#### statistics（player.db，training.002）
- training.002 向 `statistics` 追加 `历练次数 INTEGER DEFAULT 0`。

### 15. work 领域（打工，xiuxian.db）

#### work_feature_migrations（work.001）
- 字段：`version TEXT PRIMARY KEY`。

#### work_daily_refresh_reset_operations / work_daily_refresh_reset_targets（work.002）
- 用途：每日重置玩家打工刷新次数，记录进度。
- operations 字段：`business_date TEXT PRIMARY KEY`（每日一条）；`reset_count INTEGER NOT NULL`；`total INTEGER NOT NULL`；`completed / changed INTEGER NOT NULL DEFAULT 0`；`status TEXT NOT NULL DEFAULT 'running'`；`created_at / updated_at TEXT NOT NULL`。
- targets 字段：`business_date + user_id` 联合主键；`status TEXT NOT NULL DEFAULT 'pending'`；`previous_count / final_count INTEGER` 可空；`updated_at TEXT NOT NULL`。

#### work_item_use_operations（work.003）
- 用途：打工道具使用回执。字段：公共列（`payload`）加 `action TEXT NOT NULL`；`item_remaining INTEGER NOT NULL`；`result_snapshot TEXT NOT NULL`。

#### work_offer_snapshots / work_active_snapshots（work.004）
- 用途：每玩家的打工邀约快照 / 进行中任务快照。重复定义 `transaction_service.py:117`（active）。
- 字段：`user_id TEXT PRIMARY KEY`；`snapshot TEXT NOT NULL`；`updated_at TEXT NOT NULL`。

#### work_refresh_operations（work.005）
- 用途：刷新邀约回执。字段：公共列（`payload`）加 `remaining_count INTEGER NOT NULL`；`offer_snapshot TEXT NOT NULL`。

#### work_abort_cleanup_operations（work.006）
- 用途：放弃打工清理回执。字段：公共列（`payload`）加 `reason TEXT NOT NULL`；`penalty INTEGER NOT NULL`（罚金）；`stone_remaining INTEGER NOT NULL`。

#### work_claim_operations（work.007）
- 用途：接取打工任务回执。重复定义 `transaction_service.py:43 / :111`。
- 字段：公共列（`payload`）加 `task_name TEXT NOT NULL`；`started_at TEXT NOT NULL`；`remaining_count INTEGER NOT NULL`。

#### work_settlement_operations（work.008）
- 用途：打工结算回执。字段：公共列；`exp INTEGER NOT NULL`（获得修为）；`item_awarded INTEGER NOT NULL`（是否获得物品）；`result_json TEXT` 可空。

### 16. 公共平台表（platform.001，5 个库各一份）

定义位置：`infrastructure/database/ledger.py:104 / :118 / :318`（迁移清单中为 `platform.001`，对 game_db、player_db、trade_db、xiuxian_impart.db、message.db 均执行）。

#### operation_ledger
- 用途：操作幂等台账，所有领域回执表的幂等/审计均以此为准。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| operation_id | TEXT | 联合主键 | 操作幂等键 |
| action | TEXT | 联合主键 | 动作名；同一操作的不同动作各一行 |
| request_hash | TEXT | NOT NULL | 请求哈希，重放时比对 |
| status | TEXT | NOT NULL | started / applied / rejected / failed / needs_reconcile |
| result_json | TEXT | 可空 | 已完成时的结果快照 |
| created_at / updated_at | TEXT | NOT NULL | 时间 |

- 依赖：上游为所有应用服务；下游 `operation_audit`、`domain_outbox`，以及各领域 `*_operations`。

#### operation_audit
- 用途：操作审计流水，记录每次操作前后的状态与消耗/授予。
- 字段：`audit_id INTEGER PRIMARY KEY AUTOINCREMENT`；`operation_id / action / status TEXT NOT NULL`；`before_json / after_json / consumed_json / granted_json TEXT NOT NULL DEFAULT '{}'`；`category TEXT NOT NULL DEFAULT ''`；`occurred_at / created_at TEXT NOT NULL`。

#### domain_outbox
- 用途：领域事件发件箱，事务内写入，由后台投递。
- 字段：`event_id TEXT PRIMARY KEY`；`aggregate_type / aggregate_id / event_type TEXT NOT NULL`；`payload_json TEXT NOT NULL`；`status TEXT NOT NULL DEFAULT 'pending'`；`attempts INTEGER NOT NULL DEFAULT 0`；`next_attempt_at TEXT` 可空；`created_at / updated_at TEXT NOT NULL`。

#### schema_migrations
- 用途：每个库记录已应用的迁移版本。定义位置：platform.001 `infrastructure/database/migrations.py:39`（另见 `game_migrations.py:25` 的 `MIGRATION_TABLE` 模板）。
- 字段：`version TEXT PRIMARY KEY`（如 `base.001`、`arena.011`、`legacy.dufang.003`）；`name TEXT NOT NULL`；`checksum TEXT NOT NULL`；`applied_at TEXT NOT NULL`；`duration_ms INTEGER NOT NULL`。

#### xiuxian_schema_migrations（仅 xiuxian.db）
- 用途：`game_migrations.py` 中索引/去重/排行触发器的版本记录，版本号为日期风格，由 `game_migrations.py:25` 模板建表。字段结构同 `schema_migrations`（推断）。

### 17. 核心玩家/宗门表（xiuxian.db，game_storage.py）

以下表由 `XiuxianDateManage` 在 game 库建立，列清单来自 `XiuConfig().sql_table` 与 `sql_*` 列表，缺列时由 `_compat_column_definition` 自动补齐。`hints` 中出现多个库是因为该类被 trade/impart 复用，但这些表本身只在 game 库。

#### user_xiuxian
- 用途：修仙玩家主表。定义位置：`game_storage.py:213`；`user_stamina` 列由 `game_migrations.py` 追加。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | INTEGER | PRIMARY KEY | 自增编号 |
| user_id | TEXT | NOT NULL | 玩家 QQ 号；`idx_user_xiuxian_user_id_unique` 唯一索引（game_migrations.py:334） |
| user_name | TEXT | 可空 | 名字（道号改名后更新） |
| stone | INTEGER | DEFAULT 0 | 灵石 |
| root / root_type | TEXT | 可空 | 灵根、灵根类型 |
| root_level | INTEGER | DEFAULT 0 | 灵根等级 |
| level | TEXT | 可空 | 境界 |
| power | INTEGER | DEFAULT 0 | 战力 |
| create_time | INTEGER | 可空 | 创建时间 |
| is_sign / is_beg / is_novice / is_ban | INTEGER | DEFAULT 0 | 是否签到过 / 乞讨过 / 新手 / 封禁 |
| exp | INTEGER | DEFAULT 0 | 修为 |
| work_num | INTEGER | DEFAULT 5 | 剩余打工次数 |
| level_up_cd / level_up_rate | INTEGER | 可空 / DEFAULT 0 | 突破冷却、突破成功率（推断） |
| sect_id / sect_position | INTEGER | 可空 | 宗门与职位 |
| mixelixir_num / puppet_status | INTEGER | DEFAULT 0 | 合成丹数量、傀儡状态 |
| hp / mp / atk | 由兼容层补齐 | — | 战斗属性 |
| atkpractice / hppractice / mppractice | 由兼容层补齐 | — | 攻击/气血/法力修炼加成（推断） |
| sect_task / sect_contribution / sect_elixir_get | 由兼容层补齐 | — | 宗门任务、贡献、已领丹药标记（推断） |
| blessed_spot_flag / blessed_spot_name | 由兼容层补齐 | — | 福地标记与名称 |
| user_stamina | INTEGER | 由 game_migrations.py 追加 | 体力 |

- 索引：`idx_user_xiuxian_user_id`、`idx_user_xiuxian_user_name`、`idx_user_xiuxian_user_stamina`（game_storage.py:358-360）；`idx_user_xiuxian_realm_rank_v1`、`idx_user_xiuxian_root_rank_v1`、`idx_user_xiuxian_user_id_numeric_v1`（game_migrations.py:153/173/202，排行用）；`idx_user_xiuxian_user_id_unique`。
- 依赖：下游几乎所有领域表均通过 `user_id` 关联；`sect_id` 关联 `sects`。

#### user_cd
- 用途：玩家冷却/定时任务时间。定义位置：`game_storage.py:241`。
- 字段：`user_id TEXT NOT NULL PRIMARY KEY`；`type INTEGER DEFAULT 0`（进行中类型，如闭关/修炼）；`create_time TEXT`；`scheduled_time TEXT`（计划结束时间）；`last_check_info_time TEXT`。

#### sects
- 用途：宗门主表。定义位置：`game_storage.py:252`。
- 字段：`sect_id INTEGER PRIMARY KEY`；`sect_name TEXT NOT NULL`；`sect_owner INTEGER`（宗主）；`sect_scale INTEGER NOT NULL`（规模）；`sect_used_stone INTEGER`（已用灵石，推断）；`join_open INTEGER DEFAULT 1`（是否开放加入）；`closed INTEGER DEFAULT 0`（是否闭山）；`sect_fairyland INTEGER`（仙府等级）；`combat_power INTEGER DEFAULT 0`；兼容层补齐 `sect_materials`（宗门材料）、`mainbuff / secbuff`（宗门主/副 Buff）、`elixir_room_level`（丹房等级）。
- 依赖：下游 `user_xiuxian.sect_id`、所有 `sect_*` 回执表。

#### back
- 用途：背包。定义位置：`game_storage.py:267`。
- 字段：`user_id / goods_id TEXT/INTEGER NOT NULL`；`goods_name / goods_type TEXT`；`goods_num INTEGER`；`create_time / update_time TEXT`；`remake TEXT`（备注/重铸信息，推断）；`day_num / all_num INTEGER DEFAULT 0`（每日/累计使用次数，推断）；`action_time TEXT`；`state INTEGER DEFAULT 0`；兼容层补齐 `bind_num`（绑定数量，推断）。
- 索引：`idx_back_user_goods_unique` UNIQUE(`user_id, goods_id`)（game_storage.py:485）。
- 依赖：物品定义来自 `data/` 下 JSON；下游所有发放/消耗道具的回执表。

#### buffinfo
- 用途：玩家 Buff 信息。定义位置：`game_storage.py:285`。
- 字段：`id INTEGER PRIMARY KEY`；`user_id TEXT DEFAULT 0`；`main_buff / sec_buff INTEGER DEFAULT 0`（主/副 Buff）；`effect1_buff / effect2_buff / faqi_buff / sub_buff INTEGER DEFAULT 0`（各类效果 Buff）；`fabao_weapon INTEGER DEFAULT 0`（法宝武器）。

#### user_tribulation
- 用途：天劫进度。定义位置：`game_storage.py:490`。
- 字段：`user_id TEXT PRIMARY KEY`；`current_rate INTEGER DEFAULT 30`（当前成功率）；`heart_devil_count INTEGER DEFAULT 0`（心魔次数）；`last_time TEXT`；`next_level TEXT`（下一境界）。

#### xiuxian_numeric_rank_generation
- 用途：数值排行代数，排行重建时递增以使旧缓存失效。定义位置：`game_migrations.py:216`。
- 字段：`singleton INTEGER PRIMARY KEY CHECK(singleton=1)`；`generation INTEGER NOT NULL DEFAULT 0`。

### 18. trade.db 表（game_storage.py 中 TradeDataManager，迁移 trade.001 / trade.003 / trade.010 / auction.004）

#### xianshi_item（trade.010）
- 用途：闲市挂单。字段：`id TEXT PRIMARY KEY`；`user_id TEXT`；`goods_id INTEGER`；`name / type TEXT`；`price INTEGER`；`quantity INTEGER`。

#### guishi_item（trade.003）
- 用途：柜市挂单。字段：`id TEXT PRIMARY KEY`；`user_id TEXT`；`item_id INTEGER`；`item_name / item_type TEXT`；`price INTEGER`；`quantity INTEGER`；`filled_quantity INTEGER DEFAULT 0`（已成交数量）。

#### guishi_info（trade.003）
- 用途：玩家在柜市的存款与寄存物品。字段：`user_id TEXT PRIMARY KEY`；`stored_stone INTEGER DEFAULT 0`；`items TEXT DEFAULT '{}'`。

#### auction_player_upload（trade.001 / auction.004）
- 用途：玩家拍卖上架。字段：`user_id + item_id` 联合主键；`item_name TEXT NOT NULL`；`start_price INTEGER NOT NULL`；`user_name TEXT NOT NULL`。

#### auction_current（trade.001）
- 用途：当前拍卖场次。字段：`id TEXT PRIMARY KEY`；`item_id INTEGER NOT NULL`；`name TEXT NOT NULL`；`start_price / current_price INTEGER NOT NULL`；`seller_id / seller_name TEXT NOT NULL`；`bids / bid_times TEXT DEFAULT '{}'`（出价记录 JSON）；`is_system INTEGER DEFAULT 0`（系统拍卖）；`last_bid_time REAL`。
- 索引：`auction_one_active_session` UNIQUE（auction/migrations.py:26）。

#### auction_history（trade.001）
- 用途：拍卖历史。字段：`id INTEGER PRIMARY KEY AUTOINCREMENT`；`auction_id TEXT NOT NULL`；`item_id INTEGER NOT NULL`；`item_name TEXT NOT NULL`；`start_price INTEGER NOT NULL`；`final_price INTEGER`；`seller_id / seller_name TEXT NOT NULL`；`winner_id / winner_name TEXT`；`status TEXT NOT NULL`；`fee INTEGER`（手续费）；`seller_earnings INTEGER`；`start_time / end_time REAL NOT NULL`。

### 19. xiuxian_impart.db 表

#### xiuxian_impart
- 用途：传音（impart）模块的玩家水晶、加成与经验数据。
- 定义位置：权威为 impart.009 `apply_impart_base_schema`（对应 `game_storage.py:3910` 的新结构）；`game_storage.py:3890` 的 `NO/USERID/level/root` 为旧版结构，仅兼容旧库；列由 impart.010 等追加 `stone_num_exact`（TEXT，水晶余额精确值）及 `config_impart.sql_table_impart_buff` 中的列。
- 字段：

| 字段 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | INTEGER | PRIMARY KEY | 编号 |
| user_id | TEXT | DEFAULT 0 | 玩家 |
| impart_hp_per / impart_atk_per / impart_mp_per | INTEGER | DEFAULT 0 | 气血/攻击/法力加成百分比 |
| impart_exp_up | INTEGER | DEFAULT 0 | 经验加成 |
| boss_atk | INTEGER | DEFAULT 0 | 对 Boss 攻击加成 |
| impart_know_per / impart_burst_per | INTEGER | DEFAULT 0 | 悟性/爆发加成（推断） |
| impart_mix_per / impart_reap_per | INTEGER | DEFAULT 0 | 炼丹/收获加成（推断） |
| impart_two_exp | INTEGER | DEFAULT 0 | 双修经验加成 |
| stone_num | INTEGER | DEFAULT 0 | 水晶数量（数值列） |
| impart_lv / impart_num | INTEGER | DEFAULT 0 | 传音等级/次数（推断） |
| exp_day | INTEGER | DEFAULT 0 | 每日经验（推断） |
| wish | INTEGER | DEFAULT 0 | 许愿次数（推断） |
| stone_num_exact | TEXT | impart.010 追加 | 水晶余额的精确文本影子列 |

### 20. message.db 表（message.001，message_store.py）

#### messages
- 用途：消息缓存，供回复/上下文查询。
- 字段：`id INTEGER PRIMARY KEY AUTOINCREMENT`；`adapter / bot_id TEXT`；`direction / scene TEXT NOT NULL`（方向、群/私聊场景）；`message_id / reference_id / source_message_id TEXT`；`group_id / group_name / user_id / username / nickname / avatar / content TEXT`；`reply_used_count NUMERIC DEFAULT 0`；`created_at TEXT NOT NULL`。
- 索引：`idx_messages_group_id`、`idx_messages_user_id`、`idx_messages_created_at`、`idx_messages_group_latest(scene, adapter, group_id, id)`、`idx_messages_private_latest(scene, adapter, user_id, id)`、`idx_messages_group_time`、`idx_messages_private_time`。

#### user_nicknames
- 用途：用户昵称缓存。字段：`user_id TEXT PRIMARY KEY`；`username TEXT NOT NULL`；`adapter / bot_id TEXT`；`source_scene / source_group_id TEXT`；`first_seen_at / last_seen_at TEXT NOT NULL`。
- 索引：`idx_user_nicknames_username`、`idx_user_nicknames_source_group_id`。

### 21. season_rank（xiuxian.db，season_rank.001 message_store.py）

- 用途：赛季排行快照。注意：定义文件在 message_store.py，但 `season_rank.001` 不在 message 白名单内，故落在 game 库。
- 字段：`rank_key + user_id + sect_id` 联合主键；`mode / period_key / rank_type TEXT NOT NULL`；`score INTEGER NOT NULL DEFAULT 0`；`extra TEXT NOT NULL DEFAULT '{}'`；`updated_at TEXT NOT NULL`。
- 索引：`idx_season_rank_query(mode, period_key, rank_type, score)`；season_rank.002 另建精确值索引。

### 22. web_audit（xiuxian.db）

- 用途：Web 管理端适配层的管理操作审计（append-only）。定义位置：`infrastructure/observability/audit.py:40`，首次写入时惰性建表并按需 `ALTER TABLE` 补列；无启动迁移版本。
- 字段：`audit_id INTEGER PRIMARY KEY AUTOINCREMENT`；`request_id TEXT NOT NULL`；`operation_id / job_id / user_scope TEXT NOT NULL DEFAULT ''`；`method / path TEXT NOT NULL`；`status INTEGER NOT NULL`（HTTP 状态码）；`duration_ms INTEGER NOT NULL DEFAULT 0`；`actor TEXT NOT NULL`；`created_at TEXT NOT NULL`。
- 依赖：Web 管理端适配器（`adapters/web/blueprints/activity.py` 以 game_db 读取）。

## 本领域依赖关系图

```mermaid
flowchart TB
  subgraph game[xiuxian.db]
    user_xiuxian[user_xiuxian]
    user_cd[user_cd]
    sects[sects]
    back[back]
    buffinfo[buffinfo]
    ledger[operation_ledger / operation_audit]
    outbox[domain_outbox]
    eco[economy_log / economy_operations]
    base_ops[base 回执: rename / reroll / breakthrough / stamina / stone_*]
    xiangyuan[xiangyuan_* 红包]
    buff_ops[buff 回执: partner_* / mentor_* / closing_* / training / pvp]
    sect_ops[sect_* 回执与状态]
    sign_ops[sign_in_* / lottery_*]
    task_ops[task_reward_claim_*]
    lunhui_ops[lunhui_* 回执]
    pl_ops[past_life_* 回执]
    work_ops[work_* 回执与快照]
    train_ops[training_* 回执]
    rank[xiuxian_numeric_rank_generation / season_rank]
  end
  subgraph player[player.db]
    statistics[statistics]
    partner[partner / status / partner_two_exp_usage / partner_cultivation_invites]
    mentor[mentor / mentor_applications]
    closing_ev[closing_statistics_events]
    avatar[avatar / avatar_*]
    past_life[past_life]
    xiangyuan_limit[xiangyuan_limit]
    boss_limit[boss_limit]
    xiuxian_tasks[xiuxian_tasks / task_progress_event_operations]
    task_pl[task_reward_claim_player_operations]
    title[title / title_transaction_operations]
    training[training / training_state_operations]
    fairyland[sect_fairyland_claim_*]
    rel_rcpt[direct_breakthrough_relation_receipts]
  end
  subgraph trade[trade.db]
    xianshi[xianshi_item]
    guishi[guishi_item / guishi_info]
    auction[auction_*]
  end
  subgraph impart[xiuxian_impart.db]
    xiuxian_impart[xiuxian_impart]
  end
  subgraph message[message.db]
    messages[messages / user_nicknames]
  end
  ledger --> outbox
  base_ops --> user_xiuxian
  base_ops --> statistics
  base_ops --> rel_rcpt
  buff_ops --> partner
  buff_ops --> mentor
  buff_ops --> statistics
  buff_ops --> closing_ev
  buff_ops --> user_xiuxian
  sect_ops --> sects
  sect_ops --> user_xiuxian
  sect_ops --> boss_limit
  sect_ops --> fairyland
  sign_ops --> user_xiuxian
  sign_ops --> xiuxian_tasks
  task_ops --> xiuxian_tasks
  task_ops --> task_pl
  lunhui_ops --> user_xiuxian
  pl_ops --> past_life
  work_ops --> user_xiuxian
  train_ops --> training
  train_ops --> statistics
  xiangyuan --> user_xiuxian
  xiangyuan --> xiangyuan_limit
  xiangyuan --> back
  auction --> eco
  sign_ops --> eco
  base_ops --> eco
  buff_ops --> eco
  sect_ops --> eco
  user_xiuxian --> sects
  user_xiuxian --> back
  user_xiuxian --> buffinfo
  user_xiuxian --> rank
  messages -. 昵称/消息上下文 .-> user_xiuxian
```

说明：图中跨库边均为通过 `ATTACH DATABASE` 在同一事务内完成，或经 `CrossDatabaseCoordinator` 逐步提交并以 `needs_reconcile` 对账。
