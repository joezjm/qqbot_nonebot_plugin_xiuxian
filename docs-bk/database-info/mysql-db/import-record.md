# 建表脚本导入验证记录

> 由 `scripts/sqlite_to_mysql/import_verify.py` 在隔离实例上生成，请勿手工编辑。

- 实例：MySQL `8.0.46`，临时数据目录，无共享数据
- 结论：**通过**，0 项问题

## 首次导入

| 文件 | 退出码 | 耗时 | 首条错误 |
| --- | --- | --- | --- |
| 00-create-schemas.sql | 0 | 0.0s | 无 |
| 10-game_data.sql | 0 | 1.4s | 无 |
| 20-player_data.sql | 0 | 0.3s | 无 |
| 30-trade_data.sql | 0 | 0.0s | 无 |
| 40-impart_data.sql | 0 | 0.1s | 无 |
| 50-message_data.sql | 0 | 0.0s | 无 |
| 90-indexes.sql | 0 | 0.6s | 无 |
| 95-triggers.sql | 0 | 0.0s | 无 |

## 重复导入（幂等性）

| 文件 | 退出码 | 首条错误 |
| --- | --- | --- |
| 00-create-schemas.sql | 0 | 无 |
| 10-game_data.sql | 0 | 无 |
| 20-player_data.sql | 0 | 无 |
| 30-trade_data.sql | 0 | 无 |
| 40-impart_data.sql | 0 | 无 |
| 50-message_data.sql | 0 | 无 |
| 95-triggers.sql | 0 | 无 |

## 库内结构与生成文件比对

| 库 | 脚本中的表数 | 实例中的表数 | 字段数 | 无主键表 | 索引行数 | 缺表注释 |
| --- | --- | --- | --- | --- | --- | --- |
| game_data | 457 | 457 | 2630 | 2 | 748 | 0 |
| player_data | 103 | 103 | 683 | 0 | 153 | 0 |
| trade_data | 13 | 13 | 87 | 0 | 18 | 0 |
| impart_data | 15 | 15 | 119 | 1 | 20 | 0 |
| message_data | 6 | 6 | 58 | 0 | 38 | 0 |

## TEXT/JSON 列的表达式默认值数量（由服务器强制，能导入即合法）

| 数量 |
| --- |
| 0 |

## 大小写重复表名

| 库 | 小写表名 | 数量 |
| --- | --- | --- |

## 自增主键列

| 库 | 表 | 列 |
| --- | --- | --- |
| game_data | activity_boss_fight_log | id |
| game_data | activity_collect_drop_log | id |
| game_data | activity_pass_event_log | id |
| game_data | activity_point_event_log | id |
| game_data | activity_sign_log | id |
| game_data | activity_task_claim_log | id |
| game_data | auction_history | id |
| game_data | auction_pending_items | id |
| game_data | buffinfo | id |
| game_data | economy_log | id |
| game_data | entertainment_newapi_accounts | account_id |
| game_data | lottery_winner_history | id |
| game_data | messages | id |
| game_data | operation_audit | audit_id |
| game_data | sects | sect_id |
| game_data | user_xiuxian | id |
| game_data | web_audit | audit_id |
| impart_data | operation_audit | audit_id |
| message_data | messages | id |
| message_data | operation_audit | audit_id |
| player_data | operation_audit | audit_id |
| trade_data | operation_audit | audit_id |

## 无主键表

| 库 | 表 |
| --- | --- |
| game_data | back |
| game_data | xiuxian_impart_duplicate_archive |
| impart_data | xiuxian_impart_duplicate_archive |

## 实例参数

| 项 | 值 |
| --- | --- |
| MySQL 版本 | 8.0.46 |
| sql_mode | ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION |
| lower_case_table_names | 1 |
| innodb_page_size | 16384 |
| character_set_server | utf8mb4 |
| 最长列名（字节） | 36 |
| 最长字符列长度 | 4294967295 |
