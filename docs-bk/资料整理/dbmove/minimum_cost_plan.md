# 表数量、建表 SQL 与 PostgreSQL 最低成本改造方案

> 日期：2026-11-30；源码：`fe8a8f54`；本机部署：独立 `xiuxian-local`。
> 本次已只读采集**真实部署的结构元数据**，未查询任何玩家行、余额或消息，未执行建表、迁移、测试玩法、数据库切换或部署。
> 本文细化[多群上线总方案](solution.md)。表清单与 SQL 为本次新增交付，PG SQL 是结构审阅稿，不是已验收的上线脚本。

## 1. 总共涉及多少表

### 1.1 本机已经存在：535 张应用表

| SQLite文件 | PostgreSQL schema | 现存表 | 显式索引 | 触发器 |
|---|---|---:|---:|---:|
| `xiuxian.db` | `game` | 397 | 71 | 3 |
| `player.db` | `player` | 100 | 21 | 0 |
| `trade.db` | `trade` | 17 | 1 | 0 |
| `xiuxian_impart.db` | `impart` | 15 | 2 | 1 |
| `message.db` | `message` | 6 | 15 | 0 |
| **合计** | | **535** | **110** | **4** |

实际还有3268个已声明字段、0个视图。以上索引数不包含SQLite自动生成的主键/唯一约束索引及内部sequence表。

表以 `(owner, table)`计算，同名表在不同库不能合并。物理535表按名字去重是500个名称，不能用500代替迁移量；例如主库和传承库同时存在 `xiuxian_impart`，需要按实际读写路径保留所有权，不私自删除“同名重复表”。

### 1.2 为什么最终不能只写“迁535表就完了”

源码静态字面量识别到532个表名，489个与本机同名匹配，另**43个源码候选未在此次部署出现**，包括惰性师徒/道侣回执、旧灵庄回执、部分渡劫回执、活动配置及 `web_audit`。另有73处动态/拆分建表字符串片段，片段数不是表数。

这些候选可能是旧兼容、未触发或条件启用结构，需要确认：实际owner、发布功能是否到达、当前仓储究竟使用旧回执还是新回执、最终列定义。还需为目标写者控制/请求版本/任务租约等新增结构。

因此可以确认：**当前535张表是迁移基线；最终目标＝保留的535表＋已确认启用的额外结构＋新控制结构。**不能用 `535+43=578`冒充完整最终表数，也不能为减少表数合并所有 `*_operations`回执，破坏历史幂等语义。

完整逐表清单、候选与原结构hash见[table_inventory.md](table_inventory.md)。本次每库使用只读结构事务，没有停机取得全库一致数据快照；真实迁移前需冻结全部写者重新盘点。

## 2. 建表语句交付

| 文件 | 内容 | 是否可以直接上线执行 |
|---|---|---|
| [sqlite_schema.sql](sqlite_schema.sql) | 535张表的原始SQLite CREATE、110个显式索引和4个触发器，按文件分段 | 否：是源结构证据，不是PG SQL；多个分段不可混到同一个SQLite库 |
| [postgresql_schema_draft.sql](postgresql_schema_draft.sql) | PG17的535表结构审阅稿、107个原索引转换、4个触发器及辅助domain/function | 否：仅隔离空目标审阅/验证，尚未在PG引擎执行 |
| [postgresql_conversion_notes.json](postgresql_conversion_notes.json) | 每表rowid、主键、精确列、CHECK及3个未转换索引 | 供审核/导入工具使用 |
| [schema_inventory.json](schema_inventory.json) | 本机原DDL、字段、索引、外键、owner及结构hash | 元数据，没有玩家数据 |
| [sqlite_source_candidates.sql](sqlite_source_candidates.sql) | 43个源码候选的原SQL片段和出处，全部注释化 | 不可执行：可能局部/旧版本，owner和最终结构未确认 |
| [source_schema_candidates.json](source_schema_candidates.json) | 字面量候选与动态片段的可复核来源 | 不表示运行可达性已证明 |
| [generate_pg_schema.py](generate_pg_schema.py) | 离线生成审阅稿，不访问DB；默认拒绝覆盖已有输出 | 不是PG适配代码或数据迁移器 |

