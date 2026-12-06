# 06 SQLite → MySQL 迁移方案

> 目标：**移除 SQLite**，全部持久化改用 MySQL 8.0+。
> 本文只给方案与实施依据，不含代码改动。所有行号对应 `feature/sqlite-to-mysql` 分支的 `main` 基线 `2319ee5d`。
> 前置阅读：`00-framework.md`（连接层、事务层、迁移框架、跨库机制）。

---

## 1. 现状基线（实测数据）

| 指标 | 数值 | 取法 |
| --- | --- | --- |
| Python 源文件 / 总行数 | 1904 / 357,228 | `find` + `wc -l` |
| `CREATE TABLE` 语句 | 963 条，分布在 165 个文件 | 正则扫描 |
| `migrations.py` 文件 | 74 个 | `find` |
| `*repository*.py` 文件 | 326 个 | `find` |
| `DatabaseUnitOfWork(...)` / `AttachedDatabaseUnitOfWork(...)` 构造点 | **991 处** | `grep` |
| `attach_database(...)` 调用 | 97 处 | `grep` |
| 直接 `sqlite3.connect` | 20 处 | `grep` |
| `import sqlite3` 的文件 | 63 个 | `grep` |
| 测试文件 / 涉及 SQLite 的测试 | 1543 / 931 个（其中 240 个直接 `sqlite3.connect`） | `find` + `grep` |

### 1.1 必须改写的 SQLite 专有语法

| 语法 | 命中数 | 涉及文件 | MySQL 对应 |
| --- | ---: | ---: | --- |
| `?` 占位符 | 8,884 | 434 | `%s`（PyMySQL/mysqlclient） |
| `PRAGMA` | 551 | 269 | `information_schema` / `SET` |
| `BEGIN IMMEDIATE` | 367 | 145 | `START TRANSACTION` + 隔离级别 |
| `rowid` | 347 | 86 | 显式自增主键 |
| `strftime(...)` | 337 | 164 | `DATE_FORMAT` / `FROM_UNIXTIME` |
| `ON CONFLICT` | 308 | 137 | `ON DUPLICATE KEY UPDATE` |
| `sqlite_master` | 271 | 184 | `information_schema.tables` |
| `ATTACH DATABASE` | 157 | 65 | 跨 schema 全限定名（无需事务技巧） |
| `INSERT OR IGNORE` | 129 | 80 | `INSERT IGNORE` |
| `json_extract(...)` | 35 | 8 | `JSON_EXTRACT`（路径语法基本一致） |
| `COLLATE xiuxian_integer` | 32 | 15 | **无等价物**，见 §4.2 |
| `AUTOINCREMENT` | 33 | 18 | `AUTO_INCREMENT` |
| `SAVEPOINT` | 53 | 8 | `SAVEPOINT`（兼容） |
| `json_each(...)` | 7 | 4 | `JSON_TABLE`（需改写） |
| `julianday(...)` | 5 | 2 | `TIMESTAMPDIFF` |
| 自定义 UDF `xiuxian_int_text` | 27 | 13 | **无法注册**，见 §4.2 |
| 自定义 UDF `xiuxian_int_abs` | 9 | 4 | 同上 |
| `WITHOUT ROWID` | 1 | 1 | 忽略 |
| `INSERT OR REPLACE` | 1 | 1 | `REPLACE INTO` |

### 1.2 列类型分布（DDL 声明）

`TEXT` 560 / `INTEGER` 383 / `TIMESTAMP` 86 / `REAL` 19。

结论：**表结构本身极简**（无视图、仅 3 处触发器、无 `CHECK` 之外的高级特性），难点不在建模，而在 §4 的运行时语义。

---

## 2. 目标架构

### 2.1 库映射：SQLite 文件 → MySQL schema

`DatabaseCatalog.KEYS`（`infrastructure/database/catalog.py:18`）保持不变，**只把 `path` 换成 DSN**。

