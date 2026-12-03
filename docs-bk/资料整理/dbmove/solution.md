# 本地 SQLite 迁移 PostgreSQL 与多群并发上线技术方案

> 日期：2026-11-30；源码基线：`v1.3.24` / `fe8a8f54`。
> 范围：从当前本机 SQLite 部署迁到 PostgreSQL，形成能启动、能正确结算、能维护恢复的多群服务。
> 状态：技术方案，尚未实现、压测或部署。仅静态分析源码与官方文档，未读取真实玩家数据库、凭据或余额，未安装数据库、停机、迁移或修改运行代码。
> 本文细化[前期数据库选型方案](../数据库选型与MySQL_PostgreSQL迁移方案.md)，不是换驱动操作手册，也不是上线授权。

## 1. 执行结论与目标边界

### 1.1 建议采用的路线

**PostgreSQL 17＋单 database、多 ownership schema＋一个 Bot 进程、一个调度 owner。先实现安全多群，之后才评估多 Bot 实例。**

- Python保持现有受支持版本，首个隔离验证环境采用3.11；数据库17系列的具体补丁、镜像摘要及依赖版本实施时固定。
- PostgreSQL运行在独立持久化服务中，应用访问受控内网；本地开发可用单独容器或已有本地服务，不能覆盖当前SQLite环境。
- 通用服务器后端候选为 SQLAlchemy 2.x Core/Engine＋Psycopg 3；本次[最低成本细化方案](minimum_cost_plan.md)优先原生Psycopg 3＋有界pool＋有限DBAPI兼容层，保留同步应用和SQL，不全量ORM/async重写，也不同时维护两套PG框架。
- 本机表结构已只读核对：535张现存应用表，另有43个源码未实例化表名候选，完整清单和原/目标DDL见[表清单](table_inventory.md)。这些是结构元数据，不是数据快照或上线DDL验收结果。
- 原五个SQLite所有者映射到同一PG database内的schema，跨schema强一致写入使用同一个连接、同一事务。
- 第一阶段不做MySQL、分片、读写分离、Redis、Kubernetes或多实例游戏状态协调；没有证据需要时不引入。
- 同一角色在多个群共享资产是当前语义。群开关/消息路由按群管理，但**不自动改成每群一份角色**。

### 1.2 “跑起来”和“多人不出问题”是两套门槛

| 层次 | 完成标准 | 不能据此宣称 |
|---|---|---|
| L1：进程启动 | PG配置在旧模块导入前生效，schema就绪，所有启用插件/路由/任务加载成功 | 所有玩法已正确迁移、QQ已连接 |
| L2：主线可玩 | 注册→礼包→签到→灵石修炼/闭关→出关→突破完整链路；资产和回执一致 | 交易、奖池、关系、世界事件可以任意并发 |
| L3：多群正确 | 同角色跨群、多人共享资源、重复消息、调度和重启测试通过 | 无限群数、零故障或允许加worker |
| L4：正式上线 | 全部发布功能通过PG回归；安全认证、备份恢复、容量和真实适配器冒烟通过 | 将来所有负载和外部平台故障都不会影响服务 |

“不会出问题”转换为可验证的不变量和服务目标：**不重复奖励、不丢转账一侧、不越限、不把成功账本覆盖成失败；出现故障可定位、拒绝或恢复。**不能承诺绝对零故障。

### 1.3 初始容量假设与上线目标

以下是验收负载及资源起点，**不是现有项目实测能力**：

| 项目 | 设计/验证假设 |
|---|---|
| 群数/用户量 | 100个接入群、10000个注册角色；300个模拟并发用户 |
| 消息负载 | 30条业务指令/秒持续30分钟；100条/秒突发60秒；再做4小时稳定性测试 |
| 热点负载 | 20%以上请求访问重叠角色、同一个奖池/交易标的/房间；不能全部独立用户掩盖竞争 |
| 验证资源 | Bot起点2核4GB；PG起点4核8GB及SSD；共同记录网络、磁盘、版本和参数 |
| 延迟目标 | 普通业务从接收至结算完成P95≤1秒、P99≤3秒，包含准入、排队、取连接与commit；不含故意等待60秒的修炼、图片生成和QQ发送时间 |
| 有效吞吐 | 对预先确认余额/资格充足的固定混合负载，报告offered/accepted/settled吞吐；30条/秒持续负载要求技术拒绝及系统错误为0，不能靠快速返回繁忙通过 |
| 突发收敛 | 100条/秒突发单独报告繁忙比例与成功吞吐，突发结束后60秒内排空已接收的普通业务/恢复积压；若无法满足则调整容量声明 |
| 事件循环 | 以可重复采样验证，loop lag P99≤100毫秒；图片/外部任务另有资源池 |
| 正确性 | 测试范围内资产、库存、额度和成功回执不变量违规数为0；业务拒绝不能算系统错误，超时/unknown不能计作已结算成功 |
| 容量结论 | 若目标资源不达标，调整发布容量/队列与热点路径，不能只增加Bot worker绕过问题 |

应用可用率目标初拟99.9%，数据库备份恢复目标初拟RPO≤5分钟、RTO≤60分钟。目标须经基础设施和恢复演练确认；普通异步备份/副本不能保证主库故障时每笔已确认提交零丢失。若要求故障切换时已确认交易不丢，需要独立评审同步复制和可用性取舍。

## 2. 当前实现及上线阻塞项

### 2.1 SQLite不是已经可切换的后端

当前使用 `sqlite3`、`DatabaseUnitOfWork`、旧 `db_backend`及多个本地文件。`DatabaseCatalog`保存文件Path，运行期存在 `PRAGMA`、UDF、`BEGIN IMMEDIATE`、ATTACH、文件存在性检查、自动DDL和原始SQL。

旧兼容层会改写SQL以适配SQLite，部分逻辑丢弃schema限定、移除 `FOR UPDATE SKIP LOCKED`或将数据库设置改成空操作。**将这个转换器接到PG，会把锁和命名空间悄悄删掉。**

### 2.2 真实启动顺序是第一个P0

当前 `docker/bot.py`先 `nonebot.init()`，再加载插件。主插件包初始化时先配置路径、导入旧玩法，之后才安装新生命周期hook。

旧全局 `TradeDataManager`、部分传承manager及其他模块在导入时可能连接、检查表并补DDL。`RuntimeContext`和新迁移初始化更晚。因此只在startup读取PG DSN，可能已经创建/修改了SQLite。

**必须在旧玩法导入前完成无DB副作用的配置解析；导入阶段仅注册，连接和业务副作用交给显式生命周期。**配置缺失不能通过创建占位 `.db`骗过 `exists()`判断。

### 2.3 P0改动清单与文件范围

