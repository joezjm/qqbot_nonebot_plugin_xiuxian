-- ==========================================================================
-- 新建 5 个业务库（旧活动库不创建，只作迁移来源）
-- 排序规则用 utf8mb4_bin：操作 ID 等标识按字节精确比较，与 SQLite 的 = 行为一致
-- ==========================================================================
SET NAMES utf8mb4;

-- game_data: 主游戏库：玩家主表、宗门、背包、副本、战斗、经济、活动回执
--   原 SQLite 文件: xiuxian.db
CREATE DATABASE IF NOT EXISTS `game_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

-- player_data: 玩家个人数据：竞技场、塔、统计宽表、传承、命途
--   原 SQLite 文件: player.db
CREATE DATABASE IF NOT EXISTS `player_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

-- trade_data: 交易：鬼市账户、挂单、成交、拍卖
--   原 SQLite 文件: trade.db
CREATE DATABASE IF NOT EXISTS `trade_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

-- impart_data: 传承/虚神界：传承主表与传承卡
--   原 SQLite 文件: xiuxian_impart.db
CREATE DATABASE IF NOT EXISTS `impart_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

-- message_data: 消息归档与昵称
--   原 SQLite 文件: message.db
CREATE DATABASE IF NOT EXISTS `message_data` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

-- legacy_activity: 旧活动库：仅存在于历史目录，已被迁移流程读取并导入主库，默认不创建
--   原 SQLite 文件: activity/activity.db（旧活动库，运行时迁移来源）
-- 非目标库，不创建。