| SQLite 文件 | catalog key | MySQL schema 名（建议） |
| --- | --- | --- |
| `xiuxian.db` | `game_db` | `game_data` |
| `player.db` | `player_db` | `player_data` |
| `trade.db` | `trade_db` | `trade_data` |
| `xiuxian_impart.db` | `impart_db` | `impart_data` |
| `message.db` | `message_db` | `message_data` |

**schema 名必须沿用 ATTACH 别名**（`player_data` / `game_data` / `impart_data`）。原因：代码里已有 119 处 `player_data.xxx`、4 处 `game_data.xxx`、8 处 `impart_data.xxx` 的**全限定表名写法**（如 `features/rift/transaction_service.py:646` 直接 `CREATE TABLE IF NOT EXISTS player_data.boss(...)`）。这些 SQL 在 MySQL 里 `schema.table` 语法天然成立，**一行都不用改**，改造量直接砍掉一大块。

### 2.2 部署形态

`docker/docker-compose.yml` 增加 `mysql:8.0` 服务，`xiuxian2` 增加 `depends_on` + 环境变量：

```
XIUXIAN_DB_DSN=mysql://xiuxian_rw:***@mysql:3306/
XIUXIAN_DB_BACKEND=mysql
```

三个账号（替代 SQLite 的文件级只读语义，且更严格）：

| 账号 | 权限 | 用途 |
| --- | --- | --- |
| `xiuxian_rw` | 5 schema 的 SELECT/INSERT/UPDATE/DELETE | 运行时 |
| `xiuxian_ro` | 5 schema 的 SELECT | `ReadOnlyQuery`、Web 投影 |
| `xiuxian_migrate` | + CREATE/ALTER/INDEX/DROP | 迁移、`migrate` CLI |

### 2.3 驱动选型（已定）

**同步驱动 + 连接池，不引入 ORM。**

- 驱动：**`mysql-connector-python`**，使用 `conn.cursor(prepared=True)`——它的 paramstyle 是 **`qmark`（`?`）**。
- 池：`mysql.connector.pooling.MySQLConnectionPool`（驱动自带，无需 DBUtils）。
- 不引入 ORM 的理由：991 处手写 `DatabaseUnitOfWork` + 全部 SQL 是字符串。上 ORM 等于重写业务层，与本方案「最小改造面」冲突。

#### 为什么必须是 qmark 驱动

这是整个方案的**成本分水岭**，P0 已据此定案：

| 驱动 | paramstyle | 后果 |
| --- | --- | --- |
| PyMySQL / mysqlclient | `format`（`%s`） | SQL 文本里每个字面 `%`（`LIKE 'a%'`、`DATE_FORMAT(x,'%Y')`、`strftime('%s')`）都要手写成 `%%`，还要处理 `%s` 与字面 `%s` 的歧义 |
| **mysql-connector-python（prepared）** | **`qmark`（`?`）** | 项目已有的 **8,884 处 `?` 占位符一行不改**；`%` 字面量完全不受驱动影响 |

已落地的实现（`infrastructure/database/dialect.py`）：

- `SQLiteDialect.convert_sql` 与 `MySQLDialect.convert_sql` **都把兼容层的 `%s` 重写为 `?`**，两者占位符终态一致。
- `convert_sql` 在字符串字面量、`"` 引用、`--` 行注释、`/* */` 块注释内**不做任何替换**（`sql_segments` 分段保护）。
- `ensure_backend` 相关日志与 `get_database_backend()` 改为读当前方言名，SQLite 阶段输出不变。

---

## 3. 分层改造清单

### 3.1 `backend.py`（541 行）→ 保留接口，替换实现

