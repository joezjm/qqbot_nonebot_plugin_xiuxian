# 09 SQLite → MySQL 项目代码整改技术方案

> 状态：已确认，实施中。第 0–2 步已完成并提交；第 3 步（业务 SQL 改写）未开始。
> 日期：2026-12-06。
> 依据：对源码的只读统计（数字为本机快照）、`06-mysql-migration-plan.md`、`07-schema-consolidation.md`、`mysql-db/` 现有产物。
> 约束：不合并表、不改业务规则；先把数据库换掉，结构精简单独立项。

## 1. 目标与范围

**目标**：项目持久化由 SQLite 切换为 MySQL 8.0.36+，业务行为不变（幂等、回滚、拒绝原因、回放、恢复语义全部保留）。

**范围内**
1. 数据库访问层（连接、事务、元数据查询、SQL 方言）。
2. 业务 SQL 中的 SQLite 专有写法。
3. 启动与迁移流程（建表移出请求路径）。
4. 数据迁移工具（隔离副本验证）。
5. 测试与灰度、回滚方案。

**范围外（另立项）**
- 表结构精简（`07` 中的 `operation_ledger` 收敛、批处理/领取明细归并）。
- 多个 schema 合并为一个。**决定：保留 5 个库**，库名用 `game_data`、`player_data`、`trade_data`、`impart_data`、`message_data`，与现有 ATTACH 别名一致。
- 业务功能新增、玩法调整。

## 2. 现状规模（决定工作量的数字）

| 项 | 数量 | 说明 |
|---|---:|---|
| `DatabaseUnitOfWork(...)` 构造点 | 991 | 事务入口，接口可保持不变 |
| `attach_database` / `ATTACH DATABASE` | 97 / 157 处 | 跨库访问 |
| `?` 占位符 | 8,884（434 文件） | 驱动选型后**无需修改** |
| `CREATE TABLE IF NOT EXISTS` | 986 | 必须移出请求路径 |
| `PRAGMA` | 550 | 主要 `table_info` |
| `sqlite_master` | 272 | 表存在性检查 |
| `rowid` | 347 | 需显式主键 |
| `ON CONFLICT` | 308 | 语义不等价，逐条核对 |
| `BEGIN IMMEDIATE` | 367 | 并发语义变化 |
| `INSERT OR IGNORE/REPLACE` | 130 | 受影响行数语义不同 |
| 自定义函数（`xiuxian_int_add` 等）与排序规则 | 约 515 | MySQL 无法注册 Python 函数 |
| 直接 `sqlite3` 使用 | 58 处 | 备份、导入、只读连接等 |
| 含上述语法的文件 | 约 471 | — |
| 涉及数据库的测试文件 | 931（240 个直接 `sqlite3.connect`） | 需双跑 |
| `cursor.lastrowid` / `last_insert_rowid()` | 约 6 | 改 `LAST_INSERT_ID()` |

## 3. 关键技术决策（请逐条确认）