| 阻塞点 | 主要文件/目录 | 必须实现的修改 |
|---|---|---|
| 导入即连接/DDL | 主 `__init__.py`、`xiuxian2_handle.py`及eager manager调用点 | 延迟连接，导入不写DB；禁用功能也不能留下可执行导入副作用 |
| 文件型Catalog/配置 | `bootstrap/context.py`、`paths.py`、`database/catalog.py`、`plugin.py` | 逻辑owner与后端配置分离，DSN不转Path；PG模式配置冻结、fail-closed |
| 两套访问入口 | `database/uow.py`、`attached_uow.py`、`readonly.py`、旧 `db_backend.py` | 同一provider；PG连接、参数、结果、异常、事务接口；SQLite仍可用但不能自动回退 |
| 默认factory及绕行连接 | 各 `features/`仓储、`compatibility/`、旧DAO、消息、宠物、Web | 所有启用路径注入provider；未知owner/本地路径拒绝，不隐式创建SQLite |
| SQL/结构/数值 | 各migration、schema validator、`core/numeric.py` | PG专用DDL、NUMERIC、受控表限定、rowid映射、UDF替换、日期及索引合约 |
| 并发身份与入站门禁 | `adapters/nonebot/commands.py`、`context.py`、`on_compat.py`、`lay_out.py` | 统一gate、有效角色、完整事件命名空间；不能让新matcher绕过黑名单/群开关 |
| 资产与账本竞争 | `ledger.py`、签到/奖池、赠送、出关、双修及交易仓储 | 行锁/版本、唯一约束、单调终态、同事务成功回执；去除依赖SQLite全局写锁的读改写 |
| 文件/内存状态与调度 | boss、rift、rooms、partner、scheduler、reconcile | 明确真值及版本，单owner，收益冷却/可靠到期持久化；禁止陈旧镜像回写真值 |
| Web/维护暴露 | 新旧Web认证、数据库控制台、terminal、更新/恢复 | 默认不公开；加强认证，关闭绕业务约束的写功能及在线代码更新 |
| 部署与备份 | Docker骨架、CLI、backup/recovery | 固定镜像/依赖、真实健康检查、PG备份恢复、先停后启；当前SQLite恢复在PG模式禁用 |

不必重写全仓，但**所有启用功能的导入、连接、SQL、schema、后台和Web入口必须覆盖**。未适配功能要在matcher/路由/job注册层不可达，不是仅开关返回默认值。完整功能版不得以“主线跑通”代替全量PG验证。

## 3. 数据布局、精度与历史兼容

### 3.1 一个database保留逻辑所有权

| SQLite所有者/文件 | PostgreSQL schema | 原则 |
|---|---|---|
| `game_db` / `xiuxian.db` | `game` | 角色资产、回执、账本、主outbox |
| `player_db` / `player.db` | `player` | 扩展玩家投影、次数/统计等 |
| `trade_db` / `trade.db` | `trade` | 交易标的与竞价状态 |
| `impart_db` / `xiuxian_impart.db` | `impart` | 传承、结晶和对应回执 |
| `message_db` / `message.db` | `message` | 消息记录 |
| 旧活动配置及其他经盘点确认的库 | `legacy_activity`等明确owner | 不因为不在Catalog中就漏迁或删除 |

schema名与表映射使用固定白名单；明确限定表名，固定安全 `search_path`。不能分别创建五个PG database照搬ATTACH，也不能把强一致操作拆成五个连接各自commit。

资源图片、字体、日志和不可变玩法配置不是关系表迁移目标；动态世界/邀请/房间等必须明确权威数据源。JSON兼容镜像不能在PG记录缺失时自动作为资产恢复依据。

### 3.2 类型与数据字段契约

| 数据 | PG类型/设计 | 不能做的事 |
|---|---|---|
| 灵石、修为、结晶、累计资产 | 无typmod `NUMERIC`＋有限整数校验；Python int/Decimal精确转换 | BIGINT一把替换、float中转、默默限制65位 |
| 次数、版本、页码等有限整数 | 根据真实范围选INTEGER/BIGINT | 将所有资产当计数器；未经分析设置非负CHECK |
| 原user_id/operation_id/action | 保留TEXT精确语义及原唯一键 | 将QQ/openid统一转int、忽略平台差异、默认trim/casefold后合并 |
| 请求payload/result_json/hash | 原TEXT/hash保留；查询需要时新增JSONB投影 | 转JSONB后重算hash或认定原请求是新操作 |
| 新事件时间和到期时间 | 明确 `timestamptz`、UTC存储；业务日期按 `Asia/Shanghai`计算并冻结 | 恢复时使用“今天”重归属原事件 |
| 历史TEXT日期 | staging保留原文，按字段审核转换 | 无时区日期直接猜UTC、无效字符串归零 |
| 原rowid/无主键记录 | 显式稳定来源ID及owner/table/rowid映射 | 用PG `ctid`替代历史rowid、随机去重 |

NUMERIC不是无限大：PG17无typmod整数部分上限131072位，索引也有尺寸约束。应用读写必须确认有限且为整数；固定 `NUMERIC(p,0)`会舍入，不是拒绝小数。

**整数资产计算统一使用Python int**：PG返回的Decimal在结果边界严格确认有限/整数后转int，避免在默认Decimal精度通常为28的上下文中对120位资产加减丢低位。费率、倍率和舍入保持原玩法合约；确需Decimal运算的路径必须显式定义精度/舍入，不顺手替换原战力算法。

Python3.11默认十进制int字符串编解码上限通常为4300位，低于PG理论范围；P0-A必须确定应用有效位数和编解码策略，覆盖JSON/hash/日志。超域值保留来源并明确拒绝或隔离，不用宽松解析归零，也不无证据承诺支持131072位。120位测试增加最低位及进位/借位，如 `10**119 + 37`加减1后余额、回执、hash一致，并验证应用编解码边界的明确拒绝。

### 3.3 历史数值与重复角色

现有精确数值可能为INTEGER、TEXT或ASCII十进制BLOB；默认超int64绑定字符串遇数值affinity又可能变REAL。`stone_num_exact`及precision state是结晶的既有精度契约，不能只迁旧 `stone_num`。

在冻结副本盘点：原存储类型、精确值、精度状态、空值、负值、非法值和可疑REAL。`abs(REAL)>=2**53`不能无证据认定精确；已丢低位不能从浮点格式“恢复”。保留异常清单，不统一清零，也不使用过早回执直接覆盖当前资产。

当前档案读取部分按最小rowid选有效行，签到对历史重复行又有不同处理。**不能直接给旧 `user_id`加唯一约束然后删到只剩一行。**导入保留原行与来源，隔离确认有效角色映射及冲突资产处理；新角色写入可用受评审的唯一映射约束。影响资产正确性的重复/精度冲突未解决前，相关账户不开放写入；不能靠导入脚本私自归并金额。

