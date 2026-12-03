# 技术架构分析 05：Web、消息与调度架构

> 基线与验证限制见 [00](技术架构分析-00-总览与阅读导航.md)。本篇只做防御性安全分析，不执行访问、攻击验证或真实管理操作。

## 1. 两套 Flask app 的真实关系

### 1.1 旧全局 app：正常 NoneBot 路径的实际监听入口

`xiuxian/xiuxian_web/core.py` 创建共享全局 Flask app；旧页面/API通过装饰器或蓝图登记到它。`xiuxian_web/__init__.py` 的 legacy startup callback 使用 `make_server(..., threaded=True)`，启动 daemon 线程监听。

- 旧监听开关来自 `XIUXIAN_WEB_STATUS`，默认启用。
- host 复用 NoneBot driver host。
- port 来自 `XIUXIAN_WEB_PORT`，默认 5888，并检查范围。
- server 关闭与线程 join 由 legacy shutdown bridge 管理。
- startup 捕获异常仅记日志，不向新 lifecycle 抛错。

```52:67:nonebot_plugin_xiuxian_2/xiuxian/xiuxian_web/__init__.py
def start_web_server() -> None:
    global _server, _server_thread
    if _server is not None or not _web_enabled():
        return
    initialize_web_storage()
    host = str(HOST)
    port = int(PORT)
    server = make_server(host, port, app, threaded=True)
    thread = threading.Thread(
        target=server.serve_forever,
        name="xiuxian-web",
        daemon=True,
    )
    _server = server
    _server_thread = thread
    thread.start()
```

### 1.2 新 app factory：对象已装配，不等于已接替监听

`adapters/web/app.py:create_app()` 创建另一套 Flask 对象、注册新 v1 API / 页面 / feature 蓝图。`plugin.py` 的 WEB 阶段将它放入 `context.web_app`，**没有在此绑定 socket 或挂到 NoneBot ASGI**。

正常 NoneBot 启动不是自动同时监听两个 app；新 factory 的运行对象存在，不代表旧 app 的路由已经被替换。manifest 的 `web_enabled` 与旧环境开关不应混用。

### 1.3 CLI `serve` 的独立边界

`cli.py` 在 `asyncio.run(startup(context))` 后调用新 app 的同步 `run()`，默认监听 `127.0.0.1:5888`。`serve` 允许 legacy startup：如果旧 Web 模块确已加载并启用，会有双启动/端口冲突条件；这不是无条件必现。

`asyncio.run()` 返回后启动循环关闭，startup 创建的异步 worker 不能自动视为在 Flask 主循环中继续运行。

**架构判断**：应明确唯一 HTTP 监听者、transport 挂载方式与 worker 宿主；readiness 要检查实际服务能力，而不是仅“create_app 返回成功”。

## 2. Web 请求与业务调用

### 2.1 新 Web 请求生命周期

```mermaid
sequenceDiagram
    participant B as 浏览器或管理客户端
    participant A as 实际挂载的新Flask app
    participant G as Host/权限/CSRF guard
    participant F as Feature application
    participant R as Repository/UoW
    participant O as 响应与审计
    B->>A: HTTP / request_id / 可选operation_id
    A->>G: Host allowlist / 权限 / 写请求CSRF
    alt 拒绝
        G-->>B: 4xx / request_id
    else 接受
        G->>F: DTO与请求元数据
        F->>R: 只读或事务用例
        R-->>F: 业务结果或DomainError
        F->>O: api_success / api_error
        O->>O: X-Request-ID / 日志 / 写请求audit
        O-->>B: HTTP响应
    end
    Note over A,O: 该图只描述新app被实际挂载时；不替代旧监听链路
```

新 app绑定 `request_id`、可选 operation/job/user scope，写响应尝试写审计；审计异常不把已成功响应转成 500，但存在静默记录失败的风险。

### 2.2 v1 数据目录与 reconcile

- `GET /api/v1/database`：登记库存在性/可写声明，返回文件名而不是完整绝对路径。
- `GET /api/v1/database/<key>/tables`：已知 key → `readonly_query()` → SQLite schema。
- `GET /api/v1/reconcile`：默认主库 pending operation / outbox / dead 状态。
- `POST /api/v1/reconcile`：admin + CSRF → 主库 `ReconcileService.run()` → 组合根已注册 handlers。

此 reconcile 入口不是允许任意 SQL，也不是所有五库+JSON+所有历史回执的全量数据修复器。

### 2.3 数据库管理控制台

旧数据库页面进一步调用 `DatabaseConsoleApplication` → `DatabaseConsoleRepository`；后者注入旧 providers / connection_factory / execute_sql / identifier quote。

