# 数据库选型与 MySQL / PostgreSQL 迁移方案

> 日期：2026-11-30；源码基线：`v1.3.24` / `fe8a8f54`。
> 将问题中的“postsql”按 **PostgreSQL**理解。本文是技术方案，不是已完成的数据库适配或迁移。
> 本次只读源码、测试和官方文档，未连接/创建新数据库，未读取真实玩家数据库、凭据或最大余额，未修改业务代码、运行配置和部署副本，未执行迁移、测试、提交或推送。

## 1. 结论与改动清单

### 1.1 现在用的是什么

**当前实际选型是 Python 标准库 `sqlite3`＋多个 SQLite 文件＋大量直接 SQL，并不是 MySQL、PostgreSQL，也不是完整 ORM。**

主要证据：

- `DatabaseUnitOfWork`明确是 SQLite 事务封装，直接使用 `sqlite3.connect`、`sqlite3.Row`、`PRAGMA`和 `BEGIN IMMEDIATE`。
- `xiuxian/xiuxian_utils/db_backend.py`中的 `get_database_backend()`、初始化和实际连接都固定为 SQLite。
- `DatabaseCatalog`定义文件路径和所有权，不是可以通过 DSN 切换的多后端路由。
- 现有 `%s`、`ILIKE`、`FOR UPDATE SKIP LOCKED`等片段被兼容层改写为 SQLite 语义；这不能证明项目已经支持 PostgreSQL。
- 当前依赖清单没有安装 PostgreSQL/MySQL 驱动或 SQLAlchemy。历史文件名、注释和方法名中的 mysql 也不能作为后端支持证据。

| 逻辑所有者 | 默认文件 | 职责概览 |
|---|---|---|
| `game_db` | `xiuxian.db` | 主角色、修为、灵石、背包及对应账本、回执和事件 |
| `player_db` | `player.db` | 扩展玩家状态及部分统计、称号、饰品等 |
| `trade_db` | `trade.db` | 交易、拍卖相关状态 |
| `impart_db` | `xiuxian_impart.db` | 传承、结晶及对应操作 |
| `message_db` | `message.db` | 消息记录相关数据 |

这五个是 Catalog 的核心库，**不是完整数据资产清单**。旧活动配置还使用 `activity/activity.db`，Web 与备份代码保留额外文件入口；部署自定义目录、其他 `.db`、配置 JSON、资源、凭据和缓存必须单独盘点。活动配置库位置由实际路径解析确定，不应凭“data”字样猜绝对位置。

数据目录默认来自进程工作目录下的 `data/xiuxian/`，也可由 `xiuxian_data_dir`或 `XIUXIAN_DATA_DIR`指定。本机当前运行的是仓库外的 `xiuxian-local`副本，不会自动跟随仓库修改。

### 1.2 是否有必要迁移

| 场景 | 建议 |
|---|---|
| 单机、低并发、自用或小群，运维资源有限 | 可以继续 SQLite，先完善数值与事务边界，避免仅为“换技术”迁移 |
| 多实例共享数据、写并发增加、希望统一备份与可观测性 | 适合评估服务器数据库；优先 PostgreSQL |
| 团队已有 MySQL 运维平台和明确约束 | MySQL 可行，但必须先解决超大整数精度和 SQL 方言问题 |
| 只是想把 `.db`导入 GUI 工具查看 | 不需要迁移游戏运行后端；导入后的可查看不等于应用可运行 |

**推荐第一阶段实现 SQLite＋PostgreSQL 两条受控路径，MySQL作为备选方案，不同时一次性实现三个完整后端。**是否真正切换，取决于需求、隔离演练、数据质量和授权，不由本文自动决定。

### 1.3 迁移不是改一个连接字符串

主要改动包括：

1. 新增后端配置、连接工厂、方言及错误分类，保留 SQLite 默认行为。
2. 统一新 UoW 和旧 DAO/Web/维护入口，消除服务器模式下绕行本地 `.db`。
3. 改写业务 SQL、元数据查询、数值辅助、索引和运行期 DDL。
4. 将强一致跨所有者操作映射为同一目标连接事务；保留原有异步补偿语义。
5. 新增目标库结构迁移、数据转换、清单校验及恢复方案。
6. 替换 SQLite 文件级备份/恢复、缓存身份、健康检查与运维入口。
7. 增加后端合约、真实隔离数据库集成测试、数值/并发/幂等/回滚测试。

核心文件范围：`paths.py`、`plugin.py`、`infrastructure/database/`、`core/numeric.py`、旧 `db_backend.py`、`xiuxian2_handle.py`、`player_data_manager.py`、各 `features/*/repository.py`和迁移、Web 数据库操作、备份/恢复与相关测试。它是**持久化基础设施级变更**，不是仅修改一条指令。

