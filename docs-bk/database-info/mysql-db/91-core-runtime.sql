-- ==========================================================================
-- 91-core-runtime.sql
--
-- 核心迁移器（infrastructure/database/game_migrations.py）在启动时依赖、但静态
-- 生成器看不到的对象：它们由 f-string / 循环拼出，未进入 10/90 号文件。
--
-- 只做加法且可重复导入：表用 IF NOT EXISTS，索引先查 information_schema 再建。
-- 已有的表、列、索引不会被修改。安装器和 `install_macos.sh update` 都会导入。
-- ==========================================================================
SET NAMES utf8mb4;
USE `game_data`;

-- 来源: game_migrations.py:_ensure_migration_table
CREATE TABLE IF NOT EXISTS `xiuxian_schema_migrations` (
  `version` VARCHAR(191) NOT NULL COMMENT '核心迁移版本',
  `applied_at` VARCHAR(32) NOT NULL COMMENT '应用时间',
  PRIMARY KEY (`version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='核心库迁移记录（game_migrations.py）';

-- 类型修正（只对需要修正的实例执行一次）：user_xiuxian.create_time 在源码的 SQLite 建表中
-- 声明为 integer，但注册写入、_safe_parse_dt 读取与 DATE() 统计都按
-- 'YYYY-MM-DD HH:MM:SS' 文本处理；严格模式下 BIGINT 列会报 1265 Data truncated。
SET @ddl = IF(
  (SELECT DATA_TYPE FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'user_xiuxian' AND column_name = 'create_time') = 'bigint',
  'ALTER TABLE `user_xiuxian` MODIFY COLUMN `create_time` TEXT NULL COMMENT ''注册时间，文本 YYYY-MM-DD HH:MM:SS''',
  'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 类型修正：消息 ID 列曾生成为 VARCHAR(76)，QQ 官方消息 ID 更长，严格模式下报 1406
-- Data too long。VARCHAR(191) 是 utf8mb4 下可安全建索引的宽度。game_data 与 message_data
-- 各有一张 messages（跨库同名），两份都处理；仅在表存在且列更窄时执行一次。

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = 'game_data' AND table_name = 'messages') > 0
  AND (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
    WHERE table_schema = 'game_data' AND table_name = 'messages' AND column_name = 'message_id') < 191,
  'ALTER TABLE `game_data`.`messages` MODIFY COLUMN `message_id` VARCHAR(191) NULL COMMENT ''消息标识''', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = 'game_data' AND table_name = 'messages') > 0
  AND (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
    WHERE table_schema = 'game_data' AND table_name = 'messages' AND column_name = 'reference_id') < 191,
  'ALTER TABLE `game_data`.`messages` MODIFY COLUMN `reference_id` VARCHAR(191) NULL COMMENT ''消息标识''', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = 'game_data' AND table_name = 'messages') > 0
  AND (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
    WHERE table_schema = 'game_data' AND table_name = 'messages' AND column_name = 'source_message_id') < 191,
  'ALTER TABLE `game_data`.`messages` MODIFY COLUMN `source_message_id` VARCHAR(191) NULL COMMENT ''消息标识''', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = 'message_data' AND table_name = 'messages') > 0
  AND (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
    WHERE table_schema = 'message_data' AND table_name = 'messages' AND column_name = 'message_id') < 191,
  'ALTER TABLE `message_data`.`messages` MODIFY COLUMN `message_id` VARCHAR(191) NULL COMMENT ''消息标识''', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = 'message_data' AND table_name = 'messages') > 0
  AND (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
    WHERE table_schema = 'message_data' AND table_name = 'messages' AND column_name = 'reference_id') < 191,
  'ALTER TABLE `message_data`.`messages` MODIFY COLUMN `reference_id` VARCHAR(191) NULL COMMENT ''消息标识''', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = 'message_data' AND table_name = 'messages') > 0
  AND (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
    WHERE table_schema = 'message_data' AND table_name = 'messages' AND column_name = 'source_message_id') < 191,
  'ALTER TABLE `message_data`.`messages` MODIFY COLUMN `source_message_id` VARCHAR(191) NULL COMMENT ''消息标识''', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
USE `game_data`;

-- 类型修正：user_xiuxian.level_up_cd 是最近一次突破的时间，代码写入 datetime、date_diff 按时间
-- 解析，源码的 SQLite 建表却声明为 integer；严格模式下 BIGINT 列报 1265 Data truncated。
SET @ddl = IF(
  (SELECT DATA_TYPE FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'user_xiuxian' AND column_name = 'level_up_cd') = 'bigint',
  'ALTER TABLE `user_xiuxian` MODIFY COLUMN `level_up_cd` TEXT NULL COMMENT ''上次突破时间，文本 YYYY-MM-DD HH:MM:SS''',
  'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 来源: game_migrations.py:_ensure_core_indexes（热点索引，仅影响性能）
-- 表存在且索引不存在时才建；user_cd.create_time 为 TEXT，需前缀长度。
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'user_xiuxian') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'user_xiuxian'
      AND index_name = 'idx_user_xiuxian_sect_id') = 0,
  'CREATE INDEX `idx_user_xiuxian_sect_id` ON `user_xiuxian` (`sect_id`)', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'user_cd') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'user_cd'
      AND index_name = 'idx_user_cd_user_id') = 0,
  'CREATE INDEX `idx_user_cd_user_id` ON `user_cd` (`user_id`)', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'user_cd') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'user_cd'
      AND index_name = 'idx_user_cd_create_time') = 0,
  'CREATE INDEX `idx_user_cd_create_time` ON `user_cd` (`create_time`(191))', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'back') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'back'
      AND index_name = 'idx_back_goods_id') = 0,
  'CREATE INDEX `idx_back_goods_id` ON `back` (`goods_id`)', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'sects') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'sects'
      AND index_name = 'idx_sects_owner') = 0,
  'CREATE INDEX `idx_sects_owner` ON `sects` (`sect_owner`)', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'buffinfo') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'buffinfo'
      AND index_name = 'idx_buffinfo_user_id') = 0,
  'CREATE INDEX `idx_buffinfo_user_id` ON `buffinfo` (`user_id`)', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
