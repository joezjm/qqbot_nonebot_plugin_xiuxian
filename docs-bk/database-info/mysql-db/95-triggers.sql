-- ==========================================================================

-- 触发器：SQLite 原文，需按 MySQL 语法逐条人工改写后启用

-- 原先依赖 rowid / RAISE(IGNORE) 的逻辑在 MySQL 下需重新设计

-- ==========================================================================

SET NAMES utf8mb4;


-- 来源: features/impart/migrations.py:190
-- SQLite 原文:
-- CREATE TRIGGER IF NOT EXISTS impart_crystal_exact_write_guard BEFORE UPDATE OF stone_num ON xiuxian_impart WHEN NEW.stone_num IS NOT OLD.stone_num AND NEW.stone_num_exact IS OLD.stone_num_exact BEGIN SELECT RAISE(ABORT,'crystal balance write requires exact shadow'); END


-- 来源: infrastructure/database/game_migrations.py:234
-- SQLite 原文:
-- CREATE TRIGGER IF NOT EXISTS xiuxian_numeric_rank_generation_{operation} AFTER {expr} ON user_xiuxian{condition} BEGIN UPDATE xiuxian_numeric_rank_generation SET generation=generation+1 WHERE singleton=1; END