- 表/字段从登记或动态发现的结构解析；分页与搜索有边界。
- 参数值绑定，标识符经 quote helper。
- 行编辑/删除/批量加减属于通用数据库工具，**不自动经过对应玩法的资格、资产账本、业务回执、缓存失效与补偿流程**。
- 允许编辑字段、批量整表、危险表和精确大数处理需按实际 policy 核对；“参数化 SQL”只解决部分注入风险，不等于业务一致性安全。

**建议**：经济与关键状态修改优先使用领域管理用例；通用控制台默认只读，危险写需范围预览、确认、备份、操作身份与不可丢失审计。

## 3. 身份与权限边界

### 3.1 旧全局 app

| 控制 | 源码事实 | 风险边界 |
|---|---|---|
| 管理员来源 | NoneBot `superusers` | 部署为空时不应视为安全默认 |
| 登录 | 管理员 ID 成员检查后设置 session | 不等价于密码、平台身份验证或 SSO |
| 空管理员集合 | `is_admin_logged_in()` True；before-request 填入 local 身份 | 函数本身没有限制此放行只对回环地址生效 |
| 端点权限 | 未声明权限的真实端点拒绝；公网/本地上传/管理/终端分级 | policy 覆盖不等价于身份可信 |
| Host | 配置 allow-list；空列表不检查 | Host 校验不是网络隔离或身份认证 |
| CSRF | 默认写请求校验；本地图片上传存在特例；可配置关闭 | CSRF不能补足 ID 登录认证强度 |
| terminal | 已启用 Web auth 时检查授权时限；auth 关闭时直接认为有效 | 终端是系统执行边界，应默认关闭/受限网络 |
| session key | 支持环境/配置、持久化随机值、失败时临时随机 | 应核对权限与配置，不读取实际密钥 |

```220:228:nonebot_plugin_xiuxian_2/xiuxian/xiuxian_web/core.py
def is_admin_logged_in() -> bool:
    if not ADMIN_IDS:
        return True
    admin_id = session.get("admin_id")
    return bool(admin_id and admin_id in ADMIN_IDS)


def web_auth_is_enabled() -> bool:
    return bool(ADMIN_IDS)
```

### 3.2 新 factory

| 控制 | 源码事实 | 风险边界 |
|---|---|---|
| session key | 未配置时使用固定开发默认值 | 不适合可访问的生产管理面；需启动时拒绝缺失或强制随机密钥 |
| role | `session.role or X-Role`，admin/superuser 被接受 | resolver 自身未验证请求头来自可信代理 |
| user/public | 直接 True | 名为 user 不意味着已验证玩家身份或数据归属 |
| 登录页 | 管理员 ID + CSRF，来源为配置/环境/driver | 新页面依然不是强身份认证 |
| Host | 默认 localhost/loopback，独立 `HostPolicy`，能处理 IPv6 | allow-list 不应被当成身份授权 |
| 审计 | request ID、耗时、操作元数据；写请求尝试数据库审计 | actor/operation等来源部分是客户端提供，未必可信 |
| guard | DomainError映射4xx；未知异常固定500 | 部分 ValueError/TypeError/schema消息仍带原异常文字，须审查安全性 |

```79:85:nonebot_plugin_xiuxian_2/adapters/web/app.py
    def has_permission(required: str) -> bool:
        if required in {"public", "user"}:
            return True
        role = session.get("role") or request.headers.get("X-Role", "")
        return required == "admin" and str(role).casefold() in {"admin", "superuser"}

    app.config["XIUXIAN_PERMISSION_RESOLVER"] = has_permission
```

### 3.3 防御建议

这些是源码风险，不是已确认公网暴露：

1. 管理端默认绑定回环/受限网段；反向代理强身份认证。
2. 空管理员集合 fail-closed；显式本地开发模式与生产模式区分。
3. 外来角色/用户/任务元数据不直接用于授权；可信代理负责剥离并重新签发。
4. 强制 production session secret；HTTPS 下 Secure cookie；CSRF 不可默认关闭。
5. 终端/更新/数据库写入/备份恢复分权限，强二次确认，日志与操作对象最小化。
6. app factory 与旧 app的策略统一前，分别做身份/权限/CSRF/敏感操作测试。

## 4. 前端与 API 契约

旧面板主要使用 Flask template、原生 JS、页面/局部导航、fetch 与缓存；新面板有独立页面和 v1 API，不是统一 SPA 或独立前端服务。

关键边界：