对外计划新增 RPC 为0；已有指令名称和参数原则上不变。影响所有使用被适配仓储的指令、Web端点、后台任务及维护命令，准确受影响数量需实现前形成调用清单，不能把全量678个指令入口都直接算成数据库写接口。

## 2. 目标架构与接口调用分析

### 2.1 现有访问边界

当前同时存在：

- 新 `DatabaseUnitOfWork`、只读查询和连接 owner。
- `AttachedDatabaseUnitOfWork`的跨文件连接事务。
- `CrossDatabaseCoordinator`的逐库提交和 `needs_reconcile`恢复。
- 旧 `db_backend`短连接及事务接口。
- `XiuxianDateManage`、`PlayerDataManager`等持久连接、锁及独立缓存。
- Web、消息、宠物、备份和恢复代码的额外数据库访问。

**只改 Catalog 或 UoW 会漏掉旧路径。**尤其旧 DAO 仍可持有原连接、自行提交、自动创建表/补列；必须把这些行为纳入后端合约和切换封锁。

### 2.2 PostgreSQL 推荐布局

使用**一个 PostgreSQL database，例如 `xiuxian`，内部按所有权划 schema**：

| 当前所有者 | 目标命名空间 |
|---|---|
| `game_db` | `game` |
| `player_db` | `player` |
| `trade_db` | `trade` |
| `impart_db` | `impart` |
| `message_db` | `message` |
| 已确认需要保留的旧活动配置 | 独立 `legacy_activity` schema，或经过评审的配置迁移 |

- 同名表在不同 schema 中不会冲突，保留原有 owner 语义。
- 一次强一致动作的资产、回执和对应跨 schema 状态用**同一连接、同一事务**写入。
- 不要将五个 SQLite 文件机械映射成五个 PostgreSQL database；普通连接只访问建立连接时指定的 database，不能照搬 `ATTACH`。
- 用经过白名单映射的限定表名，避免任意动态 schema。固定安全 `search_path`，连接池归还时重置会话状态；不信任用户可创建对象的 schema。
- 对原 `player_data`等 SQLite alias 建显式 owner 映射，不靠全局字符串替换猜表归属。

### 2.3 MySQL 备选布局

优先在同一 MySQL 实例内使用**一个 database＋所有者表名前缀**；同实例多个 database 也可评估，但所有强一致表必须为 InnoDB，并通过同一连接事务操作。

MySQL 的 schema 与 database 基本同义，不是 PostgreSQL 的单库多 schema。原逻辑名可映射为 `game_*`、`player_*`等表前缀，不要在业务代码中到处硬编码。

不推荐跨实例拆分资产、背包、成功回执和 outbox，也不把 XA 或自建分布式事务作为第一阶段前提。若必须跨实例，需要独立评审最终一致性、幂等投影、失败补偿和对账。

### 2.4 连接和查询技术方案

**建议使用 SQLAlchemy 2.x Core/Engine 作为新服务器后端的参数绑定、连接池和基础方言边界，PostgreSQL 驱动选 Psycopg 3。**这不是要求将全部领域改成 ORM，也不意味着旧原始 SQL 会自动适配。

- SQLite现有实现先保留，经合约测试逐步纳入一致接口；目标驱动与依赖版本在实现时锁定，本次未安装。
- 当前大量仓储为同步函数，第一阶段保留同步事务，通过有界线程执行边界调用；不要同时全量改为 async ORM。
- async handler 内整个事务应在同一工作线程完成，不把一个连接拆到多个线程或并发任务。
- 新查询采用 Core 表达式或受控命名参数；旧 SQL逐条归属和改写。禁止全局 `?`→`%s`文本替换破坏字符串、注释、JSON操作符或参数计数。
- 统一返回字段映射、精确整数、NULL、行数语义和领域错误，不将原始驱动异常直接暴露到玩家回复。
- 配置中的数据库地址和凭据仅在进程初始化时读取并脱敏，不能通过 Web 任意指定外部 DSN。

以下接口名为**建议的合约概念，尚未实现**；实现应复用现有层次，不为未来可能性创建大量空抽象。

### 2.5 接口清单与运行约束

QPS均为设计假设，不是当前实测：单实例初期按1～10条业务请求/秒、每请求若干 SQL 估算。准确预算需用同 fixture 与真实负载观测调整。接口超时纳入 caller 总预算，不能逐项相加超出预算。

