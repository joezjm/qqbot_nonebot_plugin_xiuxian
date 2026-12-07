-- ==========================================================================
-- schema: player_data    来源: player.db
-- 用途: 玩家个人数据：竞技场、塔、统计宽表、传承、命途
-- ==========================================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
CREATE DATABASE IF NOT EXISTS `player_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
USE `player_data`;


-- 定义: compatibility/legacy_back_accessory_package.py:45
CREATE TABLE IF NOT EXISTS `accessory_package_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '开启礼包的玩家 QQ',
  `package_id` BIGINT NOT NULL COMMENT '礼包 ID（对应礼包配置，推断）',
  `quantity` BIGINT NOT NULL COMMENT '开启数量',
  `rewards_json` TEXT NOT NULL COMMENT '获得奖励的 JSON',
  `accessories_json` TEXT NOT NULL COMMENT '获得饰品的 JSON',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `before_json` TEXT NOT NULL COMMENT '开启前饰品背包快照 JSON',
  `status` TEXT NOT NULL COMMENT '操作状态（取值待确认）',
  `error` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '错误信息，空串表示无错误',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='饰品礼包开启操作的幂等回执';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `admin_id_swap_step_receipts` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload_hash` TEXT NOT NULL COMMENT '请求参数哈希',
  `updated_cells` BIGINT NOT NULL COMMENT '本步更新的单元格数',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='QQ 交换分步回执（各库通用）';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `admin_id_update_step_receipts` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload_hash` TEXT NOT NULL COMMENT '请求参数哈希',
  `updated_cells` BIGINT NOT NULL COMMENT '本步更新的单元格数',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='QQ 变更分步回执（各库通用）';

-- 定义: compatibility/legacy_arena_transactions.py:193
CREATE TABLE IF NOT EXISTS `arena` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `score` DECIMAL(65,0) NULL DEFAULT 1000 COMMENT '论剑积分，初始 1000',
  `total_wins` VARCHAR(32) NULL DEFAULT 0 COMMENT '累计胜场',
  `total_losses` VARCHAR(32) NULL DEFAULT 0 COMMENT '累计负场',
  `daily_challenges_used` VARCHAR(32) NULL DEFAULT 0 COMMENT '当日已用挑战次数',
  `daily_extra_challenges` VARCHAR(32) NULL DEFAULT 0 COMMENT '当日额外挑战次数',
  `daily_challenge_buys` VARCHAR(32) NULL DEFAULT 0 COMMENT '当日购买次数',
  `last_reset_date` VARCHAR(32) NULL DEFAULT ('') COMMENT '每日计数最近重置日期',
  `last_buy_date` VARCHAR(32) NULL DEFAULT ('') COMMENT '最近购买日期',
  `last_challenge_time` VARCHAR(32) NULL DEFAULT ('') COMMENT '最近挑战时间',
  `win_streak` VARCHAR(32) NULL DEFAULT 0 COMMENT '当前连胜',
  `max_win_streak` VARCHAR(32) NULL DEFAULT 0 COMMENT '最高连胜',
  `rank` VARCHAR(32) NULL DEFAULT '青铜' COMMENT '段位名',
  `honor_points` VARCHAR(32) NULL DEFAULT 0 COMMENT '可用荣誉点',
  `total_honor_earned` VARCHAR(32) NULL DEFAULT 0 COMMENT '累计获得荣誉',
  `weekly_purchases` TEXT NULL DEFAULT NULL COMMENT '本周购买记录 JSON',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家论剑积分与段位';

-- 定义: compatibility/legacy_arena_transactions.py:207
CREATE TABLE IF NOT EXISTS `arena_state_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `kind` TEXT NOT NULL COMMENT '快照类型（如每日重置，推断）',
  `period_key` TEXT NOT NULL COMMENT '周期键',
  `snapshot` TEXT NOT NULL COMMENT '变更前/后状态 JSON 快照',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='论剑状态变更快照回执';

-- 定义: compatibility/legacy_arena_transactions.py:1243
CREATE TABLE IF NOT EXISTS `arena_weekly_rank_reduction_operations` (
  `business_week` VARCHAR(191) NOT NULL COMMENT '业务周键，每周一条',
  `reduce_steps` BIGINT NOT NULL COMMENT '本次降分段数',
  `total` BIGINT NOT NULL COMMENT '目标玩家总数',
  `completed` BIGINT NOT NULL DEFAULT 0 COMMENT '已处理数',
  `changed` BIGINT NOT NULL DEFAULT 0 COMMENT '实际修改数',
  `skipped` BIGINT NOT NULL DEFAULT 0 COMMENT '跳过数',
  `conflicted` BIGINT NOT NULL DEFAULT 0 COMMENT '版本冲突数',
  `status` VARCHAR(32) NOT NULL DEFAULT 'running' COMMENT '批处理状态',
  `last_error` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '最近错误',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`business_week`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='周降段批处理回执';

-- 定义: compatibility/legacy_arena_transactions.py:1251
CREATE TABLE IF NOT EXISTS `arena_weekly_rank_reduction_targets` (
  `business_week` VARCHAR(191) NOT NULL COMMENT '业务周键',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `ordinal` BIGINT NOT NULL COMMENT '处理顺序',
  `previous_score` BIGINT NOT NULL COMMENT '处理前积分',
  `previous_rank` TEXT NOT NULL COMMENT '处理前段位',
  `previous_win_streak` BIGINT NOT NULL COMMENT '处理前连胜',
  `target_score` BIGINT NOT NULL COMMENT '目标积分',
  `target_rank` TEXT NOT NULL COMMENT '目标段位',
  `status` VARCHAR(32) NOT NULL DEFAULT 'pending' COMMENT '处理状态',
  `error_text` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '错误文本',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`business_week`, `user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='周降段目标明细';

-- 定义: features/accessory_package/attached_migrations.py:24
CREATE TABLE IF NOT EXISTS `attached_schema_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  `name` TEXT NOT NULL COMMENT '[auto] name（NOT NULL）',
  `checksum` TEXT NOT NULL COMMENT '[auto] checksum（NOT NULL）',
  `applied_at` TEXT NOT NULL COMMENT '[auto] applied_at（NOT NULL）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`version`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='[auto] [TODO] attached_schema_migrations 用途待补充';

-- 定义: features/auction/migrations.py:88
CREATE TABLE IF NOT EXISTS `auction_bid_statistics_events` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `event_key` VARCHAR(191) NOT NULL COMMENT '事件键（统计项名，推断）',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `increment` BIGINT NOT NULL COMMENT '累加值',
  `created_at` TEXT NOT NULL COMMENT '创建时间（应用层写入）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`, `event_key`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='出价统计事件回放账本';

-- 定义: features/auction/migrations.py:128
CREATE TABLE IF NOT EXISTS `auction_settlement_statistics_events` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '事件 ID',
  `event_key` VARCHAR(191) NOT NULL COMMENT '事件键',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `increment` BIGINT NOT NULL COMMENT '累加值',
  `created_at` TEXT NOT NULL COMMENT '创建时间（应用层写入）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`event_id`, `event_key`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='结算统计事件回放账本';

-- 定义: features/info/migrations.py:16
CREATE TABLE IF NOT EXISTS `avatar` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `main_id` TEXT NULL COMMENT '主头像编号',
  `avatar_id` TEXT NULL COMMENT '当前头像',
  `active_id` TEXT NULL COMMENT '当前生效头像',
  `create_time` TEXT NULL COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家头像';

