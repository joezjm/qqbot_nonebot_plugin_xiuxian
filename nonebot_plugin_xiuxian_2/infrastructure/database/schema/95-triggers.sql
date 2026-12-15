-- ==========================================================================

-- 触发器：应用启动时实际创建的触发器，已按 MySQL 语法移植；可重复导入

-- 源码中出现但启动不创建的触发器仅以 SQLite 原文列在末尾，供参考

-- ==========================================================================

SET NAMES utf8mb4;


USE `impart_data`;
-- CREATE TRIGGER 不能放进预处理语句：先按名字删再建，可重复导入。
DROP TRIGGER IF EXISTS `impart_crystal_exact_write_guard`;
DELIMITER $$
CREATE TRIGGER `impart_crystal_exact_write_guard` BEFORE UPDATE ON `xiuxian_impart` FOR EACH ROW
BEGIN
    IF NOT (NEW.`stone_num` <=> OLD.`stone_num`) AND (NEW.`stone_num_exact` <=> OLD.`stone_num_exact`) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'crystal balance write requires exact shadow';
    END IF;
END$$
DELIMITER ;


-- 来源: features/impart/migrations.py:190
-- SQLite 原文（启动不创建，参考）:
-- CREATE TRIGGER IF NOT EXISTS impart_crystal_exact_write_guard BEFORE UPDATE OF stone_num ON xiuxian_impart WHEN NEW.stone_num IS NOT OLD.stone_num AND NEW.stone_num_exact IS OLD.stone_num_exact BEGIN SELECT RAISE(ABORT,'crystal balance write requires exact shadow'); END


-- 来源: infrastructure/database/game_migrations.py:234
-- SQLite 原文（启动不创建，参考）:
-- CREATE TRIGGER IF NOT EXISTS xiuxian_numeric_rank_generation_{operation} AFTER {expr} ON user_xiuxian{condition} BEGIN UPDATE xiuxian_numeric_rank_generation SET generation=generation+1 WHERE singleton=1; END