| 现有 | 处理 |
| --- | --- |
| `SQLiteConnection` / `SQLiteCursor`（`backend.py:261-379`） | 保留类名改为 `Connection`/`Cursor`，内部换 PyMySQL。`row_factory=Row` 改为 `DictCursor` |
| `_convert_sql()`（`backend.py:144-176`） | **反转为正向适配**：现在做 `%s→?`，改为 `?→%s`。同时**删除** `btrim→trim`、`ILIKE→LIKE`、`NULLS LAST`、`FOR UPDATE SKIP LOCKED` 四条改写（MySQL 原生支持） |
| `_scope_effective_impart_update()`（`backend.py:179-215`） | **删除**。它靠 `rowid` 兜住历史重复 `user_id`。MySQL 侧改为迁移期去重 + 给 `xiuxian_impart.user_id` 建唯一索引 |
| `_adapt_param()` → `bind_sqlite_param` | **重写**，见 §4.1 |
| `connect()` 的 3 条 PRAGMA（`backend.py:388-390`） | 删除。WAL / busy_timeout / synchronous 都无对应需求 |
| `create_function("LEAST"/"GREATEST")`（`backend.py:391-392`） | 删除。MySQL 内置 |
| `table_exists` / `list_tables` / `table_info` / `get_primary_key_columns`（`backend.py:348-379`） | 改查 `information_schema.tables` / `information_schema.columns` / `information_schema.key_column_usage` |
| `ensure_columns()`（`backend.py:494-508`） | 保留，`ALTER TABLE ADD COLUMN` 语法兼容 |
| `connect_readonly()`（`backend.py:396-406`） | 改用 `xiuxian_ro` 账号 |
| `query_all` / `query_one` / `execute_write` / `execute_sql` | 保留，签名不变 |

### 3.2 `uow.py`（542 行）→ 净值减少约 260 行

| 现有 | 处理 |
| --- | --- |
| `_ConnectionScope`（`uow.py:15-85`） | **删除**。SQLite 复用连接是为了省掉「打开文件 + 读 WAL 头」；MySQL 用连接池，池本身就是复用 |
| `_IdleConnectionOwner` / `ReadOnlyConnectionOwner` / `WriteConnectionOwner` + 4 个全局 owner（`uow.py:91-178`） | **删除**，改为池上借还 |
| `_ensure_wal()`（`uow.py:377-399`） | **删除** |
| `_connection_key()` 的 `st_dev/st_ino`（`uow.py:252-260`）、`database_identity`（`uow.py:290-314`） | 语义是「事务期间文件被备份替换则拒写」。改为：事务起始记 `SELECT CONNECTION_ID(), @@server_uuid`，提交前复核；连接断开即失败 |
| `BEGIN IMMEDIATE`（`uow.py:327, 365`） | 见 §4.3 |
| `PRAGMA busy_timeout / foreign_keys / query_only`（`uow.py:358-363`） | 删除。外键由 DDL 定义，只读由账号权限保证 |
| `savepoint()`（`uow.py:521-532`） | 保留，语法兼容。这是 `AGENTS.md` 要求的多步写入回滚基础 |
| `attach_database()`（`uow.py:507-514`） | 改为空操作（no-op）：MySQL 跨 schema 引用不需要 ATTACH。保留方法名以兼容 97 处调用点 |
| `AttachedDatabaseUnitOfWork`（`attached_uow.py` 全文件） | 改为 `DatabaseUnitOfWork` 的别名子类，`attachments` 参数接受但忽略 |

### 3.3 `readonly.py` / `catalog.py`

- `ReadOnlyQuery._validate()`（`readonly.py:29-33`）保留。`PRAGMA` 从白名单移除，`SELECT/EXPLAIN` 保留。
- `DatabaseSpec.path: Path` → `DatabaseSpec.dsn: str` + 保留 `path` 属性抛 `NotImplementedError`，便于用类型检查器找出所有残留调用点。
- `readonly_connection()`（`catalog.py:74-79`）→ 返回 `xiuxian_ro` 连接。
- `shared_snapshot_key`（`infrastructure/cache/shared_read_cache.py`）用 `(DSN, schema, table, schema_version)` 取代 `(绝对路径, st_dev, st_ino, ...)`。`invalidate_database(path)` → `invalidate_schema(name)`。

### 3.4 `coordinator.py`（`CrossDatabaseCoordinator`）

**这是迁移中唯一「变简单」的部分，值得单独发力。**

现在是「SQLite 无跨文件事务 → 承认失败 → `needs_reconcile` 对账」（`coordinator.py:21-28` 的 docstring 明说）。

