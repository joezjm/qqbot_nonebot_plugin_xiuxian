# MySQL 建表语句生成方案

> 目标：生成经过结构核验和隔离实例导入验证的 MySQL 8.0.36+ 建表脚本，库、表、字段三级注释齐备。
> **当前状态（2026-12-06）：建表脚本已在隔离的 MySQL 8.0.46 实例上整库导入验证通过**（`import-record.md`：首次导入、重复导入、逐库表数比对均通过）。这只证明结构能被目标版本接受，**不代表可以迁移数据**：列长度未经线上数据核对，`back` 仍无主键，请求路径建表与 SQL 方言改写尚未进行。
> 本目录下方的第 1–11 节是 12 月 4 日的早期方案记录，其中的表数、库名（`activity_data`、`guishi_trade_data` 已确认为误设）和“完成”标记已过时，以本节和 `review.md` 为准。
> 产物目录：`docs-bk/database-info/mysql-db/`

### 当前产物与验证入口

| 文件 | 说明 |
|---|---|
| `00-create-schemas.sql` | 建 5 个库（`utf8mb4_bin`），不建账号 |
| `10`~`50-*.sql` | 556 张表：主库 445、玩家库 89、交易库 11、传承库 7、消息库 4 |
| `90-indexes.sql` | 普通索引（目标库内唯一命名） |
| `60-legacy-activity.sql` | 旧活动库，**默认不导入**，仅作迁移来源说明 |
| `95-triggers.sql` | 触发器原文与改写提示，未启用 |
| `99-verify.sql` | 导入后的自检查询 |
| `import-record.md` / `step0-record*.md` | 8.0.46 上的导入验证与技术假设复验记录 |
| `review.md` | 自动生成的复核清单（含未生成的 CHECK、被跳过的项） |

重新生成并校验：`python tools/run.py`（提取 → 文档注释 → 配置列 → 转换 → 语法校验）。
整库导入验证：`python scripts/sqlite_to_mysql/import_verify.py --socket <隔离实例> --client <mysql> --i-am-a-throwaway-instance --out import-record.md`。该脚本会先删除 5 个业务库，只能对临时实例使用。
> 最新设计评估：[MySQL 数据库设计重新评估与优化方案](../07-schema-consolidation.md)。
> 关联方案：`../06-mysql-migration-plan.md`（迁移路线）、`../01-core.md` ~ `../05-legacy-compat.md`（表/字段人工说明）

---

## 1. 实测基线（2026-12-04，源码扫描结果）

| 指标 | 数值 |
| --- | ---: |
| 扫描 Python 文件 | 1,905（语法错误 0） |
| `CREATE TABLE` 提取 | **985** |
| `ALTER TABLE ... ADD COLUMN` | **346** |
| `CREATE [UNIQUE] INDEX` | **98** |
| `CREATE TRIGGER` | 2 |
| 去重后表名 | **570** |
| 未分类（动态拼接） | 42 |
| 迁移版本注册 | 297 |

- 重复定义最严重：`player_data.statistics` 100 处、`game_event_state` 类表 32 处、`economy_log` 25 处。

这决定了核心策略：**不能逐条翻译 DDL，必须先把同一张表的多处定义合并成一份最终形态。**

---

## 2. 库（schema）划分

### 2.1 五个主库（`DatabaseCatalog.KEYS`）

| schema | 原 SQLite 文件 | 表数（文档口径） | 用途 |
| --- | --- | ---: | --- |
| `game_data` | `xiuxian.db` | 403 | 主游戏库：玩家主表、宗门、背包、副本、战斗、经济 |
| `player_data` | `player.db` | 86 | 玩家个人数据：伙伴、命格、统计宽表、天赋 |
| `trade_data` | `trade.db` | 11 | 交易：挂单、成交、拍卖 |
| `impart_data` | `xiuxian_impart.db` | 8 | 传承/虚神界 |
| `message_data` | `message.db` | 2 | 消息归档 |