## 4. 后端改造与让项目真正启动

### 4.1 配置合约

以下是拟新增配置，**当前设置这些变量不会获得PG支持**：

| 配置项 | 计划语义 |
|---|---|
| `XIUXIAN_DB_BACKEND` | `sqlite`或`postgresql`；部署选择PG后不允许自动回退 |
| `XIUXIAN_PG_DSN_FILE` | 受限权限secret文件，包含目标连接信息；不写公开文档/日志 |
| `XIUXIAN_RUNTIME_ROLE` | `bot`、`maintenance`、`validation`；维护角色不得启动Bot/job/Web |
| `XIUXIAN_DB_POOL_SIZE` / `XIUXIAN_DB_MAX_OVERFLOW` | 初始6/2；总连接按Bot、Web、调度、维护预算核对 |
| `XIUXIAN_DB_POOL_TIMEOUT` | 初始0.5秒 |
| `XIUXIAN_DEPLOYMENT_ID` | 当前单写者部署身份，用于启动互斥和事务fence |
| `XIUXIAN_GAME_WRITES_ENABLED` | 发布写入屏障；必须拦住任务/Web/旧路径，不只handler |
| `XIUXIAN_DATA_DIR` | 资源与非DB配置目录，PG模式不能被当数据库文件目录 |

所有DB配置在旧模块加载前解析，进程内不可热切换。读取过程不导入会建库的包、不网络探测、不从未配置的默认路径读取SQLite；真正连接在启动阶段建立。

### 4.2 目标启动顺序

1. 注入受限配置、固定镜像与运行角色；资源在构建/发布准备阶段就绪。
2. 轻量bootstrap校验DB配置；旧模块导入仅登记功能，不创建连接/DDL/业务任务。
3. runtime选择统一provider，建立有界PG池，设置连接/锁/语句超时。
4. 校验目标database、schema版本及启用功能能力，不在正常Bot启动执行任意DDL。
5. 取得部署独占权和fencing身份，绑定新旧仓储及只读入口，禁止SQLite fallback。
6. 恢复PG权威状态和已审核的兼容投影；处理恢复门槛，而不是覆盖原世界状态。
7. Bot/适配器准备就绪，读服务可用后按发布屏障开放写；最后启动唯一调度及事件消费owner。
8. 关闭时停止接收和新任务，排空/记录在途操作，释放连接与owner；不把过期内存快照反写PG。

未知schema/owner、驱动缺失、DSN无效、DB不可用、版本不符：**启动或就绪失败**，不能在异常处理中“修复”为SQLite。

### 4.3 Provider、UoW和旧DAO的实施选择

- 保留领域和应用层同步接口；PG仓储采用Core表达式或明确的方言SQL，不把所有SQL靠正则自动翻译。
- 用统一provider提供只读session、事务、结果映射、schema检查和错误分类，Catalog保存逻辑owner。
- SQLite实现保留为兼容/离线迁移路径，PG使用独立方言，移除SQLite rewrite对PG锁及schema的影响。
- `Legacy*Repository`、service默认factory、旧 `get_conn()`和持久manager都通过同一provider；禁止默默建立第二套池。
- 内部调用传递同一UoW，嵌套仓储不能另开连接或自行commit；保存点的已知拒绝可回滚到完整业务边界。
- `sqlite3.Row`式索引、tuple、Mapping、rowcount、lastrowid、异常类型需形成合约。无主键查询和自增插入使用显式ID/RETURNING。
- 原migration checksum历史保留；新增PG基线/增量，不修改已发布SQLite函数内容使checksum漂移。
- 运行账号无DDL权限，迁移账号在维护角色执行DDL；正常只读接口不得自动建表或touch文件。

### 4.4 同步数据库不能堵塞消息循环

当前 `_dispatch()`及旧async handler中仍可能同步查库/结算。仅把scheduler的同步函数转线程，不能解决async函数内部阻塞。

拟增加统一有界执行边界：在4～8个DB工作线程中执行**完整应用计算/事务单元**，连接在该线程获取、提交/回滚、释放；Bot/事件解析和QQ发送留在原async上下文。不能把NoneBot的正常流程异常、matcher状态操作及未经确认线程安全的bot对象一起丢到线程。

先排查进程全局cursor/connection和mutable单例，再并行化；不能仅用 `to_thread`包装所有旧handler使原本共享连接同时运行。图片/外部下载另设有限任务池，批处理并发初始1～2。

初始普通DB业务队列上限256，队列等待≤0.5秒；超过时返回固定繁忙提示。单角色/单群防刷限流是准入保护，不代替数据库锁；hot key写不使用singleflight。`await asyncio.sleep(60)`本身不阻塞event loop，但长任务跨重启需要持久化到期状态/结算身份。

## 5. 多群数据正确性与关键结算协议

### 5.1 角色身份、群作用域与统一门禁

分离三种概念：

- transport identity：平台、Bot AppID/self_id、身份类型、外部ID。
- character identity：生效角色，可能经过化身/经授权伪装；同角色跨群仍共享资产。
- scene identity：群/私聊作用域，用于开关、路由、限流和群内游戏房间，不是资产锁唯一键。

不得无验证把QQ官方群member_openid、私聊user_openid和OneBot QQ号合并。新旧命令共同应用群/私聊开关、艾特、小黑屋、角色映射和调试准入。当前新签到原生matcher未显式复用旧 `Cooldown/check_user`，兼容路由的过滤也不能保证覆盖它；需要合约回归，而不是认为priority较高就安全。

### 5.2 版本化请求身份

当前新 `_message_id()`为 `prefix:event_id:user_id`，缺platform/Bot/scene；没有event ID时退化为 `prefix:user_id`，不适合作长期资产请求身份。

拟定义 `request_key_v2`包含namespace版本、平台、Bot身份、事件作用域/类型、稳定event ID、业务action和生效角色；用固定字段编码，不使用不可靠字符串拼接。记录规范payload hash，群号是否参与按事件ID作用域和业务scene明确定义。

旧回执操作号原样迁移，通过兼容查找/来源记录保留，不重算后当新请求再次执行。不能仅靠旧号模糊匹配跨Bot事件；无法确认namespace的遗留重放需只读核对/拒绝，不冒险执行。

无稳定事件ID：只读命令可执行；资产操作要求平台可重放稳定ID，或先持久化一次性请求令牌并让客户端复用，不能每次生成新UUID再宣称防重。真实适配器是否重送、何时确认消息必须实测；WS断线不自动等于平台会补发全部命令。

### 5.3 一次关键写入的目标协议

