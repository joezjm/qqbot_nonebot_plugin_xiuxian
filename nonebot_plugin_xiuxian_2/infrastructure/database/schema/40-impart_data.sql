-- ==========================================================================
-- schema: impart_data    来源: xiuxian_impart.db
-- 用途: 传承/虚神界：传承主表与传承卡
-- ==========================================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
CREATE DATABASE IF NOT EXISTS `impart_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
USE `impart_data`;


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
CREATE TABLE IF NOT EXISTS `impart_battle_batch_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '[auto] 操作幂等键，重复提交返回同一回执',
  `payload` LONGTEXT NOT NULL COMMENT '[auto] 请求快照（JSON）',
  `result_json` LONGTEXT NOT NULL COMMENT '[auto] 业务结果快照（JSON）',
  `created_at` DATETIME(6) NULL DEFAULT CURRENT_TIMESTAMP(6) COMMENT '[auto] 创建时间',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='虚神界战斗批次回执';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `impart_card_compose_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` LONGTEXT NOT NULL COMMENT '请求摘要 JSON',
  `source_quantity` BIGINT NOT NULL COMMENT '合成后源卡剩余数量',
  `target_quantity` BIGINT NOT NULL COMMENT '合成后目标卡数量',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='传承卡合成回执';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `impart_card_disassemble_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` LONGTEXT NOT NULL COMMENT '请求摘要 JSON',
  `card_quantity` BIGINT NOT NULL COMMENT '分解后该卡剩余数量',
  `stone_quantity` BIGINT NOT NULL COMMENT '操作后结晶余额',
  `stone_quantity_exact` DECIMAL(65,0) NULL COMMENT '余额精确文本',
  `stone_quantity_precision_state` VARCHAR(32) NOT NULL DEFAULT 'exact' COMMENT '余额精度状态',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='传承卡分解回执';

-- 定义: features/impart/impart_data.py:41
CREATE TABLE IF NOT EXISTS `impart_cards` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 QQ 号',
  `card_name` VARCHAR(191) NOT NULL COMMENT '卡牌名称（对应 `impart_all` 卡牌定义）',
  `quantity` BIGINT NULL DEFAULT 1 COMMENT '持有数量',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`user_id`, `card_name`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='用户持有传承卡及数量';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `impart_crystal_draw_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` LONGTEXT NOT NULL COMMENT '请求摘要 JSON',
  `wish` BIGINT NOT NULL COMMENT '抽卡时祈愿值',
  `stone_num` DECIMAL(65,0) NOT NULL COMMENT '操作后结晶余额',
  `exp_day` DECIMAL(65,0) NOT NULL COMMENT '本次获得/累计的虚神界天数（推断）',
  `cards_json` TEXT NOT NULL COMMENT '抽卡结果 JSON',
  `stone_num_exact` DECIMAL(65,0) NULL COMMENT '余额精确文本',
  `stone_num_precision_state` VARCHAR(32) NOT NULL DEFAULT 'exact' COMMENT '余额精度状态',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='结晶传承抽卡的幂等回执';