### 2.2 三个运行时 ATTACH 库（外部文件，非 `DatabaseCatalog` 成员）

代码通过 `ATTACH DATABASE ... AS <alias>` 引用，别名与表名已确认：

| 别名 | 表 | 说明 |
| --- | --- | --- |
| `activity` | `activity_boss_damage` / `activity_boss_fight_log` / `activity_boss_milestone` / `activity_boss_state` | 活动库（独立文件） |
| `guishi_trade` | `guishi_info` / `guishi_order_create_operations` | 鬼市交易库 |
| `legacy_trade` | 旧版交易库 | 仅兼容层引用 |

**处理方式**：单独生成 `activity_data`、`guishi_trade_data` 两个 schema，标记为**可选**（`-- with-optional`），因为它们的文件路径由部署配置决定，不属于 5 个主库。`legacy_trade` 未发现自有 DDL，不生成。

### 2.3 `player_data` 前缀的 19 张表

代码中存在 `CREATE TABLE IF NOT EXISTS player_data.xxx` 的写法，这 19 张表**强制归入 `player_data`**，不受版本白名单影响：

```
accessory_package_operations  attached_schema_migrations  boss  boss_limit
impart_pk_daily  impart_pk_state  mentor_applications  mix_elixir_info
natal_treasure  partner_two_exp_usage  past_life  player_accessory
statistics  tianti_info  unseal_data  world_boss_state  xiangyuan_limit
xiuxian_tasks
```

注意 `boss`、`statistics`、`tianti_info`、`world_boss_state` 在 `game_data` 里**也有**同名表。MySQL 下它们会变成两个 schema 里的同名表，跨库查询需显式限定——这一点在 SQL 文件里加注释警示。

---

## 3. 表归属判定算法

按**优先级从上到下**，命中即停：

| 优先级 | 规则 | 覆盖量 |
| ---: | --- | ---: |
| 1 | DDL 中显式带 schema 前缀（`player_data.` / `activity.` / `guishi_trade.`） | 26 |
| 2 | 所在 `apply_*` 函数对应的 migration version ∈ `_PLAYER_DATABASE_MIGRATION_VERSIONS` | — |
| 3 | 同上，∈ `_TRADE_DATABASE_MIGRATION_VERSIONS` | — |
| 4 | 同上，∈ `_IMPART_DATABASE_MIGRATION_VERSIONS` | — |
| 5 | 同上，∈ `_MESSAGE_DATABASE_MIGRATION_VERSIONS` | — |
| 6 | 兜底 → `game_data` | — |

`version → apply_* 函数` 的映射从 `plugin.py::build_migrations()` 的 `Migration("ver", "name", apply_fn)` 静态解析；五组白名单从同文件的 `frozenset({...})` 解析。

**注意**：`platform.001` 在 5 个库都执行（`operation_ledger` / `operation_audit` / `domain_outbox` / `schema_migrations`）。这 4 张表要在**每个 schema 各建一份**，不是只建一次。这解释了为什么文档说「5 个库均有」。

---

## 4. 同一张表多处定义的合并规则

| 合并项 | 规则 |
| --- | --- |
| 字段集合 | 取**并集**；按 migration version 排序后，后出现的定义优先（`ADD COLUMN` 覆盖同名建表列） |
| 字段类型 | 冲突时取「更宽」类型（`TEXT` > `BIGINT` > `INTEGER`），并写入 `review.md` 待人工确认 |
| 主键 | 任一定义声明了就保留；多个不兼容主键写入 `review.md` |
| 索引 | 合并去重（同表同列同唯一性只保留一条） |
| 默认值 | 后定义优先；`DEFAULT 0` 与 `DEFAULT '{}'` 冲突时保留后者并标记 |
| 注释 | 取文档说明；无文档则按字段名规则生成 |

**为什么必须排序**：`statistics` 表由 `base.005` 建基础列，`buff.003`~`buff.017` 用 `ALTER TABLE statistics ADD COLUMN "双修次数" INTEGER DEFAULT 0` 逐列追加。不按版本排序就无法知道最终形态。