1. 准入后构造规范请求身份，在短事务内检查当前deployment写入fence。
2. 用唯一 `(operation_id, action)`原子登记请求，再锁定该操作行；相同payload终态返回原回执，异payload拒绝。
3. 新请求获得执行权；重复请求不能因为看到 `started`就同时执行业务。
4. 按全局锁层级获取需要的共享业务对象、角色、额度、库存等锁，锁后读最新状态并重新校验。
5. 在完整业务保存点内计算并写资产、状态、额度、永久业务回执、审计和outbox。
6. 已知拒绝回滚全部业务副作用，保留具体reason/subject；按合约写拒绝回执。成功与账本终态同事务完成。
7. 提交后再发送回复/处理外部效果，不把QQ HTTP/WS调用放入资产事务。

原子登记可用 `INSERT ... ON CONFLICT DO NOTHING`再锁行；重复请求等待须受超时控制，不把唯一键异常catch后继续使用已失败事务。业务终态单调，旧失败不能覆盖成功；reconcile完成必须带状态/version或执行代次条件。

对已有出关等三阶段账本，若不能一次合并，至少：永久业务回执为成功依据，started有独占租约，finish/failure使用CAS，恢复先读回执；不能只替换连接就保留无条件覆盖终态。需要补齐实际操作恢复handler，outbox恢复不等于主ledger恢复。

### 5.4 必须修复的并发热点

| 链路 | 静态发现/迁移风险 | PG保护与验收 |
|---|---|---|
| 奖池 | 先读pool后计算，无CAS覆盖pool；不同用户重复看到旧池 | 锁奖池单例行后读算写；participant唯一约束；奖池、角色奖金、回执同事务；守恒按实际奖金/入池规则验证 |
| 赠送 | 余额CAS已有，但每日额度先读后累加；反向赠送锁顺序不固定 | 同事务锁双方角色及当天额度，缺行先安全创建；最新额度判定；发送方减少=接收方增加+手续费 |
| 双修 | usage/邀请部分CAS，但角色属性和保护/关系快照未完全保护 | 固定顺序锁双方角色、关系/保护/次数；版本化更新避免覆盖其他活动结果 |
| 出关 | started、资产回执、finish分事务；迟到拒绝可能覆盖成功ledger | 同事务或租约+单调CAS；重复同消息只返回成功回执；CD清除与资产更新一起提交 |
| 拍卖/库存/礼包 | 靠先检查后写不能防最后一件或最后一次奖励竞争 | 锁标的/库存/领取唯一键；冻结与余额同事务；一件物品只能归属一个结算结果 |
| 每日任务/重置 | 部分已有日期ID，但多调度器及跨日补偿仍需确认 | 冻结business_date、周期run_id及批次游标；奖励效应与幂等回执同事务 |

这些是**源码缺口或从SQLite写串行迁到PG后需要证明的风险，不是本次实测事故**。资产锁不能仅按群，因为同角色跨群访问同一账户。

### 5.5 锁、异常与提交不明

默认READ COMMITTED，明确行锁/CAS/唯一约束，不全局使用SERIALIZABLE。制定所有入口统一层级：deployment屏障→操作身份→共享世界资源/标的→按稳定角色ID顺序的角色→按key顺序的额度/关系/库存→审计/outbox。需要不同层级的功能必须显式评审，禁止凭运行时请求顺序锁双方。

余额查询不使用 `SKIP LOCKED`；跳过锁定账户不能解释成不存在或余额为0。队列消费才使用 `FOR UPDATE SKIP LOCKED`。

只对明确回滚、可安全重放的deadlock/serialization failure重试整个事务最多1次，50～200毫秒退避并重读重算。余额不足、日期/权限拒绝、未知网络异常不盲重试。

COMMIT断线或工作线程超时不能认定未提交：标识结果待确认，用原operation_id新连接查永久回执，不能另生成号重新执行，也不能用record_failure覆盖可能成功的终态。

| 执行阶段 | 超时/查账的收敛合约 |
|---|---|
| 尚未开始 | 只有原子撤销排队成功才能回复“繁忙/未受理”；线程开始前检查撤销标记与deadline，禁止未受理后继续扣费 |
| 已开始执行 | 超时仅回复“结果待确认”，冻结原请求身份、payload与业务日期，不因上游取消释放执行权 |
| 查到永久业务回执 | 返回原终态，只补缺失账本/投影，不再次结算 |
| 新连接未查到回执 | 仍为unknown：原事务可能尚未提交，不判失败、不另号重试 |
| 确需重新执行 | 通过同一操作唯一登记/行锁排除旧执行，取得执行权后再次查回执和状态、重取业务锁，才决定返回或结算 |
| 遗留三阶段操作 | 先查永久回执，再用lease/generation/CAS恢复；仅凭started超时不能认定业务未提交 |

后台按原号主动核对，用户重放也走同一协议；超出恢复预算仍不可确认时保留unknown和安全定位号，进入受控人工核对。不能依赖QQ一定重送消息。

## 6. 世界状态、调度、文件与单写者

### 6.1 首版单进程不等于可以忽略并发

单Bot服务多个群，async任务、Web线程、DB执行器和调度仍能并发。`replicas=1/workers=1`是降低运行状态协调成本，不是替代第5节数据库保护。

启动另一个Bot、CLI维护工具或Web服务可能再次激活旧startup及job；维护角色必须不启动业务runtime，发布采用先停后启，不能滚动期间运行两套默认scheduler。

### 6.2 状态真值与扩实例前要求

| 状态 | 当前情况 | 首版要求 / 后续扩展 |
|---|---|---|
| 世界BOSS | 已有DB真值，还保留JSON、缓存和shutdown回写 | 保留真值/revision/回执；禁止陈旧整份缓存覆盖；兼容JSON单writer、不能回流资产 |
| 秘境 | DB世界状态与活动entry并存，文件fallback仍在 | 迁移活动/CD/回执；PG运行不能因缺行就使用旧JSON重建已结算状态 |
| 娱乐房间 | 已有持久化room，进程manager整份保存/恢复任务 | room version/CAS及到期状态；多实例前增加room owner或逐操作读真值 |
| 关系邀请 | 修炼邀请部分持久化，绑定邀请仍有内存字典 | 关系资格相关邀请、状态、有效期持久化；通知与业务分开 |
| 冷却/提醒 | 部分命令内存冷却、到期task，重启会丢 | 影响收益/资格的冷却和到期结算入PG；纯防刷可本地，但要说明重启/多实例边界 |
| 动态配置 | JSON/源码改写及包内运行文件 | 静态配置固定发布；动态群配置版本化；生产禁在线改代码 |

共享文件系统和进程 `RLock`不保证跨进程读改写，更不保证文件与PG共同提交。保留 `boss_info.json`等用户已有文件并备份，不为迁移盲删；将它们分类为配置、兼容镜像或受版本约束的权威数据。