MySQL 单连接可跨 schema 原子提交 → 5 个 `DatabaseStep` 可以合并进**一个事务**，「部分成功」这个状态在正常路径上消失。

建议分两步走，不要一次性删掉对账：

1. **P4 阶段**：`execute()` 改为单事务执行全部 steps。`needs_reconcile` 只在**事务提交后**的外部副作用（发 QQ 消息）失败时产生。`ReconcileService` 保留，负责 outbox 投递重试。
2. **P5 阶段**：评估 `operation_ledger.status='needs_reconcile'` 的历史数据量，决定是否保留枚举值。**建议保留**——历史回执要能读，`AGENTS.md` 要求兼容历史回执。

---

## 4. 四个硬骨头

### 4.1 数值精度：这是最大收益点，也是最大改造点

**现状**：SQLite 只有 int64。项目为此建了一整套「超 int64 整数存文本」的机制：

- `core/numeric.py:144-172` 注册 17 个 UDF + 1 个 collation + 2 个 aggregate
- `OVERFLOW_NUM_FIELDS`（`core/numeric.py:8-56`）列出 50 个可能溢出的字段
- `bind_sqlite_param` 超 int64 时绑成**十进制字符串**或**ASCII BLOB**（`number_binding.py:30-38` 有详细说明）
- `stone_num_exact` 这类「TEXT 影子列」专门绕开 NUMERIC 亲和性

**MySQL 侧**：`DECIMAL(65,0)` 原生支持 65 位十进制整数，且**精确**。

建议：

1. `OVERFLOW_NUM_FIELDS` 命中的列，DDL 全部改为 `DECIMAL(65,0)`（金额/修为/战力/积分统一）。
2. `bind_sqlite_param` 简化为：`int` → `int`；超出 65 位 → 抛 `ValueError`（**明确拒绝比静默丢精度好**）。删掉十进制串和 BLOB 两条路径。
3. 读路径 `as_int_like` / `format_plain_number` **保留**，用于兼容历史科学计数法文本。
4. `stone_num_exact` 等影子列在数据迁移时用 `DECIMAL` 主列回填后**删除**。
5. `TIMESTAMP` 86 列 → `DATETIME(6)`（避免 MySQL `TIMESTAMP` 的 2038 上限和自动时区转换）。
6. `REAL` 19 列 → `DOUBLE`。

**风险**：Python `int` 超过 65 位会变成业务错误而不是静默字符串。需要先跑一遍现有生产数据，统计各列最大位数，确认 `DECIMAL(65,0)` 富余量。

### 4.2 自定义 collation / UDF：唯一「无法直接移植」的项

`COLLATE xiuxian_integer` 用于「按数值大小排序 TEXT 列」，共 32 处 / 15 文件（`features/economy_ledger/repository.py:263`、`features/tower/state_repository.py:259`、`features/activity/service.py:1652`、`features/training/leaderboard_repository.py:88` 等）。

MySQL **不支持自定义 collation**，也**不能注册 Python UDF**（只能写 C 插件或 `CREATE FUNCTION ... SONAME`）。所以：

| 方案 | 代价 | 结论 |
| --- | --- | --- |
| 写 MySQL C 插件实现 `xiuxian_integer` collation | 需要 C 工具链 + 部署侧装插件 + 每个 MySQL 实例都要装 | 否决 |
| 排序时 `CAST(col AS DECIMAL(65,0))` | 无法走索引，大表排行会全表排序 | 仅作兜底 |
| **把数值列改成 `DECIMAL(65,0)`，直接 `ORDER BY col DESC`** | 需配合 §4.1，一次解决精度和排序 | **推荐** |
| 物化排序键列（`*_sort_key BIGINT` 或 `DECIMAL`）+ 索引 | 写入路径要维护，但排行查询最优 | §4.1 后的补充优化 |

**执行顺序**：先做 §4.1 把列改成 `DECIMAL`，`COLLATE xiuxian_integer` 变成恒等操作，32 处排序 SQL 直接删掉 collate 子句即可。`xiuxian_int_text()`（27 处）、`xiuxian_int_abs()`（9 处）同理——列已是数值型，函数调用可删。

