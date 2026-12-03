# 00 数据库基础设施与迁移框架

> 适用源码：`nonebot_plugin_xiuxian_2/`。本文只描述基础设施层（`infrastructure/database/`、`infrastructure/observability/audit.py`、`plugin.py` 中的迁移编排）。各功能自有表见其他分册。标注「待确认」的内容为从代码推断、未找到直接证据。

---

## 1. 数据库文件清单

### 1.1 路径解析规则（`paths.py`）

| 优先级 | 来源 | 说明 |
| --- | --- | --- |
| 1 | 显式参数 | `configure_paths(data_dir)` 传入的非空值 |
| 2 | 环境变量 | `XIUXIAN_DATA_DIR` |
| 3 | NoneBot 配置 | `config.xiuxian_data_dir`（`configure_paths_from_nonebot`，在包 `__init__.py` 加载时调用） |
| 4 | 默认 | `Path.cwd() / "data" / "xiuxian"` |

- 解析结果是一个全局单例 `XiuxianPaths`（`RLock` 保护），`get_paths()` 懒初始化；所有 `.db` 路径都是它的属性，统一放在同一个数据目录下。
- 非 NoneBot 入口（CLI：`manifest/health/migrate/reconcile/backup/restore/serve`）走 `bootstrap/context.py`，最终同样 `DatabaseCatalog.from_paths(paths)`。
- 同目录还包含：`backups/`、`logs/`、`cache/`、`players/`、`work/`、`config.json`。

### 1.2 五个 SQLite 文件

| 文件 | `DatabaseCatalog.KEYS` | `XiuxianPaths` 属性 | 主要访问者 | 可写 | 启动迁移版本集 |
| --- | --- | --- | --- | --- | --- |
| `xiuxian.db` | `game_db` | `game_db` | `XiuxianDateManage`（`game_storage.py`，单例长连接 + 快连接池）、`UserRepository`/`EconomyRepository`（`game_repositories.py`）、`OperationLedger`/`OutboxStore`/`CrossDatabaseCoordinator`（默认主库）、`AuditLogger`（`web_audit`）、绝大多数 `features/*/repository.py` 经 `DatabaseUnitOfWork(game_db)` | 是 | `build_migrations()` 全量减去 `_GAME_DATABASE_EXCLUDED_MIGRATION_VERSIONS` |
| `player.db` | `player_db` | `player_db` | `PlayerDataManager`（`player_data_manager.py`，单例长连接，按 `user_id TEXT PRIMARY KEY` 动态建表）、饰品包迁移通过 `ATTACH ... AS player_data` 访问 | 是 | `_PLAYER_DATABASE_MIGRATION_VERSIONS`（含 `platform.001`、`buff.*`、`game_events.*`、`pet.005` 等） |
| `trade.db` | `trade_db` | `trade_db` | `TradeDataManager`（`game_storage.py` 3133 行起，单例长连接）；`features/trade`、部分 `auction` 表 | 是 | `_TRADE_DATABASE_MIGRATION_VERSIONS`：`legacy.admin.003/005`、`platform.001`、`trade.003/005/006/007/008/015`、`auction.004` |
| `xiuxian_impart.db` | `impart_db` | `impart_db` | `XIUXIAN_IMPART_BUFF`（`game_storage.py` 3821 行起，单例长连接）、`LegacyCrystalSqlRepository`（同时写 `xiuxian.db`） | 是 | `_IMPART_DATABASE_MIGRATION_VERSIONS`：`legacy.admin.003/005`、`platform.001`、`impart.007/009/011/012/013`、`impart_pk.004` |
| `message.db` | `message_db` | `message_db` | `message_archive.py`（`connect_message_db` + 后台写队列 `_start_message_db_writer`） | 是 | `_MESSAGE_DATABASE_MIGRATION_VERSIONS`：`platform.001`、`message.001` |

说明：
- `DatabaseSpec.writable` 默认 `True`，`from_paths` 不设置只读库；`unit_of_work()` 对 `writable=False` 的库抛 `PermissionError`。目前五个库全部可写。
- `economy_log`、`season_rank` 等需要关联 `user_xiuxian`/`sects` 的表放在 `game_db`，不在 `message_db`（见 `message_store.apply_season_rank_schema` 注释）。
- 备份时还会额外带上 `<data>/activity/activity.db`（键 `legacy_activity`）和 `config.json`（CLI 传入 `config`）。

---

## 2. 分层架构

```text
应用层（features/*/application.py、compatibility/*、adapters/web）
    │  通过构造注入 database 路径 或 catalog
    ▼
仓储层（features/*/repository.py、infrastructure/database/game_repositories.py）
    │  with DatabaseUnitOfWork(path, immediate=True) as uow: uow.execute(...)
    ▼
事务层 uow.py（DatabaseUnitOfWork / AttachedDatabaseUnitOfWork）
    │  sqlite3.connect + PRAGMA + BEGIN
    ▼
SQLite 文件（WAL, busy_timeout=30s, foreign_keys=ON）
```

### 2.1 连接层 `backend.py`

两套入口并存：

