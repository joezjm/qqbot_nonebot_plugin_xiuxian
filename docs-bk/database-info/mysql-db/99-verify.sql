-- 导入后自检：表数量、字段数量、注释缺失
SELECT TABLE_SCHEMA AS db, COUNT(*) AS tables_count
FROM information_schema.TABLES
WHERE TABLE_SCHEMA IN ('game_data','player_data','trade_data','impart_data','message_data')
  AND TABLE_TYPE = 'BASE TABLE'
GROUP BY TABLE_SCHEMA ORDER BY TABLE_SCHEMA;

-- 表注释缺失
SELECT TABLE_SCHEMA, TABLE_NAME FROM information_schema.TABLES
WHERE TABLE_SCHEMA LIKE '%data%' AND TABLE_COMMENT = '';

-- 字段注释缺失
SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA IN ('game_data','player_data','trade_data','impart_data','message_data')
  AND COLUMN_COMMENT = '';

-- 无主键表
SELECT t.TABLE_SCHEMA, t.TABLE_NAME FROM information_schema.TABLES t
LEFT JOIN information_schema.TABLE_CONSTRAINTS c
  ON c.TABLE_SCHEMA = t.TABLE_SCHEMA AND c.TABLE_NAME = t.TABLE_NAME
 AND c.CONSTRAINT_TYPE = 'PRIMARY KEY'
WHERE t.TABLE_SCHEMA IN ('game_data','player_data','trade_data','impart_data','message_data')
  AND t.TABLE_TYPE = 'BASE TABLE' AND c.CONSTRAINT_NAME IS NULL;