| 接口/调用单元 | 类型及链路 | 调用方式 | 超时建议 | 缓存/合并 | 失败策略 |
|---|---|---|---|---|---|
| `DatabaseRuntime.open_session` | 关键：handler → 应用 → 连接池 → 数据库 | 事务内串行获取；无依赖的独立只读请求可并行 | 池等待0.5秒；建连2秒，合计纳入5秒请求预算 | 不缓存会话、不做写 singleflight | 拒绝新操作，记录池耗尽/连接失败；不能回退SQLite继续写 |
| `ReadRepository.query` | 资产读取关键；榜单展示可非关键 | 同事务读取串行；跨独立连接无数据依赖读可有界并行 | 单次普通查询1～2秒 | 强一致资产不缓存；非关键榜单可1～3秒TTL＋版本失效/读singleflight | 资产查询失败返回固定安全错误；榜单可返回标识过期的旧结果或暂无数据＋Warn |
| `SettlementRepository.settle` | 关键：请求身份 → 行锁/CAS → 资产＋业务回执＋outbox → commit | 必须同连接串行，不能并行分拆扣费和回执 | 单次锁等待0.3～0.5秒；事务目标3秒；caller总预算5秒 | 不缓存资产判定，不做写singleflight | 失败整事务/完整保存点回滚；提交不明先查回执 |
| `OutboxWorker.claim_and_apply` | 主奖励已提交后的恢复链；部分效果非关键但必须可恢复 | 按依赖串行，有界批量；外部发送在主资产事务外 | 单批DB事务1～2秒；外部调用独立1～3秒 | 不把outbox当TTL缓存；以event_id幂等 | 保留pending/dead及重试状态，记录告警，不重发主奖励 |
| `MigrationRunner.apply` | 发布关键：维护互斥 → 目标DDL → 回填 → 校验 | 单写者；按迁移依赖串行 | 单步和总窗口可配置，实施前实测；不得无限等待 | schema元数据可按迁移版本短缓存，运行账本不缓存 | 停止发布；按后端DDL语义恢复，不宣称MySQL所有DDL可回滚 |
| `TransferAndValidate.run` | 切换关键：冻结源 → staging导出/导入 → 清单对账 | 各owner可有界并行读取冻结副本；有依赖导入串行 | 批次、总时长和磁盘预算由演练决定 | 分批断点可恢复，清单版本化，不缓存玩家资产 | 保留原备份和异常清单，校验不通过不开放写入 |

数据库 schema/元数据是非关键缓存候选；不存在的只读对象可短TTL负缓存，TTL加抖动并按迁移版本失效。写资产、成功回执和幂等冲突不应缓存或合并。跨事务共享连接不能作为性能优化。

### 2.6 SQL与驱动差异必须逐项处理

| 现有 SQLite 特性 | PostgreSQL / MySQL 的处理 |
|---|---|
| `?`、兼容 `%s`、`sqlite3.Row` | 参数绑定与结果映射统一；不能直接传原SQLite BLOB到NUMERIC列 |
| `PRAGMA`、`sqlite_master`、`table_info` | 使用目标元数据与后端schema inspector；只读检查不得偷偷建表 |
| `BEGIN IMMEDIATE`、进程RLock | 行锁、条件更新、唯一约束；进程锁不能保证多实例一致性 |
| `ATTACH/DETACH` | PostgreSQL同库schema、MySQL同实例表映射；共享一个UoW连接 |
| `INSERT OR IGNORE/REPLACE`、`ON CONFLICT` | 明确冲突对象与语义；PG upsert与MySQL duplicate-key单独实现，不能用replace隐式删插回执 |
| `rowid`、`AUTOINCREMENT` | 显式持久主键/identity，保存旧rowid语义和数据映射；导入后校准sequence或AUTO_INCREMENT |
| UDF、`xiuxian_integer`、表达式索引 | 重建精确数值、比较、汇总、排序及索引，不靠词法改写保留语义 |
| JSON/TEXT、`json_valid/extract` | 原payload/result_json优先保留TEXT以稳定历史身份；需要JSON索引时增加投影，不重写原文/hash |
| `strftime`、TEXT时间、NULL排序 | 业务日期/时区显式保持；NULL顺序、同分规则和时间解析做合约测试 |
| 隐式类型转换、宽松GROUP BY、LIKE | 目标严格类型与分组规则逐条校验；大小写、Unicode和NULL行为不能无意改变 |
| UPDATE的`rowcount` | 测试匹配行数/实际修改行数及no-op；MySQL连接选项差异不能被误判为资产冲突 |
| 运行期自动建表/补列 | 移到维护迁移；业务运行账号无DDL权限，缺结构应停止就绪而非隐式创建 |