| 入口 | 性质 | 使用者 |
| --- | --- | --- |
| `SQLiteConnection` / `SQLiteCursor` | 长连接封装，保留 PostgreSQL 风格 SQL | 三个遗留单例（`XiuxianDateManage`、`TradeDataManager`、`XIUXIAN_IMPART_BUFF`）、`PlayerDataManager`、`message_archive` |
| `DatabaseUnitOfWork.execute` | 直接 `sqlite3`，占位符必须是 `?` | 新仓储、迁移、ledger |

`SQLiteCursor` 在每次执行前做的改写（`_convert_sql`，带 LRU 缓存 512 条 / 32768 字符）：

| 改写 | 规则 |
| --- | --- |
| 占位符 | `%s` → `?`（字符串字面量和注释内不改） |
| `btrim(` | → `trim(` |
| `ILIKE` | → `LIKE` |
| `NULLS LAST` | 删除 |
| `FOR UPDATE SKIP LOCKED` | 删除 |
| 整条 `SET LOCAL ...` | → `SELECT 1` |
| `UPDATE xiuxian_impart ... WHERE user_id=?` | 改写为 `WHERE rowid=(SELECT rowid ... ORDER BY rowid LIMIT 1)`，只更新历史重复行的第一行（`_scope_effective_impart_update`） |

其他要点：

| 项目 | 说明 |
| --- | --- |
| `quote_ident(name)` | 双引号包裹并把内部 `"` 加倍；所有 DDL 中的表名/列名都应经它处理 |
| `qualify_ident(schema, name)` | SQLite 无 schema，直接返回 `quote_ident(name)` |
| `connect()` | 自动建父目录，设置 `journal_mode=WAL`、`busy_timeout=30000`、`synchronous=NORMAL`，注册 `LEAST`/`GREATEST` 以及 `core/numeric.register_numeric_functions`（`xiuxian_int_text`、`xiuxian_integer` 排序规则等） |
| `connect_readonly()` | `mode=ro` URI 打开，其余同上 |
| `transaction()` / `connection()` | 短连接上下文；前者异常回滚、正常提交 |
| `query_all/query_one/execute_write/execute_sql` | Web/脚本用的便捷函数，返回 dict |
| `ensure_columns(db, table, {col: def})` | 在一个事务内 `ALTER TABLE ADD COLUMN` 补缺失列，返回新增列名 |
| `list_tables(db)` / `table_info` / `table_exists` / `column_exists` | 基于 `sqlite_master` 和 `PRAGMA table_info`；`table_exists` 不区分大小写 |
| `get_primary_key_columns(table)` | 按 `PRAGMA table_info` 的 pk 序号排序，带缓存 |
| 数值绑定 | `_adapt_param` → `number_binding.bind_sqlite_param`：超过 int64 的整数绑定为十进制数字串（默认）或 ASCII BLOB（`exact=True`），不做截断 |

### 2.2 事务层 `uow.py`

`DatabaseUnitOfWork(database, *, timeout=30, immediate=False, read_only=False, foreign_keys=True, require_exists=False, query_only=False, read_owner=None, write_owner=None)`

| 行为 | 说明 |
| --- | --- |
| 打开方式 | `read_only` → `mode=ro`；`require_exists` → `mode=rw`（文件不存在直接报错，避免把缺失的业务库变成空文件）；否则普通连接并建父目录 |
| PRAGMA | `busy_timeout=timeout*1000`；非只读时 `_ensure_wal()`（首次转换遇 `SQLITE_BUSY` 在超时预算内重试）；`foreign_keys=ON/OFF`；`query_only=ON`（当 `query_only` 或带 `read_owner`） |
| 事务开始 | `immediate=True` 且非只读 → `BEGIN IMMEDIATE`，否则 `BEGIN` |
| 提交/回滚 | `__exit__` 无异常 `commit()`，有异常 `rollback()`；随后 `DETACH` 所有已附加库并关闭连接 |
| 隔离 | SQLite 文件级；跨线程不共享连接。`check_same_thread` 默认保持 sqlite3 规则 |
| `execute / executemany` | 参数先经 `adapt_sqlite_params`；任何异常标记 `_read_failed`，使借用的连接不再复用 |
| `query_one / query_all` | 返回 `dict` / `list[dict]` |
| `savepoint(name)` | `SAVEPOINT` / `RELEASE`，异常时 `ROLLBACK TO` 后再 `RELEASE` 并重新抛出。多步写入的「完整保存点回滚」依赖它 |
| `attach_database(path, schema, read_only=False)` | `ATTACH DATABASE ? AS schema`，退出时自动 `DETACH` |
| `commit()` | 允许在外部副作用（发消息）前先提交 |
| 连接复用 | `_ConnectionScope`（ContextVar，`connection_scope()`）：同一同步请求内最多保留 4 个空闲连接；`ReadOnlyConnectionOwner`/`WriteConnectionOwner` 在主线程保留一个空闲句柄（`LIVE_PROJECTION_READ_OWNER`、`PLAYER_ACTIVITY_WRITE_OWNER` 等）。每个 UoW 仍然独立提交，不复用事务 |
| `database_identity` | `(路径, st_dev, st_ino)`；若事务期间文件被替换（恢复备份）则抛 `OperationalError`，防止写到旧 inode |
| `AttachedDatabaseUnitOfWork` | 子类：构造时传 `attachments={alias: path}`，进入时逐个 `ATTACH`（文件必须存在），用于 `game_db` 与 `player_db` 的跨库事务 |