### 6.3 单写者、调度与fencing

首版仅一个Bot/调度owner，增加启动互斥。可用专用PG连接持有会话级advisory lock，不能把持锁连接归还普通池；锁丢失时停止准入和新任务。

仅靠advisory lock/心跳仍不能防“旧进程锁连接断开但其他DB线程继续写”。拟增加版本化runtime-control及deployment epoch：**所有权威游戏writer**先取得控制行 `FOR SHARE`锁并验证epoch/write mode，再取得操作和业务锁；owner切换取得同一行 `FOR UPDATE`并推进epoch，等待已有写结束，旧epoch不得继续写。

`FOR KEY SHARE`不能替代 `FOR SHARE`，前者可能不阻止非键epoch列更新。所有writer遵循同一锁层级；普通日志等非权威观测不加入资产屏障，不把整个库变成全局串行锁。心跳单独记录，专用owner连接另外计入池外预算。

| Runtime role | 权限及启动合约 |
|---|---|
| `bot` | 唯一运行身份；权威资产/状态DML、调度、reconcile与维护型游戏任务经过同一fence；需要管理Web时沿用同一部署身份 |
| `maintenance` | 不注册或启动Bot/Web/任何worker；结构和数据维护必须处于封写窗口与独占控制下，先取得控制屏障再改数据 |
| `validation` | 生产目标仅只读；需要写fixture时只允许隔离数据库和独立writer身份，不复用生产epoch/凭据 |

仅设置 `legacy_startup=False`不能保证没有新job/worker；角色隔离须在完整生命周期生效，并在P0-B/P0-D验收。

周期任务按 `(job_name, business_slot)`登记，分批进度持久化；每日日期明确按上海时区，停机错过周期的补跑不能重复发奖。

outbox/reconcile先实现单消费者；若扩消费者，短事务领取pending、写owner/lease_until/generation后提交，执行时不持长DB锁，完成时验证generation。下游业务效应与效应回执同事务；崩溃租约到期后重领。外部QQ消息通常至少一次，发送后未确认的崩溃窗口不能承诺exactly-once。

## 7. 接口调用、超时、缓存与降级设计

以下为拟新增/调整的合约，尚未实现。公开聊天指令名称/参数原则上保持，新增公共RPC数量为0；现有Flask health保留，另为Bot8080注册两个独立私网探针，不依赖管理面板。QPS采用第1节假设，单次预算不逐项无限叠加。

| 接口/边界 | 类型、上下游与串并行 | 超时预算 | 缓存/并发策略 | 失败处理 |
|---|---|---|---|---|
| `DatabaseProvider.open_uow` | 关键：应用→池→PG；事务内串行 | 池等待0.5秒、建连2秒，纳入caller5秒预算 | 会话不缓存；初始pool6+overflow2 | fail-closed，不回退SQLite；池耗尽告警 |
| `CommandGate.resolve` | 关键：事件→权限/角色→应用；有依赖串行 | 整体0.5～1秒目标 | 资格/资产不靠TTL缓存；群配置短TTL+版本失效 | 固定具体拒绝；未知异常定位号 |
| `AssetSettlement.execute` | 关键：请求→锁→资产/回执/outbox→commit | 普通锁等待0.5秒、语句2秒、事务目标3秒；overall5秒 | 无写singleflight；同连接串行，行锁/CAS | 回滚业务副作用；commit unknown查原回执 |
| `ProfileOrRank.query` | 角色资格关键、榜单非关键 | 单次1～2秒 | 最新资产直接查；榜单可1～3秒TTL+抖动+版本失效，热读singleflight | 榜单Warn+带过期标识缓存/暂无数据；资产不伪造默认余额 |
| `Outbox.claim` | 提交后恢复链；短事务领取→释放→效应 | DB批次1～2秒，外部调用独立1～3秒 | 批次初始50、消费者1、generation领取 | pending/dead保留，指数退避上限及重试耗尽告警 |
| `Scheduler.run_slot` | 周期写关键；租约/唯一slot→批次 | 单批普通事务1～3秒，整个job单独总预算 | 每job唯一owner，批次游标；依赖串行 | 记录失败可补跑，不重新结算已完成slot |
| `MigrationRunner.apply_pg` | 维护关键：schema锁→DDL→校验 | 每步和总窗口由演练确定，有限等待 | 单维护owner，版本checksum | 结构失败停止就绪，不Bot自动修DDL |
| `Transfer.validate` | 切换关键：冻结副本→目标→对账 | 批次/总量/磁盘预算实测 | 有界分批、稳定键断点；独立冻结owner可有限并行 | 校验不符不开放写，保留异常清单 |
| `/health/live`、`/health/ready` | 运维非业务：进程/loop；池/schema/owner/write mode/任务 | 1秒探针，避免高频重查询 | 简短TTL就绪结果；不读玩家资产 | readiness失败关闭新写；liveness不因短暂DB故障无限重启 |

`statement_timeout`不是整个事务总超时：需要执行器总体deadline、短事务、每语句剩余预算及idle transaction限制协同。调用取消不证明线程和commit已停止。

非关键外部音乐/媒体失败不阻塞主游戏，限流/熔断/超时并Warn降级。主游戏DB失败不能返回虚构资产。metric维度仅backend、owner、动作类型和有限错误类别，不用群/用户/operation_id作高基数维度。

## 8. 从本地数据到PG的迁移步骤

### 8.1 工具契约：不得假装现有CLI已支持

计划在受控维护入口新增以下能力，具体命令/参数实现时确定，不提供当前可直接运行的假命令：

| 工具阶段 | 输入 | 输出/可重跑条件 |
|---|---|---|
| `inventory` | 指定冻结副本、源码版本、路径清单 | owner/table/column/index/trigger、行数/型分布/精度异常；默认不输出个人数据 |
| `apply_pg_schema` | 维护身份、审核版本 | PG migration历史、类型/权限/索引校验 |
| `export_snapshot` | 不可变SQLite集合+JSON清单 | 有界批次及规范值/hash/source id；敏感目录权限受限 |
| `import_staging` | 已冻结snapshot_id、目标空staging | 断点/checksum；重复批次内容不同拒绝，不无条件upsert覆盖 |
| `validate` | 源/目标清单与映射 | 键集/逐行hash/守恒/精度/回执/事件及排序报告 |
| `finalize` | 全部校验通过、序列与writer身份 | 可启动目标版本，仍保持封写验收 |
| `reverse_or_recover` | 目标冻结点与审核回退策略 | 一致反向转换/前向修复；不得只恢复一份余额表 |

当前 `manifest/health/migrate/reconcile/backup/restore/serve`仍围绕现有runtime；`health/dry-run`也不能默认认为无副作用。维护角色及新工具实现后，才能按本节执行。