MySQL常见DDL会隐式提交，atomic DDL不等于用户可用 `ROLLBACK`撤销整个迁移。PostgreSQL可事务化的DDL也有例外，例如并发建索引需独立编排。索引、触发器、表权限和迁移历史必须一起验证。

## 3. 数据、事务风险与降级

### 3.1 最大阻塞项：超大整数与历史精度

**不能统一使用 BIGINT，也不能认为 MySQL `DECIMAL(65,0)`已兼容项目全部数值。**

目前 `core/numeric.py`的实际契约是：

- int64范围内以精确 SQLite INTEGER存储。
- 超出范围，默认绑定十进制字符串；若原列有 INTEGER/NUMERIC affinity，SQLite可能转成REAL并舍入低位。
- 使用 `exact=True`或 `xiuxian_int_store`的路径，将超范围整数保存为ASCII十进制BLOB，避免 affinity 转换。
- 传承结晶使用 `stone_num_exact TEXT`及 `stone_num_precision_state`作为精确权威，旧 `stone_num`不能简单覆盖shadow。
- 宽松 `as_int_like`与严格资产读取不同：科学计数法/小数的兼容行为必须按字段定义；非法值不能在迁移中统一归零。
- 严格读取对历史REAL的 `abs(value) >= 2**53`拒绝精确性认定，边界本身也可能已经丢失相邻整数。

测试中出现 `10**120 + 7`的修为、负的 `10**95 + 11`灵石、`10**80 + 1`结晶/战力相关计算。**这些是源码测试覆盖，不是实测玩家余额，也不能证明所有写路径都已精确。**但已经足以排除“全改BIGINT”以及无条件使用65位DECIMAL的方案。

### 3.2 目标数值策略

| 目标 | 建议 | 边界与代价 |
|---|---|---|
| PostgreSQL | 大资产/累计量采用无typmod `NUMERIC`，驱动使用Decimal或整数十进制文本；应用读回确认有限且为整数后转Python int | 不经过float；额外整数/有限值校验。无typmod不是无限大，官方整数部分上限131072位；索引也有尺寸限制 |
| MySQL，明确限制数值 | 在业务授权、所有存量/增量/累计范围验证后才用 `DECIMAL(65,0)` | 这是新增上限，不是无损兼容；120位测试必须重新评审，不能静默截断或封顶 |
| MySQL，需要保留超65位 | 规范十进制TEXT＋数值排序键；在行锁/版本校验事务内用Python int算术，原文和排序键同事务更新 | SQL加减/汇总和榜单需改写；完整排序键及索引长度需验证，前缀索引不保证精确顺序；不是低成本路径 |

PostgreSQL显式 `NUMERIC(p,0)`会先舍入输入，不会天然拒绝小数；无typmod又允许小数、NaN和Infinity。必须显式校验，不能靠类型名宣称整数安全。

IDs保留原文本身份和大小写/空格语义，不为了数据库方便全部改为整数。MySQL默认不区分大小写或PAD规则可能把不同 `operation_id`合并；应评估二进制/精确比较及键长度。若使用哈希辅助索引，必须验证完整原键，不能仅靠哈希认定幂等相同。

战力等倍率计算另有舍入契约：现有测试兼容SQLite小数运算舍入及原二进制倍率的整数比算法。迁移存储不能顺手改成全新Decimal算法，让同一玩家战力发生无授权变化。

### 3.3 历史失精度数据怎么处理

先从冻结副本按列导出原存储类型和值：INTEGER、TEXT、BLOB、REAL、NULL，保留精度状态和来源。

- 可证明精确的值按规范整数转入目标。
- 精确资产字段上的失精度REAL、非法值，进入受控异常清单并保留拒绝契约；没有权威恢复证据不得开放相关资产操作。
- 已有宽松兼容字段可按明确审核过的历史语义迁移，但需标识精度来源，不能宣称恢复了丢失低位。
- 不自动使用某条历史回执覆盖当前余额：回执可能早于后续消费，必须有完整链路/守恒对账依据。
- 不把所有负值都拒绝：流水delta、历史余额及不同功能有各自规则，非负约束必须逐字段评审。

如目标选择为历史异常加精度状态或隔离表，DDL和拒绝行为也属于本次方案，不可私下清零、合并或删记录。

### 3.4 原子性、幂等与恢复

当前有两种不同模式：

1. 同一SQLite连接ATTACH多个文件，通常异常可回滚；**WAL多文件在主机崩溃提交时不保证整体原子性**。
2. `CrossDatabaseCoordinator`先写主ledger/outbox，再逐库提交；失败留 `needs_reconcile`，不是分布式ACID。