### 2.3 仓储层如何拿到 uow

没有统一基类。常见三种形式：

1. 仓储构造函数接收 `database: str | Path`（通常是 `get_paths().game_db` 或 `catalog.path("game_db")`），方法内 `with DatabaseUnitOfWork(self.database, immediate=True) as uow:`。
2. 仓储接收现成的 `uow`（如 `OperationLedger.begin(uow, ...)`、`OutboxStore.append(uow, ...)`），由调用方管理事务边界。
3. 旧单例（`XiuxianDateManage` 等）通过 `db_backend.connect` 持有长连接，并用 `_conn_lock`（RLock）串行化，写入后 `_commit_write()`。`UserRepository`/`EconomyRepository` 通过注入的 `connection=` 回调从单例借连接。

### 2.4 只读连接 `readonly.py`

`ReadOnlyQuery(path)`：每次调用以 `mode=ro` 打开、`row_factory=Row`、注册数值函数，并拒绝首关键字不是 `SELECT/PRAGMA/EXPLAIN` 的语句（`ValueError`）。`DatabaseCatalog.readonly_query(key)` 和 `readonly_connection(key)` 是其入口，用于兼容页和 Web 投影，保证不会误写资产。

---

## 3. 迁移框架

项目里有**两套并存的迁移机制**，记录表不同、触发点不同。

### 3.1 组合根迁移（`plugin.py` + `infrastructure/database/migrations.py`）—— 主路径

| 项目 | 说明 |
| --- | --- |
| 注册 | `plugin.py::build_migrations()` 返回 `tuple[Migration, ...]`，这是所有运行入口共用的唯一清单；`Migration(version, name, apply)`，`apply(uow: DatabaseUnitOfWork)` |
| 版本号命名 | `<feature>.<NNN>`，例如 `accessory_package.001`、`arena.011`、`economy_ledger.003`、`message.001`、`platform.001`；少数历史版本为 `legacy.<feature>.NNN`（如 `legacy.dufang.003`、`legacy.admin.003`）。`MigrationRunner` 要求版本唯一且字典序单调递增 |
| 分库 | `plugin.py::migrations_for_database(migrations, database_key)`：`game_db` = 全量排除 `_GAME_DATABASE_EXCLUDED_MIGRATION_VERSIONS`；`player_db`/`trade_db`/`impart_db`/`message_db` 各取白名单；其他 key 只跑 `platform.001` |
| 记录表 | 每个库各有一张 `schema_migrations`（见第 4 节） |
| 校验 | `Migration.checksum` = sha256(version:name:源码)；`apply()` 前先 `validate_applied()`，已记录版本的 checksum 变化抛 `ValueError("migration checksum changed")`；表里有但本版本未知的版本只保留不报错 |
| 幂等 | 以 `version` 是否在 `schema_migrations` 为准；每个 `apply_*` 函数内部也应写成 `CREATE ... IF NOT EXISTS` / `ALTER` 前检查列 |
| 预览 | `preview(uow)` 只读，不创建元数据表 |
| 功能挂接 | `features/<f>/migrations.py` 只导出 `apply_*` 函数（部分还导出 `MIGRATIONS = ("x.001", ...)` 元组做声明），`plugin.py` 显式 import 并组装 `Migration(...)`。`features/*/migrations.py` 自身不执行 |
| 附加迁移 | `game_db` 迁移完成后，`plugin.py` 用 `AttachedDatabaseUnitOfWork(game_db, attachments={"player_data": player.db})` 执行 `features/accessory_package/attached_migrations.py` 的三个 `apply_attached_*`（需要跨库建表的饰品包表） |

### 3.2 核心库迁移（`game_migrations.py`）—— 遗留/索引路径

| 项目 | 说明 |
| --- | --- |
| 触发 | `XiuxianDateManage.__init__` 和 `reconnect()` 调 `_run_core_migrations()` → `run_core_migrations(xiuxian.db)`；在单个 `db_backend.transaction()` 内执行 |
| 记录表 | `xiuxian_schema_migrations`（仅 `xiuxian.db`） |
| 列表 | `CORE_MIGRATIONS` 按列表顺序执行，版本号为日期风格：`20260707_0001_runtime_marker`、`20260717_0001_dedupe_user_xiuxian`、`20261125_0001_compact_numeric_rank_keys`、`20261125_0002_realm_rank_index`、`20261125_0003_public_rank_indexes`、`20261126_0001_exact_numeric_rank_generation`、`20261126_0002_independent_numeric_rank_generation` |
| 每次必跑 | 末尾无条件执行 `_ensure_core_indexes(conn)` 和 `_ensure_user_xiuxian_unique_index(conn)`（都使用 `IF NOT EXISTS`，不依赖版本号） |
| 索引辅助 | `_create_index(conn, index, table, columns)`：表或列不存在则跳过；`_create_numeric_rank_index` / `_create_numeric_rank_key_index`：表达式索引，失败只记 warning；`_create_realm_rank_index` / `_create_root_rank_index` / `_create_public_rank_indexes`：排行专用 |
| 附属表/触发器 | `xiuxian_numeric_rank_generation(singleton, generation, exp_generation, stone_generation)` + 三个 `AFTER INSERT/DELETE/UPDATE ON user_xiuxian` 触发器，用于个人排行的缓存失效 |