| # | 决策点 | 建议 | 理由 | 备选与代价 |
|---|---|---|---|---|
| D1 | 驱动 | `mysql-connector-python`，`cursor(prepared=True)`，参数风格 `?` | 8,884 处 `?` 不改；字面 `%` 不用转义 | PyMySQL：需把 `?` 改 `%s` 并转义 `LIKE '%x%'`、`DATE_FORMAT('%Y')` 等 |
| D2 | 连接管理 | 驱动自带连接池；每个 UoW 借还一条连接，一个事务 | 现有“单请求内复用连接”的优化在 MySQL 上由池承担 | 自己写池：工作量多、无必要 |
| D3 | 库划分 | 5 个 schema，沿用 ATTACH 别名 | 119 处 `player_data.xxx` 写法直接可用；确有同名不同表 | 合并：需改名约 12 组表并重写迁移路由 |
| D4 | `guishi_trade`、`activity` | 不建库：前者是交易库别名，旧活动文件只作导入源 | 源码中它们是 ATTACH 别名和外部文件 | — |
| D5 | 事务与回滚 | `DatabaseUnitOfWork` 接口和语义不变（进入即开事务、异常回滚、`savepoint`） | 991 处调用点不动 | — |
| D6 | `immediate=True` 的并发语义 | 迁移期用 MySQL 命名锁（`GET_LOCK`，按库一把）保持“全局串行写”；锁由事务层随连接获取和释放，提交时显式释放 | 367 处代码假设单写者；实测命名锁在事务提交后不释放，同会话可重入 | 直接行锁：风险高，放到切换稳定后单独评估 |
| D7 | 跨库 | 同实例跨 schema 写入放进一个事务；`CrossDatabaseCoordinator` 保留接口，内部改为单事务 | 消除“部分提交后对账”的主要来源 | 保持逐步提交：稳妥但遗留复杂度 |
| D8 | 元数据查询 | 封装 `table_exists / columns / indexes`，内部查 `information_schema` | 替代 822 处 `PRAGMA`/`sqlite_master` | — |
| D9 | `INSERT OR IGNORE` | `INSERT IGNORE` + **受影响行数判定**（1 插入、0 已存在），不依赖异常 | 实测重复键不抛异常，只在紧随的 `SHOW WARNINGS` 里有警告 | — |
| D10 | `ON CONFLICT ... DO UPDATE` | 逐条改 `ON DUPLICATE KEY UPDATE` | 前者可指定冲突列，后者只认唯一索引；更新时受影响行数是 2 而不是 1 | 加 `ROWS()` 等驱动特性，仍需逐条核对 |
| D11 | `rowid` | 改为显式主键列；无主键表先补行身份 | MySQL 无 `rowid` | — |
| D12 | 自定义数值函数 | 列类型按 `OVERFLOW_NUM_FIELDS` 改 `DECIMAL(65,0)` 后改普通算术；**绑定参数前在客户端校验范围**，超出按业务拒绝并保留原因 | 483 处调用集中在资产增减 SQL；实测超范围值会让驱动抛 `SystemError` | 自定义 UDF 插件：需 C 扩展，不可取 |
| D13 | 排序规则 `COLLATE xiuxian_integer` | 列改数值类型后删除该子句 | 32 处，全是按数值排文本列 | 函数索引 `CAST(...)`：不能走索引 |
| D14 | 建表位置 | 所有 DDL 只在启动的迁移阶段执行，请求路径不再建表 | MySQL 的 `CREATE/ALTER` 会隐式提交，无法随事务回滚，违反“多步写入整事务回滚”约定 | — |
| D15 | 表名大小写 | 建表脚本里**表名统一小写**，Linux 部署时初始化参数固定 `lower_case_table_names=1` | SQLite 不区分大小写；macOS 上 MySQL 固定为 2，Linux 默认 0（区分）。已发现 `BuffInfo`/`buffinfo` 两种写法 | — |
| D16 | 幂等键比较 | 操作 ID 用 `utf8mb4_bin` 或验证后的精确比较 | 默认排序规则不区分大小写，两个仅大小写不同的 ID 会被视为同一操作 | — |
| D17 | 入口身份 | 已实施的入口修正保留（操作者取自会话、幂等键格式校验、无消息 ID 时生成新键） | 已有 31 项测试通过 | — |
| D18 | 时间 | 统一 `DATETIME(6)` 存 UTC，业务日期按原有时区计算 | 迁移时显式转换历史字符串时间 | — |
| D19 | 表结构 | 以 `mysql-db/` 的生成结果为**草稿**，先修已知缺陷再作为基线 | 见第 5 节 | — |

## 4. 目标架构

```
业务层（features/*、compatibility/*、adapters/*）   ← 不改结构，只改 SQLite 专有 SQL
        │ 991 处 DatabaseUnitOfWork(...)，接口不变
        ▼
事务层 uow.py                       ← 改实现：连接池、START TRANSACTION、命名锁、跨 schema
        │
        ▼
方言层 dialect.py / backend.py      ← 已有雏形：标识符、占位符、事务语句、元数据查询
        │
        ▼
驱动 mysql-connector-python（prepared cursor, ?）
        │
        ▼
MySQL：game_data | player_data | trade_data | impart_data | message_data
```

不变的对外接口：`DatabaseUnitOfWork`（`execute / executemany / query_one / query_all / savepoint / commit / attach_database`）、`DatabaseCatalog.KEYS`、`OperationLedger`、`OutboxStore`、`MigrationRunner`。

## 5. 表结构基线：先修 `mysql-db/` 的已知缺陷

现有生成 SQL **不能直接导入**，实施第一步是修它们（改生成脚本后重出）：

| 缺陷 | 处理 |
|---|---|
| 每个文件 486 条 `DROP TABLE IF EXISTS` | 正式脚本去掉清表语句 |
| 137 个 `TEXT` 带字面量默认值 | MySQL 不接受；状态/类型改 `VARCHAR(n)`，时间改 `DATETIME`，JSON 列单独处理 |
| `result_status` 等普通字符串被推断为 JSON | 去掉“按字段名猜类型” |
| 复合键全部 `VARCHAR(191)` 导致超长 | 按实际数据核对长度；用内部 ID 缩短 |
| `CREATE INDEX IF NOT EXISTS`（MySQL 不支持）、重复索引名 | 改为迁移里先查后建，去重 |
| 部分唯一索引的 `WHERE` 被丢弃 | 改为普通索引，唯一性由应用层校验或生成列实现 |
| `guishi_trade_data`、`activity_data` 两个伪库 | 删除，相关表归 `trade_data` |
| 同名表的归属靠推断 | 按实际连接和迁移路由核对，`training`、`arena`、`teams`、`statistics` 等应在 `player_data` |
| 自增主键遗漏 | 已修 `user_xiuxian`、`buffinfo`、`sects`、`xiuxian_impart` |
| `schema_migrations` 缺 `checksum` 列 | 按迁移框架的权威定义补齐 |
| 未在 MySQL 实例上验证 | 在隔离实例整库导入并比对元数据后才算基线 |

