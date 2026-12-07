-- ==========================================================================
-- schema: legacy_activity    来源: activity/activity.db（旧活动库，运行时迁移来源）
-- 用途: 旧活动库：仅存在于历史目录，已被迁移流程读取并导入主库，默认不创建
-- ==========================================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
CREATE DATABASE IF NOT EXISTS `legacy_activity` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
USE `legacy_activity`;


-- 定义: features/activity/migrations.py:29
CREATE TABLE IF NOT EXISTS `activity_boss_damage` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `total_damage` BIGINT NOT NULL DEFAULT 0 COMMENT '累计伤害',
  `update_time` VARCHAR(32) NULL DEFAULT ('') COMMENT '更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`activity_key`, `user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='活动 BOSS 玩家伤害累计';

-- 定义: features/activity/migrations.py:30
CREATE TABLE IF NOT EXISTS `activity_boss_fight_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '流水号',
  `activity_key` VARCHAR(153) NOT NULL COMMENT '活动标识',
  `user_id` VARCHAR(153) NOT NULL COMMENT '玩家',
  `damage` BIGINT NOT NULL DEFAULT 0 COMMENT '本次伤害',
  `fight_date` VARCHAR(153) NULL DEFAULT ('') COMMENT '战斗日期',
  `source` VARCHAR(153) NULL DEFAULT ('') COMMENT '伤害来源（推断）',
  `create_time` VARCHAR(32) NULL DEFAULT ('') COMMENT '创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='活动 BOSS 战斗流水';

-- 定义: features/activity/migrations.py:31
CREATE TABLE IF NOT EXISTS `activity_boss_milestone` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `milestone_key` VARCHAR(191) NOT NULL COMMENT '里程碑标识',
  `unlocked_time` VARCHAR(32) NULL DEFAULT ('') COMMENT '解锁时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`activity_key`, `milestone_key`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='活动 BOSS 里程碑解锁';

-- 定义: features/activity/migrations.py:28
CREATE TABLE IF NOT EXISTS `activity_boss_state` (
  `activity_key` VARCHAR(191) NOT NULL COMMENT '活动标识',
  `hp_left` DECIMAL(65,0) NOT NULL COMMENT '剩余血量',
  `max_hp` DECIMAL(65,0) NOT NULL COMMENT '最大血量',
  `update_time` VARCHAR(32) NULL DEFAULT ('') COMMENT '更新时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`activity_key`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='活动 BOSS 血量';