迁移后对真正要求强一致的动作，将资产、成功业务回执、审计和主outbox放到同一目标事务。跨schema并不自动解决代码里分别开连接/分别commit的问题，repository要显式共享UoW。

对于原来提交后执行的任务/统计/通知，不强行改成把所有外部操作放进资产事务；继续使用event_id幂等、失败重试与对账。迁移 `pending/sent/dead`、attempts、next_retry、历史回执和批次进度，不能清空“已发送事件”腾空间。

幂等约束至少保持现有完整业务键，例如 `(operation_id, action)`或功能回执唯一键。处理同请求重放、同号异payload冲突、提交时断线和迟到事件；历史payload hash算法与原文保持，不能因转成JSONB/JSON重排而改变身份判断。

### 3.5 并发与故障处理

- 默认事务隔离拟选READ COMMITTED，并为具体资产路径使用行锁、CAS与唯一约束；不把所有请求都升到SERIALIZABLE。
- 多角色交易按确定顺序锁行，锁内读最新余额并校验，不信任handler之前的缓存快照。
- PostgreSQL重复键异常会使当前事务进入失败状态；用正确冲突语句或保存点处理，不能catch后在同一失败事务继续执行。
- 只在可安全重放、明确已回滚的死锁/序列化失败等情况下重试整个事务，最多1次，带50～200毫秒退避并受caller预算约束；重新读取、重新校验和计算。
- 不能对余额不足、身份冲突、参数错误或任意网络异常盲目重试。COMMIT断线可能已生效，应先通过稳定operation_id查账，不重新生成操作号。
- DB故障时资产读写快速失败，不自动降级成SQLite写入；否则产生两个权威源。非关键榜单展示才允许有标识的过期缓存＋Warn。
- 同步事务已在工作线程执行时，HTTP/聊天超时或取消不能证明数据库事务停止；必须记录定位号并允许查询最终回执。
- 数据库不是自动高可用：备份、主从、故障切换和单写者防护需由实际基础设施方案保证，不能仅换服务器数据库就宣称可用性提升。

## 4. 子需求拆分与迁移执行步骤

### 4.1 可独立交付的阶段

| 阶段 | 交付内容 | 可部署/验证范围 | 不允许提前做的事 |
|---|---|---|---|
| A：访问与数据契约收敛 | owner/SQL调用清单、数值分类、旧DAO与UoW共享合约、SQLite基线 | 现有SQLite部署与相关回归 | 不改玩家数值语义、不开放目标写入 |
| B：服务器后端基础 | 配置/连接池/方言/只读查询/错误分类、PG schema基线迁移 | 默认仍SQLite；隔离PG验证连接和schema、影子查询 | 适配未全覆盖时不得让真实角色部分切PG |
| C：业务纵向切片 | 先签到/灵石修炼，再闭关、交易、结晶、后台任务；正确共享事务和回执 | 每批默认SQLite可部署，隔离PG端到端测试 | 不让同一资产聚合同时写不同权威数据库 |
| D：全路径与运维适配 | 旧DAO、Web、维护、备份/恢复、调度及所有启用功能完成 | 隔离目标全量回归与真实引擎并发验证 | 仍有本地SQLite资产绕行时不得生产切换 |
| E：迁移工具与演练 | 冻结副本导入、断点、对账、恢复与切回演练 | 不连接生产的可复现全流程 | 没有全量校验和恢复证据不能发布 |
| F：授权切换 | 停机冻结、配对备份、最终迁移、只读验收、单写者开放 | 按迁移清单核对精确版本及目标 | 无授权不执行DDL/停机/部署；不开放双写 |

这是开发顺序，不是鼓励将同一角色的主库、交易库分散到两种后端生产运行。数据库连接分组应按强一致业务边界一并切换。

MySQL路线在A后需先单独确认数值策略；若接受TEXT大整数，追加算术/汇总/排序改造和测试，不认为完成PG就自动支持MySQL。

### 4.2 DDL、迁移历史与运行账号

- 原 `MigrationRunner`按源码内容计算checksum，`plugin.py`按owner选择迁移；旧SQLite迁移中还含SQLite元数据及DDL。
- 保留既有已发布SQLite迁移文件和checksum历史，新增后端专用基线/后续迁移，不把旧版本原地改写成PG或MySQL SQL。
- 源迁移历史作为来源证据归档，不伪装成目标DDL已执行的历史。目标按owner记录实际基线、版本、checksum和执行结果。
- PostgreSQL基线按schema建表、约束、索引；MySQL DDL独立步骤并记录完成状态，异常时不能只依赖事务rollback。
- 业务账号仅有所需DML和查询权限；DDL/账号管理/备份使用受限维护身份。
- 旧 `PlayerDataManager`动态表列和运行初始化DDL迁移为已声明结构；不明表/列列为待分类，不静默丢弃。
- `dry-run`必须真正不写源/目标，不能以现有CLI名字保证；当前部分预览/维护入口仍可能通过可写连接初始化结构或WAL，首次只在隔离副本使用。