## 6. 实施步骤（每步有独立验收，前一步通过才做下一步）

### 第 0 步：技术验证（已完成）

目的：用最小代码证明 D1、D6、D7 在真实 MySQL 上成立，避免后期返工。

- 脚本：`scripts/sqlite_to_mysql/step0_verify.py`；记录：`mysql-db/step0-record.md`。
- 实例：本机隔离实例 MySQL 9.2.0（临时数据目录，已停止）。
- 结果：29 项验证全部符合实测预期。**与原假设不同的结论如下，已更新第 3 节决策。**

| 实测结论 | 对方案的影响 |
|---|---|
| 超出 `DECIMAL(65,0)` 的数值经 prepared cursor 发出时，驱动抛 `SystemError`，行未写入，连接状态不可信 | 数值范围必须在客户端绑定前校验并给出业务拒绝原因（D12） |
| `INSERT IGNORE` 重复键：0 行、不抛异常；警告要在紧跟着的 `SHOW WARNINGS` 里读，提交后清除 | 判定“是否插入”只能用受影响行数，不能靠异常（D9） |
| `ON DUPLICATE KEY UPDATE` 受影响行数：插入 1、更新 2、值未变 0 | 沿用 `rowcount==1` 判定成功的代码会误判，逐条核对（D10） |
| 命名锁：同会话可重入；事务提交**不**释放；释放次数需与获取次数一致；连接断开自动释放 | 命名锁必须绑定到连接生命周期，由事务层统一获取和释放（D6） |
| 同一实例跨 schema 写入在一个事务内，可一起回滚 | D7 成立 |
| 事务内 `CREATE TABLE` 会隐式提交之前的写入；建表还会使已有保存点失效，之后回滚无效 | 请求路径内的任何建表都会破坏“多步写入整事务回滚”，第 2 步必须彻底移除（D14） |
| `lower_case_table_names` 在 macOS 固定为 2（不区分大小写），但 Linux 默认为 0（区分大小写） | 仅靠服务器参数不够，表名必须在建表脚本里统一小写（D15） |
| 5 列 `VARCHAR(191)` 复合主键建不起来（上限 3072 字节），3 列可以 | 复合键必须缩短（第 5 节） |
| `TEXT` 不能带字面量默认值、`DEFAULT ('...')` 可以 | 现有 SQL 的 137 处必须改（第 5 节） |
| 空字符串写入 `DATETIME` 在严格模式下被拒绝 | 时间列迁移需显式转换空值（D18） |
| `CREATE INDEX IF NOT EXISTS`、带 `WHERE` 的部分索引都不支持 | 索引改为迁移里先查后建（第 5 节） |

**目标版本复验**：同样 29 项已在 **MySQL 8.0.46**（官方 macOS ARM 预编译包，独立数据目录）上重跑，全部符合，记录见 `mysql-db/step0-record-mysql80.md`。9.2.0 上的原始记录保留在 `mysql-db/step0-record.md`。

安装方式说明：本机用包管理器装不到 8.0/8.4 的预编译包（只有源码编译），所以改用官方通用二进制包，解压到临时目录运行，不写系统目录、不注册服务。

### 第 1 步：方言层与事务层（不切库，SQLite 行为不变）

- `dialect.py`：补元数据查询、`INSERT IGNORE` / `ON DUPLICATE KEY UPDATE` 的生成辅助、`LAST_INSERT_ID()`。
- `uow.py`：新增 MySQL 实现（连接池、事务、命名锁、跨 schema），由环境变量选择后端；SQLite 实现保留。
- `backend.py`、`catalog.py`、`readonly.py`：路径与连接串并存，按后端取用。
- **验收**：SQLite 下全量相关测试不变（复用未变化的绿基线）；MySQL 实现只跑连接层测试。

**进度（2026-12-06）已完成**

新增 `infrastructure/database/mysql_settings.py`（连接配置与库名映射）和 `mysql_uow.py`（MySQL 事务实现）；`DatabaseUnitOfWork` 在后端为 MySQL 时自动产出该实现，接口与 SQLite 版一致，SQLite 路径未改动。`tests/test_mysql_uow.py` 23 项在 MySQL 8.0.46 上通过（未配置实例时自动跳过）。