本次提供的是**所有现存表的完整原DDL和PG建表草案**，不是只举几张核心表。若要最终可执行上线SQL，必须完成下一节的字段与约束审核、缺失结构确认和真实PG测试。

### 2.1 PG草案已经处理的部分

- 一个PG database内划 `game/player/trade/impart/message`五个schema，另有无业务表的 `compat`辅助schema。
- 原TEXT保留TEXT并显式使用 `COLLATE "C"`保持二进制比较/排序，JSON原文/hash不因换JSONB而重排；REAL暂按DOUBLE PRECISION保持原语义。
- 通用INTEGER/INT暂转无typmodNUMERIC，不按声明武断限制int64，也不把所有历史百分比变成整数。
- 已确认的15个资产列使用有限整数domain；完整字段精度注册表尚待审核。
- 角色 `create_time`、`level_up_cd`虽然声明INTEGER，源码实际写时间/日期对象，明确覆写为TEXT，避免机械迁移失败。
- 保留18个源隐式UNIQUE约束、21个CHECK表达式，7条FK分步以NOT VALID建立，导入并查孤儿后显式验证。
- 原26个INTEGER PK作为rowid alias，映射BIGINT identity；其他509表暂增加 `__sqlite_rowid`保存来源。
- 数值排名表达式转NUMERIC排序，JSON部分唯一索引保留约束意图，4个触发器转为PG函数＋触发器。
- `xianshi_watchlist`额外加ASCII大小写折叠唯一索引，避免丢掉SQLite NOCASE语义。

### 2.2 不能机械转换的明确问题

| 问题 | 具体处置 |
|---|---|
| SQLite类型亲和性 | INTEGER列可能存小数、日期或文本；先按读写代码形成字段合约，再在冻结副本统计原存储类型；所有列不能仅靠PRAGMA声明定类型 |
| 历史REAL精度 | 精确资产的 `abs(REAL)>=2**53`不可无证据当精确；BLOB ASCII十进制、TEXT及exact shadow需要解码，不能统一CAST或归零 |
| 大整数应用计算 | PG Decimal严格确认有限整数后转Python int；不用默认28位Decimal上下文算120位余额，编解码位数上限另审 |
| 主键可空声明 | 非rowid-alias的420张表有未显式NOT NULL的主键声明，不等于发现420表有NULL数据；PG会拒绝空主键，需先查真实副本，不删行应付约束 |
| rowid/identity | 原隐式rowid要映射显式来源，不能用ctid；INSERT显式NULL不会像SQLite自动生成identity，旧lastrowid改RETURNING；新元数据列不能破坏SELECT *位置映射 |
| 过多冗余序列 | 草案509个额外rowid列是完整来源保留，不要求生产全部使用；按真实rowid调用点收敛，非业务来源可放staging映射，减少序列和索引 |
| NOCASE与冲突目标 | 新ASCII-fold唯一索引会影响ON CONFLICT及大小写查询；应使用同一规范键/表达式，不能只加索引忽略业务语句 |
| 排名CAST | `training_points_rank_idx`、`training_completed_rank_idx`、`idx_user_xiuxian_user_id_numeric_v1`未转换；SQLite截断/非数值ID转0不等于PG CAST，按排名合约替换并测试 |
| JSON校验 | PG json解析与SQLite json_valid边界可能不同，原文本保留；草案helper只用于结构约束，不是全部运行期JSON兼容实现 |
| TIMESTAMP读回 | 193个TIMESTAMP声明列尚未进行值类型盘点；Psycopg通常返回datetime，SQLite默认常返回文本。按字段保留TEXT，或通过字段级codec恢复原秒/微秒/时区合约，不能全局格式化 |
| 默认时间 | 草案仅保持UTC/外观格式：PG CURRENT_TIMESTAMP固定于事务起点，SQLite取语句时间。需逐字段裁定；原语句时钟语义使用statement_timestamp，租约取时单独约定，业务日期不顺手改变 |
| 序列高水位 | 本次没有读取sqlite_sequence行；真实迁移需保留AUTOINCREMENT已删除记录的历史高水位，不能仅按现存MAX(id)重置。非AUTOINCREMENT rowid按原合约处理；显式负值/0及空目标也需测试 |
| 种子/迁移历史 | 草案不插入任何singleton、玩家或迁移版本；源schema_migrations不是PG已执行证明，目标版本需独立真实记录 |
| FK/唯一键 | 源库可能没有启用FK或存在历史重复；NOT VALID只是分阶段手段，上线前按发布合约解决/验证，不永久忽略 |