版本排序键：`(领域前缀, 序号)`，例如 `buff.017` > `buff.003`；`legacy.*` 前缀按字典序排在最后。

---

## 5. 类型映射（SQLite → MySQL）

| SQLite 声明 | MySQL | 说明 |
| --- | --- | --- |
| `INTEGER` | `BIGINT` | 一律 BIGINT，避免后续改表；`AUTOINCREMENT` → `AUTO_INCREMENT` |
| `INTEGER PRIMARY KEY AUTOINCREMENT` | `BIGINT NOT NULL AUTO_INCREMENT` + `PRIMARY KEY` | |
| `TEXT`（普通列） | `TEXT` | 保底 65,535 字节，避免长 JSON 被截断 |
| `TEXT`（参与主键/唯一键/索引） | `VARCHAR(191)` | utf8mb4 下 191×4=764 字节，安全低于 InnoDB 3072 字节前缀上限；超长写入 `review.md` |
| `TEXT`（列名含 `payload`/`result`/`json`/`items`/`snapshot`/`state`） | `JSON` | 便于后续 `JSON_EXTRACT`；若历史数据可能非 JSON，保留 `TEXT` 并在 `review.md` 标注 |
| `TEXT`（`OVERFLOW_NUM_FIELDS` 命中列） | `DECIMAL(65,0)` | 见 `../06-mysql-migration-plan.md` §4.1 |
| `REAL` / `FLOAT` / `DOUBLE` | `DOUBLE` | |
| `TIMESTAMP` | `DATETIME(6)` | 避开 2038 与隐式时区转换 |
| `BLOB` | `BLOB` | |
| `NUMERIC` / `DECIMAL` | `DECIMAL(65,0)` | |
| `DEFAULT CURRENT_TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP(6)` | |
| `COLLATE xiuxian_integer` | 删除 | MySQL 无自定义 collation，见 §7 |

DDL 附加处理：

- `CREATE TABLE IF NOT EXISTS` → `CREATE TABLE IF NOT EXISTS`（保留幂等）
- `WITHOUT ROWID` → 删除
- 中文列名（如 `"双修次数"`）→ 反引号包裹 `` `双修次数` ``
- `CHECK (...)` → 保留（MySQL 8.0.16+ 原生支持），表达式里的 `||` 改为 `CONCAT`（**需人工复核，见 §7**）
- 触发器 3 个 → 改为 `CREATE TRIGGER ... FOR EACH ROW` 并在 `review.md` 单列

---

## 6. 注释策略（三级）

MySQL 的注释能力：schema 只能靠 `CREATE DATABASE` 前的 SQL 注释；表有 `COMMENT=`；字段有 `COMMENT`。

| 级别 | 载体 | 来源 | 覆盖率 |
| --- | --- | --- | --- |
| 库 | `-- ==== schema: game_data ====` 块注释 + `CREATE DATABASE ... ` 前说明 | `catalog.py` + 本方案 §2 | 100% |
| 表 | `COMMENT='...'` | ① `01~05.md` 概览表「用途」列；② migration 名（如 `activity_reward_operations`）；③ 领域目录名 | 文档覆盖约 130 张表的详解，概览表覆盖 713 行（含跨库重复） |
| 字段 | `COMMENT '...'` | ① `01~05.md` 字段表；② 字段名语义规则；③ 无信息则 `TODO` | 文档实测 1,958 个字段有说明 |

### 6.1 注释分级标记

每条注释带来源标记，便于人工补齐：

| 标记 | 含义 | 示例 |
| --- | --- | --- |
| 无标记 | 来自人工文档，可信 | `COMMENT '已领取人数'` |
| `[auto]` | 由字段名+类型规则生成，需复核 | `COMMENT '[auto] 创建时间（CURRENT_TIMESTAMP 默认值推断）'` |
| `[TODO]` | 无任何信息 | `COMMENT '[TODO] 待补充'` |