`xiuxian_int_sum` aggregate（`core/numeric.py:165-169`）用于超大整数求和防溢出。改成 `SUM(DECIMAL)` 后**精度更好**，直接删。

### 4.3 并发模型：`BEGIN IMMEDIATE` 的语义丢失

SQLite 是**单写者**：`BEGIN IMMEDIATE` 立刻拿全局写锁，整个事务期间其他写者全部阻塞。项目靠这个把并发写串行化，367 处 `immediate=True` 就是这个假设。

MySQL InnoDB 是**行级锁**：并发写不再串行，可能死锁，也可能读到与 SQLite 时代不同的中间状态。

三个选项：

| 选项 | 说明 | 建议 |
| --- | --- | --- |
| A. 保留串行语义 | `immediate=True` 时先 `SELECT GET_LOCK('xiuxian:game_data', 30)`，退出 `RELEASE_LOCK`。行为与 SQLite 一致，零业务风险 | **P1-P4 迁移期用这个**，作为安全网 |
| B. 隔离级别 `SERIALIZABLE` | 靠 InnoDB 的 next-key lock 模拟，死锁率高，需要重试 | 不建议 |
| C. `READ COMMITTED` + 去掉全局锁 | 并发度最高，但暴露所有隐含竞态 | P5 之后单独立项做 |

**P4 收尾必做**：`tests/test_*.py` 里选 8-10 个多写者场景（`mixed_multiwriter_fixture.py`、`mixed_live_read_fixture.py`、`test_buff_transaction_service*` 等）在 MySQL 下跑并发压测，对比 SQLite 基线的事务成功率与响应分布。**没有这份证据就不要切 C 方案。**

### 4.4 `rowid` 隐式依赖

347 处 `rowid`（86 文件）。典型用法：

- `ORDER BY rowid` 取「最早插入的那条」（`features/boss/integral_repository.py:94`）
- `WHERE rowid=(SELECT rowid ... LIMIT 1)` 定位唯一行（`backend.py:204`）

MySQL 没有 `rowid`。**必须**：

1. 逐表确认是否有 `PRIMARY KEY`。`backend.py:371-379` 的 `get_primary_key_columns` 说明部分表靠 `PRAGMA` 推断主键 → 这些表在 MySQL 里会没有主键，InnoDB 会建 6 字节隐藏聚簇索引，`ORDER BY rowid` 语义消失。
2. 给所有缺主键的表补 `id BIGINT AUTO_INCREMENT PRIMARY KEY`，DDL 迁移脚本自动生成。
3. 把 347 处 `rowid` 逐条替换为具体主键列名 + `ORDER BY id`。

这一步无法自动化，必须逐条看。是 P4 阶段工作量最大的单项。

---

## 5. 数据迁移

### 5.1 工具链

```
scripts/sqlite_to_mysql/
├── extract_ddl.py      # 从 165 个文件 + 963 条 CREATE TABLE 抽取权威 DDL
├── convert_ddl.py      # SQLite DDL → MySQL DDL（列类型映射 + 主键补齐 + 索引前缀长度）
├── review_report.md    # 人工复核清单（自动生成，逐表列差异）
├── copy_data.py        # 逐表导出 CSV → LOAD DATA LOCAL INFILE 导入
└── verify.py           # 行数 + 每列 CHECKSUM + 抽样值比对
```

### 5.2 DDL 转换规则

