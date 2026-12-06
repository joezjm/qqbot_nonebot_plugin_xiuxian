-- ==========================================================================
-- schema: guishi_trade_data    来源: guishi_trade.db（运行时 ATTACH）
-- 用途: 可选库：鬼市交易
-- ==========================================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
CREATE DATABASE IF NOT EXISTS `guishi_trade_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE `guishi_trade_data`;


-- 定义: compatibility/legacy_guishi_stone.py:66
DROP TABLE IF EXISTS `guishi_info`;
CREATE TABLE `guishi_info` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ',
  `stored_stone` BIGINT NULL DEFAULT 0 COMMENT '暂存灵石（经 `xiuxian_int_store` 编码，大数可能为 TEXT）',
  `items` JSON NULL DEFAULT '{}' COMMENT '暂存物品 JSON，键为物品 ID（推断）',
  PRIMARY KEY (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='柜市信息';

-- 定义: features/trade/trade_repository.py:1411
DROP TABLE IF EXISTS `guishi_order_create_operations`;
CREATE TABLE `guishi_order_create_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` JSON NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `order_id` TEXT NOT NULL COMMENT '[auto] order 标识',
  `order_type` TEXT NOT NULL COMMENT '[auto] order_type（NOT NULL）',
  `amount` BIGINT NOT NULL COMMENT '[auto] 数量/金额',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  PRIMARY KEY (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='鬼市求购/摆摊下单操作的幂等回执';