| 行为 | 实现方式 |
|---|---|
| 后端选择 | 环境变量 `XIUXIAN_DB_BACKEND=mysql`；拼错直接报错，不静默回落 |
| 连接 | 进程内一个连接池；端点由 `XIUXIAN_MYSQL_SOCKET` 或 `XIUXIAN_MYSQL_HOST` 加 `XIUXIAN_MYSQL_USER` / `XIUXIAN_MYSQL_PASSWORD` 给出 |
| 库名映射 | 五个库文件名映射到同名 schema；其他路径（主要是测试临时库）映射到各自的 `t_<名>` schema |
| 事务语义 | 进入开事务、无异常提交、有异常回滚、`commit()` 提前提交、`savepoint()` 嵌套回滚，均与 SQLite 版一致 |
| `immediate=True` | 按库加命名锁，按固定顺序获取避免互相等待，退出时释放；实测锁在提前提交后仍保持到退出 |
| 跨库 | `attach_database` 与 `ATTACH DATABASE ? AS ...` 两种写法都支持，跨库写入同一事务回滚或提交 |
| 别名与库名不同 | `guishi_trade.x` 这类写法自动改写为真实库名，且只改代码段、不动字符串字面量 |
| 超大整数 | 超过 int64 的整数改以十进制字符串绑定；超过 65 位在客户端拒绝 |
| 只读 | 只读事务的写操作被服务器拒绝；只读访问不存在的库报“数据库不存在” |
| `PRAGMA` | 明确抛“不支持”，不悄悄失效；550 处在第 2 步改为封装函数 |

实测中确认的新事实（补充到第 0 步结论）：

- **超过 int64 的整数不能直接经 prepared cursor 绑定**：驱动报 `int too big to convert` 并抛 `SystemError`，所以改以十进制字符串发送，已验证 65 位整数精确往返。第 0 步的 65 位用例当时用的是普通游标，没有暴露这一点。

尚未做：只读连接（`ReadOnlyQuery`）和 `backend.py` 的直连查询仍未接 MySQL，属于第 2 步；业务 SQL 里的 SQLite 专有写法在 MySQL 上会报错，属于第 3 步。


### 第 2 步：元数据与建表（第 5 节 + D14）

- 822 处 `PRAGMA` / `sqlite_master` 改为调用封装函数；保留各处“形状不符合预期则拒绝”的判定逻辑。
- 986 处请求路径建表：删除，统一由迁移建表；迁移按库执行。
- **验收**：无请求路径 DDL（用静态检查规则守住）；隔离库上从零启动，所有表、索引、主键、注释与基线一致。

**进度（2026-12-06）**

已完成——建表基线修复并在 MySQL 8.0.46 上整库导入验证通过（`scripts/sqlite_to_mysql/import_verify.py`，记录 `mysql-db/import-record.md`）：

| 修复 | 说明 |
|---|---|
| 去掉清表语句 | 正式脚本不再含 `DROP TABLE`，全部 `CREATE TABLE IF NOT EXISTS`，重复导入通过 |
| 去掉内置账号 | `00-create-schemas.sql` 只建 5 个库，不再生成带弱口令的账号和授权 |
| 表归属 | 改为“任一定义命中库白名单即归该库”；`guishi_trade` 归交易库，旧活动库不再创建 |
| 表名统一小写 | `BuffInfo` → `buffinfo`，实例参数按 Linux 目标值 `lower_case_table_names=1` 验证无重复 |
| 默认值 | TEXT 列的 137 个字面量默认值：文本类收窄为 `VARCHAR`，JSON 类改表达式默认值，数值类改 `DECIMAL(65,0)` |
| 不再按名字猜 JSON | `result_status` 等状态列恢复为普通字符串列 |
| 索引列长度 | 主键、唯一键、列级 UNIQUE、普通索引涉及的文本列都按复合键字节预算收窄 |
| CHECK | 表达式内列名加引号（`rank` 等保留字）；含 `||` 的约束不生成，列入复核 |
| 自增主键 | `user_xiuxian`、`buffinfo`、`sects` 补自增；`xiuxian_impart` 主键改为 `user_id` |
| `schema_migrations` | 补 `checksum` 列 |

导入结果：`game_data` 445、`player_data` 89、`trade_data` 11、`impart_data` 7、`message_data` 4，共 556 张表；与脚本中的表数逐库一致，表注释无缺失，无大小写重复表名；`back` 是唯一无主键的表（待确认物品唯一规则）。

未做——请求路径的 986 处建表、822 处 `PRAGMA`/`sqlite_master` 尚未改写；列长度是按规则推导的，未经线上数据核对；未迁移任何数据。

**进度（2026-12-06）已按调整后的做法完成——与原计划的做法不同，请留意**

原计划是把 550 处 `PRAGMA`、272 处 `sqlite_master`、986 处请求路径建表逐处改成封装函数。实际统计后改了做法：这些语句**全部经过事务对象执行**（`query_all` / `query_one` / `uow.execute`），所以在 `MySQLUnitOfWork` 这一个入口统一兼容，而不是改 1,800 多处调用点。

