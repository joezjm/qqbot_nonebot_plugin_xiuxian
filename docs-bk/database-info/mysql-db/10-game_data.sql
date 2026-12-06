-- ==========================================================================
-- schema: game_data    来源: xiuxian.db
-- 用途: 主游戏库：玩家主表、宗门、背包、副本、战斗、经济、活动回执
-- ==========================================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
CREATE DATABASE IF NOT EXISTS `game_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE `game_data`;


-- 定义: compatibility/legacy_back_accessory_transaction.py:47
DROP TABLE IF EXISTS `accessory_transaction_operations`;
CREATE TABLE `accessory_transaction_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `action` TEXT NOT NULL COMMENT '操作类型，见上',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `result_json` JSON NOT NULL COMMENT '操作结果 JSON（变更后的饰品/预设状态）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='饰品升级/分解/词缀锁/快捷佩戴的幂等回执';

-- 定义: features/activity/migrations.py:32
DROP TABLE IF EXISTS `activity_boss_milestone_claim`;
CREATE TABLE `activity_boss_milestone_claim` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `milestone_key` VARCHAR(191) NOT NULL COMMENT '里程碑标识',
  `create_time` TEXT NULL DEFAULT '' COMMENT '领取时间',
  PRIMARY KEY (`activity_key`, `user_id`, `milestone_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='里程碑奖励领取记录';

-- 定义: features/activity_reward/migrations.py:392
DROP TABLE IF EXISTS `activity_boss_milestone_claim_operations`;
CREATE TABLE `activity_boss_milestone_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `request_json` JSON NOT NULL COMMENT '[auto] request_json（NOT NULL）',
  `result_json` JSON NOT NULL DEFAULT '{}' COMMENT '[auto] 业务结果快照（JSON）',
  `result_status` JSON NOT NULL DEFAULT 'started' COMMENT '[auto] 状态机当前状态',
  `status` TEXT NOT NULL DEFAULT 'started' COMMENT '[auto] 状态机当前状态',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='里程碑奖励领取回执';

-- 定义: features/activity_reward/migrations.py:399
DROP TABLE IF EXISTS `activity_boss_milestone_claim_reservations`;
CREATE TABLE `activity_boss_milestone_claim_reservations` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `milestone_key` VARCHAR(191) NOT NULL COMMENT '里程碑标识',
  `operation_id` VARCHAR(191) NOT NULL COMMENT '占用该里程碑的回执 ID',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`activity_key`, `user_id`, `milestone_key`),
  UNIQUE KEY `uk_operation_id_milestone_key` (`operation_id`, `milestone_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='里程碑奖励领取预留';

-- 定义: features/activity/migrations.py:33
DROP TABLE IF EXISTS `activity_boss_rank_claim`;
CREATE TABLE `activity_boss_rank_claim` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `tier_key` VARCHAR(191) NOT NULL COMMENT '奖励档位标识',
  `create_time` TEXT NULL DEFAULT '' COMMENT '领取时间',
  PRIMARY KEY (`activity_key`, `user_id`, `tier_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='BOSS 排名奖励领取记录';

-- 定义: features/activity_reward/migrations.py:575
DROP TABLE IF EXISTS `activity_boss_rank_claim_operations`;
CREATE TABLE `activity_boss_rank_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `request_json` JSON NOT NULL COMMENT '[auto] request_json（NOT NULL）',
  `result_json` JSON NOT NULL DEFAULT '{}' COMMENT '[auto] 业务结果快照（JSON）',
  `result_status` JSON NOT NULL DEFAULT 'started' COMMENT '[auto] 状态机当前状态',
  `status` TEXT NOT NULL DEFAULT 'started' COMMENT '[auto] 状态机当前状态',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='BOSS 排名奖励领取回执';

-- 定义: features/activity_reward/migrations.py:582
DROP TABLE IF EXISTS `activity_boss_rank_claim_reservations`;
CREATE TABLE `activity_boss_rank_claim_reservations` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `tier_key` VARCHAR(191) NOT NULL COMMENT '奖励档位',
  `operation_id` VARCHAR(191) NOT NULL COMMENT '占用该档位的回执 ID',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`activity_key`, `user_id`, `tier_key`),
  UNIQUE KEY `uk_operation_id_tier_key` (`operation_id`, `tier_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='BOSS 排名奖励领取预留';

-- 定义: features/activity/transaction_service.py:1311
DROP TABLE IF EXISTS `activity_boss_reward_claim_operations`;
CREATE TABLE `activity_boss_reward_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动 BOSS 奖励领取旧回执（现仅作导入源）';

-- 定义: features/activity/migrations.py:39
DROP TABLE IF EXISTS `activity_boss_settlement_operations`;
CREATE TABLE `activity_boss_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `damage` BIGINT NOT NULL COMMENT '本次伤害',
  `hp_left` BIGINT NOT NULL COMMENT '结算后 BOSS 剩余血量',
  `max_hp` BIGINT NOT NULL COMMENT 'BOSS 最大血量',
  `fight_count` BIGINT NOT NULL COMMENT '结算后玩家战斗次数',
  `inventory` BIGINT NULL COMMENT '结算后道具库存；旧行可为 NULL',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动 BOSS 战斗结算回执';

-- 定义: features/activity/transaction_service.py:1014
DROP TABLE IF EXISTS `activity_claim_all_operations`;
CREATE TABLE `activity_claim_all_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `status` TEXT NOT NULL COMMENT '整体状态',
  `result_json` JSON NOT NULL DEFAULT '' COMMENT '汇总结果',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='一键领取回执';

-- 定义: features/activity/transaction_service.py:1020
DROP TABLE IF EXISTS `activity_claim_all_steps`;
CREATE TABLE `activity_claim_all_steps` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '所属操作',
  `step_name` VARCHAR(191) NOT NULL COMMENT '步骤名',
  `ordinal` BIGINT NOT NULL COMMENT '步骤顺序',
  `status` TEXT NOT NULL DEFAULT 'pending' COMMENT '步骤状态',
  `attempts` BIGINT NOT NULL DEFAULT 0 COMMENT '尝试次数',
  `ok` BIGINT NULL COMMENT '是否成功',
  `result_text` JSON NOT NULL DEFAULT '' COMMENT '结果文本',
  `error_text` TEXT NOT NULL DEFAULT '' COMMENT '错误文本',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '更新时间',
  PRIMARY KEY (`operation_id`, `step_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='一键领取步骤明细';

-- 定义: features/activity/migrations.py:16
DROP TABLE IF EXISTS `activity_collect_claim`;
CREATE TABLE `activity_collect_claim` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `phrase` VARCHAR(191) NOT NULL COMMENT '已兑换短语',
  `count` BIGINT NOT NULL DEFAULT 0 COMMENT '兑换次数',
  `update_time` TEXT NULL DEFAULT '' COMMENT '更新时间',
  PRIMARY KEY (`activity_key`, `user_id`, `phrase`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='集字短语兑换记录';

-- 定义: features/activity/migrations.py:17
DROP TABLE IF EXISTS `activity_collect_drop_log`;
CREATE TABLE `activity_collect_drop_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '流水号',
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `event_key` TEXT NOT NULL COMMENT '触发掉落的事件标识',
  `word_char` TEXT NOT NULL COMMENT '掉落的字',
  `drop_date` VARCHAR(191) NULL DEFAULT '' COMMENT '掉落日期',
  `create_time` TEXT NULL DEFAULT '' COMMENT '创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='集字掉落流水';

-- 定义: features/activity/migrations.py:38
DROP TABLE IF EXISTS `activity_collect_exchange_operations`;
CREATE TABLE `activity_collect_exchange_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='集字兑换回执';

-- 定义: features/activity/migrations.py:15
DROP TABLE IF EXISTS `activity_collect_inventory`;
CREATE TABLE `activity_collect_inventory` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `word_char` VARCHAR(191) NOT NULL COMMENT '单个字',
  `count` BIGINT NOT NULL DEFAULT 0 COMMENT '持有数量',
  `update_time` TEXT NULL DEFAULT '' COMMENT '更新时间',
  PRIMARY KEY (`activity_key`, `user_id`, `word_char`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='集字活动单字库存';

-- 定义: features/activity/migrations.py:18
DROP TABLE IF EXISTS `activity_collect_pity_state`;
CREATE TABLE `activity_collect_pity_state` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `event_key` VARCHAR(191) NOT NULL COMMENT '事件标识',
  `miss_count` BIGINT NOT NULL DEFAULT 0 COMMENT '连续未命中次数（推断）',
  `update_time` TEXT NULL DEFAULT '' COMMENT '更新时间',
  PRIMARY KEY (`activity_key`, `user_id`, `event_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='集字保底状态';

-- 定义: features/activity/migrations.py:177
DROP TABLE IF EXISTS `activity_collect_synthesis_operations`;
CREATE TABLE `activity_collect_synthesis_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='集字合成回执';

-- 定义: features/activity/config_event_service.py:49
DROP TABLE IF EXISTS `activity_config_operations`;
CREATE TABLE `activity_config_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '变更请求快照',
  `outcome` TEXT NOT NULL COMMENT '结果状态（`applied/unchanged/duplicate` 等，见 `ActivityConfigMutationResult.succeeded`）',
  `revision` BIGINT NOT NULL COMMENT '变更后的配置版本',
  `result_json` JSON NOT NULL COMMENT '结果 JSON',
  `result_text` JSON NOT NULL COMMENT '面向用户的结果文本',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动配置变更回执';

-- 定义: features/activity/config_event_service.py:44
DROP TABLE IF EXISTS `activity_config_state`;
CREATE TABLE `activity_config_state` (
  `state_key` VARCHAR(191) NOT NULL COMMENT '固定值 `runtime`（`_STATE_KEY`）',
  `revision` BIGINT NOT NULL COMMENT '配置版本号',
  `config_json` JSON NOT NULL COMMENT '规范化后的活动配置 JSON',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '更新时间',
  PRIMARY KEY (`state_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动配置版本状态';

-- 定义: features/activity/migrations.py:170
DROP TABLE IF EXISTS `activity_event_operations`;
CREATE TABLE `activity_event_operations` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '事件唯一标识',
  `payload_hash` JSON NOT NULL COMMENT '事件内容哈希，用于识别同 ID 不同内容',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  PRIMARY KEY (`event_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动事件幂等回执';

-- 定义: features/activity/migrations.py:8
DROP TABLE IF EXISTS `activity_feature_migrations`;
CREATE TABLE `activity_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动功能迁移标记';

-- 定义: features/activity/migrations.py:27
DROP TABLE IF EXISTS `activity_item_inventory`;
CREATE TABLE `activity_item_inventory` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `item_id` VARCHAR(191) NOT NULL COMMENT '道具标识',
  `count` BIGINT NOT NULL DEFAULT 0 COMMENT '持有数量',
  `update_time` TEXT NULL DEFAULT '' COMMENT '更新时间',
  PRIMARY KEY (`activity_key`, `user_id`, `item_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动道具库存';

-- 定义: features/activity/migrations.py:24
DROP TABLE IF EXISTS `activity_pass_balance`;
CREATE TABLE `activity_pass_balance` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `exp` BIGINT NOT NULL DEFAULT 0 COMMENT '当前等级内经验（推断）',
  `total_exp` BIGINT NOT NULL DEFAULT 0 COMMENT '累计经验',
  `level` BIGINT NOT NULL DEFAULT 0 COMMENT '当前通行证等级',
  `update_time` TEXT NULL DEFAULT '' COMMENT '更新时间',
  PRIMARY KEY (`activity_key`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='通行证经验与等级';

-- 定义: features/activity/migrations.py:25
DROP TABLE IF EXISTS `activity_pass_event_log`;
CREATE TABLE `activity_pass_event_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '流水号',
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `event_key` VARCHAR(191) NOT NULL COMMENT '事件标识',
  `exp` BIGINT NOT NULL DEFAULT 0 COMMENT '本次获得经验',
  `record_date` VARCHAR(191) NULL DEFAULT '' COMMENT '记录日期',
  `create_time` TEXT NULL DEFAULT '' COMMENT '创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='通行证经验流水';

-- 定义: features/activity/migrations.py:26
DROP TABLE IF EXISTS `activity_pass_reward_claim`;
CREATE TABLE `activity_pass_reward_claim` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `level` BIGINT NOT NULL COMMENT '已领取的等级',
  `create_time` TEXT NULL DEFAULT '' COMMENT '领取时间',
  PRIMARY KEY (`activity_key`, `user_id`, `level`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='通行证等级奖励领取记录';

-- 定义: features/activity_reward/migrations.py:202
DROP TABLE IF EXISTS `activity_pass_reward_claim_operations`;
CREATE TABLE `activity_pass_reward_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `request_json` JSON NOT NULL COMMENT '[auto] request_json（NOT NULL）',
  `result_json` JSON NOT NULL DEFAULT '[]' COMMENT '[auto] 业务结果快照（JSON）',
  `result_status` JSON NOT NULL DEFAULT 'started' COMMENT '[auto] 状态机当前状态',
  `status` TEXT NOT NULL DEFAULT 'started' COMMENT '[auto] 状态机当前状态',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='通行证奖励领取回执';

-- 定义: features/activity_reward/migrations.py:209
DROP TABLE IF EXISTS `activity_pass_reward_claim_reservations`;
CREATE TABLE `activity_pass_reward_claim_reservations` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `level` BIGINT NOT NULL COMMENT '已领取的通行证等级',
  `operation_id` VARCHAR(191) NOT NULL COMMENT '占用该等级的回执 ID',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`activity_key`, `user_id`, `level`),
  UNIQUE KEY `uk_operation_id_level` (`operation_id`, `level`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='通行证奖励领取预留';

-- 定义: features/activity/migrations.py:19
DROP TABLE IF EXISTS `activity_point_balance`;
CREATE TABLE `activity_point_balance` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `points` BIGINT NOT NULL DEFAULT 0 COMMENT '当前可用积分',
  `total_points` BIGINT NOT NULL DEFAULT 0 COMMENT '累计获得积分',
  `update_time` TEXT NULL DEFAULT '' COMMENT '更新时间',
  PRIMARY KEY (`activity_key`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动积分余额';

-- 定义: features/activity/migrations.py:20
DROP TABLE IF EXISTS `activity_point_event_log`;
CREATE TABLE `activity_point_event_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '流水号',
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `event_key` VARCHAR(191) NOT NULL COMMENT '产生积分的事件',
  `points` BIGINT NOT NULL DEFAULT 0 COMMENT '本次变动积分',
  `record_date` VARCHAR(191) NULL DEFAULT '' COMMENT '记录日期',
  `create_time` TEXT NULL DEFAULT '' COMMENT '创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='积分变动流水';

-- 定义: features/activity/migrations.py:21
DROP TABLE IF EXISTS `activity_point_purchase`;
CREATE TABLE `activity_point_purchase` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `item_key` VARCHAR(191) NOT NULL COMMENT '商品标识',
  `count` BIGINT NOT NULL DEFAULT 0 COMMENT '已购次数',
  `update_time` TEXT NULL DEFAULT '' COMMENT '更新时间',
  PRIMARY KEY (`activity_key`, `user_id`, `item_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='积分商品购买计数';

-- 定义: features/activity/migrations.py:37
DROP TABLE IF EXISTS `activity_point_purchase_operations`;
CREATE TABLE `activity_point_purchase_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `quantity` BIGINT NOT NULL COMMENT '购买数量',
  `cost` BIGINT NOT NULL COMMENT '消耗积分',
  `points` BIGINT NOT NULL COMMENT '购买后剩余积分',
  `personal_count` BIGINT NOT NULL COMMENT '该玩家累计购买次数',
  `total_count` BIGINT NOT NULL COMMENT '全服累计购买次数（推断）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='积分购买回执';

-- 定义: features/activity/migrations.py:35
DROP TABLE IF EXISTS `activity_rank_claim`;
CREATE TABLE `activity_rank_claim` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `board_key` VARCHAR(191) NOT NULL COMMENT '排行榜标识',
  `tier_key` VARCHAR(191) NOT NULL COMMENT '奖励档位标识',
  `reward` TEXT NULL DEFAULT '' COMMENT '奖励描述（推断）',
  `create_time` TEXT NULL DEFAULT '' COMMENT '领取时间',
  PRIMARY KEY (`activity_key`, `user_id`, `board_key`, `tier_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='排行榜奖励领取记录';

-- 定义: features/activity_reward/migrations.py:8
DROP TABLE IF EXISTS `activity_reward_feature_migrations`;
CREATE TABLE `activity_reward_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动奖励功能迁移标记';

-- 定义: features/activity/migrations.py:14
DROP TABLE IF EXISTS `activity_sign_log`;
CREATE TABLE `activity_sign_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '流水号',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `sign_date` VARCHAR(191) NOT NULL COMMENT '签到日期',
  `day_index` BIGINT NOT NULL DEFAULT 0 COMMENT '本次签到对应的活动第几天（推断）',
  `reward` TEXT NULL DEFAULT '' COMMENT '普通签到奖励描述（推断）',
  `milestone_reward` DECIMAL(65,0) NULL DEFAULT '' COMMENT '里程碑奖励描述（推断）',
  `reward_status` TEXT NULL DEFAULT '' COMMENT '奖励发放状态（推断）',
  `reward_message` TEXT NULL DEFAULT '' COMMENT '奖励发放回执文本（推断）',
  `create_time` TEXT NULL DEFAULT '' COMMENT '创建时间',
  `finish_time` TEXT NULL DEFAULT '' COMMENT '奖励发放完成时间（推断）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_id_sign_date` (`user_id`, `sign_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='签到流水';

-- 定义: features/activity/migrations.py:36
DROP TABLE IF EXISTS `activity_sign_settlement_operations`;
CREATE TABLE `activity_sign_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `sign_days` BIGINT NOT NULL COMMENT '结算后的连续签到天数',
  `total_sign_days` BIGINT NOT NULL COMMENT '结算后的累计签到天数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='签到结算回执';

-- 定义: features/activity/migrations.py:34
DROP TABLE IF EXISTS `activity_stage_claim`;
CREATE TABLE `activity_stage_claim` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `stage_key` VARCHAR(191) NOT NULL COMMENT '阶段标识',
  `reward` TEXT NULL DEFAULT '' COMMENT '奖励描述（推断）',
  `create_time` TEXT NULL DEFAULT '' COMMENT '领取时间',
  PRIMARY KEY (`activity_key`, `user_id`, `stage_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='阶段奖励领取记录';

-- 定义: features/activity/migrations.py:157
DROP TABLE IF EXISTS `activity_state_migration_audit`;
CREATE TABLE `activity_state_migration_audit` (
  `table_name` VARCHAR(191) NOT NULL COMMENT '被导入的表名',
  `source_rows` BIGINT NOT NULL COMMENT '旧库源行数',
  `applied_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '导入时间',
  PRIMARY KEY (`table_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='旧活动库导入审计';

-- 定义: features/activity/migrations.py:23
DROP TABLE IF EXISTS `activity_task_claim_log`;
CREATE TABLE `activity_task_claim_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '流水号',
  `activity_key` TEXT NOT NULL COMMENT '活动标识',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `scope_type` TEXT NOT NULL COMMENT '任务范围类型',
  `scope_key` TEXT NOT NULL COMMENT '范围实例键',
  `task_key` TEXT NOT NULL COMMENT '任务标识',
  `reward` TEXT NULL DEFAULT '' COMMENT '奖励描述（推断）',
  `create_time` TEXT NULL DEFAULT '' COMMENT '创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='任务奖励领取流水';

-- 定义: features/activity/migrations.py:22
DROP TABLE IF EXISTS `activity_task_progress`;
CREATE TABLE `activity_task_progress` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `scope_type` VARCHAR(191) NOT NULL COMMENT '任务范围类型（每日/每周/全活动期，推断）',
  `scope_key` VARCHAR(191) NOT NULL COMMENT '范围实例键（日期或周键，推断）',
  `task_key` VARCHAR(191) NOT NULL COMMENT '任务标识',
  `progress` BIGINT NOT NULL DEFAULT 0 COMMENT '当前进度',
  `target` BIGINT NOT NULL DEFAULT 1 COMMENT '目标值',
  `claimed` BIGINT NOT NULL DEFAULT 0 COMMENT '是否已领取（0/1）',
  `claim_time` TEXT NULL DEFAULT '' COMMENT '领取时间',
  `update_time` TEXT NULL DEFAULT '' COMMENT '更新时间',
  PRIMARY KEY (`activity_key`, `user_id`, `scope_type`, `scope_key`, `task_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动任务进度';

-- 定义: features/activity_reward/migrations.py:96
DROP TABLE IF EXISTS `activity_task_reward_claim_operations`;
CREATE TABLE `activity_task_reward_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '旧格式请求数组（user_id, activity_key, tasks, ...）',
  `request_json` JSON NOT NULL COMMENT '规范化请求 JSON',
  `result_json` JSON NOT NULL DEFAULT '[]' COMMENT '每个任务的发奖结果数组',
  `result_status` JSON NOT NULL DEFAULT 'started' COMMENT '发奖结果状态',
  `status` TEXT NOT NULL DEFAULT 'started' COMMENT '操作状态（`started/applied` 等）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='任务奖励领取回执';

-- 定义: features/activity_reward/migrations.py:103
DROP TABLE IF EXISTS `activity_task_reward_claim_reservations`;
CREATE TABLE `activity_task_reward_claim_reservations` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `scope_type` VARCHAR(191) NOT NULL COMMENT '任务范围类型',
  `scope_key` VARCHAR(191) NOT NULL COMMENT '范围实例键',
  `task_key` VARCHAR(191) NOT NULL COMMENT '任务标识',
  `operation_id` VARCHAR(191) NOT NULL COMMENT '占用该任务的回执 ID',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`activity_key`, `user_id`, `scope_type`, `scope_key`, `task_key`),
  UNIQUE KEY `uk_operation_id_scope_type_scope_key_task_key` (`operation_id`, `scope_type`, `scope_key`, `task_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='任务奖励领取预留';

-- 定义: features/activity/migrations.py:13
DROP TABLE IF EXISTS `activity_user`;
CREATE TABLE `activity_user` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `sign_days` BIGINT NOT NULL DEFAULT 0 COMMENT '当前连续签到天数（推断）',
  `last_sign_date` VARCHAR(191) NULL DEFAULT '' COMMENT '最近签到日期',
  `total_sign_days` BIGINT NOT NULL DEFAULT 0 COMMENT '累计签到天数；旧库缺列时取 `sign_days`',
  `create_time` TEXT NULL DEFAULT '' COMMENT '创建时间',
  `update_time` TEXT NULL DEFAULT '' COMMENT '更新时间',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家签到状态';

-- 定义: features/admin/transaction_service.py:1646
DROP TABLE IF EXISTS `admin_accessory_batch_operations`;
CREATE TABLE `admin_accessory_batch_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `action` VARCHAR(191) NOT NULL COMMENT '动作',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `total` BIGINT NOT NULL COMMENT '目标玩家总数',
  `status` VARCHAR(191) NOT NULL DEFAULT 'running' COMMENT '批次状态',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='饰品批量操作主表';

-- 定义: features/admin/transaction_service.py:1653
DROP TABLE IF EXISTS `admin_accessory_batch_progress`;
CREATE TABLE `admin_accessory_batch_progress` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '所属批次',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `status` TEXT NOT NULL COMMENT '处理状态',
  `affected_quantity` BIGINT NOT NULL COMMENT '受影响饰品数量',
  `result_json` JSON NOT NULL COMMENT '结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='饰品批量操作逐玩家进度';

-- 定义: features/admin_asset/migrations.py:152
DROP TABLE IF EXISTS `admin_accessory_batch_targets`;
CREATE TABLE `admin_accessory_batch_targets` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '所属批次',
  `user_id` VARCHAR(191) NOT NULL COMMENT '目标玩家 QQ',
  `status` VARCHAR(191) NOT NULL DEFAULT 'pending' COMMENT '处理状态',
  `affected_quantity` BIGINT NOT NULL DEFAULT 0 COMMENT '受影响饰品数量',
  `result_json` JSON NOT NULL DEFAULT '{}' COMMENT '结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='饰品批量操作目标清单';

-- 定义: features/admin/transaction_service.py:1169
DROP TABLE IF EXISTS `admin_accessory_operations`;
CREATE TABLE `admin_accessory_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `action` TEXT NOT NULL COMMENT '动作（取值待确认）',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `result_json` JSON NOT NULL COMMENT '结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='管理员饰品操作的幂等回执';

-- 定义: features/admin_asset/migrations.py:5
DROP TABLE IF EXISTS `admin_asset_feature_migrations`;
CREATE TABLE `admin_asset_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本号',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='资产后台迁移版本记录';

-- 定义: features/admin/migrations.py:439
DROP TABLE IF EXISTS `admin_blackhouse_imports`;
CREATE TABLE `admin_blackhouse_imports` (
  `import_key` VARCHAR(191) NOT NULL COMMENT '导入标识',
  `imported_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '导入时间',
  PRIMARY KEY (`import_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='小黑屋旧数据导入去重';

-- 定义: features/admin/migrations.py:434
DROP TABLE IF EXISTS `admin_blackhouse_status_operations`;
CREATE TABLE `admin_blackhouse_status_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `result_json` JSON NOT NULL COMMENT '结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='小黑屋加入/移出回执';

-- 定义: features/admin/migrations.py:429
DROP TABLE IF EXISTS `admin_blackhouse_users`;
CREATE TABLE `admin_blackhouse_users` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '被封禁玩家 QQ',
  `name` TEXT NOT NULL DEFAULT '' COMMENT '玩家名称',
  `reason` TEXT NOT NULL DEFAULT '' COMMENT '封禁原因',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '更新时间',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='小黑屋名单';

-- 定义: features/admin/transaction_service.py:313
DROP TABLE IF EXISTS `admin_exp_adjustment_operations`;
CREATE TABLE `admin_exp_adjustment_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `previous_exp` BIGINT NOT NULL COMMENT '调整前修为',
  `final_exp` BIGINT NOT NULL COMMENT '调整后修为',
  `applied_delta` BIGINT NOT NULL COMMENT '实际变化量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='管理员调整修为的回执';

-- 定义: features/admin_asset/migrations.py:76
DROP TABLE IF EXISTS `admin_exp_batch_adjustment_operations`;
CREATE TABLE `admin_exp_batch_adjustment_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `affected_users` BIGINT NOT NULL COMMENT '受影响玩家数',
  `applied_delta` BIGINT NOT NULL COMMENT '每个玩家的修为变化量（推断）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='修为批量调整回执';

-- 定义: features/admin/migrations.py:10
DROP TABLE IF EXISTS `admin_feature_migrations`;
CREATE TABLE `admin_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本号',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='管理后台功能迁移版本记录';

-- 定义: features/admin/migrations.py:24
DROP TABLE IF EXISTS `admin_id_swap_operations`;
CREATE TABLE `admin_id_swap_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload_hash` JSON NOT NULL COMMENT '请求参数哈希',
  `id1` TEXT NOT NULL COMMENT '待互换的两个 QQ',
  `id2` TEXT NOT NULL COMMENT '待互换的两个 QQ',
  `temp_id` TEXT NOT NULL COMMENT '中转用临时 ID',
  `directory_id1_present` BIGINT NOT NULL COMMENT '通讯录中是否存在该 QQ（0/1）',
  `directory_id2_present` BIGINT NOT NULL COMMENT '通讯录中是否存在该 QQ（0/1）',
  `directory_phase` TEXT NOT NULL DEFAULT 'pending' COMMENT '通讯录阶段：pending/first_moved/second_moved/completed',
  `status` VARCHAR(191) NOT NULL DEFAULT 'started' COMMENT '状态：started/needs_reconcile/applied/rejected',
  `completed_databases` TEXT NOT NULL DEFAULT '[]' COMMENT '已完成的数据库名列表 JSON',
  `last_error` TEXT NOT NULL DEFAULT '' COMMENT '最后错误',
  `created_at` VARCHAR(191) NOT NULL COMMENT '创建/更新时间',
  `updated_at` TEXT NOT NULL COMMENT '创建/更新时间',
  PRIMARY KEY (`operation_id`),
  CHECK (directory_phase IN ('pending','first_moved','second_moved','completed')),
  CHECK (status IN ('started','needs_reconcile','applied','rejected'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='两个 QQ 互换操作主表';

-- 定义: features/admin/migrations.py:16
DROP TABLE IF EXISTS `admin_id_swap_step_receipts`;
CREATE TABLE `admin_id_swap_step_receipts` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload_hash` JSON NOT NULL COMMENT '请求参数哈希',
  `updated_cells` BIGINT NOT NULL COMMENT '本步更新的单元格数',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='QQ 交换分步回执（各库通用）';

-- 定义: features/admin/migrations.py:53
DROP TABLE IF EXISTS `admin_id_update_operations`;
CREATE TABLE `admin_id_update_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload_hash` JSON NOT NULL COMMENT '请求参数哈希',
  `old_id` TEXT NOT NULL COMMENT '旧 QQ、新 QQ',
  `new_id` TEXT NOT NULL COMMENT '旧 QQ、新 QQ',
  `target_columns_json` JSON NOT NULL COMMENT '需要更新的列清单 JSON',
  `directory_old_present` BIGINT NOT NULL COMMENT '通讯录中是否存在旧 QQ（0/1）',
  `directory_phase` TEXT NOT NULL DEFAULT 'pending' COMMENT '通讯录阶段：pending/completed',
  `status` VARCHAR(191) NOT NULL DEFAULT 'started' COMMENT '状态：started/needs_reconcile/applied/rejected',
  `completed_databases` TEXT NOT NULL DEFAULT '[]' COMMENT '已完成的数据库名列表 JSON',
  `last_error` TEXT NOT NULL DEFAULT '' COMMENT '最后错误',
  `created_at` VARCHAR(191) NOT NULL COMMENT '创建/更新时间',
  `updated_at` TEXT NOT NULL COMMENT '创建/更新时间',
  PRIMARY KEY (`operation_id`),
  CHECK (directory_phase IN ('pending','completed')),
  CHECK (status IN ('started','needs_reconcile','applied','rejected'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='QQ 变更操作主表';

-- 定义: features/admin/migrations.py:45
DROP TABLE IF EXISTS `admin_id_update_step_receipts`;
CREATE TABLE `admin_id_update_step_receipts` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload_hash` JSON NOT NULL COMMENT '请求参数哈希',
  `updated_cells` BIGINT NOT NULL COMMENT '本步更新的单元格数',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='QQ 变更分步回执（各库通用）';

-- 定义: features/admin/transaction_service.py:2312
DROP TABLE IF EXISTS `admin_impart_stone_batch_operations`;
CREATE TABLE `admin_impart_stone_batch_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `total` BIGINT NOT NULL COMMENT '目标玩家总数',
  `status` VARCHAR(191) NOT NULL DEFAULT 'running' COMMENT '批次状态',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='传功灵石批量调整主表';

-- 定义: features/admin/transaction_service.py:2319
DROP TABLE IF EXISTS `admin_impart_stone_batch_progress`;
CREATE TABLE `admin_impart_stone_batch_progress` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '所属批次',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `status` TEXT NOT NULL COMMENT '处理状态',
  `applied_delta` BIGINT NOT NULL COMMENT '实际变化量',
  `result_json` JSON NOT NULL COMMENT '结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='传功灵石批量调整逐玩家进度';

-- 定义: features/admin_asset/migrations.py:185
DROP TABLE IF EXISTS `admin_impart_stone_batch_targets`;
CREATE TABLE `admin_impart_stone_batch_targets` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '所属批次',
  `user_id` VARCHAR(191) NOT NULL COMMENT '目标玩家 QQ',
  `status` VARCHAR(191) NOT NULL DEFAULT 'pending' COMMENT '处理状态',
  `applied_delta` BIGINT NOT NULL DEFAULT 0 COMMENT '实际变化量',
  `result_json` JSON NOT NULL DEFAULT '{}' COMMENT '结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='传功灵石批量调整目标清单';

-- 定义: features/admin/transaction_service.py:2019
DROP TABLE IF EXISTS `admin_impart_stone_operations`;
CREATE TABLE `admin_impart_stone_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `previous_stone` BIGINT NOT NULL COMMENT '调整前值、调整后值、实际变化量（可能因超 int64 而不精确）',
  `final_stone` BIGINT NOT NULL COMMENT '调整前值、调整后值、实际变化量（可能因超 int64 而不精确）',
  `applied_delta` BIGINT NOT NULL COMMENT '调整前值、调整后值、实际变化量（可能因超 int64 而不精确）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `previous_stone_exact` DECIMAL(65,0) NULL COMMENT '对应数值的精确文本',
  `final_stone_exact` DECIMAL(65,0) NULL COMMENT '对应数值的精确文本',
  `applied_delta_exact` TEXT NULL COMMENT '对应数值的精确文本',
  `previous_stone_precision_state` JSON NOT NULL DEFAULT 'exact' COMMENT '精度状态（exact 或其他取值待确认）',
  `final_stone_precision_state` JSON NOT NULL DEFAULT 'exact' COMMENT '精度状态（exact 或其他取值待确认）',
  `applied_delta_precision_state` JSON NOT NULL DEFAULT 'exact' COMMENT '精度状态（exact 或其他取值待确认）',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='管理员调整传功灵石的回执';

-- 定义: features/admin/transaction_service.py:972
DROP TABLE IF EXISTS `admin_item_batch_grant_operations`;
CREATE TABLE `admin_item_batch_grant_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `total` BIGINT NOT NULL COMMENT '目标玩家总数',
  `completed` BIGINT NOT NULL DEFAULT 0 COMMENT '已处理数',
  `added` BIGINT NOT NULL DEFAULT 0 COMMENT '已发放物品总数',
  `status` TEXT NOT NULL DEFAULT 'running' COMMENT '批次状态',
  `created_at` TEXT NOT NULL COMMENT '创建/更新时间',
  `updated_at` TEXT NOT NULL COMMENT '创建/更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='批量发放物品操作主表';

-- 定义: features/admin/transaction_service.py:978
DROP TABLE IF EXISTS `admin_item_batch_grant_progress`;
CREATE TABLE `admin_item_batch_grant_progress` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '所属批次',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `added` BIGINT NOT NULL COMMENT '发放数量',
  PRIMARY KEY (`operation_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='批量发放物品逐玩家进度';

-- 定义: features/admin_asset/migrations.py:211
DROP TABLE IF EXISTS `admin_item_batch_operations`;
CREATE TABLE `admin_item_batch_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `action` VARCHAR(191) NOT NULL COMMENT '动作',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `total` BIGINT NOT NULL COMMENT '目标玩家总数',
  `status` VARCHAR(191) NOT NULL DEFAULT 'running' COMMENT '批次状态',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='物品批量操作主表';

-- 定义: features/admin_asset/migrations.py:221
DROP TABLE IF EXISTS `admin_item_batch_targets`;
CREATE TABLE `admin_item_batch_targets` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '所属批次',
  `user_id` VARCHAR(191) NOT NULL COMMENT '目标玩家 QQ',
  `status` VARCHAR(191) NOT NULL DEFAULT 'pending' COMMENT '处理状态',
  `added_quantity` BIGINT NOT NULL DEFAULT 0 COMMENT '新增数量',
  `removed_quantity` BIGINT NOT NULL DEFAULT 0 COMMENT '移除数量',
  `result_json` JSON NOT NULL DEFAULT '{}' COMMENT '结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='物品批量操作目标清单';

-- 定义: features/admin/transaction_service.py:775
DROP TABLE IF EXISTS `admin_item_destroy_operations`;
CREATE TABLE `admin_item_destroy_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `previous_quantity` BIGINT NOT NULL COMMENT '销毁前数量',
  `final_quantity` BIGINT NOT NULL COMMENT '销毁后数量',
  `removed_quantity` BIGINT NOT NULL COMMENT '销毁数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='管理员销毁物品的回执';

-- 定义: features/admin/transaction_service.py:593
DROP TABLE IF EXISTS `admin_item_grant_operations`;
CREATE TABLE `admin_item_grant_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `previous_quantity` BIGINT NOT NULL COMMENT '发放前数量',
  `final_quantity` BIGINT NOT NULL COMMENT '发放后数量',
  `granted_quantity` BIGINT NOT NULL COMMENT '发放数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `user_id` TEXT NOT NULL COMMENT '目标玩家 QQ（仅迁移版本有）',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID（仅迁移版本有）',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='管理员发放物品的回执';

-- 定义: features/admin/transaction_service.py:45
DROP TABLE IF EXISTS `admin_level_change_operations`;
CREATE TABLE `admin_level_change_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `result_json` JSON NOT NULL COMMENT '结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='管理员调整境界的幂等回执';

-- 定义: features/admin/migrations.py:251
DROP TABLE IF EXISTS `admin_player_status_batch_reset_operations`;
CREATE TABLE `admin_player_status_batch_reset_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `total` BIGINT NOT NULL COMMENT '目标玩家总数',
  `status` VARCHAR(191) NOT NULL DEFAULT 'running' COMMENT '批次状态',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  `operator_id` VARCHAR(191) NOT NULL DEFAULT '' COMMENT '操作管理员 QQ',
  `max_stamina` BIGINT NOT NULL DEFAULT 0 COMMENT '重置后的体力上限',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='批量状态重置操作主表';

-- 定义: features/admin/migrations.py:267
DROP TABLE IF EXISTS `admin_player_status_batch_reset_progress`;
CREATE TABLE `admin_player_status_batch_reset_progress` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '所属批次',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `status` TEXT NOT NULL COMMENT '处理状态（取值待确认）',
  `reset_applied` BIGINT NOT NULL COMMENT '是否已应用重置（0/1）',
  `result_json` JSON NOT NULL COMMENT '结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='批量状态重置逐玩家进度';

-- 定义: features/admin/migrations.py:273
DROP TABLE IF EXISTS `admin_player_status_batch_reset_targets`;
CREATE TABLE `admin_player_status_batch_reset_targets` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '所属批次',
  `user_id` VARCHAR(191) NOT NULL COMMENT '目标玩家 QQ',
  `ordinal` BIGINT NOT NULL COMMENT '处理顺序',
  PRIMARY KEY (`operation_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='批量状态重置目标清单';

-- 定义: features/admin/migrations.py:246
DROP TABLE IF EXISTS `admin_player_status_reset_operations`;
CREATE TABLE `admin_player_status_reset_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `previous_state` JSON NOT NULL COMMENT '重置前状态 JSON',
  `final_state` JSON NOT NULL COMMENT '重置后状态 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='单玩家状态重置回执';

-- 定义: features/admin/migrations.py:86
DROP TABLE IF EXISTS `admin_qqid_batch_entries`;
CREATE TABLE `admin_qqid_batch_entries` (
  `batch_id` VARCHAR(191) NOT NULL COMMENT '所属批次',
  `source_id` VARCHAR(191) NOT NULL COMMENT '源 QQ',
  `ordinal` BIGINT NOT NULL COMMENT '条目序号',
  `target_id` VARCHAR(191) NULL COMMENT '解析出的目标 QQ',
  `child_operation_id` TEXT NOT NULL UNIQUE COMMENT '子操作 ID（关联 `admin_id_update_operations`，推断）',
  `attempt` BIGINT NOT NULL DEFAULT 0 COMMENT '尝试次数',
  `status` TEXT NOT NULL DEFAULT 'pending' COMMENT 'pending/resolved/applied/unchanged/resolve_failed/conflict/failed',
  `result_json` JSON NOT NULL DEFAULT '{}' COMMENT '结果 JSON',
  PRIMARY KEY (`batch_id`, `source_id`),
  UNIQUE KEY `uk_batch_id_ordinal` (`batch_id`, `ordinal`),
  CHECK (status IN ('pending','resolved','applied','unchanged','resolve_failed','conflict','failed'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='批次逐条目处理状态';

-- 定义: features/admin/migrations.py:82
DROP TABLE IF EXISTS `admin_qqid_batch_requests`;
CREATE TABLE `admin_qqid_batch_requests` (
  `request_id` VARCHAR(191) NOT NULL COMMENT '请求 ID',
  `batch_id` TEXT NOT NULL COMMENT '所属批次',
  PRIMARY KEY (`request_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='批次请求幂等回执';

-- 定义: features/admin/migrations.py:71
DROP TABLE IF EXISTS `admin_qqid_batches`;
CREATE TABLE `admin_qqid_batches` (
  `batch_id` VARCHAR(191) NOT NULL COMMENT '批次 ID',
  `operator_id` TEXT NOT NULL COMMENT '操作管理员 QQ',
  `status` VARCHAR(191) NOT NULL DEFAULT 'active' COMMENT '状态：active/completed',
  `total` BIGINT NOT NULL CHECK (total>=0) COMMENT '条目总数',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  PRIMARY KEY (`batch_id`),
  CHECK (status IN ('active','completed'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='QQ 批量变更批次';

-- 定义: features/admin/transaction_service.py:189
DROP TABLE IF EXISTS `admin_root_change_operations`;
CREATE TABLE `admin_root_change_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `result_json` JSON NOT NULL COMMENT '结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='管理员调整灵根的幂等回执';

-- 定义: features/admin/transaction_service.py:452
DROP TABLE IF EXISTS `admin_stone_adjustment_operations`;
CREATE TABLE `admin_stone_adjustment_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `previous_stone` BIGINT NOT NULL COMMENT '调整前灵石',
  `final_stone` BIGINT NOT NULL COMMENT '调整后灵石',
  `applied_delta` BIGINT NOT NULL COMMENT '实际变化量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='管理员调整灵石的回执';

-- 定义: features/admin_asset/migrations.py:34
DROP TABLE IF EXISTS `admin_stone_batch_operations`;
CREATE TABLE `admin_stone_batch_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `operator_id` VARCHAR(191) NOT NULL COMMENT '操作管理员 QQ',
  `requested_delta` BIGINT NOT NULL COMMENT '请求的每玩家变化量',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `total` BIGINT NOT NULL COMMENT '目标玩家总数',
  `completed` BIGINT NOT NULL DEFAULT 0 COMMENT '已处理数',
  `applied_delta` DOUBLE NOT NULL DEFAULT 0 COMMENT '实际累计变化量',
  `affected_users` BIGINT NOT NULL DEFAULT 0 COMMENT '实际受影响玩家数',
  `skipped_users` BIGINT NOT NULL DEFAULT 0 COMMENT '跳过玩家数',
  `status` VARCHAR(191) NOT NULL DEFAULT 'running' COMMENT '批次状态',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='灵石批量调整主表';

-- 定义: features/admin_asset/migrations.py:51
DROP TABLE IF EXISTS `admin_stone_batch_progress`;
CREATE TABLE `admin_stone_batch_progress` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '所属批次',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `status` VARCHAR(191) NOT NULL COMMENT '处理状态',
  `previous_stone` DOUBLE NULL COMMENT '调整前灵石',
  `final_stone` DOUBLE NULL COMMENT '调整后灵石',
  `applied_delta` DOUBLE NOT NULL DEFAULT 0 COMMENT '实际变化量',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '更新时间',
  PRIMARY KEY (`operation_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='灵石批量调整逐玩家进度';

-- 定义: features/training/transaction_service.py:600
DROP TABLE IF EXISTS `admin_training_reset_operations`;
CREATE TABLE `admin_training_reset_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL DEFAULT '' COMMENT '[auto] 请求快照（JSON）',
  `reset_date` TEXT NOT NULL DEFAULT '' COMMENT '[auto] reset_date（NOT NULL）',
  `total` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] total（NOT NULL）',
  `completed` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] completed（NOT NULL）',
  `changed` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] changed（NOT NULL）',
  `skipped` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] skipped（NOT NULL）',
  `status` TEXT NOT NULL DEFAULT 'running' COMMENT '[auto] 状态机当前状态',
  `created_at` TEXT NOT NULL DEFAULT '' COMMENT '[auto] 创建时间',
  `updated_at` TEXT NOT NULL DEFAULT '' COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='管理员重置修炼回执';

-- 定义: features/training/transaction_service.py:607
DROP TABLE IF EXISTS `admin_training_reset_targets`;
CREATE TABLE `admin_training_reset_targets` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `status` TEXT NOT NULL DEFAULT 'pending' COMMENT '[auto] 状态机当前状态',
  `previous_state` JSON NULL COMMENT '[auto] previous_state',
  `updated_at` TEXT NOT NULL DEFAULT '' COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`operation_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='管理员重置目标';

-- 定义: compatibility/legacy_back_alchemy.py:36
DROP TABLE IF EXISTS `alchemy_operations`;
CREATE TABLE `alchemy_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `reward_stone` BIGINT NOT NULL COMMENT '本次奖励灵石数',
  `consumed` TEXT NOT NULL COMMENT '消耗的物品及数量 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='炼丹物品使用的幂等回执';

-- 定义: features/buff/transaction_service.py:2094
DROP TABLE IF EXISTS `apprentice_leave_operations`;
CREATE TABLE `apprentice_leave_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='徒弟叛离回执';

-- 定义: compatibility/legacy_arena_transactions.py:193
DROP TABLE IF EXISTS `arena`;
CREATE TABLE `arena` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `score` DECIMAL(65,0) NULL DEFAULT 1000 COMMENT '论剑积分，初始 1000',
  `total_wins` TEXT NULL DEFAULT 0 COMMENT '累计胜场',
  `total_losses` TEXT NULL DEFAULT 0 COMMENT '累计负场',
  `daily_challenges_used` TEXT NULL DEFAULT 0 COMMENT '当日已用挑战次数',
  `daily_extra_challenges` TEXT NULL DEFAULT 0 COMMENT '当日额外挑战次数',
  `daily_challenge_buys` TEXT NULL DEFAULT 0 COMMENT '当日购买次数',
  `last_reset_date` TEXT NULL DEFAULT '' COMMENT '每日计数最近重置日期',
  `last_buy_date` TEXT NULL DEFAULT '' COMMENT '最近购买日期',
  `last_challenge_time` TEXT NULL DEFAULT '' COMMENT '最近挑战时间',
  `win_streak` TEXT NULL DEFAULT 0 COMMENT '当前连胜',
  `max_win_streak` TEXT NULL DEFAULT 0 COMMENT '最高连胜',
  `rank` TEXT NULL DEFAULT '青铜' COMMENT '段位名',
  `honor_points` TEXT NULL DEFAULT 0 COMMENT '可用荣誉点',
  `total_honor_earned` TEXT NULL DEFAULT 0 COMMENT '累计获得荣誉',
  `weekly_purchases` TEXT NULL DEFAULT NULL COMMENT '本周购买记录 JSON',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家论剑积分与段位';

-- 定义: compatibility/legacy_arena_transactions.py:1060
DROP TABLE IF EXISTS `arena_battle_settlement_operations`;
CREATE TABLE `arena_battle_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `challenger_score` BIGINT NOT NULL COMMENT '[auto] challenger_score（NOT NULL）',
  `challenger_rank` TEXT NOT NULL COMMENT '[auto] challenger_rank（NOT NULL）',
  `opponent_score` BIGINT NULL COMMENT '[auto] opponent_score',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='竞技场战斗结算的幂等回执';

-- 定义: compatibility/legacy_arena_transactions.py:498
DROP TABLE IF EXISTS `arena_challenge_purchase_operations`;
CREATE TABLE `arena_challenge_purchase_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `amount` BIGINT NOT NULL COMMENT '购买次数',
  `cost` BIGINT NOT NULL COMMENT '消耗灵石',
  `stone` BIGINT NOT NULL COMMENT '购买后灵石余额',
  `bought` BIGINT NOT NULL COMMENT '购买后当日已购次数（推断）',
  `extra` BIGINT NOT NULL COMMENT '购买后额外挑战次数（推断）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='论剑挑战次数购买回执';

-- 定义: compatibility/legacy_arena_transactions.py:588
DROP TABLE IF EXISTS `arena_challenge_settlement_operations`;
CREATE TABLE `arena_challenge_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `challenger_id` TEXT NOT NULL COMMENT '发起挑战的玩家',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `result_json` JSON NOT NULL COMMENT '胜负、积分变化等结果',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='论剑挑战结算回执';

-- 定义: features/arena/migrations.py:19
DROP TABLE IF EXISTS `arena_challenge_ticket_operations`;
CREATE TABLE `arena_challenge_ticket_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `used_tickets` BIGINT NOT NULL COMMENT '本次使用券数',
  `item_remaining` BIGINT NOT NULL COMMENT '使用后道具剩余',
  `challenges_used` BIGINT NOT NULL COMMENT '使用后当日已用挑战次数',
  `challenges_remaining` BIGINT NOT NULL COMMENT '使用后剩余挑战次数',
  `challenge_cap` BIGINT NOT NULL COMMENT '每日挑战上限',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='论剑挑战券使用回执';

-- 定义: features/arena/migrations.py:6
DROP TABLE IF EXISTS `arena_feature_migrations`;
CREATE TABLE `arena_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='论剑功能迁移标记';

-- 定义: compatibility/legacy_arena_transactions.py:378
DROP TABLE IF EXISTS `arena_purchase_operations`;
CREATE TABLE `arena_purchase_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `quantity` BIGINT NOT NULL COMMENT '购买数量',
  `cost` BIGINT NOT NULL COMMENT '消耗货币',
  `honor_points` BIGINT NOT NULL COMMENT '购买后荣誉点余额',
  `purchased` BIGINT NOT NULL COMMENT '购买后该商品累计购买数（推断）',
  `inventory` BIGINT NOT NULL COMMENT '购买后背包数量',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `status` TEXT NOT NULL DEFAULT 'needs_reconcile' COMMENT '回执状态；历史行无法区分拒绝与免费成功，故默认 needs_reconcile',
  `result_json` JSON NULL COMMENT '结果 JSON',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='论剑商品购买回执';

-- 定义: compatibility/legacy_arena_transactions.py:1555
DROP TABLE IF EXISTS `arena_season_reward_operations`;
CREATE TABLE `arena_season_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `season_key` VARCHAR(191) NOT NULL COMMENT '赛季键',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `honor` BIGINT NOT NULL COMMENT '发放荣誉（推断）',
  `honor_points` BIGINT NOT NULL COMMENT '发放后荣誉点余额',
  `total_honor_earned` BIGINT NOT NULL COMMENT '发放后累计荣誉',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_season_key_user_id` (`season_key`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='赛季奖励发放回执';

-- 定义: compatibility/legacy_arena_transactions.py:207
DROP TABLE IF EXISTS `arena_state_operations`;
CREATE TABLE `arena_state_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `kind` TEXT NOT NULL COMMENT '快照类型（如每日重置，推断）',
  `period_key` TEXT NOT NULL COMMENT '周期键',
  `snapshot` JSON NOT NULL COMMENT '变更前/后状态 JSON 快照',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='论剑状态变更快照回执';

-- 定义: compatibility/legacy_arena_transactions.py:1243
DROP TABLE IF EXISTS `arena_weekly_rank_reduction_operations`;
CREATE TABLE `arena_weekly_rank_reduction_operations` (
  `business_week` VARCHAR(191) NOT NULL COMMENT '业务周键，每周一条',
  `reduce_steps` BIGINT NOT NULL COMMENT '本次降分段数',
  `total` BIGINT NOT NULL COMMENT '目标玩家总数',
  `completed` BIGINT NOT NULL DEFAULT 0 COMMENT '已处理数',
  `changed` BIGINT NOT NULL DEFAULT 0 COMMENT '实际修改数',
  `skipped` BIGINT NOT NULL DEFAULT 0 COMMENT '跳过数',
  `conflicted` BIGINT NOT NULL DEFAULT 0 COMMENT '版本冲突数',
  `status` TEXT NOT NULL DEFAULT 'running' COMMENT '批处理状态',
  `last_error` TEXT NOT NULL DEFAULT '' COMMENT '最近错误',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`business_week`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='周降段批处理回执';

-- 定义: compatibility/legacy_arena_transactions.py:1251
DROP TABLE IF EXISTS `arena_weekly_rank_reduction_targets`;
CREATE TABLE `arena_weekly_rank_reduction_targets` (
  `business_week` VARCHAR(191) NOT NULL COMMENT '业务周键',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `ordinal` BIGINT NOT NULL COMMENT '处理顺序',
  `previous_score` BIGINT NOT NULL COMMENT '处理前积分',
  `previous_rank` TEXT NOT NULL COMMENT '处理前段位',
  `previous_win_streak` BIGINT NOT NULL COMMENT '处理前连胜',
  `target_score` BIGINT NOT NULL COMMENT '目标积分',
  `target_rank` TEXT NOT NULL COMMENT '目标段位',
  `status` TEXT NOT NULL DEFAULT 'pending' COMMENT '处理状态',
  `error_text` TEXT NOT NULL DEFAULT '' COMMENT '错误文本',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`business_week`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='周降段目标明细';

-- 定义: features/trade/trade_repository.py:1944
DROP TABLE IF EXISTS `auction_bid_operations`;
CREATE TABLE `auction_bid_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '`[auction_id, bidder_id, bid_price, expected_price, expected_bids]` JSON',
  `auction_id` TEXT NULL COMMENT '拍卖品 ID',
  `bidder_id` TEXT NULL COMMENT '出价人 QQ',
  `bid_price` BIGINT NULL COMMENT '出价金额',
  `debit` BIGINT NULL COMMENT '本次实际扣款（出价减去该玩家此前出价）',
  `refunded_bidder` TEXT NULL COMMENT '被退还的上一位出价人 QQ（无则空串）',
  `refunded_amount` BIGINT NULL COMMENT '退还金额（无则 0）',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家出价操作的幂等回执';

-- 定义: features/trade/trade_repository.py:1820
DROP TABLE IF EXISTS `auction_current`;
CREATE TABLE `auction_current` (
  `id` VARCHAR(191) NOT NULL COMMENT '拍卖品 ID',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID',
  `name` TEXT NOT NULL COMMENT '物品名称',
  `start_price` BIGINT NOT NULL COMMENT '起拍价',
  `current_price` BIGINT NOT NULL COMMENT '当前价',
  `seller_id` TEXT NOT NULL COMMENT '卖家 QQ（系统拍卖为系统账号，推断）',
  `seller_name` TEXT NOT NULL COMMENT '卖家名称',
  `bids` TEXT NULL DEFAULT '{}' COMMENT '出价记录 JSON（出价人 QQ 到金额）',
  `bid_times` TEXT NULL DEFAULT '{}' COMMENT '出价时间 JSON（出价人 QQ 到时间）',
  `is_system` BIGINT NULL DEFAULT 0 COMMENT '是否系统拍卖品（0/1）',
  `last_bid_time` DOUBLE NULL DEFAULT NULL COMMENT '最后出价时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='当前拍卖';

-- 定义: features/auction/migrations.py:8
DROP TABLE IF EXISTS `auction_feature_migrations`;
CREATE TABLE `auction_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本号，`auction.001` 至 `auction.009`',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='拍卖功能迁移版本记录';

-- 定义: features/trade/trade_repository.py:1837
DROP TABLE IF EXISTS `auction_history`;
CREATE TABLE `auction_history` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '自增主键',
  `auction_id` TEXT NOT NULL COMMENT '拍卖品 ID',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID',
  `item_name` TEXT NOT NULL COMMENT '物品名称',
  `start_price` BIGINT NOT NULL COMMENT '起拍价',
  `final_price` BIGINT NULL COMMENT '成交价（流拍可为空）',
  `seller_id` TEXT NOT NULL COMMENT '卖家 QQ',
  `seller_name` TEXT NOT NULL COMMENT '卖家名称',
  `winner_id` TEXT NULL COMMENT '得标者 QQ（流拍为空）',
  `winner_name` TEXT NULL COMMENT '得标者名称',
  `status` TEXT NOT NULL COMMENT '结果状态（成交/流拍，取值待确认）',
  `fee` BIGINT NULL COMMENT '手续费',
  `seller_earnings` BIGINT NULL COMMENT '卖家所得',
  `start_time` DOUBLE NOT NULL COMMENT '开拍时间',
  `end_time` DOUBLE NOT NULL COMMENT '结拍时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='拍卖历史';

-- 定义: features/auction/migrations.py:147
DROP TABLE IF EXISTS `auction_pending_claim_operations`;
CREATE TABLE `auction_pending_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `claimed_count` BIGINT NOT NULL DEFAULT 0 COMMENT '成功领取数',
  `blocked_count` BIGINT NOT NULL DEFAULT 0 COMMENT '被阻止（背包满等）的领取数',
  `result` JSON NOT NULL COMMENT '结果 JSON',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='待领取物品领取操作的幂等回执';

-- 定义: features/auction/migrations.py:139
DROP TABLE IF EXISTS `auction_pending_items`;
CREATE TABLE `auction_pending_items` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '自增主键',
  `auction_id` VARCHAR(191) NOT NULL COMMENT '拍卖品 ID',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID',
  `item_name` TEXT NOT NULL COMMENT '物品名称',
  `item_type` TEXT NOT NULL COMMENT '物品类型',
  `owner_id` TEXT NOT NULL COMMENT '物品归属玩家 QQ',
  `owner_name` TEXT NOT NULL COMMENT '归属玩家名称',
  `role` VARCHAR(191) NOT NULL COMMENT '归属角色（卖家/买家，取值待确认）',
  `reason` TEXT NOT NULL COMMENT '未直接交付的原因',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `claimed_at` TEXT NULL COMMENT '领取时间（未领取为空）',
  `claim_operation_id` TEXT NULL COMMENT '领取操作 ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_auction_id_role` (`auction_id`, `role`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='拍卖待领取物品';

-- 定义: infrastructure/database/game_storage.py:3199
DROP TABLE IF EXISTS `auction_player_upload`;
CREATE TABLE `auction_player_upload` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID（同一玩家同一物品只能登记一条）',
  `item_name` TEXT NOT NULL COMMENT '物品名称',
  `start_price` BIGINT NOT NULL COMMENT '起拍价',
  `user_name` TEXT NOT NULL COMMENT '玩家名称',
  PRIMARY KEY (`user_id`, `item_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='拍卖上架';

-- 定义: features/auction/migrations.py:53
DROP TABLE IF EXISTS `auction_queue_operations`;
CREATE TABLE `auction_queue_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `action` TEXT NOT NULL COMMENT '动作（报名/取消报名，推断）',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID',
  `item_name` TEXT NOT NULL COMMENT '物品名称',
  `start_price` BIGINT NOT NULL COMMENT '起拍价',
  `user_name` TEXT NOT NULL COMMENT '玩家名称',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家报名拍卖操作的幂等回执';

-- 定义: features/auction/migrations.py:30
DROP TABLE IF EXISTS `auction_session_operations`;
CREATE TABLE `auction_session_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `action` TEXT NOT NULL COMMENT '动作（开拍/结拍，取值待确认）',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `result` JSON NOT NULL COMMENT '结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='开拍/结拍操作的幂等回执';

-- 定义: features/auction/migrations.py:15
DROP TABLE IF EXISTS `auction_sessions`;
CREATE TABLE `auction_sessions` (
  `session_id` VARCHAR(191) NOT NULL COMMENT '场次 ID',
  `status` VARCHAR(191) NOT NULL COMMENT '场次状态，含 `active`（其余取值待确认）',
  `start_time` DOUBLE NOT NULL COMMENT '开拍时间（Unix 时间戳）',
  `end_time` DOUBLE NOT NULL COMMENT '结拍时间（Unix 时间戳）',
  `items_count` BIGINT NOT NULL COMMENT '本场物品数',
  `start_operation_id` TEXT NOT NULL UNIQUE COMMENT '开拍操作 ID（关联 `auction_session_operations`）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `finish_operation_id` TEXT NULL COMMENT '结拍操作 ID',
  `settled_at` DOUBLE NULL COMMENT '结算完成时间（`auction.002` 补加）',
  PRIMARY KEY (`session_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='拍卖场次';

-- 定义: features/trade/trade_repository.py:1858
DROP TABLE IF EXISTS `auction_settlement_operations`;
CREATE TABLE `auction_settlement_operations` (
  `auction_id` VARCHAR(191) NOT NULL COMMENT '拍卖品 ID（幂等键）',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID',
  `item_name` TEXT NOT NULL COMMENT '物品名称',
  `seller_id` TEXT NOT NULL COMMENT '卖家 QQ',
  `seller_name` TEXT NOT NULL COMMENT '卖家名称',
  `winner_id` TEXT NULL COMMENT '得标者 QQ',
  `winner_name` TEXT NULL COMMENT '得标者名称',
  `final_price` BIGINT NULL COMMENT '成交价',
  `fee` BIGINT NOT NULL COMMENT '手续费',
  `seller_earnings` BIGINT NOT NULL COMMENT '卖家所得',
  `start_price` BIGINT NOT NULL COMMENT '起拍价',
  `start_time` DOUBLE NOT NULL COMMENT '开拍时间',
  `end_time` DOUBLE NOT NULL COMMENT '结拍时间',
  `is_system` BIGINT NOT NULL COMMENT '是否系统拍卖品',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`auction_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='拍卖结算回执（按拍卖 ID 幂等）';

-- 定义: infrastructure/database/game_storage.py:267
DROP TABLE IF EXISTS `back`;
CREATE TABLE `back` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `goods_id` BIGINT NOT NULL COMMENT '[auto] goods 标识',
  `goods_name` TEXT NULL COMMENT '[auto] goods_name',
  `goods_type` TEXT NULL COMMENT '[auto] goods_type',
  `goods_num` BIGINT NULL COMMENT '[auto] goods_num',
  `create_time` TEXT NULL COMMENT '[auto] 创建时间',
  `update_time` TEXT NULL COMMENT '[auto] 最后更新时间',
  `remake` TEXT NULL COMMENT '备注/重铸信息，推断',
  `day_num` BIGINT NULL DEFAULT 0 COMMENT '每日/累计使用次数，推断',
  `all_num` BIGINT NULL DEFAULT 0 COMMENT '[auto] all_num',
  `action_time` TEXT NULL COMMENT '[auto] action_time',
  `state` BIGINT NULL DEFAULT 0 COMMENT '[auto] state',
  `bind_num` BIGINT NULL DEFAULT 0 COMMENT '[auto] bind_num'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='背包';

-- 定义: features/back/migrations.py:5
DROP TABLE IF EXISTS `back_feature_migrations`;
CREATE TABLE `back_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本标识，如 `back.001`',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='背包功能旧版迁移版本标记表';

-- 定义: features/back/migrations.py:39
DROP TABLE IF EXISTS `back_item_use_operations`;
CREATE TABLE `back_item_use_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID',
  `quantity` BIGINT NOT NULL COMMENT '使用数量',
  `item_remaining` BIGINT NOT NULL COMMENT '使用后该物品剩余数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='通用物品使用的幂等回执';

-- 定义: features/back/repair_repository.py:102
DROP TABLE IF EXISTS `backpack_repair_tasks`;
CREATE TABLE `backpack_repair_tasks` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '修复操作 ID，同时作为任务 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON，用于幂等比对',
  `catalog_json` JSON NOT NULL COMMENT '修复时使用的物品目录快照（来自 `data/*.json` 物品定义）（推断）',
  `max_goods_num` BIGINT NOT NULL COMMENT '修复时背包最大格数上限',
  `targets_json` JSON NOT NULL COMMENT '待修复目标物品列表 JSON',
  `next_index` BIGINT NOT NULL DEFAULT 0 COMMENT '下一次批处理起始下标',
  `total` BIGINT NOT NULL COMMENT '目标总数',
  `quantity_fixed` BIGINT NOT NULL DEFAULT 0 COMMENT '已修正数量的物品数',
  `bind_fixed` BIGINT NOT NULL DEFAULT 0 COMMENT '已修正绑定状态的物品数',
  `name_fixed` BIGINT NOT NULL DEFAULT 0 COMMENT '已修正名称的物品数',
  `equipment_fixed` BIGINT NOT NULL DEFAULT 0 COMMENT '已修正装备信息的物品数',
  `missing_definitions` BIGINT NOT NULL DEFAULT 0 COMMENT '目录中缺失定义的物品数',
  `details_json` JSON NOT NULL DEFAULT '[]' COMMENT '每条修复明细 JSON 数组',
  `status` TEXT NOT NULL DEFAULT 'running' COMMENT '任务状态，取值 `running` / `completed`',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '最近一次批处理更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='背包批量修复任务进度与结果';

-- 定义: features/bank/migrations.py:121
DROP TABLE IF EXISTS `bank_account_legacy_migration_audit`;
CREATE TABLE `bank_account_legacy_migration_audit` (
  `source_table` VARCHAR(191) NOT NULL COMMENT '旧来源表名',
  `source_rows` BIGINT NOT NULL COMMENT '旧表行数',
  `imported_rows` BIGINT NOT NULL COMMENT '导入行数',
  `retained_rows` BIGINT NOT NULL COMMENT '保留（未覆盖）的行数',
  `applied_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '执行时间',
  PRIMARY KEY (`source_table`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='旧钱庄数据迁移审计';

-- 定义: features/bank/migrations.py:21
DROP TABLE IF EXISTS `bank_account_operations`;
CREATE TABLE `bank_account_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `deposited` BIGINT NOT NULL COMMENT '本次存入金额（取出时含义待确认）',
  `interest` BIGINT NOT NULL COMMENT '利息金额',
  `wallet_after` BIGINT NOT NULL COMMENT '变动后钱包灵石',
  `saved_after` BIGINT NOT NULL COMMENT '变动后存款',
  `created_at` TEXT NOT NULL COMMENT '创建时间（应用层写入）',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='钱庄账户变动回执（含本金与利息）';

-- 定义: features/bank/migrations.py:16
DROP TABLE IF EXISTS `bank_accounts`;
CREATE TABLE `bank_accounts` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `saved_stone` BIGINT NOT NULL COMMENT '存款本金',
  `bank_level` TEXT NOT NULL COMMENT '银行等级（取值来自钱庄配置，待确认）',
  `updated_at` TEXT NOT NULL COMMENT '更新时间（应用层写入）',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家钱庄存款账户';

-- 定义: features/bank/transaction_service.py:49
DROP TABLE IF EXISTS `bank_deposit_operations`;
CREATE TABLE `bank_deposit_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `deposited` BIGINT NOT NULL COMMENT '存入金额',
  `interest` BIGINT NOT NULL COMMENT '利息',
  `wallet_stone` BIGINT NOT NULL COMMENT '存入后钱包灵石',
  `saved_stone` BIGINT NOT NULL COMMENT '存入后存款',
  `saved_at` TEXT NOT NULL COMMENT '存入时间（应用层写入）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='钱庄存入操作的幂等回执';

-- 定义: features/bank/migrations.py:9
DROP TABLE IF EXISTS `bank_feature_migrations`;
CREATE TABLE `bank_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本号，如 `bank.001`',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='钱庄功能迁移版本记录';

-- 定义: compatibility/legacy_bank_upgrade_interest.py:184
DROP TABLE IF EXISTS `bank_interest_operations`;
CREATE TABLE `bank_interest_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `interest` BIGINT NOT NULL COMMENT '[auto] interest（NOT NULL）',
  `wallet_stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `saved_at` TEXT NOT NULL COMMENT '[auto] saved_at（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='钱庄利息结算的幂等回执';

-- 定义: compatibility/legacy_bank_upgrade_interest.py:43
DROP TABLE IF EXISTS `bank_upgrade_operations`;
CREATE TABLE `bank_upgrade_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `cost` BIGINT NOT NULL COMMENT '[auto] cost（NOT NULL）',
  `wallet_stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `bank_level` TEXT NOT NULL COMMENT '[auto] 等级',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='钱庄升级的幂等回执';

-- 定义: features/bank/transaction_service.py:224
DROP TABLE IF EXISTS `bank_withdrawal_operations`;
CREATE TABLE `bank_withdrawal_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `withdrawn` BIGINT NOT NULL COMMENT '取出金额',
  `interest` BIGINT NOT NULL COMMENT '利息',
  `wallet_stone` BIGINT NOT NULL COMMENT '取出后钱包灵石',
  `saved_stone` BIGINT NOT NULL COMMENT '取出后存款',
  `saved_at` TEXT NOT NULL COMMENT '取出时间（应用层写入，列名沿用）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='钱庄取出操作的幂等回执';

-- 定义: features/base/migrations.py:5
DROP TABLE IF EXISTS `base_feature_migrations`;
CREATE TABLE `base_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='base 领域迁移版本';

-- 定义: features/back/pet_egg_repository.py:46
DROP TABLE IF EXISTS `batch_pet_egg_use_operations`;
CREATE TABLE `batch_pet_egg_use_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `item_id` BIGINT NOT NULL COMMENT '宠物蛋物品 ID',
  `quantity` BIGINT NOT NULL COMMENT '使用的蛋数量',
  `pets_json` JSON NOT NULL COMMENT '生成的宠物列表 JSON（已写入 `player_pet_item` 的记录）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='批量使用宠物蛋的幂等回执';

-- 定义: features/beg/repository.py:40
DROP TABLE IF EXISTS `beg_daily_reward_operations`;
CREATE TABLE `beg_daily_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `stone_reward` BIGINT NOT NULL COMMENT '本次奖励',
  `stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='乞讨每日奖励回执';

-- 定义: features/beg/migrations.py:8
DROP TABLE IF EXISTS `beg_feature_migrations`;
CREATE TABLE `beg_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='beg 领域迁移版本';

-- 定义: compatibility/legacy_back_blessed_flag_replace.py:47
DROP TABLE IF EXISTS `blessed_flag_replace_operations`;
CREATE TABLE `blessed_flag_replace_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `result_json` JSON NOT NULL COMMENT '保存结果 JSON（含 user_id、item_id、previous_level、current_level、herb_speed、quantity）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='福地标记替换的幂等回执';

-- 定义: features/buff/operation_schema.py:15
DROP TABLE IF EXISTS `blessed_spot_operations`;
CREATE TABLE `blessed_spot_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `action` TEXT NOT NULL COMMENT '[auto] action（NOT NULL）',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='福地操作回执';

-- 定义: features/boss/migrations.py:5
DROP TABLE IF EXISTS `boss_feature_migrations`;
CREATE TABLE `boss_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='世界 BOSS 功能迁移标记';

-- 定义: features/boss/transaction_service.py:93
DROP TABLE IF EXISTS `boss_purchase_operations`;
CREATE TABLE `boss_purchase_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `quantity` BIGINT NOT NULL COMMENT '购买数量',
  `cost` BIGINT NOT NULL COMMENT '消耗货币',
  `integral` BIGINT NOT NULL COMMENT '购买后 BOSS 积分余额（推断）',
  `purchased` BIGINT NOT NULL COMMENT '购买后累计购买数（推断）',
  `inventory` BIGINT NOT NULL COMMENT '购买后背包数量',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='世界 BOSS 商品购买回执';

-- 定义: features/boss/transaction_service.py:1383
DROP TABLE IF EXISTS `boss_reward_operations`;
CREATE TABLE `boss_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求数组（user_id, 快照值..., item_name, item_type, item_bind）',
  `exp` BIGINT NOT NULL COMMENT '本次获得经验',
  `stone` BIGINT NOT NULL COMMENT '本次获得灵石',
  `integral` BIGINT NOT NULL COMMENT '本次获得 BOSS 积分',
  `item_quantity` BIGINT NOT NULL COMMENT '本次获得道具数量',
  `total_exp` BIGINT NOT NULL COMMENT '领取后总经验',
  `wallet_stone` BIGINT NOT NULL COMMENT '领取后灵石余额',
  `daily_stone` BIGINT NOT NULL COMMENT '领取后 `boss.boss_stone`',
  `daily_integral` BIGINT NOT NULL COMMENT '领取后 `boss_limit.integral`',
  `total_integral` BIGINT NOT NULL COMMENT '领取后 `boss.boss_integral`',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='世界 BOSS 奖励领取回执';

-- 定义: compatibility/legacy_back_breakthrough_rate_item.py:34
DROP TABLE IF EXISTS `breakthrough_rate_item_operations`;
CREATE TABLE `breakthrough_rate_item_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID',
  `quantity` BIGINT NOT NULL COMMENT '使用数量',
  `rate_gain` BIGINT NOT NULL COMMENT '突破率增加值',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='突破率物品使用的幂等回执';

-- 定义: features/buff/migrations.py:9
DROP TABLE IF EXISTS `buff_feature_migrations`;
CREATE TABLE `buff_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='buff 领域迁移版本';

-- 定义: infrastructure/database/game_storage.py:285
DROP TABLE IF EXISTS `buffinfo`;
CREATE TABLE `buffinfo` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '[auto] 主键',
  `user_id` TEXT NULL DEFAULT 0 COMMENT '[auto] 玩家 QQ 号',
  `main_buff` BIGINT NULL DEFAULT 0 COMMENT '主/副 Buff',
  `sec_buff` BIGINT NULL DEFAULT 0 COMMENT '[auto] sec_buff',
  `effect1_buff` BIGINT NULL DEFAULT 0 COMMENT '各类效果 Buff',
  `effect2_buff` BIGINT NULL DEFAULT 0 COMMENT '[auto] effect2_buff',
  `faqi_buff` BIGINT NULL DEFAULT 0 COMMENT '[auto] faqi_buff',
  `fabao_weapon` BIGINT NULL DEFAULT 0 COMMENT '[auto] fabao_weapon',
  `sub_buff` BIGINT NULL DEFAULT 0 COMMENT '[auto] sub_buff',
  `armor_buff` BIGINT NULL DEFAULT 0 COMMENT '[auto] armor_buff',
  `atk_buff` BIGINT NULL DEFAULT 0 COMMENT '[auto] atk_buff',
  `blessed_spot` BIGINT NULL DEFAULT 0 COMMENT '[auto] blessed_spot',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家 Buff';

-- 定义: features/buff/migrations.py:148
DROP TABLE IF EXISTS `closing_enter_operations`;
CREATE TABLE `closing_enter_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='进入闭关回执';

-- 定义: features/buff/transaction_service.py:2567
DROP TABLE IF EXISTS `closing_settlement_operations`;
CREATE TABLE `closing_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='闭关结算回执';

-- 定义: features/combat_settlement/migrations.py:7
DROP TABLE IF EXISTS `combat_settlement_feature_migrations`;
CREATE TABLE `combat_settlement_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='战斗结算功能迁移标记';

-- 定义: features/compensation/migrations.py:218
DROP TABLE IF EXISTS `compensation_definition_operations`;
CREATE TABLE `compensation_definition_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `action` TEXT NOT NULL COMMENT '动作（增/删/改，取值待确认）',
  `record_id` TEXT NOT NULL DEFAULT '' COMMENT '目标记录 ID',
  `version` BIGINT NOT NULL DEFAULT 0 COMMENT '目标版本',
  `outcome` TEXT NOT NULL COMMENT '处理结果',
  `removed_definitions` BIGINT NOT NULL DEFAULT 0 COMMENT '删除的定义数',
  `removed_claims` BIGINT NOT NULL DEFAULT 0 COMMENT '删除的领取记录数',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  `result_json` JSON NOT NULL DEFAULT '{}' COMMENT '结果 JSON',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='补偿定义增删改操作的幂等回执';

-- 定义: features/compensation/migrations.py:209
DROP TABLE IF EXISTS `compensation_definition_revisions`;
CREATE TABLE `compensation_definition_revisions` (
  `record_id` VARCHAR(191) NOT NULL COMMENT '补偿记录 ID',
  `last_version` BIGINT NOT NULL COMMENT '最新版本号',
  PRIMARY KEY (`record_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='补偿定义版本号';

-- 定义: features/compensation/migrations.py:213
DROP TABLE IF EXISTS `compensation_definitions`;
CREATE TABLE `compensation_definitions` (
  `record_id` VARCHAR(191) NOT NULL COMMENT '补偿记录 ID',
  `version` BIGINT NOT NULL COMMENT '版本号',
  `record_json` JSON NOT NULL COMMENT '定义内容 JSON',
  `created_at` TEXT NOT NULL COMMENT '创建/更新时间',
  `updated_at` TEXT NOT NULL COMMENT '创建/更新时间',
  PRIMARY KEY (`record_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='补偿定义（JSON）';

-- 定义: features/compensation/migrations.py:12
DROP TABLE IF EXISTS `compensation_feature_migrations`;
CREATE TABLE `compensation_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本号',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='补偿功能迁移版本记录';

-- 定义: features/compensation/migrations.py:235
DROP TABLE IF EXISTS `compensation_legacy_migrations`;
CREATE TABLE `compensation_legacy_migrations` (
  `migration_key` VARCHAR(191) NOT NULL COMMENT '迁移标识',
  `definitions_payload` JSON NOT NULL COMMENT '旧定义数据载荷',
  `claims_payload` JSON NOT NULL COMMENT '旧领取数据载荷',
  `migrated_at` TEXT NOT NULL COMMENT '迁移时间',
  PRIMARY KEY (`migration_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='旧补偿数据迁移快照';

-- 定义: features/compensation/migrations.py:375
DROP TABLE IF EXISTS `compensation_reward_catalog_migrations`;
CREATE TABLE `compensation_reward_catalog_migrations` (
  `migration_key` VARCHAR(191) NOT NULL COMMENT '迁移标识',
  `gift_definitions_sha256` TEXT NOT NULL COMMENT '礼包定义哈希',
  `gift_claims_sha256` TEXT NOT NULL COMMENT '礼包领取数据哈希',
  `redeem_definitions_sha256` TEXT NOT NULL COMMENT '兑换码定义哈希',
  `redeem_claims_sha256` TEXT NOT NULL COMMENT '兑换码领取数据哈希',
  `definitions_imported` BIGINT NOT NULL COMMENT '导入的定义数',
  `claims_imported` BIGINT NOT NULL COMMENT '导入的领取数',
  `migrated_at` TEXT NOT NULL COMMENT '迁移时间',
  PRIMARY KEY (`migration_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='旧礼包/兑换码数据迁移审计';

-- 定义: features/compensation/migrations.py:364
DROP TABLE IF EXISTS `compensation_reward_definition_revisions`;
CREATE TABLE `compensation_reward_definition_revisions` (
  `reward_type` VARCHAR(191) NOT NULL COMMENT '奖励类型',
  `record_id` VARCHAR(191) NOT NULL COMMENT '记录 ID',
  `last_version` BIGINT NOT NULL COMMENT '最新版本号',
  PRIMARY KEY (`reward_type`, `record_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='奖励目录定义版本号';

-- 定义: features/compensation/migrations.py:369
DROP TABLE IF EXISTS `compensation_reward_definitions`;
CREATE TABLE `compensation_reward_definitions` (
  `reward_type` VARCHAR(191) NOT NULL COMMENT '奖励类型',
  `record_id` VARCHAR(191) NOT NULL COMMENT '记录 ID',
  `version` BIGINT NOT NULL COMMENT '版本号',
  `record_json` JSON NOT NULL COMMENT '定义内容 JSON',
  `created_at` TEXT NOT NULL COMMENT '创建/更新时间',
  `updated_at` TEXT NOT NULL COMMENT '创建/更新时间',
  PRIMARY KEY (`reward_type`, `record_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='奖励目录定义（按奖励类型）';

-- 定义: compatibility/legacy_base_breakthrough.py:87
DROP TABLE IF EXISTS `continuous_breakthrough_operations`;
CREATE TABLE `continuous_breakthrough_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `from_level` TEXT NOT NULL COMMENT '[auto] 等级',
  `to_level` TEXT NOT NULL COMMENT '[auto] 等级',
  `attempts` BIGINT NOT NULL COMMENT '[auto] attempts（NOT NULL）',
  `fail_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `exp_loss` BIGINT NOT NULL COMMENT '[auto] exp_loss（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='连续突破的幂等回执';

-- 定义: compatibility/legacy_base_breakthrough.py:104
DROP TABLE IF EXISTS `continuous_tribulation_operations`;
CREATE TABLE `continuous_tribulation_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `from_level` TEXT NOT NULL COMMENT '[auto] 等级',
  `to_level` TEXT NOT NULL COMMENT '[auto] 等级',
  `attempts` BIGINT NOT NULL COMMENT '[auto] attempts（NOT NULL）',
  `fail_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `item_id` BIGINT NOT NULL COMMENT '[auto] item 标识',
  `item_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `exp_gain` BIGINT NOT NULL COMMENT '[auto] exp_gain（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='连续渡劫突破的幂等回执';

-- 定义: compatibility/legacy_back_cultivation_item.py:32
DROP TABLE IF EXISTS `cultivation_item_operations`;
CREATE TABLE `cultivation_item_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID',
  `quantity` BIGINT NOT NULL COMMENT '使用数量',
  `exp_gain` BIGINT NOT NULL COMMENT '获得修为',
  `hp_gain` BIGINT NOT NULL COMMENT '获得气血',
  `mp_gain` BIGINT NOT NULL COMMENT '获得真元',
  `atk_gain` BIGINT NOT NULL COMMENT '获得攻击',
  `power_multiplier` DOUBLE NOT NULL COMMENT '计算时使用的战力/修为倍率（推断）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='修为物品使用的幂等回执';

-- 定义: features/lunhui/transaction_service.py:38
DROP TABLE IF EXISTS `cultivation_reset_operations`;
CREATE TABLE `cultivation_reset_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `reset_exp` BIGINT NOT NULL COMMENT '[auto] 经验值',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='轮回重置回执';

-- 定义: features/daily_fortune/repository.py:11
DROP TABLE IF EXISTS `daily_fortune_claims`;
CREATE TABLE `daily_fortune_claims` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `fortune_date` VARCHAR(191) NOT NULL COMMENT '运势日期（YYYY-MM-DD）',
  `score` BIGINT NOT NULL COMMENT '运势分数 1~100（`random_source.randint(1, 100)`）',
  `title` TEXT NOT NULL COMMENT '运势标题',
  `message` TEXT NOT NULL COMMENT '运势文案',
  `operation_id` TEXT NOT NULL COMMENT '产生该记录的操作 ID',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  PRIMARY KEY (`user_id`, `fortune_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='每日运势领取记录';

-- 定义: compatibility/legacy_map_transactions.py:1731
DROP TABLE IF EXISTS `dao_record`;
CREATE TABLE `dao_record` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `total` BIGINT NOT NULL DEFAULT 0 COMMENT '总场次',
  `win` BIGINT NOT NULL DEFAULT 0 COMMENT '胜场',
  `lose` BIGINT NOT NULL DEFAULT 0 COMMENT '负场',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家切磋胜负统计';

-- 定义: compatibility/legacy_demon_attack_settlement.py:52
DROP TABLE IF EXISTS `demon_attack_settlement_operations`;
CREATE TABLE `demon_attack_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='魔修入侵攻击结算回执';

-- 定义: compatibility/legacy_demon_claim.py:33
DROP TABLE IF EXISTS `demon_claim_operations`;
CREATE TABLE `demon_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `stone` BIGINT NOT NULL DEFAULT 0 COMMENT '本次获得灵石',
  `exp` BIGINT NOT NULL DEFAULT 0 COMMENT '本次获得经验',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='魔修入侵领奖回执';

-- 定义: compatibility/legacy_demon_event_lifecycle.py:58
DROP TABLE IF EXISTS `demon_event_lifecycle_operations`;
CREATE TABLE `demon_event_lifecycle_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='魔修入侵事件生命周期回执';

-- 定义: compatibility/legacy_demon_wave_refresh.py:61
DROP TABLE IF EXISTS `demon_wave_refresh_operations`;
CREATE TABLE `demon_wave_refresh_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='魔修入侵波次刷新回执';

-- 定义: compatibility/legacy_base_destiny_tribulation.py:89
DROP TABLE IF EXISTS `destiny_tribulation_operations`;
CREATE TABLE `destiny_tribulation_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `target_level` TEXT NOT NULL COMMENT '[auto] 等级',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天命渡劫的幂等回执';

-- 定义: compatibility/legacy_base_breakthrough.py:54
DROP TABLE IF EXISTS `direct_breakthrough_operations`;
CREATE TABLE `direct_breakthrough_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `outcome` TEXT NOT NULL COMMENT '突破结果（成功/失败，推断）',
  `from_level` TEXT NOT NULL COMMENT '突破前后境界',
  `to_level` TEXT NOT NULL COMMENT '突破前后境界',
  `exp_loss` BIGINT NOT NULL COMMENT '失败损失修为',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '写入时间',
  `payload` JSON NOT NULL DEFAULT '' COMMENT '请求快照',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='直接突破回执';

-- 定义: features/base/migrations.py:67
DROP TABLE IF EXISTS `direct_breakthrough_plans`;
CREATE TABLE `direct_breakthrough_plans` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '计划内容',
  `effects_message` TEXT NOT NULL DEFAULT '' COMMENT '[auto] effects_message（NOT NULL）',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='突破效果计划快照';

-- 定义: features/base/migrations.py:71
DROP TABLE IF EXISTS `direct_breakthrough_relation_rewards`;
CREATE TABLE `direct_breakthrough_relation_rewards` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '[auto] event 标识',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  PRIMARY KEY (`event_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='突破关系奖励事件回执';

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
  `created_at` VARCHAR(191) NOT NULL COMMENT '[auto] 创建时间',
  `updated_at` TEXT NOT NULL COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`event_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='领域事件发件箱';

-- 定义: compatibility/legacy_dongfu_transactions.py:148
DROP TABLE IF EXISTS `dongfu_accelerate_operations`;
CREATE TABLE `dongfu_accelerate_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='洞府加速回执';

-- 定义: compatibility/legacy_dongfu_transactions.py:502
DROP TABLE IF EXISTS `dongfu_array_upgrade_operations`;
CREATE TABLE `dongfu_array_upgrade_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `level` BIGINT NOT NULL COMMENT '升级后的阵法等级',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='洞府阵法升级回执';

-- 定义: compatibility/legacy_dongfu_transactions.py:332
DROP TABLE IF EXISTS `dongfu_expansion_operations`;
CREATE TABLE `dongfu_expansion_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `previous_count` BIGINT NOT NULL COMMENT '扩建前地块数',
  `current_count` BIGINT NOT NULL COMMENT '扩建后地块数',
  `deed_cost` BIGINT NOT NULL COMMENT '消耗的地契数量（推断）',
  `stone_cost` BIGINT NOT NULL COMMENT '消耗灵石数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='洞府扩建回执';

-- 定义: features/dongfu/migrations.py:6
DROP TABLE IF EXISTS `dongfu_feature_migrations`;
CREATE TABLE `dongfu_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本，写入 `legacy.dongfu.001`',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='洞府功能旧版迁移版本标记表';

-- 定义: compatibility/legacy_dongfu_transactions.py:256
DROP TABLE IF EXISTS `dongfu_fertilize_operations`;
CREATE TABLE `dongfu_fertilize_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='洞府施肥回执';

-- 定义: compatibility/legacy_dongfu_transactions.py:649
DROP TABLE IF EXISTS `dongfu_harvest_operations`;
CREATE TABLE `dongfu_harvest_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `rewards` TEXT NOT NULL COMMENT '收获奖励 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='洞府收获回执';

-- 定义: compatibility/legacy_dongfu_transactions.py:945
DROP TABLE IF EXISTS `dongfu_infiltrate_failure_operations`;
CREATE TABLE `dongfu_infiltrate_failure_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `infiltrate_left` BIGINT NOT NULL COMMENT '[auto] infiltrate_left（NOT NULL）',
  `intrude_left` BIGINT NOT NULL COMMENT '[auto] intrude_left（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='洞府潜入失败回执';

-- 定义: compatibility/legacy_dongfu_transactions.py:851
DROP TABLE IF EXISTS `dongfu_infiltrate_success_operations`;
CREATE TABLE `dongfu_infiltrate_success_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `infiltrate_left` BIGINT NOT NULL COMMENT '操作后剩余潜入次数',
  `intrude_left` BIGINT NOT NULL COMMENT '操作后目标剩余被入侵次数（推断）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='洞府潜入成功回执';

-- 定义: features/dongfu/migrations.py:50
DROP TABLE IF EXISTS `dongfu_infiltration_operations`;
CREATE TABLE `dongfu_infiltration_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='洞府潜入事件重放计划回执';

-- 定义: compatibility/legacy_dongfu_transactions.py:552
DROP TABLE IF EXISTS `dongfu_patrol_operations`;
CREATE TABLE `dongfu_patrol_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `patrol_count` BIGINT NOT NULL COMMENT '操作后当日巡逻次数',
  `patrol_guard` BIGINT NOT NULL COMMENT '操作后巡逻守卫数（推断：可抵挡入侵次数）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='洞府巡逻回执';

-- 定义: compatibility/legacy_dongfu_transactions.py:38
DROP TABLE IF EXISTS `dongfu_plant_operations`;
CREATE TABLE `dongfu_plant_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='洞府种植回执';

-- 定义: compatibility/legacy_dongfu_transactions.py:789
DROP TABLE IF EXISTS `dongfu_visit_reward_operations`;
CREATE TABLE `dongfu_visit_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `gain` BIGINT NOT NULL DEFAULT 0 COMMENT '获得奖励数值',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='洞府拜访奖励回执';

-- 定义: features/dufang/migrations.py:110
DROP TABLE IF EXISTS `dufang_bet_operations`;
CREATE TABLE `dufang_bet_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `cost` BIGINT NOT NULL COMMENT '下注金额',
  `wallet_stone` BIGINT NOT NULL COMMENT '下注后钱包灵石',
  `bet_id` TEXT NOT NULL COMMENT '创建的下注 ID',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='赌坊下注操作的幂等回执';

-- 定义: features/dufang/migrations.py:146
DROP TABLE IF EXISTS `dufang_bet_resolutions`;
CREATE TABLE `dufang_bet_resolutions` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `plan_json` JSON NOT NULL COMMENT '结算计划 JSON',
  `created_at` TEXT NOT NULL COMMENT '创建时间（应用层写入）',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='赌坊结算计划（幂等）';

-- 定义: features/dufang/migrations.py:105
DROP TABLE IF EXISTS `dufang_bets`;
CREATE TABLE `dufang_bets` (
  `bet_id` VARCHAR(191) NOT NULL COMMENT '下注 ID',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `cost` BIGINT NOT NULL COMMENT '下注金额',
  `status` TEXT NOT NULL COMMENT '下注状态（取值待确认）',
  `placed_at` VARCHAR(191) NOT NULL COMMENT '下注时间',
  `settled_at` TEXT NULL COMMENT '结算时间（未结算为空）',
  PRIMARY KEY (`bet_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='赌坊下注记录';

-- 定义: features/dufang/migrations.py:7
DROP TABLE IF EXISTS `dufang_feature_migrations`;
CREATE TABLE `dufang_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本号',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='赌坊功能迁移版本记录';

-- 定义: features/dufang/migrations.py:116
DROP TABLE IF EXISTS `dufang_payout_operations`;
CREATE TABLE `dufang_payout_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `wallet_stone` BIGINT NOT NULL COMMENT '派彩后钱包灵石',
  `gain` BIGINT NOT NULL COMMENT '盈利金额',
  `loss` BIGINT NOT NULL COMMENT '亏损金额',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='赌坊派彩操作的幂等回执';

-- 定义: features/dufang/migrations.py:185
DROP TABLE IF EXISTS `dufang_player_operation_receipts`;
CREATE TABLE `dufang_player_operation_receipts` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `event_type` VARCHAR(191) NOT NULL COMMENT '事件类型',
  `payload_json` JSON NOT NULL COMMENT '事件内容 JSON',
  `created_at` TEXT NOT NULL COMMENT '创建时间（应用层写入）',
  PRIMARY KEY (`operation_id`, `event_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='player.db 侧赌坊事件处理回执';

-- 定义: features/dufang/migrations.py:150
DROP TABLE IF EXISTS `dufang_player_outbox`;
CREATE TABLE `dufang_player_outbox` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '事件 ID',
  `operation_id` VARCHAR(191) NOT NULL COMMENT '来源操作 ID',
  `event_type` VARCHAR(191) NOT NULL COMMENT '事件类型',
  `payload_json` JSON NOT NULL COMMENT '事件内容 JSON',
  `status` VARCHAR(191) NOT NULL DEFAULT 'pending' COMMENT '投递状态（其他取值待确认）',
  `created_at` VARCHAR(191) NOT NULL COMMENT '创建/更新时间（应用层写入）',
  `updated_at` TEXT NOT NULL COMMENT '创建/更新时间（应用层写入）',
  PRIMARY KEY (`event_id`),
  UNIQUE KEY `uk_operation_id_event_type` (`operation_id`, `event_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='待投递到 player.db 的赌坊事件发件箱';

-- 定义: features/dufang/migrations.py:14
DROP TABLE IF EXISTS `dufang_share_operations`;
CREATE TABLE `dufang_share_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `source_id` TEXT NOT NULL COMMENT '事件来源 ID（推断）',
  `event_type` TEXT NOT NULL COMMENT '事件类型',
  `event_title` TEXT NOT NULL COMMENT '事件标题',
  `event_description` TEXT NOT NULL COMMENT '事件描述',
  `effect_amount` BIGINT NOT NULL COMMENT '事件影响金额',
  `bonus_percent` BIGINT NOT NULL COMMENT '分红比例（百分比）',
  `total` BIGINT NOT NULL COMMENT '目标玩家总数',
  `completed` BIGINT NOT NULL DEFAULT 0 COMMENT '已处理数',
  `total_amount` BIGINT NOT NULL DEFAULT 0 COMMENT '累计发放金额',
  `status` TEXT NOT NULL DEFAULT 'running' COMMENT '批次状态',
  `created_at` TEXT NOT NULL COMMENT '创建/更新时间（应用层写入）',
  `updated_at` TEXT NOT NULL COMMENT '创建/更新时间（应用层写入）',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='赌坊分红操作主表';

-- 定义: features/dufang/migrations.py:95
DROP TABLE IF EXISTS `dufang_share_player_receipts`;
CREATE TABLE `dufang_share_player_receipts` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '分红操作 ID',
  `target_id` VARCHAR(191) NOT NULL COMMENT '目标玩家 QQ',
  `source_id` TEXT NOT NULL COMMENT '事件来源 ID',
  `event_type` TEXT NOT NULL COMMENT '事件类型',
  `amount` BIGINT NOT NULL COMMENT '入账金额',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`operation_id`, `target_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家侧分红入账回执';

-- 定义: features/dufang/migrations.py:22
DROP TABLE IF EXISTS `dufang_share_progress`;
CREATE TABLE `dufang_share_progress` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '所属分红操作',
  `ordinal` BIGINT NOT NULL COMMENT '目标序号',
  `target_id` VARCHAR(191) NOT NULL COMMENT '目标玩家 QQ',
  `target_name` TEXT NOT NULL COMMENT '目标玩家名称',
  `status` VARCHAR(191) NOT NULL DEFAULT 'pending' COMMENT '处理状态',
  `actual_amount` BIGINT NOT NULL DEFAULT 0 COMMENT '实发金额',
  `wallet_stone` BIGINT NOT NULL DEFAULT 0 COMMENT '处理后钱包灵石',
  `reason` TEXT NOT NULL DEFAULT '' COMMENT '未发放原因',
  `updated_at` TEXT NOT NULL COMMENT '更新时间（应用层写入）',
  PRIMARY KEY (`operation_id`, `target_id`),
  UNIQUE KEY `uk_operation_id_ordinal` (`operation_id`, `ordinal`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='赌坊分红逐玩家进度';

-- 定义: features/dufang/migrations.py:204
DROP TABLE IF EXISTS `dufang_sharing_preferences`;
CREATE TABLE `dufang_sharing_preferences` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `enabled_at` TEXT NOT NULL COMMENT '开启分享的时间（推断：存在记录即开启）',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家分红分享开关';

-- 定义: compatibility/legacy_dungeon_explore.py:107
DROP TABLE IF EXISTS `dungeon_explore_operations`;
CREATE TABLE `dungeon_explore_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `request_identity` TEXT NOT NULL COMMENT '请求身份键（玩家与请求内容标识，推断）',
  `phase` TEXT NOT NULL COMMENT '当前阶段',
  `prepared_json` JSON NOT NULL DEFAULT '{}' COMMENT '准备阶段结果',
  `result_status` JSON NOT NULL DEFAULT '' COMMENT '结算状态',
  `result_json` JSON NOT NULL DEFAULT '{}' COMMENT '结算结果',
  `current_layer` BIGINT NOT NULL DEFAULT 0 COMMENT '当前层数',
  `dungeon_status` TEXT NOT NULL DEFAULT '' COMMENT '秘境状态',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '更新时间',
  `intent_json` JSON NOT NULL DEFAULT '{}' COMMENT '结算前输入快照',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境探索多阶段回执';

-- 定义: features/dungeon/migrations.py:14
DROP TABLE IF EXISTS `dungeon_feature_migrations`;
CREATE TABLE `dungeon_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境功能迁移标记';

-- 定义: compatibility/legacy_dungeon_reset.py:160
DROP TABLE IF EXISTS `dungeon_global_state`;
CREATE TABLE `dungeon_global_state` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `dungeon_id` TEXT NULL COMMENT '秘境 ID',
  `dungeon_name` TEXT NULL COMMENT '秘境名',
  `date` TEXT NULL COMMENT '日期',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='当前秘境全局状态';

-- 定义: compatibility/legacy_dungeon_purchase.py:109
DROP TABLE IF EXISTS `dungeon_purchase_operations`;
CREATE TABLE `dungeon_purchase_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `result_status` JSON NOT NULL DEFAULT 'applied' COMMENT '回执状态',
  `quantity` BIGINT NOT NULL DEFAULT 0 COMMENT '购买数量',
  `cost` BIGINT NOT NULL DEFAULT 0 COMMENT '消耗货币',
  `stone` BIGINT NOT NULL DEFAULT 0 COMMENT '购买后灵石余额',
  `inventory` BIGINT NOT NULL DEFAULT 0 COMMENT '购买后背包数量',
  `response` TEXT NOT NULL DEFAULT '' COMMENT '玩家可见回复文本',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境商品购买回执';

-- 定义: compatibility/legacy_dungeon_reset.py:174
DROP TABLE IF EXISTS `dungeon_reset_operations`;
CREATE TABLE `dungeon_reset_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `business_date` VARCHAR(191) NOT NULL COMMENT '业务日期',
  `generation` BIGINT NOT NULL COMMENT '重置代际号',
  `source` TEXT NOT NULL COMMENT '触发来源（默认 `legacy`）',
  `dungeon_snapshot` JSON NOT NULL COMMENT '新秘境快照 JSON',
  `result_json` JSON NOT NULL COMMENT '结果 JSON',
  `status` TEXT NOT NULL COMMENT '状态',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境重置批处理回执';

-- 定义: compatibility/legacy_dungeon_reward.py:43
DROP TABLE IF EXISTS `dungeon_reward_operations`;
CREATE TABLE `dungeon_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='副本奖励发放的幂等回执';

-- 定义: compatibility/legacy_dungeon_session.py:35
DROP TABLE IF EXISTS `dungeon_session_operations`;
CREATE TABLE `dungeon_session_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `result_status` JSON NOT NULL COMMENT '回执状态',
  `dungeon_status` TEXT NOT NULL COMMENT '会话后秘境状态',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境会话回执';

-- 定义: compatibility/legacy_dungeon_team_transactions.py:155
DROP TABLE IF EXISTS `dungeon_team_exit_operations`;
CREATE TABLE `dungeon_team_exit_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL DEFAULT '' COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL DEFAULT '{}' COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境退队回执';

-- 定义: compatibility/legacy_dungeon_team_transactions.py:114
DROP TABLE IF EXISTS `dungeon_team_invites`;
CREATE TABLE `dungeon_team_invites` (
  `invite_id` VARCHAR(191) NOT NULL COMMENT '邀请 ID',
  `team_id` TEXT NOT NULL DEFAULT '' COMMENT '目标队伍',
  `inviter_id` TEXT NOT NULL DEFAULT '' COMMENT '邀请人',
  `invitee_id` VARCHAR(191) NOT NULL DEFAULT '' COMMENT '被邀请人',
  `group_id` TEXT NOT NULL DEFAULT '' COMMENT '群号',
  `expires_at` DOUBLE NOT NULL DEFAULT 0 COMMENT '过期时间（Unix 秒）',
  `consumed_at` DATETIME(6) NULL DEFAULT NULL COMMENT '被接受/拒绝时间，NULL 表示未处理',
  `status` VARCHAR(191) NOT NULL DEFAULT 'pending' COMMENT '邀请状态',
  `created_at` DOUBLE NOT NULL DEFAULT 0 COMMENT '创建时间（Unix 秒）',
  `resolved_operation_id` TEXT NULL DEFAULT NULL COMMENT '处理该邀请的回执 ID',
  PRIMARY KEY (`invite_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境组队邀请';

-- 定义: compatibility/legacy_dungeon_team_transactions.py:99
DROP TABLE IF EXISTS `dungeon_team_operations`;
CREATE TABLE `dungeon_team_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL DEFAULT '' COMMENT '请求快照',
  `result_status` JSON NOT NULL DEFAULT '' COMMENT '回执状态',
  `team_id` TEXT NOT NULL DEFAULT '' COMMENT '目标队伍',
  `result_json` JSON NOT NULL DEFAULT '{}' COMMENT '结果 JSON',
  `action` TEXT NOT NULL DEFAULT '' COMMENT '操作类型',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境组队操作回执';

-- 定义: compatibility/legacy_base_lottery.py:129
DROP TABLE IF EXISTS `economy_log`;
CREATE TABLE `economy_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '流水号',
  `user_id` VARCHAR(191) NULL COMMENT '玩家；系统级流水可为空',
  `sect_id` BIGINT NULL COMMENT '宗门（宗门相关流水）',
  `source` VARCHAR(191) NOT NULL COMMENT '来源模块（如 sect、sign_in）',
  `action` VARCHAR(191) NOT NULL COMMENT '动作名',
  `stone_delta` BIGINT NOT NULL DEFAULT 0 COMMENT '灵石增减',
  `exp_delta` BIGINT NOT NULL DEFAULT 0 COMMENT '修为增减',
  `sect_contribution_delta` BIGINT NOT NULL DEFAULT 0 COMMENT '宗门贡献增减',
  `sect_scale_delta` BIGINT NOT NULL DEFAULT 0 COMMENT '宗门规模增减',
  `sect_materials_delta` BIGINT NOT NULL DEFAULT 0 COMMENT '宗门材料增减',
  `item_delta` TEXT NOT NULL DEFAULT '[]' COMMENT '物品增减 JSON',
  `detail` TEXT NOT NULL DEFAULT '{}' COMMENT '明细 JSON',
  `trace_id` VARCHAR(191) NULL COMMENT '链路追踪号',
  `created_at` VARCHAR(191) NOT NULL COMMENT '时间',
  `event_id` VARCHAR(191) NULL COMMENT '对应领域事件',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='全仓经济审计流水';

-- 定义: infrastructure/database/economy_operations.py:23
DROP TABLE IF EXISTS `economy_operations`;
CREATE TABLE `economy_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `operation_type` TEXT NOT NULL COMMENT '[auto] operation_type（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='转账幂等回执';

-- 定义: features/entertainment/migrations.py:170
DROP TABLE IF EXISTS `entertainment_feature_migrations`;
CREATE TABLE `entertainment_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='娱乐功能迁移标记';

-- 定义: features/entertainment/migrations.py:192
DROP TABLE IF EXISTS `entertainment_game_room_migrations`;
CREATE TABLE `entertainment_game_room_migrations` (
  `migration_key` VARCHAR(191) NOT NULL COMMENT '固定值 `legacy.entertainment.rooms-json-v1`',
  `snapshot_sha256` JSON NOT NULL COMMENT '导入源目录内容哈希',
  `imported_count` BIGINT NOT NULL COMMENT '导入房间数',
  `ignored_count` BIGINT NOT NULL COMMENT '忽略的无效文件数',
  `snapshot_bytes` BIGINT NOT NULL COMMENT '源文件总字节数',
  `migrated_at` TEXT NOT NULL COMMENT '导入时间',
  PRIMARY KEY (`migration_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='房间快照导入回执';

-- 定义: features/entertainment/migrations.py:181
DROP TABLE IF EXISTS `entertainment_game_rooms`;
CREATE TABLE `entertainment_game_rooms` (
  `game_type` VARCHAR(191) NOT NULL COMMENT '游戏类型',
  `room_id` VARCHAR(191) NOT NULL COMMENT '房间 ID',
  `status` VARCHAR(191) NOT NULL COMMENT '房间状态（按游戏类型校验，如 waiting/playing/finished）',
  `state_json` JSON NOT NULL COMMENT '房间完整状态 JSON（按键排序压缩）',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`game_type`, `room_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='小游戏房间快照';

-- 定义: features/entertainment/migrations.py:222
DROP TABLE IF EXISTS `entertainment_guess_sessions`;
CREATE TABLE `entertainment_guess_sessions` (
  `game_type` VARCHAR(191) NOT NULL CHECK (game_type IN ('number','puzzle')) COMMENT '游戏类型',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `state_json` JSON NOT NULL COMMENT '会话状态 JSON',
  `session_token` TEXT NOT NULL COMMENT '会话令牌，校验回复归属（推断）',
  `expires_at` DOUBLE NOT NULL COMMENT '过期时间（Unix 秒）',
  PRIMARY KEY (`game_type`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='猜数/猜谜会话';

-- 定义: features/entertainment/migrations.py:374
DROP TABLE IF EXISTS `entertainment_newapi_accounts`;
CREATE TABLE `entertainment_newapi_accounts` (
  `account_id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '账号记录 ID',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `position` BIGINT NOT NULL COMMENT '用户内的账号序号（从 1 起）',
  `api_user_id` TEXT NOT NULL COMMENT 'NewAPI 用户 ID（纯数字）',
  `mode` TEXT NOT NULL COMMENT '模式（最长 16）',
  `secret` TEXT NOT NULL COMMENT '访问令牌（敏感）',
  `base_url` TEXT NOT NULL COMMENT '站点地址',
  `label` TEXT NOT NULL COMMENT '备注',
  `auto_checkin` BIGINT NOT NULL COMMENT '是否自动签到（0/1）',
  `extra_json` JSON NOT NULL DEFAULT '{}' COMMENT '旧数据中未识别字段的 JSON',
  PRIMARY KEY (`account_id`),
  UNIQUE KEY `uk_user_id_position` (`user_id`, `position`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='NewAPI 账号绑定';

-- 定义: features/entertainment/migrations.py:385
DROP TABLE IF EXISTS `entertainment_newapi_checkin_history`;
CREATE TABLE `entertainment_newapi_checkin_history` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `position` BIGINT NOT NULL COMMENT '用户内的记录序号',
  `at` TEXT NOT NULL COMMENT '签到时间文本',
  `account_index` BIGINT NOT NULL COMMENT '对应账号序号',
  `api_user_id` TEXT NOT NULL COMMENT 'NewAPI 用户 ID',
  `base_url` TEXT NOT NULL COMMENT '站点地址（规范化）',
  `summary` TEXT NOT NULL COMMENT '结果摘要',
  `source` TEXT NOT NULL COMMENT '来源（`manual`/`auto`）',
  PRIMARY KEY (`user_id`, `position`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='NewAPI 签到历史';

-- 定义: features/entertainment/migrations.py:391
DROP TABLE IF EXISTS `entertainment_newapi_migrations`;
CREATE TABLE `entertainment_newapi_migrations` (
  `migration_key` VARCHAR(191) NOT NULL COMMENT '固定值 `legacy.entertainment.newapi-json-v1`',
  `snapshot_sha256` JSON NOT NULL COMMENT '导入源内容哈希',
  `account_files` BIGINT NOT NULL COMMENT '账号源文件数',
  `history_files` BIGINT NOT NULL COMMENT '历史源文件数',
  `account_rows` BIGINT NOT NULL COMMENT '导入账号行数',
  `history_rows` BIGINT NOT NULL COMMENT '导入历史行数',
  `snapshot_bytes` BIGINT NOT NULL COMMENT '源文件总字节数',
  `migrated_at` TEXT NOT NULL COMMENT '导入时间',
  PRIMARY KEY (`migration_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='NewAPI 导入回执';

-- 定义: compatibility/legacy_back_equipment.py:38
DROP TABLE IF EXISTS `equipment_operations`;
CREATE TABLE `equipment_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `goods_id` BIGINT NOT NULL COMMENT '装备物品 ID',
  `action` TEXT NOT NULL COMMENT '`equip` / `unequip`',
  `previous_id` BIGINT NOT NULL DEFAULT 0 COMMENT '该槽位原来的装备物品 ID，0 表示空',
  `payload` JSON NOT NULL DEFAULT '' COMMENT '请求摘要 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='装备穿/脱的幂等回执';

-- 定义: features/fusion/fusion_service.py:28
DROP TABLE IF EXISTS `fusion_batch_operations`;
CREATE TABLE `fusion_batch_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `outcomes` TEXT NOT NULL COMMENT '每件饰品的融合结果 JSON 数组',
  `successful_count` BIGINT NOT NULL COMMENT '成功数',
  `failed_count` BIGINT NOT NULL COMMENT '失败数',
  `protected_count` BIGINT NOT NULL COMMENT '触发保护数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='批量饰品融合回执';

-- 定义: features/fusion/migrations.py:5
DROP TABLE IF EXISTS `fusion_feature_migrations`;
CREATE TABLE `fusion_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本，写入 `legacy.fusion.001`',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='饰品融合旧版迁移版本标记表';

-- 定义: features/fusion/fusion_service.py:23
DROP TABLE IF EXISTS `fusion_operations`;
CREATE TABLE `fusion_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `successful` BIGINT NOT NULL COMMENT '是否融合成功（0/1）',
  `protected` BIGINT NOT NULL COMMENT '是否触发保护（保护符抵消失败，推断；0/1）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='单次饰品融合回执';

-- 定义: infrastructure/database/game_storage.py:3176
DROP TABLE IF EXISTS `guishi_item`;
CREATE TABLE `guishi_item` (
  `id` VARCHAR(191) NOT NULL COMMENT '[auto] 主键',
  `user_id` TEXT NULL COMMENT '[auto] 玩家 QQ 号',
  `item_id` BIGINT NULL COMMENT '[auto] item 标识',
  `item_name` TEXT NULL COMMENT '[auto] item_name',
  `item_type` TEXT NULL COMMENT '[auto] item_type',
  `price` BIGINT NULL COMMENT '[auto] price',
  `quantity` BIGINT NULL COMMENT '[auto] quantity',
  `filled_quantity` BIGINT NULL DEFAULT 0 COMMENT '[auto] filled_quantity',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='柜市物品';

-- 定义: features/trade/trade_repository.py:1642
DROP TABLE IF EXISTS `guishi_match_operations`;
CREATE TABLE `guishi_match_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `result` JSON NOT NULL COMMENT '撮合结果 JSON（`result.__dict__` 序列化）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='鬼市撮合操作的幂等回执';

-- 定义: compatibility/legacy_guishi_stone.py:52
DROP TABLE IF EXISTS `guishi_stone_operations`;
CREATE TABLE `guishi_stone_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `operation_type` TEXT NOT NULL COMMENT '[auto] operation_type（NOT NULL）',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `amount` BIGINT NOT NULL COMMENT '[auto] 数量/金额',
  `fee` BIGINT NOT NULL COMMENT '[auto] fee（NOT NULL）',
  `actual_amount` BIGINT NOT NULL COMMENT '[auto] 数量/金额',
  `stored_balance` BIGINT NOT NULL COMMENT '[auto] stored_balance（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='鬼市灵石存取的幂等回执';

-- 定义: features/trade/migrations.py:74
DROP TABLE IF EXISTS `guishi_take_item_operations`;
CREATE TABLE `guishi_take_item_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `goods_id` BIGINT NOT NULL COMMENT '物品 ID',
  `item_name` TEXT NOT NULL COMMENT '物品名称',
  `goods_type` TEXT NOT NULL COMMENT '物品类型',
  `quantity` BIGINT NOT NULL COMMENT '取出数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='鬼市取出暂存物品回执';

-- 定义: compatibility/legacy_base_heart_devil_tribulation.py:128
DROP TABLE IF EXISTS `heart_devil_tribulation_operations`;
CREATE TABLE `heart_devil_tribulation_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `successful` BIGINT NOT NULL COMMENT '[auto] successful（NOT NULL）',
  `rate` BIGINT NOT NULL COMMENT '[auto] rate（NOT NULL）',
  `heart_devil_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `item_used` BIGINT NOT NULL COMMENT '[auto] item_used（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='心魔劫渡劫的幂等回执';

-- 定义: features/illusion/repository.py:39
DROP TABLE IF EXISTS `illusion_choice_operations`;
CREATE TABLE `illusion_choice_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `choice_count` BIGINT NOT NULL COMMENT '选择后该选项的计数',
  `result_json` JSON NULL COMMENT '结算结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='幻境选择的幂等回执';

-- 定义: features/illusion/repository.py:34
DROP TABLE IF EXISTS `illusion_choice_stats`;
CREATE TABLE `illusion_choice_stats` (
  `period_key` VARCHAR(191) NOT NULL COMMENT '周期标识',
  `question_index` BIGINT NOT NULL COMMENT '题目下标',
  `choice_index` BIGINT NOT NULL COMMENT '选项下标',
  `choice_count` BIGINT NOT NULL COMMENT '该选项被选次数',
  PRIMARY KEY (`period_key`, `question_index`, `choice_index`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='幻境当期各选项选择计数';

-- 定义: features/illusion/repository.py:28
DROP TABLE IF EXISTS `illusion_choices`;
CREATE TABLE `illusion_choices` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `period_key` VARCHAR(191) NOT NULL COMMENT '周期标识',
  `question_index` BIGINT NOT NULL COMMENT '题目下标',
  `choice_index` BIGINT NOT NULL COMMENT '所选选项下标',
  `selected_option` TEXT NOT NULL COMMENT '所选选项文本',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`user_id`, `period_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='幻境用户当期选择记录';

-- 定义: features/illusion/migrations.py:7
DROP TABLE IF EXISTS `illusion_feature_migrations`;
CREATE TABLE `illusion_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本，写入 `illusion.001`、`legacy.illusion.001`、`illusion.002`',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='幻境旧版迁移版本标记表';

-- 定义: features/illusion/repository.py:25
DROP TABLE IF EXISTS `illusion_legacy_imports`;
CREATE TABLE `illusion_legacy_imports` (
  `import_key` VARCHAR(191) NOT NULL COMMENT '导入标记键',
  PRIMARY KEY (`import_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='幻境旧 JSON 数据一次性导入标记';

-- 定义: features/illusion/repository.py:20
DROP TABLE IF EXISTS `illusion_user_state`;
CREATE TABLE `illusion_user_state` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `period_key` TEXT NOT NULL COMMENT '周期标识（日）',
  `question_index` BIGINT NOT NULL COMMENT '本周期分配到的题目下标（0 起）',
  `today_choice` TEXT NULL COMMENT '当日已选择的选项文本，未选择为 NULL',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '更新时间',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='幻境每日题目与当日选择的用户投影';

-- 定义: features/impart_pk/migrations.py:34
DROP TABLE IF EXISTS `impart_battle_batch_operations`;
CREATE TABLE `impart_battle_batch_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界战斗批次回执';

-- 定义: features/impart/migrations.py:118
DROP TABLE IF EXISTS `impart_card_compose_operations`;
CREATE TABLE `impart_card_compose_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `source_quantity` BIGINT NOT NULL COMMENT '合成后源卡剩余数量',
  `target_quantity` BIGINT NOT NULL COMMENT '合成后目标卡数量',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='传承卡合成回执';

-- 定义: features/impart/migrations.py:123
DROP TABLE IF EXISTS `impart_card_disassemble_operations`;
CREATE TABLE `impart_card_disassemble_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `card_quantity` BIGINT NOT NULL COMMENT '分解后该卡剩余数量',
  `stone_quantity` BIGINT NOT NULL COMMENT '操作后结晶余额',
  `stone_quantity_exact` DECIMAL(65,0) NULL COMMENT '余额精确文本',
  `stone_quantity_precision_state` JSON NOT NULL DEFAULT 'exact' COMMENT '余额精度状态',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='传承卡分解回执';

-- 定义: features/impart/impart_data.py:41
DROP TABLE IF EXISTS `impart_cards`;
CREATE TABLE `impart_cards` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `card_name` VARCHAR(191) NOT NULL COMMENT '卡牌名称（对应 `impart_all` 卡牌定义）',
  `quantity` BIGINT NULL DEFAULT 1 COMMENT '持有数量',
  PRIMARY KEY (`user_id`, `card_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户持有传承卡及数量';

-- 定义: features/impart_pk/migrations.py:19
DROP TABLE IF EXISTS `impart_closing_enter_operations`;
CREATE TABLE `impart_closing_enter_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='进入虚神界闭关回执';

-- 定义: features/impart_pk/migrations.py:22
DROP TABLE IF EXISTS `impart_closing_operations`;
CREATE TABLE `impart_closing_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界出关回执';

-- 定义: features/impart/migrations.py:110
DROP TABLE IF EXISTS `impart_crystal_draw_operations`;
CREATE TABLE `impart_crystal_draw_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `wish` BIGINT NOT NULL COMMENT '抽卡时祈愿值',
  `stone_num` BIGINT NOT NULL COMMENT '操作后结晶余额',
  `exp_day` BIGINT NOT NULL COMMENT '本次获得/累计的虚神界天数（推断）',
  `cards_json` JSON NOT NULL COMMENT '抽卡结果 JSON',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='结晶传承抽卡的幂等回执';

-- 定义: features/impart/transaction_service.py:41
DROP TABLE IF EXISTS `impart_draw_operations`;
CREATE TABLE `impart_draw_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `wish` BIGINT NOT NULL COMMENT '抽卡时的祈愿值',
  `draw_count` BIGINT NOT NULL COMMENT '抽卡次数',
  `cards_json` JSON NOT NULL DEFAULT '[]' COMMENT '抽卡结果 JSON 数组',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='灵石传承抽卡的幂等回执';

-- 定义: features/impart_pk/migrations.py:25
DROP TABLE IF EXISTS `impart_explore_operations`;
CREATE TABLE `impart_explore_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界探索回执';

-- 定义: features/impart/migrations.py:53
DROP TABLE IF EXISTS `impart_feature_migrations`;
CREATE TABLE `impart_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='传承功能旧版迁移版本标记表';

-- 定义: features/impart_pk/migrations.py:105
DROP TABLE IF EXISTS `impart_pk_feature_migrations`;
CREATE TABLE `impart_pk_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界功能迁移标记';

-- 定义: features/impart/transaction_service.py:766
DROP TABLE IF EXISTS `impart_prayer_operations`;
CREATE TABLE `impart_prayer_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `identity_json` JSON NOT NULL COMMENT '操作者身份 JSON',
  `cards_json` JSON NOT NULL COMMENT '使用前持有卡牌 JSON',
  `new_cards_json` JSON NOT NULL COMMENT '使用后卡牌 JSON',
  `card_counts_json` JSON NOT NULL COMMENT '使用后各卡数量 JSON',
  `item_remaining` BIGINT NOT NULL COMMENT '使用后祈愿石剩余数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='祈愿石使用的幂等回执';

-- 定义: features/impart_pk/migrations.py:47
DROP TABLE IF EXISTS `impart_project_join_operations`;
CREATE TABLE `impart_project_join_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='投影加入回执';

-- 定义: features/impart_pk/migrations.py:43
DROP TABLE IF EXISTS `impart_project_members`;
CREATE TABLE `impart_project_members` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `joined_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '加入时间',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界投影成员';

-- 定义: features/impart_pk/migrations.py:45
DROP TABLE IF EXISTS `impart_project_meta`;
CREATE TABLE `impart_project_meta` (
  `meta_key` VARCHAR(191) NOT NULL COMMENT '元数据键',
  `meta_value` DECIMAL(65,0) NOT NULL COMMENT '元数据值',
  PRIMARY KEY (`meta_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界投影元数据';

-- 定义: features/impart_pk/migrations.py:28
DROP TABLE IF EXISTS `impart_training_operations`;
CREATE TABLE `impart_training_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界修炼回执';

-- 定义: features/info/migrations.py:5
DROP TABLE IF EXISTS `info_feature_migrations`;
CREATE TABLE `info_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='info 领域迁移版本';

-- 定义: features/interactive/repository.py:34
DROP TABLE IF EXISTS `interactive_daily_fortune_operations`;
CREATE TABLE `interactive_daily_fortune_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `business_date` TEXT NOT NULL COMMENT '[auto] business_date（NOT NULL）',
  `fortune_type` TEXT NOT NULL COMMENT '[auto] fortune_type（NOT NULL）',
  `description` TEXT NOT NULL COMMENT '[auto] description（NOT NULL）',
  `stars` TEXT NOT NULL COMMENT '[auto] stars（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='互动版每日运势回执';

-- 定义: features/interactive/repository.py:33
DROP TABLE IF EXISTS `interactive_daily_fortunes`;
CREATE TABLE `interactive_daily_fortunes` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `business_date` VARCHAR(191) NOT NULL COMMENT '[auto] business_date（NOT NULL）',
  `fortune_type` TEXT NOT NULL COMMENT '[auto] fortune_type（NOT NULL）',
  `description` TEXT NOT NULL COMMENT '[auto] description（NOT NULL）',
  `stars` TEXT NOT NULL COMMENT '[auto] stars（NOT NULL）',
  `operation_id` TEXT NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  PRIMARY KEY (`user_id`, `business_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='互动版每日运势记录';

-- 定义: features/interactive/repository.py:27
DROP TABLE IF EXISTS `interactive_exp_daily_claims`;
CREATE TABLE `interactive_exp_daily_claims` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `business_date` VARCHAR(191) NOT NULL COMMENT '业务日期',
  `operation_id` TEXT NOT NULL COMMENT '领取操作 ID',
  `exp_reward` BIGINT NOT NULL COMMENT '获得修为',
  PRIMARY KEY (`user_id`, `business_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='每日修为奖励领取记录';

-- 定义: features/interactive/repository.py:28
DROP TABLE IF EXISTS `interactive_exp_daily_reward_operations`;
CREATE TABLE `interactive_exp_daily_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '`[user_id, expected_level, rank_value, day]`',
  `granted` BIGINT NOT NULL COMMENT '是否发放（0/1）',
  `exp_reward` BIGINT NOT NULL COMMENT '发放修为，未发放为 0',
  `exp` BIGINT NOT NULL COMMENT '结算后玩家修为',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='每日修为奖励回执';

-- 定义: features/interactive/migrations.py:9
DROP TABLE IF EXISTS `interactive_feature_migrations`;
CREATE TABLE `interactive_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='互动奖励功能迁移版本标记表';

-- 定义: features/interactive/repository.py:31
DROP TABLE IF EXISTS `interactive_greeting_claims`;
CREATE TABLE `interactive_greeting_claims` (
  `kind` VARCHAR(191) NOT NULL COMMENT '问候类型：`morning` / `night`',
  `business_date` VARCHAR(191) NOT NULL COMMENT '业务日期',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `position` BIGINT NOT NULL COMMENT '当日排名位次',
  `operation_id` TEXT NOT NULL COMMENT '领取操作 ID',
  PRIMARY KEY (`kind`, `business_date`, `user_id`),
  UNIQUE KEY `uk_kind_business_date_position` (`kind`, `business_date`, `position`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='早安/晚安问候占位领取记录';

-- 定义: features/interactive/repository.py:32
DROP TABLE IF EXISTS `interactive_greeting_operations`;
CREATE TABLE `interactive_greeting_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `business_date` TEXT NOT NULL COMMENT '业务日期',
  `claimed` BIGINT NOT NULL COMMENT '是否占位成功（0/1）',
  `position` BIGINT NOT NULL COMMENT '位次',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='早安/晚安问候回执';

-- 定义: features/interactive/repository.py:29
DROP TABLE IF EXISTS `interactive_stone_daily_claims`;
CREATE TABLE `interactive_stone_daily_claims` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `business_date` VARCHAR(191) NOT NULL COMMENT '[auto] business_date（NOT NULL）',
  `operation_id` TEXT NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `stone_reward` BIGINT NOT NULL COMMENT '[auto] stone_reward（NOT NULL）',
  PRIMARY KEY (`user_id`, `business_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='每日灵石奖励领取记录';

-- 定义: features/interactive/repository.py:30
DROP TABLE IF EXISTS `interactive_stone_daily_reward_operations`;
CREATE TABLE `interactive_stone_daily_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `granted` BIGINT NOT NULL COMMENT '[auto] granted（NOT NULL）',
  `stone_reward` BIGINT NOT NULL COMMENT '[auto] stone_reward（NOT NULL）',
  `stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='每日灵石奖励回执';

-- 定义: features/compensation/migrations.py:40
DROP TABLE IF EXISTS `invitation_reward_claims`;
CREATE TABLE `invitation_reward_claims` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `threshold` BIGINT NOT NULL COMMENT '已领取的邀请人数阶梯',
  `source` TEXT NOT NULL COMMENT '领取来源',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '领取时间',
  PRIMARY KEY (`user_id`, `threshold`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='邀请奖励阶梯领取记录';

-- 定义: features/compensation/migrations.py:56
DROP TABLE IF EXISTS `invitation_reward_definitions`;
CREATE TABLE `invitation_reward_definitions` (
  `threshold` BIGINT NOT NULL COMMENT '邀请人数阶梯',
  `rewards_json` JSON NOT NULL COMMENT '奖励内容 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建/更新时间',
  PRIMARY KEY (`threshold`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='邀请奖励阶梯定义';

-- 定义: features/compensation/migrations.py:34
DROP TABLE IF EXISTS `invitation_reward_invites`;
CREATE TABLE `invitation_reward_invites` (
  `inviter_id` VARCHAR(191) NOT NULL COMMENT '邀请人 QQ',
  `invited_id` VARCHAR(191) NOT NULL COMMENT '被邀请人 QQ',
  `source` TEXT NOT NULL COMMENT '邀请来源',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`inviter_id`, `invited_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='邀请关系记录';

-- 定义: features/compensation/migrations.py:98
DROP TABLE IF EXISTS `invitation_reward_migrations`;
CREATE TABLE `invitation_reward_migrations` (
  `migration_key` VARCHAR(191) NOT NULL COMMENT '迁移标识',
  `records_sha256` TEXT NOT NULL COMMENT '邀请记录数据哈希',
  `claimed_sha256` TEXT NOT NULL COMMENT '领取数据哈希',
  `rewards_sha256` TEXT NOT NULL COMMENT '奖励定义哈希',
  `migrated_at` TEXT NOT NULL COMMENT '迁移时间',
  PRIMARY KEY (`migration_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='旧邀请奖励数据迁移审计';

-- 定义: features/compensation/migrations.py:46
DROP TABLE IF EXISTS `invitation_reward_operations`;
CREATE TABLE `invitation_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `thresholds_json` JSON NOT NULL COMMENT '本次领取的阶梯列表 JSON',
  `invitation_count` BIGINT NOT NULL COMMENT '领取时的邀请人数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='邀请奖励领取操作的幂等回执';

-- 定义: compatibility/legacy_base_lottery.py:124
DROP TABLE IF EXISTS `lottery_legacy_migrations`;
CREATE TABLE `lottery_legacy_migrations` (
  `migration_key` VARCHAR(191) NOT NULL COMMENT '[auto] migration_key（主键）',
  `source_path` TEXT NOT NULL COMMENT '[auto] source_path（NOT NULL）',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `migrated_at` TEXT NOT NULL COMMENT '[auto] migrated_at（NOT NULL）',
  PRIMARY KEY (`migration_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='抽奖迁移版本';

-- 定义: compatibility/legacy_base_lottery.py:113
DROP TABLE IF EXISTS `lottery_participants`;
CREATE TABLE `lottery_participants` (
  `business_date` VARCHAR(191) NOT NULL COMMENT '[auto] business_date（NOT NULL）',
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `operation_id` TEXT NOT NULL UNIQUE COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `participated_at` TEXT NOT NULL COMMENT '[auto] participated_at（NOT NULL）',
  PRIMARY KEY (`business_date`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='抽奖参与者';

-- 定义: compatibility/legacy_base_lottery.py:99
DROP TABLE IF EXISTS `lottery_pool_state`;
CREATE TABLE `lottery_pool_state` (
  `state_id` BIGINT NOT NULL COMMENT '[auto] state 标识',
  `pool_amount` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] 数量/金额',
  `updated_at` TEXT NOT NULL COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`state_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='抽奖池状态';

-- 定义: compatibility/legacy_base_lottery.py:104
DROP TABLE IF EXISTS `lottery_settlement_operations`;
CREATE TABLE `lottery_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `user_name` TEXT NOT NULL COMMENT '[auto] user_name（NOT NULL）',
  `business_date` TEXT NOT NULL COMMENT '[auto] business_date（NOT NULL）',
  `deposit_amount` BIGINT NOT NULL COMMENT '[auto] 数量/金额',
  `lottery_number` BIGINT NOT NULL COMMENT '[auto] lottery_number（NOT NULL）',
  `prize_tier` TEXT NOT NULL COMMENT '[auto] prize_tier（NOT NULL）',
  `prize_amount` BIGINT NOT NULL COMMENT '[auto] 数量/金额',
  `pool_before` BIGINT NOT NULL COMMENT '[auto] pool_before（NOT NULL）',
  `pool_after` BIGINT NOT NULL COMMENT '[auto] pool_after（NOT NULL）',
  `participant_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `wallet_stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='抽奖结算回执';

-- 定义: compatibility/legacy_back_lottery_talisman.py:40
DROP TABLE IF EXISTS `lottery_talisman_operations`;
CREATE TABLE `lottery_talisman_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `talisman_id` BIGINT NOT NULL COMMENT '抽奖符物品 ID',
  `quantity` BIGINT NOT NULL COMMENT '使用数量',
  `rewards_json` JSON NOT NULL COMMENT '抽奖结果 JSON（代码中写入的是 `payload` 变量，即预生成的奖励列表）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='抽奖符使用的幂等回执';

-- 定义: compatibility/legacy_base_lottery.py:118
DROP TABLE IF EXISTS `lottery_winner_history`;
CREATE TABLE `lottery_winner_history` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '[auto] 主键',
  `operation_id` TEXT NOT NULL UNIQUE COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `user_name` TEXT NOT NULL COMMENT '[auto] user_name（NOT NULL）',
  `prize_tier` TEXT NOT NULL COMMENT '[auto] prize_tier（NOT NULL）',
  `lottery_number` BIGINT NOT NULL COMMENT '[auto] lottery_number（NOT NULL）',
  `prize_amount` BIGINT NOT NULL COMMENT '[auto] 数量/金额',
  `won_at` VARCHAR(191) NOT NULL COMMENT '[auto] won_at（NOT NULL）',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='中奖历史';

-- 定义: features/impart/transaction_service.py:503
DROP TABLE IF EXISTS `love_sand_operations`;
CREATE TABLE `love_sand_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `gained` BIGINT NOT NULL COMMENT '获得结晶数',
  `stone_num` BIGINT NOT NULL COMMENT '操作后结晶余额',
  `item_remaining` BIGINT NOT NULL COMMENT '使用后流沙剩余数量',
  `stone_num_exact` DECIMAL(65,0) NULL COMMENT '余额精确文本',
  `stone_num_precision_state` JSON NOT NULL DEFAULT 'exact' COMMENT '余额精度状态',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='思恋流沙使用的幂等回执';

-- 定义: features/lunhui/migrations.py:5
DROP TABLE IF EXISTS `lunhui_feature_migrations`;
CREATE TABLE `lunhui_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='lunhui 领域迁移版本';

-- 定义: features/lunhui/transaction_service.py:151
DROP TABLE IF EXISTS `lunhui_recall_operations`;
CREATE TABLE `lunhui_recall_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NULL COMMENT '[auto] 请求快照（JSON）',
  `skill_id` BIGINT NULL COMMENT '[auto] skill 标识',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='轮回追忆回执';

-- 定义: features/lunhui/transaction_service.py:319
DROP TABLE IF EXISTS `lunhui_settlement_operations`;
CREATE TABLE `lunhui_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `stone` BIGINT NOT NULL COMMENT '结算后灵石',
  `root_level` BIGINT NOT NULL COMMENT '重置后灵根等级',
  `wishing_stones` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] wishing_stones（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='轮回结算回执';

-- 定义: compatibility/legacy_map_transactions.py:1590
DROP TABLE IF EXISTS `map_combat_settlement_operations`;
CREATE TABLE `map_combat_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `stone` BIGINT NOT NULL COMMENT '结算后灵石余额',
  `rewards` TEXT NOT NULL COMMENT '奖励列表 JSON',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图战斗结算回执';

-- 定义: compatibility/legacy_map_transactions.py:1161
DROP TABLE IF EXISTS `map_combat_start_operations`;
CREATE TABLE `map_combat_start_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_status` JSON NOT NULL COMMENT '[auto] 状态机当前状态',
  `stamina` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] stamina（NOT NULL）',
  `task_json` JSON NOT NULL DEFAULT '{}' COMMENT '[auto] task_json（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图战斗开始回执';

-- 定义: compatibility/legacy_map_transactions.py:1700
DROP TABLE IF EXISTS `map_dao_battle_operations`;
CREATE TABLE `map_dao_battle_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图道童切磋回执（推断）';

-- 定义: compatibility/legacy_map_transactions.py:130
DROP TABLE IF EXISTS `map_dongfu_build_operations`;
CREATE TABLE `map_dongfu_build_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图洞府建造回执';

-- 定义: compatibility/legacy_map_transactions.py:1968
DROP TABLE IF EXISTS `map_explore_settlement_operations`;
CREATE TABLE `map_explore_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `rewards` TEXT NOT NULL COMMENT '[auto] rewards（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图探索结算回执';

-- 定义: compatibility/legacy_map_transactions.py:1835
DROP TABLE IF EXISTS `map_explore_start_operations`;
CREATE TABLE `map_explore_start_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `stamina` BIGINT NOT NULL COMMENT '[auto] stamina（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图探索开始回执';

-- 定义: features/map/migrations.py:5
DROP TABLE IF EXISTS `map_feature_migrations`;
CREATE TABLE `map_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本，写入 `map.001`',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图功能迁移版本标记表';

-- 定义: compatibility/legacy_map_transactions.py:225
DROP TABLE IF EXISTS `map_home_return_operations`;
CREATE TABLE `map_home_return_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_status` JSON NOT NULL COMMENT '[auto] 状态机当前状态',
  `realm` TEXT NOT NULL DEFAULT '' COMMENT '[auto] realm（NOT NULL）',
  `heaven` TEXT NOT NULL DEFAULT '' COMMENT '[auto] heaven（NOT NULL）',
  `node_id` TEXT NOT NULL DEFAULT '' COMMENT '[auto] node 标识',
  `node_name` TEXT NOT NULL DEFAULT '' COMMENT '[auto] node_name（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='回城回执';

-- 定义: compatibility/legacy_map_transactions.py:567
DROP TABLE IF EXISTS `map_interactive_start_operations`;
CREATE TABLE `map_interactive_start_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_status` JSON NOT NULL COMMENT '[auto] 状态机当前状态',
  `stamina` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] stamina（NOT NULL）',
  `action_json` JSON NOT NULL DEFAULT '{}' COMMENT '[auto] action_json（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图互动动作开始回执';

-- 定义: compatibility/legacy_map_transactions.py:2089
DROP TABLE IF EXISTS `map_mission_claim_operations`;
CREATE TABLE `map_mission_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `rewards` TEXT NOT NULL COMMENT '[auto] rewards（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图任务奖励领取回执';

-- 定义: compatibility/legacy_map_transactions.py:452
DROP TABLE IF EXISTS `map_movement_operations`;
CREATE TABLE `map_movement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `stamina` BIGINT NOT NULL COMMENT '[auto] stamina（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图移动回执';

-- 定义: compatibility/legacy_map_transactions.py:2235
DROP TABLE IF EXISTS `map_resource_reward_operations`;
CREATE TABLE `map_resource_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `rewards` TEXT NOT NULL COMMENT '[auto] rewards（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图采集奖励回执';

-- 定义: compatibility/legacy_map_transactions.py:45
DROP TABLE IF EXISTS `map_seed_purchase_operations`;
CREATE TABLE `map_seed_purchase_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `quantity` BIGINT NOT NULL COMMENT '[auto] quantity（NOT NULL）',
  `cost` BIGINT NOT NULL COMMENT '[auto] cost（NOT NULL）',
  `stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `inventory` BIGINT NOT NULL COMMENT '[auto] inventory（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='地图种子购买回执';

-- 定义: features/buff/transaction_service.py:1476
DROP TABLE IF EXISTS `mentor`;
CREATE TABLE `mentor` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '师傅',
  `mentor_protect` TEXT NULL COMMENT '[auto] mentor_protect',
  `mentor_apply_time` TEXT NULL COMMENT '[auto] mentor_apply_time',
  `mentor_apply_target` TEXT NULL COMMENT '[auto] mentor_apply_target',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='师徒关系（师傅视角）';

-- 定义: features/buff/transaction_service.py:1487
DROP TABLE IF EXISTS `mentor_application_create_operations`;
CREATE TABLE `mentor_application_create_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_status` JSON NOT NULL COMMENT '处理结果',
  `result_invite_id` JSON NULL COMMENT '[auto] result_invite 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='发起拜师申请回执';

-- 定义: features/buff/transaction_service.py:1496
DROP TABLE IF EXISTS `mentor_application_resolution_operations`;
CREATE TABLE `mentor_application_resolution_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_status` JSON NOT NULL COMMENT '[auto] 状态机当前状态',
  `result_invite_id` JSON NULL COMMENT '[auto] result_invite 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='处理拜师申请回执';

-- 定义: features/buff/transaction_service.py:1276
DROP TABLE IF EXISTS `mentor_bind_operations`;
CREATE TABLE `mentor_bind_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `bind_time` TEXT NOT NULL COMMENT '[auto] bind_time（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='师徒绑定回执';

-- 定义: features/buff/transaction_service.py:2023
DROP TABLE IF EXISTS `mentor_breakthrough_reward_operations`;
CREATE TABLE `mentor_breakthrough_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `business_event_id` TEXT NOT NULL UNIQUE COMMENT '业务事件去重键',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `reward_exp` BIGINT NOT NULL COMMENT '[auto] 经验值',
  `reward_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='师傅突破返修回执';

-- 定义: features/buff/migrations.py:199
DROP TABLE IF EXISTS `mentor_dissolution_operations`;
CREATE TABLE `mentor_dissolution_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `gained_exp` BIGINT NOT NULL COMMENT '清退获得的修为',
  `charge` BIGINT NOT NULL COMMENT '[auto] charge（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='解除师徒回执';

-- 定义: features/buff/transaction_service.py:1948
DROP TABLE IF EXISTS `mentor_expel_operations`;
CREATE TABLE `mentor_expel_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='逐出徒弟回执';

-- 定义: features/buff/transaction_service.py:2157
DROP TABLE IF EXISTS `mentor_graduation_operations`;
CREATE TABLE `mentor_graduation_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `apprentice_stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `mentor_stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='徒弟出师回执';

-- 定义: features/buff/transaction_service.py:1709
DROP TABLE IF EXISTS `mentor_protection_operations`;
CREATE TABLE `mentor_protection_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `previous_status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `current_status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `rejected_applications` TEXT NOT NULL COMMENT '[auto] rejected_applications（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='师徒保护状态变更回执';

-- 定义: features/buff/transaction_service.py:2248
DROP TABLE IF EXISTS `mentor_transmission_operations`;
CREATE TABLE `mentor_transmission_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `reward_exp` BIGINT NOT NULL COMMENT '[auto] 经验值',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='师徒传功回执';

-- 定义: infrastructure/database/message_store.py:42
DROP TABLE IF EXISTS `messages`;
CREATE TABLE `messages` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '[auto] 主键',
  `adapter` VARCHAR(191) NULL COMMENT '[auto] adapter',
  `bot_id` TEXT NULL COMMENT '[auto] bot 标识',
  `direction` VARCHAR(191) NOT NULL COMMENT '方向、群/私聊场景',
  `scene` VARCHAR(191) NOT NULL COMMENT '[auto] scene（NOT NULL）',
  `message_id` VARCHAR(191) NULL COMMENT '[auto] message 标识',
  `reference_id` VARCHAR(191) NULL COMMENT '[auto] reference 标识',
  `source_message_id` VARCHAR(191) NULL COMMENT '[auto] source_message 标识',
  `group_id` VARCHAR(191) NULL COMMENT '[auto] 群号',
  `group_name` TEXT NULL COMMENT '[auto] group_name',
  `user_id` VARCHAR(191) NULL COMMENT '[auto] 玩家 QQ 号',
  `username` TEXT NULL COMMENT '[auto] username',
  `nickname` TEXT NULL COMMENT '[auto] nickname',
  `avatar` TEXT NULL COMMENT '[auto] avatar',
  `content` TEXT NULL COMMENT '[auto] content',
  `reply_used_count` DECIMAL(65,0) NULL DEFAULT 0 COMMENT '[auto] 计数',
  `created_at` VARCHAR(191) NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='消息缓存';

-- 定义: features/mixelixir/migrations.py:5
DROP TABLE IF EXISTS `mixelixir_feature_migrations`;
CREATE TABLE `mixelixir_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本，写入 `mixelixir.001`、`mixelixir.004`',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='炼丹功能迁移版本标记表';

-- 定义: features/mixelixir/migrations.py:56
DROP TABLE IF EXISTS `mixelixir_fire_control_upgrade_operations`;
CREATE TABLE `mixelixir_fire_control_upgrade_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `cost` BIGINT NOT NULL COMMENT '[auto] cost（NOT NULL）',
  `wallet_stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `level` BIGINT NOT NULL COMMENT '[auto] 等级',
  `experience` BIGINT NOT NULL COMMENT '[auto] experience（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='控火等级升级回执';

-- 定义: features/mixelixir/migrations.py:52
DROP TABLE IF EXISTS `mixelixir_harvest_level_upgrade_operations`;
CREATE TABLE `mixelixir_harvest_level_upgrade_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `cost` BIGINT NOT NULL COMMENT '升级花费灵石',
  `wallet_stone` BIGINT NOT NULL COMMENT '扣费前钱包灵石（推断，代码传入 `current_stone`）',
  `level` BIGINT NOT NULL COMMENT '升级后等级',
  `experience` BIGINT NOT NULL COMMENT '升级后剩余经验',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='采集等级升级回执';

-- 定义: features/mixelixir/migrations.py:46
DROP TABLE IF EXISTS `mixelixir_harvest_operations`;
CREATE TABLE `mixelixir_harvest_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `harvested_at` TEXT NOT NULL COMMENT '本次收获时间点',
  `rewards_json` JSON NOT NULL COMMENT '收获奖励 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='炼丹采集收获回执';

-- 定义: features/mixelixir/transaction_service.py:47
DROP TABLE IF EXISTS `mixelixir_recipe_save_operations`;
CREATE TABLE `mixelixir_recipe_save_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `recipe_set_id` TEXT NOT NULL COMMENT '丹方配置集 ID',
  `recipes_json` JSON NOT NULL COMMENT '保存后的配方列表 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='配方保存回执';

-- 定义: features/mixelixir/transaction_service.py:84
DROP TABLE IF EXISTS `mixelixir_recipe_sets`;
CREATE TABLE `mixelixir_recipe_sets` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `recipe_set_id` TEXT NOT NULL UNIQUE COMMENT '配置集 ID',
  `daily_count` BIGINT NOT NULL COMMENT '当日炼丹次数',
  `materials_json` JSON NOT NULL COMMENT '材料快照 JSON',
  `furnaces_json` JSON NOT NULL COMMENT '丹炉快照 JSON',
  `recipes_json` JSON NOT NULL COMMENT '配方列表 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户丹方配置集';

-- 定义: features/mixelixir/transaction_service.py:731
DROP TABLE IF EXISTS `mixelixir_refine_cost_operations`;
CREATE TABLE `mixelixir_refine_cost_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `task_id` TEXT NOT NULL COMMENT '对应精炼任务 ID',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='精炼材料扣除回执';

-- 定义: features/mixelixir/transaction_service.py:1024
DROP TABLE IF EXISTS `mixelixir_refine_reward_operations`;
CREATE TABLE `mixelixir_refine_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `task_id` TEXT NOT NULL COMMENT '对应精炼任务 ID',
  `reward_id` BIGINT NOT NULL COMMENT '奖励物品 ID',
  `reward_name` TEXT NOT NULL COMMENT '奖励物品名',
  `reward_quantity` BIGINT NOT NULL COMMENT '奖励数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='精炼奖励领取回执';

-- 定义: features/mixelixir/transaction_service.py:784
DROP TABLE IF EXISTS `mixelixir_refine_tasks`;
CREATE TABLE `mixelixir_refine_tasks` (
  `task_id` VARCHAR(191) NOT NULL COMMENT '任务 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `recipe_set_id` TEXT NOT NULL COMMENT '所属丹方配置集 ID',
  `recipe_key` TEXT NOT NULL DEFAULT '' COMMENT '配方键',
  `status` TEXT NOT NULL COMMENT '`ready` / `claimed`',
  `materials_json` JSON NOT NULL COMMENT '消耗的材料快照 JSON',
  `reward_id` BIGINT NOT NULL DEFAULT 0 COMMENT '奖励物品 ID',
  `reward_name` TEXT NOT NULL DEFAULT '' COMMENT '奖励物品名',
  `reward_quantity` BIGINT NOT NULL COMMENT '奖励数量',
  `expected_mix_state` JSON NOT NULL DEFAULT '{}' COMMENT '请求时的炼丹状态 JSON',
  `updated_mix_state` JSON NOT NULL DEFAULT '{}' COMMENT '扣除材料后的炼丹状态 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `claimed_at` DATETIME(6) NULL COMMENT '领取时间',
  PRIMARY KEY (`task_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='炼丹精炼任务（材料与奖励快照）';

-- 定义: features/mixelixir/migrations.py:49
DROP TABLE IF EXISTS `mixelixir_settlement_operations`;
CREATE TABLE `mixelixir_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` JSON NOT NULL COMMENT '请求摘要 JSON',
  `reward_quantity` BIGINT NOT NULL COMMENT '结算奖励数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='炼丹结算回执';

-- 定义: features/natal_treasure/migrations.py:35
DROP TABLE IF EXISTS `natal_awaken_operations`;
CREATE TABLE `natal_awaken_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `max_slots` BIGINT NOT NULL COMMENT '随机选择槽位上限',
  `choice_seed` BIGINT NOT NULL COMMENT '随机种子',
  `form` BIGINT NOT NULL COMMENT '觉醒形态',
  `name` TEXT NOT NULL COMMENT '法宝名',
  `effect_type` BIGINT NOT NULL COMMENT '效果类型',
  `base_value` DOUBLE NOT NULL COMMENT '效果基础值',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='本命法宝觉醒回执';

-- 定义: features/natal_treasure/migrations.py:21
DROP TABLE IF EXISTS `natal_effect_upgrade_operations`;
CREATE TABLE `natal_effect_upgrade_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `scripture_id` BIGINT NOT NULL COMMENT '消耗的功法 ID',
  `scripture_cost` BIGINT NOT NULL COMMENT '消耗数量',
  `max_slots` BIGINT NOT NULL COMMENT '随机选择槽位上限',
  `max_effect_level` BIGINT NOT NULL COMMENT '效果等级上限',
  `choice_seed` BIGINT NOT NULL COMMENT '随机种子',
  `slot` BIGINT NOT NULL COMMENT '被升阶的槽位',
  `effect_type` BIGINT NOT NULL COMMENT '效果类型',
  `level` BIGINT NOT NULL COMMENT '升阶后等级',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='本命法宝效果升阶回执';

-- 定义: features/natal_treasure/migrations.py:25
DROP TABLE IF EXISTS `natal_engraving_operations`;
CREATE TABLE `natal_engraving_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `scripture_id` BIGINT NOT NULL COMMENT '[auto] scripture 标识',
  `scripture_cost` BIGINT NOT NULL COMMENT '[auto] scripture_cost（NOT NULL）',
  `max_slots` BIGINT NOT NULL COMMENT '[auto] max_slots（NOT NULL）',
  `choice_seed` BIGINT NOT NULL COMMENT '[auto] choice_seed（NOT NULL）',
  `slot` BIGINT NOT NULL COMMENT '[auto] slot（NOT NULL）',
  `effect_type` BIGINT NOT NULL COMMENT '[auto] effect_type（NOT NULL）',
  `base_value` DOUBLE NOT NULL COMMENT '[auto] base_value（NOT NULL）',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='本命法宝铭刻回执';

-- 定义: features/natal_treasure/migrations.py:28
DROP TABLE IF EXISTS `natal_forget_operations`;
CREATE TABLE `natal_forget_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `effect_type` BIGINT NOT NULL COMMENT '[auto] effect_type（NOT NULL）',
  `scripture_id` BIGINT NOT NULL COMMENT '[auto] scripture 标识',
  `scripture_cost` BIGINT NOT NULL COMMENT '[auto] scripture_cost（NOT NULL）',
  `max_slots` BIGINT NOT NULL COMMENT '[auto] max_slots（NOT NULL）',
  `slot` BIGINT NOT NULL COMMENT '[auto] slot（NOT NULL）',
  `effect_level` BIGINT NOT NULL COMMENT '[auto] 等级',
  `scripture_change` BIGINT NOT NULL COMMENT '[auto] scripture_change（NOT NULL）',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='本命法宝遗忘回执';

-- 定义: features/natal_treasure/migrations.py:12
DROP TABLE IF EXISTS `natal_reawaken_operations`;
CREATE TABLE `natal_reawaken_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `scripture_id` BIGINT NOT NULL COMMENT '消耗的功法 ID',
  `scripture_cost` BIGINT NOT NULL COMMENT '消耗功法数量',
  `max_slots` BIGINT NOT NULL COMMENT '随机选择时的槽位数上限',
  `choice_seed` BIGINT NOT NULL COMMENT '随机种子',
  `form` BIGINT NOT NULL COMMENT '重铸后的形态',
  `name` TEXT NOT NULL COMMENT '重铸后的法宝名',
  `effect_type` BIGINT NOT NULL COMMENT '效果类型',
  `base_value` DOUBLE NOT NULL COMMENT '效果基础值',
  `scripture_change` BIGINT NOT NULL COMMENT '功法库存变化',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='本命法宝重铸（再觉醒）回执';

-- 定义: features/natal_treasure/migrations.py:17
DROP TABLE IF EXISTS `natal_training_operations`;
CREATE TABLE `natal_training_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `requested_exp` BIGINT NOT NULL COMMENT '请求注入的经验',
  `base_cost` BIGINT NOT NULL COMMENT '基础灵石消耗',
  `growth_rate` DOUBLE NOT NULL COMMENT '消耗增长率',
  `max_level` BIGINT NOT NULL COMMENT '等级上限',
  `max_exp_base` BIGINT NOT NULL COMMENT '升级经验基数',
  `max_exp_growth` BIGINT NOT NULL COMMENT '升级经验增长',
  `exp_added` BIGINT NOT NULL COMMENT '实际注入经验',
  `stone_cost` BIGINT NOT NULL COMMENT '实际灵石消耗',
  `level` BIGINT NOT NULL COMMENT '养成后等级',
  `exp` BIGINT NOT NULL COMMENT '养成后经验',
  `max_exp` BIGINT NOT NULL COMMENT '当前等级所需经验',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='本命法宝养成回执';

-- 定义: features/natal_treasure/migrations.py:80
DROP TABLE IF EXISTS `natal_treasure_feature_migrations`;
CREATE TABLE `natal_treasure_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='本命法宝功能迁移标记';

-- 定义: features/buff/transaction_service.py:3026
DROP TABLE IF EXISTS `normal_pvp_operations`;
CREATE TABLE `normal_pvp_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='切磋回执';

-- 定义: features/buff/transaction_service.py:2673
DROP TABLE IF EXISTS `normal_training_operations`;
CREATE TABLE `normal_training_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `kind` TEXT NOT NULL COMMENT '任务种类（修炼/挖矿等，推断）',
  `create_time` TEXT NOT NULL COMMENT '创建时间与计划结算时间',
  `scheduled_time` TEXT NOT NULL COMMENT '创建时间与计划结算时间',
  `status` TEXT NOT NULL COMMENT '任务状态',
  `result_json` JSON NULL COMMENT '结算结果，未结算时为空',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '写入时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='修炼/挖矿定时任务';

-- 定义: features/beg/repository.py:46
DROP TABLE IF EXISTS `novice_gift_claim_operations`;
CREATE TABLE `novice_gift_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='新手礼包领取回执';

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

-- 定义: compatibility/legacy_base_ordinary_tribulation.py:95
DROP TABLE IF EXISTS `ordinary_tribulation_operations`;
CREATE TABLE `ordinary_tribulation_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `successful` BIGINT NOT NULL COMMENT '[auto] successful（NOT NULL）',
  `rate` BIGINT NOT NULL COMMENT '[auto] rate（NOT NULL）',
  `item_used` BIGINT NOT NULL COMMENT '[auto] item_used（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='普通渡劫的幂等回执';

-- 定义: compatibility/legacy_back_package_reward.py:45
DROP TABLE IF EXISTS `package_reward_operations`;
CREATE TABLE `package_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `package_id` BIGINT NOT NULL COMMENT '礼包 ID',
  `quantity` BIGINT NOT NULL COMMENT '发放数量',
  `rewards_json` JSON NOT NULL COMMENT '实际发放奖励的 JSON',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='礼包奖励发放的幂等回执';

-- 定义: features/buff/transaction_service.py:744
DROP TABLE IF EXISTS `partner_bind_operations`;
CREATE TABLE `partner_bind_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `bind_time` TEXT NOT NULL COMMENT '[auto] bind_time（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='道侣绑定回执';

-- 定义: features/buff/transaction_service.py:1134
DROP TABLE IF EXISTS `partner_breakthrough_operations`;
CREATE TABLE `partner_breakthrough_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `reward_exp` BIGINT NOT NULL COMMENT '[auto] 经验值',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='道侣突破回执';

-- 定义: features/buff/transaction_service.py:547
DROP TABLE IF EXISTS `partner_cultivation_operations`;
CREATE TABLE `partner_cultivation_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `exp_1` BIGINT NOT NULL COMMENT '双方获得修为',
  `exp_2` BIGINT NOT NULL COMMENT '[auto] exp_2（NOT NULL）',
  `used_count` BIGINT NOT NULL COMMENT '本次使用次数',
  `affection_1` BIGINT NOT NULL COMMENT '[auto] affection_1（NOT NULL）',
  `affection_2` BIGINT NOT NULL COMMENT '[auto] affection_2（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='双修回执';

-- 定义: features/buff/transaction_service.py:141
DROP TABLE IF EXISTS `partner_protection_operations`;
CREATE TABLE `partner_protection_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `previous_status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `current_status` TEXT NOT NULL COMMENT '[auto] 状态机当前状态',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='道侣保护状态变更回执';

-- 定义: features/buff/transaction_service.py:1016
DROP TABLE IF EXISTS `partner_token_operations`;
CREATE TABLE `partner_token_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `used_tokens` BIGINT NOT NULL COMMENT '消耗令牌数',
  `used_count` BIGINT NOT NULL COMMENT '累计使用次数',
  `item_remaining` BIGINT NOT NULL COMMENT '[auto] item_remaining（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='双修道具使用回执';

-- 定义: features/buff/transaction_service.py:877
DROP TABLE IF EXISTS `partner_unbind_operations`;
CREATE TABLE `partner_unbind_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `partner_id` TEXT NOT NULL COMMENT '[auto] partner 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='道侣解绑回执';

-- 定义: features/past_life/transaction_service.py:66
DROP TABLE IF EXISTS `past_life_choice_operations`;
CREATE TABLE `past_life_choice_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `kind` TEXT NOT NULL COMMENT '抉择类型',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `response_json` JSON NOT NULL COMMENT '[auto] response_json（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='前世选择回执';

-- 定义: features/past_life/migrations.py:7
DROP TABLE IF EXISTS `past_life_feature_migrations`;
CREATE TABLE `past_life_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='past_life 领域迁移版本';

-- 定义: features/past_life/transaction_service.py:613
DROP TABLE IF EXISTS `past_life_final_operations`;
CREATE TABLE `past_life_final_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='前世结算回执';

-- 定义: features/past_life/transaction_service.py:875
DROP TABLE IF EXISTS `past_life_reset_operations`;
CREATE TABLE `past_life_reset_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `mode` TEXT NOT NULL DEFAULT 'single' COMMENT 'single / batch',
  `user_id` TEXT NOT NULL DEFAULT '' COMMENT '单人模式的目标',
  `clear_history` BIGINT NOT NULL DEFAULT 0 COMMENT '是否清除历史回执',
  `payload` JSON NOT NULL DEFAULT '' COMMENT '请求快照',
  `status` TEXT NOT NULL DEFAULT 'completed' COMMENT '整体状态',
  `total` BIGINT NOT NULL DEFAULT 0 COMMENT '目标总数、已处理、已应用、冲突、缺失计数',
  `processed` BIGINT NOT NULL DEFAULT 0 COMMENT '目标总数、已处理、已应用、冲突、缺失计数',
  `applied` BIGINT NOT NULL DEFAULT 0 COMMENT '目标总数、已处理、已应用、冲突、缺失计数',
  `conflicted` BIGINT NOT NULL DEFAULT 0 COMMENT '目标总数、已处理、已应用、冲突、缺失计数',
  `missing` BIGINT NOT NULL DEFAULT 0 COMMENT '目标总数、已处理、已应用、冲突、缺失计数',
  `last_error` TEXT NOT NULL DEFAULT '' COMMENT '最后错误',
  `created_at` TEXT NOT NULL DEFAULT '' COMMENT '时间',
  `updated_at` TEXT NOT NULL DEFAULT '' COMMENT '时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='前世重置回执';

-- 定义: features/past_life/transaction_service.py:884
DROP TABLE IF EXISTS `past_life_reset_targets`;
CREATE TABLE `past_life_reset_targets` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `ordinal` BIGINT NOT NULL COMMENT '顺序号',
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `expected_json` JSON NOT NULL COMMENT '预期状态',
  `final_json` JSON NOT NULL COMMENT '重置后状态',
  `status` TEXT NOT NULL DEFAULT 'pending' COMMENT '[auto] 状态机当前状态',
  `error_text` TEXT NOT NULL DEFAULT '' COMMENT '[auto] error_text（NOT NULL）',
  `updated_at` TEXT NOT NULL COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`operation_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='前世重置目标明细';

-- 定义: features/past_life/transaction_service.py:333
DROP TABLE IF EXISTS `past_life_start_operations`;
CREATE TABLE `past_life_start_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT 'final 表在 transaction_service 版本中可空',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='前世开始回执';

-- 定义: compatibility/legacy_back_permanent_atk_item.py:34
DROP TABLE IF EXISTS `permanent_atk_item_operations`;
CREATE TABLE `permanent_atk_item_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID',
  `quantity` BIGINT NOT NULL COMMENT '使用数量',
  `atk_gain` BIGINT NOT NULL COMMENT '增加的攻击',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='永久攻击物品使用的幂等回执';

-- 定义: compatibility/legacy_pet_transactions.py:930
DROP TABLE IF EXISTS `pet_active_switch_operations`;
CREATE TABLE `pet_active_switch_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `active_uid` TEXT NOT NULL COMMENT '[auto] active_uid（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='出战宠物切换回执';

-- 定义: features/pet/migrations.py:6
DROP TABLE IF EXISTS `pet_feature_migrations`;
CREATE TABLE `pet_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本，写入 `pet.001`',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宠物功能迁移版本标记表';

-- 定义: compatibility/legacy_pet_transactions.py:161
DROP TABLE IF EXISTS `pet_feed_operations`;
CREATE TABLE `pet_feed_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NULL COMMENT '[auto] 请求快照（JSON）',
  `stars` BIGINT NULL COMMENT '[auto] stars',
  `exp` BIGINT NULL COMMENT '[auto] 经验值',
  `total_exp` BIGINT NULL COMMENT '[auto] 经验值',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宠物喂养回执';

-- 定义: compatibility/legacy_pet_transactions.py:745
DROP TABLE IF EXISTS `pet_fusion_breakthrough_operations`;
CREATE TABLE `pet_fusion_breakthrough_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `stars` BIGINT NOT NULL COMMENT '[auto] stars（NOT NULL）',
  `exp` BIGINT NOT NULL COMMENT '[auto] 经验值',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宠物融合/突破回执';

-- 定义: compatibility/legacy_pet_transactions.py:365
DROP TABLE IF EXISTS `pet_hatch_operations`;
CREATE TABLE `pet_hatch_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宠物蛋孵化回执';

-- 定义: compatibility/legacy_pet_transactions.py:606
DROP TABLE IF EXISTS `pet_release_operations`;
CREATE TABLE `pet_release_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `refund` BIGINT NOT NULL COMMENT '[auto] refund（NOT NULL）',
  `released_uids` TEXT NOT NULL COMMENT '[auto] released_uids（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宠物放生回执';

-- 定义: compatibility/legacy_pet_transactions.py:193
DROP TABLE IF EXISTS `pet_skill_replace_operations`;
CREATE TABLE `pet_skill_replace_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `skill_id` TEXT NOT NULL COMMENT '[auto] skill 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宠物技能替换回执';

-- 定义: compatibility/legacy_pet_transactions.py:843
DROP TABLE IF EXISTS `pet_skill_reroll_operations`;
CREATE TABLE `pet_skill_reroll_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `skill_id` TEXT NOT NULL COMMENT '[auto] skill 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宠物技能重抽回执';

-- 定义: compatibility/legacy_pet_transactions.py:59
DROP TABLE IF EXISTS `pet_travel_claim_operations`;
CREATE TABLE `pet_travel_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宠物游历领取回执';

-- 定义: compatibility/legacy_pet_transactions.py:231
DROP TABLE IF EXISTS `pet_travel_start_operations`;
CREATE TABLE `pet_travel_start_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宠物游历开始回执';

-- 定义: compatibility/legacy_base_pill_fusion.py:36
DROP TABLE IF EXISTS `pill_fusion_operations`;
CREATE TABLE `pill_fusion_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `source_item_id` BIGINT NOT NULL COMMENT '[auto] source_item 标识',
  `source_quantity` BIGINT NOT NULL COMMENT '[auto] source_quantity（NOT NULL）',
  `target_item_id` BIGINT NOT NULL COMMENT '[auto] target_item 标识',
  `target_quantity` BIGINT NOT NULL COMMENT '[auto] target_quantity（NOT NULL）',
  `successful` BIGINT NOT NULL COMMENT '[auto] successful（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='丹药合成的幂等回执';

-- 定义: compatibility/legacy_dungeon_reset.py:166
DROP TABLE IF EXISTS `player_dungeon_status`;
CREATE TABLE `player_dungeon_status` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `dungeon_id` TEXT NULL COMMENT '秘境 ID',
  `dungeon_name` TEXT NULL COMMENT '秘境名',
  `dungeon_status` TEXT NULL COMMENT '状态',
  `current_layer` BIGINT NULL COMMENT '当前层',
  `total_layers` BIGINT NULL COMMENT '总层数',
  `last_reset_date` TEXT NULL COMMENT '最近重置日期',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家秘境进度';

-- 定义: compatibility/legacy_base_player_rename.py:32
DROP TABLE IF EXISTS `player_rename_operations`;
CREATE TABLE `player_rename_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `rename_type` TEXT NOT NULL COMMENT '改名类型（推断：区分改名/改道号等）',
  `new_name` TEXT NOT NULL COMMENT '新名字',
  `previous_name` TEXT NOT NULL COMMENT '旧名字',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '写入时间',
  `payload` JSON NULL COMMENT '请求快照',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='改名回执';

-- 定义: features/base/migrations.py:29
DROP TABLE IF EXISTS `player_root_reroll_operations`;
CREATE TABLE `player_root_reroll_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='灵根重抽回执';

-- 定义: features/base/migrations.py:103
DROP TABLE IF EXISTS `player_stamina_operations`;
CREATE TABLE `player_stamina_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `stamina_after` BIGINT NOT NULL COMMENT '[auto] stamina_after（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='体力变更回执';

-- 定义: features/puppet/migrations.py:5
DROP TABLE IF EXISTS `puppet_feature_migrations`;
CREATE TABLE `puppet_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='傀儡功能迁移标记';

-- 定义: features/puppet/transaction_service.py:371
DROP TABLE IF EXISTS `puppet_harvest_operations`;
CREATE TABLE `puppet_harvest_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `rewards_json` JSON NOT NULL COMMENT '收获奖励 JSON',
  `stone_cost` BIGINT NOT NULL COMMENT '灵石消耗',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='傀儡收获回执';

-- 定义: features/puppet/transaction_service.py:48
DROP TABLE IF EXISTS `puppet_operations`;
CREATE TABLE `puppet_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `action` TEXT NOT NULL COMMENT '操作类型',
  `previous_level` BIGINT NOT NULL COMMENT '升级前等级',
  `current_level` BIGINT NOT NULL COMMENT '升级后等级',
  `stone_cost` BIGINT NOT NULL COMMENT '灵石消耗',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='傀儡升级回执';

-- 定义: compatibility/legacy_back_recovery_item.py:39
DROP TABLE IF EXISTS `recovery_item_operations`;
CREATE TABLE `recovery_item_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID',
  `quantity` BIGINT NOT NULL COMMENT '使用数量',
  `mode` TEXT NOT NULL COMMENT '恢复模式：`hp_mp` / `full` / `stamina`',
  `hp_before` BIGINT NOT NULL COMMENT '使用前后气血',
  `hp_after` BIGINT NOT NULL COMMENT '使用前后气血',
  `mp_before` BIGINT NOT NULL COMMENT '使用前后真元',
  `mp_after` BIGINT NOT NULL COMMENT '使用前后真元',
  `stamina_before` BIGINT NOT NULL COMMENT '使用前后体力',
  `stamina_after` BIGINT NOT NULL COMMENT '使用前后体力',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='恢复类物品使用的幂等回执';

-- 定义: features/compensation/migrations.py:25
DROP TABLE IF EXISTS `reward_claim_counters`;
CREATE TABLE `reward_claim_counters` (
  `reward_type` VARCHAR(191) NOT NULL COMMENT '奖励类型',
  `record_id` VARCHAR(191) NOT NULL COMMENT '奖励记录 ID',
  `baseline_count` BIGINT NOT NULL DEFAULT 0 COMMENT '领取人数（推断：迁移导入的历史基线加上后续领取）',
  PRIMARY KEY (`reward_type`, `record_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='补偿奖励领取人数计数';

-- 定义: features/compensation/migrations.py:19
DROP TABLE IF EXISTS `reward_claims`;
CREATE TABLE `reward_claims` (
  `reward_type` VARCHAR(191) NOT NULL COMMENT '奖励类型',
  `record_id` VARCHAR(191) NOT NULL COMMENT '奖励记录 ID',
  `user_id` VARCHAR(191) NOT NULL COMMENT '领取玩家 QQ',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '领取时间',
  PRIMARY KEY (`reward_type`, `record_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='补偿奖励领取记录（按玩家去重）';

-- 定义: features/rift/migrations.py:11
DROP TABLE IF EXISTS `rift_demon_token_battle_operations`;
CREATE TABLE `rift_demon_token_battle_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `explore_count` BIGINT NOT NULL COMMENT '结算后探索次数',
  `message` TEXT NOT NULL COMMENT '玩家可见结果文本',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境 demon token 战斗回执';

-- 定义: features/rift/transaction_service.py:90
DROP TABLE IF EXISTS `rift_entries`;
CREATE TABLE `rift_entries` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `rift_key` TEXT NOT NULL DEFAULT '' COMMENT '秘境键',
  `rift_data` TEXT NOT NULL DEFAULT '{}' COMMENT '进入时的秘境数据 JSON',
  `status` TEXT NOT NULL DEFAULT 'active' COMMENT '进入状态',
  `duration` BIGINT NOT NULL DEFAULT 0 COMMENT '持续时长（秒）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '进入时间',
  `generation_id` TEXT NOT NULL DEFAULT '' COMMENT '进入时的世界代际 ID',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家秘境进入记录';

-- 定义: features/rift/transaction_service.py:100
DROP TABLE IF EXISTS `rift_entry_counts`;
CREATE TABLE `rift_entry_counts` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `entry_count` BIGINT NOT NULL DEFAULT 0 COMMENT '累计进入次数',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家秘境进入次数';

-- 定义: features/rift/transaction_service.py:104
DROP TABLE IF EXISTS `rift_entry_operations`;
CREATE TABLE `rift_entry_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `entry_count` BIGINT NOT NULL COMMENT '进入后累计次数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  `generation_id` TEXT NOT NULL DEFAULT '' COMMENT '进入时的世界代际 ID',
  `rift_data` TEXT NOT NULL DEFAULT '{}' COMMENT '进入时的秘境数据 JSON',
  `global_revision` BIGINT NOT NULL DEFAULT 0 COMMENT '进入时的 `rift_world_state.revision`',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境进入回执';

-- 定义: features/rift/migrations.py:5
DROP TABLE IF EXISTS `rift_feature_migrations`;
CREATE TABLE `rift_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境（rift）功能迁移标记';

-- 定义: features/rift/transaction_service.py:83
DROP TABLE IF EXISTS `rift_generation_operations`;
CREATE TABLE `rift_generation_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `rift_key` TEXT NOT NULL COMMENT '秘境键',
  `generation_id` TEXT NOT NULL COMMENT '新代际 ID',
  `rift_data` TEXT NOT NULL COMMENT '新秘境数据 JSON',
  `revision` BIGINT NOT NULL COMMENT '写入时的版本号',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境刷新回执';

-- 定义: features/rift/migrations.py:77
DROP TABLE IF EXISTS `rift_key_event_operations`;
CREATE TABLE `rift_key_event_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `explore_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `message` TEXT NOT NULL COMMENT '[auto] message（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境关键事件回执';

-- 定义: features/rift/transaction_service.py:1136
DROP TABLE IF EXISTS `rift_settlement_operations`;
CREATE TABLE `rift_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `explore_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `message` TEXT NOT NULL DEFAULT '' COMMENT '[auto] message（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境结算回执';

-- 定义: features/rift/transaction_service.py:961
DROP TABLE IF EXISTS `rift_speedup_operations`;
CREATE TABLE `rift_speedup_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `new_time` BIGINT NOT NULL COMMENT '加速后的剩余时间',
  `rift_data` TEXT NOT NULL DEFAULT '{}' COMMENT '加速后的秘境数据 JSON',
  `create_time` TEXT NULL COMMENT '秘境开始时间',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境加速回执';

-- 定义: features/rift/transaction_service.py:603
DROP TABLE IF EXISTS `rift_termination_operations`;
CREATE TABLE `rift_termination_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境终止回执';

-- 定义: features/rift/transaction_service.py:77
DROP TABLE IF EXISTS `rift_world_state`;
CREATE TABLE `rift_world_state` (
  `rift_key` VARCHAR(191) NOT NULL COMMENT '秘境键',
  `generation_id` TEXT NOT NULL COMMENT '当前代际 ID',
  `rift_data` TEXT NOT NULL COMMENT '秘境数据 JSON',
  `participants` TEXT NOT NULL COMMENT '参与者 JSON 数组',
  `revision` BIGINT NOT NULL COMMENT '乐观锁版本',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '更新时间',
  PRIMARY KEY (`rift_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境世界代际状态';

-- 定义: infrastructure/database/migrations.py:39
DROP TABLE IF EXISTS `schema_migrations`;
CREATE TABLE `schema_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '如 `base.001`、`arena.011`、`legacy.dufang.003`',
  `name` TEXT NOT NULL COMMENT '[auto] name（NOT NULL）',
  `applied_at` TEXT NOT NULL COMMENT '[auto] applied_at（NOT NULL）',
  `duration_ms` BIGINT NOT NULL COMMENT '[auto] duration_ms（NOT NULL）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='迁移版本记录';

-- 定义: infrastructure/database/message_store.py:89
DROP TABLE IF EXISTS `season_rank`;
CREATE TABLE `season_rank` (
  `rank_key` VARCHAR(191) NOT NULL COMMENT '[auto] rank_key（NOT NULL）',
  `mode` VARCHAR(191) NOT NULL COMMENT '[auto] mode（NOT NULL）',
  `period_key` VARCHAR(191) NOT NULL COMMENT '[auto] period_key（NOT NULL）',
  `rank_type` VARCHAR(191) NOT NULL COMMENT '[auto] rank_type（NOT NULL）',
  `user_id` VARCHAR(191) NOT NULL DEFAULT '' COMMENT '[auto] 玩家 QQ 号',
  `sect_id` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] sect 标识',
  `score` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] score（NOT NULL）',
  `extra` TEXT NOT NULL DEFAULT '{}' COMMENT '[auto] extra（NOT NULL）',
  `updated_at` TEXT NOT NULL COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`rank_key`, `user_id`, `sect_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='赛季排行';

-- 定义: features/auction/migrations.py:97
DROP TABLE IF EXISTS `season_rank_event_receipts`;
CREATE TABLE `season_rank_event_receipts` (
  `event_id` VARCHAR(191) NOT NULL COMMENT '事件 ID',
  `payload_hash` JSON NOT NULL COMMENT '事件内容哈希',
  `created_at` TEXT NOT NULL COMMENT '创建时间（应用层写入）',
  PRIMARY KEY (`event_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='赛季排行事件回执（幂等去重）';

-- 定义: compatibility/legacy_sect_membership.py:285
DROP TABLE IF EXISTS `sect_buff_search_operations`;
CREATE TABLE `sect_buff_search_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `actor_id` TEXT NOT NULL COMMENT '[auto] actor 标识',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `buff_type` TEXT NOT NULL COMMENT '[auto] buff_type（NOT NULL）',
  `previous_value` DECIMAL(65,0) NOT NULL COMMENT '[auto] previous_value（NOT NULL）',
  `new_value` DECIMAL(65,0) NOT NULL COMMENT '[auto] new_value（NOT NULL）',
  `stone_cost` BIGINT NOT NULL COMMENT '[auto] stone_cost（NOT NULL）',
  `materials_cost` BIGINT NOT NULL COMMENT '[auto] materials_cost（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门 Buff 搜索回执';

-- 定义: compatibility/legacy_sect_join_state.py:146
DROP TABLE IF EXISTS `sect_close_join_operations`;
CREATE TABLE `sect_close_join_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `actor_id` TEXT NOT NULL COMMENT '[auto] actor 标识',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='关闭招募回执';

-- 定义: compatibility/legacy_sect_close_mountain.py:31
DROP TABLE IF EXISTS `sect_close_mountain_operations`;
CREATE TABLE `sect_close_mountain_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `actor_id` TEXT NOT NULL COMMENT '[auto] actor 标识',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='闭山回执';

-- 定义: compatibility/legacy_sect_membership.py:406
DROP TABLE IF EXISTS `sect_creation_operations`;
CREATE TABLE `sect_creation_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `sect_name` TEXT NOT NULL COMMENT '[auto] sect_name（NOT NULL）',
  `stone_cost` BIGINT NOT NULL COMMENT '[auto] stone_cost（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='创建宗门回执';

-- 定义: compatibility/legacy_sect_daily_maintenance.py:44
DROP TABLE IF EXISTS `sect_daily_reset_operations`;
CREATE TABLE `sect_daily_reset_operations` (
  `business_date` VARCHAR(191) NOT NULL COMMENT '[auto] business_date（主键）',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `user_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `outcomes` TEXT NOT NULL COMMENT '[auto] outcomes（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`business_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门每日重置回执';

-- 定义: compatibility/legacy_sect_disband.py:47
DROP TABLE IF EXISTS `sect_disband_operations`;
CREATE TABLE `sect_disband_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `actor_id` TEXT NOT NULL COMMENT '[auto] actor 标识',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `sect_name` TEXT NOT NULL DEFAULT '' COMMENT '[auto] sect_name（NOT NULL）',
  `member_count` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] 计数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='手动解散宗门回执';

-- 定义: compatibility/legacy_sect_membership.py:353
DROP TABLE IF EXISTS `sect_donation_operations`;
CREATE TABLE `sect_donation_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `materials` BIGINT NOT NULL COMMENT '[auto] materials（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门捐献回执';

-- 定义: compatibility/legacy_sect_elixir_claim.py:41
DROP TABLE IF EXISTS `sect_elixir_claim_operations`;
CREATE TABLE `sect_elixir_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `rewards` TEXT NOT NULL COMMENT '[auto] rewards（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='领取宗门丹药回执';

-- 定义: compatibility/legacy_sect_membership.py:336
DROP TABLE IF EXISTS `sect_elixir_room_maintenance`;
CREATE TABLE `sect_elixir_room_maintenance` (
  `maintenance_key` VARCHAR(191) NOT NULL COMMENT '[auto] maintenance_key（NOT NULL）',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `sect_name` TEXT NOT NULL COMMENT '[auto] sect_name（NOT NULL）',
  `room_level` BIGINT NOT NULL COMMENT '[auto] 等级',
  `materials_cost` BIGINT NOT NULL COMMENT '[auto] materials_cost（NOT NULL）',
  `outcome` TEXT NOT NULL COMMENT '[auto] outcome（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`maintenance_key`, `sect_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门丹房维护记录';

-- 定义: compatibility/legacy_sect_membership.py:268
DROP TABLE IF EXISTS `sect_elixir_room_operations`;
CREATE TABLE `sect_elixir_room_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `actor_id` TEXT NOT NULL COMMENT '[auto] actor 标识',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `from_level` BIGINT NOT NULL COMMENT '[auto] 等级',
  `to_level` BIGINT NOT NULL COMMENT '[auto] 等级',
  `stone_cost` BIGINT NOT NULL COMMENT '[auto] stone_cost（NOT NULL）',
  `scale_cost` BIGINT NOT NULL COMMENT '[auto] scale_cost（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='丹房操作回执';

-- 定义: compatibility/legacy_sect_fairyland_claim.py:44
DROP TABLE IF EXISTS `sect_fairyland_claim_operations`;
CREATE TABLE `sect_fairyland_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '此处 `sect_id` 为 TEXT',
  `sect_id` TEXT NOT NULL COMMENT '[auto] sect 标识',
  `claim_day` TEXT NOT NULL COMMENT '领取日',
  `level` BIGINT NOT NULL COMMENT '仙府等级',
  `minutes` BIGINT NOT NULL COMMENT '累计分钟',
  `detail_json` JSON NOT NULL COMMENT '[auto] detail_json（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙府领取回执';

-- 定义: features/sect_fairyland/migrations.py:5
DROP TABLE IF EXISTS `sect_fairyland_feature_migrations`;
CREATE TABLE `sect_fairyland_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='sect_fairyland 领域迁移版本';

-- 定义: compatibility/legacy_sect_membership.py:251
DROP TABLE IF EXISTS `sect_fairyland_operations`;
CREATE TABLE `sect_fairyland_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `actor_id` TEXT NOT NULL COMMENT '[auto] actor 标识',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `from_level` BIGINT NOT NULL COMMENT '[auto] 等级',
  `to_level` BIGINT NOT NULL COMMENT '[auto] 等级',
  `stone_cost` BIGINT NOT NULL COMMENT '[auto] stone_cost（NOT NULL）',
  `materials_cost` BIGINT NOT NULL COMMENT '[auto] materials_cost（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门仙府升级回执';

-- 定义: features/sect/migrations.py:5
DROP TABLE IF EXISTS `sect_feature_migrations`;
CREATE TABLE `sect_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='sect 领域迁移版本';

-- 定义: compatibility/legacy_sect_disband.py:62
DROP TABLE IF EXISTS `sect_inactive_disband_operations`;
CREATE TABLE `sect_inactive_disband_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `sect_name` TEXT NOT NULL COMMENT '[auto] sect_name（NOT NULL）',
  `reason` TEXT NOT NULL COMMENT '[auto] reason（NOT NULL）',
  `member_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='不活跃宗门解散回执';

-- 定义: compatibility/legacy_sect_main_buff_learn.py:36
DROP TABLE IF EXISTS `sect_mainbuff_learn_operations`;
CREATE TABLE `sect_mainbuff_learn_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `buff_id` BIGINT NOT NULL COMMENT '[auto] buff 标识',
  `materials_cost` BIGINT NOT NULL COMMENT '[auto] materials_cost（NOT NULL）',
  `materials_left` BIGINT NOT NULL COMMENT '[auto] materials_left（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学习主 Buff 回执';

-- 定义: compatibility/legacy_sect_member_join.py:39
DROP TABLE IF EXISTS `sect_member_join_operations`;
CREATE TABLE `sect_member_join_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `member_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `member_limit` BIGINT NOT NULL COMMENT '[auto] member_limit（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='入宗回执';

-- 定义: compatibility/legacy_sect_membership.py:448
DROP TABLE IF EXISTS `sect_member_removal_operations`;
CREATE TABLE `sect_member_removal_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `operation_type` TEXT NOT NULL COMMENT '退宗/踢出等',
  `actor_id` TEXT NOT NULL COMMENT '操作者/被移除者',
  `target_id` TEXT NOT NULL COMMENT '[auto] target 标识',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `sect_name` TEXT NOT NULL COMMENT '[auto] sect_name（NOT NULL）',
  `actor_name` TEXT NOT NULL COMMENT '[auto] actor_name（NOT NULL）',
  `target_name` TEXT NOT NULL COMMENT '[auto] target_name（NOT NULL）',
  `actor_position` BIGINT NULL COMMENT '移除时职位',
  `target_position` BIGINT NULL COMMENT '[auto] target_position',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='成员移除回执';

-- 定义: compatibility/legacy_sect_membership.py:418
DROP TABLE IF EXISTS `sect_name_refresh_operations`;
CREATE TABLE `sect_name_refresh_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `stone_cost` BIGINT NOT NULL COMMENT '[auto] stone_cost（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门名称刷新回执';

-- 定义: compatibility/legacy_sect_join_state.py:31
DROP TABLE IF EXISTS `sect_open_join_operations`;
CREATE TABLE `sect_open_join_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `actor_id` TEXT NOT NULL COMMENT '[auto] actor 标识',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='开启招募回执';

-- 定义: compatibility/legacy_sect_membership.py:236
DROP TABLE IF EXISTS `sect_operations`;
CREATE TABLE `sect_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `operation_type` TEXT NOT NULL COMMENT '[auto] operation_type（NOT NULL）',
  `actor_id` TEXT NOT NULL COMMENT '[auto] actor 标识',
  `target_id` TEXT NOT NULL COMMENT '[auto] target 标识',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门通用操作回执';

-- 定义: compatibility/legacy_sect_owner_inherit.py:32
DROP TABLE IF EXISTS `sect_owner_inherit_operations`;
CREATE TABLE `sect_owner_inherit_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `actor_id` TEXT NOT NULL COMMENT '[auto] actor 标识',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗主继承回执';

-- 定义: compatibility/legacy_sect_membership.py:468
DROP TABLE IF EXISTS `sect_position_change_operations`;
CREATE TABLE `sect_position_change_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `actor_id` TEXT NOT NULL COMMENT '[auto] actor 标识',
  `target_id` TEXT NOT NULL COMMENT '[auto] target 标识',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `actor_name` TEXT NOT NULL COMMENT '[auto] actor_name（NOT NULL）',
  `target_name` TEXT NOT NULL COMMENT '[auto] target_name（NOT NULL）',
  `old_position` BIGINT NOT NULL COMMENT '[auto] old_position（NOT NULL）',
  `new_position` BIGINT NOT NULL COMMENT '[auto] new_position（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='职位变更回执';

-- 定义: compatibility/legacy_sect_membership.py:303
DROP TABLE IF EXISTS `sect_practice_operations`;
CREATE TABLE `sect_practice_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `practice_type` TEXT NOT NULL COMMENT '[auto] practice_type（NOT NULL）',
  `from_level` BIGINT NOT NULL COMMENT '[auto] 等级',
  `to_level` BIGINT NOT NULL COMMENT '[auto] 等级',
  `stone_cost` BIGINT NOT NULL COMMENT '[auto] stone_cost（NOT NULL）',
  `materials_cost` BIGINT NOT NULL COMMENT '[auto] materials_cost（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门修炼回执';

-- 定义: compatibility/legacy_sect_membership.py:431
DROP TABLE IF EXISTS `sect_rename_operations`;
CREATE TABLE `sect_rename_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `actor_id` TEXT NOT NULL COMMENT '[auto] actor 标识',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `previous_name` TEXT NOT NULL COMMENT '[auto] previous_name（NOT NULL）',
  `new_name` TEXT NOT NULL COMMENT '[auto] new_name（NOT NULL）',
  `stone_cost` BIGINT NOT NULL COMMENT '[auto] stone_cost（NOT NULL）',
  `rename_card_id` BIGINT NOT NULL COMMENT '[auto] rename_card 标识',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门改名回执';

-- 定义: compatibility/legacy_sect_membership.py:321
DROP TABLE IF EXISTS `sect_scheduled_material_grants`;
CREATE TABLE `sect_scheduled_material_grants` (
  `grant_key` VARCHAR(191) NOT NULL COMMENT '[auto] grant_key（NOT NULL）',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `materials` BIGINT NOT NULL COMMENT '[auto] materials（NOT NULL）',
  `combat_power` BIGINT NOT NULL COMMENT '发放时战力，推断',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`grant_key`, `sect_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门材料定时发放记录';

-- 定义: compatibility/legacy_sect_secondary_buff_learn.py:36
DROP TABLE IF EXISTS `sect_secbuff_learn_operations`;
CREATE TABLE `sect_secbuff_learn_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `buff_id` BIGINT NOT NULL COMMENT '[auto] buff 标识',
  `materials_cost` BIGINT NOT NULL COMMENT '[auto] materials_cost（NOT NULL）',
  `materials_left` BIGINT NOT NULL COMMENT '[auto] materials_left（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学习副 Buff 回执';

-- 定义: compatibility/legacy_sect_shop_purchase.py:71
DROP TABLE IF EXISTS `sect_shop_purchase_operations`;
CREATE TABLE `sect_shop_purchase_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `quantity` BIGINT NOT NULL COMMENT '[auto] quantity（NOT NULL）',
  `cost` BIGINT NOT NULL COMMENT '[auto] cost（NOT NULL）',
  `contribution` BIGINT NOT NULL COMMENT '[auto] contribution（NOT NULL）',
  `materials` BIGINT NOT NULL COMMENT '[auto] materials（NOT NULL）',
  `purchased` BIGINT NOT NULL COMMENT '[auto] purchased（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门商店购买回执';

-- 定义: compatibility/legacy_sect_shop_purchase.py:66
DROP TABLE IF EXISTS `sect_shop_weekly_purchases`;
CREATE TABLE `sect_shop_weekly_purchases` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `week_key` VARCHAR(191) NOT NULL COMMENT '[auto] week_key（NOT NULL）',
  `item_id` BIGINT NOT NULL COMMENT '[auto] item 标识',
  `quantity` BIGINT NOT NULL COMMENT '[auto] quantity（NOT NULL）',
  PRIMARY KEY (`user_id`, `week_key`, `item_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门商店每周限购计数';

-- 定义: compatibility/legacy_sect_membership.py:393
DROP TABLE IF EXISTS `sect_task_claim_operations`;
CREATE TABLE `sect_task_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `period` TEXT NOT NULL COMMENT '[auto] period（NOT NULL）',
  `task_key` TEXT NOT NULL COMMENT '[auto] task_key（NOT NULL）',
  `task_data` TEXT NOT NULL COMMENT '[auto] task_data（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门任务领取回执';

-- 定义: compatibility/legacy_sect_membership.py:368
DROP TABLE IF EXISTS `sect_task_settlement_operations`;
CREATE TABLE `sect_task_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `sect_id` BIGINT NOT NULL COMMENT '[auto] sect 标识',
  `period` TEXT NOT NULL COMMENT '[auto] period（NOT NULL）',
  `cost_type` TEXT NOT NULL COMMENT '[auto] cost_type（NOT NULL）',
  `cost` BIGINT NOT NULL COMMENT '[auto] cost（NOT NULL）',
  `exp_reward` BIGINT NOT NULL COMMENT '[auto] exp_reward（NOT NULL）',
  `sect_reward` BIGINT NOT NULL COMMENT '[auto] sect_reward（NOT NULL）',
  `materials_reward` BIGINT NOT NULL COMMENT '[auto] materials_reward（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `weekly_event_status` TEXT NOT NULL DEFAULT 'legacy' COMMENT '[auto] 状态机当前状态',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门任务结算回执';

-- 定义: features/sect/migrations.py:110
DROP TABLE IF EXISTS `sect_task_state`;
CREATE TABLE `sect_task_state` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '每人每期一条',
  `sect_id` BIGINT NOT NULL COMMENT '宗门',
  `task_key` TEXT NOT NULL COMMENT '任务键',
  `task_data` TEXT NOT NULL COMMENT '任务参数 JSON',
  `period` VARCHAR(191) NOT NULL COMMENT '周期标识',
  `status` VARCHAR(191) NOT NULL DEFAULT 'accepted' COMMENT 'accepted / completed 等',
  `progress` BIGINT NOT NULL DEFAULT 0 COMMENT '进度与目标',
  `target` BIGINT NOT NULL DEFAULT 1 COMMENT '进度与目标',
  `accepted_at` TEXT NOT NULL COMMENT '接取与更新时间',
  `updated_at` TEXT NOT NULL COMMENT '接取与更新时间',
  `completed_at` TEXT NULL COMMENT '完成时间',
  PRIMARY KEY (`user_id`, `period`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门任务状态';

-- 定义: features/sect/migrations.py:48
DROP TABLE IF EXISTS `sect_weekly_goal`;
CREATE TABLE `sect_weekly_goal` (
  `sect_id` BIGINT NOT NULL COMMENT '宗门、周标识、目标键',
  `week_key` VARCHAR(191) NOT NULL COMMENT '宗门、周标识、目标键',
  `goal_key` VARCHAR(191) NOT NULL COMMENT '宗门、周标识、目标键',
  `progress` BIGINT NOT NULL DEFAULT 0 COMMENT '当前进度',
  `target` BIGINT NOT NULL COMMENT '目标值',
  `participants` TEXT NOT NULL DEFAULT '{}' COMMENT '参与者贡献 JSON',
  `claimed_users` TEXT NOT NULL DEFAULT '[]' COMMENT '已领取奖励的玩家 JSON 数组',
  `updated_at` TEXT NOT NULL DEFAULT '' COMMENT '更新时间',
  PRIMARY KEY (`sect_id`, `week_key`, `goal_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门周目标进度';

-- 定义: compatibility/legacy_sect_weekly_reward_claim.py:43
DROP TABLE IF EXISTS `sect_weekly_reward_operations`;
CREATE TABLE `sect_weekly_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='周目标奖励回执';

-- 定义: infrastructure/database/game_storage.py:252
DROP TABLE IF EXISTS `sects`;
CREATE TABLE `sects` (
  `sect_id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '[auto] sect 标识',
  `sect_name` TEXT NOT NULL COMMENT '[auto] sect_name（NOT NULL）',
  `sect_owner` BIGINT NULL COMMENT '宗主',
  `sect_scale` BIGINT NOT NULL COMMENT '规模',
  `sect_used_stone` BIGINT NULL COMMENT '已用灵石，推断',
  `join_open` BIGINT NULL DEFAULT 1 COMMENT '是否开放加入',
  `closed` BIGINT NULL DEFAULT 0 COMMENT '是否闭山',
  `combat_power` BIGINT NULL DEFAULT 0 COMMENT '[auto] combat_power',
  `sect_fairyland` BIGINT NULL COMMENT '仙府等级',
  `sect_materials` BIGINT NULL DEFAULT 0 COMMENT '[auto] sect_materials',
  `mainbuff` BIGINT NULL DEFAULT 0 COMMENT '[auto] mainbuff',
  `secbuff` BIGINT NULL DEFAULT 0 COMMENT '[auto] secbuff',
  `elixir_room_level` BIGINT NULL DEFAULT 0 COMMENT '[auto] 等级',
  PRIMARY KEY (`sect_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='宗门主表';

-- 定义: features/sign_in/migrations.py:26
DROP TABLE IF EXISTS `sign_in_daily`;
CREATE TABLE `sign_in_daily` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `business_date` VARCHAR(191) NOT NULL COMMENT '[auto] business_date（NOT NULL）',
  `stone` BIGINT NOT NULL COMMENT '[auto] 灵石数量',
  `operation_id` TEXT NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `source` TEXT NOT NULL DEFAULT 'claim' COMMENT '[auto] source（NOT NULL）',
  PRIMARY KEY (`user_id`, `business_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='每日签到回执';

-- 定义: compatibility/sign_in_effects.py:52
DROP TABLE IF EXISTS `sign_in_effect_operations`;
CREATE TABLE `sign_in_effect_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `created_at` TEXT NOT NULL COMMENT '回执写入时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='旧版签到效果幂等回执';

-- 定义: compatibility/legacy_sign_in.py:41
DROP TABLE IF EXISTS `sign_in_operations`;
CREATE TABLE `sign_in_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `stone` BIGINT NOT NULL COMMENT '签到所得灵石',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='签到回执';

-- 定义: features/sign_in/statistics.py:17
DROP TABLE IF EXISTS `sign_in_statistics_events`;
CREATE TABLE `sign_in_statistics_events` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `event_key` TEXT NOT NULL COMMENT '[auto] event_key（NOT NULL）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='签到统计事件';

-- 定义: features/sign_in/statistics.py:21
DROP TABLE IF EXISTS `sign_in_statistics_projection`;
CREATE TABLE `sign_in_statistics_projection` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `event_key` VARCHAR(191) NOT NULL COMMENT '[auto] event_key（NOT NULL）',
  `value` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] value（NOT NULL）',
  PRIMARY KEY (`user_id`, `event_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='签到统计投影';

-- 定义: features/sign_in/tasks.py:18
DROP TABLE IF EXISTS `sign_in_task_events`;
CREATE TABLE `sign_in_task_events` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `occurred_at` TEXT NOT NULL COMMENT '[auto] occurred_at（NOT NULL）',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='签到任务事件';

-- 定义: features/sign_in/tasks.py:19
DROP TABLE IF EXISTS `sign_in_task_projection`;
CREATE TABLE `sign_in_task_projection` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `daily_period` TEXT NOT NULL COMMENT '[auto] daily_period（NOT NULL）',
  `daily_progress` BIGINT NOT NULL COMMENT '[auto] daily_progress（NOT NULL）',
  `weekly_period` TEXT NOT NULL COMMENT '[auto] weekly_period（NOT NULL）',
  `weekly_progress` BIGINT NOT NULL COMMENT '[auto] weekly_progress（NOT NULL）',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='签到任务投影';

-- 定义: features/simulator/migrations.py:5
DROP TABLE IF EXISTS `simulator_feature_migrations`;
CREATE TABLE `simulator_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='模拟器功能旧版迁移版本标记表';

-- 定义: compatibility/legacy_back_skill_learning.py:40
DROP TABLE IF EXISTS `skill_learning_operations`;
CREATE TABLE `skill_learning_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `skill_item_id` BIGINT NOT NULL COMMENT '技能书物品 ID',
  `skill_type` TEXT NOT NULL COMMENT '技能类型（`SKILL_COLUMNS` 的键）',
  `previous_item_id` BIGINT NOT NULL COMMENT '被替换的旧技能物品 ID，0 表示原槽位为空',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='技能书学习的幂等回执';

-- 定义: compatibility/legacy_spirit_vein_lifecycle.py:58
DROP TABLE IF EXISTS `spirit_vein_lifecycle_operations`;
CREATE TABLE `spirit_vein_lifecycle_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='灵脉事件生命周期回执';

-- 定义: features/status/migrations.py:5
DROP TABLE IF EXISTS `status_feature_migrations`;
CREATE TABLE `status_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='status 领域迁移版本';

-- 定义: compatibility/legacy_base_stone_contest.py:63
DROP TABLE IF EXISTS `stone_contest_operations`;
CREATE TABLE `stone_contest_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payer_id` TEXT NOT NULL COMMENT '付款方/收款方',
  `receiver_id` TEXT NOT NULL COMMENT '付款方/收款方',
  `requested_amount` BIGINT NOT NULL COMMENT '请求金额',
  `transferred_amount` BIGINT NOT NULL COMMENT '实际转账金额',
  `payer_balance` BIGINT NOT NULL COMMENT '付款方转后余额',
  `operation_type` TEXT NOT NULL DEFAULT 'transfer' COMMENT '操作类型',
  `thief_id` TEXT NOT NULL DEFAULT '' COMMENT '抢夺场景的双方（推断）',
  `victim_id` TEXT NOT NULL DEFAULT '' COMMENT '抢夺场景的双方（推断）',
  `outcome` TEXT NOT NULL DEFAULT '' COMMENT '结果',
  `penalty_amount` BIGINT NOT NULL DEFAULT 0 COMMENT '罚款金额（推断）',
  `stamina_cost` BIGINT NOT NULL DEFAULT 0 COMMENT '消耗体力',
  `thief_stamina` BIGINT NOT NULL DEFAULT 0 COMMENT '抢夺方剩余体力',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '写入时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='灵石转账/切磋回执';

-- 定义: features/stone_gift/schema.py:44
DROP TABLE IF EXISTS `stone_gift_limits`;
CREATE TABLE `stone_gift_limits` (
  `limit_date` VARCHAR(191) NOT NULL COMMENT '限额日期（与 user_id 组成主键）',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `sent_amount` BIGINT NOT NULL DEFAULT 0 COMMENT '当日累计送出金额',
  `received_amount` BIGINT NOT NULL DEFAULT 0 COMMENT '当日累计接收金额',
  `updated_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '更新时间',
  PRIMARY KEY (`limit_date`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='灵石赠礼每日额度统计';

-- 定义: compatibility/legacy_stone_gift.py:43
DROP TABLE IF EXISTS `stone_gift_operations`;
CREATE TABLE `stone_gift_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `sender_id` TEXT NOT NULL COMMENT '赠送方 QQ',
  `recipient_id` TEXT NOT NULL COMMENT '接收方 QQ',
  `gross_amount` BIGINT NOT NULL COMMENT '赠送总额（含手续费）',
  `net_amount` BIGINT NOT NULL COMMENT '接收方到账金额',
  `fee_amount` BIGINT NOT NULL COMMENT '手续费',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='灵石赠礼操作的幂等回执';

-- 定义: compatibility/legacy_back_stone_reward.py:37
DROP TABLE IF EXISTS `stone_item_reward_operations`;
CREATE TABLE `stone_item_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `reward_type` TEXT NOT NULL COMMENT '奖励类型标识（非空字符串，具体取值由调用方决定，待确认）',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID',
  `quantity` BIGINT NOT NULL COMMENT '使用数量（等于奖励列表长度）',
  `rewards_json` JSON NOT NULL COMMENT '每件物品的灵石奖励 JSON 数组',
  `total_stone` BIGINT NOT NULL COMMENT '奖励灵石总数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='灵石奖励类物品使用的幂等回执';

-- 定义: compatibility/legacy_base_stone_robbery.py:53
DROP TABLE IF EXISTS `stone_robbery_operations`;
CREATE TABLE `stone_robbery_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `robber_id` TEXT NOT NULL COMMENT '[auto] robber 标识',
  `victim_id` TEXT NOT NULL COMMENT '[auto] victim 标识',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='抢夺灵石回执';

-- 定义: features/buff/operation_schema.py:28
DROP TABLE IF EXISTS `stone_training_operations`;
CREATE TABLE `stone_training_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='灵石修炼回执';

-- 定义: compatibility/legacy_task_transactions.py:405
DROP TABLE IF EXISTS `task_progress_event_operations`;
CREATE TABLE `task_progress_event_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='任务进度事件回执';

-- 定义: features/tasks/migrations.py:29
DROP TABLE IF EXISTS `task_reward_claim_operations`;
CREATE TABLE `task_reward_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='任务奖励领取回执';

-- 定义: features/tasks/migrations.py:5
DROP TABLE IF EXISTS `tasks_feature_migrations`;
CREATE TABLE `tasks_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='tasks 领域迁移版本';

-- 定义: compatibility/legacy_dungeon_team_transactions.py:142
DROP TABLE IF EXISTS `team_cd`;
CREATE TABLE `team_cd` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `join_cd_until` TEXT NULL DEFAULT '' COMMENT '入队冷却截止时间',
  `had_first_join` BIGINT NULL DEFAULT 0 COMMENT '是否已加入过队伍（首次免冷却，推断）',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家入队冷却';

-- 定义: compatibility/legacy_dungeon_team_transactions.py:82
DROP TABLE IF EXISTS `teams`;
CREATE TABLE `teams` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='秘境队伍投影';

-- 定义: compatibility/legacy_back_three_cultivation_pill.py:38
DROP TABLE IF EXISTS `three_cultivation_pill_operations`;
CREATE TABLE `three_cultivation_pill_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID',
  `quantity` BIGINT NOT NULL COMMENT '使用数量',
  `requested_exp` BIGINT NOT NULL COMMENT '请求的修为值（推断：按修为折算效果）',
  `exp_gain` BIGINT NOT NULL COMMENT '获得修为',
  `hp_before` BIGINT NOT NULL COMMENT '使用前后气血',
  `hp_after` BIGINT NOT NULL COMMENT '使用前后气血',
  `mp_before` BIGINT NOT NULL COMMENT '使用前后真元',
  `mp_after` BIGINT NOT NULL COMMENT '使用前后真元',
  `power_multiplier` DOUBLE NOT NULL COMMENT '计算倍率（推断）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='三修丹使用的幂等回执';

-- 定义: features/tianti/transaction_service.py:431
DROP TABLE IF EXISTS `tianti_breakthrough_operations`;
CREATE TABLE `tianti_breakthrough_operations` (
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
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天梯突破回执';

-- 定义: features/tianti/migrations.py:5
DROP TABLE IF EXISTS `tianti_feature_migrations`;
CREATE TABLE `tianti_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天梯功能迁移标记';

-- 定义: features/tianti/transaction_service.py:958
DROP TABLE IF EXISTS `tianti_item_reward_operations`;
CREATE TABLE `tianti_item_reward_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `item_id` BIGINT NOT NULL COMMENT '道具 ID',
  `quantity` BIGINT NOT NULL COMMENT '发放数量',
  `minutes` BIGINT NOT NULL COMMENT '关联的时长（分钟，推断）',
  `detail_json` JSON NOT NULL COMMENT '结果明细 JSON',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天梯道具奖励回执';

-- 定义: features/tianti/transaction_service.py:754
DROP TABLE IF EXISTS `tianti_medicine_bath_operations`;
CREATE TABLE `tianti_medicine_bath_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `request_json` JSON NOT NULL COMMENT '[auto] request_json（NOT NULL）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天梯药浴回执';

-- 定义: features/tianti/transaction_service.py:583
DROP TABLE IF EXISTS `tianti_qiaoxue_operations`;
CREATE TABLE `tianti_qiaoxue_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `roll` BIGINT NOT NULL COMMENT '随机结果',
  `qiaoxue_json` JSON NOT NULL COMMENT '开启的窍穴数据 JSON',
  `hp_cost` BIGINT NOT NULL COMMENT '消耗天梯血量',
  `new_hp` BIGINT NOT NULL COMMENT '开启后天梯血量',
  `opened_count` BIGINT NOT NULL COMMENT '开启后已开启窍穴数',
  `unlock_limit` BIGINT NOT NULL COMMENT '当前解锁上限',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天梯窍穴回执';

-- 定义: features/tianti_settlement/migrations.py:5
DROP TABLE IF EXISTS `tianti_settlement_feature_migrations`;
CREATE TABLE `tianti_settlement_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天梯结算功能迁移标记';

-- 定义: features/tianti/transaction_service.py:162
DROP TABLE IF EXISTS `tianti_settlement_operations`;
CREATE TABLE `tianti_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `sect_level` BIGINT NOT NULL COMMENT '结算时的仙府等级（`sect_fairyland_level`）',
  `result_status` JSON NOT NULL COMMENT '结算明细中的 status',
  `detail_json` JSON NOT NULL COMMENT '结算明细 JSON',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天梯收益结算回执';

-- 定义: features/tianti/transaction_service.py:270
DROP TABLE IF EXISTS `tianti_stone_training_operations`;
CREATE TABLE `tianti_stone_training_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家',
  `requested_stone` BIGINT NOT NULL COMMENT '请求投入灵石',
  `stone_cost` BIGINT NOT NULL COMMENT '实际消耗灵石',
  `hp_gain` BIGINT NOT NULL COMMENT '获得天梯血量',
  `new_hp` BIGINT NOT NULL COMMENT '修炼后天梯血量',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='灵石修炼回执';

-- 定义: features/tianti_training/migrations.py:28
DROP TABLE IF EXISTS `tianti_training_feature_migrations`;
CREATE TABLE `tianti_training_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天梯修炼功能迁移标记';

-- 定义: features/title/repository.py:169
DROP TABLE IF EXISTS `title`;
CREATE TABLE `title` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `unlocked` TEXT NULL COMMENT '已解锁称号 JSON',
  `equipped` TEXT NULL COMMENT '[auto] equipped',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家称号';

-- 定义: features/title/repository.py:176
DROP TABLE IF EXISTS `title_transaction_operations`;
CREATE TABLE `title_transaction_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_status` JSON NOT NULL COMMENT '[auto] 状态机当前状态',
  `title_id` TEXT NOT NULL COMMENT '[auto] title 标识',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='称号变更回执';

-- 定义: features/tower/transaction_service.py:120
DROP TABLE IF EXISTS `tower`;
CREATE TABLE `tower` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `current_floor` TEXT NULL DEFAULT 0 COMMENT '当前层',
  `max_floor` TEXT NULL DEFAULT 0 COMMENT '历史最高层',
  `score` DECIMAL(65,0) NULL DEFAULT 0 COMMENT '爬塔积分',
  `weekly_purchases` TEXT NULL DEFAULT NULL COMMENT '本周购买记录 JSON',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家爬塔进度与积分';

-- 定义: features/tower/migrations.py:5
DROP TABLE IF EXISTS `tower_feature_migrations`;
CREATE TABLE `tower_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='爬塔功能迁移标记';

-- 定义: features/tower/transaction_service.py:290
DROP TABLE IF EXISTS `tower_purchase_operations`;
CREATE TABLE `tower_purchase_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `quantity` BIGINT NOT NULL COMMENT '购买数量',
  `cost` BIGINT NOT NULL COMMENT '消耗货币',
  `score` BIGINT NOT NULL COMMENT '购买后爬塔积分',
  `purchased` BIGINT NOT NULL COMMENT '购买后累计购买数（推断）',
  `inventory` BIGINT NOT NULL COMMENT '购买后背包数量',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='爬塔商品购买回执';

-- 定义: features/tower/transaction_service.py:416
DROP TABLE IF EXISTS `tower_settlement_operations`;
CREATE TABLE `tower_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='爬塔结算回执';

-- 定义: features/tower/transaction_service.py:129
DROP TABLE IF EXISTS `tower_state_operations`;
CREATE TABLE `tower_state_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `kind` TEXT NOT NULL COMMENT '[auto] kind（NOT NULL）',
  `period_key` TEXT NOT NULL COMMENT '[auto] period_key（NOT NULL）',
  `snapshot` JSON NOT NULL COMMENT '[auto] 状态快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='爬塔状态变更快照回执';

-- 定义: features/trade/migrations.py:5
DROP TABLE IF EXISTS `trade_feature_migrations`;
CREATE TABLE `trade_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '迁移版本号，`trade.001` 至 `trade.016`',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='交易功能迁移版本记录';

-- 定义: features/trade/migrations.py:11
DROP TABLE IF EXISTS `trade_guishi_deposit_operations`;
CREATE TABLE `trade_guishi_deposit_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `amount` BIGINT NOT NULL COMMENT '存入金额',
  `stored_balance` BIGINT NOT NULL COMMENT '存入后鬼市暂存灵石',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='鬼市存入灵石操作的幂等回执';

-- 定义: features/trade/migrations.py:27
DROP TABLE IF EXISTS `trade_guishi_withdraw_operations`;
CREATE TABLE `trade_guishi_withdraw_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求参数 JSON',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `amount` BIGINT NOT NULL COMMENT '取出金额',
  `fee` BIGINT NOT NULL COMMENT '手续费',
  `actual_amount` BIGINT NOT NULL COMMENT '实际到钱包金额',
  `stored_balance` BIGINT NOT NULL COMMENT '取出后鬼市暂存灵石',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='鬼市取出灵石操作的幂等回执';

-- 定义: features/trade/trade_repository.py:321
DROP TABLE IF EXISTS `trade_migrations`;
CREATE TABLE `trade_migrations` (
  `migration_id` VARCHAR(191) NOT NULL COMMENT '迁移标识，如 `xianshi_item_from_trade_db_v1`',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`migration_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='TradeRepository 旧库数据迁移记录';

-- 定义: features/training/transaction_service.py:150
DROP TABLE IF EXISTS `training`;
CREATE TABLE `training` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `progress` TEXT NULL DEFAULT 0 COMMENT '当前修炼进度',
  `last_time` TEXT NULL DEFAULT NULL COMMENT '上次修炼时间',
  `points` TEXT NULL DEFAULT 0 COMMENT '修炼点数',
  `completed` TEXT NULL DEFAULT 0 COMMENT '已完成次数',
  `max_progress` TEXT NULL DEFAULT 0 COMMENT '最大进度',
  `last_event` TEXT NULL DEFAULT '' COMMENT '最近事件',
  `weekly_purchases` TEXT NULL DEFAULT NULL COMMENT '每周购买记录 JSON',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天梯修炼状态';

-- 定义: features/training/transaction_service.py:380
DROP TABLE IF EXISTS `training_completion_operations`;
CREATE TABLE `training_completion_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='修炼完成回执。字段：公共列（`payload`）。无启动迁移创建，是否仍在使用待确认';

-- 定义: features/training/transaction_service.py:297
DROP TABLE IF EXISTS `training_event_operations`;
CREATE TABLE `training_event_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL DEFAULT '' COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天梯修炼事件回执';

-- 定义: features/training/migrations.py:142
DROP TABLE IF EXISTS `training_event_resolutions`;
CREATE TABLE `training_event_resolutions` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `plan_json` JSON NOT NULL COMMENT '[auto] plan_json（NOT NULL）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='修炼事件裁决';

-- 定义: features/training/migrations.py:5
DROP TABLE IF EXISTS `training_feature_migrations`;
CREATE TABLE `training_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='training 领域迁移版本';

-- 定义: features/training/transaction_service.py:465
DROP TABLE IF EXISTS `training_purchase_operations`;
CREATE TABLE `training_purchase_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL DEFAULT '' COMMENT '[auto] 请求快照（JSON）',
  `quantity` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] quantity（NOT NULL）',
  `cost` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] cost（NOT NULL）',
  `points` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] points（NOT NULL）',
  `purchased` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] purchased（NOT NULL）',
  `inventory` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] inventory（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天梯修炼购买回执';

-- 定义: features/training/transaction_service.py:160
DROP TABLE IF EXISTS `training_state_operations`;
CREATE TABLE `training_state_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `kind` TEXT NOT NULL COMMENT '[auto] kind（NOT NULL）',
  `period_key` TEXT NOT NULL COMMENT '[auto] period_key（NOT NULL）',
  `snapshot` JSON NOT NULL COMMENT '[auto] 状态快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='修炼状态变更回执';

-- 定义: compatibility/legacy_base_breakthrough.py:70
DROP TABLE IF EXISTS `tribulation_breakthrough_operations`;
CREATE TABLE `tribulation_breakthrough_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `outcome` TEXT NOT NULL COMMENT '[auto] outcome（NOT NULL）',
  `from_level` TEXT NOT NULL COMMENT '[auto] 等级',
  `to_level` TEXT NOT NULL COMMENT '[auto] 等级',
  `item_id` BIGINT NOT NULL COMMENT '[auto] item 标识',
  `item_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='渡劫突破的幂等回执';

-- 定义: compatibility/legacy_base_tribulation_state_migration.py:73
DROP TABLE IF EXISTS `tribulation_state_migration_operations`;
CREATE TABLE `tribulation_state_migration_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `user_id` TEXT NOT NULL UNIQUE COMMENT '[auto] 玩家 QQ 号',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='渡劫状态迁移的幂等回执';

-- 定义: compatibility/legacy_back_unbind.py:32
DROP TABLE IF EXISTS `unbind_item_operations`;
CREATE TABLE `unbind_item_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ 号',
  `charm_item_id` BIGINT NOT NULL COMMENT '解绑符物品 ID',
  `target_item_id` BIGINT NOT NULL COMMENT '被解绑物品 ID',
  `quantity` BIGINT NOT NULL COMMENT '解绑数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='解绑物品使用的幂等回执';

-- 定义: infrastructure/database/game_storage.py:241
DROP TABLE IF EXISTS `user_cd`;
CREATE TABLE `user_cd` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `type` BIGINT NULL DEFAULT 0 COMMENT '进行中类型，如闭关/修炼',
  `create_time` TEXT NULL DEFAULT NULL COMMENT '[auto] 创建时间',
  `scheduled_time` TEXT NULL COMMENT '计划结束时间',
  `last_check_info_time` TEXT NULL DEFAULT NULL COMMENT '[auto] last_check_info_time',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家冷却时间';

-- 定义: infrastructure/database/message_store.py:72
DROP TABLE IF EXISTS `user_nicknames`;
CREATE TABLE `user_nicknames` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `username` VARCHAR(191) NOT NULL COMMENT '[auto] username（NOT NULL）',
  `adapter` TEXT NULL COMMENT '[auto] adapter',
  `bot_id` TEXT NULL COMMENT '[auto] bot 标识',
  `source_scene` TEXT NULL COMMENT '[auto] source_scene',
  `source_group_id` VARCHAR(191) NULL COMMENT '[auto] 群号',
  `first_seen_at` TEXT NOT NULL COMMENT '[auto] first_seen_at（NOT NULL）',
  `last_seen_at` TEXT NOT NULL COMMENT '[auto] last_seen_at（NOT NULL）',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='用户昵称缓存';

-- 定义: infrastructure/database/game_storage.py:489
DROP TABLE IF EXISTS `user_tribulation`;
CREATE TABLE `user_tribulation` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `current_rate` BIGINT NULL DEFAULT 30 COMMENT '当前成功率',
  `heart_devil_count` BIGINT NULL DEFAULT 0 COMMENT '心魔次数',
  `last_time` TEXT NULL DEFAULT NULL COMMENT '[auto] last_time',
  `next_level` TEXT NULL DEFAULT NULL COMMENT '[auto] 等级',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='天劫记录';

-- 定义: infrastructure/database/game_storage.py:213
DROP TABLE IF EXISTS `user_xiuxian`;
CREATE TABLE `user_xiuxian` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '自增编号',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号；`idx_user_xiuxian_user_id_unique` 唯一索引（game_migrations.py:334）',
  `sect_id` BIGINT NULL DEFAULT NULL COMMENT '宗门与职位',
  `sect_position` BIGINT NULL DEFAULT NULL COMMENT '宗门与职位',
  `stone` BIGINT NULL DEFAULT 0 COMMENT '灵石',
  `root` TEXT NULL COMMENT '灵根、灵根类型',
  `root_type` TEXT NULL COMMENT '灵根、灵根类型',
  `root_level` BIGINT NULL DEFAULT 0 COMMENT '灵根等级',
  `level` TEXT NULL COMMENT '境界',
  `power` BIGINT NULL DEFAULT 0 COMMENT '战力',
  `create_time` BIGINT NULL COMMENT '创建时间',
  `is_sign` BIGINT NULL DEFAULT 0 COMMENT '是否签到过 / 乞讨过 / 新手 / 封禁',
  `is_beg` BIGINT NULL DEFAULT 0 COMMENT '是否签到过 / 乞讨过 / 新手 / 封禁',
  `is_novice` BIGINT NULL DEFAULT 0 COMMENT '是否签到过 / 乞讨过 / 新手 / 封禁',
  `is_ban` BIGINT NULL DEFAULT 0 COMMENT '是否签到过 / 乞讨过 / 新手 / 封禁',
  `exp` BIGINT NULL DEFAULT 0 COMMENT '修为',
  `work_num` BIGINT NULL DEFAULT 5 COMMENT '剩余打工次数',
  `user_name` VARCHAR(191) NULL DEFAULT NULL COMMENT '名字（道号改名后更新）',
  `level_up_cd` BIGINT NULL DEFAULT NULL COMMENT '突破冷却、突破成功率（推断）',
  `level_up_rate` BIGINT NULL DEFAULT 0 COMMENT '突破冷却、突破成功率（推断）',
  `mixelixir_num` BIGINT NULL DEFAULT 0 COMMENT '合成丹数量、傀儡状态',
  `puppet_status` BIGINT NULL DEFAULT 0 COMMENT '合成丹数量、傀儡状态',
  `hp` BIGINT NULL DEFAULT 0 COMMENT '战斗属性',
  `mp` BIGINT NULL DEFAULT 0 COMMENT '战斗属性',
  `atk` BIGINT NULL DEFAULT 0 COMMENT '战斗属性',
  `atkpractice` BIGINT NULL DEFAULT 0 COMMENT '攻击/气血/法力修炼加成（推断）',
  `hppractice` BIGINT NULL DEFAULT 0 COMMENT '攻击/气血/法力修炼加成（推断）',
  `mppractice` BIGINT NULL DEFAULT 0 COMMENT '攻击/气血/法力修炼加成（推断）',
  `sect_task` BIGINT NULL DEFAULT 0 COMMENT '宗门任务、贡献、已领丹药标记（推断）',
  `sect_contribution` BIGINT NULL DEFAULT 0 COMMENT '宗门任务、贡献、已领丹药标记（推断）',
  `sect_elixir_get` BIGINT NULL DEFAULT 0 COMMENT '宗门任务、贡献、已领丹药标记（推断）',
  `blessed_spot_flag` BIGINT NULL DEFAULT 0 COMMENT '福地标记与名称',
  `blessed_spot_name` TEXT NULL DEFAULT NULL COMMENT '福地标记与名称',
  `user_stamina` BIGINT NULL DEFAULT 0 COMMENT '体力',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='修仙玩家主表';

-- 定义: features/void_realm/migrations.py:14
DROP TABLE IF EXISTS `void_realm_builds`;
CREATE TABLE `void_realm_builds` (
  `owner` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `version` BIGINT NOT NULL CHECK (version>0) COMMENT '构筑结构版本号',
  `build_json` JSON NOT NULL CHECK (json_valid(build_json)) COMMENT '构筑 JSON',
  PRIMARY KEY (`owner`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界玩家预设构筑';

-- 定义: features/void_realm/migrations.py:11
DROP TABLE IF EXISTS `void_realm_catalog`;
CREATE TABLE `void_realm_catalog` (
  `owner` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `kind` VARCHAR(191) NOT NULL COMMENT '词条类别',
  `definition` VARCHAR(191) NOT NULL COMMENT '词条定义标识',
  `rank` BIGINT NOT NULL CHECK (rank BETWEEN 1 AND 5) COMMENT '词条评级 1~5',
  `first_run` TEXT NOT NULL COMMENT '首次遇到的运行 ID（推断）',
  `first_operation` TEXT NOT NULL COMMENT '首次遇到时的操作 ID（推断）',
  `highest_operation` TEXT NOT NULL COMMENT '取得最高评级时的操作 ID（推断）',
  PRIMARY KEY (`owner`, `kind`, `definition`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界玩家已遇词条图鉴';

-- 定义: features/void_realm/migrations.py:15
DROP TABLE IF EXISTS `void_realm_invites`;
CREATE TABLE `void_realm_invites` (
  `invite_id` VARCHAR(191) NOT NULL COMMENT '邀请 ID',
  `inviter` TEXT NOT NULL COMMENT '邀请者',
  `target` VARCHAR(191) NOT NULL COMMENT '被邀请者',
  `version` BIGINT NOT NULL CHECK (version>0) COMMENT '状态结构版本号',
  `expires_at` BIGINT NOT NULL COMMENT '过期时间',
  `state_json` JSON NOT NULL CHECK (json_valid(state_json)) COMMENT '邀请状态 JSON',
  PRIMARY KEY (`invite_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界 PVP 邀请';

-- 定义: features/void_realm/migrations.py:17
DROP TABLE IF EXISTS `void_realm_matches`;
CREATE TABLE `void_realm_matches` (
  `match_id` VARCHAR(191) NOT NULL COMMENT '对局 ID',
  `version` BIGINT NOT NULL CHECK (version>0) COMMENT '状态结构版本号',
  `state_json` JSON NOT NULL CHECK (json_valid(state_json)) COMMENT '对局状态 JSON',
  `updated_at` BIGINT NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`match_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界 PVP 对局状态';

-- 定义: features/void_realm/migrations.py:12
DROP TABLE IF EXISTS `void_realm_operations`;
CREATE TABLE `void_realm_operations` (
  `owner` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `operation` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `request_hash` TEXT NOT NULL COMMENT '请求 JSON 的哈希',
  `request_json` JSON NOT NULL CHECK (json_valid(request_json)) COMMENT '请求原文 JSON',
  `result_json` JSON NOT NULL CHECK (json_valid(result_json)) COMMENT '结果 JSON',
  `created_at` BIGINT NOT NULL COMMENT '创建时间',
  PRIMARY KEY (`owner`, `operation`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界按 owner+operation 的幂等回执';

-- 定义: features/void_realm/interaction_migration.py:7
DROP TABLE IF EXISTS `void_realm_previews`;
CREATE TABLE `void_realm_previews` (
  `owner` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `scene` TEXT NOT NULL COMMENT '预览场景标识',
  `context_json` JSON NOT NULL CHECK (json_valid(context_json)) COMMENT '预览上下文 JSON',
  `expires_at` BIGINT NOT NULL COMMENT '过期时间',
  PRIMARY KEY (`owner`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界待确认操作的临时预览上下文';

-- 定义: features/void_realm/migrations.py:13
DROP TABLE IF EXISTS `void_realm_profiles`;
CREATE TABLE `void_realm_profiles` (
  `owner` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `display_title` TEXT NOT NULL DEFAULT '' COMMENT '展示称号，空串表示未设置',
  PRIMARY KEY (`owner`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界玩家展示称号';

-- 定义: features/void_realm/migrations.py:18
DROP TABLE IF EXISTS `void_realm_pvp_active`;
CREATE TABLE `void_realm_pvp_active` (
  `owner` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `match_id` TEXT NOT NULL COMMENT '进行中的对局 ID',
  PRIMARY KEY (`owner`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家当前进行中的 PVP 对局指针';

-- 定义: features/void_realm/migrations.py:8
DROP TABLE IF EXISTS `void_realm_runs`;
CREATE TABLE `void_realm_runs` (
  `run_id` VARCHAR(191) NOT NULL COMMENT '运行 ID',
  `owner` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `version` BIGINT NOT NULL CHECK (version>0) COMMENT '状态结构版本号',
  `state_json` JSON NOT NULL CHECK (json_valid(state_json)) COMMENT '整局状态 JSON',
  `created_at` BIGINT NOT NULL COMMENT '创建时间',
  `updated_at` BIGINT NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`run_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='虚神界单局运行状态';

-- 定义: infrastructure/observability/audit.py:40
DROP TABLE IF EXISTS `web_audit`;
CREATE TABLE `web_audit` (
  `audit_id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '[auto] audit 标识',
  `request_id` TEXT NOT NULL COMMENT '[auto] request 标识',
  `operation_id` TEXT NOT NULL DEFAULT '' COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `job_id` TEXT NOT NULL DEFAULT '' COMMENT '[auto] job 标识',
  `user_scope` TEXT NOT NULL DEFAULT '' COMMENT '[auto] user_scope（NOT NULL）',
  `method` TEXT NOT NULL COMMENT '[auto] method（NOT NULL）',
  `path` TEXT NOT NULL COMMENT '[auto] path（NOT NULL）',
  `status` BIGINT NOT NULL COMMENT '[auto] 状态机当前状态',
  `duration_ms` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] duration_ms（NOT NULL）',
  `actor` TEXT NOT NULL COMMENT '[auto] actor（NOT NULL）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`audit_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Web 管理端审计';

-- 定义: compatibility/legacy_work_abort_cleanup.py:69
DROP TABLE IF EXISTS `work_abort_cleanup_operations`;
CREATE TABLE `work_abort_cleanup_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `reason` TEXT NOT NULL COMMENT '[auto] reason（NOT NULL）',
  `penalty` BIGINT NOT NULL COMMENT '[auto] penalty（NOT NULL）',
  `stone_remaining` BIGINT NOT NULL COMMENT '[auto] stone_remaining（NOT NULL）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='放弃打工清理回执';

-- 定义: compatibility/legacy_work_abort_cleanup.py:65
DROP TABLE IF EXISTS `work_active_snapshots`;
CREATE TABLE `work_active_snapshots` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `snapshot` JSON NOT NULL COMMENT '[auto] 状态快照（JSON）',
  `updated_at` TEXT NOT NULL COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='打工进行中快照';

-- 定义: features/work/transaction_service.py:43
DROP TABLE IF EXISTS `work_claim_operations`;
CREATE TABLE `work_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `task_name` TEXT NOT NULL COMMENT '[auto] task_name（NOT NULL）',
  `started_at` TEXT NOT NULL COMMENT '[auto] started_at（NOT NULL）',
  `remaining_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='打工领取回执';

-- 定义: compatibility/legacy_work_daily_refresh_reset.py:45
DROP TABLE IF EXISTS `work_daily_refresh_reset_operations`;
CREATE TABLE `work_daily_refresh_reset_operations` (
  `business_date` VARCHAR(191) NOT NULL COMMENT '[auto] business_date（主键）',
  `reset_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `total` BIGINT NOT NULL COMMENT '[auto] total（NOT NULL）',
  `completed` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] completed（NOT NULL）',
  `changed` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] changed（NOT NULL）',
  `status` TEXT NOT NULL DEFAULT 'running' COMMENT '[auto] 状态机当前状态',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  `updated_at` TEXT NOT NULL COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`business_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='每日刷新重置回执';

-- 定义: compatibility/legacy_work_daily_refresh_reset.py:51
DROP TABLE IF EXISTS `work_daily_refresh_reset_targets`;
CREATE TABLE `work_daily_refresh_reset_targets` (
  `business_date` VARCHAR(191) NOT NULL COMMENT '[auto] business_date（NOT NULL）',
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `status` TEXT NOT NULL DEFAULT 'pending' COMMENT '[auto] 状态机当前状态',
  `previous_count` BIGINT NULL COMMENT '[auto] 计数',
  `final_count` BIGINT NULL COMMENT '[auto] 计数',
  `updated_at` TEXT NOT NULL COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`business_date`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='每日刷新重置目标';

-- 定义: features/work/migrations.py:5
DROP TABLE IF EXISTS `work_feature_migrations`;
CREATE TABLE `work_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='work 领域迁移版本';

-- 定义: compatibility/legacy_work_item_use.py:64
DROP TABLE IF EXISTS `work_item_use_operations`;
CREATE TABLE `work_item_use_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `action` TEXT NOT NULL COMMENT '[auto] action（NOT NULL）',
  `item_remaining` BIGINT NOT NULL COMMENT '[auto] item_remaining（NOT NULL）',
  `result_snapshot` JSON NOT NULL COMMENT '[auto] 状态快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='打工道具使用回执';

-- 定义: compatibility/legacy_work_abort_cleanup.py:61
DROP TABLE IF EXISTS `work_offer_snapshots`;
CREATE TABLE `work_offer_snapshots` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `snapshot` JSON NOT NULL COMMENT '[auto] 状态快照（JSON）',
  `updated_at` TEXT NOT NULL COMMENT '[auto] 最后更新时间',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='打工邀约快照';

-- 定义: compatibility/legacy_work_refresh.py:45
DROP TABLE IF EXISTS `work_refresh_operations`;
CREATE TABLE `work_refresh_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `remaining_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `offer_snapshot` JSON NOT NULL COMMENT '[auto] 状态快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='打工刷新回执';

-- 定义: compatibility/legacy_work_settlement.py:42
DROP TABLE IF EXISTS `work_settlement_operations`;
CREATE TABLE `work_settlement_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `exp` BIGINT NOT NULL COMMENT '[auto] 经验值',
  `item_awarded` BIGINT NOT NULL COMMENT '[auto] item_awarded（NOT NULL）',
  `result_json` JSON NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='打工结算回执';

-- 定义: features/boss/transaction_service.py:242
DROP TABLE IF EXISTS `world_boss_battle_operations`;
CREATE TABLE `world_boss_battle_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` JSON NOT NULL COMMENT '请求快照',
  `boss_hp` BIGINT NOT NULL COMMENT '结算后 BOSS 血量',
  `stamina` BIGINT NOT NULL COMMENT '结算后体力',
  `battle_count` BIGINT NOT NULL COMMENT '结算后讨伐次数',
  `stone` BIGINT NOT NULL COMMENT '结算后灵石',
  `exp` BIGINT NOT NULL COMMENT '结算后经验',
  `integral` BIGINT NOT NULL COMMENT '结算后累计 BOSS 积分',
  `activity_lines` TEXT NOT NULL COMMENT '活动 BOSS 附带结算的文本行 JSON 数组',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='世界 BOSS 战斗结算回执';

-- 定义: features/boss/transaction_service.py:1278
DROP TABLE IF EXISTS `world_boss_daily_limit_reset_operations`;
CREATE TABLE `world_boss_daily_limit_reset_operations` (
  `business_date` VARCHAR(191) NOT NULL COMMENT '业务日期',
  `total` BIGINT NOT NULL COMMENT '目标玩家总数',
  `completed` BIGINT NOT NULL DEFAULT 0 COMMENT '已处理数',
  `changed` BIGINT NOT NULL DEFAULT 0 COMMENT '实际修改数',
  `skipped` BIGINT NOT NULL DEFAULT 0 COMMENT '跳过数',
  `status` TEXT NOT NULL DEFAULT 'running' COMMENT '批处理状态',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`business_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='每日限额重置批处理回执';

-- 定义: features/boss/transaction_service.py:1285
DROP TABLE IF EXISTS `world_boss_daily_limit_reset_targets`;
CREATE TABLE `world_boss_daily_limit_reset_targets` (
  `business_date` VARCHAR(191) NOT NULL COMMENT '业务日期',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `status` TEXT NOT NULL DEFAULT 'pending' COMMENT '处理状态',
  `previous_integral` BIGINT NULL COMMENT '重置前 `boss_limit.integral`',
  `previous_stone` BIGINT NULL COMMENT '重置前 `boss.boss_stone`',
  `previous_battle_count` BIGINT NULL COMMENT '重置前 `boss.boss_battle_count`',
  `updated_at` TEXT NOT NULL COMMENT '更新时间',
  PRIMARY KEY (`business_date`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='每日限额重置目标明细';

-- 定义: features/boss/transaction_service.py:825
DROP TABLE IF EXISTS `world_boss_full_refresh_operations`;
CREATE TABLE `world_boss_full_refresh_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='世界 BOSS 全量刷新回执';

-- 定义: features/boss/transaction_service.py:709
DROP TABLE IF EXISTS `world_boss_manual_spawn_operations`;
CREATE TABLE `world_boss_manual_spawn_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='手动刷新 BOSS 回执';

-- 定义: features/boss/transaction_service.py:1080
DROP TABLE IF EXISTS `world_boss_punishment_operations`;
CREATE TABLE `world_boss_punishment_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` TEXT NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='世界 BOSS 惩罚结算回执';

-- 定义: compatibility/legacy_demon_event_lifecycle.py:51
DROP TABLE IF EXISTS `world_event_state`;
CREATE TABLE `world_event_state` (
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
  `last_result` JSON NULL COMMENT '最近一次结算结果 JSON',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='玩家世界事件状态';

-- 定义: features/world_events/migrations.py:5
DROP TABLE IF EXISTS `world_events_feature_migrations`;
CREATE TABLE `world_events_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='世界事件功能迁移标记';

-- 定义: compatibility/legacy_base_xiangyuan.py:79
DROP TABLE IF EXISTS `xiangyuan_claim_operations`;
CREATE TABLE `xiangyuan_claim_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result` JSON NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='领红包回执';

-- 定义: compatibility/legacy_base_xiangyuan.py:74
DROP TABLE IF EXISTS `xiangyuan_create_operations`;
CREATE TABLE `xiangyuan_create_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `gift_id` BIGINT NOT NULL COMMENT '[auto] gift 标识',
  `send_count` BIGINT NOT NULL COMMENT '[auto] 计数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='发红包回执';

-- 定义: compatibility/legacy_base_xiangyuan.py:62
DROP TABLE IF EXISTS `xiangyuan_gift_items`;
CREATE TABLE `xiangyuan_gift_items` (
  `group_id` VARCHAR(191) NOT NULL COMMENT '[auto] 群号',
  `gift_id` BIGINT NOT NULL COMMENT '[auto] gift 标识',
  `goods_id` BIGINT NOT NULL COMMENT '[auto] goods 标识',
  `goods_name` TEXT NOT NULL COMMENT '[auto] goods_name（NOT NULL）',
  `goods_type` TEXT NOT NULL COMMENT '[auto] goods_type（NOT NULL）',
  `quantity` BIGINT NOT NULL COMMENT '[auto] quantity（NOT NULL）',
  PRIMARY KEY (`group_id`, `gift_id`, `goods_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙缘红包附带物品';

-- 定义: compatibility/legacy_base_xiangyuan.py:55
DROP TABLE IF EXISTS `xiangyuan_gifts`;
CREATE TABLE `xiangyuan_gifts` (
  `group_id` VARCHAR(191) NOT NULL COMMENT '群号与红包编号',
  `gift_id` BIGINT NOT NULL COMMENT '群号与红包编号',
  `giver_id` TEXT NOT NULL COMMENT '发送者',
  `giver_name` TEXT NOT NULL COMMENT '发送者',
  `stone_amount` BIGINT NOT NULL COMMENT '红包总灵石',
  `remaining_stone` BIGINT NOT NULL COMMENT '剩余灵石',
  `receiver_count` BIGINT NOT NULL COMMENT '可领取人数',
  `received` BIGINT NOT NULL DEFAULT 0 COMMENT '已领取人数',
  `create_time` TEXT NOT NULL COMMENT '创建时间',
  PRIMARY KEY (`group_id`, `gift_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙缘红包主表';

-- 定义: compatibility/legacy_base_xiangyuan.py:50
DROP TABLE IF EXISTS `xiangyuan_groups`;
CREATE TABLE `xiangyuan_groups` (
  `group_id` VARCHAR(191) NOT NULL COMMENT '[auto] 群号',
  `next_gift_id` BIGINT NOT NULL DEFAULT 1 COMMENT '下一个红包编号',
  `legacy_imported` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] legacy_imported（NOT NULL）',
  PRIMARY KEY (`group_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙缘红包群计数器';

-- 定义: compatibility/legacy_base_xiangyuan.py:68
DROP TABLE IF EXISTS `xiangyuan_receivers`;
CREATE TABLE `xiangyuan_receivers` (
  `group_id` VARCHAR(191) NOT NULL COMMENT '[auto] 群号',
  `gift_id` BIGINT NOT NULL COMMENT '[auto] gift 标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `stone` BIGINT NOT NULL COMMENT '领取灵石',
  `items` JSON NOT NULL COMMENT '领取物品 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`group_id`, `gift_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙缘红包领取记录';

-- 定义: features/trade/trade_repository.py:1004
DROP TABLE IF EXISTS `xianshi_clear_operations`;
CREATE TABLE `xianshi_clear_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `listing_count` BIGINT NOT NULL COMMENT '下架的上架记录数',
  `refunded_quantity` BIGINT NOT NULL COMMENT '退回物品总数',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙肆一键清空上架回执';

-- 定义: features/trade/trade_repository.py:1768
DROP TABLE IF EXISTS `xianshi_item`;
CREATE TABLE `xianshi_item` (
  `id` VARCHAR(191) NOT NULL COMMENT '上架记录 ID',
  `user_id` TEXT NULL COMMENT '卖家 QQ，`''0''` 为系统商品',
  `goods_id` BIGINT NULL COMMENT '物品 ID',
  `name` TEXT NULL COMMENT '物品名称',
  `type` TEXT NULL COMMENT '物品类型',
  `price` BIGINT NULL COMMENT '单价',
  `quantity` BIGINT NULL COMMENT '在售数量',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='闲市挂单';

-- 定义: features/trade/trade_repository.py:495
DROP TABLE IF EXISTS `xianshi_listing_operations`;
CREATE TABLE `xianshi_listing_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `seller_id` TEXT NOT NULL COMMENT '卖家 QQ',
  `goods_id` BIGINT NOT NULL COMMENT '物品 ID',
  `name` TEXT NOT NULL COMMENT '物品名称',
  `goods_type` TEXT NOT NULL COMMENT '物品类型',
  `price` BIGINT NOT NULL COMMENT '单价',
  `requested_quantity` BIGINT NOT NULL COMMENT '请求上架数量',
  `listed_quantity` BIGINT NOT NULL COMMENT '实际上架数量',
  `fee_charged` BIGINT NOT NULL COMMENT '上架手续费',
  `stamina_cost` BIGINT NOT NULL DEFAULT 0 COMMENT '体力消耗',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙肆上架操作的幂等回执';

-- 定义: features/trade/trade_repository.py:1103
DROP TABLE IF EXISTS `xianshi_name_removal_operations`;
CREATE TABLE `xianshi_name_removal_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `seller_id` TEXT NOT NULL COMMENT '卖家 QQ',
  `item_name` TEXT NOT NULL COMMENT '物品名称',
  `requested_quantity` BIGINT NOT NULL COMMENT '请求下架数量',
  `removed_quantity` BIGINT NOT NULL COMMENT '实际下架数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙肆按名称下架回执';

-- 定义: features/trade/trade_repository.py:1781
DROP TABLE IF EXISTS `xianshi_operations`;
CREATE TABLE `xianshi_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `listing_id` TEXT NOT NULL COMMENT '被购买的上架记录 ID',
  `buyer_id` TEXT NOT NULL COMMENT '买家 QQ',
  `seller_id` TEXT NOT NULL COMMENT '卖家 QQ',
  `goods_id` BIGINT NOT NULL COMMENT '物品 ID',
  `name` TEXT NOT NULL COMMENT '物品名称',
  `goods_type` TEXT NOT NULL COMMENT '物品类型',
  `quantity` BIGINT NOT NULL COMMENT '购买数量',
  `total_cost` BIGINT NOT NULL COMMENT '总价',
  `stamina_operation_id` TEXT NOT NULL DEFAULT '' COMMENT '对应的体力扣减回执 ID',
  `stamina_cost` BIGINT NOT NULL DEFAULT 0 COMMENT '体力消耗',
  `stamina_charged` BIGINT NOT NULL DEFAULT 0 COMMENT '是否已扣体力（0/1，推断）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙肆购买操作的幂等回执';

-- 定义: features/trade/trade_repository.py:711
DROP TABLE IF EXISTS `xianshi_plan_listing_operations`;
CREATE TABLE `xianshi_plan_listing_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `seller_id` TEXT NOT NULL COMMENT '卖家 QQ',
  `listing_plan` TEXT NOT NULL COMMENT '上架计划 JSON',
  `listed_quantity` BIGINT NOT NULL COMMENT '实际上架总数',
  `fee_charged` BIGINT NOT NULL COMMENT '手续费合计',
  `stamina_cost` BIGINT NOT NULL DEFAULT 0 COMMENT '体力消耗合计',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙肆计划上架操作的幂等回执';

-- 定义: features/trade/trade_repository.py:912
DROP TABLE IF EXISTS `xianshi_removal_operations`;
CREATE TABLE `xianshi_removal_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `listing_id` TEXT NOT NULL COMMENT '上架记录 ID（`xianshi_item.id`）',
  `seller_id` TEXT NOT NULL COMMENT '卖家 QQ',
  `goods_id` BIGINT NOT NULL COMMENT '物品 ID',
  `name` TEXT NOT NULL COMMENT '物品名称',
  `goods_type` TEXT NOT NULL COMMENT '物品类型',
  `refunded_quantity` BIGINT NOT NULL COMMENT '退回背包的数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙肆下架操作的幂等回执';

-- 定义: features/trade/trade_repository.py:1810
DROP TABLE IF EXISTS `xianshi_stamina_operations`;
CREATE TABLE `xianshi_stamina_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `buyer_id` TEXT NOT NULL COMMENT '买家 QQ',
  `stamina_cost` BIGINT NOT NULL COMMENT '体力消耗',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙肆购买体力扣减回执';

-- 定义: features/trade/migrations.py:216
DROP TABLE IF EXISTS `xianshi_watch_operations`;
CREATE TABLE `xianshi_watch_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `action` TEXT NOT NULL COMMENT '动作（关注/取消关注，取值待确认）',
  `goods_name` TEXT NOT NULL COMMENT '物品名称',
  `result` JSON NOT NULL COMMENT '结果 JSON',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙肆关注/取消关注回执';

-- 定义: features/trade/migrations.py:211
DROP TABLE IF EXISTS `xianshi_watchlist`;
CREATE TABLE `xianshi_watchlist` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `goods_name` VARCHAR(191) NOT NULL COMMENT '关注的物品名称（不区分大小写）',
  `created_at` TEXT NOT NULL COMMENT '关注时间（应用层写入）',
  PRIMARY KEY (`user_id`, `goods_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='仙肆商品关注列表';

-- 定义: infrastructure/database/game_migrations.py:216
DROP TABLE IF EXISTS `xiuxian_numeric_rank_generation`;
CREATE TABLE `xiuxian_numeric_rank_generation` (
  `singleton` BIGINT NOT NULL COMMENT 'singleton=1',
  `generation` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] generation（NOT NULL）',
  `exp_generation` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] exp_generation（NOT NULL）',
  `stone_generation` BIGINT NOT NULL DEFAULT 0 COMMENT '[auto] stone_generation（NOT NULL）',
  PRIMARY KEY (`singleton`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='数值排行代数';
