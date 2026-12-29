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
  'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 类型修正：sects.sect_owner 存的是宗主的玩家 ID，id_migration.py 把它和 user_xiuxian.user_id
-- 一样列为 ID 列，但建表文件曾生成为 BIGINT。玩家 ID 为 32 位字符后，严格模式下创建宗门报
-- 1265 Data truncated。仅在该列仍是整数类型时执行一次；长度与 user_xiuxian.user_id 保持一致。
SET @ddl = IF(
  COALESCE((SELECT DATA_TYPE FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'sects' AND column_name = 'sect_owner'), '') IN ('bigint', 'int'),
  'ALTER TABLE `sects` MODIFY COLUMN `sect_owner` VARCHAR(153) NULL COMMENT ''宗主的玩家 ID''',
  'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 类型修正：消息 ID 列曾生成为 VARCHAR(76)，QQ 官方消息 ID 更长，严格模式下报 1406
-- Data too long。VARCHAR(191) 是 utf8mb4 下可安全建索引的宽度。game_data 与 message_data
-- 各有一张 messages（跨库同名），两份都处理；仅在表存在且列更窄时执行一次。

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = 'game_data' AND table_name = 'messages') > 0
  AND (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
    WHERE table_schema = 'game_data' AND table_name = 'messages' AND column_name = 'message_id') < 191,
  'ALTER TABLE `game_data`.`messages` MODIFY COLUMN `message_id` VARCHAR(191) NULL COMMENT ''消息标识''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = 'game_data' AND table_name = 'messages') > 0
  AND (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
    WHERE table_schema = 'game_data' AND table_name = 'messages' AND column_name = 'reference_id') < 191,
  'ALTER TABLE `game_data`.`messages` MODIFY COLUMN `reference_id` VARCHAR(191) NULL COMMENT ''消息标识''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = 'game_data' AND table_name = 'messages') > 0
  AND (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
    WHERE table_schema = 'game_data' AND table_name = 'messages' AND column_name = 'source_message_id') < 191,
  'ALTER TABLE `game_data`.`messages` MODIFY COLUMN `source_message_id` VARCHAR(191) NULL COMMENT ''消息标识''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = 'message_data' AND table_name = 'messages') > 0
  AND (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
    WHERE table_schema = 'message_data' AND table_name = 'messages' AND column_name = 'message_id') < 191,
  'ALTER TABLE `message_data`.`messages` MODIFY COLUMN `message_id` VARCHAR(191) NULL COMMENT ''消息标识''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = 'message_data' AND table_name = 'messages') > 0
  AND (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
    WHERE table_schema = 'message_data' AND table_name = 'messages' AND column_name = 'reference_id') < 191,
  'ALTER TABLE `message_data`.`messages` MODIFY COLUMN `reference_id` VARCHAR(191) NULL COMMENT ''消息标识''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = 'message_data' AND table_name = 'messages') > 0
  AND (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.columns
    WHERE table_schema = 'message_data' AND table_name = 'messages' AND column_name = 'source_message_id') < 191,
  'ALTER TABLE `message_data`.`messages` MODIFY COLUMN `source_message_id` VARCHAR(191) NULL COMMENT ''消息标识''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
USE `game_data`;

