-- ==========================================================================
-- schema: player_data    来源: player.db
-- 用途: 玩家个人数据：伙伴、命途、统计宽表、天赋、附灵
-- ==========================================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
CREATE DATABASE IF NOT EXISTS `player_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE `player_data`;


-- 定义: compatibility/legacy_back_accessory_package.py:45
DROP TABLE IF EXISTS `accessory_package_operations`;
CREATE TABLE `accessory_package_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '开启礼包的玩家 QQ',
  `package_id` BIGINT NOT NULL COMMENT '礼包 ID（对应礼包配置，推断）',
  `quantity` BIGINT NOT NULL COMMENT '开启数量',
  `rewards_json` JSON NOT NULL COMMENT '获得奖励的 JSON',
  `accessories_json` JSON NOT NULL COMMENT '获得饰品的 JSON',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `before_json` JSON NOT NULL COMMENT '开启前饰品背包快照 JSON',
  `status` TEXT NOT NULL COMMENT '操作状态（取值待确认）',
  `error` TEXT NOT NULL DEFAULT '' COMMENT '错误信息，空串表示无错误',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='饰品礼包开启操作的幂等回执';

-- 定义: features/accessory_package/attached_migrations.py:24
DROP TABLE IF EXISTS `attached_schema_migrations`;
CREATE TABLE `attached_schema_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  `name` TEXT NOT NULL COMMENT '[auto] name（NOT NULL）',
  `applied_at` TEXT NOT NULL COMMENT '[auto] applied_at（NOT NULL）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='[auto] [TODO] attached_schema_migrations 用途待补充';

-- 定义: features/auction/migrations.py:88
DROP TABLE IF EXISTS `auction_bid_statistics_events`;
CREATE TABLE `auction_bid_statistics_events` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `event_key` VARCHAR(191) NOT NULL COMMENT '事件键（统计项名，推断）',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `increment` BIGINT NOT NULL COMMENT '累加值',
  `created_at` TEXT NOT NULL COMMENT '创建时间（应用层写入）',
  PRIMARY KEY (`operation_id`, `event_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='出价统计事件回放账本';

