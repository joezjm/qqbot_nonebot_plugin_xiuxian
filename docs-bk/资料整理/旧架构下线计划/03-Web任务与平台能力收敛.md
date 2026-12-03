# 03：Web、任务与平台能力收敛

> [总方案](solution.md)｜[入口业务](01-入口与业务迁移.md)｜[数据事务](02-数据与事务收敛.md)｜[验收回滚](04-工作包验收发布与回滚.md)。
> 本篇只给待实施方案；没有启动服务、读取实际凭据/日志、执行管理操作或验证公网暴露。

## 1. 当前Web入口的关键差异

- 旧 `xiuxian_web/__init__.py`导入全局 `core.app` 和多个route模块；legacy startup通过 `make_server(..., threaded=True)`启动真实listener。
- `plugin.py`在JOBS阶段运行legacy startup，旧Web会在此阶段开始监听；启动异常部分仅日志可见。
- 新 `adapters/web/app.py:create_app()`主要创建另一套app和blueprints；WEB阶段保存对象不是绑定socket。
- CLI `serve`先 `asyncio.run(startup())`再同步Flask `run()`，startup循环返回后worker不能自动持续。
- `legacy_startup=False`不能禁止所有旧导入，也不能自动代表“Web-only”或“不创建worker”。

当前WEB阶段：

```1579:1591:nonebot_plugin_xiuxian_2/plugin.py
    def ensure_web() -> None:
        if not context.legacy_startup:
            # Maintenance commands check storage and repository readiness but
            # do not own a NoneBot transport or the legacy Web matcher graph.
            # Keeping this phase successful preserves the six-check health
            # contract without importing driver-bound legacy modules.
            context.web_app = None
            phase_state["web"] = True
            return
        from .adapters.web.app import create_app

        context.web_app = create_app(context=context, registry=registry, readiness=readiness)
        phase_state["web"] = True
```

**下线目标是唯一实际服务owner，不是把旧app变量改名。**

## 2. 唯一监听与明确运行profile（拟新增）

### 2.1 `WebServerOwner`

拥有app、server、线程、accepting/inflight状态及启停方法。create_app只负责路由和依赖，禁止下载、自动建真实数据、激活job或写开发密钥。

一期可复用现有Werkzeug threaded server用于本机/受限管理面，不把ASGI/新前端框架升级作为退场前提。公开生产网络入口需独立安全与服务部署方案，不能把开发listener直接公开。

- services和migration完成后，由唯一owner绑定端口。
- 新owner接管前停止旧callback启动listener，不能两者先启动再碰撞。
- 启用配置下绑定失败为启动失败；显式禁用则健康标记“未启用”，不伪装“已监听”。
- 实际listener、请求能力与权限依赖纳入readiness；维护profile兼容原阶段报告结构，但不要求本不该启动的Web有端口。
- Web线程与DB owner有明确归属；不能只在主线程关连接而漏掉请求线程资源。

### 2.2 profile行为

| 拟profile | transport | 自动job/worker | 维护行为 |
|---|---|---|---|
| `plugin` | NoneBot；可配置唯一Web | 只启动登记且启用任务 | 单次维护同用例，避免重复owner |
| `web-only` | 唯一Web，不假装有QQ transport | 默认不启动平台/游戏自动任务；确需启用须显式归属 | 不可用平台操作明确拒绝 |
| `maintenance` | 不监听、不注册matcher | 不激活自动trigger、不创建持续worker | 只执行授权单次操作并等待完成 |

profile与hybrid/strict迁移模式分开；二者均为拟配置，不能把现有 `legacy_startup`当成已满足。同一数据根不能由plugin与独立web-only/maintenance进程同时拥有资产写权；在线管理调用既有owner，离线维护先停写排空。测试使用隔离数据根，不与运行实例共享。

### 2.3 CLI与长寿循环

服务模式使用一个长寿async loop完成startup→等待stop→drain→shutdown。Flask仍在独立线程，必要async用例经有界桥投递宿主loop；禁止每个请求再开一个短寿 `asyncio.run()`。

maintenance模式可用单次loop，但不得创建不等待结束的后台任务。同步资产事务整段在固定worker线程，不把同一个UoW拆到loop和不同线程。

## 3. Web路由和页面迁移

### 3.1 路由清单

逐 `HTTP method + path + permission + request/response shape`登记，不只迁移几个 `/api/v1` 路由。

覆盖：模板/static、login/logout、导航、分页/筛选/批量编辑、csrf表单/fetch、旧JSON wrapper、upload、备份/恢复、数据库控制台、终端/更新、job手动入口及消息管理。

### 3.2 迁移方法