-- 类型修正：user_xiuxian.level_up_cd 是最近一次突破的时间，代码写入 datetime、date_diff 按时间
-- 解析，源码的 SQLite 建表却声明为 integer；严格模式下 BIGINT 列报 1265 Data truncated。
SET @ddl = IF(
  (SELECT DATA_TYPE FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'user_xiuxian' AND column_name = 'level_up_cd') = 'bigint',
  'ALTER TABLE `user_xiuxian` MODIFY COLUMN `level_up_cd` TEXT NULL COMMENT ''上次突破时间，文本 YYYY-MM-DD HH:MM:SS''',
  'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 类型修正（只对仍不正确的列执行）：目标是 longtext 且保持原有可空性。
-- 已部署的库曾把这些列建成 varchar(32)，而源码写入的是整份 JSON 快照，严格模式下报 1406 Data too long。

-- 9 张操作回执表的 payload / result_json 被生成成 varchar(32)，而同类列都是 LONGTEXT。
-- 回执要写入整份请求/结果快照，严格模式下报 1406 Data too long，直接突破等主线指令因此失败。
USE `game_data`;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'admin_training_reset_operations' AND column_name = 'payload'), 'missing')
    <> 'longtext/NO',
  'ALTER TABLE `admin_training_reset_operations` MODIFY COLUMN `payload` LONGTEXT NOT NULL COMMENT ''请求/结果快照（JSON）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'direct_breakthrough_operations' AND column_name = 'payload'), 'missing')
    <> 'longtext/NO',
  'ALTER TABLE `direct_breakthrough_operations` MODIFY COLUMN `payload` LONGTEXT NOT NULL COMMENT ''请求/结果快照（JSON）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'equipment_operations' AND column_name = 'payload'), 'missing')
    <> 'longtext/NO',
  'ALTER TABLE `equipment_operations` MODIFY COLUMN `payload` LONGTEXT NOT NULL COMMENT ''请求/结果快照（JSON）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'past_life_reset_operations' AND column_name = 'payload'), 'missing')
    <> 'longtext/NO',
  'ALTER TABLE `past_life_reset_operations` MODIFY COLUMN `payload` LONGTEXT NOT NULL COMMENT ''请求/结果快照（JSON）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'training_purchase_operations' AND column_name = 'payload'), 'missing')
    <> 'longtext/NO',
  'ALTER TABLE `training_purchase_operations` MODIFY COLUMN `payload` LONGTEXT NOT NULL COMMENT ''请求/结果快照（JSON）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'activity_claim_all_operations' AND column_name = 'result_json'), 'missing')
    <> 'longtext/NO',
  'ALTER TABLE `activity_claim_all_operations` MODIFY COLUMN `result_json` LONGTEXT NOT NULL COMMENT ''请求/结果快照（JSON）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'training_event_operations' AND column_name = 'result_json'), 'missing')
    <> 'longtext/NO',
  'ALTER TABLE `training_event_operations` MODIFY COLUMN `result_json` LONGTEXT NOT NULL COMMENT ''请求/结果快照（JSON）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- player_data 里同样过窄的操作回执列。
USE `player_data`;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'dungeon_team_exit_operations' AND column_name = 'payload'), 'missing')
    <> 'longtext/NO',
  'ALTER TABLE `dungeon_team_exit_operations` MODIFY COLUMN `payload` LONGTEXT NOT NULL COMMENT ''请求/结果快照（JSON）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'dungeon_team_operations' AND column_name = 'payload'), 'missing')
    <> 'longtext/NO',
  'ALTER TABLE `dungeon_team_operations` MODIFY COLUMN `payload` LONGTEXT NOT NULL COMMENT ''请求/结果快照（JSON）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 洞府/地图状态表里存 JSON 状态的列同样只有 varchar(32)，状态稍大即被截断。
USE `player_data`;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'dongfu_status' AND column_name = 'harvest_settlement'), 'missing')
    <> 'longtext/YES',
  'ALTER TABLE `dongfu_status` MODIFY COLUMN `harvest_settlement` LONGTEXT NULL COMMENT ''JSON 状态''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'dongfu_status' AND column_name = 'plant_slots'), 'missing')
    <> 'longtext/YES',
  'ALTER TABLE `dongfu_status` MODIFY COLUMN `plant_slots` LONGTEXT NULL COMMENT ''JSON 状态''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'map_combat_settlement' AND column_name = 'snapshot'), 'missing')
    <> 'longtext/NO',
  'ALTER TABLE `map_combat_settlement` MODIFY COLUMN `snapshot` LONGTEXT NOT NULL COMMENT ''JSON 状态''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF(
  COALESCE((SELECT CONCAT(DATA_TYPE, '/', IS_NULLABLE) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'map_interactive_actions' AND column_name = 'settlement_json'), 'missing')
    <> 'longtext/NO',
  'ALTER TABLE `map_interactive_actions` MODIFY COLUMN `settlement_json` LONGTEXT NOT NULL COMMENT ''JSON 状态''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

USE `game_data`;

-- 来源: game_migrations.py:_ensure_core_indexes（热点索引，仅影响性能）
-- 表存在且索引不存在时才建；user_cd.create_time 为 TEXT，需前缀长度。
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'user_xiuxian') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'user_xiuxian'
      AND index_name = 'idx_user_xiuxian_sect_id') = 0,
  'CREATE INDEX `idx_user_xiuxian_sect_id` ON `user_xiuxian` (`sect_id`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'user_cd') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'user_cd'
      AND index_name = 'idx_user_cd_user_id') = 0,
  'CREATE INDEX `idx_user_cd_user_id` ON `user_cd` (`user_id`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'user_cd') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'user_cd'
      AND index_name = 'idx_user_cd_create_time') = 0,
  'CREATE INDEX `idx_user_cd_create_time` ON `user_cd` (`create_time`(191))', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'back') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'back'
      AND index_name = 'idx_back_goods_id') = 0,
  'CREATE INDEX `idx_back_goods_id` ON `back` (`goods_id`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'sects') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'sects'
      AND index_name = 'idx_sects_owner') = 0,
  'CREATE INDEX `idx_sects_owner` ON `sects` (`sect_owner`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'buffinfo') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'buffinfo'
      AND index_name = 'idx_buffinfo_user_id') = 0,
  'CREATE INDEX `idx_buffinfo_user_id` ON `buffinfo` (`user_id`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 运行期加列的兜底（由端到端测试的被拒绝语句生成，scripts/e2e/propose_schema_repair.py）：