**SQL能成功CREATE不等于能导入，导入成功也不等于指令/事务正确。**本次没有运行PG建表或读取行级数据，因此不宣称草案已可上线。

## 3. 最低成本路线：不全量ORM，采用有限兼容层

### 3.1 本次细化的选择

总方案给出SQLAlchemy Core作为通用后端候选。为降低第一阶段代码重写，**本次优先 Psycopg 3＋有界连接池＋受控DBAPI兼容层**，沿用同步应用和大部分仓储SQL，不要求全量SQLAlchemy模型或ORM。

两者是替代实现方案，不在第一阶段同时维护两套PG访问框架。若团队已有SQLAlchemy基础设施，可以复用其pool/连接边界，但不能认为它会自动翻译现有SQLite原始SQL。

最低成本主要来自保留：

- 既有指令、别名、handler/应用接口、业务计算和回执语义。
- 五个逻辑owner、现存表名及大部分列，而非重设计数据模型。
- `execute/executemany/query_one/query_all/savepoint`等接口形状。
- 首版一个Bot进程、一个scheduler/恢复owner，不同时做分布式房间和共享文件协议。

需要新增明确的后端provider、PG schema/数值函数、读写结果及事务合约；不能保留SQLite驱动再用远程文件当PG，不能接一层“转发所有SQL”的伪兼容。

### 3.2 兼容层适合与不适合处理的内容

| 可以集中适配 | 必须明确分支/逐项修改 |
|---|---|
| 安全参数绑定：限定SQL片段识别后的占位符转换 | DDL、AUTOINCREMENT、UPDATE/DELETE回执、REPLACE/upsert冲突语义 |
| Row同时支持按列名/整数下标、keys、dict(row)、按值迭代 | SELECT *多出来源列、rowid/ctid、lastrowid/RETURNING |
| 有白名单的table_exists/table_info/列名等元数据接口 | 任意PRAGMA、运行期ALTER、自动修schema和文件exists/touch |
| 统一异常分类和pool生命周期 | PG事务出错后必须保存点/回滚，不能catch后继续执行SQL |
| 规范数字绑定和NUMERIC读回 | 历史REAL精度、精确/宽松解析、结晶shadow和算术舍入 |
| 明确owner/alias映射 | 任意schema字符串、去限定名、剥除FOR UPDATE/SET LOCAL |

旧 `_sql_segments`可以参考其只处理可执行片段的思想，但不是通用PG解析器，需覆盖dollar-quote、E字符串和注释边界。禁止简单 `replace('?','%s')`或反转旧正则转换器；尤其旧 `_convert_sql`会剥除锁和schema。

### 3.3 UDF策略：以函数注册表降低SQL重写量

`core/numeric.py`登记的比较、text、add/sub/store/nonneg/abs、sum、sort-key及结晶precision函数，有多个参数签名。可在受控 `compat`schema实现同名PG函数/aggregate并在SQL适配边界限定调用，以减少数百处语句重写。