1. 将旧route转换为依赖注入blueprint factory，禁止import旧 `core.app`、旧父包或旧默认service。
2. 固定原输入/输出形状；错误HTTP状态、字符串大数、NULL、分页与时间语义保持。
3. 原URL可暂时作为同app内shim，直接调用同application，不启动第二app。
4. 写请求不以302/自动重发转换为另一资产操作；body与幂等key完整传递，同一次请求只执行一次。
5. 前端先改到canonical URL，跟踪旧URL使用；观察期内shim命中必须如实记录。
6. 在严格退场门禁要求旧URL零命中时，旧URL仍有使用就不能关门禁；不能以“只转发”清零。
7. 登录/终端/通用写安全改动是显式兼容变更，测试和使用说明同时更新；不保留危险行为当迁移标准。

## 4. 强身份与管理安全

现有风险：旧管理员集合为空可放行、ID成员检查作为登录；新resolver接受 `X-Role`，session secret有开发默认值。Host/CSRF不替代认证。

新resolver现状：

```79:85:nonebot_plugin_xiuxian_2/adapters/web/app.py
    def has_permission(required: str) -> bool:
        if required in {"public", "user"}:
            return True
        role = session.get("role") or request.headers.get("X-Role", "")
        return required == "admin" and str(role).casefold() in {"admin", "superuser"}

    app.config["XIUXIAN_PERMISSION_RESOLVER"] = has_permission
```

### 4.1 推荐一期方案

最小可执行目标是**服务端验证真实管理员凭证的session**：

- 管理员ID只是主体标识和allowlist，不是凭证。
- 服务端校验独立管理员口令/凭证的安全hash，保存认证后主体、权限与有效期；不把原凭证写日志、回执或文档。
- 凭证从受控配置/秘密管理读取；缺失、空管理员集合或生产session secret缺失默认关闭管理面，不自动放行。
- 未经验证的 `X-Role` / `X-User-ID`不得参与授权；trace metadata与auth principal分开。
- rate-limit登录、固定安全错误、防暴力重试、会话失效/轮换；TLS下Secure/HttpOnly/SameSite与CSRF保护。
- `user`权限要求已验证身份和对象归属；非登录请求不因required=user而无条件通过。

如既有部署已采用SSO/可信代理，另列签名、受众、过期、重放、信任来源及头剥离契约后替代；**不同时实现两套未知身份系统**，也不能直接信任客户端头。

### 4.2 敏感管理用例

- 通用数据库控制台默认只读；关键资产变更经领域管理application/操作回执，不直接改表绕开规则。
- 写工具、恢复、配置、更新与终端分权限；终端/任意执行默认关闭，不作为下线必需能力增加后门。
- 高风险动作范围预览、二次确认、稳定operation ID、备份条件与不可丢审计。
- 审计actor来自已验证主体，不来自role header；日志固定操作类型和结果，对象敏感信息脱敏。
- 审计无法持久化时如何失败/降级按动作分类：关键管理写应先保证授权/审计证据；已提交后不能通过HTTP失败假装没执行。

## 5. 调度统一不是只把函数填进manifest

### 5.1 已有与差距

DeferredScheduler收集旧声明后activate；新registry绑定handler；旧自动触发与Web/CLI手动executor不一定同一路径。

`JobExecutor`已有进程内 `_running/_completed`；handler未抛异常就返回调度层applied，未检查业务False/rejected/failed。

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

因此内存replayed不证明跨重启幂等；线程wait_for超时不证明业务已停；立即异常重试可能与尚在执行的线程重叠。

### 5.2 拟 `SchedulerOwner` 与执行契约

每个任务只有一个自动trigger；自动、手动、恢复三种入口调用同用例、同周期identity。

job清单必须包括：stable ID、旧alias、canonical handler、业务周期/时区、cron/interval/date、原scheduled_at、misfire/coalesce/max_instances、input范围、asset/receipt、timeout、重试类别、checkpoint、shutdown及通知能力。

- 业务日期/周/会话确定key，不能按每次按钮点击的当前时间让同一周期重复发放。
- 成功判断用明确业务结果和持久化周期回执，不以None/未抛异常直接applied。
- 循环/大任务每批有checkpoint，批次回执与写入同事务；重启从未完成批继续。
- 依赖步骤串行；不同聚合有界并行，禁止每用户无限线程或逐项下游N+1。
- 单机权威部署不需要新Redis锁；若未来必须多进程，另评持久化lease/fencing，不能把进程锁当全局锁。
- timeout由总deadline+单步预算组成；协作停止在安全点，不强杀提交中的线程。
- 不确定执行保留running/unknown证据，不释放所有权后立刻自动重试；先确认原writer结束/回执状态。
- 重试仅限明确幂等可恢复瞬态错误，预算内指数退避；非幂等资产先查原回执。

```mermaid
sequenceDiagram
    participant T as 唯一自动trigger或手动入口
    participant O as SchedulerOwner
    participant A as 周期用例
    participant U as 资产和周期回执事务
    T->>O: job_id / 原scheduled_at / 范围
    O->>A: 固定业务周期identity
    A->>U: 校验周期回执与hash
    alt 已完成
        U-->>A: 返回旧结果
    else 首次
        A->>U: 当前批写入 + 周期/批次回执
        A->>U: COMMIT
    end
    A-->>O: 业务状态 / checkpoint / next-step
    O-->>T: applied或replayed或rejected或unknown
```