### 8.2 隔离演练：先证明新项目能跑

1. 创建独立虚拟环境或镜像，固定源码commit和新依赖；不修改本机共享Python、不覆盖现有 `xiuxian-local`。
2. 准备隔离PG和最小权限账户；PG17补丁锁定，真实引擎测试不以SQLite内存库代替。
3. 空目标执行PG基线迁移，Bot账号只做schema readiness；空目录PG模式启动必须不生成本地业务 `.db`。
4. 先用合成fixture验证L2主线，再导入授权的冻结副本验证历史兼容；测试账号/数据不写真实玩家库。
5. 两阶段验证：handler/应用集成压测验证结算和循环；获授权的测试Bot/群验证真实QQ匹配、重送、限流、图片与回复。数据库压测不能证明QQ官方/NapCat吞吐。
6. 注入数据库断线、statement timeout、死锁、重复消息、进程在commit前/后退出、worker超时、跨日恢复及重启场景。
7. 验证故障时无SQLite fallback、无未授权自动DDL、无过期缓存回写真值。

### 8.3 正式迁移维护窗口

1. 取得发布/DDL/停机授权，固定目标镜像摘要、配置、迁移清单和回滚门槛。
2. 暂停入站写与所有Web writer、调度、消费、外部实例，排空在途请求并核对结果待确认操作。
3. 冷备份全部SQLite/WAL相关集合、JSON、配置、凭据、旧代码和资源清单到权限受限新目录，校验源/副本；不覆盖旧备份。
4. 在冻结副本检查完整性、重复主键/rowid、精度冲突、待reconcile/outbox及动态文件归属；无法确认的数据不凭猜测修复。
5. 维护工具建PG结构、staging导入、验证，保留原回执/hash/事件状态和来源映射，校准sequence。
6. 使用目标代码以封写模式启动，关闭一切可能自动发奖/重置的job，确认owner/DB/schema/角色及群开关正确。
7. 完成只读对账和受控可回滚测试环境结果复核；真实库不以随意游戏写入做冒烟。
8. 唯一目标开放写，旧SQLite进程保持停止，再有序恢复唯一scheduler/outbox；先少量已授权群，再扩大。
9. 发布记录包含实际迁移耗时、精度/重复行处置、校验hash、恢复点和真实适配器结果；没有实测不填“通过”。

新增PG写入后不能随机按群切回SQLite，因为同角色跨群共享资产。按群灰度是准入和负载灰度，不是多数据库双写。

### 8.4 回滚与备份恢复

- **目标尚未写入**：停止目标，恢复同冻结点旧版本、全部SQLite和文件/配置，确认原单写者后再启。
- **目标已写入**：再次冻结并备份目标，采用演练过的反向导出/增量重放或前向修复。没有反向能力时保持维护，不能直接恢复旧快照丢掉新交易。
- 反向写回SQLite需使用精确编码，保留所有owner、成功回执、ledger/outbox及动态状态；PG大NUMERIC不能直接落入SQLite数值affinity。
- 首版优先前向修复＋只读验收窗口，不承诺上线后“一键无损切回”。

生产PG使用一致性备份＋WAL归档/PITR；配置、动态非DB文件及镜像摘要另备份到异地受限存储。现有SQLite backup API、文件替换、VACUUM、`.recover`在PG模式禁用。恢复必须实际演练，不能仅检查备份文件存在。

## 9. 上线部署编排与安全

### 9.1 首版运行单元

| 单元 | 数量 | 部署要求 |
|---|---:|---|
| PostgreSQL | 一个权威写库 | 内网访问、独立持久盘、磁盘/备份监控；HA依赖基础设施另评审 |
| 维护迁移工具 | 临时1 | 单次运行、DDL账号、独立role，不启动Bot/Web/job |
| NoneBot游戏进程 | 1 | workers=1、无reload、固定commit；所有群复用该进程 |
| APScheduler/消费 | 一个owner | 可先同Bot进程；不额外启动第二套默认runtime |
| 管理Web | 默认关闭；确需时受控1 | 内网/隧道+强认证；不要直接公开5888 |
| QQ接入 | 按实际适配器 | 私网OneBot token或官方协议校验、单连接owner；真实平台速率独立评估 |

现有compose只包含Bot、数据/日志挂载和 `latest`镜像；Dockerfile是运行底座，还需要插件源码。生产必须固定包含目标代码的镜像或只读版本挂载，校验没有运行占位插件，不能只拉底座就认为完整游戏已部署。

启动资源包/字体在镜像或发布准备阶段处理，关闭自动pip和在线更新；当前代码会写包目录的部分状态，先迁出/改成受控镜像，再宣称代码完全只读。

### 9.2 健康与发布策略

**现有管理Flask app已经有 `/health/live`和 `/health/ready`**，当前live是静态alive、ready依赖生命周期完成报告；它们不证明PG可用，也不等同于NoneBot8080上的路由。

本次计划在**Bot进程的FastAPI主服务8080**中注册独立 `/health/live`、`/health/ready`探针，仅本机/私网可达，不依赖默认关闭的5888管理面板，也不为health启用全部管理路由。ready核对DB、schema、唯一owner、启用功能和写入屏障，并分层报告QQ连接；维护封写可报告“验证就绪”，但游戏写入ready必须失败。

探针采样有有限预算和过期失效，不读取玩家资产、不因缓存永久显示ready。当前Docker healthcheck访问8080根路径；该路径不一定返回200，不能作为业务ready证据。新探针不使用未开放的 `/openapi.json`，也不以5888登录页可访问代表QQ游戏可玩。

首版先停后启/Recreate，不做有重叠Bot的滚动更新。关闭准入→排空/确认→停止旧进程→维护→启动唯一目标→ready→恢复流量。readiness失败关闭新写但保留查询结果和定位，不能通过无限restart造成消息重放风暴。

### 9.3 安全上线P0

静态发现旧登录只验证管理员ID、新Web存在开发secret回退及基于请求头角色判定等边界；本次没有访问、利用或实测这些入口。

- 未加强认证前不公开管理面板，内网也要求凭证认证；管理员ID不是秘密，Host白名单和CSRF不是身份认证。
- 如需要Web：独立强认证、有效会话secret、Secure/HttpOnly cookie、CSRF、授权审计；身份头仅由可信认证代理设置，必须移除客户端同名头，应用不能直接信任任意 `X-Role`。
- 暂停数据库控制台的直接改/删、terminal、在线更新/恢复、源码配置改写等绕过业务事务能力；维护改数据通过审核工具及完整回执。
- 业务DB账号最小DML权限，维护/备份分账号；DSN、openid和玩家数据不进普通日志/公共文档。
- 公网仅暴露明确需要的接入服务，验证平台协议签名/token及速率；PG5432与管理端口不直接公网开放。