但需逐签名保持：严格与宽松读取、NULL含义、错误reason/subject、返回整数/文本以及精度状态。PG函数异常必须映射既有领域拒绝，不能变成不带原因的内部错误。

排序优先在确认整数语义后显式使用NUMERIC索引；如继续保留sort-key函数，BYTEA编码必须证明与原符号/长度/数值顺序一致，不能把十进制文本词法顺序当数值顺序。

**当前DDL草案只提供结构所需的 `json_valid`和ASCII NOCASE helper，没有实现全部运行UDF。**函数包装不是把BLOB原样传PG NUMERIC；绑定层按字段与调用语义解码。

## 4. 代码最小改造清单

| 优先级/文件范围 | 修改方式 | 不能省的验收 |
|---|---|---|
| P0：主 `__init__.py`、`bootstrap/context.py`、`plugin.py` | 旧模块导入前解析backend；manager延迟连接；注入统一provider、维护role和就绪屏障 | 导入无DB写、PG错误无SQLite fallback、不启动第二套任务 |
| P0：`database/catalog.py`、`paths.py` | 文件定位转逻辑owner＋后端连接信息；资源路径仍为Path | PG DSN不能转Path或创建占位.db骗过is_file |
| P0：旧 `db_backend.py`＋新 `uow.py/readonly.py/attached_uow.py` | 两条入口共享一个provider/pool；PG独立分支，同UoW跨schema；默认关闭SQLite retained-owner优化 | 连接归还rollback、事务状态/只读权限/多线程、schema alias不丢失 |
| P0：旧DAO/manager、service默认factory、各repo | 注入provider；移除业务路径建表/补列；嵌套共享UoW、原commit边界明确 | 任意启用路径不直连sqlite3或提前commit；未知SQL/owner明确失败 |
| P0：`core/numeric.py`、PG函数/迁移 | 规范绑定/读回、字段注册表、函数签名；新增PG基线而不改已发布SQLitechecksum | 超int64/120位、低位进位/借位、REAL/NULL拒绝和结晶shadow |
| P0：`ledger.py`、签到/奖池/赠送/出关/双修/交易repo | 操作原子登记、执行权、终态CAS，余额/额度/标的读改写在受保护同事务 | 重放不重复、迟到失败不覆盖成功、两方资产一致 |
| P0：`adapters/nonebot/commands.py`及旧guard/gate | 请求身份包含平台/Bot/稳定event/角色/作用域；门禁新旧一致 | 同message_id不同Bot/群不碰撞，伪装/化身/黑名单合约保留 |
| P0：同步业务执行边界 | 有界线程执行完整同步应用/事务，bot发送留async；排查共享cursor和可变单例 | 不能to_thread整个handler，取消后结果待确认而非假定未扣费 |
| P0：schema validator、Web元数据/维护 | 白名单元数据API；PG专用DDL与只读ready，管理强认证/默认封闭 | 不吞缺结构，不用PRAGMA空操作伪造ready；无未认证SQL写 |
| P0：调度、JSON/房间恢复、backup/CLI | 唯一owner/fence，周期和到期身份保留；PG一致备份/恢复 | 重启/停机补跑不重奖；不使用SQLite文件恢复覆盖PG状态 |

`.is_file()`、`Path(...)`和 `sqlite3.connect`不只在driver里，不能仅改一个 `connect()`就交付。对未适配功能必须在注册/导入/job层不可达，不能以“功能已关闭”允许导入时仍写本地库。

## 5. 最省改动的并发过渡方案

### 5.1 首版可采用“所有写事务串行”，但不能宣称无限并发

为尽量保留SQLite写串行的既有行为，首个隔离PG版本可在**所有权威写UoW开始处**取得同一database命名空间的事务级advisory lock，锁后再读权威状态，使用READ COMMITTED。