-- 定义: features/info/migrations.py:36
CREATE TABLE IF NOT EXISTS `avatar_initialization_plans` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `avatar_id` TEXT NOT NULL COMMENT '[auto] avatar 标识',
  `create_time` TEXT NOT NULL COMMENT '[auto] 创建时间',
  `request_hash` TEXT NOT NULL COMMENT '[auto] request_hash（NOT NULL）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='头像初始化计划';

-- 定义: features/info/migrations.py:27
CREATE TABLE IF NOT EXISTS `avatar_operation_receipts` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '均 TEXT NOT NULL',
  `action` VARCHAR(191) NOT NULL COMMENT '[auto] action（NOT NULL）',
  `request_hash` TEXT NOT NULL COMMENT '请求哈希，重放比对',
  `result_json` LONGTEXT NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`, `action`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='头像操作回执';

-- 定义: compatibility/legacy_bank_upgrade_interest.py:105
CREATE TABLE IF NOT EXISTS `bankinfo` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `savestone` DECIMAL(65,0) NULL COMMENT '[auto] savestone',
  `savetime` TEXT NULL COMMENT '[auto] savetime',
  `banklevel` TEXT NULL COMMENT '[auto] banklevel',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='钱庄存款（存款额、存储时间、钱庄等级）';

-- 定义: features/boss/transaction_service.py:547
CREATE TABLE IF NOT EXISTS `boss` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `boss_integral` DECIMAL(65,0) NULL DEFAULT 0 COMMENT '累计 BOSS 积分',
  `boss_stone` DECIMAL(65,0) NULL DEFAULT 0 COMMENT '累计获得灵石',
  `boss_battle_count` BIGINT NULL DEFAULT 0 COMMENT '累计讨伐次数',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家世界 BOSS 累计积分/灵石/次数';

-- 定义: compatibility/legacy_sect_weekly_reward_claim.py:48
CREATE TABLE IF NOT EXISTS `boss_limit` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `integral` DECIMAL(65,0) NOT NULL DEFAULT 0 COMMENT '当日累计积分',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='周目标个人领取上限';

-- 定义: features/boss/migrations.py:35
CREATE TABLE IF NOT EXISTS `boss_weekly_purchases` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `weekly_purchases` LONGTEXT NOT NULL DEFAULT ('{}') COMMENT '本周各商品购买次数 JSON',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家 BOSS 周购买记录';

-- 定义: features/buff/migrations.py:122
CREATE TABLE IF NOT EXISTS `closing_statistics_events` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '[auto] event 标识',
  `event_key` VARCHAR(191) NOT NULL COMMENT '[auto] event_key（NOT NULL）',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `increment` BIGINT NOT NULL COMMENT '增量',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`event_id`, `event_key`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='闭关统计增量事件';

-- 定义: compatibility/legacy_map_transactions.py:1731
CREATE TABLE IF NOT EXISTS `dao_record` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `total` BIGINT NOT NULL DEFAULT 0 COMMENT '总场次',
  `win` BIGINT NOT NULL DEFAULT 0 COMMENT '胜场',
  `lose` BIGINT NOT NULL DEFAULT 0 COMMENT '负场',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家切磋胜负统计';

-- 定义: compatibility/legacy_demon_attack_settlement.py:52
CREATE TABLE IF NOT EXISTS `demon_attack_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` LONGTEXT NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='魔修入侵攻击结算回执';

-- 定义: compatibility/legacy_demon_event_lifecycle.py:58
CREATE TABLE IF NOT EXISTS `demon_event_lifecycle_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` LONGTEXT NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='魔修入侵事件生命周期回执';

-- 定义: compatibility/legacy_demon_wave_refresh.py:61
CREATE TABLE IF NOT EXISTS `demon_wave_refresh_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` LONGTEXT NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='魔修入侵波次刷新回执';

-- 定义: features/base/migrations.py:78
CREATE TABLE IF NOT EXISTS `direct_breakthrough_relation_receipts` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '对应 game 侧奖励事件',
  `intent` TEXT NOT NULL COMMENT '奖励意图（给道侣/师傅/徒弟，推断）',
  `payload` LONGTEXT NOT NULL COMMENT '奖励内容',
  `status` TEXT NOT NULL CHECK (`status` IN ('prepared','applied','skipped')) COMMENT '落地状态',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`event_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='突破关系奖励 player 侧回执';

-- 定义: infrastructure/database/ledger.py:317
CREATE TABLE IF NOT EXISTS `domain_outbox` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '[auto] event 标识',
  `aggregate_type` TEXT NOT NULL COMMENT '[auto] aggregate_type（NOT NULL）',
  `aggregate_id` TEXT NOT NULL COMMENT '[auto] aggregate 标识',
  `event_type` TEXT NOT NULL COMMENT '[auto] event_type（NOT NULL）',
  `payload_json` TEXT NOT NULL COMMENT '[auto] payload_json（NOT NULL）',
  `status` VARCHAR(32) NOT NULL DEFAULT 'pending' COMMENT '[auto] 状态机当前状态',
  `attempts` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] attempts（NOT NULL）',
  `next_attempt_at` TEXT NULL COMMENT '[auto] next_attempt_at',
  `created_at` VARCHAR(191) NOT NULL COMMENT '[auto] 创建时间',
  `updated_at` TEXT NOT NULL COMMENT '[auto] 最后更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`event_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='领域事件发件箱';

-- 定义: features/map/migrations.py:81
CREATE TABLE IF NOT EXISTS `dongfu_status` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `built` BIGINT NOT NULL DEFAULT 0 COMMENT '是否已建造洞府（0/1）',
  `realm` TEXT NULL COMMENT '洞府所在境界 / 天',
  `heaven` TEXT NULL COMMENT '洞府所在境界 / 天',
  `node_id` TEXT NULL COMMENT '洞府所在地图节点',
  `node_name` TEXT NULL COMMENT '洞府所在地图节点',
  `node_type` TEXT NULL COMMENT '洞府所在地图节点',
  `array_level` BIGINT NULL DEFAULT 0 COMMENT '阵法等级',
  `planting` BIGINT NULL DEFAULT 0 COMMENT '是否种植中（0/1，推断）',
  `plant_seed_id` BIGINT NULL DEFAULT 0 COMMENT '当前种植的种子 ID',
  `plant_start` VARCHAR(32) NULL DEFAULT ('') COMMENT '种植开始时间',
  `harvest_settlement` VARCHAR(32) NULL DEFAULT ('') COMMENT '收获结算 JSON',
  `plant_finish` VARCHAR(32) NULL DEFAULT ('') COMMENT '预计成熟时间',
  `plant_slots` VARCHAR(32) NULL DEFAULT ('') COMMENT '多地块种植状态 JSON',
  `plot_count` BIGINT NULL DEFAULT 3 COMMENT '地块数',
  `intrude_date` VARCHAR(32) NULL DEFAULT ('') COMMENT '最近被入侵日期',
  `intrude_count` BIGINT NULL DEFAULT 0 COMMENT '当日被入侵次数',
  `infiltrate_date` VARCHAR(32) NULL DEFAULT ('') COMMENT '最近潜入日期',
  `infiltrate_active_count` BIGINT NULL DEFAULT 0 COMMENT '当日主动潜入次数（推断）',
  `infiltrate_random_count` BIGINT NULL DEFAULT 0 COMMENT '当日随机潜入次数（推断）',
  `patrol_date` VARCHAR(32) NULL DEFAULT ('') COMMENT '最近巡逻日期',
  `patrol_count` BIGINT NULL DEFAULT 0 COMMENT '当日巡逻次数',
  `patrol_guard` BIGINT NULL DEFAULT 0 COMMENT '巡逻守卫数',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='用户洞府状态投影（位置、阵法、种植、巡逻、潜入计数）';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `dufang_player_operation_receipts` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `event_type` VARCHAR(191) NOT NULL COMMENT '事件类型',
  `payload_json` TEXT NOT NULL COMMENT '事件内容 JSON',
  `created_at` TEXT NOT NULL COMMENT '创建时间（应用层写入）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`, `event_type`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='player.db 侧赌坊事件处理回执';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `dufang_share_player_receipts` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '分红操作 ID',
  `target_id` VARCHAR(191) NOT NULL COMMENT '目标玩家 QQ',
  `source_id` TEXT NOT NULL COMMENT '事件来源 ID',
  `event_type` TEXT NOT NULL COMMENT '事件类型',
  `amount` BIGINT NOT NULL COMMENT '入账金额',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`, `target_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家侧分红入账回执';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `dufang_sharing_preferences` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `enabled_at` TEXT NOT NULL COMMENT '开启分享的时间（推断：存在记录即开启）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家分红分享开关';