| 语句 | 处数 | MySQL 事务里的行为 |
|---|---:|---|
| `PRAGMA table_info / table_xinfo` | 470 | 查 `information_schema.columns`，返回与 SQLite 相同的列（`cid/name/type/notnull/dflt_value/pk`） |
| 查询 `sqlite_master` | 272 | 改写成对 `information_schema` 的查询，支持 `main.` 和附加库别名限定；`sql` 列返回空（见下） |
| `CREATE TABLE IF NOT EXISTS` | 986 | 表已存在 → 不执行；不存在 → 报错，提示走迁移 |
| `CREATE [UNIQUE] INDEX IF NOT EXISTS` | 107 | 索引已存在 → 不执行；不存在 → 报错 |
| `ALTER TABLE ... ADD COLUMN` | 210 | 列已存在 → 不执行；不存在 → 报错 |
| `DROP/ALTER/CREATE TRIGGER` 等 | 少量 | 一律拒绝 |
| 调优类 `PRAGMA`（`busy_timeout` 等） | 约 30 | 空操作 |
| 其他 `PRAGMA` | — | 明确报不支持 |

为什么这样做更安全：原计划靠“移除请求路径建表”来避免 MySQL 的隐式提交；这个做法让规则在机制上成立——**事务里只要执行过业务语句，就绝不会执行 DDL**，不依赖逐处改写时不出错。实际效果是：代码里大量的“先确保表存在、再加列、再写入”在表已存在时保持原来的单事务语义。

代价与未做：

- 这些调用点的文字没有清理，SQLite 专有写法仍在业务代码里；第 3 步做 SQL 改写时应顺手把“确保表存在”这类调用删掉，而不是长期依赖兼容层。
- `sqlite_master` 的 `sql` 列返回空。依赖“从建表语句文本里找列名”的代码会判断列不存在，随后执行 `ALTER TABLE ADD COLUMN`，被转成空操作，结果正确但多一次查询。
- 表、列、索引不存在时不会自动创建。**启动时必须先执行迁移**（`apply_ddl` 是唯一的建表通道，`tests/test_mysql_uow.py` 和迁移共用）。启动迁移步骤尚未接入启动流程，属于第 4 步试点的前提。
- 只读直连（`ReadOnlyQuery`）和 `backend.py` 的直连查询还没有 MySQL 实现，这些路径上的 `PRAGMA`/`sqlite_master` 尚未覆盖。

验证：`tests/test_mysql_uow.py` 与 `tests/test_mysql_uow_compat.py` 共 44 项在 MySQL 8.0.46 上通过，未配置实例时自动跳过；SQLite 侧数据库层回归 368 通过，唯一失败仍是已知的 macOS 路径问题。

实测补充到的驱动行为：预编译语句有语法错误时，驱动报“连接断开”（2006）而不是语法错误。排查时要把语句用普通游标再执行一次才能看到真正的报错。

同时修正：生成脚本里的索引名改回源码原名（代码用原名引用索引），只有库内重名时才加表名；已在 8.0.46 上复验整库导入通过。

**进度（2026-12-07）建表缺口补齐，以应用真实启动产物为准**

发现：用 SQLite 真实启动一次应用（`cli health`），实际建出约 520 张表；对照原生成的 MySQL 建表 SQL，缺 38 张表、79 个列。原因是静态提取看不到运行时拼出来的 SQL，并且把每个表名只归到一个库，而 `admin_id_swap_step_receipts`、`messages`、`mentor` 等 32 张表在应用里会建在多个库。MySQL 上缺表是硬失败（事务里遇到表不存在就拒绝），所以 `migrate` 第一步就停。

处理：

| 项 | 做法 |
|---|---|
| 采集 | 新增 `tools/observe.py`：在临时数据目录里用 SQLite 启动一次应用，读回 5 个库的表、列、索引、触发器，写入 `_build/observed.json`；已加入 `run.py` 流水线 |
| 补全 | `convert.py` 以启动产物补静态结果缺的表、列、索引，只增不删；同名表按库分别建；补充清单写进 `review.md` |
| 解析缺陷 | 以 `checksum`、`unique_id` 这类以 `UNIQUE`/`CHECK` 开头的列名被误判为表约束，已改为按语法判断 |
| 列类型 | `*_precision_state` 是状态词，不再因名字带 `stone_num` 被推成 `DECIMAL`（否则写入 `'exact'` 会失败） |
| 触发器 | 启动实际创建 1 个（`impart_crystal_exact_write_guard`），已手工移植为 MySQL 触发器并写进 `95-triggers.sql`，导入脚本已纳入；未移植的启动触发器会列出而不是静默丢弃 |
| 表达式索引 | 8 个（`CASE`/`CAST` 排序索引）不生成：`DECIMAL(65,0)` 原生可排序；事务层对"表已存在的非唯一表达式索引"跳过，唯一索引不跳过 |

事务层随之补了三处：`PRAGMA main.` / `temp.` 指向当前库（30 处迁移与仓库使用）；`PRAGMA table_info` 的 `pk` 对复合主键返回键内位置（1、2…）而不是全 1；`CREATE/DROP TRIGGER` 的识别与处理。

验证（MySQL 8.0.46，一次性实例）：