**为什么不做成 100% 人工注释**：文档实测只详解了约 130 张表 / 1,958 个字段，而实际有 539 张表。硬凑会导致大量编造的注释，比 `[TODO]` 更危险。分级标记让缺口可量化、可追踪。

### 6.2 字段名规则（`[auto]` 生成逻辑）

| 字段名模式 | 注释模板 |
| --- | --- |
| `id` | 主键 |
| `*_id` | `{前缀中文} 标识` |
| `user_id` | 玩家 QQ 号 |
| `group_id` | 群号 |
| `created_at` / `create_time` | 创建时间 |
| `updated_at` / `update_time` | 更新时间 |
| `operation_id` | 操作幂等键 |
| `payload` | 请求快照（JSON） |
| `result_json` | 业务结果快照（JSON） |
| `status` | 状态 |
| `count` / `*_count` | 计数 |
| `amount` / `stone` / `*_stone` | 灵石数量 |
| `level` / `*_level` | 等级 |
| `exp` / `*_exp` | 经验值 |
| `is_*` / `has_*` | 布尔标记 |
| 中文列名 | 原名即说明 |

---

## 7. 必须人工介入的点（会在 `review.md` 全量列出）

| # | 问题 | 量级 | 处理 |
| --- | ---: | ---: | --- |
| 1 | 被重复定义的表，类型/主键/默认值冲突 | 290 张表 | 合并后差异列全部列出 |
| 2 | `TEXT` 参与索引且长度可能 >191 | 107 处索引 | 列出候选，人工定长度 |
| 3 | 中文列名 | 见 `statistics` 等宽表 | 反引号已处理，列出清单供确认排序规则 |
| 4 | `CHECK` 表达式含 `||` 拼接 | 22 处 | MySQL 需 `CONCAT`，逐条列出 |
| 5 | 动态表名（f-string 拼前缀） | 18 处 | 列出展开结果；无法静态求值的标记跳过 |
| 6 | 触发器 | 3 个 | 单独文件 `95-triggers.sql` |
| 7 | 无主键表 | 待统计 | 建议补 `id BIGINT AUTO_INCREMENT`，列出清单 |

---

## 8. 产物结构

```
docs-bk/database-info/mysql-db/
├── README.md                 # 本方案
├── 00-create-schemas.sql     # 5 个主库 + 可选库 + 3 个账号
├── 10-game_data.sql          # 403 张表
├── 20-player_data.sql        # 86 张表
├── 30-trade_data.sql         # 11 张表
├── 40-impart_data.sql        # 8 张表
├── 50-message_data.sql       # 2 张表
├── 60-optional-activity_data.sql      # 4 张表（可选）
├── 65-optional-guishi_trade_data.sql  # 2 张表（可选）
├── 90-indexes.sql            # 107 条索引，按 schema 分组
├── 95-triggers.sql           # 3 个触发器
├── 99-verify.sql             # 导入后自检：表数、字段数、注释缺失数
├── review.md                 # 人工复核清单（自动生成）
└── tools/
    ├── extract.py            # AST 提取 DDL / ALTER / INDEX / 归属
    ├── docs.py               # 解析 01~05.md 的表/字段说明
    ├── convert.py            # 合并 + SQLite → MySQL 转换 + 输出
    ├── verify.py             # sqlglot MySQL 语法校验
    └── run.py                # 一键重跑（extract → docs → convert → verify）
```

### 导入方式

```bash
mysql -u root -p < 00-create-schemas.sql
mysql -u xiuxian_migrate -p -h 127.0.0.1 < 10-game_data.sql
mysql -u xiuxian_migrate -p -h 127.0.0.1 < 20-player_data.sql
mysql -u xiuxian_migrate -p -h 127.0.0.1 < 30-trade_data.sql
mysql -u xiuxian_migrate -p -h 127.0.0.1 < 40-impart_data.sql
mysql -u xiuxian_migrate -p -h 127.0.0.1 < 50-message_data.sql
mysql -u xiuxian_migrate -p -h 127.0.0.1 < 90-indexes.sql
mysql -u xiuxian_migrate -p -h 127.0.0.1 < 95-triggers.sql
mysql -u xiuxian_migrate -p -h 127.0.0.1 < 99-verify.sql
```

