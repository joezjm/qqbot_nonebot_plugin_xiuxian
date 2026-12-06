-- ==========================================================================
-- schema: message_data    来源: message.db
-- 用途: 消息归档：群消息落库与检索
-- ==========================================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
CREATE DATABASE IF NOT EXISTS `message_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE `message_data`;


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

-- 定义: infrastructure/database/migrations.py:39
DROP TABLE IF EXISTS `schema_migrations`;
CREATE TABLE `schema_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '如 `base.001`、`arena.011`、`legacy.dufang.003`',
  `name` TEXT NOT NULL COMMENT '[auto] name（NOT NULL）',
  `applied_at` TEXT NOT NULL COMMENT '[auto] applied_at（NOT NULL）',
  `duration_ms` BIGINT NOT NULL COMMENT '[auto] duration_ms（NOT NULL）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='迁移版本记录';