- 整库导入 594 张表（`game_data` 457、`player_data` 103、`trade_data` 13、`impart_data` 15、`message_data` 6；比启动产物的 520 张多出的是静态提取到、但启动时不创建的表），重复导入幂等。
- `scripts/sqlite_to_mysql/compare_layout.py` 对照启动产物：5 个库的缺表、缺列、缺索引均为 0；8 个表达式索引单列并说明。
- `tests/test_mysql_*` 四组共 81 项通过（含签到、补签、并发扣费端到端 12 项）；SQLite 侧抽查 46 项通过。

新增 `scripts/sqlite_to_mysql/probe_migrations.py`：逐条应用全部迁移，遇到失败继续，最后一次列出全部失败项和出错 SQL（`migrate` 遇到第一个失败就停）。353 条迁移中 **349 条在 MySQL 上通过，4 条失败**（起始 12 条）：

| 迁移 | 原因 |
|---|---|
| `impart.012`（game、impart 各一次） | 语句用 `rowid`；`WHERE user_id IS ?` 也不是 MySQL 语法 |
| `legacy.admin.002` | `json_valid` / `json_type` / `json_extract` / `json_each` |
| `dungeon.009` | `json_each` 作为表值函数 |

这 4 条属于第 3 步（`rowid`、`json_*` 的改写），**没有处理**。迁移函数的源码参与校验和计算，修改它会让已在 SQLite 上跑过的库报"checksum changed"，所以只能在事务层统一改写，不能改迁移函数本身。因此 `migrate` 在 MySQL 上**仍不能完整通过**。

未做：`health` 在 MySQL 上尚未执行；探测只覆盖字面量 SQL，运行时拼出来的 SQL（1512 处调用）看不到；`ReadOnlyQuery` 与 `backend.py` 直连查询仍未接 MySQL。

**进度更新（2026-12-07，隔离实例实测）**

- SQL 兼容层统一处理 `rowid` 对整型主键别名、`IS ?`、JSON 标量和 `json_each` 数组、两参数 `group_concat` / `MAX` / `MIN`、匿名派生表，不改历史 SQLite 迁移源码或校验和。MySQL 8.0.46 上 `probe_migrations.py`：**353/353 条迁移成功**（对新建的一次性库）；`cli health` 六项检查全部 `ready`。
- `backend.connect/connect_readonly` 和 `ReadOnlyQuery` 均接 MySQL 事务适配器，模块级旧式长驻对象使用懒连接及空闲只读会话释放，数据库存在性改查 schema；MySQL 启动迁移不再创建 `player.db` 占位文件。隔离的 `health --data-dir` 检查结束，临时目录内**没有 `.db` 文件**。
- 建表生成器补了模块导入时创建的 `trade_data` 六张表，以及宠物首次访问懒建的 `player_data.player_pet`、`player_data.player_pet_item` 及两个索引；另有隐藏自增 `rowid` 和传承表 `id` 的建表适配。整库导入：`game_data` 457、`player_data` 105、`trade_data` 17、`impart_data` 15、`message_data` 6，**合计 600 张**。`compare_layout.py` 的缺表/缺列/普通索引均为 0（8 个 SQLite 表达式排序索引单列说明）。
- MySQL 四组相关测试 **87 项 + 27 个子测试通过**（包括签到、补签、并发扣费、读写、回滚、只读）；默认 SQLite 后端回归 **168 项 + 131 个子测试通过**。宠物 `_ensure_pet_storage()` 在 MySQL player 库的首次调用实际通过。

**验收边界（不能将上述结果解释为线上全功能已经无差异）**：静态探测 3859 条可准备 SQL 中 3746 条成功、113 条失败（部分是探测逐库试错和参数占位造成的假阳性；真实缺列及方言差异也仍存在）；1517 个动态 SQL 调用点不能靠静态探测验证。未做历史 SQLite 数据迁移到 MySQL 的隔离副本全量对账、真实 QQ 收发与部署/性能验证。有旧 `message.db` 时禁止运行旧逻辑将其转存 SQLite，必须先另行导入 MySQL 并对账。**仅可在空数据隔离实例进行启动、迁移和上述业务范围试运行；有历史数据的生产环境不可直接切换。**

**后续验证（2026-12-07，仍限 /tmp 中的空数据隔离 MySQL 8.0.46）**