-- 定义: features/auction/migrations.py:128
DROP TABLE IF EXISTS `auction_settlement_statistics_events`;
CREATE TABLE `auction_settlement_statistics_events` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '事件 ID',
  `event_key` VARCHAR(191) NOT NULL COMMENT '事件键',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `increment` BIGINT NOT NULL COMMENT '累加值',
  `created_at` TEXT NOT NULL COMMENT '创建时间（应用层写入）',
  PRIMARY KEY (`event_id`, `event_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='结算统计事件回放账本';

-- 定义: features/info/migrations.py:16
DROP TABLE IF EXISTS `avatar`;
CREATE TABLE `avatar` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `main_id` TEXT NULL COMMENT '主头像编号',
  `avatar_id` TEXT NULL COMMENT '当前头像',
  `active_id` TEXT NULL COMMENT '当前生效头像',
  `create_time` TEXT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家头像';

-- 定义: features/info/migrations.py:36
DROP TABLE IF EXISTS `avatar_initialization_plans`;
CREATE TABLE `avatar_initialization_plans` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `avatar_id` TEXT NOT NULL COMMENT '[auto] avatar 标识',
  `create_time` TEXT NOT NULL COMMENT '[auto] 创建时间',
  `request_hash` TEXT NOT NULL COMMENT '[auto] request_hash（NOT NULL）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='头像初始化计划';

-- 定义: features/info/migrations.py:27
DROP TABLE IF EXISTS `avatar_operation_receipts`;
CREATE TABLE `avatar_operation_receipts` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '均 TEXT NOT NULL',
  `action` VARCHAR(191) NOT NULL COMMENT '[auto] action（NOT NULL）',
  `request_hash` TEXT NOT NULL COMMENT '请求哈希，重放比对',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`, `action`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='头像操作回执';

-- 定义: compatibility/legacy_bank_upgrade_interest.py:105
DROP TABLE IF EXISTS `bankinfo`;
CREATE TABLE `bankinfo` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `savestone` BIGINT NULL COMMENT '[auto] savestone',
  `savetime` TEXT NULL COMMENT '[auto] savetime',
  `banklevel` TEXT NULL COMMENT '[auto] banklevel',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='钱庄存款（存款额、存储时间、钱庄等级）';

-- 定义: features/boss/transaction_service.py:547
DROP TABLE IF EXISTS `boss`;
CREATE TABLE `boss` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `boss_integral` BIGINT NULL DEFAULT 0 COMMENT '累计 BOSS 积分',
  `boss_stone` BIGINT NULL DEFAULT 0 COMMENT '累计获得灵石',
  `boss_battle_count` BIGINT NULL DEFAULT 0 COMMENT '累计讨伐次数',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家世界 BOSS 累计积分/灵石/次数';

-- 定义: compatibility/legacy_sect_weekly_reward_claim.py:48
DROP TABLE IF EXISTS `boss_limit`;
CREATE TABLE `boss_limit` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `integral` BIGINT NOT NULL DEFAULT 0 COMMENT '当日累计积分',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='周目标个人领取上限';

-- 定义: features/boss/migrations.py:35
DROP TABLE IF EXISTS `boss_weekly_purchases`;
CREATE TABLE `boss_weekly_purchases` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `weekly_purchases` TEXT NOT NULL DEFAULT '{}' COMMENT '本周各商品购买次数 JSON',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家 BOSS 周购买记录';

-- 定义: features/buff/migrations.py:122
DROP TABLE IF EXISTS `closing_statistics_events`;
CREATE TABLE `closing_statistics_events` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '[auto] event 标识',
  `event_key` VARCHAR(191) NOT NULL COMMENT '[auto] event_key（NOT NULL）',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `increment` BIGINT NOT NULL COMMENT '增量',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`event_id`, `event_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='闭关统计增量事件';

-- 定义: features/base/migrations.py:78
DROP TABLE IF EXISTS `direct_breakthrough_relation_receipts`;
CREATE TABLE `direct_breakthrough_relation_receipts` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '对应 game 侧奖励事件',
  `intent` TEXT NOT NULL COMMENT '奖励意图（给道侣/师傅/徒弟，推断）',
  `payload` JSON NOT NULL COMMENT '奖励内容',
  `status` TEXT NOT NULL CHECK (status IN ('prepared','applied','skipped')) COMMENT '落地状态',
  PRIMARY KEY (`event_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='突破关系奖励 player 侧回执';

-- 定义: infrastructure/database/ledger.py:317
DROP TABLE IF EXISTS `domain_outbox`;
CREATE TABLE `domain_outbox` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '[auto] event 标识',
  `aggregate_type` TEXT NOT NULL COMMENT '[auto] aggregate_type（NOT NULL）',
  `aggregate_id` TEXT NOT NULL COMMENT '[auto] aggregate 标识',
  `event_type` TEXT NOT NULL COMMENT '[auto] event_type（NOT NULL）',
  `payload_json` JSON NOT NULL COMMENT '[auto] payload_json（NOT NULL）',
  `status` TEXT NOT NULL DEFAULT 'pending' COMMENT '[auto] 状态机当前状态',
  `attempts` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] attempts（NOT NULL）',
  `next_attempt_at` TEXT NULL COMMENT '[auto] next_attempt_at',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  `updated_at` TEXT NOT NULL COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`event_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='领域事件发件箱';

-- 定义: features/map/migrations.py:81
DROP TABLE IF EXISTS `dongfu_status`;
CREATE TABLE `dongfu_status` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `built` BIGINT NOT NULL DEFAULT 0 COMMENT '是否已建造洞府（0/1）',
  `realm` TEXT NULL COMMENT '洞府所在境界 / 天',
  `heaven` TEXT NULL COMMENT '洞府所在境界 / 天',
  `node_id` TEXT NULL COMMENT '洞府所在地图节点',
  `node_name` TEXT NULL COMMENT '洞府所在地图节点',
  `node_type` TEXT NULL COMMENT '洞府所在地图节点',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户洞府状态投影（位置、阵法、种植、巡逻、潜入计数）';

-- 定义: features/dungeon/migrations.py:150
DROP TABLE IF EXISTS `dungeon_team_members`;
CREATE TABLE `dungeon_team_members` (
  `team_id` VARCHAR(191) NOT NULL COMMENT '队伍 ID（取自 `teams.user_id`）',
  `member_id` VARCHAR(191) NOT NULL COMMENT '成员 ID',
  `version` BIGINT NOT NULL DEFAULT 0 COMMENT '来源队伍行的 `version`',
  PRIMARY KEY (`team_id`, `member_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='队伍成员索引投影';