- 模板/原生 JS 混合旧 API 与新 `/api/v1` 路由，迁移时应同时更新调用方与返回形状。
- 一些旧页面缓存默认约 120 秒，仅用于展示，不应缓存资产写入结果或授权状态。
- JavaScript Number 对大整数不精确；服务端精确回执仍可能被前端转换破坏。
- 新/旧 api_error wrapper 的参数与形状不同，不能只重命名 URL。
- GET logout、旧表单写入、fetch CSRF headers 需要逐路径核对，不假定 guard 全覆盖。

## 5. 消息通道与适配能力

`NoneBotMessageGateway` 把 ReplyPlan 适配给既有 `MessageDeliveryService`，底层仍复用 QQ / OneBot 兼容发送器。

支持群聊/私聊、频道群/频道私信；reference/source message、增强 Markdown/图片/按钮等能力按 scene 与 capability 选择。不是所有平台都支持同一载荷。

### 投递可靠性

- `SendRequest` → scene 分发 → adapter 发送 → `SendResult`。
- QQ group/private 自动生成 `msg_seq` 时，仅特定序号冲突可有限重试，默认最多 3 次额外尝试；不是所有发送错误都重试。
- 平台审核返回可能是 `pending_audit`，支持限定时间的结果查询。
- 错误分类为 `DeliveryError(kind, retryable, ...)`；业务提交与投递错误分开。
- 消息记录、撤回任务与媒体转换是附加能力，不应当作原资产事务的可回滚步骤。
- `message.db` 记录与 domain outbox 不是覆盖全部玩家回复的持久化发件箱；没有“消息必达”保证。

```mermaid
sequenceDiagram
    participant H as Handler
    participant G as NoneBotMessageGateway
    participant D as MessageDeliveryService
    participant C as Capability/Media
    participant A as 平台adapter
    H->>G: ReplyPlan
    G->>C: 内容与媒体适配
    G->>D: SendRequest
    D->>A: 按scene发送
    alt 可识别msg_seq冲突
        D->>A: 有限更换序号重试
    else 审核待定
        D-->>H: pending_audit或受限等待
    else 发送失败
        D-->>H: DeliveryError
    else 平台接受
        D-->>H: SendResult
    end
    Note over H,A: 不重执行业务扣费 不自动声称送达玩家
```

## 6. 媒体解析与外部依赖

`EntertainmentMediaParserApplication` 将同步解析绑定到 blocking runner；provider 封装现有 `HttpClient`，并给单操作独立预算。

| 约束 | 当前值/策略 | 意义 |
|---|---|---|
| 文本长度 | 8192 字符 | 超限拒绝，限制输入规模 |
| 支持链接 | 每条最多 3 个 | 限制扇出 |
| 事件去重 | 90 秒，最多 2048 个 | 限制重复 event，不是同链接 singleflight |
| 单次 HTTP | 连接/读取 timeout 参数最多 8 秒 | 根据剩余预算缩小，不是墙钟总耗时上限 |
| 单次解析操作预算 | 30 秒 deadline | 请求前与流式读块时检查，不强制终止底层线程 |
| HTTP 请求数 | 最多 24 | 控制内部多步请求 |
| 默认响应体 | 4 MiB，流式读取与检查 | 限制内存/下载体积 |
| 同步解析 runner | 外层 35 秒 | 不等价于强制杀死已运行的Python线程 |
| 网络重试 | 通用 client retries=0 | 部分协议兼容 fallback 是额外路径，不等于全项目零重试 |
| 视频/卡片失败 | 文本/原始链接等降级 | 非关键媒体不阻断核心游戏结算 |

图片/视频 URL 可访问性、大小、重定向和平台上传都有独立边界；部分探测/下载实现还需逐方法审查，不能推广成“所有外部调用都有统一超时和熔断”。

**可扩展判断**：对同 key 的只读媒体解析可考虑有界 singleflight 和 TTL，但不要合并资产写操作；不应为了追求并发绕过请求数/总时限。

## 7. 调度与后台执行

### 7.1 声明期与激活期

`DeferredScheduler` 先收集旧 `scheduled_job` / `add_job` 声明，防止导入期直接改 live scheduler；组合根在依赖就绪后 activate。重复 stable ID 被检查。

`FeatureRegistry` / `JobRegistry` 提供新job标识与handler映射；`JobExecutor` 提供进程内运行控制、异常重试与执行日志，**自身不持久化执行回执或审计**。旧调度是否经过executor，需要核对具体bridge wrapper。