## 10. 实施批次、工作量与门禁

### 10.1 分批交付与Checkpoint

每批提供可独立部署的代码/工具和隔离验收，不要求每批立刻把真实资产切PG。默认SQLite继续服务直到全覆盖切换门槛达成。

| 批次 | 交付 | 可跑/验证结果 | Checkpoint |
|---|---|---|---|
| P0-A：契约与启动收敛 | 实际import/DB/功能清单、轻量配置、lazy manager、统一gate/identity | SQLite基线兼容，导入无DB写；PG配置错误封闭失败 | Reviewer确认范围、数值、重复角色和恢复语义 |
| P0-B：PG后端与基线 | provider/UoW/数值/方言/DDL、维护role、禁止fallback | 隔离空PG完整启动与ready；旧DAO仍未适配则功能不可达 | 真实PG测试、原SQLite相关组、权限/导入门禁 |
| P0-C：主线与关键资产 | 注册/签到/奖池/修炼/出关/突破、赠送等纵向切片 | L2主线及重复/并发/提交不明测试 | 不变量、终态单调、锁顺序、失败具体reason |
| P0-D：发布功能全覆盖 | 所有计划启用玩法、Web/任务/状态、恢复、单owner | L3多群与所有发布功能PG回归；零隐藏SQLite资产写 | 按功能逐项签收，不以全量插件加载日志代替 |
| P0-E：迁移与恢复工具 | staging断点/全量对账、备份/反向策略及恢复 | 冻结副本从SQLite到PG的可重复演练 | 校验一致、恢复时间证据、增量后回滚限制 |
| P0-F：容量与安全 | 有界执行器、性能、管理认证、不可变发布、告警 | L4隔离压测、测试群协议冒烟、恢复演练 | 指标达标、无P0风险、正式发布授权 |
| P1：扩实例 | 群/房间owner、全局限流、分布式租约、状态无文件真值 | 在独立测试证明多worker一致后再扩 | 未通过前始终replicas=1 |

粗略工作量仅供排期：主线PG试跑约4～6工程人周；完整玩法覆盖、历史迁移、安全与恢复约再6～12人周。若发现更多动态SQL/历史数据问题可能增加；多实例扩展不含在此估算。须在P0-A形成真实调用/表清单后重估，不能用这些数值承诺交付日期。

### 10.2 并发/故障验收矩阵

| 场景 | 可判定结果 |
|---|---|
| 同事件并发100次 | 最多一次主效果，重放结果一致；ledger与永久回执一致 |
| 不同群/Bot同message_id | 请求身份不碰撞；同角色真实新操作仍正确竞争资产 |
| 同角色跨群100个扣费请求 | 成功总消费≤可用余额/适用额度，无负值或丢更新 |
| 双向赠送、日额度边界 | 双方与手续费守恒、额度不越限；锁冲突可控，无部分提交 |
| 多用户同奖池 | 入池/奖金/余额与实际规则守恒，不重复消费同旧pool |
| 双修与修炼/保护修改并发 | 次数/关系/资格一致，角色属性不被旧快照覆盖 |
| 同出关重放与关闭进程 | CD/资产/回执只结算一次；旧失败不能覆盖applied |
| 最后一件物品/最后一次礼包 | 唯一赢家，其他具体拒绝；无资产或库存残留 |
| 跨日补偿与停机补跑 | 原业务日期/事件时间保持，任务slot不重复奖励 |
| PG故障、池/锁超时 | 明确拒绝或结果待确认，零本地业务 `.db`新建/写入 |
| commit前后断线/进程退出 | 回执证明最终状态；恢复不另号重复执行 |
| 查空时原线程仍执行 | 保持unknown，通过原操作锁排除旧执行后重新查询，不因暂时不可见判失败 |
| 队列撤销与线程启动竞争 | 已回复未受理的任务不再执行；开始后仅结果待确认，不重置身份 |
| worker租约失效/旧部署线程 | fencing阻止旧epoch写入/过期完成；不是仅心跳检测 |
| 超int64/120位/历史REAL/BLOB | 精确值、低位及进位/借位、排序、回执/hash一致；编解码超域明确拒绝，不归零 |
| 管理/任务/旧factory | 无PG之外的隐式写、DDL或未认证管理路径 |

此外逐项验证基础主线、宗门/地图/宠物/交易/副本/活动等**实际计划发布功能**，保留原规则与历史回执。未适配娱乐或高阶功能可明确列为关闭，但必须保证其导入、job和路由不可达；如果目标是原项目完整玩法，上线前必须全部完成。

### 10.3 测试、质量与报告

复用现有相关测试，如数值、灵石修炼、签到、赠送、出关、attached UoW、outbox和备份合约；新增PostgreSQL真实集成及多群压力/故障测试。mock和SQLite内存库不足以证明PG锁、DDL、异常中止、索引、collation和网络提交语义。

开发中只跑直接相关组，整批稳定后汇总影响回归。构建/测试/格式/lint先检查Makefile；没有相应target才按项目现有配置执行。新增重要逻辑测试覆盖目标≥85%，但不得编造现有覆盖率。

性能使用同fixture before/after，报告指令混合比例、DB查询量、CPU/IO/内存、连接队列、锁等待、loop lag、P95/P99、outbox age及错误分层。不得把正常拒绝、平台限流、DB异常混成一个“成功率”。

所有门禁、Reviewer完整报告和演练证据形成后，才进入正式部署；本方案不是实现已完成或review通过标记。

## 11. 架构自检与变更影响

### 11.1 架构规范合规自检

状态表示方案已覆盖，**不代表代码已实现**。

| 项目 | 状态 | 约束 |
|---|---|---|
| 分层与依赖 | 已覆盖/待实现 | adapter薄、应用事务边界、仓储/数值/方言基础设施；不全仓ORM重写 |
| 并行与限界 | 已覆盖/待实现 | 无依赖只读可并行，共享事务串行，线程/池/队列有上限 |
| singleflight | 已覆盖/待实现 | 仅非关键热读，写使用幂等/锁，不合并扣费 |
| 缓存失效 | 已覆盖/待实现 | 资产不靠缓存；配置/榜单短TTL、抖动、版本或提交失效 |
| 超时/重试 | 已覆盖/待实现 | caller、池、锁、语句、事务分层；明确回滚整个事务最多1次 |
| 可用性/降级 | 已覆盖/待实现 | PG失败不SQLite fallback；非关键外部服务和榜单Warn降级 |
| 一致性/幂等 | 已覆盖/待实现 | 请求namespace、唯一键、终态CAS、fence、回执/outbox与资产边界 |
| 类型与错误 | 已覆盖/待实现 | 精确整数、历史精度状态、specific reason/subject及安全定位号 |
| 测试/性能 | 已覆盖/未执行 | PG真实引擎、历史副本、故障、同fixture压测，不作未验证声明 |
| 安全/监控/发布 | 已覆盖/待实现 | 低基数指标、强认证、账号分权、授权DDL、单写者和恢复门槛 |