### 3.3 启动时的执行顺序

`bootstrap/lifecycle.py` 的阶段：`FILESYSTEM → DATABASE → MIGRATIONS → REPOSITORIES → JOBS → WEB → READY`。

1. `ensure_filesystem`：建 `data/`、`backups/`、`logs/`。
2. `ensure_database`：为五个库建父目录（不建文件）。
3. `ensure_migrations`：遍历 `catalog.specs()`（顺序 `game_db, player_db, trade_db, impart_db, message_db`），对每个库 `with DatabaseUnitOfWork(spec.path, immediate=True)` 取写锁后 `MigrationRunner(migrations_for_database(...)).apply(uow)`；`game_db` 之后执行附加的饰品包跨库迁移。
4. `ensure_repositories`：构造应用服务（此时才可能实例化 `XiuxianDateManage`，从而触发 3.2 的核心迁移）。
5. CLI `migrate` 子命令走同一 `build_migrations()`。

### 3.4 迁移失败的处理

| 场景 | 行为 |
| --- | --- |
| 某个 `apply` 抛异常 | 所在库的 `DatabaseUnitOfWork` 回滚整个事务（该库本次全部待执行版本都不记录），异常向上传播，启动停在 `MIGRATIONS` 阶段，`readiness` 不进入 READY |
| checksum 漂移 | `ValueError`，同上；不自动改写历史 |
| 表达式索引建失败（旧数据含非法数值） | 仅 `logger.warning`，启动继续 |
| `run_core_migrations` 失败 | 记录 warning 后重新抛出，`XiuxianDateManage` 初始化失败 |
| 并发启动 | `immediate=True` 先取 `BEGIN IMMEDIATE`，后到者等待锁后读到最新 `schema_migrations` |

---

## 4. 跨库事务与快照

### 4.1 跨库事务的两种实现

| 方式 | 位置 | 语义 |
| --- | --- | --- |
| `ATTACH DATABASE` | `AttachedDatabaseUnitOfWork`、`uow.attach_database()`、`compatibility/legacy_*_transactions.py`（`ATTACH ... AS player_data` / `AS game_data`） | 同一连接内挂第二个文件，SQLite 对 attached 库提供原子提交（同一主机、同一文件系统；`journal_mode=WAL` 下跨文件原子性依赖文件系统，**待确认**部署环境是否满足）。这是 `trade.db`/`player.db` 与 `xiuxian.db` 之间真正的「单事务」 |
| `CrossDatabaseCoordinator` | `coordinator.py` | 明确承认 SQLite 无跨文件事务：先在 `game_db` 的 `operation_ledger` 写 `started` + `domain_outbox` 事件；每个 `DatabaseStep` 用自己的 UoW 提交；某步失败则写入 `status=needs_reconcile` 的结果（含 `completed` 和 `failed_step`），不宣称成功也不回滚已提交步骤；由 `ReconcileService`（`reconcile.py`）事后对账 |

其他跨文件依赖（非事务）：
- `LegacyCrystalSqlRepository(impart_db, game_db)`：在 `impart_db` 事务内以 attached `game_db` 写结晶并记录 `impart_legacy_crystal_operations` 回执（具体 attach 细节见 `features/impart/legacy_crystal_repository.py`）。
- `XiuxianDateManage.get_impart_rank_display()`：读 `xiuxian_impart.db` 排行，再用 `_sql_message().get_user_names_by_ids` 查名字，结果整体进快照缓存。

### 4.2 `shared_snapshot_key` / `dependency_databases`（读缓存一致性）

定义在 `infrastructure/cache/shared_read_cache.py`，`game_storage.py` 4284-4407 行附近的 `XIUXIAN_IMPART_BUFF` 及 `features/base/public_display_snapshot.py`、`season_rank_service.py`、`past_life_limit.py`、`buff/presentation/partner.py` 都在使用。

| 概念 | 说明 |
| --- | --- |
| `shared_snapshot_key(database_path, view, *parts)` | 返回键 `(绝对路径, st_dev, st_ino, "shared_snapshot", view, *parts)`。把 **文件身份** 编进缓存键：文件被恢复/替换后 inode 变化，旧快照自动失效 |
| `dependency_databases=(path, ...)` | 告诉快照加载器「这个视图还依赖哪些库」。任一依赖库被写入（`process_read_cache.invalidate_database(path)`）或文件身份变化（`invalidate_snapshot_database`）时快照失效 |
| 典型用法 | 主库 `xiuxian_impart.db` 的排行快照声明 `dependency_databases=(xiuxian.db,)`，因为显示名来自 `xiuxian.db`；`player.db` 的伙伴排行声明依赖 `game_db` |
| 性质 | 这是**进程内只读缓存**的一致性机制，不是事务隔离；快照期间不持有任何 SQLite 锁 |