| SQLite | MySQL | 注意 |
| --- | --- | --- |
| `TEXT`（普通） | `VARCHAR(n)` 或 `TEXT` | 参与主键/索引的**必须**转 `VARCHAR(255)`，否则 3072 字节索引前缀超限 |
| `TEXT`（`OVERFLOW_NUM_FIELDS`） | `DECIMAL(65,0)` | §4.1 |
| `INTEGER` | `BIGINT` | 一律 BIGINT，避免后续改表 |
| `INTEGER PRIMARY KEY AUTOINCREMENT` | `BIGINT AUTO_INCREMENT PRIMARY KEY` | |
| `REAL` | `DOUBLE` | |
| `TIMESTAMP` | `DATETIME(6)` | 避开 2038 + 时区转换 |
| `TEXT NOT NULL DEFAULT '{}'` | 8.0.13+ 支持表达式默认值 `DEFAULT ('{}')`；旧版去掉 DEFAULT 交应用层 | `operation_audit.before_json` 等 5 处 |
| 复合 `PRIMARY KEY(a TEXT, b TEXT)` | 两列都限长，如 `VARCHAR(128)` | 总长度 ≤ 3072 字节 |
| `CHECK(...)` 22 处 | MySQL 8.0.16+ 原生支持 | 逐条验证表达式兼容性 |
| 触发器 3 处（`game_migrations.py:2`、`impart/migrations.py:1`） | 保留，改 `AFTER INSERT ... FOR EACH ROW` 语法 | 逐条改写 |
| `CREATE INDEX ... WHERE`（部分索引） | **无等价物** | 改为完整索引，或删掉（`plugin.py:339-342` 有一处） |

### 5.3 数据导入顺序

```
message_data → impart_data → trade_data → player_data → game_data
```

按依赖倒序：game_data 被最多库外键引用，最后导入。每个 schema 独立事务，失败即 `DROP SCHEMA` 重来。

### 5.4 验证（`verify.py`）

逐表三项，**全部通过才算迁移成功**：

1. `SELECT COUNT(*)` 双方相等
2. 每列 `SUM(CRC32(CONCAT_WS('\x1f', 各列)))` 相等（数值列先 `CAST(... AS CHAR)` 消掉类型差异）
3. 每表随机 200 行，主键 + 全部字段逐值比对；`DECIMAL` 列比字符串形式，`DATETIME` 列比 `strftime` 规范化后的值

`AGENTS.md` 明确：**迁移只在隔离副本验证，不对真实库做写入测试**。所以 `verify.py` 必须支持 `--sqlite-copy /path/to/copy.db`。

---

## 6. 分阶段路线

按「库依赖度从低到高」排序，每阶段都是**可独立上线、可回滚**的完整批次。

### P0 · 抽象层（不切库，纯重构）

**目标**：把所有 SQLite 假设集中到一个可替换的方言层，SQLite 行为**零变化**。

- 新增 `infrastructure/database/dialects/{sqlite,mysql}.py`，把 §3.1、§3.2 的所有差异收进来
- `backend.py` / `uow.py` 改为调方言接口
- `DatabaseSpec.path` → `DatabaseSpec.dsn`，保留 `path` 抛错
- 测试基线：**1543 个测试全绿**，`tests/fixtures/published_migration_checksums_v1_3_5.json` 不变

**验收**：SQLite 下所有测试与性能指标与 `2319ee5d` 完全一致。这是后续所有阶段的地基，不能有行为漂移。

### P1 · `message_db` 试点（2 张表）

最小风险库：`message_archive.py` 独立、`_start_message_db_writer` 后台队列、无跨库事务、无 `rowid` 依赖。

**验收**：`test_message_*` 全绿；消息写入吞吐 ≥ SQLite 基线；`PRAGMA integrity_check` / `VACUUM` 路径换成 `OPTIMIZE TABLE` 并可运行。

### P2 · `impart_db`（8 表）+ `trade_db`（11 表）

- `impart_db` 要先处理历史重复 `user_id`（§3.1 的 `_scope_effective_impart_update` 兜的就是这个）
- `trade_db` 有 `features/trade/trade_repository.py` 的 `guishi_trade.` ATTACH 前缀写法，验证全限定名路径

**验收**：`test_impart_*`、`test_trade_*`、`test_auction_*` 全绿；跨库（trade ↔ game）灵石交互在单事务内原子。

### P3 · `player_db`（86 表）

- `PlayerDataManager` 按 `user_id` **动态建表**（`player_data_manager.py:176`），MySQL 下要加表名白名单 + 长度校验，防止 DDL 注入
- 119 处 `player_data.` 全限定名开始真正跨 schema
- `shared_snapshot_key` 的依赖失效机制切换（§3.3）

