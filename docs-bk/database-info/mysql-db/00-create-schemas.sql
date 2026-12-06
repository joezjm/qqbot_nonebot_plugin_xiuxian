-- ==========================================================================
-- 新建 5 个主库与 2 个可选库，以及三个账号（按需改密码）
-- ==========================================================================
SET NAMES utf8mb4;

-- game_data: 主游戏库：玩家主表、宗门、背包、副本、战斗、经济、活动回执
--   原 SQLite 文件: xiuxian.db
CREATE DATABASE IF NOT EXISTS `game_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

-- player_data: 玩家个人数据：伙伴、命途、统计宽表、天赋、附灵
--   原 SQLite 文件: player.db
CREATE DATABASE IF NOT EXISTS `player_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

-- trade_data: 交易：挂单、成交、拍卖、平台回执
--   原 SQLite 文件: trade.db
CREATE DATABASE IF NOT EXISTS `trade_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

-- impart_data: 传承/虚神界：传承任务、属性继承
--   原 SQLite 文件: xiuxian_impart.db
CREATE DATABASE IF NOT EXISTS `impart_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

-- message_data: 消息归档：群消息落库与检索
--   原 SQLite 文件: message.db
CREATE DATABASE IF NOT EXISTS `message_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

-- activity_data: 可选库：活动 BOSS 伤害/里程碑/状态（可选库，使用前请确认部署配置）
--   原 SQLite 文件: activity.db（运行时 ATTACH）
CREATE DATABASE IF NOT EXISTS `activity_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

-- guishi_trade_data: 可选库：鬼市交易（可选库，使用前请确认部署配置）
--   原 SQLite 文件: guishi_trade.db（运行时 ATTACH）
CREATE DATABASE IF NOT EXISTS `guishi_trade_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

-- 账号：运行时读写 / 只读 / 迁移
-- 生产环境请替换密码并限制来源主机
CREATE USER IF NOT EXISTS 'xiuxian_rw'@'%' IDENTIFIED BY 'change-me-rw';
CREATE USER IF NOT EXISTS 'xiuxian_ro'@'%' IDENTIFIED BY 'change-me-ro';
CREATE USER IF NOT EXISTS 'xiuxian_migrate'@'%' IDENTIFIED BY 'change-me-migrate';

GRANT SELECT, INSERT, UPDATE, DELETE ON `game_data`.* TO 'xiuxian_rw'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON `player_data`.* TO 'xiuxian_rw'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON `trade_data`.* TO 'xiuxian_rw'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON `impart_data`.* TO 'xiuxian_rw'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON `message_data`.* TO 'xiuxian_rw'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON `activity_data`.* TO 'xiuxian_rw'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON `guishi_trade_data`.* TO 'xiuxian_rw'@'%';

GRANT SELECT ON `game_data`.* TO 'xiuxian_ro'@'%';
GRANT SELECT ON `player_data`.* TO 'xiuxian_ro'@'%';
GRANT SELECT ON `trade_data`.* TO 'xiuxian_ro'@'%';
GRANT SELECT ON `impart_data`.* TO 'xiuxian_ro'@'%';
GRANT SELECT ON `message_data`.* TO 'xiuxian_ro'@'%';
GRANT SELECT ON `activity_data`.* TO 'xiuxian_ro'@'%';
GRANT SELECT ON `guishi_trade_data`.* TO 'xiuxian_ro'@'%';

GRANT ALL PRIVILEGES ON `game_data`.* TO 'xiuxian_migrate'@'%';
GRANT ALL PRIVILEGES ON `player_data`.* TO 'xiuxian_migrate'@'%';
GRANT ALL PRIVILEGES ON `trade_data`.* TO 'xiuxian_migrate'@'%';
GRANT ALL PRIVILEGES ON `impart_data`.* TO 'xiuxian_migrate'@'%';
GRANT ALL PRIVILEGES ON `message_data`.* TO 'xiuxian_migrate'@'%';
GRANT ALL PRIVILEGES ON `activity_data`.* TO 'xiuxian_migrate'@'%';
GRANT ALL PRIVILEGES ON `guishi_trade_data`.* TO 'xiuxian_migrate'@'%';

FLUSH PRIVILEGES;