### 4.3 迁移数据流程

1. **盘点**：确认全部owner、额外数据库/JSON文件、表/索引/触发器、代码版本、数据目录、空间、业务暂停点与待处理事件。
2. **冻结**：停止所有Bot/Web写端、调度、outbox worker和其他实例；排空在途请求，保存单写者状态与最终回执。
3. **冷备份**：将配置、凭据、全部相关数据备份到权限受限且不覆盖旧备份的目录，校验副本和源清单；SQLite WAL/SHM不能在有连接时盲目处理。
4. **源检查**：只在冻结副本验证结构、完整性、数值分布、重复键和待对账状态；缺UDF/权限/锁不直接认定坏页。
5. **目标建结构**：维护身份应用已审核DDL，记录目标版本；不从SQLite dump自动推断所有正确类型。
6. **staging导入**：按表主键稳定分页/有界批次，保留原型和值、NULL、原rowid语义、回执JSON原文、hash和精度状态；可断点重跑，不无条件upsert覆盖。
7. **校验**：键集、逐行/分组哈希、精确金额和守恒、关系引用、回执/outbox、排名、约束及索引执行计划。
8. **序列和运行校验**：校准自增/sequence；新进程先只读或封写状态启动，不执行自动业务迁移/发奖；核对目标连接、schema版本与恢复结果。
9. **开放写入**：确认旧实例仍停止，唯一目标成为权威源；再有序恢复后台任务和outbox，按原事件状态处理。

大体量可先基于早期快照演练，但最终切换仍需冻结点。若要求近零停机，需要额外的变更日志/CDC设计；现有SQLite WAL不能直接作为本方案通用跨库CDC，也不提出无账本双写。

### 4.4 切换后回滚

| 时间点 | 可用策略 |
|---|---|
| 目标尚未接受任何业务写入 | 关闭目标进程，保留目标验收证据，恢复原版本与同一冻结点完整SQLite/配置，核对后再启 |
| 目标已接受写入 | 先再次冻结，备份目标并记录新操作；执行演练过的反向数据转换/增量重放，或修复目标后恢复服务 |
| 未设计反向转换、目标写入无法可靠重放 | 保持维护，不能直接切回旧快照丢掉新操作，也不能只恢复余额的一侧 |

反向转换同样要保持精确编码、全部owner、业务回执、ledger、outbox和配置一致；不能把PG NUMERIC大数直接写回SQLite INTEGER affinity。旧连接池需关闭，inode/文件替换等旧缓存不得沿用。

首版可采用“短时间只读验收再开放写”的策略缩小无增量回滚窗口；开放写入后不能承诺一键无损切回。

## 5. 性能、测试与验收

### 5.1 连接、缓存与任务预算

- 连接池初始示例：每进程基础4、最大8，后台任务限制并发；多实例总量按 `实例数 × 每实例上限＋维护余量`评估，同库多schema不各建一套无限池。
- 池等待/锁等待/语句/事务都需超时；批量迁移与备份是独立维护预算，不套用普通请求的1～2秒语句预算。
- 新连接池替代服务器模式下旧64连接LIFO池/文件owner缓存，保证归还rollback、连接健康检查、会话状态清理和重连。
- 当前旧DAO默认2秒读缓存不能直接用于多实例资产判定；提交后由统一钩子失效适用投影，强一致余额查询不依赖TTL缓存。
- 保留已有查询批量化，禁止循环内N+1；独立只读可有界并行，共享事务内部不能并行使用连接。
- 不因迁移就同时新增Redis、读写分离或分片。只有实测证明需要时再设计，资产读也不能无条件走有复制延迟的只读副本。

### 5.2 验收矩阵

| 类别 | 必须验证 |
|---|---|
| 结构 | 全部源表/owner有迁移、明确归档或保留决策；不存在被忽略的额外库、触发器或动态列 |
| 数值 | `2**53`、正负int64邻值、超65位、120位、负数、科学计数法、NULL、非法值和精度状态；无float中转、无静默归零/舍入 |
| 幂等 | 相同事件重放、同号异payload、并发重复请求、提交断线、历史JSON/hash不漂移 |
| 事务 | 写中断完整回滚；正常拒绝不会提交前置副作用；跨owner同连接；回执与资产一致 |
| 并发 | 同一余额多请求、双向交易锁顺序、死锁/超时、池耗尽和多worker，不能只靠mock证明 |
| 后续效果 | pending/sent/dead恢复、重复事件不二次发奖、发送失败不撤销已提交主奖励 |
| 功能 | 开启的聊天指令、Web读写、管理、后台调度、维护入口和身份映射；PG启用时无意外SQLite资产写入 |
| 排序 | 大整数相邻值、负值、同分、NULL顺序、分页稳定性和索引执行计划 |
| 恢复 | 冻结快照恢复、切换前回退、目标有新增写入后的回滚演练，以及时间/容量预算 |
| 性能 | 同fixture before/after，分别测SQL与连接等待、事务、P50/P99、锁等待和事件积压，不宣称必然更快 |