**验收**：`test_player_*`、`test_*_projection_*`、`mixed_player_projection_fixture` 全绿；动态建表回滚正常。

### P4 · `game_db`（403 表，主战场）

按此顺序，每步一个批次：

1. DDL 转换 + 主键补齐（`scripts/sqlite_to_mysql/`）→ 人工复核 963 条
2. `INSERT OR IGNORE` 129 处 → `INSERT IGNORE`
3. `ON CONFLICT ... DO UPDATE` 308 处 → `ON DUPLICATE KEY UPDATE`（**语义有差异**：`ON CONFLICT` 可指定冲突列，`ON DUPLICATE` 只认唯一索引。逐个确认）
4. `rowid` 347 处 → 显式主键（§4.4）
5. `strftime` 337 处 → `DATE_FORMAT`
6. `COLLATE xiuxian_integer` + UDF 36 处 → 删除（依赖 §4.1 的列类型）
7. `json_each` 7 处 → `JSON_TABLE`
8. `CrossDatabaseCoordinator` 合单事务（§3.4）
9. 并发压测（§4.3）

**验收**：`931` 个涉及 DB 的测试在 MySQL 下全绿；`AGENTS.md` 要求的业务失败契约回归（`reason` / `subject` 透传、`operation_ledger` 回执）逐条验证；性能改动有同 fixture 的 before/after 证据。

### P5 · 移除 SQLite

- 删 `dialects/sqlite.py`、`sqlite_import.py`、`backup.py` 的 `sqlite3.backup()`（改 `mysqldump --single-transaction`）
- 删 `goals`/文档里的 SQLite 描述
- `requirements.txt` 去掉无变更，加 `PyMySQL`；`requirements.lock` 重新冻结
- 测试 fixture 从 `sqlite3.connect` 改 MySQL（240 个文件）

**验收**：`grep -r "sqlite" nonebot_plugin_xiuxian_2` 为 0（迁移期文档除外）；全套测试在 MySQL 下绿。

---

## 7. 已定决策（2026-12-04）

| # | 决策 | 落实方式 |
| --- | --- | --- |
| 1 | **MySQL 8.0.36+ LTS** | 硬性要求 ≥ 8.0.16（`CHECK`）与 ≥ 8.0.13（`TEXT` 表达式默认值）；8.0.36 为最低部署版本 |
| 2 | **`DECIMAL(65,0)` 富余量待实测** | 迁移脚本增加逐列位数统计；导入阶段任一值超 65 位即中止并报告列名，不静默截断。`MySQLDialect.adapt_param` 已按此实现：超 `10^65-1` 抛 `ValueError` |
| 3 | **SQLite 测试基线保留到 P5** | P1-P4 期间双跑；删除 SQLite 方言类只发生在 P5 |
| 4 | **并发策略：迁移期 A（`GET_LOCK` 串行语义）** | `immediate=True` 语义保留至 P4 压测有据后再议 |
| 5 | **历史 `needs_reconcile` 枚举保留** | 兼容历史回执，`ReconcileService` 改为 outbox 重试 |
| 6 | **驱动：`mysql-connector-python` prepared cursor（qmark）** | 见 §2.3；保护 8,884 处 `?` 与字面 `%` |

### 7.1 已确认的环境约束

- 本机 macOS 无法安装 `flock`，安装/测试改用单进程分批执行；生产（Linux）仍按 `AGENTS.md` 加锁。
- 全量 `pytest tests` 在本机有测试隔离问题（单独跑全部通过、批量跑出现循环导入与资源耗尽），**回归按 `AGENTS.md` 的分批策略执行**，不以全量结果为准。
- 磁盘紧张：跑全量会写满临时目录，需分批并 `--override-ini="tmp_path_retention_policy=none"`。

---

## 7.2 P0 实施进度