-- 定义: compatibility/legacy_dungeon_reset.py:160
CREATE TABLE IF NOT EXISTS `dungeon_global_state` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `dungeon_id` TEXT NULL COMMENT '秘境 ID',
  `dungeon_name` TEXT NULL COMMENT '秘境名',
  `date` TEXT NULL COMMENT '日期',
  `total_layers` BIGINT NOT NULL DEFAULT 0 COMMENT '总层数',
  `dungeon_type` VARCHAR(32) NOT NULL DEFAULT 'explore' COMMENT '秘境类型',
  `description` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '描述',
  `reset_generation` BIGINT NOT NULL DEFAULT 0 COMMENT '最近一次重置的代际号',
  `reset_operation_id` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '最近一次重置的回执 ID',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='当前秘境全局状态';

-- 定义: compatibility/legacy_dungeon_reset.py:174
CREATE TABLE IF NOT EXISTS `dungeon_reset_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `business_date` VARCHAR(191) NOT NULL COMMENT '业务日期',
  `generation` BIGINT NOT NULL COMMENT '重置代际号',
  `source` TEXT NOT NULL COMMENT '触发来源（默认 `legacy`）',
  `dungeon_snapshot` TEXT NOT NULL COMMENT '新秘境快照 JSON',
  `result_json` LONGTEXT NOT NULL COMMENT '结果 JSON',
  `status` TEXT NOT NULL COMMENT '状态',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='秘境重置批处理回执';

-- 定义: compatibility/legacy_dungeon_session.py:35
CREATE TABLE IF NOT EXISTS `dungeon_session_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` LONGTEXT NOT NULL COMMENT '请求快照',
  `result_status` TEXT NOT NULL COMMENT '回执状态',
  `dungeon_status` TEXT NOT NULL COMMENT '会话后秘境状态',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='秘境会话回执';

-- 定义: compatibility/legacy_dungeon_team_transactions.py:155
CREATE TABLE IF NOT EXISTS `dungeon_team_exit_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '[auto] 请求快照（JSON）',
  `result_json` LONGTEXT NOT NULL DEFAULT ('{}') COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='秘境退队回执';

