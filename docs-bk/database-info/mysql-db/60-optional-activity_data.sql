-- ==========================================================================
-- schema: activity_data    来源: activity.db（运行时 ATTACH）
-- 用途: 可选库：活动 BOSS 伤害/里程碑/状态
-- ==========================================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
CREATE DATABASE IF NOT EXISTS `activity_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE `activity_data`;


-- 定义: features/activity/migrations.py:29
DROP TABLE IF EXISTS `activity_boss_damage`;
CREATE TABLE `activity_boss_damage` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `total_damage` BIGINT NOT NULL DEFAULT 0 COMMENT '累计伤害',
  `update_time` TEXT NULL DEFAULT '' COMMENT '更新时间',
  PRIMARY KEY (`activity_key`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动 BOSS 玩家伤害累计';

-- 定义: features/activity/migrations.py:30
DROP TABLE IF EXISTS `activity_boss_fight_log`;
CREATE TABLE `activity_boss_fight_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '流水号',
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `damage` BIGINT NOT NULL DEFAULT 0 COMMENT '本次伤害',
  `fight_date` VARCHAR(191) NULL DEFAULT '' COMMENT '战斗日期',
  `source` VARCHAR(191) NULL DEFAULT '' COMMENT '伤害来源（推断）',
  `create_time` TEXT NULL DEFAULT '' COMMENT '创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动 BOSS 战斗流水';

-- 定义: features/activity/migrations.py:31
DROP TABLE IF EXISTS `activity_boss_milestone`;
CREATE TABLE `activity_boss_milestone` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `milestone_key` VARCHAR(191) NOT NULL COMMENT '里程碑标识',
  `unlocked_time` TEXT NULL DEFAULT '' COMMENT '解锁时间',
  PRIMARY KEY (`activity_key`, `milestone_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动 BOSS 里程碑解锁';

-- 定义: features/activity/migrations.py:28
DROP TABLE IF EXISTS `activity_boss_state`;
CREATE TABLE `activity_boss_state` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `hp_left` BIGINT NOT NULL COMMENT '剩余血量',
  `max_hp` BIGINT NOT NULL COMMENT '最大血量',
  `update_time` TEXT NULL DEFAULT '' COMMENT '更新时间',
  PRIMARY KEY (`activity_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动 BOSS 血量';