-- 定义: features/impart/migrations.py:173
CREATE TABLE IF NOT EXISTS `impart_legacy_crystal_operations` (
  `operation_id` VARCHAR(191) NOT NULL COMMENT '操作 ID',
  `payload` LONGTEXT NOT NULL COMMENT '请求摘要 JSON',
  `result_json` LONGTEXT NOT NULL COMMENT '迁移结果 JSON',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`operation_id`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='旧版结晶余额迁移回执';

-- 定义: observed:sqlite-startup:0
CREATE TABLE IF NOT EXISTS `impart_pk_feature_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '[auto] version（主键）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`version`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='虚神界功能迁移标记';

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

-- 定义: features/admin/transaction_service.py:2040
CREATE TABLE IF NOT EXISTS `xiuxian_impart` (
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家',
  `stone_num` DECIMAL(65,0) NULL DEFAULT 0 COMMENT '水晶数量（数值列）',
  `NO` BIGINT NULL COMMENT '[auto] NO',
  `USERID` TEXT NULL COMMENT '[auto] USERID',
  `level` BIGINT NULL COMMENT '[auto] 等级',
  `root` BIGINT NULL COMMENT '[auto] root',
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '编号',
  `impart_hp_per` BIGINT NULL DEFAULT 0 COMMENT '气血/攻击/法力加成百分比',
  `impart_atk_per` BIGINT NULL DEFAULT 0 COMMENT '气血/攻击/法力加成百分比',
  `impart_mp_per` BIGINT NULL DEFAULT 0 COMMENT '气血/攻击/法力加成百分比',
  `impart_exp_up` BIGINT NULL DEFAULT 0 COMMENT '经验加成',
  `boss_atk` BIGINT NULL DEFAULT 0 COMMENT '对 Boss 攻击加成',
  `impart_know_per` BIGINT NULL DEFAULT 0 COMMENT '悟性/爆发加成（推断）',
  `impart_burst_per` BIGINT NULL DEFAULT 0 COMMENT '悟性/爆发加成（推断）',
  `impart_mix_per` BIGINT NULL DEFAULT 0 COMMENT '炼丹/收获加成（推断）',
  `impart_reap_per` BIGINT NULL DEFAULT 0 COMMENT '炼丹/收获加成（推断）',
  `impart_two_exp` BIGINT NULL DEFAULT 0 COMMENT '双修经验加成',
  `impart_lv` BIGINT NULL DEFAULT 0 COMMENT '传音等级/次数（推断）',
  `impart_num` BIGINT NULL DEFAULT 0 COMMENT '传音等级/次数（推断）',
  `exp_day` DECIMAL(65,0) NULL DEFAULT 0 COMMENT '每日经验（推断）',
  `wish` BIGINT NULL DEFAULT 0 COMMENT '许愿次数（推断）',
  `stone_num_exact` DECIMAL(65,0) NULL COMMENT '水晶余额的精确文本影子列',
  `stone_num_precision_state` VARCHAR(32) NOT NULL DEFAULT 'exact' COMMENT '结晶精度状态（`exact` 等，取值由 `xiuxian_crystal_precision_state` 决定）',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_id` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='传音/水晶数据';

-- 定义: features/impart/migrations.py:263
CREATE TABLE IF NOT EXISTS `xiuxian_impart_duplicate_archive` (
  `__xiuxian_archive_source_rowid` BIGINT NULL COMMENT '[auto] __xiuxian_archive_source_rowid',
  `id` BIGINT NULL COMMENT '[auto] 主键',
  `user_id` TEXT NULL COMMENT '[auto] 玩家 QQ 号',
  `impart_hp_per` BIGINT NULL COMMENT '[auto] impart_hp_per',
  `impart_atk_per` BIGINT NULL COMMENT '[auto] impart_atk_per',
  `impart_mp_per` BIGINT NULL COMMENT '[auto] impart_mp_per',
  `impart_exp_up` BIGINT NULL COMMENT '[auto] impart_exp_up',
  `boss_atk` BIGINT NULL COMMENT '[auto] boss_atk',
  `impart_know_per` BIGINT NULL COMMENT '[auto] impart_know_per',
  `impart_burst_per` BIGINT NULL COMMENT '[auto] impart_burst_per',
  `impart_mix_per` BIGINT NULL COMMENT '[auto] impart_mix_per',
  `impart_reap_per` BIGINT NULL COMMENT '[auto] impart_reap_per',
  `impart_two_exp` BIGINT NULL COMMENT '[auto] 经验值',
  `stone_num` DECIMAL(65,0) NULL COMMENT '[auto] stone_num',
  `impart_lv` BIGINT NULL COMMENT '[auto] impart_lv',
  `impart_num` BIGINT NULL COMMENT '[auto] impart_num',
  `exp_day` DECIMAL(65,0) NULL COMMENT '[auto] exp_day',
  `wish` BIGINT NULL COMMENT '[auto] wish',
  `stone_num_exact` DECIMAL(65,0) NULL COMMENT '[auto] stone_num_exact',
  `stone_num_precision_state` VARCHAR(32) NULL COMMENT '[auto] stone_num_precision_state',
  `__xiuxian_archive_effective_rowid` BIGINT NULL COMMENT '[auto] __xiuxian_archive_effective_rowid',
  `__xiuxian_archive_classification` TEXT NULL COMMENT '[auto] __xiuxian_archive_classification',
  `__xiuxian_archive_conflicting_fields` TEXT NULL COMMENT '[auto] __xiuxian_archive_conflicting_fields',
  `__xiuxian_archive_migration` TEXT NULL COMMENT '[auto] __xiuxian_archive_migration',
  `__xiuxian_archive_created_at` TEXT NULL COMMENT '[auto] 创建时间',
  `__xiuxian_archive_restored_at` TEXT NULL COMMENT '[auto] __xiuxian_archive_restored_at',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='[auto] [TODO] xiuxian_impart_duplicate_archive 用途待补充';