- 实测地图探索快照超过 255 字节写入原 `VARCHAR(32)` 报 `Data too long`；生成器已把 `map_explore_status`、`map_mission` 的 `settlement` 改为 `LONGTEXT`，整库重建并重复导入成功。`health --data-dir <临时目录>` 六项 `ready`，临时目录零 `.db`；结构对照 5 库均无缺表、缺列和普通索引。
- 修复 `IS NOT ?` / `IS NOT 0` 的 NULL 安全比较、`COLLATE BINARY`、`file:...?mode=ro` 附加库 URI、管理操作命名参数；地图玩家 `rowid` 与 MySQL `id` 映射按后端分别处理（历史 SQLite 表可以没有 `id`）；道号包含 `%`/`_` 的搜索跨后端用 `ESCAPE char(92)`。覆盖傀儡启停/回放、丹药次数（含 NULL）、地图长快照往返、跨库随机候选/洞府附近玩家/精确道号搜索。
- 隔离 MySQL 事务/方言/业务测试 **111 项及 27 个子测试通过**；本批相关 SQLite 回归 **190 项通过**（用独立 pytest 临时目录，避免并发运行时测试根目录互相清理）。静态探测 3854 条可准备 SQL 中 **3839 条通过、15 条拒绝**；另有 **1523 个动态 SQL 调用点**不能以 PREPARE 证明行为正确。失败项包含只有旧表列存在才执行的条件分支、SQLite `VACUUM` 维护，以及缺表、实际 SQL 风险，不能把它们统称已解决。
- **上线仍被阻断**：约 140 个 feature Python 文件仍包含 `.is_file()` 路径检查，需逐模块验证在无 SQLite 文件的 MySQL 模式下不会误拒绝；历史 SQLite 数据到 MySQL 的只读导出/隔离加载/逐行对账工具尚未实现，也未实测真实 QQ 或部署。此轮仅证明空数据隔离实例和所列具体流程，不代表整套玩法、历史数据或生产环境可切换。

**新增轮回与数据迁移预检（2026-12-07）**

- `player_data` 增加首访才创建的 `reincarnation_memory` 及轮回、自废修为、五种回忆的 10 个 `statistics` 计数列；结算时原先 `retrieved_effect1/2` 被错误合并成 `retrieved_effect`，现按各自字段重置。轮回记忆读取在 MySQL 用 schema 而不是 `.db` 文件判断存在。MySQL 隔离实例：三库轮回结算、回忆（拒绝/成功/重放）、自废修为合计 3 个新端到端用例通过，SQLite 轮回回归 16 项及 5 子测试通过。
- DDL 整库重建并重复导入：5 库 **601 张表**，0 导入错误；`health` 六项 `ready`、临时目录 0 个 `.db`；`compare_layout.py` 缺表/缺列/普通索引 0。MySQL 测试集 **120 项及 27 子测试通过**；相关 SQLite 回归 **123 项及 5 子测试通过**。静态 SQL 探测 3854 条可准备语句中 **3840 条通过、14 条失败**；1523 个动态 SQL 调用点未覆盖。剩余多为仅在历史列存在时执行的迁移分支、旧活动库、SQLite 的 `dbstat` / `VACUUM` 等，不能仅凭 PREPARE 判断功能已完成。
- 新增 `scripts/sqlite_to_mysql/preflight_data.py`：只能对显式确认的离线 SQLite 副本和 MySQL 只读事务逐表逐行扫描缺表/缺列、超长文本、不精确金额、超出 BIGINT/DECIMAL、无效时间及非空无默认列；报告只有表名、列名和聚合数量，不输出任何用户/操作值。合成副本与隔离 MySQL 的 5 项测试通过；未触碰仓库 `data/` 下的现有 `.db`。**预检不导出、不加载、也不对账数据**；未实现正式加载、逐行摘要/回执唯一性验证、真实历史数据隔离副本试迁移，生产切换仍禁止。

### 第 3 步：SQL 改写（工作量最大，按功能模块分批）

按依赖顺序分批：资产与基础（`economy_ledger`、`sign_in`、`bank`、`back`、`buff`）→ 宗门、任务、活动 → 战斗、副本、地图 → 交易、拍卖、传承 → 其余。

每批做四类改写并双跑测试：
1. `INSERT OR` → D9。
2. `ON CONFLICT` → D10。
3. `rowid` → D11。
4. 自定义函数与排序 → D12、D13；`lastrowid` → `LAST_INSERT_ID()`。

每批同时去掉该模块对 `BEGIN IMMEDIATE` 的隐含依赖检查项，登记到并发评估清单。

- **验收**：该批测试在 SQLite 与 MySQL 上同时全绿；金额、幂等、回滚相关用例逐项对照结果。

### 第 4 步：`message_data` 试点切库（最小风险库）

只让消息库走 MySQL，其余仍是 SQLite，在测试环境运行一段时间。

- **验收**：消息读写、归档、清理正常；跨库流程（昵称查询）正常；无请求路径 DDL。

### 第 5 步：其余四个库切换

- 停写 → 冷备份并校验 → 数据迁移 → 校验 → 切换。
- `CrossDatabaseCoordinator` 改单事务（D7），`ReconcileService` 保留用于历史 `needs_reconcile` 记录。
- **验收**：见第 8 节。

### 第 6 步：收尾

- 删除 SQLite 方言实现和双跑开关（保留只读导入器用于迁移工具）。
- 文档、Docker 编排加 MySQL 服务与配置。
- 评估是否解除命名锁（D6）：有并发压测前后对比后再定。

## 7. 数据迁移工具

**已实现的只读前置门禁（其余工具仍是规划，不能误认为已迁移数据）：**