代表性现有测试：`test_sqlite_bigint_binding.py`、`test_stone_training_power.py`、`test_mixed_command_probe.py`、`test_impart_projection_reader.py`、`test_attached_database_uow.py`、`test_uow_attach.py`、`test_sqlite_numeric_backup.py`、`test_backup_capacity.py`，另加签到/出关/交易纵向与补偿相关组。

保留SQLite基线绿；新增参数化仓储合约和真实隔离PostgreSQL/MySQL集成测试。mock只验证交互，SQLite内存库不能替代目标引擎验证锁、DDL、索引、collation、事务异常与隔离。

本次未运行这些测试。未来实现应先检查Makefile对应target，相关包稳定后完成受影响汇总回归；测试数据与真实玩家库隔离，新改逻辑覆盖目标按项目约束至少85%，不能编造当前覆盖率或测试通过结论。

### 5.3 可观测性和运维

- 指标：请求/事务耗时、状态、pool wait、锁等待、死锁/重试耗尽、commit unknown、幂等冲突、精度拒绝和outbox lag。
- 维度使用有限的backend/owner/操作类型/错误分类，不以玩家ID、operation_id或完整SQL作为高基数metric维度。
- 日志携带现有trace/context和安全定位号，内部错误不拼到玩家消息；降级/补偿失败必须Warn或Error。
- 目标DB读写不可用时就绪失败、限制新写，不自动切向另一后端；已提交结果可通过恢复回执定位。
- PostgreSQL/MySQL使用各自一致性备份工具和经过演练的恢复流程，扩展到PITR/高可用需另行基础设施设计。当前SQLite `BackupService`的backup API、文件替换、PRAGMA与 `.recover`不适用于目标服务器数据库。
- 当前备份循环逐文件快照，恢复逐文件替换；不能从类注释中的“atomic”推断整个多库集合统一时间点或原子恢复。迁移必须主动冻结全部写者取得配对恢复点。

## 6. 架构规范合规自检与待决策

### 6.1 设计自检

下表是**方案覆盖情况，不代表代码已实现或门禁通过**。

| 项目 | 状态 | 设计说明 |
|---|---|---|
| 分层与依赖 | 已覆盖，待实现 | 领域/应用保留，连接/SQL/数值在基础设施与仓储收敛；不一并大改指令 |
| 串并行与有界并发 | 已覆盖，待实现 | 独立读可并行，共享连接事务串行，工作池和批次有限 |
| singleflight | 已覆盖，待实现 | 仅非关键热读合并，写入使用幂等回执而非singleflight |
| 缓存与失效 | 已覆盖，待实现 | 资产不依赖缓存；榜单短TTL＋抖动＋提交/版本失效 |
| 超时与重试 | 已覆盖，待实现 | 建连/池/锁/语句/事务预算，安全新事务最多1次，提交不明不盲重试 |
| 降级与可用性 | 已覆盖，待实现 | 写失败不跨后端降级；只读非关键显示可降级并记录日志 |
| 数据一致性与幂等 | 已覆盖，待实现 | 同目标事务写资产/回执/outbox，历史身份保持，补偿与回滚可追溯 |
| 类型与错误安全 | 已覆盖，待实现 | 精确整数、历史精度状态、固定领域拒绝和内部定位日志 |
| 测试与性能证据 | 已覆盖，未执行 | SQLite基线、目标真实引擎、冻结副本演练与同fixture证据 |
| 监控、权限和发布 | 已覆盖，待实现 | 低基数指标、受限维护账号、授权停机切换、单写者和恢复门槛 |

Go专用的tRPC/GORM/goconvey写法不直接套用于本Python项目；遵循对应的分层、并发、错误、安全和测试原则，不为了规范名词更换语言或框架。

### 6.2 变更影响评估