-- 定义: features/game_events/migrations.py:14
DROP TABLE IF EXISTS `game_event_statistics_events`;
CREATE TABLE `game_event_statistics_events` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '事件 ID',
  `event_key` VARCHAR(191) NOT NULL COMMENT '统计项键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `increment` BIGINT NOT NULL COMMENT '累加值',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  PRIMARY KEY (`event_id`, `event_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='游戏事件统计幂等日志';

-- 定义: features/impart_pk/settlement_state.py:11
DROP TABLE IF EXISTS `impart_pk_daily`;
CREATE TABLE `impart_pk_daily` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `pk_num` BIGINT NOT NULL DEFAULT 7 COMMENT '[auto] pk_num（NOT NULL）',
  `impart_num` BIGINT NOT NULL DEFAULT 10 COMMENT '[auto] impart_num（NOT NULL）',
  `exp_used` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] exp_used（NOT NULL）',
  `exp_count` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] 计数',
  `exp_load` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] exp_load（NOT NULL）',
  `exp_gain` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] exp_gain（NOT NULL）',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='[auto] [TODO] impart_pk_daily 用途待补充';

-- 定义: features/impart_pk/migrations.py:40
DROP TABLE IF EXISTS `impart_pk_state`;
CREATE TABLE `impart_pk_state` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `pk_num` BIGINT NOT NULL DEFAULT 7 COMMENT '剩余 PK 次数（初始 7）',
  `win_num` BIGINT NOT NULL DEFAULT 0 COMMENT '胜场',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家虚神界 PK 次数与胜场';

