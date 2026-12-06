-- ==========================================================================
-- schema: trade_data    来源: trade.db
-- 用途: 交易：鬼市账户、挂单、成交、拍卖
-- ==========================================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
CREATE DATABASE IF NOT EXISTS `trade_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
USE `trade_data`;


-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `admin_id_swap_step_receipts` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload_hash` TEXT NOT NULL COMMENT '请求参数哈希',
  `updated_cells` BIGINT NOT NULL COMMENT '本步更新的单元格数',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='QQ 交换分步回执（各库通用）';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `admin_id_update_step_receipts` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload_hash` TEXT NOT NULL COMMENT '请求参数哈希',
  `updated_cells` BIGINT NOT NULL COMMENT '本步更新的单元格数',
  `created_at` TEXT NOT NULL COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='QQ 变更分步回执（各库通用）';

-- 定义: infrastructure/database/game_storage.py:3199
CREATE TABLE IF NOT EXISTS `auction_player_upload` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `item_id` BIGINT NOT NULL COMMENT '物品 ID（同一玩家同一物品只能登记一条）',
  `item_name` TEXT NOT NULL COMMENT '物品名称',
  `start_price` BIGINT NOT NULL COMMENT '起拍价',
  `user_name` TEXT NOT NULL COMMENT '玩家名称',
  PRIMARY KEY (`user_id`, `item_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='拍卖上架';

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
  PRIMARY KEY (`event_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='领域事件发件箱';

-- 定义: features/trade/migrations.py:64
CREATE TABLE IF NOT EXISTS `guishi_expired_order_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` LONGTEXT NOT NULL COMMENT '请求参数 JSON',
  `order_id` TEXT NOT NULL COMMENT '过期订单号',
  `user_id` TEXT NOT NULL COMMENT '订单所有者 QQ',
  `goods_id` BIGINT NOT NULL COMMENT '物品 ID',
  `item_name` TEXT NOT NULL COMMENT '物品名称',
  `goods_type` TEXT NOT NULL COMMENT '物品类型',
  `refunded_quantity` BIGINT NOT NULL COMMENT '退回数量',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='鬼市过期订单退款回执';

-- 定义: features/trade/migrations.py:83
CREATE TABLE IF NOT EXISTS `guishi_immediate_match_requests` (
  `order_id` VARCHAR(191) NOT NULL COMMENT '发起即时撮合的订单号',
  `order_type` TEXT NOT NULL COMMENT '订单类型',
  `user_id` TEXT NOT NULL COMMENT '玩家 QQ',
  `status` VARCHAR(32) NOT NULL DEFAULT 'pending' COMMENT '请求状态（其他取值待确认）',
  `reason` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '拒绝原因（业务失败契约中的 `reason`）',
  `subject` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '拒绝所针对的对象（业务失败契约中的 `subject`）',
  `qiugou_order_id` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '关联的求购订单号',
  `baitan_order_id` VARCHAR(32) NOT NULL DEFAULT ('') COMMENT '关联的摆摊订单号',
  PRIMARY KEY (`order_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='鬼市即时撮合请求状态';

-- 定义: compatibility/legacy_guishi_stone.py:66
CREATE TABLE IF NOT EXISTS `guishi_info` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `stored_stone` DECIMAL(65,0) NULL DEFAULT 0 COMMENT '暂存灵石（经 `xiuxian_int_store` 编码，大数可能为 TEXT）',
  `items` LONGTEXT NULL DEFAULT ('{}') COMMENT '暂存物品 JSON，键为物品 ID（推断）',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='柜市信息';

-- 定义: features/trade/trade_repository.py:1642
CREATE TABLE IF NOT EXISTS `guishi_match_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` LONGTEXT NOT NULL COMMENT '请求参数 JSON',
  `result` TEXT NOT NULL COMMENT '撮合结果 JSON（`result.__dict__` 序列化）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='鬼市撮合操作的幂等回执';

-- 定义: features/trade/migrations.py:45
CREATE TABLE IF NOT EXISTS `guishi_order_cancel_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '幂等键',
  `payload` LONGTEXT NOT NULL COMMENT '请求参数 JSON',
  `order_id` TEXT NOT NULL COMMENT '被撤销的订单号',
  `order_type` TEXT NOT NULL COMMENT '订单类型（qiugou/baitan）',
  `user_id` TEXT NOT NULL COMMENT '订单所有者 QQ',
  `goods_id` BIGINT NOT NULL COMMENT '物品 ID',
  `item_name` TEXT NOT NULL COMMENT '物品名称',
  `goods_type` TEXT NOT NULL COMMENT '物品类型',
  `refunded_quantity` BIGINT NOT NULL COMMENT '退回数量',
  `refunded_stone` BIGINT NOT NULL COMMENT '退回灵石',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='鬼市撤单操作的幂等回执';

-- 定义: features/trade/trade_repository.py:1411
CREATE TABLE IF NOT EXISTS `guishi_order_create_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `order_id` TEXT NOT NULL COMMENT '[auto] order 标识',
  `order_type` TEXT NOT NULL COMMENT '[auto] order_type（NOT NULL）',
  `amount` BIGINT NOT NULL COMMENT '[auto] 数量/金额',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='鬼市求购/摆摊下单操作的幂等回执';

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
  PRIMARY KEY (`operation_id`, `action`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='幂等台账';

-- 定义: infrastructure/database/migrations.py:39
CREATE TABLE IF NOT EXISTS `schema_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '如 `base.001`、`arena.011`、`legacy.dufang.003`',
  `name` TEXT NOT NULL COMMENT '[auto] name（NOT NULL）',
  `checksum` TEXT NOT NULL COMMENT '[auto] checksum（NOT NULL）',
  `applied_at` TEXT NOT NULL COMMENT '[auto] applied_at（NOT NULL）',
  `duration_ms` BIGINT NOT NULL COMMENT '[auto] duration_ms（NOT NULL）',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='迁移版本记录';