`JobExecutor` 在handler未抛异常时记录completed key并返回调度层 `applied`，不检查返回的False或业务failed/rejected结果。重试仅由异常触发，按 `retry_policy` 次数立即进行，没有错误分类或退避。其 `applied/replayed` 不等价于业务资产提交成功；`asyncio.wait_for()` 对同步线程只限制等待，不能强制终止已运行线程。默认job timeout为60秒。

```75:86:nonebot_plugin_xiuxian_2/infrastructure/scheduler/runner.py
                        if inspect.iscoroutinefunction(job.handler):
                            await asyncio.wait_for(job.handler(*args, **handler_kwargs), timeout=job.timeout)
                        else:
                            result = await asyncio.wait_for(asyncio.to_thread(job.handler, *args, **handler_kwargs), timeout=job.timeout)
                            if inspect.isawaitable(result):
                                await asyncio.wait_for(result, timeout=job.timeout)
                        with self._lock:
                            self._completed.add(key)
                        return report(JobRunResult(job.id, "applied", attempts))
                    except Exception as exc:
                        if attempts > retries:
                            return report(JobRunResult(job.id, "failed", attempts, str(exc)))
```

```mermaid
sequenceDiagram
    participant I as 旧模块导入
    participant S as DeferredScheduler
    participant C as 组合根JOBS阶段
    participant R as JobRegistry/JobExecutor
    participant F as Feature用例
    I->>S: 声明job 暂不激活
    C->>C: services已装配
    C->>S: activate
    C->>R: 登记handler与manifest
    S->>F: 触发旧或包装回调
    R->>F: 新job执行
    F->>F: 周期operation key / 事务回执
    Note over R,F: 调度触发一次不等于业务只能提交一次
```

### 7.2 任务身份与幂等的层次

- job ID：识别调度声明，不保证每次业务只执行一次。
- executor日志、内存running/completed集合：控制进程内运行与可观察状态；重启不保留，不能替代持久化周期回执。
- 日/周周期 operation key：如签到每日重置使用确定日期 ID；周常、刷新、拍卖等要按各用例验证。
- 请求/周期回执：防同一资产结算重复。
- 单实例线程锁：保护进程内共享状态，不提供多实例分布式锁。

### 7.3 后台队列

`BackgroundJobQueue` 默认有界 5000，4 个 worker，overflow 可 drop/wait/raise；critical 任务采用等待入队，非关键任务可丢弃并计数。任务重试取决于提交者参数，错误类别并不由队列自动辨别；默认 max_retries=0。

关闭 drain 会等待队列任务完成；若任务永久阻塞，没有额外统一 shutdown deadline 的情况下可能拖住停机。media blocking runner 与此队列不是同一个机制。

### 7.4 运行资源边界

- NoneBot asyncio 事件循环；
- Werkzeug threaded Web；
- 同步 SQLite、旧单例与 thread-local owner；
- 线程卸载的媒体/文件 I/O；
- 虚神界等持续 async worker；
- APScheduler 的执行器与旧 callbacks。

并发只增加线程/worker 数量会增加 SQLite 锁竞争，而不会自动提升资产写吞吐。资源宿主、关闭顺序、超时与幂等必须一起设计。

## 8. 路径/接口调用检查表

| 入口 | 类型 / QPS | 下游顺序与超时 | 缓存 / 并发 | 失败策略 |
|---|---|---|---|---|
| 数据目录/表只读 | 管理关键路径，未测 | permission → readonly schema；连接预算按查询实现 | 登记元数据可缓存，动态结构应失效；不做每行下游调用 | 未知库400；已知库缺文件时tables返回200空列表；不建真实结构 |
| reconcile POST | 管理高风险路径，未测 | guard → 主库初始化/ledger检查 → 已知同步handler，提交快照再执行 | 不合并写操作；业务稳定event ID | 主库缺失或无ledger时503；未知动作保留，事件失败标failed/dead |
| 消息发送 | 呈现关键路径，未测 | capability → adapter；审核等待受限，整体预算依平台 | scene/序号状态，有限特定重试 | DeliveryError，不重执行业务 |
| 媒体解析 | 游戏非关键依赖，未测 | HTTP timeout参数≤8秒；provider deadline30秒；runner等待35秒，非线程强制终止 | 事件去重/有限链接/有界执行 | 文本与原链接降级，外部错误需可观察 |
| 周期job | 视业务可为关键路径，未测 | registry/executor → feature → DB，周期依赖串行 | 有界运行与稳定周期key；不是全局写并发 | 拒绝/异常须可见，按业务回执恢复 |

风险评级、质量门禁与部署建议见 [06](技术架构分析-06-质量风险与演进建议.md)。