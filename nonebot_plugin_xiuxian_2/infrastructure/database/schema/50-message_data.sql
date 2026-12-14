-- ==========================================================================
-- schema: message_data    来源: message.db
-- 用途: 消息归档与昵称
-- ==========================================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
CREATE DATABASE IF NOT EXISTS `message_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
USE `message_data`;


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

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `messages` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '[auto] 主键',
  `adapter` VARCHAR(76) NULL COMMENT '[auto] adapter',
  `bot_id` TEXT NULL COMMENT '[auto] bot 标识',
  `direction` VARCHAR(76) NOT NULL COMMENT '方向、群/私聊场景',
  `scene` VARCHAR(76) NOT NULL COMMENT '[auto] scene（NOT NULL）',
  `message_id` VARCHAR(191) NULL COMMENT '[auto] message 标识',
  `reference_id` VARCHAR(191) NULL COMMENT '[auto] reference 标识',
  `source_message_id` VARCHAR(191) NULL COMMENT '[auto] source_message 标识',
  `group_id` VARCHAR(76) NULL COMMENT '[auto] 群号',
  `group_name` TEXT NULL COMMENT '[auto] group_name',
  `user_id` VARCHAR(76) NULL COMMENT '[auto] 玩家 QQ 号',
  `username` TEXT NULL COMMENT '[auto] username',
  `nickname` TEXT NULL COMMENT '[auto] nickname',
  `avatar` TEXT NULL COMMENT '[auto] avatar',
  `content` TEXT NULL COMMENT '[auto] content',
  `reply_used_count` DECIMAL(65,0) NULL DEFAULT 0 COMMENT '[auto] 计数',
  `created_at` VARCHAR(76) NOT NULL COMMENT '[auto] 创建时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='消息缓存';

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

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `user_nicknames` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '[auto] 玩家 QQ 号',
  `username` VARCHAR(191) NOT NULL COMMENT '[auto] username（NOT NULL）',
  `adapter` TEXT NULL COMMENT '[auto] adapter',
  `bot_id` TEXT NULL COMMENT '[auto] bot 标识',
  `source_scene` TEXT NULL COMMENT '[auto] source_scene',
  `source_group_id` VARCHAR(191) NULL COMMENT '[auto] 群号',
  `first_seen_at` TEXT NOT NULL COMMENT '[auto] first_seen_at（NOT NULL）',
  `last_seen_at` TEXT NOT NULL COMMENT '[auto] last_seen_at（NOT NULL）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='用户昵称缓存';