### 5.3 每个任务的切换操作

暂停旧trigger→停止新请求→排空当前执行→记录next-run/misfire/业务周期/checkpoint→确认无在途writer→注册新唯一trigger→按回执决定恢复而非补跑全部→观察成功与业务计数。

定时重置、Boss刷新/日限、宗门材料/任务、拍卖清算、鬼市清理、体力恢复等逐任务交接；原通知群/时间和禁用规则也必须保持。

任务回退必须区分“恢复调度时间配置”与“恢复原始旧执行链”。记录兼容回退SHA、周期key算法、原scheduled_at/misfire语义和当前回执读取能力；callback继续进入同一周期用例。不能证明兼容时保持任务暂停，不恢复旧decorator/callback直接按当前时钟重跑。验收增加：已有周期回执→切换后完成/部分完成→回退兼容trigger，仍只有一次资产结果。

## 6. 资源启动与关闭

### 6.1 保留有序启动

文件/配置→DB准备→migration→services→jobs资源登记→Web资源构造；任务激活和对外接流量在必需依赖ready后统一放行。不能在迁移期间旧job已写新表。

### 6.2 关闭必须有前置drain，不能只逆序调用

拟 `RuntimeResources`流程：

1. 标记quiescing，拒绝新的资产写与管理写；readiness转不可接写。
2. 暂停自动trigger和外部入口；已接收请求/worker仍能完成。
3. 在分配deadline内等待inflight，记录未完成operation/job与checkpoint。
4. 停止周期worker、投影派发和阻塞队列；确认线程实际退出而非仅停止等待。
5. 停Web接入并等待请求线程，关闭listener；处理已接请求不被错误中断。
6. 按线程owner关闭DB空闲连接与其他资源，写必要停机证据。
7. 未完成操作不得假定未提交；重启按永久回执恢复。

关闭失败Warning+定位，不能silent swallow；deadline耗尽保持明确不确定状态，交由受控重启恢复，不用新进程抢写同数据根。

## 7. 平台与外部依赖

- `MessageGateway`复用现有delivery/capability，不要求重写SDK；搬迁目录后不再触发旧父包副作用。
- QQ早期注入应在所需adapter注册阶段完成；保留vendor来源、版本及许可；CLI和纯业务不执行transport补丁。
- scene、reference、Markdown/按钮、媒体上传、msg_seq冲突、审核待定分别回归。
- 原业务提交与发送失败分开；消息有限特定重试不调用资产用例。
- 媒体provider已有HTTP连接/读取timeout参数上限8s、deadline30s、blocking runner等待35s；不是严格墙钟强终止。
- 继续限制响应体、请求数、链接数及worker；非关键媒体失败文本/原链接降级，Warn可见。
- 必需平台资源初始化要么有独立超时成功，要么明确NOT_READY；非必需下载失败不能无日志静默。

## 8. 接口调用自检与建议预算

QPS全部未测；预算为设计候选，实施需配置并验证。

| 接口（拟） | 类型/依赖 | 超时与并发 | 缓存 | 失败策略 |
|---|---|---|---|---|
| `WebServerOwner.start/stop` | 启用管理面关键；services→listener | 启动10s、drain30s候选；单listener | 不cache auth，配置启动冻结 | 绑定失败NOT_READY；禁用是显式状态 |
| 认证与路由guard | 管理写关键；principal→permission→CSRF→用例 | 请求总预算，认证单步≤1s候选；无写fallback | session短期有效、主动失效 | fail-closed，固定安全错误 |
| `SchedulerOwner.run` | 业务任务关键；周期→用例→回执 | 总/单步预算、有限worker、checkpoint | 持久化周期回执；内存set仅优化 | business status明确；unknown不盲重试 |
| `RuntimeResources.drain` | 停机关键；停止新写→排空→关闭 | 总deadline分配；依赖顺序不得并行乱关 | 无活动事务cache | 未完成留证据，不能宣称未提交 |
| `MessageGateway.send` | 呈现关键；capability→adapter | 平台scene预算，有限特定重试 | 能力版本cache/序号按scene | DeliveryError/审核待定，与资产分离 |

## 9. 本篇验收

- 启用情况下只有一个真实Weblistener；端口冲突影响readiness，maintenance不监听。
- 强身份来源可信；无凭据/管理员/生产secret默认拒绝；伪造role/user header不提权。
- 原路由/模板/CSRF/大数契约回归，危险工具显式授权，旧URL计数不伪造。
- 每job一个trigger，自动/手动/重启同周期只写一次；失败返回不被当applied。
- 超时后无重叠资产线程；停机时有drain与checkpoint，DB不先于使用者关闭。
- 必要SDK/消息能力迁出仍可用，但严格运行不再导入旧玩法父包。