---

## 5. 公共表

以下 DDL 均来自代码，所在库以「库」列标注。

### 5.1 `schema_migrations`（五个库各一份；`migrations.py`）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `version` | TEXT PRIMARY KEY | 迁移版本，如 `base.001` |
| `name` | TEXT NOT NULL | `Migration.name`，简短英文描述 |
| `checksum` | TEXT NOT NULL | sha256(version:name:apply 源码) |
| `applied_at` | TEXT NOT NULL | ISO 时间 |
| `duration_ms` | INTEGER NOT NULL | 执行耗时 |

### 5.2 `xiuxian_schema_migrations`（仅 `xiuxian.db`；`game_migrations.py`）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `version` | TEXT PRIMARY KEY | 日期风格版本，如 `20261126_0002_independent_numeric_rank_generation` |
| `applied_at` | TEXT NOT NULL | `%Y-%m-%d %H:%M:%S` 本地时间 |

### 5.3 `<feature>_feature_migrations`（各功能自建；库视功能而定）

多数功能的 `apply_*` 第一条语句是 `CREATE TABLE IF NOT EXISTS <feature>_feature_migrations (version TEXT PRIMARY KEY)` 并 `INSERT OR IGNORE` 一行版本号（如 `auction.001`）。这是历史标记表，与 `schema_migrations` 并存，**不驱动**执行顺序（执行顺序只看 `schema_migrations`）。已知存在：`base`、`sect`、`tasks`、`auction`、`trade`、`fusion`、`dufang`、`dongfu`、`activity_reward`、`impart` 等。

### 5.4 `operation_ledger`（`xiuxian.db`；`ledger.py`）

幂等与审计状态表，与业务写入同一事务。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `operation_id` | TEXT NOT NULL | 操作 ID，联合主键 |
| `action` | TEXT NOT NULL | 操作名，联合主键 `PRIMARY KEY(operation_id, action)` |
| `request_hash` | TEXT NOT NULL | 请求载荷 sha256（`request_hash()`，sort_keys）。同 ID 不同载荷抛 `OperationConflictError` |
| `status` | TEXT NOT NULL | `started` / `applied` / `rejected` / `failed` / `needs_reconcile` |
| `result_json` | TEXT | `OperationOutcome.to_dict()` 的 JSON；`started` 时为 NULL |
| `created_at` | TEXT NOT NULL | ISO 时间 |
| `updated_at` | TEXT NOT NULL | ISO 时间 |

状态规则：`begin()` 发现 `failed`/`needs_reconcile` 的旧记录时重置为 `started` 允许重试；`applied`/`rejected` 直接回放结果；`release_unsettled()` 只删除本轮新建且未结算的 `started` 行。

### 5.5 `operation_audit`（`xiuxian.db`；`ledger.py`）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `audit_id` | INTEGER PRIMARY KEY AUTOINCREMENT | |
| `operation_id` | TEXT NOT NULL | |
| `action` | TEXT NOT NULL | |
| `status` | TEXT NOT NULL | |
| `before_json` | TEXT NOT NULL DEFAULT '{}' | 操作前快照 |
| `after_json` | TEXT NOT NULL DEFAULT '{}' | 操作后快照 |
| `consumed_json` | TEXT NOT NULL DEFAULT '{}' | 消耗明细 |
| `granted_json` | TEXT NOT NULL DEFAULT '{}' | 发放明细 |
| `category` | TEXT NOT NULL DEFAULT '' | `OperationOutcome.audit_category`，失败时为 `failure` / `cross_database_failure` |
| `occurred_at` | TEXT NOT NULL | 业务发生时间 |
| `created_at` | TEXT NOT NULL | 写入时间 |

每次 `finish()` 追加一行（同一 operation 可有多行，记录重试历史），写入后回读校验，不一致抛 `RuntimeError`。

### 5.6 `domain_outbox`（`xiuxian.db`；`ledger.py::OutboxStore`）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `event_id` | TEXT PRIMARY KEY | 跨库协调用 `"{operation_id}:{action}"` |
| `aggregate_type` | TEXT NOT NULL | |
| `aggregate_id` | TEXT NOT NULL | |
| `event_type` | TEXT NOT NULL | |
| `payload_json` | TEXT NOT NULL | |
| `status` | TEXT NOT NULL DEFAULT 'pending' | `pending` / `sent` / `dead` |
| `attempts` | INTEGER NOT NULL DEFAULT 0 | |
| `next_attempt_at` | TEXT | |
| `created_at` / `updated_at` | TEXT NOT NULL | |

### 5.7 `economy_log`（`xiuxian.db`；`economy.py`，由 `economy_ledger.001` 创建）