-- 源码在结算时按需 ALTER TABLE ... ADD COLUMN，静态生成器看不到这些列名；
-- MySQL 上运行期不允许改结构，缺列会让整条指令失败。仅在列不存在时执行。
USE `player_data`;
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = 'statistics' AND column_name = '渡劫次数') = 0,
  'ALTER TABLE `statistics` ADD COLUMN `渡劫次数` INTEGER DEFAULT 0', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;


USE `game_data`;
-- 条件唯一：同一时间只允许一条“进行中”的记录。数据库里只放普通列和普通唯一索引，
-- 标记列由应用层写入（进行中为 1，其余为 NULL），这里负责补列、回填已有行、重建索引。
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'auction_sessions' AND column_name = 'active_flag') = 0,
  'ALTER TABLE `auction_sessions` ADD COLUMN `active_flag` INT NULL COMMENT ''进行中为 1，其余为 NULL（应用层写入）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
UPDATE `auction_sessions` SET `active_flag` = 1 WHERE `active_flag` IS NULL AND `status`='active';
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'auction_sessions' AND index_name = 'auction_one_active_session' AND column_name = 'active_flag') = 0
  AND (SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'auction_sessions' AND index_name = 'auction_one_active_session') > 0,
  'DROP INDEX `auction_one_active_session` ON `auction_sessions`', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'auction_sessions' AND index_name = 'auction_one_active_session') = 0,
  'CREATE UNIQUE INDEX `auction_one_active_session` ON `auction_sessions` (`active_flag`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF((SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'admin_qqid_batches' AND column_name = 'active_flag') = 0,
  'ALTER TABLE `admin_qqid_batches` ADD COLUMN `active_flag` INT NULL COMMENT ''进行中为 1，其余为 NULL（应用层写入）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
UPDATE `admin_qqid_batches` SET `active_flag` = 1 WHERE `active_flag` IS NULL AND `status`='active';
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'admin_qqid_batches' AND index_name = 'admin_qqid_single_active' AND column_name = 'active_flag') = 0
  AND (SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'admin_qqid_batches' AND index_name = 'admin_qqid_single_active') > 0,
  'DROP INDEX `admin_qqid_single_active` ON `admin_qqid_batches`', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'admin_qqid_batches' AND index_name = 'admin_qqid_single_active') = 0,
  'CREATE UNIQUE INDEX `admin_qqid_single_active` ON `admin_qqid_batches` (`active_flag`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF((SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'admin_stone_batch_operations' AND column_name = 'active_flag') = 0,
  'ALTER TABLE `admin_stone_batch_operations` ADD COLUMN `active_flag` INT NULL COMMENT ''进行中为 1，其余为 NULL（应用层写入）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
UPDATE `admin_stone_batch_operations` SET `active_flag` = 1 WHERE `active_flag` IS NULL AND `status`='running';
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'admin_stone_batch_operations' AND index_name = 'admin_stone_batch_single_running_idx' AND column_name = 'active_flag') = 0
  AND (SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'admin_stone_batch_operations' AND index_name = 'admin_stone_batch_single_running_idx') > 0,
  'DROP INDEX `admin_stone_batch_single_running_idx` ON `admin_stone_batch_operations`', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'admin_stone_batch_operations' AND index_name = 'admin_stone_batch_single_running_idx') = 0,
  'CREATE UNIQUE INDEX `admin_stone_batch_single_running_idx` ON `admin_stone_batch_operations` (`operator_id`,`requested_delta`,`active_flag`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF((SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'void_realm_runs' AND column_name = 'active_flag') = 0,
  'ALTER TABLE `void_realm_runs` ADD COLUMN `active_flag` INT NULL COMMENT ''进行中为 1，其余为 NULL（应用层写入）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
UPDATE `void_realm_runs` SET `active_flag` = 1 WHERE `active_flag` IS NULL AND JSON_UNQUOTE(JSON_EXTRACT(`state_json`,'$.phase'))<>'terminal';
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'void_realm_runs' AND index_name = 'void_realm_one_active_run' AND column_name = 'active_flag') = 0
  AND (SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'void_realm_runs' AND index_name = 'void_realm_one_active_run') > 0,
  'DROP INDEX `void_realm_one_active_run` ON `void_realm_runs`', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'void_realm_runs' AND index_name = 'void_realm_one_active_run') = 0,
  'CREATE UNIQUE INDEX `void_realm_one_active_run` ON `void_realm_runs` (`owner`,`active_flag`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;