Go专用errgroup/GORM/tRPC不直接用于本Python项目，落实同等的并发、分层、超时、错误和测试原则。

### 11.2 影响评估

- **接口数量**：既有678入口是此前静态指令口径，不等于678个DB写接口；实施前按启用功能追踪。计划公开指令名/参数不变，调整已有Flask health合约并新增Bot主服务独立私网探针2个，其余维护能力不公开。
- **兼容性**：角色跨群共享、旧operation_id、精确数值、日期、回执和原玩法保持；身份归并/重复角色治理需专项审批，不能混进迁移脚本。
- **灰度**：功能与群准入灰度，不能同账户部分写SQLite部分写PG。
- **DDL**：需要PG基线/约束/索引/owner控制/新请求或租约字段，新增历史不改旧迁移checksum；维护授权后执行。
- **回滚**：封写验收前旧配对快照；PG新增写后冻结、反向或前向恢复，不能只回退镜像。
- **未决外部信息**：真实数据量/质量、目标PG与机器、停机/RPO/RTO、QQ适配器和群流量、最终发布玩法清单；本次不索取凭据，不因尚缺信息停止文档交付。

## 12. 源码定位与官方依据

以下行号基于本次基线，便于实施前复核；它们是事实证据，不是已改造位置。

| 主题 | 源码证据 |
|---|---|
| 先旧加载、后新hook | [主插件初始化：102～122](../../nonebot_plugin_xiuxian_2/__init__.py#L102) |
| Context固定文件Catalog | [context：42～51、132～142](../../nonebot_plugin_xiuxian_2/bootstrap/context.py#L42) |
| 运行services/job初始化 | [plugin.py](../../nonebot_plugin_xiuxian_2/plugin.py)；database/migrations/repositories/jobs/web各阶段 |
| 固定SQLite及改写 | [旧db_backend](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_utils/db_backend.py) |
| 新事务及跨文件 | [UoW](../../nonebot_plugin_xiuxian_2/infrastructure/database/uow.py)、[attached UoW](../../nonebot_plugin_xiuxian_2/infrastructure/database/attached_uow.py)、[coordinator](../../nonebot_plugin_xiuxian_2/infrastructure/database/coordinator.py) |
| 导入期旧manager | [xiuxian2_handle.py](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_utils/xiuxian2_handle.py)；全局TradeDataManager及传承manager |
| 新事件号/同步build | [commands：49～56、87～120](../../nonebot_plugin_xiuxian_2/adapters/nonebot/commands.py#L49) |
| 旧角色/化身/黑名单 | [utils：420起](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_utils/utils.py#L420)、[Cooldown](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_utils/lay_out.py) |
| 原档案首rowid | [profile_repository：26～38](../../nonebot_plugin_xiuxian_2/features/info/profile_repository.py#L26) |
| 原ledger开始/完成 | [ledger：142～198](../../nonebot_plugin_xiuxian_2/infrastructure/database/ledger.py#L142) |
| 原出关资产与回执 | [closing_repository](../../nonebot_plugin_xiuxian_2/features/buff/closing_repository.py)、[buff application](../../nonebot_plugin_xiuxian_2/features/buff/application.py) |
| 奖池先读后覆盖 | [lottery_application：40～67](../../nonebot_plugin_xiuxian_2/features/sign_in/lottery_application.py#L40)、[repository：62～68](../../nonebot_plugin_xiuxian_2/features/sign_in/lottery_repository.py#L62) |
| 赠送额度/余额CAS | [stone_gift repository：129～202](../../nonebot_plugin_xiuxian_2/features/stone_gift/repository.py#L129) |
| 双修资产与关系 | [partner_cultivation_repository](../../nonebot_plugin_xiuxian_2/features/buff/partner_cultivation_repository.py) |
| 数值和结晶shadow | [numeric.py](../../nonebot_plugin_xiuxian_2/core/numeric.py)、[impart migrations](../../nonebot_plugin_xiuxian_2/features/impart/migrations.py) |
| 世界BOSS/秘境兼容状态 | [old_boss_info](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_boss/old_boss_info.py)、[rift jsondata](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_rift/jsondata.py) |
| 房间与邀请 | [room_repository](../../nonebot_plugin_xiuxian_2/features/entertainment/room_repository.py)、[room_restore](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_entertainment/mod/room_restore.py)、[partner.py](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_buff/partner.py) |
| 队列与调度 | [reconcile](../../nonebot_plugin_xiuxian_2/infrastructure/database/reconcile.py)、[scheduler runner](../../nonebot_plugin_xiuxian_2/infrastructure/scheduler/runner.py)、[void jobs](../../nonebot_plugin_xiuxian_2/features/void_realm/jobs.py) |
| Web认证边界 | [旧pages：32～45](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_web/pages.py#L32)、[新app：62～83](../../nonebot_plugin_xiuxian_2/adapters/web/app.py#L62) |
| 维护/备份 | [backup.py](../../nonebot_plugin_xiuxian_2/infrastructure/database/backup.py)、[cli.py](../../nonebot_plugin_xiuxian_2/cli.py)、[旧资源与恢复](../../nonebot_plugin_xiuxian_2/xiuxian/xiuxian_utils/download_xiuxian_data.py) |
| 当前部署底座 | [Dockerfile](../../docker/Dockerfile.base)、[compose](../../docker/docker-compose.yml)、[bot.py](../../docker/bot.py) |

官方资料：

- [PG17 schemas](https://www.postgresql.org/docs/17/ddl-schemas.html)：同database多schema、限定表名与search_path安全。
- [PG17 NUMERIC](https://www.postgresql.org/docs/17/datatype-numeric.html)：精度、舍入及特殊值边界。
- [PG17事务隔离](https://www.postgresql.org/docs/17/transaction-iso.html)：READ COMMITTED及整个事务重试。
- [PG17显式锁](https://www.postgresql.org/docs/17/explicit-locking.html)：行锁、死锁顺序、advisory lock会话与事务边界。
- [PG17 SELECT](https://www.postgresql.org/docs/17/sql-select.html)：SKIP LOCKED适用于队列，不用于一般一致资产读取。
- [SQLite ATTACH](https://www.sqlite.org/lang_attach.html)：WAL跨文件崩溃原子性限制。

**发布决策：先证明“唯一权威PG＋完整入口覆盖＋关键结算正确＋可恢复”，再扩大接入群数；仅换数据库或仅加载成功，都不能作为多人并发安全上线依据。**