全仓共享的经济审计账本，写入者是 `observability/economy_log.log_economy_change()`（经 `XiuxianDateManage._safe_log_economy_context`）。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT | |
| `user_id` | TEXT | |
| `sect_id` | INTEGER | |
| `source` | TEXT NOT NULL | 来源功能（如 `tasks`、`auction`） |
| `action` | TEXT NOT NULL | 动作 |
| `stone_delta` | INTEGER NOT NULL DEFAULT 0 | 灵石增减 |
| `exp_delta` | INTEGER NOT NULL DEFAULT 0 | 修为增减 |
| `sect_contribution_delta` | INTEGER NOT NULL DEFAULT 0 | 宗门贡献 |
| `sect_scale_delta` | INTEGER NOT NULL DEFAULT 0 | 宗门规模 |
| `sect_materials_delta` | INTEGER NOT NULL DEFAULT 0 | 宗门材料 |
| `item_delta` | TEXT NOT NULL DEFAULT '[]' | 物品变更 JSON |
| `detail` | TEXT NOT NULL DEFAULT '{}' | 明细 JSON |
| `trace_id` | TEXT | 追踪 ID |
| `event_id` | TEXT | 幂等事件 ID |
| `created_at` | TEXT NOT NULL | |

索引：`idx_economy_log_user_time`、`idx_economy_log_sect_time`、`idx_economy_log_source_action`、`idx_economy_log_trace_id`、`idx_economy_log_event_id`（部分唯一索引，`WHERE event_id IS NOT NULL`）；`economy_ledger.002` 追加 `idx_economy_log_created_at`、`idx_economy_log_source_action_time`、`idx_economy_log_user_source_time`、`idx_economy_log_stone_delta`。请求路径用 `schema_ready()` 只校验不建表。

### 5.8 `economy_operations`（`xiuxian.db`；`economy_operations.py`，由 `economy_ledger.003` 创建）

转账幂等回执表。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `operation_id` | TEXT PRIMARY KEY | |
| `operation_type` | TEXT NOT NULL | |
| `created_at` | TIMESTAMP DEFAULT CURRENT_TIMESTAMP | |

`operations_ready(conn)` 校验列和主键；缺表时转账返回 `False` 且零写入。

### 5.9 `web_audit`（`xiuxian.db`；`observability/audit.py`）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `audit_id` | INTEGER PRIMARY KEY AUTOINCREMENT | |
| `request_id` | TEXT NOT NULL | |
| `operation_id` | TEXT NOT NULL DEFAULT '' | |
| `job_id` | TEXT NOT NULL DEFAULT '' | |
| `user_scope` | TEXT NOT NULL DEFAULT '' | 未提供时取 `actor` |
| `method` | TEXT NOT NULL | HTTP 方法（大写） |
| `path` | TEXT NOT NULL | |
| `status` | INTEGER NOT NULL | HTTP 状态码 |
| `duration_ms` | INTEGER NOT NULL DEFAULT 0 | |
| `actor` | TEXT NOT NULL | 截断到 128 字符 |
| `created_at` | TEXT NOT NULL | ISO 时间 |

### 5.10 消息相关表（`message.db`；`message_store.py`，由 `message.001` 创建）

`messages`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT | |
| `adapter` | TEXT | 适配器标识 |
| `bot_id` | TEXT | |
| `direction` | TEXT NOT NULL | 收/发方向（取值待确认） |
| `scene` | TEXT NOT NULL | 群聊/私聊等场景（取值待确认） |
| `message_id` | TEXT | |
| `reference_id` | TEXT | 历史库由迁移补列 |
| `source_message_id` | TEXT | |
| `group_id` / `group_name` | TEXT | |
| `user_id` / `username` / `nickname` / `avatar` | TEXT | |
| `content` | TEXT | |
| `reply_used_count` | NUMERIC DEFAULT 0 | |
| `created_at` | TEXT NOT NULL | |

索引 12 个：`idx_messages_direction/scene/message_id/reference_id/source_message_id/group_id/user_id/created_at/group_latest/private_latest/group_time/private_time`。

`user_nicknames`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `user_id` | TEXT PRIMARY KEY | |
| `username` | TEXT NOT NULL | |
| `adapter` / `bot_id` | TEXT | |
| `source_scene` / `source_group_id` | TEXT | |
| `first_seen_at` / `last_seen_at` | TEXT NOT NULL | |

索引：`idx_user_nicknames_username`、`idx_user_nicknames_source_group_id`。

`season_rank`（注意：位于 `xiuxian.db`，不在 `message.db`）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `rank_key` | TEXT NOT NULL | 联合主键 |
| `mode` | TEXT NOT NULL | |
| `period_key` | TEXT NOT NULL | |
| `rank_type` | TEXT NOT NULL | |
| `user_id` | TEXT NOT NULL DEFAULT '' | 联合主键 |
| `sect_id` | INTEGER NOT NULL DEFAULT 0 | 联合主键 |
| `score` | INTEGER NOT NULL DEFAULT 0 | |
| `extra` | TEXT NOT NULL DEFAULT '{}' | |
| `updated_at` | TEXT NOT NULL | |

主键 `(rank_key, user_id, sect_id)`；索引 `idx_season_rank_query(mode, period_key, rank_type, score)` 及 `features/base/indexed_ranking.py` 定义的精确排行索引。

### 5.11 `number_binding.py`