- 锁必须在第一次依赖性读取前取得，不是第一次UPDATE时才拿锁。
- 自动提交模式下锁随单条语句结束无效；关键动作必须在真实事务内持锁直到commit/rollback。
- 所有Bot、job、恢复、Web权威写路径都遵守；漏掉旧DAO就无法恢复“SQLite式串行”。
- 同一业务嵌套repo共用UoW/连接。外层持锁、内层另开连接会等自己，不靠增加锁超时掩盖。
- 不对独立榜单/日志查询加这个全局资产写锁；外部QQ发送和图片生成不在事务里。
- handler或应用在锁前读的快照需锁后重读/校验。若变成技术拒绝/大量state_changed，要重构业务读写边界，不能盲重试已发生副作用。

这个方案牺牲写吞吐，适合作为**低成本安全过渡和低容量首版**。30条/秒、多热点的目标需压测证明，不能因PG连接支持多人就认定全局写锁满足总方案的容量。

达到容量瓶颈后，只对已完成合约测试的热点按固定锁顺序切换成行锁/CAS；资产锁按共享角色/资源，不按群。其他旧功能继续受全局协议保护时，细粒度写者仍需与其协调，不能一半绕过全局锁制造读改写竞争。

### 5.2 全局锁不能省掉的修复

全局事务锁只串行**单个事务**，不能自动原子化“ledger开始→业务提交→ledger完成”的三阶段调用。

仍必须做到：

1. 唯一请求身份原子登记，同请求执行权独占。
2. 成功永久回执和资产一起提交；终态更新带状态/version/generation，失败不覆盖成功。
3. 若保留三阶段，started有租约、先查业务回执、CAS恢复；不能因为租约过期就重新发奖。
4. 每日额度、奖池、库存和双方角色在同一被保护的读改写范围；正常返回拒绝必须撤销前置业务写入。
5. COMMIT断线或线程超时保持unknown，原号查账；暂时查不到不代表未提交。重新执行前排除旧执行并再次查回执，不另号重试。
6. 写者fence与单owner不丢；PG不可用时关闭新写，绝不自动回SQLite。

这些是正确性底线，不是“以后流量大再优化”的项目。

## 6. 数据迁移与最低成本发布顺序

### 6.1 一次迁移，不长期双写

1. 确认本清单中535表及43候选的发布范围、owner、动态字段和运行控制表；避免重设计模型。
2. 完成provider、schema和关键链路，隔离PG运行；原SQLite服务不受影响。
3. 在获授权的冻结副本上分批导出规范值/来源rowid/精度状态/原JSON/hash，导入staging；不以SQLite dump直接喂PG。
4. 校验每表键集、字段规范值hash、asset守恒、重复/空PK、FK、回执/outbox、排名和sequence。
5. 正式维护窗口停止全部写者，冷备份完整数据/JSON/配置/凭据和代码，重确认结构版本，最后导入与对账。
6. 先封写启动，确认唯一PG、schema、owner、任务与Web安全；再开放少量群逐步接入。
7. 目标发生写入后不得直接切旧快照。低成本首版优先短只读验收窗口＋前向修复；若要求有新增写入后的反向回滚，必须额外开发/演练逆向转换。

不做无账本双写、不把同角色按群拆到SQLite/PG、不为低成本省掉配对备份。迁移工具读真实数据需要独立授权与受限目录，本文只交付结构证据。

### 6.2 可交付批次

| 批次 | 最低交付 | 不能提前宣称 |
|---|---|---|
| A：表/字段和功能基线 | 535实表清单、43候选决策、字段合约、rowid映射、可执行PG基线 | 当前草案等于最终上线DDL |
| B：兼容边界和启动 | 原生PG provider/pool、旧新入口统一、导入无写、运行无DDL/fallback | 主线未验证也算“项目已迁移” |
| C：主线/关键资产 | 注册、签到、修炼出关、突破、赠送/奖池的事务和幂等 | 仅全局锁就解决所有跨阶段问题 |
| D：计划发布功能 | 其余启用repo/任务/状态/Web适配，函数签名齐全 | 未适配功能“看起来能加载”就可开放 |
| E：迁移/恢复/安全与容量 | 冻结副本全量演练、真实引擎故障与压力、QQ测试群、安全认证及备份恢复 | 模拟调用能证明真实QQ吞吐或无限群数 |