| 问题 | 答案 |
|---|---|
| 影响几个接口？ | 不新增公共RPC；影响连接到改造仓储的聊天/Web/任务接口，实施前逐功能清单确认，不估造精确数 |
| 向后不兼容？ | 计划保留指令/请求/回执语义；改变精度、排序、日期、幂等ID或数值上限都必须单独审批 |
| 需要灰度？ | 需要隔离影子读/演练；生产按同一强一致数据边界整组切换，不随机让同一角色跨后端写 |
| 需要DDL？ | 是；目标schema、类型、索引、约束、迁移历史及权限需维护窗口和授权 |
| 回滚方案？ | 切换前配对快照回退；有目标写入后需冻结、反向转换/增量重放，无证据禁止直接恢复旧资产 |

### 6.3 开始实施前的决策与外部信息

1. 确认迁移必要性、目标引擎/版本及团队运维能力；默认推荐PostgreSQL而非同时三后端。
2. 明确MySQL是否允许限制数值范围，或必须承担超大整数TEXT算术/索引成本。
3. 在授权的冻结副本上取得真实表/数据规模、数值精度分布、待对账事件、磁盘和时间预算。
4. 确认可接受停机时长、RPO/RTO、增量写入后的回滚要求；没实测前不承诺“零丢失、零停机、一键回滚”。
5. 由实际实施任务提供目标连接、最小权限、备份目的地和DDL/停机授权；凭据不写入公开文档。

本方案不要求用户现在提供凭据，也不因需要未来DDL而执行任何变更。正式实施前还需技术方案审查、子需求门禁和恢复证据；本文不是已审查通过的发布授权。

## 7. 参考依据

### 项目源码和现有约束

- [数据库目录/owner](../nonebot_plugin_xiuxian_2/infrastructure/database/catalog.py)：五个核心SQLite路径及只读连接。
- [数据目录](../nonebot_plugin_xiuxian_2/paths.py)：工作目录与配置优先级。
- [SQLite后端兼容层](../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_utils/db_backend.py)：固定SQLite、SQL改写及独立连接。
- [事务与连接scope](../nonebot_plugin_xiuxian_2/infrastructure/database/uow.py)、[ATTACH事务](../nonebot_plugin_xiuxian_2/infrastructure/database/attached_uow.py)、[逐库协调器](../nonebot_plugin_xiuxian_2/infrastructure/database/coordinator.py)。
- [旧主库DAO](../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_utils/xiuxian2_handle.py)、[旧玩家DAO](../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_utils/player_data_manager.py)：连接池、缓存、自动DDL。
- [数值契约](../nonebot_plugin_xiuxian_2/core/numeric.py)、[结晶精确字段迁移](../nonebot_plugin_xiuxian_2/features/impart/migrations.py)。
- [超大修为/负值测试](../tests/test_mixed_command_probe.py)、[战力舍入测试](../tests/test_stone_training_power.py)、[结晶投影测试](../tests/test_impart_projection_reader.py)。
- [迁移与checksum](../nonebot_plugin_xiuxian_2/infrastructure/database/migrations.py)、[启动与owner迁移编排](../nonebot_plugin_xiuxian_2/plugin.py)。
- [SQLite备份与恢复](../nonebot_plugin_xiuxian_2/infrastructure/database/backup.py)、[旧恢复与资源维护](../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_utils/download_xiuxian_data.py)、[Web额外数据库入口](../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_web/core.py)。
- [现有数据/Web治理约束](../docs/misc/database_web_governance.md)、[已整理的指令与数据链路](指令修改与数据调用流程.md)。

### 官方数据库文档

以下关键能力使用固定版本文档核实，不据此宣称当前已安装或支持该后端：

- [SQLite ATTACH DATABASE](https://www.sqlite.org/lang_attach.html)：WAL/内存主库情况下跨文件崩溃原子性限制。
- [PostgreSQL 17 Numeric Types](https://www.postgresql.org/docs/17/datatype-numeric.html)：NUMERIC精度范围、固定scale舍入及特殊数值。
- [PostgreSQL 17 Schemas](https://www.postgresql.org/docs/17/ddl-schemas.html)：单database命名空间、同名表与search_path安全。
- [PostgreSQL 17 Transaction Isolation](https://www.postgresql.org/docs/17/transaction-iso.html)：READ COMMITTED及完整事务重试。
- [MySQL 8.4 Fixed-Point Types](https://dev.mysql.com/doc/refman/8.4/en/fixed-point-types.html)：DECIMAL最大65位十进制精度。
- [MySQL 8.4 Implicit Commit](https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html)：DDL隐式提交与用户事务回滚边界。

**最终建议：先收敛现有访问入口和数值契约，再实现单库多schema的PostgreSQL；MySQL是可行备选，但不能以BIGINT或DECIMAL(65,0)一把替换现有超大资产。**