每个 `.sql` 顶部带 `SET NAMES utf8mb4;` 与 `USE <schema>;`，可独立执行。

---

## 9. 验证方案

| 层级 | 手段 | 通过标准 |
| --- | --- | --- |
| 语法 | `sqlglot` 以 `dialect="mysql"` 解析每个 `.sql` | 0 parse error |
| 结构 | 生成器自检：每个 SQLite 表 → MySQL 表一一对应 | 539 张全覆盖，无遗漏 |
| 注释 | `99-verify.sql` 查 `information_schema` | 表注释缺失 0；字段注释缺失仅允许 `[TODO]` |
| 幂等 | 同一 `.sql` 连跑两次 | 无报错（全部 `IF NOT EXISTS`） |
| 真实导入 | 隔离副本上 `mysql:8.0.36` 容器执行 | 全部文件 exit 0 |

**不在本方案的验证范围**：数据迁移（`INSERT`）与业务回归，属于 `06-mysql-migration-plan.md` 的 P1~P4。

---

## 10. 交付状态（已完成）

| 步骤 | 产物 | 状态 |
| --- | --- | --- |
| S1 | `tools/extract.py` → `_build/ddl.json` | 完成 |
| S2 | `tools/docs.py` → `_build/docs.json` | 完成 |
| S2b | `tools/config_columns.py` → `_build/config_columns.json`（5 张核心表的配置驱动列，76 列） | 完成 |
| S3 | `tools/convert.py` → `review.md` | 完成 |
| S4 | `00~99` 全部 `.sql` | 完成 |
| S5 | `tools/verify.py`：1,213 条语句，0 语法错误 | 完成 |

一键重跑：`python docs-bk/database-info/mysql-db/tools/run.py`

### 10.1 生成结果

| schema | 表数 |
| --- | ---: |
| game_data | 486 |
| player_data | 51 |
| trade_data | 7 |
| impart_data | 6 |
| message_data | 4 |
| activity_data（可选） | 4 |
| guishi_trade_data（可选） | 2 |
| **合计** | **561** |

- 字段总数：**3,291**
- 注释来自人工文档：**2,030（61.7%）**
- 注释由规则生成 `[auto]`：**1,261（38.3%）**
- 注释缺失 `[TODO]`：**0**
- 索引：**97**
- 触发器（需手工改写）：**2**

### 10.2 已知限制（见 `review.md`）

| 限制 | 量级 | 影响 |
| --- | ---: | --- |
| 兼容层动态拼接的 `ALTER TABLE ADD COLUMN` 无法静态求值 | 137 条 | 多为 `ensure_columns` 兜底，目标列通常已在建表语句中；逐条列于 `review.md` §5 |
| SQLite 表达式索引（`CAST(...)` / `COLLATE xiuxian_integer`） | 1 条 | MySQL 函数索引需 `((expr))` 写法，已跳过并在 `review.md` §7 标注 |
| 列为运行时配置动态生成（如 `BuffInfo` 的 `sql_buff`） | 2 张表 | 已跳过，不入 SQL；需按配置枚举后手工补 |
| 无主键表 | 2 张 | InnoDB 会用隐藏聚簇索引，`rowid` 语义丢失，见 `review.md` §2 |
| 多列合并的文档注释共享同一说明 | 部分 | 如 `sect_id` / `sect_position` 同注「宗门与职位」，语义正确但不够细 |

---

## 11. 明确不做的事

- 不生成 `INSERT` 数据语句（数据迁移走 P4 的 `copy_data.py`）
- 不生成用户、权限授予之外的业务逻辑（触发器只做原 3 个的等价转换）
- 不改源码里的 SQLite DDL（生成器只读）
- 不追求 100% 人工注释，缺口用 `[auto]` / `[TODO]` 显式标记