`number_binding.py` **不定义任何表**。它是数值绑定层：`number_count()`、`sql_num()`、`bind_sqlite_param()`、`semantic_normalize()` 等，负责把超过 int64 的 Python 整数安全地绑定到 SQLite（默认十进制 TEXT，`exact=True` 时 ASCII BLOB），以及 Web 数值解析/格式化。文档标题中的「number_binding 相关表」应理解为：所有通过 `DatabaseUnitOfWork.execute` / `SQLiteCursor.execute` 写入的数值列都受它保护，列本身仍声明为 `INTEGER`/`NUMERIC`。

### 5.12 其他 `xiuxian.db` 公共结构（由核心迁移维护）

| 对象 | 类型 | 说明 |
| --- | --- | --- |
| `xiuxian_numeric_rank_generation` | 表 | `singleton INTEGER PK CHECK(=1)`, `generation`, `exp_generation`, `stone_generation`（均 INTEGER NOT NULL DEFAULT 0） |
| `xiuxian_numeric_rank_generation_insert/delete/update` | 触发器 | `user_xiuxian` 变更时递增上表 |
| `idx_user_xiuxian_user_id_unique` | 唯一索引 | `user_xiuxian(user_id)`，在去重迁移之后创建 |
| `idx_user_xiuxian_exp_numeric_rank` 等排行索引 | 表达式索引 | 见 `_ensure_core_indexes` |

`xiuxian.db` 的基础表由 `XiuConfig().sql_table = ["user_xiuxian", "user_cd", "sects", "back", "BuffInfo"]` 在 `XiuxianDateManage._check_data()` 中按需建表（遗留路径），字段细节见对应功能分册。

---

## 6. 备份与维护

### 6.1 冷备份 `backup.py::BackupService`

| 步骤 | 说明 |
| --- | --- |
| 构造 | `BackupService(catalog, extra_files={...})`；默认附带 `<data>/activity/activity.db`（键 `legacy_activity`），CLI 另传 `config.json` |
| 容量预检 | `preflight_capacity`（`backup_capacity.py`）：按 `page_count * page_size` 估算五个库大小，空间不足抛 `BackupCapacityError` |
| 目录 | `<backups>/<UTC 时间戳 YYYYmmddTHHMMSSZ>/`，`mkdir()` 不加 `exist_ok`，不覆盖旧备份 |
| 快照 | 每个库以 `mode=ro` 打开源连接，`sqlite3.Connection.backup()` 写到 `.tmp`，`fsync` 后 `replace` 为正式文件。这是 SQLite 在线备份 API，得到的是一致快照 |
| 校验 | 每个文件计算 sha256 与 size，写入 `manifest.json`（`created_at`、`files[]`，每项含 `database` 或 `file` 键、`name`、`sha256`、`size`） |
| 失败 | 任一步异常删除本次时间戳目录后重新抛出 |
| 恢复 | `restore(backup, dry_run=False)`：先逐个校验 sha256，再做容量预检，然后 copy 到 `.restore.tmp` 并 `replace` 覆盖目标。`dry_run=True` 只返回计划 |

调用点：`cli.py`（`backup` / `restore` 子命令）、`adapters/web/blueprints/backups.py`。项目约束要求部署前停机备份，代码本身不强制停机。

### 6.2 维护 `maintenance.py`

| 函数 | 作用 |
| --- | --- |
| `database_space(path)` | 只读统计：`file_bytes`、`page_size`、`page_count`、`freelist_pages`、`freelist_bytes`、`page_unused_bytes`（`dbstat`，不可用时为 0）、`reclaimable_bytes` |
| `available_bytes(path)` | 所在卷剩余空间 |
| `reclaim_space(path, *, headroom_factor=2.2, min_headroom_bytes=256MiB, free_bytes=None, require_backup_dir=None)` | 受保护的 `VACUUM`：文件不存在 → `missing`；无空闲页 → `no_free_pages`；要求备份目录但无 `*.zip` → `no_backup`；剩余空间 < max(256MiB, 2.2×文件大小) → `no_headroom`；否则在独立 autocommit 连接上执行 `VACUUM`（需先 `register_numeric_functions`，因为表达式索引会被重建），返回 `reclaimed` 与前后大小 |

触发条件：`features/maintenance/application.py` 的启动回执压缩流程（`compact_receipts`）——只有 `allow_reclaim=True` 且本次确实有回执被转换（`report.converted > 0`）时才调用 `reclaim_space`，并传入备份目录。

代码中**没有**找到 `PRAGMA integrity_check` 的调用（搜索 `integrity_check` 无业务命中），完整性校验目前只靠备份/恢复时的 sha256。

---

## 7. 审计与可观测性 `observability/audit.py`

`AuditLogger(database, clock=)`：

| 方法 | 说明 |
| --- | --- |
| `record(request_id, method, path, status, actor="", operation_id=None, job_id=None, user_scope=None, duration_ms=None)` | 在自己的 UoW 内 `CREATE TABLE IF NOT EXISTS web_audit`、按需 `ALTER TABLE ADD COLUMN` 补四个新列，然后插入一行。用于 Web/API 管理动作 |
| `list(limit=100)` | 表不存在返回 `[]`；否则按 `audit_id DESC` 返回，最多 1000 行 |