最短可跑切片可先封闭未适配的高级玩法，但若目标是原项目完整多人玩法，D/E不能省。表数多并不是最昂贵部分，真正成本在SQLite语义、历史数据、事务阶段和启用路径覆盖。

## 7. 测试与验收底线

- **结构**：535原表各有对应目标/明确归档决定；43候选逐项确认，动态表、FK、唯一约束、触发器和3个CAST索引有结论。
- **类型**：INTEGER中的日期/小数、精确BLOB/TEXT、120位最低位、NULL/负值、结晶shadow、整数domain及Python编解码范围。
- **兼容层**：Row双索引/迭代、extra rowid列屏蔽、RETURNING、SQL参数/注释/dollar quote、异常后事务状态和保存点。
- **关键并发**：同事件重复100次最多一次主效果，跨群/跨Bot身份不冲突；双向赠送、每日额度、同奖池、库存/礼包唯一赢家。
- **跨阶段故障**：commit前后断线、后台仍执行时查不到回执、迟到失败、started恢复、跨日补跑和outbox重复消费。
- **可启动**：导入无SQLite写、运行PG无隐藏fallback，无第二套scheduler；管理关闭时Bot独立ready可用。
- **性能**：按实际混合请求测offered/accepted/settled及排队/锁等待，不能靠繁忙拒绝达成低P99；全局锁瓶颈达不到就降容量或优化关键路径。
- **发布恢复**：冻结副本迁入、恢复/PITR、封写切回，以及目标有新增写时的处置边界。

当前只运行了离线结构生成和文档静态核对，未运行PG引擎、数据导入或多人压测。实施遵循项目Makefile/相关测试组/Reviewer/门禁，未实测不写“通过”。

## 8. 变更影响与架构自检

### 8.1 影响评估

- 指令名称/参数不计划变化；不能将678指令等同于678写接口，按发布功能追踪真实DB路径。
- 表/列名尽量保留；类型、rowid、大小写、默认时间和回执状态严格兼容，任何新增数值上限/角色归并需专项审批。
- 数据库DDL必需；业务账号无DDL权限，目标迁移历史独立，不改已发布SQLitechecksum。
- 首版一个Bot/调度owner，多群共享角色保持；多实例不是本最低成本首版目标。
- 若目标已有新写入，不能靠恢复SQLite旧快照回滚。

### 8.2 方案自检（不是已实施状态）

| 项目 | 覆盖情况 |
|---|---|
| 分层/不过度设计 | 保留同步应用和SQL，有限provider/DBAPI兼容，不全量ORM |
| 并发/有界执行 | 完整事务线程执行，有限pool/队列；过渡写串行受容量限制 |
| singleflight/缓存 | 只读热点可合并，资产判定不缓存、不合并写 |
| 超时/重试 | 池/锁/事务预算，明确回滚才有限重试；unknown查原回执 |
| 降级 | PG写不可用明确失败，不回退第二权威库；非关键展示可Warn降级 |
| 精度/错误 | 精确字段注册、历史状态、具体reason/subject，不静默归零 |
| 幂等/事务 | 原子执行权、同事务回执、终态CAS、跨阶段恢复/fence |
| 测试/性能 | 真实PG/冻结副本/故障/容量验收；当前未执行 |
| 安全/备份 | 最小权限、管理端封闭、配对冷备和增量后回滚门槛 |
| 可观测性/发布 | 低基数指标、唯一owner、封写ready、无P0缺口才发布 |

**最低成本结论：用有限PG兼容层保留现有结构和应用，先单进程＋受控写串行，集中改“连接/方言/类型/事务与幂等”。不全量重写ORM，但也不能省掉全入口覆盖、数据校验和关键并发修复。**