-- 定义: compatibility/legacy_dungeon_team_transactions.py:114
CREATE TABLE IF NOT EXISTS `dungeon_team_invites` (
  `invite_id` VARCHAR(191) NOT NULL COMMENT '邀请 ID',
  `team_id` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '目标队伍',
  `inviter_id` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '邀请人',
  `invitee_id` VARCHAR(191) NOT NULL DEFAULT ('') COMMENT '被邀请人',
  `group_id` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '群号',
  `expires_at` DOUBLE NOT NULL DEFAULT 0 COMMENT '过期时间（Unix 秒）',
  `consumed_at` DATETIME(6) NULL DEFAULT NULL COMMENT '被接受/拒绝时间，NULL 表示未处理',
  `status` VARCHAR(191) NOT NULL DEFAULT 'pending' COMMENT '邀请状态',
  `created_at` DOUBLE NOT NULL DEFAULT 0 COMMENT '创建时间（Unix 秒）',
  `resolved_operation_id` TEXT NULL DEFAULT NULL COMMENT '处理该邀请的回执 ID',
  `bot_id` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '发出通知的机器人 ID',
  `source_message_id` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '触发邀请的消息 ID',
  `notification_scene` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '通知场景',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`invite_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='秘境组队邀请';

-- 定义: features/dungeon/migrations.py:150
CREATE TABLE IF NOT EXISTS `dungeon_team_members` (
  `team_id` VARCHAR(191) NOT NULL COMMENT '队伍 ID（取自 `teams.user_id`）',
  `member_id` VARCHAR(191) NOT NULL COMMENT '成员 ID',
  `version` BIGINT NOT NULL DEFAULT 0 COMMENT '来源队伍行的 `version`',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`team_id`, `member_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='队伍成员索引投影';

-- 定义: compatibility/legacy_dungeon_team_transactions.py:99
CREATE TABLE IF NOT EXISTS `dungeon_team_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '请求快照',
  `result_status` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '回执状态',
  `team_id` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '目标队伍',
  `result_json` LONGTEXT NOT NULL DEFAULT ('{}') COMMENT '结果 JSON',
  `action` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '操作类型',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='秘境组队操作回执';

-- 定义: features/game_events/migrations.py:14
CREATE TABLE IF NOT EXISTS `game_event_statistics_events` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '事件 ID',
  `event_key` VARCHAR(191) NOT NULL COMMENT '统计项键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `increment` BIGINT NOT NULL COMMENT '累加值',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`event_id`, `event_key`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='游戏事件统计幂等日志';

-- 定义: features/impart_pk/settlement_state.py:11
CREATE TABLE IF NOT EXISTS `impart_pk_daily` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `pk_num` BIGINT NOT NULL DEFAULT 7 COMMENT '[auto] pk_num（NOT NULL）',
  `impart_num` BIGINT NOT NULL DEFAULT 10 COMMENT '[auto] impart_num（NOT NULL）',
  `exp_used` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] exp_used（NOT NULL）',
  `exp_count` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] 计数',
  `exp_load` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] exp_load（NOT NULL）',
  `exp_gain` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] exp_gain（NOT NULL）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='[auto] [TODO] impart_pk_daily 用途待补充';

-- 定义: features/impart_pk/migrations.py:105
CREATE TABLE IF NOT EXISTS `impart_pk_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`version`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='虚神界功能迁移标记';

-- 定义: features/impart_pk/migrations.py:40
CREATE TABLE IF NOT EXISTS `impart_pk_state` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `pk_num` BIGINT NOT NULL DEFAULT 7 COMMENT '剩余 PK 次数（初始 7）',
  `win_num` BIGINT NOT NULL DEFAULT 0 COMMENT '胜场',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家虚神界 PK 次数与胜场';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `impart_project_join_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` LONGTEXT NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='投影加入回执';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `impart_project_members` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `joined_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '加入时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='虚神界投影成员';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `impart_project_meta` (
  `meta_key` VARCHAR(191) NOT NULL COMMENT '元数据键',
  `meta_value` DECIMAL(65,0) NOT NULL COMMENT '元数据值',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`meta_key`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='虚神界投影元数据';

-- 定义: features/map/migrations.py:129
CREATE TABLE IF NOT EXISTS `map_combat_plan_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `task_id` TEXT NOT NULL COMMENT '战斗任务 ID',
  `payload` LONGTEXT NOT NULL COMMENT '请求摘要 JSON（代码中传入的是 snapshot，推断两者同值）',
  `snapshot` TEXT NOT NULL COMMENT '战斗快照 JSON',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='地图战斗计划回执';

-- 定义: compatibility/legacy_map_transactions.py:1172
CREATE TABLE IF NOT EXISTS `map_combat_settlement` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `snapshot` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '战斗快照 JSON',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='用户地图战斗结算快照';

-- 定义: compatibility/legacy_map_transactions.py:592
CREATE TABLE IF NOT EXISTS `map_cooldown` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `gather_cd_until` TEXT NULL DEFAULT NULL COMMENT '采集冷却截止时间',
  `combat_cd_until` TEXT NULL DEFAULT NULL COMMENT '战斗冷却截止时间',
  `explore_start_cd_until` DECIMAL(65,0) NULL DEFAULT NULL COMMENT '探索开始冷却截止时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='地图采集/探索/战斗冷却截止时间';

-- 定义: features/map/migrations.py:139
CREATE TABLE IF NOT EXISTS `map_daily_limit` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `date` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '业务日期',
  `gather_count` BIGINT NULL DEFAULT 0 COMMENT '当日采集次数',
  `combat_count` BIGINT NULL DEFAULT 0 COMMENT '当日战斗次数',
  `explore_count` BIGINT NULL DEFAULT 0 COMMENT '当日探索次数',
  `resource_total_count` BIGINT NULL DEFAULT 0 COMMENT '当日资源累计',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='用户每日采集/战斗/探索次数限制';

-- 定义: compatibility/legacy_map_transactions.py:1700
CREATE TABLE IF NOT EXISTS `map_dao_battle_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='地图道童切磋回执（推断）';

-- 定义: features/map/migrations.py:55
CREATE TABLE IF NOT EXISTS `map_explore_status` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `running` BIGINT NOT NULL DEFAULT 0 COMMENT '是否探索中（0/1）',
  `node_type` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '探索节点类型',
  `node_name` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '探索节点名',
  `start_time` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '开始时间',
  `duration_min` BIGINT NOT NULL DEFAULT 0 COMMENT '已持续分钟数（推断）',
  `settlement` LONGTEXT NOT NULL DEFAULT ('') COMMENT '结算快照 JSON',
  `max_duration_min` BIGINT NOT NULL DEFAULT 0 COMMENT '最长探索时长（分钟）',
  `interval_min` BIGINT NOT NULL DEFAULT 0 COMMENT '结算间隔（分钟）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='用户探索进行状态';

-- 定义: compatibility/legacy_map_transactions.py:225
CREATE TABLE IF NOT EXISTS `map_home_return_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `realm` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '[auto] realm（NOT NULL）',
  `heaven` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '[auto] heaven（NOT NULL）',
  `node_id` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '[auto] node 标识',
  `node_name` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '[auto] node_name（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='回城回执';

-- 定义: compatibility/legacy_map_transactions.py:578
CREATE TABLE IF NOT EXISTS `map_interactive_actions` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `action_id` VARCHAR(191) NOT NULL UNIQUE COMMENT '动作 ID',
  `action_type` TEXT NOT NULL COMMENT '动作类型（如采集；推断）',
  `status` TEXT NOT NULL COMMENT '`active` / `expired` / 结算状态',
  `state_json` TEXT NOT NULL COMMENT '动作状态 JSON',
  `settlement_json` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '结算结果 JSON，未结算为空',
  `ready_at` TEXT NOT NULL COMMENT '可结算时间',
  `expires_at` DECIMAL(65,0) NOT NULL COMMENT '过期时间',
  `cooldown_seconds` BIGINT NOT NULL COMMENT '结算后的冷却秒数',
  `updated_at` TEXT NOT NULL COMMENT '更新时间（也用于写入冷却截止，推断）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='用户当前进行中的地图互动动作';

-- 定义: compatibility/legacy_map_transactions.py:586
CREATE TABLE IF NOT EXISTS `map_interactive_terminal_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `action_json` LONGTEXT NOT NULL DEFAULT ('{}') COMMENT '[auto] action_json（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='地图互动动作结算回执';

-- 定义: features/map/migrations.py:163
CREATE TABLE IF NOT EXISTS `map_mission` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `date` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '任务日期',
  `mission_type` TEXT NULL COMMENT '任务类型',
  `target` BIGINT NULL DEFAULT 0 COMMENT '目标数量',
  `claimed` BIGINT NULL DEFAULT 0 COMMENT '是否已领取（0/1）',
  `settlement` LONGTEXT NULL DEFAULT ('') COMMENT '结算快照 JSON',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='用户当日地图任务进度';

-- 定义: features/map/migrations.py:150
CREATE TABLE IF NOT EXISTS `map_status` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `realm` VARCHAR(191) NULL DEFAULT ('') COMMENT '当前境界',
  `heaven` VARCHAR(191) NULL DEFAULT ('') COMMENT '当前天',
  `node_id` VARCHAR(191) NULL DEFAULT ('') COMMENT '当前节点 ID',
  `visited_nodes` LONGTEXT NULL DEFAULT ('[]') COMMENT '已访问节点 JSON 数组',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='用户当前地图位置与已访问节点';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `mentor` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '师傅',
  `mentor_id` TEXT NULL COMMENT '推断：师傅 QQ 号，可能用于历史记录',
  `apprentice_ids` TEXT NULL COMMENT '徒弟列表 JSON',
  `bind_time` TEXT NULL COMMENT '[auto] bind_time',
  `breakthrough_reward_count` BIGINT NULL COMMENT '已发突破奖励次数',
  `mentor_history` TEXT NULL COMMENT '[auto] mentor_history',
  `mentor_cd_until` TEXT NULL COMMENT '[auto] mentor_cd_until',
  `apprentice_cd_until` TEXT NULL COMMENT '[auto] apprentice_cd_until',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='师徒关系（师傅视角）';

-- 定义: features/buff/transaction_service.py:1291
CREATE TABLE IF NOT EXISTS `mentor_applications` (
  `invite_id` VARCHAR(153) NOT NULL COMMENT '[auto] invite 标识',
  `mentor_id` VARCHAR(153) NOT NULL COMMENT '[auto] mentor 标识',
  `apprentice_id` VARCHAR(153) NOT NULL COMMENT '[auto] apprentice 标识',
  `status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `created_at` DOUBLE NOT NULL COMMENT '[auto] 创建时间',
  `expires_at` DOUBLE NOT NULL COMMENT '[auto] expires_at（NOT NULL）',
  `resolved_at` DOUBLE NULL COMMENT '[auto] resolved_at',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`invite_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='拜师申请';

-- 定义: features/buff/transaction_service.py:2329
CREATE TABLE IF NOT EXISTS `mix_elixir_info` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `收取时间` TEXT NULL COMMENT '[auto] 收取时间',
  `收取等级` TEXT NULL COMMENT '[auto] 收取等级',
  `灵田数量` TEXT NULL COMMENT '[auto] 灵田数量',
  `药材速度` TEXT NULL COMMENT '[auto] 药材速度',
  `灵田傀儡` TEXT NULL COMMENT '[auto] 灵田傀儡',
  `丹药控火` TEXT NULL COMMENT '[auto] 丹药控火',
  `丹药耐药性` TEXT NULL COMMENT '[auto] 丹药耐药性',
  `炼丹记录` TEXT NULL COMMENT '[auto] 炼丹记录',
  `炼丹经验` TEXT NULL COMMENT '[auto] 炼丹经验',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='[auto] [TODO] mix_elixir_info 用途待补充';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `natal_awaken_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `max_slots` BIGINT NOT NULL COMMENT '随机选择槽位上限',
  `choice_seed` BIGINT NOT NULL COMMENT '随机种子',
  `form` BIGINT NOT NULL COMMENT '觉醒形态',
  `name` TEXT NOT NULL COMMENT '法宝名',
  `effect_type` BIGINT NOT NULL COMMENT '效果类型',
  `base_value` DOUBLE NOT NULL COMMENT '效果基础值',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='本命法宝觉醒回执';

-- 定义: features/natal_treasure/transaction_service.py:82
CREATE TABLE IF NOT EXISTS `natal_treasure` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `form` BIGINT NULL COMMENT '[auto] form',
  `name` TEXT NULL COMMENT '[auto] name',
  `level` BIGINT NULL COMMENT '[auto] 等级',
  `exp` DECIMAL(65,0) NULL COMMENT '[auto] 经验值',
  `max_exp` DECIMAL(65,0) NULL COMMENT '[auto] 经验值',
  `effect1_type` BIGINT NULL COMMENT '[auto] effect1_type',
  `effect1_base_value` DOUBLE NULL COMMENT '[auto] effect1_base_value',
  `effect1_level` BIGINT NULL COMMENT '[auto] 等级',
  `effect2_type` BIGINT NULL COMMENT '[auto] effect2_type',
  `effect2_base_value` DOUBLE NULL COMMENT '[auto] effect2_base_value',
  `effect2_level` BIGINT NULL COMMENT '[auto] 等级',
  `effect3_type` BIGINT NULL COMMENT '[auto] effect3_type',
  `effect3_base_value` DOUBLE NULL COMMENT '[auto] effect3_base_value',
  `effect3_level` BIGINT NULL COMMENT '[auto] 等级',
  `fate_revive_count` BIGINT NULL COMMENT '[auto] 计数',
  `immortal_revive_count` BIGINT NULL COMMENT '[auto] 计数',
  `invincible_gain_count` BIGINT NULL COMMENT '[auto] 计数',
  `nirvana_revive_count` BIGINT NULL COMMENT '[auto] 计数',
  `soul_return_revive_count` BIGINT NULL COMMENT '[auto] 计数',
  `charge_status` BIGINT NULL COMMENT '[auto] 状态机当前状态',
  `soul_summon_count` TEXT NULL COMMENT '[auto] 计数',
  `enlightenment_count` TEXT NULL COMMENT '[auto] 计数',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='[auto] [TODO] natal_treasure 用途待补充';

-- 定义: features/natal_treasure/migrations.py:80
CREATE TABLE IF NOT EXISTS `natal_treasure_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`version`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='本命法宝功能迁移标记';

-- 定义: infrastructure/database/ledger.py:117
CREATE TABLE IF NOT EXISTS `operation_audit` (
  `audit_id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '[auto] audit 标识',
  `operation_id` TEXT NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `action` TEXT NOT NULL COMMENT '[auto] action（NOT NULL）',
  `status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `before_json` LONGTEXT NOT NULL DEFAULT ('{}') COMMENT '[auto] before_json（NOT NULL）',
  `after_json` LONGTEXT NOT NULL DEFAULT ('{}') COMMENT '[auto] after_json（NOT NULL）',
  `consumed_json` LONGTEXT NOT NULL DEFAULT ('{}') COMMENT '[auto] consumed_json（NOT NULL）',
  `granted_json` LONGTEXT NOT NULL DEFAULT ('{}') COMMENT '[auto] granted_json（NOT NULL）',
  `category` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '[auto] category（NOT NULL）',
  `occurred_at` TEXT NOT NULL COMMENT '[auto] occurred_at（NOT NULL）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`audit_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='操作审计流水';

-- 定义: infrastructure/database/ledger.py:103
CREATE TABLE IF NOT EXISTS `operation_ledger` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作幂等键',
  `action` VARCHAR(191) NOT NULL COMMENT '动作名；同一操作的不同动作各一行',
  `request_hash` TEXT NOT NULL COMMENT '请求哈希，重放时比对',
  `status` TEXT NOT NULL COMMENT 'started / applied / rejected / failed / needs_reconcile',
  `result_json` LONGTEXT NULL COMMENT '已完成时的结果快照',
  `created_at` TEXT NOT NULL COMMENT '时间',
  `updated_at` TEXT NOT NULL COMMENT '时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`, `action`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='幂等台账';

-- 定义: features/buff/migrations.py:40
CREATE TABLE IF NOT EXISTS `partner` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `partner_id` TEXT NULL COMMENT '道侣 QQ 号',
  `affection` BIGINT NULL COMMENT '[auto] affection',
  `bind_time` TEXT NULL COMMENT '绑定时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='道侣关系';

-- 定义: features/buff/migrations.py:67
CREATE TABLE IF NOT EXISTS `partner_cultivation_invites` (
  `invite_id` VARCHAR(191) NOT NULL COMMENT '邀请编号',
  `inviter_id` VARCHAR(191) NOT NULL COMMENT '发起方/目标',
  `target_id` VARCHAR(191) NOT NULL COMMENT '发起方/目标',
  `count` BIGINT NOT NULL COMMENT '邀请的双修次数',
  `status` TEXT NOT NULL COMMENT '邀请状态（待处理/接受/拒绝/过期，推断）',
  `created_at` DOUBLE NOT NULL COMMENT '创建与过期时间（Unix 秒，推断）',
  `expires_at` DOUBLE NOT NULL COMMENT '创建与过期时间（Unix 秒，推断）',
  `resolved_at` DOUBLE NULL COMMENT '处理时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`invite_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='双修邀请';

-- 定义: features/buff/presentation/two_exp_cd.py:33
CREATE TABLE IF NOT EXISTS `partner_two_exp_usage` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `used_count` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] 计数',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 最后更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='双修经验次数计数';

-- 定义: features/past_life/migrations.py:16
CREATE TABLE IF NOT EXISTS `past_life` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `state` BIGINT NULL DEFAULT NULL COMMENT '[auto] state',
  `stage` BIGINT NULL DEFAULT NULL COMMENT '[auto] stage',
  `revision` BIGINT NULL DEFAULT NULL COMMENT '[auto] revision',
  `alloc` TEXT NULL DEFAULT NULL COMMENT '[auto] alloc',
  `accumulated` TEXT NULL DEFAULT NULL COMMENT '[auto] accumulated',
  `talent` TEXT NULL DEFAULT NULL COMMENT '[auto] talent',
  `birth_scenario` TEXT NULL DEFAULT NULL COMMENT '[auto] birth_scenario',
  `total_score` BIGINT NULL DEFAULT NULL COMMENT '[auto] total_score',
  `score_breakdown` DECIMAL(65,0) NULL DEFAULT NULL COMMENT '[auto] score_breakdown',
  `event_indices` TEXT NULL DEFAULT NULL COMMENT '[auto] event_indices',
  `event_snapshots` TEXT NULL DEFAULT NULL COMMENT '[auto] event_snapshots',
  `early_death_rolls` TEXT NULL DEFAULT NULL COMMENT '[auto] early_death_rolls',
  `history` TEXT NULL DEFAULT NULL COMMENT '[auto] history',
  `last_run_time` TEXT NULL DEFAULT NULL COMMENT '[auto] last_run_time',
  `total_runs` BIGINT NULL DEFAULT NULL COMMENT '[auto] total_runs',
  `best_ending` TEXT NULL DEFAULT NULL COMMENT '[auto] best_ending',
  `best_score` BIGINT NULL DEFAULT NULL COMMENT '[auto] best_score',
  `endings_log` TEXT NULL DEFAULT NULL COMMENT '[auto] endings_log',
  `achievement_points` BIGINT NULL DEFAULT NULL COMMENT '[auto] achievement_points',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='前世数据';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `pet_active_switch_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `active_uid` TEXT NOT NULL COMMENT '[auto] active_uid（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='出战宠物切换回执';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `pet_fusion_breakthrough_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NULL COMMENT '[auto] 请求快照（JSON）',
  `stars` BIGINT NULL COMMENT '[auto] stars',
  `exp` DECIMAL(65,0) NULL COMMENT '[auto] 经验值',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='宠物融合/突破回执';

-- 定义: compatibility/legacy_pet_transactions.py:193
CREATE TABLE IF NOT EXISTS `pet_skill_replace_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `skill_id` TEXT NOT NULL COMMENT '[auto] skill 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='宠物技能替换回执';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `pet_travel_start_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='宠物游历开始回执';

-- 定义: compatibility/legacy_back_accessory_package.py:58
CREATE TABLE IF NOT EXISTS `player_accessory` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `equipped` TEXT NULL COMMENT '已装备饰品 JSON（推断）',
  `bag` TEXT NULL COMMENT '饰品背包 JSON（推断）',
  `preset_1` TEXT NULL COMMENT '[auto] preset_1',
  `preset_2` TEXT NULL COMMENT '[auto] preset_2',
  `preset_3` TEXT NULL COMMENT '[auto] preset_3',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家饰品栏与饰品背包';

-- 定义: compatibility/legacy_dungeon_reset.py:166
CREATE TABLE IF NOT EXISTS `player_dungeon_status` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `dungeon_id` TEXT NULL COMMENT '秘境 ID',
  `dungeon_name` TEXT NULL COMMENT '秘境名',
  `dungeon_status` TEXT NULL COMMENT '状态',
  `current_layer` BIGINT NULL COMMENT '当前层',
  `total_layers` BIGINT NULL COMMENT '总层数',
  `last_reset_date` TEXT NULL COMMENT '最近重置日期',
  `reset_generation` BIGINT NOT NULL DEFAULT 0 COMMENT '最近应用的重置代际号',
  `reset_operation_id` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '最近应用的重置回执 ID',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家秘境进度';

-- 定义: features/pet/storage.py:333
CREATE TABLE IF NOT EXISTS `player_pet` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `active_uid` TEXT NULL COMMENT '[auto] active_uid',
  `egg_pity_count` TEXT NULL COMMENT '[auto] 计数',
  `egg_pity_no_mythic_count` TEXT NULL COMMENT '[auto] 计数',
  `travel` TEXT NULL COMMENT '[auto] travel',
  `active` TEXT NULL COMMENT '[auto] active',
  `bag` TEXT NULL COMMENT '[auto] bag',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='[auto] [TODO] player_pet 用途待补充';

-- 定义: features/pet/storage.py:340
CREATE TABLE IF NOT EXISTS `player_pet_item` (
  `id` VARCHAR(191) NOT NULL COMMENT '[auto] 主键',
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `uid` VARCHAR(191) NOT NULL COMMENT '[auto] uid（NOT NULL）',
  `is_active` BIGINT NULL DEFAULT 0 COMMENT '[auto] 布尔标记',
  `pet_id` TEXT NULL DEFAULT NULL COMMENT '[auto] pet 标识',
  `stars` BIGINT NULL DEFAULT 1 COMMENT '[auto] stars',
  `exp` DECIMAL(65,0) NULL DEFAULT 0 COMMENT '[auto] 经验值',
  `total_exp` DECIMAL(65,0) NULL DEFAULT 0 COMMENT '[auto] 经验值',
  `skill_id` TEXT NULL DEFAULT NULL COMMENT '[auto] skill 标识',
  `created_at` BIGINT NULL DEFAULT 0 COMMENT '[auto] 创建时间',
  `updated_at` BIGINT NULL DEFAULT 0 COMMENT '[auto] 最后更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='[auto] [TODO] player_pet_item 用途待补充';

-- 定义: features/lunhui/transaction_service.py:487
CREATE TABLE IF NOT EXISTS `reincarnation_memory` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `main_buff` BIGINT NULL COMMENT '[auto] main_buff',
  `sub_buff` BIGINT NULL COMMENT '[auto] sub_buff',
  `sec_buff` BIGINT NULL COMMENT '[auto] sec_buff',
  `effect1_buff` BIGINT NULL COMMENT '[auto] effect1_buff',
  `effect2_buff` BIGINT NULL COMMENT '[auto] effect2_buff',
  `memory_level` TEXT NULL COMMENT '[auto] 等级',
  `retrieved_main` BIGINT NULL COMMENT '[auto] retrieved_main',
  `retrieved_sub` BIGINT NULL COMMENT '[auto] retrieved_sub',
  `retrieved_sec` BIGINT NULL COMMENT '[auto] retrieved_sec',
  `retrieved_effect1` BIGINT NULL COMMENT '[auto] retrieved_effect1',
  `retrieved_effect2` BIGINT NULL COMMENT '[auto] retrieved_effect2',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='[auto] [TODO] reincarnation_memory 用途待补充';

-- 定义: features/rift/migrations.py:18
CREATE TABLE IF NOT EXISTS `rift` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `explore_count` BIGINT NULL DEFAULT 0 COMMENT '累计探索次数',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家秘境探索次数';

-- 定义: infrastructure/database/migrations.py:39
CREATE TABLE IF NOT EXISTS `schema_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '如 `base.001`、`arena.011`、`legacy.dufang.003`',
  `name` TEXT NOT NULL COMMENT '[auto] name（NOT NULL）',
  `checksum` TEXT NOT NULL COMMENT '[auto] checksum（NOT NULL）',
  `applied_at` TEXT NOT NULL COMMENT '[auto] applied_at（NOT NULL）',
  `duration_ms` BIGINT NOT NULL COMMENT '[auto] duration_ms（NOT NULL）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`version`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='迁移版本记录';

-- 定义: features/sect_fairyland/migrations.py:19
CREATE TABLE IF NOT EXISTS `sect_fairyland_claim_days` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `sect_id` VARCHAR(191) NOT NULL COMMENT '[auto] sect 标识',
  `claim_day` TEXT NOT NULL COMMENT '[auto] claim_day（NOT NULL）',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 最后更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`, `sect_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='仙府领取天数';

-- 定义: compatibility/legacy_sect_fairyland_claim.py:44
CREATE TABLE IF NOT EXISTS `sect_fairyland_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '此处 `sect_id` 为 TEXT',
  `sect_id` TEXT NOT NULL COMMENT '[auto] sect 标识',
  `claim_day` TEXT NOT NULL COMMENT '领取日',
  `level` BIGINT NOT NULL COMMENT '仙府等级',
  `minutes` BIGINT NOT NULL COMMENT '累计分钟',
  `detail_json` TEXT NOT NULL COMMENT '[auto] detail_json（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='仙府领取回执';

-- 定义: compatibility/legacy_spirit_vein_lifecycle.py:58
CREATE TABLE IF NOT EXISTS `spirit_vein_lifecycle_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` LONGTEXT NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='灵脉事件生命周期回执';

-- 定义: compatibility/legacy_demon_attack_settlement.py:88
CREATE TABLE IF NOT EXISTS `statistics` (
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
  `突破次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 突破次数',
  `突破成功` BIGINT NULL DEFAULT 0 COMMENT '[auto] 突破成功',
  `突破失败` BIGINT NULL DEFAULT 0 COMMENT '[auto] 突破失败',
  `突破损失修为` BIGINT NULL DEFAULT 0 COMMENT '[auto] 突破损失修为',
  `师父突破返修` BIGINT NULL DEFAULT 0 COMMENT '[auto] 师父突破返修',
  `徒弟突破回馈` BIGINT NULL DEFAULT 0 COMMENT '[auto] 徒弟突破回馈',
  `虚神界闭关时长` BIGINT NULL DEFAULT 0 COMMENT '[auto] 虚神界闭关时长',
  `虚神界闭关修为` BIGINT NULL DEFAULT 0 COMMENT '[auto] 虚神界闭关修为',
  `虚神界闭关祝福时长` BIGINT NULL DEFAULT 0 COMMENT '[auto] 虚神界闭关祝福时长',
  `虚神界闭关次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 虚神界闭关次数',
  `前尘往事次数` BIGINT NULL DEFAULT 0 COMMENT '[auto] 前尘往事次数',
  `自废修为次数` BIGINT NULL COMMENT '[auto] 自废修为次数',
  `轮回次数` BIGINT NULL COMMENT '[auto] 轮回次数',
  `普通轮回次数` BIGINT NULL COMMENT '[auto] 普通轮回次数',
  `无限轮回次数` BIGINT NULL COMMENT '[auto] 无限轮回次数',
  `回忆前世次数` BIGINT NULL COMMENT '[auto] 回忆前世次数',
  `回忆前世主功法` BIGINT NULL COMMENT '[auto] 回忆前世主功法',
  `回忆前世辅修` BIGINT NULL COMMENT '[auto] 回忆前世辅修',
  `回忆前世神通` BIGINT NULL COMMENT '[auto] 回忆前世神通',
  `回忆前世身法` BIGINT NULL COMMENT '[auto] 回忆前世身法',
  `回忆前世瞳术` BIGINT NULL COMMENT '[auto] 回忆前世瞳术',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家统计宽表（中文列名）';

-- 定义: features/buff/migrations.py:52
CREATE TABLE IF NOT EXISTS `status` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `two_exp_protect` DECIMAL(65,0) NULL COMMENT '[auto] two_exp_protect',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家状态标记';

-- 定义: compatibility/legacy_task_transactions.py:405
CREATE TABLE IF NOT EXISTS `task_progress_event_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` LONGTEXT NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='任务进度事件回执';

-- 定义: features/tasks/migrations.py:89
CREATE TABLE IF NOT EXISTS `task_reward_claim_player_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `prepared_json` TEXT NOT NULL COMMENT '[auto] prepared_json（NOT NULL）',
  `status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `result_status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `result_json` LONGTEXT NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 最后更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='任务奖励领取 player 侧回执';

-- 定义: features/tasks/migrations.py:96
CREATE TABLE IF NOT EXISTS `task_reward_claim_reservations` (
  `user_id` VARCHAR(153) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `cycle` VARCHAR(153) NOT NULL COMMENT '[auto] cycle（NOT NULL）',
  `period` VARCHAR(153) NOT NULL COMMENT '[auto] period（NOT NULL）',
  `task_key` VARCHAR(153) NOT NULL COMMENT '[auto] task_key（NOT NULL）',
  `operation_id` VARCHAR(153) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`, `cycle`, `period`, `task_key`),
  UNIQUE KEY `uk_rowid` (`rowid`),
  UNIQUE KEY `uk_operation_id_cycle_task_key` (`operation_id`, `cycle`, `task_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='任务奖励领取预留';

-- 定义: compatibility/legacy_dungeon_team_transactions.py:142
CREATE TABLE IF NOT EXISTS `team_cd` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `join_cd_until` VARCHAR(32) NULL DEFAULT ('') COMMENT '入队冷却截止时间',
  `had_first_join` BIGINT NULL DEFAULT 0 COMMENT '是否已加入过队伍（首次免冷却，推断）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家入队冷却';

-- 定义: compatibility/legacy_dungeon_team_transactions.py:82
CREATE TABLE IF NOT EXISTS `teams` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `team_id` TEXT NULL DEFAULT NULL COMMENT '队伍 ID',
  `team_name` TEXT NULL DEFAULT NULL COMMENT '队伍名',
  `group_id` TEXT NULL DEFAULT NULL COMMENT '群号',
  `leader` VARCHAR(191) NULL DEFAULT NULL COMMENT '队长 ID',
  `members` TEXT NULL DEFAULT NULL COMMENT '成员 ID JSON 数组',
  `create_time` TEXT NULL DEFAULT NULL COMMENT '创建时间',
  `max_members` BIGINT NULL DEFAULT 4 COMMENT '最大人数',
  `description` TEXT NULL DEFAULT NULL COMMENT '描述',
  `version` BIGINT NOT NULL DEFAULT 0 COMMENT '乐观锁版本',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='秘境队伍投影';

-- 定义: features/tianti/transaction_service.py:431
CREATE TABLE IF NOT EXISTS `tianti_breakthrough_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `cultivation_rank` BIGINT NOT NULL COMMENT '突破时的境界排名值',
  `roll_success` BIGINT NOT NULL COMMENT '随机判定是否成功',
  `old_level` TEXT NOT NULL COMMENT '突破前等级',
  `new_level` TEXT NOT NULL COMMENT '突破后等级',
  `hp_cost` BIGINT NOT NULL COMMENT '消耗天梯血量',
  `new_hp` BIGINT NOT NULL COMMENT '突破后天梯血量',
  `success` BIGINT NOT NULL COMMENT '最终是否成功',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='天梯突破回执';

-- 定义: compatibility/legacy_sect_fairyland_claim.py:49
CREATE TABLE IF NOT EXISTS `tianti_info` (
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
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家天梯信息';

-- 定义: features/tianti/transaction_service.py:583
CREATE TABLE IF NOT EXISTS `tianti_qiaoxue_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `roll` BIGINT NOT NULL COMMENT '随机结果',
  `qiaoxue_json` TEXT NOT NULL COMMENT '开启的窍穴数据 JSON',
  `hp_cost` BIGINT NOT NULL COMMENT '消耗天梯血量',
  `new_hp` BIGINT NOT NULL COMMENT '开启后天梯血量',
  `opened_count` BIGINT NOT NULL COMMENT '开启后已开启窍穴数',
  `unlock_limit` BIGINT NOT NULL COMMENT '当前解锁上限',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='天梯窍穴回执';

-- 定义: features/tianti/transaction_service.py:162
CREATE TABLE IF NOT EXISTS `tianti_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `sect_level` BIGINT NOT NULL COMMENT '结算时的仙府等级（`sect_fairyland_level`）',
  `result_status` TEXT NOT NULL COMMENT '结算明细中的 status',
  `detail_json` TEXT NOT NULL COMMENT '结算明细 JSON',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='天梯收益结算回执';

-- 定义: features/title/repository.py:169
CREATE TABLE IF NOT EXISTS `title` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `unlocked` TEXT NULL COMMENT '已解锁称号 JSON',
  `equipped` TEXT NULL COMMENT '[auto] equipped',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家称号';

-- 定义: features/title/migrations.py:5
CREATE TABLE IF NOT EXISTS `title_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`version`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='title 领域迁移版本';

-- 定义: features/title/repository.py:176
CREATE TABLE IF NOT EXISTS `title_transaction_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `title_id` TEXT NOT NULL COMMENT '[auto] title 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='称号变更回执';

-- 定义: features/tower/transaction_service.py:120
CREATE TABLE IF NOT EXISTS `tower` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `current_floor` VARCHAR(32) NULL DEFAULT 0 COMMENT '当前层',
  `max_floor` VARCHAR(32) NULL DEFAULT 0 COMMENT '历史最高层',
  `score` DECIMAL(65,0) NULL DEFAULT 0 COMMENT '爬塔积分',
  `weekly_purchases` TEXT NULL DEFAULT NULL COMMENT '本周购买记录 JSON',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家爬塔进度与积分';

-- 定义: features/tower/transaction_service.py:129
CREATE TABLE IF NOT EXISTS `tower_state_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `kind` TEXT NOT NULL COMMENT '[auto] kind（NOT NULL）',
  `period_key` TEXT NOT NULL COMMENT '[auto] period_key（NOT NULL）',
  `snapshot` TEXT NOT NULL COMMENT '[auto] 状态快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='爬塔状态变更快照回执';

-- 定义: features/training/transaction_service.py:150
CREATE TABLE IF NOT EXISTS `training` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `progress` VARCHAR(32) NULL DEFAULT 0 COMMENT '当前修炼进度',
  `last_time` TEXT NULL DEFAULT NULL COMMENT '上次修炼时间',
  `points` VARCHAR(32) NULL DEFAULT 0 COMMENT '修炼点数',
  `completed` VARCHAR(32) NULL DEFAULT 0 COMMENT '已完成次数',
  `max_progress` VARCHAR(32) NULL DEFAULT 0 COMMENT '最大进度',
  `last_event` VARCHAR(32) NULL DEFAULT ('') COMMENT '最近事件',
  `weekly_purchases` TEXT NULL DEFAULT NULL COMMENT '每周购买记录 JSON',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='天梯修炼状态';

-- 定义: features/training/transaction_service.py:160
CREATE TABLE IF NOT EXISTS `training_state_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `kind` TEXT NOT NULL COMMENT '[auto] kind（NOT NULL）',
  `period_key` TEXT NOT NULL COMMENT '[auto] period_key（NOT NULL）',
  `snapshot` TEXT NOT NULL COMMENT '[auto] 状态快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='修炼状态变更回执';

-- 定义: features/dufang/migrations.py:69
CREATE TABLE IF NOT EXISTS `unseal_data` (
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
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家解封（开箱）统计';

-- 定义: features/boss/transaction_service.py:1278
CREATE TABLE IF NOT EXISTS `world_boss_daily_limit_reset_operations` (
  `business_date` VARCHAR(191) NOT NULL COMMENT '业务日期',
  `total` BIGINT NOT NULL COMMENT '目标玩家总数',
  `completed` BIGINT NOT NULL DEFAULT 0 COMMENT '已处理数',
  `changed` BIGINT NOT NULL DEFAULT 0 COMMENT '实际修改数',
  `skipped` BIGINT NOT NULL DEFAULT 0 COMMENT '跳过数',
  `status` VARCHAR(32) NOT NULL DEFAULT 'running' COMMENT '批处理状态',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`business_date`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='每日限额重置批处理回执';

-- 定义: features/boss/transaction_service.py:1285
CREATE TABLE IF NOT EXISTS `world_boss_daily_limit_reset_targets` (
  `business_date` VARCHAR(191) NOT NULL COMMENT '业务日期',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `status` VARCHAR(32) NOT NULL DEFAULT 'pending' COMMENT '处理状态',
  `previous_integral` DECIMAL(65,0) NULL COMMENT '重置前 `boss_limit.integral`',
  `previous_stone` DECIMAL(65,0) NULL COMMENT '重置前 `boss.boss_stone`',
  `previous_battle_count` BIGINT NULL COMMENT '重置前 `boss.boss_battle_count`',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`business_date`, `user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='每日限额重置目标明细';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `world_boss_full_refresh_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` LONGTEXT NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='世界 BOSS 全量刷新回执';

-- 定义: features/boss/transaction_service.py:709
CREATE TABLE IF NOT EXISTS `world_boss_manual_spawn_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` LONGTEXT NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='手动刷新 BOSS 回执';

-- 定义: features/boss/presentation/old_boss_info.py:41
CREATE TABLE IF NOT EXISTS `world_boss_state` (
  `state_key` VARCHAR(191) NOT NULL COMMENT '固定值 `global`',
  `bosses` TEXT NOT NULL COMMENT 'BOSS 列表 JSON（`old_boss_info.py` 中 `GLOBAL_BOSS_KEY` 对应数据）',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  `revision` BIGINT NOT NULL DEFAULT 0 COMMENT '乐观锁版本号',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`state_key`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='世界 BOSS 全局状态快照';

-- 定义: compatibility/legacy_demon_event_lifecycle.py:51
CREATE TABLE IF NOT EXISTS `world_event_state` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `active` TEXT NULL COMMENT '是否有进行中事件',
  `status` TEXT NULL COMMENT '事件状态',
  `event_id` TEXT NULL COMMENT '事件 ID',
  `event_type` TEXT NULL COMMENT '事件类型',
  `name` TEXT NULL COMMENT '事件名',
  `period` TEXT NULL COMMENT '事件周期键',
  `manual` TEXT NULL COMMENT '是否手动触发',
  `bosses` TEXT NULL COMMENT '事件 BOSS 列表 JSON',
  `participants` TEXT NULL COMMENT '参与者 JSON',
  `claimed` TEXT NULL COMMENT '已领取奖励记录 JSON',
  `started_at` TEXT NULL COMMENT '开始时间',
  `ends_at` TEXT NULL COMMENT '结束时间',
  `last_result` TEXT NULL COMMENT '最近一次结算结果 JSON',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家世界事件状态';

-- 定义: compatibility/legacy_base_xiangyuan.py:84
CREATE TABLE IF NOT EXISTS `xiangyuan_limit` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `send_count` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] 计数',
  `receive_count` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] 计数',
  `last_reset_date` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '[auto] last_reset_date（NOT NULL）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='仙缘每日发送/领取次数';

-- 定义: compatibility/legacy_task_transactions.py:393
CREATE TABLE IF NOT EXISTS `xiuxian_tasks` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `daily_period` TEXT NULL COMMENT '每日任务周期键',
  `daily_progress` TEXT NULL COMMENT '每日任务进度 JSON',
  `daily_claimed` TEXT NULL COMMENT '每日已领取记录 JSON',
  `weekly_period` TEXT NULL COMMENT '每周任务周期键',
  `weekly_progress` TEXT NULL COMMENT '每周任务进度 JSON',
  `weekly_claimed` TEXT NULL COMMENT '每周已领取记录 JSON',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='修仙任务进度';