-- 定义: features/map/migrations.py:129
DROP TABLE IF EXISTS `map_combat_plan_operations`;
CREATE TABLE `map_combat_plan_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `task_id` TEXT NOT NULL COMMENT '战斗任务 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON（代码中传入的是 snapshot，推断两者同值）',
  `snapshot` JSON NOT NULL COMMENT '战斗快照 JSON',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图战斗计划回执';

-- 定义: compatibility/legacy_map_transactions.py:1172
DROP TABLE IF EXISTS `map_combat_settlement`;
CREATE TABLE `map_combat_settlement` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `snapshot` JSON NOT NULL DEFAULT '' COMMENT '战斗快照 JSON',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户地图战斗结算快照';

-- 定义: compatibility/legacy_map_transactions.py:592
DROP TABLE IF EXISTS `map_cooldown`;
CREATE TABLE `map_cooldown` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `gather_cd_until` TEXT NULL DEFAULT NULL COMMENT '采集冷却截止时间',
  `combat_cd_until` TEXT NULL DEFAULT NULL COMMENT '战斗冷却截止时间',
  `explore_start_cd_until` DECIMAL(65,0) NULL DEFAULT NULL COMMENT '探索开始冷却截止时间',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图采集/探索/战斗冷却截止时间';

-- 定义: features/map/migrations.py:139
DROP TABLE IF EXISTS `map_daily_limit`;
CREATE TABLE `map_daily_limit` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `date` TEXT NOT NULL DEFAULT '' COMMENT '业务日期',
  `gather_count` BIGINT NULL DEFAULT 0 COMMENT '当日采集次数',
  `combat_count` BIGINT NULL DEFAULT 0 COMMENT '当日战斗次数',
  `explore_count` BIGINT NULL DEFAULT 0 COMMENT '当日探索次数',
  `resource_total_count` BIGINT NULL DEFAULT 0 COMMENT '当日资源累计',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户每日采集/战斗/探索次数限制';

-- 定义: features/map/migrations.py:55
DROP TABLE IF EXISTS `map_explore_status`;
CREATE TABLE `map_explore_status` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `running` BIGINT NOT NULL DEFAULT 0 COMMENT '是否探索中（0/1）',
  `node_type` TEXT NOT NULL DEFAULT '' COMMENT '探索节点类型',
  `node_name` TEXT NOT NULL DEFAULT '' COMMENT '探索节点名',
  `start_time` TEXT NOT NULL DEFAULT '' COMMENT '开始时间',
  `duration_min` BIGINT NOT NULL DEFAULT 0 COMMENT '已持续分钟数（推断）',
  `settlement` TEXT NOT NULL DEFAULT '' COMMENT '结算快照 JSON',
  `max_duration_min` BIGINT NOT NULL DEFAULT 0 COMMENT '最长探索时长（分钟）',
  `interval_min` BIGINT NOT NULL DEFAULT 0 COMMENT '结算间隔（分钟）',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户探索进行状态';

-- 定义: compatibility/legacy_map_transactions.py:578
DROP TABLE IF EXISTS `map_interactive_actions`;
CREATE TABLE `map_interactive_actions` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `action_id` TEXT NOT NULL UNIQUE COMMENT '动作 ID',
  `action_type` TEXT NOT NULL COMMENT '动作类型（如采集；推断）',
  `status` TEXT NOT NULL COMMENT '`active` / `expired` / 结算状态',
  `state_json` JSON NOT NULL COMMENT '动作状态 JSON',
  `settlement_json` JSON NOT NULL DEFAULT '' COMMENT '结算结果 JSON，未结算为空',
  `ready_at` TEXT NOT NULL COMMENT '可结算时间',
  `expires_at` DECIMAL(65,0) NOT NULL COMMENT '过期时间',
  `cooldown_seconds` BIGINT NOT NULL COMMENT '结算后的冷却秒数',
  `updated_at` TEXT NOT NULL COMMENT '更新时间（也用于写入冷却截止，推断）',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户当前进行中的地图互动动作';

-- 定义: compatibility/legacy_map_transactions.py:586
DROP TABLE IF EXISTS `map_interactive_terminal_operations`;
CREATE TABLE `map_interactive_terminal_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_status` JSON NOT NULL COMMENT '[auto] 状态机当前状态',
  `action_json` JSON NOT NULL DEFAULT '{}' COMMENT '[auto] action_json（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图互动动作结算回执';

-- 定义: features/map/migrations.py:163
DROP TABLE IF EXISTS `map_mission`;
CREATE TABLE `map_mission` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `date` TEXT NOT NULL DEFAULT '' COMMENT '任务日期',
  `mission_type` TEXT NULL COMMENT '任务类型',
  `target` BIGINT NULL DEFAULT 0 COMMENT '目标数量',
  `claimed` BIGINT NULL DEFAULT 0 COMMENT '是否已领取（0/1）',
  `settlement` TEXT NULL DEFAULT '' COMMENT '结算快照 JSON',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户当日地图任务进度';

-- 定义: features/map/migrations.py:150
DROP TABLE IF EXISTS `map_status`;
CREATE TABLE `map_status` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `realm` VARCHAR(191) NULL DEFAULT '' COMMENT '当前境界',
  `heaven` VARCHAR(191) NULL DEFAULT '' COMMENT '当前天',
  `node_id` VARCHAR(191) NULL DEFAULT '' COMMENT '当前节点 ID',
  `visited_nodes` TEXT NULL DEFAULT '[]' COMMENT '已访问节点 JSON 数组',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户当前地图位置与已访问节点';

-- 定义: features/buff/transaction_service.py:1291
DROP TABLE IF EXISTS `mentor_applications`;
CREATE TABLE `mentor_applications` (
  `invite_id` VARCHAR(191) NOT NULL COMMENT '[auto] invite 标识',
  `mentor_id` VARCHAR(191) NOT NULL COMMENT '[auto] mentor 标识',
  `apprentice_id` VARCHAR(191) NOT NULL COMMENT '[auto] apprentice 标识',
  `status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `created_at` DOUBLE NOT NULL COMMENT '[auto] 创建时间',
  `expires_at` DOUBLE NOT NULL COMMENT '[auto] expires_at（NOT NULL）',
  `resolved_at` DOUBLE NULL COMMENT '[auto] resolved_at',
  PRIMARY KEY (`invite_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='拜师申请';

-- 定义: features/buff/transaction_service.py:2329
DROP TABLE IF EXISTS `mix_elixir_info`;
CREATE TABLE `mix_elixir_info` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='[auto] [TODO] mix_elixir_info 用途待补充';

-- 定义: features/natal_treasure/transaction_service.py:82
DROP TABLE IF EXISTS `natal_treasure`;
CREATE TABLE `natal_treasure` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='[auto] [TODO] natal_treasure 用途待补充';

-- 定义: infrastructure/database/ledger.py:117
DROP TABLE IF EXISTS `operation_audit`;
CREATE TABLE `operation_audit` (
  `audit_id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '[auto] audit 标识',
  `operation_id` TEXT NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `action` TEXT NOT NULL COMMENT '[auto] action（NOT NULL）',
  `status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `before_json` JSON NOT NULL DEFAULT '{}' COMMENT '[auto] before_json（NOT NULL）',
  `after_json` JSON NOT NULL DEFAULT '{}' COMMENT '[auto] after_json（NOT NULL）',
  `consumed_json` JSON NOT NULL DEFAULT '{}' COMMENT '[auto] consumed_json（NOT NULL）',
  `granted_json` JSON NOT NULL DEFAULT '{}' COMMENT '[auto] granted_json（NOT NULL）',
  `category` TEXT NOT NULL DEFAULT '' COMMENT '[auto] category（NOT NULL）',
  `occurred_at` TEXT NOT NULL COMMENT '[auto] occurred_at（NOT NULL）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`audit_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='操作审计流水';

-- 定义: infrastructure/database/ledger.py:103
DROP TABLE IF EXISTS `operation_ledger`;
CREATE TABLE `operation_ledger` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作幂等键',
  `action` VARCHAR(191) NOT NULL COMMENT '动作名；同一操作的不同动作各一行',
  `request_hash` TEXT NOT NULL COMMENT '请求哈希，重放时比对',
  `status` TEXT NOT NULL COMMENT 'started / applied / rejected / failed / needs_reconcile',
  `result_json` JSON NULL COMMENT '已完成时的结果快照',
  `created_at` TEXT NOT NULL COMMENT '时间',
  `updated_at` TEXT NOT NULL COMMENT '时间',
  PRIMARY KEY (`operation_id`, `action`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='幂等台账';

-- 定义: features/buff/migrations.py:40
DROP TABLE IF EXISTS `partner`;
CREATE TABLE `partner` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='道侣关系';

-- 定义: features/buff/migrations.py:67
DROP TABLE IF EXISTS `partner_cultivation_invites`;
CREATE TABLE `partner_cultivation_invites` (
  `invite_id` VARCHAR(191) NOT NULL COMMENT '邀请编号',
  `inviter_id` VARCHAR(191) NOT NULL COMMENT '发起方/目标',
  `target_id` VARCHAR(191) NOT NULL COMMENT '发起方/目标',
  `count` BIGINT NOT NULL COMMENT '邀请的双修次数',
  `status` TEXT NOT NULL COMMENT '邀请状态（待处理/接受/拒绝/过期，推断）',
  `created_at` DOUBLE NOT NULL COMMENT '创建与过期时间（Unix 秒，推断）',
  `expires_at` DOUBLE NOT NULL COMMENT '创建与过期时间（Unix 秒，推断）',
  `resolved_at` DOUBLE NULL COMMENT '处理时间',
  PRIMARY KEY (`invite_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='双修邀请';

-- 定义: features/buff/presentation/two_exp_cd.py:33
DROP TABLE IF EXISTS `partner_two_exp_usage`;
CREATE TABLE `partner_two_exp_usage` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `used_count` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] 计数',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='双修经验次数计数';

-- 定义: features/past_life/migrations.py:16
DROP TABLE IF EXISTS `past_life`;
CREATE TABLE `past_life` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='前世数据';

-- 定义: compatibility/legacy_back_accessory_package.py:58
DROP TABLE IF EXISTS `player_accessory`;
CREATE TABLE `player_accessory` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `equipped` TEXT NULL COMMENT '已装备饰品 JSON（推断）',
  `bag` TEXT NULL COMMENT '饰品背包 JSON（推断）',
  `preset_1` TEXT NULL COMMENT '[auto] preset_1',
  `preset_2` TEXT NULL COMMENT '[auto] preset_2',
  `preset_3` TEXT NULL COMMENT '[auto] preset_3',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家饰品栏与饰品背包';

-- 定义: features/rift/migrations.py:18
DROP TABLE IF EXISTS `rift`;
CREATE TABLE `rift` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `explore_count` BIGINT NULL DEFAULT 0 COMMENT '累计探索次数',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家秘境探索次数';

-- 定义: infrastructure/database/migrations.py:39
DROP TABLE IF EXISTS `schema_migrations`;
CREATE TABLE `schema_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '如 `base.001`、`arena.011`、`legacy.dufang.003`',
  `name` TEXT NOT NULL COMMENT '[auto] name（NOT NULL）',
  `applied_at` TEXT NOT NULL COMMENT '[auto] applied_at（NOT NULL）',
  `duration_ms` BIGINT NOT NULL COMMENT '[auto] duration_ms（NOT NULL）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='迁移版本记录';

-- 定义: features/sect_fairyland/migrations.py:19
DROP TABLE IF EXISTS `sect_fairyland_claim_days`;
CREATE TABLE `sect_fairyland_claim_days` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `sect_id` VARCHAR(191) NOT NULL COMMENT '[auto] sect 标识',
  `claim_day` TEXT NOT NULL COMMENT '[auto] claim_day（NOT NULL）',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`user_id`, `sect_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙府领取天数';

-- 定义: compatibility/legacy_demon_attack_settlement.py:88
DROP TABLE IF EXISTS `statistics`;
CREATE TABLE `statistics` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `拍卖出价次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 拍卖出价次数',
  `拍卖出价灵石` BIGINT NULL DEFAULT 0 COMMENT '[auto] 拍卖出价灵石',
  `拍卖成交次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 拍卖成交次数',
  `拍卖消费灵石` BIGINT NULL DEFAULT 0 COMMENT '[auto] 拍卖消费灵石',
  `拍卖售出次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 拍卖售出次数',
  `拍卖收入灵石` BIGINT NULL DEFAULT 0 COMMENT '[auto] 拍卖收入灵石',
  `拍卖手续费消耗` BIGINT NULL DEFAULT 0 COMMENT '[auto] 拍卖手续费消耗',
  `拍卖流拍次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 拍卖流拍次数',
  `交易购买` BIGINT NULL DEFAULT 0 COMMENT '[auto] 交易购买',
  `交易出售` BIGINT NULL DEFAULT 0 COMMENT '[auto] 交易出售',
  `拍卖成交` BIGINT NULL DEFAULT 0 COMMENT '[auto] 拍卖成交',
  `抢灵石成功` BIGINT NULL DEFAULT 0 COMMENT '[auto] 抢灵石成功',
  `抢灵石失败` BIGINT NULL DEFAULT 0 COMMENT '[auto] 抢灵石失败',
  `讨伐世界BOSS` BIGINT NULL DEFAULT 0 COMMENT '[auto] 讨伐世界BOSS',
  `击败世界BOSS` BIGINT NULL DEFAULT 0 COMMENT '[auto] 击败世界BOSS',
  `双修次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 双修次数',
  `切磋胜利` BIGINT NULL DEFAULT 0 COMMENT '[auto] 切磋胜利',
  `切磋失败` BIGINT NULL DEFAULT 0 COMMENT '[auto] 切磋失败',
  `闭关时长` BIGINT NULL DEFAULT 0 COMMENT '[auto] 闭关时长',
  `闭关修为` BIGINT NULL DEFAULT 0 COMMENT '[auto] 闭关修为',
  `闭关灵石消耗` BIGINT NULL DEFAULT 0 COMMENT '[auto] 闭关灵石消耗',
  `修炼次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 修炼次数',
  `修炼修为` BIGINT NULL DEFAULT 0 COMMENT '[auto] 修炼修为',
  `凡人挖矿次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 凡人挖矿次数',
  `灵石获取` BIGINT NULL DEFAULT 0 COMMENT '[auto] 灵石获取',
  `闭关次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 闭关次数',
  `师徒清退修为` BIGINT NULL DEFAULT 0 COMMENT '[auto] 师徒清退修为',
  `宠物游历领取` BIGINT NULL DEFAULT 0 COMMENT '[auto] 宠物游历领取',
  `宠物游历次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 宠物游历次数',
  `宠物游历时长` BIGINT NULL DEFAULT 0 COMMENT '[auto] 宠物游历时长',
  `地图委托完成` BIGINT NULL DEFAULT 0 COMMENT '[auto] 地图委托完成',
  `洞府收获` BIGINT NULL DEFAULT 0 COMMENT '[auto] 洞府收获',
  `祈愿石使用` BIGINT NULL DEFAULT 0 COMMENT '祈愿石使用次数（impart.003）',
  `传承新卡` BIGINT NULL DEFAULT 0 COMMENT '获得新卡次数（impart.003）',
  `传承重复卡` BIGINT NULL DEFAULT 0 COMMENT '获得重复卡次数（impart.003）',
  `思恋流沙使用` BIGINT NULL DEFAULT 0 COMMENT '思恋流沙使用次数（impart.005）',
  `思恋结晶获取` BIGINT NULL DEFAULT 0 COMMENT '累计获得结晶（impart.005）',
  `传承抽卡` BIGINT NULL DEFAULT 0 COMMENT '传承抽卡次数/结果计数（impart.008，推断）',
  `传承抽卡次数` BIGINT NULL DEFAULT 0 COMMENT '累计抽卡次数（impart.008）',
  `传承抽卡灵石消耗` BIGINT NULL DEFAULT 0 COMMENT '抽卡累计消耗灵石（impart.008）',
  `传承祈愿` BIGINT NULL DEFAULT 0 COMMENT '祈愿相关计数（impart.008，待确认）',
  `传承祈愿次数` BIGINT NULL DEFAULT 0 COMMENT '祈愿次数（impart.008）',
  `思恋结晶消耗` BIGINT NULL DEFAULT 0 COMMENT '结晶抽卡累计消耗（impart.008）',
  `虚神界时间获取` BIGINT NULL DEFAULT 0 COMMENT '结晶抽卡累计获得虚神界天数（impart.008）',
  `传承保底次数` BIGINT NULL DEFAULT 0 COMMENT '保底触发/累计计数（impart.008，推断）',
  `虚神界投影次数` BIGINT NULL COMMENT '[auto] 虚神界投影次数',
  `炼丹次数` BIGINT NULL DEFAULT NULL COMMENT '炼丹精炼次数（mixelixir.003）',
  `秘境打怪` BIGINT NULL DEFAULT 0 COMMENT '[auto] 秘境打怪',
  `秘境次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 秘境次数',
  `rift_combat` BIGINT NULL DEFAULT 0 COMMENT '[auto] rift_combat',
  `鬼市购买次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 鬼市购买次数',
  `鬼市购买数量` BIGINT NULL DEFAULT 0 COMMENT '[auto] 鬼市购买数量',
  `鬼市消费灵石` BIGINT NULL DEFAULT 0 COMMENT '[auto] 鬼市消费灵石',
  `鬼市售出次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 鬼市售出次数',
  `鬼市售出数量` BIGINT NULL DEFAULT 0 COMMENT '[auto] 鬼市售出数量',
  `鬼市收入灵石` BIGINT NULL DEFAULT 0 COMMENT '[auto] 鬼市收入灵石',
  `历练次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 历练次数',
  `魔修入侵参与` BIGINT NULL COMMENT '[auto] 魔修入侵参与',
  `魔修入侵伤害` BIGINT NULL COMMENT '[auto] 魔修入侵伤害',
  `魔修入侵击退` BIGINT NULL COMMENT '[auto] 魔修入侵击退',
  `魔修入侵领奖` BIGINT NULL COMMENT '[auto] 魔修入侵领奖',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家统计宽表（中文列名）';

-- 定义: features/buff/migrations.py:52
DROP TABLE IF EXISTS `status`;
CREATE TABLE `status` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `two_exp_protect` DECIMAL(65,0) NULL COMMENT '[auto] two_exp_protect',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家状态标记';

-- 定义: features/tasks/migrations.py:89
DROP TABLE IF EXISTS `task_reward_claim_player_operations`;
CREATE TABLE `task_reward_claim_player_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `prepared_json` JSON NOT NULL COMMENT '[auto] prepared_json（NOT NULL）',
  `status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `result_status` JSON NOT NULL COMMENT '[auto] 状态机当前状态',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='任务奖励领取 player 侧回执';

-- 定义: features/tasks/migrations.py:96
DROP TABLE IF EXISTS `task_reward_claim_reservations`;
CREATE TABLE `task_reward_claim_reservations` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `cycle` VARCHAR(191) NOT NULL COMMENT '[auto] cycle（NOT NULL）',
  `period` VARCHAR(191) NOT NULL COMMENT '[auto] period（NOT NULL）',
  `task_key` VARCHAR(191) NOT NULL COMMENT '[auto] task_key（NOT NULL）',
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`user_id`, `cycle`, `period`, `task_key`),
  UNIQUE KEY `uk_operation_id_cycle_task_key` (`operation_id`, `cycle`, `task_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='任务奖励领取预留';

-- 定义: compatibility/legacy_sect_fairyland_claim.py:49
DROP TABLE IF EXISTS `tianti_info`;
CREATE TABLE `tianti_info` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `tianti_level` TEXT NULL COMMENT '天梯等级',
  `tianti_hp` TEXT NULL COMMENT '天梯血量',
  `last_settle_time` TEXT NULL COMMENT '上次结算时间',
  `medicine_last_time` TEXT NULL COMMENT '上次药浴时间',
  `medicine_end_time` TEXT NULL COMMENT '药浴效果结束时间',
  `medicine_effect` TEXT NULL COMMENT '当前药浴效果',
  `medicine_name` TEXT NULL COMMENT '当前药浴名称',
  `opened_qiaoxue` TEXT NULL COMMENT '已开启窍穴（JSON）',
  `opened_qiaoxue_detail` TEXT NULL COMMENT '已开启窍穴明细（JSON）',
  `qiaoxue_stage_opened` TEXT NULL COMMENT '已开启的窍穴阶段（JSON）',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家天梯信息';

-- 定义: features/title/migrations.py:5
DROP TABLE IF EXISTS `title_feature_migrations`;
CREATE TABLE `title_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='title 领域迁移版本';

-- 定义: features/dufang/migrations.py:69
DROP TABLE IF EXISTS `unseal_data`;
CREATE TABLE `unseal_data` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `count` BIGINT NULL COMMENT '解封次数',
  `total_cost` BIGINT NULL COMMENT '累计花费',
  `profit` BIGINT NULL COMMENT '累计盈利',
  `loss` BIGINT NULL COMMENT '累计亏损',
  `shared_profit` BIGINT NULL COMMENT '分享给他人的盈利',
  `shared_loss` BIGINT NULL COMMENT '分享给他人的亏损',
  `received_profit` BIGINT NULL COMMENT '从他人分享收到的盈利',
  `received_loss` BIGINT NULL COMMENT '从他人分享收到的亏损',
  `last_update` TEXT NULL COMMENT '最后更新时间',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家解封（开箱）统计';

-- 定义: features/boss/presentation/old_boss_info.py:41
DROP TABLE IF EXISTS `world_boss_state`;
CREATE TABLE `world_boss_state` (
  `state_key` VARCHAR(191) NOT NULL COMMENT '固定值 `global`',
  `bosses` TEXT NOT NULL COMMENT 'BOSS 列表 JSON（`old_boss_info.py` 中 `GLOBAL_BOSS_KEY` 对应数据）',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  `revision` BIGINT NOT NULL DEFAULT 0 COMMENT '乐观锁版本号',
  PRIMARY KEY (`state_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='世界 BOSS 全局状态快照';

-- 定义: compatibility/legacy_base_xiangyuan.py:84
DROP TABLE IF EXISTS `xiangyuan_limit`;
CREATE TABLE `xiangyuan_limit` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `send_count` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] 计数',
  `receive_count` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] 计数',
  `last_reset_date` TEXT NOT NULL DEFAULT '' COMMENT '[auto] last_reset_date（NOT NULL）',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙缘每日发送/领取次数';

-- 定义: compatibility/legacy_task_transactions.py:393
DROP TABLE IF EXISTS `xiuxian_tasks`;
CREATE TABLE `xiuxian_tasks` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `daily_period` TEXT NULL COMMENT '每日任务周期键',
  `daily_progress` TEXT NULL COMMENT '每日任务进度 JSON',
  `daily_claimed` TEXT NULL COMMENT '每日已领取记录 JSON',
  `weekly_period` TEXT NULL COMMENT '每周任务周期键',
  `weekly_progress` TEXT NULL COMMENT '每周任务进度 JSON',
  `weekly_claimed` TEXT NULL COMMENT '每周已领取记录 JSON',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='修仙任务进度';