`preflight_data.py` 只接受显式确认的离线副本（5 个 SQLite 文件，无 WAL/journal/symlink，拒绝项目 `data/` 路径），对 MySQL 元数据开启只读事务；逐行报告缺表列、目标新增无默认值必填列、超宽字符串、大整数、日期与无效字节等数量，不记录具体值。运行示例：`.venv/bin/python scripts/sqlite_to_mysql/preflight_data.py --snapshot-dir /tmp/<隔离冷备目录> --socket /tmp/xiuxian-mysql80/mysql.sock --i-confirm-isolated-copy`。即使返回 `passed`，也仅表示**此预检的已知阻断项为零**；未导入/对账、不覆盖重复用户及唯一索引、历史变体或真实业务全路径。仅使用合成快照测试，未对任何现有业务数据库执行此脚本。

**以下仍是尚未实现的正式迁移/对账组件：**

```
scripts/sqlite_to_mysql/
├── export_sqlite.py   # 只读导出每个库的表为 CSV 或 SQL，保留原始值
├── convert_values.py  # 时间、超大整数、BLOB 形式的精确值转换；遇不确定即报错
├── load_mysql.py      # 按 schema 导入，失败整库回滚
├── verify.py          # 逐表行数 + 逐行规范化摘要比对 + 幂等键唯一性检查
└── report.md          # 生成差异清单，不自动修复
```

规则：
- 只在隔离副本上运行；不对真实库做写入测试。
- 历史金额曾以浮点或科学计数法存储的，无法还原的一律报告并中止该表，不猜值。
- 重复 `user_id` 等历史重复行先报告，沿用现有“保留最早一行”的迁移规则，不自行去重。
- 迁移期间保留旧库只读，新库写入后的回滚需要反向同步方案，不能简单切回旧快照。

## 8. 测试与验收

| 层级 | 手段 | 通过标准 |
|---|---|---|
| 单测 | 931 个涉及数据库的测试在两种后端各跑一遍 | 关键模块双绿；已知环境相关的失败逐项说明 |
| 契约 | 幂等（同键同参回放、同键异参冲突）、回滚、拒绝原因透传 | 两个后端结果一致 |
| 并发 | 多写者用例在命名锁下跑，记录死锁与等待 | 无死锁，成功率不低于 SQLite 基线 |
| 数据 | `verify.py` | 差异清单为空 |
| 性能 | 同 fixture 对比响应分布和吞吐 | 不劣于基线或有明确说明 |
| 实测 | 测试环境真实运行 | 未实测不宣称真实 QQ、部署通过 |

测试环境注意：本机全量测试有隔离问题（单文件通过、批量出错），回归按模块分批，并以未改动的绿基线为参照。

## 9. 风险与应对

| 风险 | 影响 | 应对 |
|---|---|---|
| `ON CONFLICT` 语义差异导致静默错写 | 高 | 逐条核对，不改写的不进入切换清单 |
| 去掉单写者假设后出现死锁或重复发奖 | 高 | 迁移期命名锁保串行；压测有据后才放开 |
| 历史脏数据（超大数、重复行、空串时间）迁移失败 | 中 | 只报告不猜值，按表阻断 |
| MySQL DDL 隐式提交破坏事务 | 高 | 第 2 步强制 DDL 移出请求路径并加静态检查 |
| 自定义函数去掉后数值排序或精度变化 | 中 | 导入前核对列位数；超出 `DECIMAL(65,0)` 即中止 |
| 改动面大（约 471 个文件）导致回归遗漏 | 中 | 按模块分批，每批双跑；分阶段切库 |
| 回滚窗口 | 中 | 每个库独立切换；新库接收写入后需反向同步才能回退 |

## 10. 工作量粗估

单人，按模块数量和改写点线性估算，**仅供参考**：

| 步骤 | 估算 |
|---|---|
| 第 0 步 技术验证 | 2–3 天 |
| 第 1 步 方言与事务层 | 1 周 |
| 第 2 步 元数据与建表（含修基线） | 1–1.5 周 |
| 第 3 步 SQL 改写 | 3–4 周 |
| 第 4–5 步 试点与切换 | 1–2 周 |
| 第 6 步 收尾 | 1 周 |
| **合计** | **约 8–10 周** |

主要不确定项：第 3 步的 308 处 `ON CONFLICT` 和 347 处 `rowid` 需要人工逐条核对。

## 11. 需要你确认的事项

1. 第 3 节 19 条决策是否同意，尤其是 **D6（迁移期保留全局串行写）** 和 **D7（跨库改单事务）**。
2. 是否同意**先修表结构基线再切库**（第 5 节），而不是直接用现有生成 SQL。
3. 是否同意**先切 `message_data` 试点**，还是四个库一起切。
4. 第 0 步技术验证需要在隔离实例上装 MySQL 驱动，是否允许。
5. 以下遗留事项是否一并处理：
   - 入口优化的现有测试回归上次被中断，尚未跑完；
   - Web 鉴权里管理员身份可由请求头 `X-Role` 声明，这是一个比幂等键更严重的权限问题，是否单独立项修复。

确认后从第 0 步开始，每一步完成都给出验收结果再进入下一步。
