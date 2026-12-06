# 第 0 步技术验证记录

> 由 `scripts/sqlite_to_mysql/step0_verify.py` 在隔离实例上生成，请勿手工编辑。

- 实例：MySQL `8.0.46`，本机临时目录，无共享数据
- 结果：29 / 29 项符合预期，0 项不符

| 决策 | 验证项 | 假设 | 实测 | 结论 |
| --- | --- | --- | --- | --- |
| D1 占位符 | 字面 % 与 ? 共存 | prepared cursor 绑定 ?，SQL 里的 % 不需要写成 %% | [["a%", "2024"]] | 符合 |
| D1 占位符 | LIKE 含 % 的参数值 | 参数值里的 % 由驱动处理 | [[1]] | 符合 |
| D1 占位符 | 不带参数的语句含 % | 无参数执行时不做格式化，% 原样保留 | [["a%"]] | 符合 |
| D1 占位符 | 参数类型 None/int/str | None->NULL，整数原样 | [[null, 7, "x"]] | 符合 |
| D1 占位符 | 同一条语句重复使用? | 参数个数不符时驱动报错 | MySQL 1210: Incorrect number of arguments executing prepared statement | 符合 |
| D1 占位符 | 问号出现在注释里 | prepared 不会把注释里的 ? 当占位符 | [[3]] | 符合 |
| D9 INSERT IGNORE | 重复键 | 首次 1 行；重复 0 行不抛异常，紧跟 SHOW WARNINGS 可读到 1062 警告 | [1, 0, [], [1062]] | 符合 |
| D9 INSERT IGNORE | 数值超出 DECIMAL(65,0) | 超范围值经 prepared cursor 发出时驱动抛 SystemError，行未写入；必须在客户端拦截 | ["SystemError", 0, 0] | 符合 |
| DECIMAL | 普通 INSERT 超出范围 | 严格模式报 1264，事务不会静默截断 | MySQL 1264: Out of range value for column 'n' at row 1 | 符合 |
| DECIMAL | 65 位整数精确存取 | DECIMAL(65,0) 存 65 位整数不丢精度（n+1 不等于 n） | ["0", "tuple"] | 符合 |
| D10 ON DUPLICATE | 受影响行数 | 插入 1，更新 2，值未变 0 —— 与 SQLite rowcount 语义不同 | [1, 2, 0] | 符合 |
| D6 命名锁 | 持有/阻塞/重入/提交后 | 同会话可重入；事务提交不释放；释放需与获取次数一致 | [1, 0, 1, 0, 1, 0, 0.0] | 符合 |
| D6 命名锁 | 连接断开 | 连接关闭后锁自动释放 | 1 | 符合 |
| D7 跨库 | 单事务跨 schema 回滚 | 两个库的写入一起回滚 | [0, 0] | 符合 |
| D14 DDL | 事务内建表后回滚 | CREATE TABLE 隐式提交，之前的写入不会被回滚 | 1 | 符合 |
| D14 DDL | savepoint 内建表 | 建表使已有 savepoint 失效（1305），随后回滚无效，两条写入都保留了下来 | [1305, 2] | 符合 |
| D15 表名大小写 | 建为 CaseProbe 后用 caseprobe 查询 | lower_case_table_names=2 时表名比较不区分大小写（与 SQLite 一致） | 1 | 符合 |
| D16 幂等键比较 | 默认排序规则下的大小写 | utf8mb4_0900_ai_ci 不区分大小写；BINARY 区分 | [1, 1, 0] | 符合 |
| 索引长度 | 5 列 VARCHAR(191) 复合主键 | 默认 16KB 页上限 3072 字节，3820 字节的键建不起来 | MySQL 1071: Specified key was too long; max key length is 3072 bytes | 符合 |
| 索引长度 | 3 列 VARCHAR(191) 复合主键 | 2292 字节，在限制之内 | "created" | 符合 |
| 默认值 | TEXT 字面量默认值 | MySQL 要求 TEXT 默认值写成表达式 | MySQL 1101: BLOB, TEXT, GEOMETRY or JSON column 's' can't have a default value | 符合 |
| 默认值 | TEXT 表达式默认值 | DEFAULT ('...') 可用 | "created" | 符合 |
| 默认值 | VARCHAR 字面量默认值 | 收窄为 VARCHAR 后字面量默认值合法 | "created" | 符合 |
| 时间 | 空字符串写入 DATETIME(6) | 严格模式拒绝空串时间（SQLite 里合法） | MySQL 1292: Incorrect datetime value: '' for column 'created' at row 1 | 符合 |
| 索引 | CREATE INDEX IF NOT EXISTS | MySQL 不支持 IF NOT EXISTS 用于索引 | MySQL 1064: You have an error in your SQL syntax; check the manual that corresponds to your MySQL server version for the right syntax to use near 'IF NOT EXISTS idx_k ON t (k)' at line 1 | 符合 |
| 索引 | 带 WHERE 的部分索引 | MySQL 不支持部分索引 | MySQL 1064: You have an error in your SQL syntax; check the manual that corresponds to your MySQL server version for the right syntax to use near 'WHERE s <> 'x'' at line 1 | 符合 |
| 索引 | 函数索引 | 表达式索引需写成 ((expr)) | "created" | 符合 |
| 自增 ID | cursor.lastrowid | 驱动 lastrowid 与 LAST_INSERT_ID() 一致且是正整数 | "lastrowid=6, LAST_INSERT_ID()=6" | 符合 |
| 行锁 | FOR UPDATE SKIP LOCKED | MySQL 原生支持该子句（SQLite 兼容层会把它删掉） | "ok" | 符合 |