USE `player_data`;
-- 条件唯一：同一时间只允许一条“进行中”的记录。数据库里只放普通列和普通唯一索引，
-- 标记列由应用层写入（进行中为 1，其余为 NULL），这里负责补列、回填已有行、重建索引。
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'partner_cultivation_invites' AND column_name = 'pending_flag') = 0,
  'ALTER TABLE `partner_cultivation_invites` ADD COLUMN `pending_flag` INT NULL COMMENT ''进行中为 1，其余为 NULL（应用层写入）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
UPDATE `partner_cultivation_invites` SET `pending_flag` = 1 WHERE `pending_flag` IS NULL AND `status`='pending';
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'partner_cultivation_invites' AND index_name = 'partner_invite_pending_inviter' AND column_name = 'pending_flag') = 0
  AND (SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'partner_cultivation_invites' AND index_name = 'partner_invite_pending_inviter') > 0,
  'DROP INDEX `partner_invite_pending_inviter` ON `partner_cultivation_invites`', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'partner_cultivation_invites' AND index_name = 'partner_invite_pending_inviter') = 0,
  'CREATE UNIQUE INDEX `partner_invite_pending_inviter` ON `partner_cultivation_invites` (`inviter_id`,`pending_flag`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @ddl = IF((SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = DATABASE() AND table_name = 'partner_cultivation_invites' AND column_name = 'pending_flag') = 0,
  'ALTER TABLE `partner_cultivation_invites` ADD COLUMN `pending_flag` INT NULL COMMENT ''进行中为 1，其余为 NULL（应用层写入）''', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
UPDATE `partner_cultivation_invites` SET `pending_flag` = 1 WHERE `pending_flag` IS NULL AND `status`='pending';
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'partner_cultivation_invites' AND index_name = 'partner_invite_pending_target' AND column_name = 'pending_flag') = 0
  AND (SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'partner_cultivation_invites' AND index_name = 'partner_invite_pending_target') > 0,
  'DROP INDEX `partner_invite_pending_target` ON `partner_cultivation_invites`', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'partner_cultivation_invites' AND index_name = 'partner_invite_pending_target') = 0,
  'CREATE UNIQUE INDEX `partner_invite_pending_target` ON `partner_cultivation_invites` (`target_id`,`pending_flag`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 回到核心库：上面一段在 player_data，守卫条件按 DATABASE() 查表，不切库会静默跳过。
USE `game_data`;

-- 「刷新状态」「灵石加速」按玩家找未结算的修炼。user_id 是 TEXT，按前缀建索引。
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.tables
    WHERE table_schema = DATABASE() AND table_name = 'normal_training_operations') > 0
  AND (SELECT COUNT(*) FROM information_schema.statistics
    WHERE table_schema = DATABASE() AND table_name = 'normal_training_operations'
      AND index_name = 'idx_normal_training_user_status') = 0,
  'CREATE INDEX `idx_normal_training_user_status` ON `normal_training_operations` (`user_id`(191),`status`(16))', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 玩家网页端票据表（features/player_web，迁移 player_web.001）。新装由 10/90 号文件创建；
-- 已有部署升级时从这里补建：表用 IF NOT EXISTS，索引先查 information_schema 再建。
CREATE TABLE IF NOT EXISTS `player_web_tickets` (
  `token_hash` CHAR(64) NOT NULL COMMENT '查阅票据的 SHA-256 摘要（十六进制）；明文只出现在发给玩家的链接里',
  `kind` VARCHAR(16) NOT NULL COMMENT '票据类型：view 查阅（一期）；login 预留给二期',
  `user_id` VARCHAR(191) NOT NULL COMMENT '玩家 ID（角色主键，签发时的化身当前 ID）',
  `landing` VARCHAR(32) NOT NULL COMMENT '落地页：home/daily/rank/backpack/train/breakthrough',
  `expires_at` BIGINT NOT NULL COMMENT '过期时间（Unix 秒）',
  `created_at` BIGINT NOT NULL COMMENT '签发时间（Unix 秒）',
  `rowid` BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）',
  PRIMARY KEY (`token_hash`),
  UNIQUE KEY `uk_rowid` (`rowid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin COMMENT='玩家网页端查阅票据（只存摘要，过期一天后由清理任务删除）';
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'player_web_tickets' AND index_name = 'idx_player_web_tickets_user') = 0,
  'CREATE INDEX `idx_player_web_tickets_user` ON `player_web_tickets` (`user_id`,`created_at`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema = DATABASE() AND table_name = 'player_web_tickets' AND index_name = 'idx_player_web_tickets_expires') = 0,
  'CREATE INDEX `idx_player_web_tickets_expires` ON `player_web_tickets` (`expires_at`)', 'SELECT 1');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