| 项 | 状态 | 证据 |
| --- | --- | --- |
| 新增 `infrastructure/database/dialect.py` | 完成 | 方言契约 + 双引擎实现，可独立按文件加载 |
| `backend.py` 接入方言 | 完成 | `quote_ident` / `qualify_ident` / `date_expression` / `_convert_sql` 全部委托 |
| `uow.py` 接入方言 | 完成 | `BEGIN IMMEDIATE` / `BEGIN` → `Dialect.begin_statement()` |
| 行为零漂移证明 | 完成 | `tests/test_db_dialect.py::NoBehaviorDriftTests` 逐字比对旧实现 |
| 测试 | 完成 | `tests/test_db_dialect.py` 47 项通过；db/uow 层 44 项通过 |
| `catalog.path` → `dsn` | **推迟到 P1** | 481 处 `path()` 调用点，P0 改动会失控；P1 试点时再引入并行 `dsn` 属性 |

`_sidecar` 说明：`backend.py` 仍保留 `_scope_effective_impart_update`（依赖 `rowid`），P4 由 `player_data.xiuxian_impart.user_id` 唯一索引取代。


---

## 8. 工作量粗估

单人，按代码量线性外推，**仅供参考**：

| 阶段 | 估算 | 主要不确定性 |
| --- | --- | --- |
| P0 抽象层 | 2-3 天 | 991 处构造点需要机械替换 |
| P1 message_db | 3 天 | 低 |
| P2 impart + trade | 5 天 | `impart` 历史重复 `user_id` 清洗 |
| P3 player_db | 1 周 | 动态建表安全化 |
| P4 game_db | 3-4 周 | `rowid` 347 处人工替换、308 处 `ON CONFLICT` 语义核对 |
| P5 清理 | 1 周 | 240 个测试文件改 fixture |
| **合计** | **8-10 周** | |

最大风险不是技术，是 P4 的**逐条人工核对**（`rowid` + `ON CONFLICT` 合计 655 处）。建议 P4 前先写一个 `scripts/sqlite_to_mysql/audit_sql.py`，把全部待改点连上下文导出成 CSV，按文件分批 review，避免边改边漏。

---

## 9. 不做的事

明确排除，避免范围膨胀：

- 不引入 ORM（SQLAlchemy ORM / Django ORM）
- 不改业务层 SQL 的**结构**（只改方言）
- 不重写 `features/*/repository.py`（326 个文件）
- 不做分库分表、读写分离（MySQL 单实例足够）
- 不迁移 `xiuxian_schema_migrations` 的历史核心迁移（`game_migrations.py` 的 7 条）——它们在 MySQL 上重跑一次即可，因为都是 `IF NOT EXISTS`

---

## 附录 A · 关键文件索引

| 文件 | 行数 | 角色 |
| --- | ---: | --- |
| `infrastructure/database/backend.py` | 541 | 连接/游标/SQL 改写（§3.1） |
| `infrastructure/database/uow.py` | 542 | 事务/连接作用域/savepoint（§3.2） |
| `infrastructure/database/catalog.py` | 93 | 5 库声明（§2.1） |
| `infrastructure/database/attached_uow.py` | 32 | ATTACH 事务（§3.2） |
| `infrastructure/database/coordinator.py` | 104 | 跨库协调（§3.4） |
| `infrastructure/database/readonly.py` | 50 | 只读门禁（§3.3） |
| `infrastructure/database/backup.py` | — | `sqlite3.backup()`，改 `mysqldump` |
| `infrastructure/database/maintenance.py` | — | `VACUUM` → `OPTIMIZE TABLE` |
| `infrastructure/database/message_archive.py` | — | `PRAGMA integrity_check` / `wal_checkpoint` |
| `core/numeric.py` | 527 | 17 UDF + 1 collation + 2 aggregate（§4.2） |
| `infrastructure/database/number_binding.py` | — | 超 int64 绑定策略（§4.1） |
| `plugin.py` | — | `build_migrations()` / `migrations_for_database()` |
| `paths.py` | 111 | 数据目录解析（改 DSN） |
| `infrastructure/database/player_data_manager.py` | — | 动态建表（§P3） |