调用点：`adapters/web/app.py`（每个管理请求）、`blueprints/logs.py` 与 `blueprints/activity.py`（读取）。字段合并由 `observability.events.observation_fields` 完成。与 `operation_audit` 的区别：`web_audit` 记录 HTTP 层访问，`operation_audit` 记录业务操作结果。

---

## 8. 架构图

```mermaid
flowchart TB
    subgraph APP["应用层"]
        FEAT["features/*application.py"]
        COMPAT["compatibility/legacy_*"]
        WEB["adapters/web"]
        CLI["cli.py (migrate/backup/restore/reconcile)"]
    end

    subgraph REPO["仓储层"]
        REPOS["features/*/repository.py<br/>game_repositories.py (User/EconomyRepository)"]
        LEGACY["遗留单例<br/>XiuxianDateManage · TradeDataManager<br/>XIUXIAN_IMPART_BUFF · PlayerDataManager"]
        LEDGER["OperationLedger / OutboxStore<br/>CrossDatabaseCoordinator"]
        AUDIT["observability/audit.py AuditLogger"]
    end

    subgraph TX["事务层 uow.py"]
        UOW["DatabaseUnitOfWork<br/>BEGIN / BEGIN IMMEDIATE<br/>savepoint · attach_database"]
        AUOW["AttachedDatabaseUnitOfWork<br/>ATTACH player.db AS player_data"]
        SCOPE["connection_scope / Read·WriteConnectionOwner<br/>(空闲连接复用)"]
    end

    subgraph CONN["连接层 backend.py"]
        SC["SQLiteConnection / SQLiteCursor<br/>%s→? · ILIKE→LIKE · impart UPDATE 改写"]
        FN["connect / transaction / ensure_columns<br/>quote_ident · list_tables · table_info"]
        RO["readonly.py ReadOnlyQuery (mode=ro)"]
        NB["number_binding.bind_sqlite_param<br/>int64 溢出保护"]
    end

    subgraph MIG["迁移框架"]
        BM["plugin.py build_migrations()<br/>migrations_for_database()"]
        MR["migrations.py MigrationRunner<br/>→ schema_migrations"]
        GM["game_migrations.py run_core_migrations()<br/>→ xiuxian_schema_migrations"]
        FM["features/*/migrations.py<br/>(只提供 apply_* 函数)"]
        ATT["accessory_package/attached_migrations.py"]
        LC["bootstrap/lifecycle.py<br/>FILESYSTEM→DATABASE→MIGRATIONS→REPOSITORIES"]
    end

    subgraph OPS["运维"]
        BK["backup.py BackupService<br/>sqlite backup API + manifest.json"]
        MT["maintenance.py<br/>database_space / reclaim_space(VACUUM)"]
        RC["reconcile.py ReconcileService"]
        CACHE["cache/shared_read_cache.py<br/>shared_snapshot_key · dependency_databases"]
    end

    subgraph FILES["SQLite 文件 (data/xiuxian/)"]
        G[("xiuxian.db<br/>game_db")]
        P[("player.db<br/>player_db")]
        T[("trade.db<br/>trade_db")]
        I[("xiuxian_impart.db<br/>impart_db")]
        M[("message.db<br/>message_db")]
    end

    FEAT --> REPOS
    COMPAT --> LEGACY
    COMPAT --> AUOW
    WEB --> REPOS
    WEB --> AUDIT
    CLI --> BM
    CLI --> BK
    CLI --> RC

    REPOS --> UOW
    LEDGER --> UOW
    LEDGER --> RC
    AUDIT --> UOW
    LEGACY --> SC
    UOW --> SCOPE
    UOW --> FN
    UOW --> NB
    AUOW --> UOW
    SC --> NB
    SC --> FN
    RO --> G
    CACHE -. 缓存键含 inode .-> G

    LC --> BM
    BM --> FM
    BM --> MR
    MR --> UOW
    ATT --> AUOW
    LEGACY --> GM
    GM --> SC
    MT --> G
    BK --> G
    BK --> P
    BK --> T
    BK --> I
    BK --> M

    FN --> G
    FN --> P
    FN --> T
    FN --> I
    FN --> M
    AUOW -. ATTACH .-> P
```

---

## 附：本分册依赖的源码位置

| 主题 | 文件 |
| --- | --- |
| 路径 | `nonebot_plugin_xiuxian_2/paths.py` |
| 目录/后端/事务 | `infrastructure/database/catalog.py`、`backend.py`、`uow.py`、`attached_uow.py`、`readonly.py` |
| 迁移 | `infrastructure/database/migrations.py`、`game_migrations.py`、`plugin.py`（`build_migrations`、`migrations_for_database`、`ensure_migrations`）、`bootstrap/lifecycle.py` |
| 跨库/缓存 | `infrastructure/database/coordinator.py`、`reconcile.py`、`infrastructure/cache/shared_read_cache.py` |
| 公共表 | `ledger.py`、`economy.py`、`economy_operations.py`、`message_store.py`、`infrastructure/observability/audit.py` |
| 运维 | `backup.py`、`backup_capacity.py`、`maintenance.py`、`features/maintenance/application.py` |
