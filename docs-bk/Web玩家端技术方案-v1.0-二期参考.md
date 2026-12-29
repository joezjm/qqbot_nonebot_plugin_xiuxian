# Web 玩家端（H5）技术方案

> 分支：`feature/web-player`（基于 `develop` @ `4219d287`）。
> 依据：[`Web玩家端需求设计方案.md`](Web玩家端需求设计方案.md) v0.7（已确认）与原型 01–17。
> 状态：**v1.0 存档（二期参考，不在一期实施）**。一期已收缩为“临时票据 + H5 只读查看”的最小 MVP，当前方案见 [`Web玩家端技术方案.md`](Web玩家端技术方案.md) v2.0；本文中的 QQ 互联正式模式、会话、分享名片、网页写操作、推送等设计留作二期重新评估的起点，其中“网页写操作 / 推送”已按需求 v0.8 移出一期，`permission_type=2 + specify_user_ids` 的按钮权限写法有误（应为 `permission_type=0`，见 v2.0 第 2 节）。
> 约定：文中路径均相对 `nonebot_plugin_xiuxian_2/`；“新增”指本方案新建的文件或表；“待验证”指必须在真实平台实测后才能下结论的项，实测前不宣称通过。

## 1. 结论摘要

| 编号 | 决策 | 理由 |
|---|---|---|
| T1 | 新增独立的玩家端 Flask 应用 `create_player_app()`，**单独监听端口**（默认 `127.0.0.1:5889`），由反向代理提供公网 HTTPS；管理面板（5888）保持内网，两者不共享 app、secret、cookie、路由和权限代码 | 满足 D8 隔离；现有管理端有 `ADMIN_IDS` 为空时放行、信任 `X-Role` 头、弱默认 secret 等问题，不能暴露到公网 |
| T2 | 玩家端仍用 Flask + Werkzeug 线程（与管理面板相同技术栈），不挂到 NoneBot 的 ASGI 应用上 | 结算链是同步数据库调用；独立线程池避免网页流量阻塞机器人事件循环，符合“不明显拖慢 QQ 端”；不引入新框架 |
| T3 | 新建 feature `features/player_web/`，按现有 feature 结构（manifest / migrations / repository / application / commands / jobs / web）组织；新表全部放在 `game_db` | 与现有 70+ 个 feature 的组织方式一致；迁移走 `plugin.py:build_migrations()` 统一目录 |
| T4 | 所有票据、分享码、会话令牌用 `secrets.token_urlsafe` 生成的随机串，**落库存储**（登录票据、查阅票据和会话只存 SHA-256 摘要），不使用无状态签名票据 | 一次性兑换、模式切换后整体作废、强制下线都需要服务端状态；数据库泄露时也拿不到可用令牌 |
| T5 | 新增玩家身份表，从 QQ 官方机器人事件中采集 `union_openid ↔ 场景 openid`（私聊 `user_openid` / 群 `member_openid`）的对应关系 | 角色主键是场景 openid，`union_openid` 目前只在内存中解析（`adapters/nonebot/qq/context.py:149`），没有落库；正式模式核对身份、推送找私聊 openid 都依赖这张表 |
| T6 | 网页写操作**直接调用各 feature 的 application**（`buff_application.training_start` 等），使用网页生成的 `operation_id` 复用现有 `OperationLedger` 幂等；还没有 application 的玩法只做薄包装（从 handler 中抽出，不改规则） | 规则同源（需求第 8 节）；不通过合成 QQ 事件调用 handler，避免依赖消息格式 |
| T7 | 网页操作推送通过 `domain_outbox` 投递：网页线程只写 outbox，NoneBot 侧任务取出后用 `MessageDeliveryService.send_to_user` 发送，结果写回推送状态 | 网页线程拿不到机器人事件循环（现有 `run_async` 会新建 loop，无法使用 bot）；outbox 可重试、可去重，推送失败不影响结算 |
| T8 | 网页发起的修炼由服务端定时任务补结算（只处理 `web:` 前缀的操作号），页面读取时也会懒结算 | QQ 的 60 秒修炼在 handler 协程里 `sleep` 后结算，网页没有这个协程；待结算状态已持久化在 `normal_training_operations`，`training_complete` 按操作号幂等 |
| T9 | 分享名片复用现有邀请系统：名片邀请码解析为邀请人 ID 后调用 `invitation_bind`，来源记为 `share_card`；现有 `邀请码` 指令同时接受名片邀请码和邀请人 ID | 现有 `invitation_reward_invites` 已实现“每人只能绑定一个邀请人、不能邀请自己”；需求 v0.7 已确认沿用 |
| T10 | 前端不引入构建链：Jinja 渲染 H5 外壳 + 原生 JS（ES2017）+ 一份 CSS；接口用 JSON，信封沿用 `adapters/web/app.py` 的 `{ok, data, error, request_id}` | 仓库没有 Node 构建链；手 Q 内置浏览器兼容性好；后续小程序可复用接口 |
| T11 | 公网域名、机器人添加链接 / 二维码链接、QQ 互联 APPID / APPKey 在 Web 管理端配置，保存写入 `.env`，**重启生效**；管理端显示已保存与当前生效两套值 | 部署类配置集中在 `.env`，和机器人凭据（`QQ_BOTS`）的管理方式一致；启动时一次性读取，避免运行中链接地址变化导致已发链接失效 |

## 2. 现状与约束（代码事实）

| 事实 | 位置 | 对方案的影响 |
|---|---|---|
| 管理面板是全局 Flask `app`，`start_web_server()` 用 `make_server(..., threaded=True)` 在 `xiuxian-web` 线程监听 `HOST:PORT`；启停挂在 `register_legacy_startup/shutdown` | `adapters/web/server.py:53`、`adapters/web/core.py` | 玩家端照同样方式起第二个 server，独立启停 |
| 另有 `create_app()`（`/api/v1`、统一信封），但带 `X-Role` 头信任和弱默认 secret | `adapters/web/app.py:63`、`:82` | 只借鉴信封格式，不复用这个 app |
| `run_async()` 在新线程新建事件循环运行协程 | `adapters/web/core.py:539` | 不能用来调用 bot 发消息，推送改走 outbox（T7） |
| QQ 事件解析出 `user_id`（`member_openid`/`user_openid` 等）和 `union_openid`，只在内存中使用 | `adapters/nonebot/qq/context.py:124-166` | 新增身份采集（T5） |
| 全局事件预处理器集中在 `adapters/nonebot/events.py`（去重、生命周期、限流、上下文修补） | `adapters/nonebot/events.py:596-700` | 身份采集作为新的 `event_preprocessor`，放在 feature 内注册，失败只记日志、不拦截消息 |
| 迁移：`Migration(version, name, apply)`，统一在 `build_migrations()` 注册；未列入其他库的迁移默认落到 `game_db`；迁移 SQL 用 SQLite 方言，由数据库层翻译到 MySQL | `plugin.py:345`、`plugin.py:833`、`infrastructure/database/migrations.py:26` | 新表写在 `features/player_web/migrations.py`；同步更新 `infrastructure/database/schema/10-game_data.sql`（`tests/test_mysql_schema_files_match.py` 会校验） |
| 业务结果：`OperationOutcome(status ∈ applied/replayed/rejected/failed, code, message, before/after/consumed/granted)`；`OperationRunner.execute(operation_id, action, payload, handler)` 按操作号幂等 | `core/result.py:52`、`core/application/operation.py:14` | 网页回执直接映射这四态 |
| 拒绝原因：白名单文案表 `REASONS`，不渲染异常消息 | `core/player_reasons.py` | 网页新增的原因码加到同一张表 |
| 定位号：`uuid4().hex[:12]`，记录日志 | `adapters/nonebot/command_guard.py` | 网页未知异常沿用同一格式 |
| outbox：`OutboxStore.append/pending/mark_sent/mark_failed/mark_dead`，表 `domain_outbox` | `infrastructure/database/ledger.py:323` | 推送复用（T7） |
| 推送：`MessageDeliveryService.send_to_user(bot, user_id, message)`、`reply_enhanced(...keyboard_rows...)`；失败分类 `classify_delivery_error` | `infrastructure/messaging/delivery.py:261`、`:318`，`infrastructure/messaging/reliability.py:66` | 推送状态按分类写回 |
| 链接按钮：`qq_inline_command_button` 对 http 链接自动设 `action_type=0`，支持 `permission_type=2 + specify_user_ids` 限定点击者；`ButtonSpec/KeyboardSpec/build_qq_keyboard` | `adapters/nonebot/event_bridge.py`、`adapters/nonebot/keyboards.py` | 附加“在网页查看”按钮 |
| 修炼：`buff_application.training_start/training_complete/training_status`；待结算记录在 `normal_training_operations(operation_id, user_id, scheduled_time, status, ...)`；`settlement_is_overdue(pending, now, grace=3)` | `features/buff/application.py:264-310`、`features/buff/training_complete_repository.py:44` | T8 |
| 其他 P0 写操作已有 application 入口：闭关 `closing_enter/closing_settle`、灵石修炼 `stone_training`、突破 `base_application.breakthrough/settle_direct_breakthrough`、使用物品 `back_application.use_item` | `features/buff/application.py`、`features/base/application.py:36`、`features/back/application.py:89` | 第 9.4 节逐项核对 |
| 档案读取：`PlayerProfileApplication`；QQ 档案文本由 `get_user_xiuxian_info` 拼装（含 `run_exact_rank_read` 修为排行） | `features/info/profile_application.py`、`features/info/presentation/user_info.py:95-306` | 网页读模型从 application 取数据，不调用拼文本的 presentation 函数 |
| 邀请：`邀请码 <邀请人ID>`、`邀请人`、`我的邀请`、`邀请奖励领取`；表 `invitation_reward_invites(inviter_id, invited_id, source, created_at)`，`bind()` 写死 `source='binding'` | `features/compensation/presentation/invitation.py:39`、`features/compensation/invitation_repository.py:123` | T9：`bind()` 增加 `source` 参数，默认值不变 |
| 注册时间：`user_xiuxian.create_time`（文本 `YYYY-MM-DD HH:MM:SS`） | `infrastructure/database/schema/10-game_data.sql:5220` | 名片“修仙天数” |
| 依赖已有 flask、Werkzeug、httpx、cryptography；没有 itsdangerous 以外的 JWT 库 | `requirements.txt` | 不新增依赖；QQ 互联调用用 httpx |

## 3. 总体架构

```mermaid
flowchart LR
    subgraph QQ[手机 QQ]
        CHAT[机器人私聊 / 群聊]
        BROWSER[QQ 内置浏览器]
    end
    ANY[任意浏览器<br/>（仅分享名片）]
    PROXY[反向代理<br/>HTTPS 公网域名]
    CONNECT[QQ 互联<br/>graph.qq.com]

    subgraph PROC[NoneBot 进程]
        subgraph LOOP[NoneBot 事件循环]
            ADP[QQ 官方适配器]
            PRE[身份采集 preprocessor]
            CMD[指令：网页 / 分享名片 / 关闭名片 / 重置名片 / 邀请码]
            JOBS[任务：推送投递 / 修炼补结算 / 过期清理]
        end
        subgraph PW[玩家端线程 xiuxian-player-web :5889]
            PAPP[create_player_app<br/>页面 + /api/p1]
        end
        subgraph ADM[管理面板线程 xiuxian-web :5888（内网）]
            AAPP[现有管理面板 + 玩家端管理页]
        end
        APP[features/player_web/application<br/>票据 · 会话 · 身份 · 名片 · 读模型 · 动作注册表]
        FEAT[现有 feature application<br/>buff / base / back / sign_in / info / compensation]
    end
    DB[(MySQL game_data 等)]

    CHAT <--> ADP --> PRE --> APP
    ADP --> CMD --> APP
    BROWSER --> PROXY --> PAPP
    ANY --> PROXY
    PAPP --> APP --> FEAT --> DB
    APP --> DB
    PAPP -- 服务端调用 --> CONNECT
    APP -- 写 domain_outbox --> DB
    JOBS -- 取 outbox --> DB
    JOBS -- send_to_user --> ADP
    AAPP --> APP
```

- **线程模型**：玩家端请求在 Werkzeug 线程中同步执行，直接调用同步的 application 和数据库工作单元（与管理面板相同）；不在玩家端线程里调用任何 bot API。需要发 QQ 消息时只写 outbox，由 NoneBot 侧任务发送。
- **部署拓扑**：玩家端默认只监听 `127.0.0.1`，由服主的反向代理（Nginx / Caddy 等）终止 HTTPS 并转发到 5889；也支持配置证书文件直接 HTTPS 监听（`ssl_context`），但推荐反向代理。管理面板端口不做公网转发。
- **启停**：`adapters/player_web/server.py` 提供 `start_player_web_server()` / `stop_player_web_server()`，挂到 `register_legacy_startup/shutdown`；`player_web_enabled=false`（默认）时不启动、不监听端口。

## 4. 模块划分

```
nonebot_plugin_xiuxian_2/
├── features/player_web/                  # 新增 feature
│   ├── manifest.py                       # FeatureManifest：指令、配置、任务、迁移版本
│   ├── migrations.py                     # player_web.001… 建表
│   ├── schemas.py                        # 数据类：Ticket、Session、Identity、ShareCard、WebReceipt…
│   ├── repository.py                     # 各表 SQL 仓储（只在本 feature 内使用）
│   ├── tokens.py                         # 令牌生成、摘要、常量时间比较
│   ├── application.py                    # PlayerWebApplication：票据签发/兑换、会话、模式、身份核对
│   ├── share_application.py              # 分享名片：开启/关闭/重置、公开数据、邀请码解析
│   ├── read_models.py                    # 只读视图：档案、背包、修为与突破、消息、排行
│   ├── actions.py                        # M2 写操作注册表：action → feature application 调用
│   ├── training_settlement.py            # 网页修炼补结算
│   ├── push.py                           # 推送内容渲染 + outbox 写入 + 投递结果回写
│   ├── qq_connect.py                     # QQ 互联 OAuth 客户端（httpx，同步）
│   ├── identity_capture.py               # event_preprocessor：采集 union_openid
│   ├── reasons.py                        # 本 feature 的拒绝原因码（并入 core/player_reasons.REASONS）
│   ├── jobs.py                           # 推送投递、修炼补结算、过期清理
│   ├── commands.py                       # commands_for("player_web") 清单
│   ├── presentation/
│   │   ├── web_entry_commands.py         # 指令 `网页`
│   │   ├── share_commands.py             # 指令 `分享名片` / `关闭名片` / `重置名片`
│   │   └── link_buttons.py               # “在网页查看”按钮生成（供 7.6 清单中的指令调用）
│   └── web.py                            # 管理端蓝图（挂到现有管理面板，管理员权限）
└── adapters/player_web/                  # 新增：玩家端 HTTP 适配层
    ├── app.py                            # create_player_app()：独立 secret/cookie/错误处理/安全头
    ├── server.py                         # 独立 Werkzeug server 启停
    ├── auth.py                           # 会话解析、CSRF、模式守卫、限频
    ├── envelope.py                       # {ok,data,error,request_id} 与错误码映射
    ├── routes_entry.py                   # /t /v /oauth /logout 等进入流程
    ├── routes_api.py                     # /api/p1/* 读写接口
    ├── routes_share.py                   # /s/<share_code> 名片页与接口
    ├── templates/                        # H5 外壳、失效页、引导页、名片页
    └── static/                           # player.css、player.js、图标
```

改动现有文件（只做接入，不改规则）：

| 文件 | 改动 |
|---|---|
| `plugin.py` | `build_migrations()` 加入 `player_web.*`；注册 feature manifest |
| `features/compensation/invitation_repository.py`、`application.py`、`repository.py` | `bind()` 增加 `source` 参数（默认 `"binding"`，现有调用行为不变） |
| `features/compensation/presentation/invitation.py` | `邀请码` 参数若匹配名片邀请码格式且命中有效名片，换成邀请人 ID 再走原流程；否则按原逻辑当邀请人 ID |
| `adapters/nonebot/message_helpers.py` | `handle_send` 新增可选参数 `link_buttons`（默认 None，现有调用不受影响） |
| 7.6 清单中的指令 handler（`我的修仙信息`、`我的背包`、`我的修为` 等） | 回复末尾调用 `link_buttons.attach_web_entry(...)`；按钮开关关闭时返回空，回复与改动前一致 |
| `core/player_reasons.py` | 合入 `player_web_*` 原因码 |
| `infrastructure/config/main.py`、`features/plugin_config/schema.py` | 新增 `player_web_*` 运行配置（14.5） |
| `infrastructure/config/env_file.py`（新增） | 通用 `.env` 定位、按键替换、校验后原子写入（14.2） |
| `infrastructure/database/schema/10-game_data.sql` | 补充新表定义与注释 |
| `adapters/web/server.py` | 不改；玩家端有自己的 server |

## 5. 数据模型（全部在 `game_db`）

迁移按 `player_web.001`、`player_web.002`… 分批加入，每批对应一个里程碑；运行期工作单元禁止 DDL，所有表在迁移阶段建好。以下为逻辑定义（实际 DDL 用迁移的 SQLite 方言，并同步写入 `10-game_data.sql` 的 MySQL 定义与中文注释）。

### 5.1 `player_web_identities`：玩家身份对应（M0 开始采集，M1 使用）

| 字段 | 类型 | 说明 |
|---|---|---|
| `union_openid` | VARCHAR(191) | QQ 官方机器人事件中的 Union_openid |
| `scene` | VARCHAR(16) | `c2c` / `group` |
| `scene_openid` | VARCHAR(191) | 私聊 `user_openid` 或群 `member_openid`，即该场景下的 `user_id` |
| `group_openid` | VARCHAR(191) | 群场景所在群（私聊为空串） |
| `first_seen_at` / `last_seen_at` | DATETIME(6) | 首次、最近一次出现 |

主键 `(union_openid, scene, scene_openid)`；索引 `scene_openid`。采集规则见 6.4。

### 5.2 `player_web_tickets`：登录票据与查阅票据

| 字段 | 类型 | 说明 |
|---|---|---|
| `token_hash` | CHAR(64) PK | `sha256(token)` 十六进制；明文只出现在链接里 |
| `kind` | VARCHAR(16) | `login`（正式模式，一次性）/ `view`（查阅模式，静态） |
| `user_id` | VARCHAR(191) | 角色主键（签发时事件里的场景 openid） |
| `union_openid` | VARCHAR(191) NULL | 签发时事件里的 Union_openid（正式模式必填） |
| `landing` | VARCHAR(64) | 落地页键：`profile` / `backpack` / `breakthrough` / `receipt:<key>` / `home` 等（白名单） |
| `mode_epoch` | INT | 签发时的模式纪元，模式切换后纪元加一，旧票据全部失效 |
| `issued_scene` / `issued_group` | VARCHAR | 签发场景（审计用） |
| `expires_at` | DATETIME(6) | 过期时间 |
| `used_at` | DATETIME(6) NULL | `login` 兑换时间；`view` 不使用 |
| `created_at` | DATETIME(6) | |

索引 `(user_id, created_at)`、`expires_at`（清理任务）。

### 5.3 `player_web_sessions`：玩家会话（M1）

| 字段 | 类型 | 说明 |
|---|---|---|
| `session_hash` | CHAR(64) PK | `sha256(会话令牌)` |
| `user_id` | VARCHAR(191) | 角色 |
| `union_openid` | VARCHAR(191) | 互联校验得到的 unionid |
| `csrf_token` | CHAR(43) | 写请求双提交校验 |
| `created_at` / `last_seen_at` / `expires_at` | DATETIME(6) | 有效期 7 天（配置），不滑动续期 |
| `revoked_at` / `revoke_reason` | DATETIME(6) NULL / VARCHAR(64) | 退出、强制下线、停用 |
| `user_agent_hash` | CHAR(64) | 仅审计，不参与校验 |

### 5.4 `player_web_accounts`：玩家网页状态（M0 起）

| 字段 | 类型 | 说明 |
|---|---|---|
| `user_id` | VARCHAR(191) PK | 角色 |
| `login_disabled` | TINYINT | 服主停用网页登录 |
| `disabled_reason` | VARCHAR(200) | 玩家可见原因 |
| `share_disabled` | TINYINT | 服主停用分享 |
| `push_c2c_openid` | VARCHAR(191) NULL | 推送目标（私聊 openid，见 10.2） |
| `last_push_at` / `last_push_status` | DATETIME(6) / VARCHAR(32) | “我的”页展示 |
| `updated_at` | DATETIME(6) | |

### 5.5 `player_web_share_cards`：分享名片（M0）

| 字段 | 类型 | 说明 |
|---|---|---|
| `user_id` | VARCHAR(191) PK | 每个角色最多一张有效名片 |
| `share_code` | VARCHAR(32) UNIQUE | 链接中的随机分享码（`token_urlsafe(16)`，约 22 字符）；名片本就公开，明文存储以便再次发送链接 |
| `invite_code` | VARCHAR(8) UNIQUE | 6 位邀请码，字母表 `ABCDEFGHJKMNPQRSTUVWXYZ23456789`，**至少含 2 个字母**（避免与纯数字 QQ 号 / ID 混淆） |
| `status` | VARCHAR(16) | `active` / `closed`（本人关闭） |
| `generation` | INT | 重置次数 |
| `view_count` | BIGINT | 累计访问次数（不记访客身份） |
| `created_at` / `updated_at` / `closed_at` | DATETIME(6) | |

重置：同一行换新的 `share_code`、`invite_code`，`generation+1`，旧码立即失效（不保留旧码映射）。

### 5.6 `player_web_operations`：网页操作回执（M2）

| 字段 | 类型 | 说明 |
|---|---|---|
| `op_key` | VARCHAR(64) PK | 客户端提交的 `Idempotency-Key`（UUIDv4） |
| `user_id` | VARCHAR(191) | 操作者 |
| `action` | VARCHAR(64) | 动作名（注册表键） |
| `operation_id` | VARCHAR(191) UNIQUE | 传给 feature application 的操作号：`web:<action>:<user_id>:<op_key>` |
| `request_hash` | CHAR(64) | 参数摘要；同一 `op_key` 参数不同时拒绝 |
| `status` | VARCHAR(16) | `pending` / `applied` / `rejected` / `failed` / `unknown` |
| `reason` / `subject` | VARCHAR(96) / VARCHAR(191) | 拒绝原因码与对象 |
| `error_id` | CHAR(12) NULL | 未知异常定位号 |
| `receipt_json` | TEXT | 前后数值、消耗、获得、回执号（大数为字符串） |
| `push_status` | VARCHAR(32) | `queued` / `sent` / `no_friend` / `not_allowed` / `failed` / `disabled` |
| `created_at` / `updated_at` | DATETIME(6) | |

### 5.7 `player_web_messages`：消息中心（M2）

`(id BIGINT AUTO, user_id, kind ∈ receipt/push/notice, title, body, ref_key, read_at, created_at)`，索引 `(user_id, created_at)`。定时结算与提醒的记录由对应推送点同时写入（第 10.4 节）。

### 5.8 审计

复用 `web_audit` 的写法单独建 `player_web_audit(id, at, user_id, event, result, reason, ip_hash, request_id)`，不写令牌、授权码、access_token；IP 存 `sha256(ip + 每日盐)`。

## 6. 身份、票据与会话

### 6.1 令牌一览

| 令牌 | 出现位置 | 生成 | 存储 | 有效期 | 用途 |
|---|---|---|---|---|---|
| 登录票据 | `https://<域名>/t/<token>` | `token_urlsafe(32)` | `player_web_tickets.token_hash` | 5 分钟、一次性 | 正式模式：发起互联授权并兑换会话 |
| 查阅票据 | `https://<域名>/v/<token>` | `token_urlsafe(32)` | 同上 | 默认 5 分钟（上限 30 分钟）、可重复 | 查阅模式只读 |
| 会话令牌 | Cookie `pw_sid`（HttpOnly、Secure、SameSite=Lax、Path=/） | `token_urlsafe(32)` | `player_web_sessions.session_hash` | 7 天 | 正式模式会话 |
| 查阅 Cookie | Cookie `pw_view`（同上属性，Max-Age=票据剩余时间） | 值为查阅票据本身 | 不另存 | 随票据 | 查阅模式在页面间跳转，不需要每个链接都带票据 |
| OAuth state | Cookie `pw_oauth`（签名，10 分钟）+ 授权 URL 参数 | `token_urlsafe(24)` | Cookie 内（Flask 签名） | 10 分钟 | 防 CSRF / 重放，绑定票据摘要 |
| CSRF | 页面 meta + 请求头 `X-CSRF-Token` | `token_urlsafe(32)` | `player_web_sessions.csrf_token` | 随会话 | 写请求校验 |
| 分享码 | `https://<域名>/s/<share_code>` | `token_urlsafe(16)` | 明文 | 长期 | 公开名片 |

令牌校验统一走 `tokens.py`：长度与字符集先校验，再查摘要（数据库按主键查找，不做前缀匹配）；比较使用 `hmac.compare_digest`。

### 6.2 临时票据查阅模式（M0）

```mermaid
sequenceDiagram
    participant U as 玩家（手机 QQ）
    participant Q as 指令 网页 / 我的修仙信息
    participant A as PlayerWebApplication
    participant H as 玩家端 /v/<token>
    U->>Q: 网页
    Q->>A: issue_ticket(kind=view, user_id, landing=home)
    A-->>Q: token（只返回一次）
    Q-->>U: 摘要 + 链接按钮（群聊限发起人）
    U->>H: GET /v/<token>
    H->>H: UA 不是手机 QQ → 引导页（不消费票据）
    H->>A: resolve_view(token)
    alt 有效（未过期、纪元一致、玩家端开启、模式=view、未停用）
        H-->>U: Set-Cookie pw_view，302 到 /app#/home（去掉 URL 中的票据）
        U->>H: GET /api/p1/profile（带 pw_view）
        H-->>U: 只读数据 + mode=view + 剩余秒数
    else 无效
        H-->>U: 失效页（具体原因码）
    end
```

- 写接口在 `auth.py` 的守卫中统一拒绝：`mode=view` 时所有非 GET 的 `/api/p1/*` 返回 `player_web_view_mode_read_only`（HTTP 403），前端同时置灰；不依赖前端。
- 查阅模式的“分享我的名片”：若名片已开启，返回名片链接；未开启返回 `player_web_share_not_enabled`，引导回 QQ 发 `分享名片`。查阅票据不能开启名片。
- 签发限频：同一玩家 10 秒内重复签发直接复用上一张未过期票据，避免刷表。

### 6.3 正式模式：QQ 互联登录态校验（M1）

```mermaid
sequenceDiagram
    participant U as 玩家（手机 QQ 内置浏览器）
    participant H as 玩家端
    participant A as PlayerWebApplication
    participant C as QQ 互联
    U->>H: GET /t/<token>
    H->>H: 已有有效会话且 user_id 与票据一致 → 直接进入落地页（不消费票据）
    H->>A: peek_login_ticket(token)（只检查，不消费）
    H-->>U: 302 到 graph.qq.com/oauth2.0/authorize?response_type=code&client_id=APPID&redirect_uri=/oauth/callback&state=S&display=mobile
    Note over H: Cookie pw_oauth = 签名{state:S, ticket_hash, exp}
    U->>C: 授权（手 Q 内可能一键确认，待验证）
    C-->>U: 302 /oauth/callback?code&state
    U->>H: GET /oauth/callback
    H->>H: 校验 state 与 pw_oauth 一致且未过期
    H->>C: 服务端 POST /oauth2.0/token（code + APPID + APPKey + redirect_uri, fmt=json）
    C-->>H: access_token
    H->>C: 服务端 GET /oauth2.0/me?access_token&unionid=1&fmt=json
    C-->>H: client_id, openid, unionid
    H->>A: verify(client_id==APPID, ticket 有效, unionid == ticket.union_openid, 角色存在, 未停用)
    alt 全部通过
        H-->>U: 确认页“以 青云子 进入”
        U->>H: POST /enter（带确认页一次性 nonce）
        H->>A: redeem_login_ticket（同一事务内 used_at=now，并创建会话）
        H-->>U: Set-Cookie pw_sid，302 落地页
    else 任一失败
        H-->>U: 具体原因页（第 17 节）
    end
```

要点：

1. **登录态合法性只以服务端调用 QQ 互联的结果为准**：`code` 只能由服务端用 APPKey 换取 token，`/me` 返回的 `client_id` 必须等于本站 APPID；页面不提交 openid / unionid。access_token 只在内存中使用，不落库、不写日志。
2. **身份核对**：互联返回的 `unionid` 必须等于票据签发时事件中的 `union_openid`（签发时为空则正式模式拒绝签发，提示 `player_web_union_openid_missing`）。若事件里的 Union_openid 与互联 unionid 格式或取值不一致，需按平台文档换算，**M1 开工第一步实测**（第 21 节 V3）。
3. **一次性**：票据在 `redeem` 时用条件更新 `UPDATE ... SET used_at=? WHERE token_hash=? AND used_at IS NULL AND expires_at>?` 保证只成功一次；授权中途失败不消费票据，玩家可在有效期内重试授权。
4. **确认页**：显示道号、境界和“QQ 互联已校验”，不显示 openid / unionid / QQ 号；确认按钮带一次性 nonce（存在 `pw_oauth` 中）防止跨站自动提交。
5. **环境识别**：UA 含 `QQ/` 且不含 `MicroMessenger` 等视为手机 QQ，仅用于展示引导页，**不作为安全依据**。

### 6.4 Union_openid 采集

- `identity_capture.py` 注册一个 `event_preprocessor`：只处理 QQ 官方消息事件，取 `QQEventContext.union_openid`、`user_id`、`scene`、`group_id`；任一为空则跳过。
- 进程内维护 LRU 缓存（键为 `(union_openid, scene, scene_openid)`，约 2 万条）：已存在且 `last_seen_at` 距今不到 6 小时就不写库；否则 `INSERT ... ON DUPLICATE KEY UPDATE last_seen_at`。
- 写库失败只记 `debug` 日志并计数，**不抛异常、不影响消息处理**（需求“失败回复不能静默”针对业务回复；采集不产生回复）。
- 私聊事件同时刷新 `player_web_accounts.push_c2c_openid`（以 union_openid 关联到角色，第 10.2 节）。
- M0 就开始采集（不依赖 Union_openid 是否已开通：未开通时字段为空，自动跳过），这样开通后已有一段历史数据。

### 6.5 会话与 CSRF

- 会话令牌只放在 HttpOnly Cookie；每个请求按摘要查 `player_web_sessions`，检查 `expires_at`、`revoked_at`、`player_web_accounts.login_disabled`、玩家端开关、模式。为减轻数据库压力，进程内缓存会话解析结果 30 秒；强制下线时同时清缓存（同进程）。
- 不提供网页内“重新登录”；会话失效后页面显示“回到 QQ 发送 网页”。
- 写请求要求 `X-CSRF-Token` 等于会话中的值，且 `Origin`/`Referer` 为配置的公网域名；`SameSite=Lax` 作为第二层防护。
- 退出：`POST /api/p1/logout` 设置 `revoked_at`、清 Cookie。

### 6.6 模式与开关

| 配置状态 | 行为 |
|---|---|
| `player_web_enabled=false` | 玩家端不启动、端口不监听；QQ 指令 `网页` 回复“网页版暂未开放”；链接按钮不附加；名片链接不可访问 |
| `enabled=true, mode=view` | 只签发 `view` 票据；`/t/*` 和 `/oauth/*` 返回 `player_web_mode_not_formal` |
| `enabled=true, mode=formal` | 只签发 `login` 票据；`/v/*` 返回 `player_web_view_mode_closed` |

切换模式时 `player_web_mode_epoch += 1`（存配置），旧票据因纪元不一致全部失效，查阅 Cookie 随之失效；查阅模式下不存在正式会话，所以“view→formal”没有会话需要处理；“formal→view”时撤销全部会话（`revoke_reason='mode_switched'`）。名片不受模式影响。

## 7. 分享名片与邀请（M0）

### 7.1 指令

| 指令 | 场景 | 行为 |
|---|---|---|
| `分享名片` | 私聊 / 群聊 | 未开启：回复公开字段说明 + 按钮“确认开启”（回调指令 `确认分享名片`，群聊按钮限本人）；已开启：返回链接 + 邀请码 + 访问次数 |
| `确认分享名片` | 同上 | 开启（幂等：已开启直接返回现有链接）；`share_disabled` 时拒绝 `player_web_share_disabled_by_admin` |
| `关闭名片` | 同上 | `status=closed`；再次 `分享名片` 会**生成新码**（不恢复旧链接） |
| `重置名片` | 同上 | 换新 `share_code` 与 `invite_code`，旧链接立即失效 |
| `邀请码 <码>` | 现有指令扩展 | 见 7.3 |

指令名冲突检查：在插件源码中检索 `分享名片` / `关闭名片` / `重置名片` / `确认分享名片` / `网页`，均未被注册；`邀请码` 已被现有邀请系统注册（本方案正是扩展它）。实现时再用 `tests/command_probe.py` 确认前缀匹配不会误触（如 `网页` 与以“网页”开头的其他输入）。

### 7.2 名片页与公开数据

- `GET /s/<share_code>`：服务端渲染 HTML（便于 QQ / 微信抓取标题和摘要），不需要 JS 即可显示；页面不含任何写操作，不设置会话 Cookie。
- 公开数据由 `share_application.public_card(user_id)` 组装，**只读取以下字段**：道号 `user_name`、境界 `level`、宗门名称（`sect_id` → 宗门名，无则“无”）、修为排行（复用 `run_exact_rank_read` 的同一排行口径）、称号（当前佩戴称号，无则“无”）、修仙天数（`today - date(create_time) + 1`）。返回 DTO 白名单，序列化时不包含其他字段。
- 缓存：按 `user_id` 进程内缓存 60 秒，页面显示缓存生成时间“更新于 HH:MM”；排行读取失败时该字段显示“暂不可用”，其他字段正常显示；整体失败显示“暂时无法加载”+ 定位号。
- 失效统一页：分享码不存在、已关闭、已重置、`share_disabled`、`player_web_share_enabled=false` 都返回同一个 404 页面“该名片已失效”，响应时间不区分原因。
- `view_count` 用 `UPDATE ... SET view_count=view_count+1` 异步批量累加（进程内计数，每 30 秒落库一次），不阻塞页面。
- 页面头：`Cache-Control: no-store`、`Referrer-Policy: no-referrer`、`X-Robots-Tag: noindex`。

### 7.3 邀请码扩展

- `邀请码 <参数>`：参数去空格转大写后若匹配 `^[A-HJ-NP-Z2-9]{6}$` 且至少含 2 个字母，则查 `player_web_share_cards`（`status=active`）得到 `inviter_id`；命中后走原流程（不能填自己、只能填一次、已绑定其他邀请人），绑定时 `source='share_card'`。
- 不命中名片邀请码时按原逻辑把参数当邀请人 ID（现有行为不变）；名片邀请码格式命中但无效时回复“邀请码无效或已失效”（`player_web_invite_code_invalid`），不再回落为 ID 查询，避免误绑。
- 错误尝试限频：同一玩家 10 分钟内连续 5 次无效邀请码后，30 分钟内拒绝（`player_web_invite_code_rate_limited`）。
- 奖励：沿用现有 `invitation_reward_*`；是否计入名片来源见需求 Q24（默认计入，因为同一张关系表）。若服主选择不计入，`invitation_count` 改为按 `source<>'share_card'` 计数，作为一个配置项 `player_web_share_invite_counts_for_reward`（默认 true）。

## 8. 读模型（M0 只读，M1/M2 复用）

| 接口 | 数据来源 | 说明 |
|---|---|---|
| `GET /api/p1/me` | `player_web_accounts`、会话 / 票据 | 模式、剩余时间、道号、推送状态、名片状态 |
| `GET /api/p1/profile` | `PlayerProfileApplication` + 境界配置 | 道号、称号、境界、灵根、修为与上限、气血、真元、攻击、会心、宗门、灵石（字符串） |
| `GET /api/p1/backpack?cat=&q=&page=` | 背包仓储（`features/back`） | 分类、搜索、分页；物品详情 `GET /api/p1/items/<goods_id>` |
| `GET /api/p1/breakthrough` | `base` 突破概率与条件计算（复用 `我的修为` / `突破` 指令使用的计算函数） | 当前概率、所需修为、可用渡厄丹数量、冷却 |
| `GET /api/p1/training` | `buff_application.training_status` | 修炼 / 闭关状态与倒计时；正式模式下发现网页修炼已到期时懒结算（9.3） |
| `GET /api/p1/messages` | `player_web_messages` | M2；M0 只返回“消息中心将在正式模式开放” |
| `GET /api/p1/ranks/<kind>` | 现有排行查询 | 修为、灵石等；只返回道号、境界、名次、值 |

实现原则：

- 只调用 application / repository 的读方法，**不调用拼接 QQ 文本或图片的 presentation 函数**；若某数据只有 presentation 层能算出，先把计算抽成纯函数（不改结果），QQ 端与网页端共用，并补一条“抽取前后输出一致”的回归测试。
- 数值全部以字符串下发（`str(int)`），前端不做浮点运算，千分位只在展示层插入。
- 读接口不加锁、不写库（懒结算除外，且只在正式模式）。

## 9. 写操作（M2）

### 9.1 请求协议

```
POST /api/p1/actions/<action>
Headers: X-CSRF-Token, Idempotency-Key: <uuid4>
Body: { "params": {...}, "confirm": true }
→ 200 { ok, data: { status, op_key, receipt, reason, subject, error_id, push_status }, request_id }
GET  /api/p1/operations/<op_key>   # 超时后查询结果，不重新执行
```

处理流程（`actions.py`）：

1. 守卫：正式模式、会话有效、CSRF、未停用、动作在注册表中、参数按动作 schema 校验。
2. 预占：`INSERT player_web_operations(op_key, ..., status='pending')`；主键冲突时读取已有记录：参数摘要相同则返回已有结果（`pending` 时返回“处理中”，前端轮询），不同则拒绝 `player_web_idempotency_key_reused`。
3. 执行：调用注册表中的 handler，传入 `operation_id = web:<action>:<user_id>:<op_key>`；feature 内部的 `OperationLedger` 保证同一 `operation_id` 不会二次结算。
4. 落回执：把 `OperationOutcome` 映射成 `status/reason/subject/receipt_json`，同一工作单元内写 `player_web_operations`、`player_web_messages` 和推送 outbox（10.1）。
5. 异常：feature 抛出未知异常时记录日志与定位号，回执 `status='unknown'`，**不写“未扣费”**；随后用同一 `operation_id` 调用 feature 的 replay / 查询接口（如 `direct_breakthrough_replay`、`closing_replay`）尝试补齐结果，补齐后更新回执。

步骤 3 与步骤 4 不在同一事务（feature 自己提交）。若进程在两步之间退出：`GET /operations/<op_key>` 或清理任务发现 `pending` 超过 30 秒时，用 `operation_id` 查询对应 feature 的账本 / 回放接口重建回执；查不到账本记录才判定“未执行”并标 `failed`（`player_web_operation_not_started`）。没有证据时状态保持 `unknown`，页面引导玩家先查看修为 / 背包。

### 9.2 状态映射

| `OperationOutcome.status` | 网页 `status` | 页面 | 推送 |
|---|---|---|---|
| `applied` / `replayed` | `applied` | 成功，展示前后数值 | 推送摘要 |
| `rejected` | `rejected` | 已拒绝 + `reason_text(code)` + 对象 | 推送原因 |
| `failed`（已知失败，已回滚） | `failed` | 处理异常 + 定位号 + “请先查看状态” | 推送定位号，不写未扣费 |
| 抛出异常 / 超时 | `unknown` | 结果未知 + 定位号 + “查询结果” | 结果确定后再推送 |

### 9.3 修炼与闭关

- **开始修炼**：`buff_application.training_start(operation_id=web:..., user_id)`，写入 `normal_training_operations`（含 `scheduled_time`）。
- **结算**：`jobs.py` 注册任务 `player_web.training_settle`（每 10 秒，`concurrency_policy=skip`）：查询 `operation_id LIKE 'web:%' AND status='pending' AND scheduled_time <= now - grace` 的记录（加索引或限定 `LIMIT 50`），逐条调用 `buff_application.training_complete(operation_id, user_id, task_period=...)`；结果写回执、消息中心、推送。
- 只处理 `web:` 前缀，**不触碰 QQ 指令发起的修炼**（它们仍由 handler 协程结算，刷新时补结算的现有逻辑不变）。
- 懒结算：网页读取 `/api/p1/training` 时若本人存在已到期的 `web:` 修炼，同步调用一次 `training_complete`（幂等）。
- 闭关 / 出关 / 灵石出关：没有定时结算，玩家点“出关”时调用 `closing_settle`，与 QQ `出关` 相同。
- 现有 `normal_training_operations` 若缺少 `(status, scheduled_time)` 索引，在 `player_web` 迁移中补建（迁移前在隔离库确认现有索引）。

### 9.4 P0 动作能力核对

| 动作 | 现有入口 | 结论 | 需要的工作 |
|---|---|---|---|
| 修炼 | `buff_application.training_start/complete` | 可直接调用 | 补结算任务（9.3） |
| 灵石修炼（预览 + 确认） | `buff_application.stone_training` | 可直接调用 | 预览数值从同一计算函数取 |
| 闭关 / 出关 / 灵石出关 | `closing_enter`、`closing_settle` | 可直接调用 | — |
| 直接突破 | `base_application.breakthrough` / `settle_direct_breakthrough` | 可直接调用 | 连续突破由网页循环调用，每次独立操作号；汇总推送（Q18） |
| 渡厄 / 渡厄金丹突破 | 在 handler 中组合扣丹与突破 | **需薄包装** | 从 handler 抽出 `execute_*` 函数，QQ 与网页共用；同 fixture 对照测试 |
| 签到、新手礼包、仙途奇缘 | 各自 feature application（`sign_in` 等） | 编码前逐项核对 | 没有 application 的先抽薄包装 |
| 使用物品 / 装备 / 卸下 / 学习功法 | `back_application.use_item` 等；部分物品类型仍走旧分支 | **部分需薄包装** | 一期网页只开放已走 application 的物品类型，其余在物品详情中显示“请回 QQ 使用”和指令 |

“薄包装”规则：只移动代码、不改判断顺序和文案；QQ handler 改为调用包装函数；每个包装加 `command_probe` 对照测试，证明 QQ 回复改动前后一致。

### 9.5 群上下文（D9）

网页操作没有群：调用 application 时 `group_id` 传空，场景标记为 `web`。依赖群开关或按群生效加成的玩法（编码前逐项检查 P0 动作的 application 参数），一律按“私聊场景”处理；若某动作必须有群，网页不开放并走玩法指引。

## 10. QQ 推送

### 10.1 投递链路

```mermaid
sequenceDiagram
    participant W as 玩家端线程
    participant DB as domain_outbox
    participant J as NoneBot 任务 player_web.push_dispatch（每 2 秒）
    participant D as MessageDeliveryService
    W->>DB: append(event_id=web-push:<op_key>, aggregate_type=player_web, payload)
    W-->>W: push_status=queued
    J->>DB: pending(limit=20, aggregate_type=player_web)
    J->>D: send_to_user(bot, push_c2c_openid, 消息 + “查看详情”按钮)
    alt 成功
        J->>DB: mark_sent；回执 push_status=sent
    else 不可重试（未授权 / 不是好友 / 主动消息额度用尽）
        J->>DB: mark_dead；push_status=no_friend 或 not_allowed
    else 可重试（网络 / 限频）
        J->>DB: mark_failed(next_attempt_at=指数退避)，最多 3 次后 dead；push_status=failed
    end
```

- 去重：`event_id = web-push:<op_key>`，`INSERT OR IGNORE` 保证同一操作号只入队一次；连续突破汇总用 `web-push:<batch_key>`。
- 推送内容由 `push.py` 渲染，与结果页使用同一份 `receipt_json`，开头注明【网页操作】，带回执号与“查看详情”链接按钮（指向 `/t/...` 新票据或直接 `/app#/receipt/<op_key>`，会话有效时直接打开）。
- 选择 bot：从已连接的 QQ 官方 bot 中选一个（编码时复用现有广播 / 定时推送选择 bot 的方式，不另写规则）；没有在线 bot 时保持 pending。
- 推送失败不影响回执中的业务状态；页面只显示推送状态。

### 10.2 推送目标

1. `player_web_accounts.push_c2c_openid`：由 6.4 的私聊事件采集；角色本身就是私聊 openid 时直接使用 `user_id`。
2. 角色在群里创建（`user_id` 是 `member_openid`）时，通过 `player_web_identities` 用 `union_openid` 找到该玩家的 `c2c` openid。
3. 都没有：`push_status=no_friend`，页面提示“添加机器人好友并私聊一次后即可接收推送”（不补发历史）。

### 10.3 平台限制（待验证）

QQ 官方机器人主动私聊有授权与额度限制（错误码如 40034105），`classify_delivery_error` 已有分类；M2 开工前实测：好友 / 非好友、24 小时内是否需要用户先发消息、每日额度。若额度不足，降级为只推关键操作（突破、出关、使用物品），其余只记消息中心（需求 Q16）。

### 10.4 定时结算记录进消息中心

现有 QQ 推送点（修炼结束、悬赏可结算等）不改变发送行为，只额外调用 `player_web.messages.record(user_id, kind='push', ...)`（玩家端关闭时为空操作，失败只记日志）。首版只接入修炼结束、闭关、悬赏三类，其余按需追加。

## 11. QQ 侧改动

### 11.1 指令 `网页`

- 私聊 / 群聊均可；签发票据（模式决定 `view` / `login`），回复：

```
修仙网页版（查阅模式 · 5 分钟内有效）
[打开修仙网页版]   ← 链接按钮；群聊限发起人点击
```

- 不支持键盘按钮的环境（OneBot、markdown 未开启）退回纯文本链接；纯文本链接无法限制点击者，依靠短有效期（查阅模式）或互联身份核对（正式模式）。
- 玩家端关闭时回复“网页版暂未开放”。未建角色时回复建档引导（复用现有 `我要修仙` 提示）。

### 11.2 链接按钮附加

- `link_buttons.attach_web_entry(bot, event, user_id, landing) -> list[ButtonSpec]`：开关关闭、玩家端关闭、非 QQ 官方 bot 时返回空列表；否则签发票据并生成 `ButtonSpec(label, url, permission=指定用户)`。
- 7.6 清单中的指令在现有回复里追加按钮行，**不改变原有文字与结算**。`handle_send`（`adapters/nonebot/message_helpers.py:509`）现有的 `k1..v4` 和 `keyboard_rows: list[list[tuple[str, str]]]` 只支持“文案 + 指令”按钮，不支持链接；需要新增可选参数 `link_buttons: list[ButtonSpec] | None = None`（默认 None，行为和输出与现在完全一致），有值时在键盘末尾追加一行链接按钮；不支持键盘的发送路径把链接作为文本追加到消息末尾。
- 群聊按钮的 `specify_user_ids` 使用发起者的 `member_openid`（即当前 `user_id`）。
- 链接域名需在 QQ 机器人管理端登记（待验证 V1）。

## 12. HTTP 接口清单

| 方法 | 路径 | 模式 | 说明 |
|---|---|---|---|
| GET | `/healthz` | — | 存活检查（不暴露版本） |
| GET | `/v/<token>` | view | 查阅票据进入 |
| GET | `/t/<token>` | formal | 登录票据进入，跳 QQ 互联 |
| GET | `/oauth/callback` | formal | 互联回调 |
| POST | `/enter` | formal | 确认进入，建立会话 |
| GET | `/app` | view / formal | H5 外壳（单页，hash 路由） |
| GET | `/s/<share_code>` | 任意 | 分享名片页（服务端渲染） |
| GET | `/api/p1/me`、`/profile`、`/backpack`、`/items/<id>`、`/breakthrough`、`/training`、`/ranks/<kind>`、`/guides/<key>` | view / formal | 只读 |
| GET | `/api/p1/messages`、`/operations/<op_key>` | formal | M2 |
| POST | `/api/p1/actions/<action>` | formal | M2 写操作 |
| POST | `/api/p1/messages/read` | formal | 标记已读 |
| POST | `/api/p1/share`（开启 / 关闭 / 重置） | formal | M1 后在“我的”页操作 |
| POST | `/api/p1/logout` | formal | 退出 |

错误信封：`{ ok:false, error:{ code, message, subject?, error_id? }, request_id }`；`message` 只来自原因码白名单。HTTP 状态：业务拒绝 200 + `ok:false` 或 409（写操作），鉴权 401，模式 / 停用 403，不存在 404，限频 429，未知 500（带定位号）。

## 13. 前端（H5）

- 结构：`templates/app.html` 外壳 + `static/player.js`（hash 路由：`#/home`、`#/profile`、`#/backpack`、`#/breakthrough`、`#/train`、`#/messages`、`#/me`、`#/guide/<key>`、`#/receipt/<op_key>`），按 10–14、17 号原型实现单列布局和底部标签栏。
- 视觉：按需求 6.1（浅色 · 云岫青瓷），CSS 变量定义主色；`prefers-reduced-motion` 时关闭云气与光晕动画。
- 写操作组件：二次确认底部弹层 → 按钮“处理中” → 结果页四态；网络超时后用同一 `Idempotency-Key` 轮询 `/operations/<op_key>`，不重新提交。
- 查阅模式：顶部常驻提示条和倒计时；写操作按钮置灰，点击弹出“查阅模式不支持网页操作”+ 可复制指令（`navigator.clipboard`，不可用时选中文本）。
- 不依赖弹窗新开页面；“回到 QQ”用 `mqqapi://` 尝试拉起，失败时提示手动返回（待验证 V5）。
- 静态资源带内容哈希的查询参数；不引用外部 CDN（CSP 只允许同源）。

## 14. 配置项

配置分两类：

- **部署配置**：公网域名（反向代理地址）、机器人添加链接、机器人二维码链接、QQ 互联 APPID / APPKey。**在 Web 管理端填写，保存后写入 `.env`，重启生效**（14.1–14.4）。
- **运行配置**：开关、模式、有效期等，放在 `XiuConfig`，加入 `CONFIG_EDITABLE_FIELDS`（分类“玩家网页端”），沿用现有配置页（14.5）。

### 14.1 部署配置项（`.env`）

| `.env` 键 | 管理端名称 | 校验 | 说明 |
|---|---|---|---|
| `XIUXIAN_PLAYER_WEB_PUBLIC_BASE_URL` | 公网访问地址（反向代理域名） | 必须是 `https://域名[:端口]`，不带路径、查询串和 `#`；去掉末尾 `/`；不接受 `localhost` 和内网 IP | 玩家端所有链接（票据、名片、推送“查看详情”）都由它拼出；为空时不签发票据、不生成名片链接；QQ 互联回调地址由它派生 |
| `XIUXIAN_PLAYER_WEB_BOT_ADD_URL` | 机器人添加链接 | `https://` 开头，长度 ≤ 512 | 新玩家引导页“添加机器人好友”、名片页“我也要修仙”按钮的跳转地址 |
| `XIUXIAN_PLAYER_WEB_BOT_QRCODE_URL` | 机器人二维码链接 | `https://` 开头的图片地址，长度 ≤ 512；可留空 | 引导页和名片页展示的二维码图片；留空时由服务端用“机器人添加链接”现场生成二维码（复用 `adapters/web/qq_bind.py` 已有的 `qr_png_bytes`），两项都空则不显示二维码 |
| `XIUXIAN_QQ_CONNECT_APPID` | QQ 互联 APPID | 1–20 位数字 | 正式模式必填 |
| `XIUXIAN_QQ_CONNECT_APPKEY` | QQ 互联 APPKey | 16–64 位字母数字；**只写不回显** | 正式模式必填；页面只显示“已设置 / 未设置” |
| （不存储） | QQ 互联回调地址 | 只读展示 | `<公网访问地址>/oauth/callback`，供服主复制到 QQ 互联后台 |

只有这 5 个键由管理端写入 `.env`。`XIUXIAN_PLAYER_WEB_SECRET`（签名 Cookie 用）仍由程序首次启动时自动生成，保存在数据目录（权限 600），不在页面展示。

### 14.2 写入 `.env` 的方式

新增共享模块 `infrastructure/config/env_file.py`，规则与现有 `qq_bind` 写 `QQ_BOTS` 一致并做通用化：

1. **定位文件**：与 `adapters/web/qq_bind_routes.py:_env_file()` 相同的规则——优先 NoneBot driver 的 `_env_file`，否则依次找当前目录的 `.env.dev`、`.env`，都没有时新建 `.env.dev`。页面上显示实际写入的文件路径。现有 `qq_bind` 代码本次不改。
2. **只改目标键**：逐行解析，已存在的键原地替换该行，不存在的键追加到文件末尾的注释块 `# 修仙玩家网页端（由管理面板写入，重启生效）` 下；其他行、注释、空行、顺序原样保留；同一个键出现多次时替换最后一次（与 dotenv 取值一致）并在页面提示。
3. **值的格式**：校验通过的值统一写成 `KEY="value"`；校验阶段已拒绝换行、回车、`"`、`\`、`$`、反引号和其他控制字符，防止注入新的配置行或触发变量展开。
4. **原子写入与备份**：先复制一份带时间戳的备份 `<文件名>.bak.<YYYYmmddHHMMSS>`（不覆盖旧备份，权限与原文件一致、最多 600），再写同目录临时文件、`fsync`、`os.replace` 替换；新建文件时权限 600。写入失败时原文件不变，页面显示具体原因（无写权限、磁盘满等）和定位号。
5. **清空**：输入框留空表示“不修改”；需要清空时勾选“清除此项”，对应行改为 `KEY=""`（不删除行，便于对照）。APPKey 同理，留空即保留原值。

### 14.3 生效方式：重启生效

- 玩家端在**启动时**一次性读取这 5 项（通过 `infrastructure/config/runtime_settings.settings`，即 NoneBot driver config，其值来自 `.env`），生成不可变的部署配置快照；运行期间不重新读文件。所以保存后**必须重启 Bot 才生效**。
- 管理端每一项同时显示两列：**已保存（`.env`）** 和 **当前生效（运行中）**；两者不同时标“待重启”，页面顶部显示“有配置等待重启生效”。
- 页面提供“重启生效”按钮：复用现有 `adapters/web/qq_restart.py` 的 `detect_restart` / `schedule_restart`，必须二次确认；不支持自动重启的环境（Docker、Windows 等）显示现有提示，让服主手动重启。保存和重启是两个独立操作，保存后可以先不重启。
- **系统环境变量覆盖提示**：如果某个键同时出现在进程环境变量里（例如 Docker `-e`），它会覆盖 `.env` 中的值；页面对这一项标出“已被系统环境变量覆盖，修改 `.env` 不会生效”，避免服主误以为保存失败。
- 启动时校验：值不合法（例如手工把 `.env` 改成 `http://`）时，玩家端不启动对应能力（不签发票据 / 不允许切到正式模式），日志和管理端给出具体原因，**不影响机器人本身启动**。

### 14.4 管理端接口（内网管理面板）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/player-web/deploy-config` | 返回每项的已保存值、当前生效值、是否待重启、是否被环境变量覆盖、写入的文件路径；APPKey 只返回 `set: true/false` |
| POST | `/api/player-web/deploy-config` | 提交要修改的项（留空不改、`clear: true` 清除）；逐项校验，任一项不合法则整体不写入并返回每项的具体原因 |
| GET | `/api/player-web/restart-capability` | 复用重启能力检测 |
| POST | `/api/player-web/restart` | `confirm: true` 才执行 |

要求管理员登录和管理面板现有 CSRF；每次保存写 `web_audit`，只记录**改了哪些键**和操作者，不记录值（APPKey 尤其不记）。

### 14.5 运行配置项（`XiuConfig`，现有配置页）

| 配置 | 默认 | 说明 |
|---|---|---|
| `player_web_enabled` | `false` | 总开关；修改后需重启生效（端口监听） |
| `player_web_mode` | `view` | `view` / `formal`；切到 `formal` 前检查第 15 节的条件 |
| `player_web_mode_epoch` | `1` | 切换模式时自动加一，不手改 |
| `player_web_host` / `player_web_port` | `127.0.0.1` / `5889` | 监听地址；重启生效 |
| `player_web_trusted_proxies` | `127.0.0.1` | 只信任这些来源的 `X-Forwarded-For/Proto` |
| `player_web_ssl_cert` / `player_web_ssl_key` | 空 | 可选直接 HTTPS |
| `player_web_view_ticket_ttl` | `300` | 秒；校验范围 60–1800 |
| `player_web_login_ticket_ttl` | `300` | 秒 |
| `player_web_session_days` | `7` | 天 |
| `player_web_link_button_enabled` | `false` | QQ 回复附加链接按钮 |
| `player_web_push_enabled` | `true` | 网页操作推送 QQ |
| `player_web_share_enabled` | `true` | 分享名片 |
| `player_web_share_invite_counts_for_reward` | `true` | 名片邀请是否计入现有邀请奖励人数（Q24） |

## 15. 管理端（挂在现有管理面板，内网）

`features/player_web/web.py` 提供蓝图，挂到现有管理 app，沿用管理面板的登录与审计：

| 里程碑 | 功能 |
|---|---|
| M0 | **部署配置页**（14.1–14.4：公网访问地址、机器人添加链接、二维码链接、QQ 互联 APPID / APPKey，保存写入 `.env`，显示已保存 / 当前生效 / 待重启，重启按钮）；运行配置（14.5，沿用现有配置页）；模式切换（切到 formal 前检查：公网访问地址、APPID、APPKey 均**已生效**（不只是已保存）、Union_openid 采集数 > 0）；按道号 / 玩家 ID 查询：名片状态、访问次数、停用 / 恢复分享；名片邀请关系查询（`source='share_card'`） |
| M1 | 停用 / 启用网页登录（填写原因）、强制下线（撤销全部会话）、会话列表 |
| M2 | 网页操作回执与推送记录查询；推送 outbox 积压与死信数量 |

所有写操作记 `web_audit`。管理端接口不在玩家端 app 上注册。

## 16. 安全

| 威胁 | 措施 |
|---|---|
| 冒充他人 | 身份只来自服务端调用 QQ 互联的结果；页面不提交身份字段；unionid 与票据 union_openid 必须一致；会话绑定 `user_id` |
| 票据被转发 | 查阅模式：短 TTL、群聊按钮限发起人、只读、不展示 QQ 号 / openid；正式模式：互联身份不一致直接拒绝、一次性 |
| 票据 / 分享码枚举 | ≥128 位随机；按 IP 限频（票据 / 回调 20 次每分钟，名片 60 次每分钟），超限 429；失败响应不区分原因（名片） |
| OAuth CSRF / 重放 | `state` 随机且与签名 Cookie 绑定，10 分钟过期、用后即删；`code` 只能用一次（QQ 互联保证）；`redirect_uri` 固定 |
| CSRF | 双提交 Token + Origin 校验 + SameSite=Lax |
| XSS | Jinja 自动转义；前端只用 `textContent` 插入数据；CSP `default-src 'self'; img-src 'self' data:; frame-ancestors 'none'` |
| 点击劫持 | `X-Frame-Options: DENY` |
| 会话泄露 | HttpOnly + Secure；数据库只存摘要；7 天绝对过期；可强制下线 |
| 管理面板暴露 | 玩家端 app 不导入管理路由；独立端口；部署文档明确管理端口不转发公网；玩家端 app 启动时检查 `public_base_url` 必须是 https |
| `.env` 被篡改或注入 | 只有管理员能写；只允许 14.1 的 5 个键；值经白名单校验，拒绝换行、引号、`$` 等字符；原子写入 + 时间戳备份；审计只记键名不记值；APPKey 只写不回显、不写日志 |
| 外部二维码图片 | 配置了二维码链接时，CSP 的 `img-src` 只额外放行该链接的源（协议 + 域名），不放开通配；未配置时用服务端生成的二维码（同源） |
| 日志泄密 | 不记录令牌、code、access_token、APPKey；URL 中的令牌在访问日志中脱敏（自定义 Werkzeug 请求日志） |
| 滥用写操作 | 写接口每玩家每秒 2 次；沿用各玩法自身冷却 |
| 代理头伪造 | 只信任 `player_web_trusted_proxies` 的 `X-Forwarded-*`（`ProxyFix` 按配置的跳数） |

## 17. 失败契约与原因码

原因码加到 `core/player_reasons.REASONS`，网页回执、失效页和 QQ 推送用同一文案。

| 原因码 | 场景 | 玩家看到的下一步 |
|---|---|---|
| `player_web_disabled` | 玩家端关闭 | — |
| `player_web_not_in_mobile_qq` | 非手 Q 环境（仅引导） | 扫码 / 回 QQ 发 `网页` |
| `player_web_ticket_invalid` / `_expired` / `_used` | 票据问题 | 回 QQ 发 `网页` |
| `player_web_ticket_mode_mismatch` | 模式切换后的旧票据 | 回 QQ 发 `网页` |
| `player_web_view_mode_read_only` | 查阅模式写请求 | 复制指令回 QQ |
| `player_web_oauth_cancelled` | 用户取消授权 | 重新授权 |
| `player_web_oauth_state_invalid` | state 不一致 / 过期 | 重新从 QQ 进入 |
| `player_web_oauth_verify_failed` | 换 token 或 `/me` 失败、client_id 不符 | 重试；仍失败显示定位号 |
| `player_web_identity_mismatch` | unionid 与票据不一致 | “该链接属于其他 QQ 账号的角色” |
| `player_web_union_openid_missing` | 签发时事件无 Union_openid | 联系服主（开通状态） |
| `player_web_no_character` | 无角色 | 新玩家引导 |
| `player_web_login_disabled` | 服主停用（附原因） | — |
| `player_web_session_expired` / `_revoked` | 会话过期 / 被下线 | 回 QQ 发 `网页` |
| `player_web_csrf_invalid` | CSRF 失败 | 刷新页面 |
| `player_web_rate_limited` | 限频 | 稍后再试 |
| `player_web_idempotency_key_reused` | 同一操作号不同参数 | 刷新页面 |
| `player_web_operation_not_started` | 有证据表明未执行 | 可重试 |
| `player_web_share_not_enabled` / `_disabled_by_admin` | 名片未开启 / 被停用 | 回 QQ 发 `分享名片` / — |
| `player_web_invite_code_invalid` / `_rate_limited` | 邀请码无效 / 尝试过多 | — |
| （业务拒绝） | 来自 feature 的 `OperationOutcome.code` | 原样使用已有原因码与对象 |

未知异常：记录 `logger.exception` + 定位号（`uuid4().hex[:12]`）+ `request_id`，回复“处理异常（定位号 xxxx）”，不静默、不写“未扣费”。

## 18. 可观测性

- 日志前缀 `[玩家网页]`，记录 `request_id`、路由、耗时、状态码；令牌脱敏。
- 计数（进程内，管理端展示）：票据签发 / 兑换 / 失败按原因、互联校验成功率、会话数、名片访问、邀请绑定、写操作四态、推送成功 / 死信、补结算次数、身份采集写库次数与失败数。
- 审计表 `player_web_audit` 保留 180 天，清理任务每日执行。

## 19. 测试与验证

按 AGENTS 约定：开发中只跑直接相关测试；整批稳定后汇总回归；涉及数据库的测试只在 `XIUXIAN_MYSQL_SCHEMA_PREFIX=test_fix_` 隔离库执行，不对真实库做写入测试；验证加锁串行。

| 层 | 内容 | 文件（新增） |
|---|---|---|
| 单元 | 令牌生成与摘要、TTL 边界、纪元失效、一次性兑换并发（两个线程同时兑换只成功一个）、邀请码字母表与“至少两个字母”、公开字段白名单 | `tests/test_player_web_tokens.py`、`tests/test_player_web_share.py` |
| 仓储 / 迁移 | `player_web.*` 迁移在空库与已有库上执行、幂等；`10-game_data.sql` 与迁移一致 | `tests/test_player_web_migrations.py` + 现有 `test_mysql_schema_files_match.py` |
| HTTP | Flask test client：查阅模式只读（所有写接口 403）、模式切换后旧票据失效、会话过期 / 撤销、CSRF、Origin、限频、名片失效页不区分原因、安全响应头；**管理面板 Cookie 访问玩家端、玩家端 Cookie 访问管理端都被拒绝** | `tests/test_player_web_routes.py`、`tests/test_player_web_isolation.py` |
| OAuth | 用 `httpx.MockTransport` 模拟 QQ 互联：取消授权、state 不一致、client_id 不符、unionid 不一致、`/me` 超时；断言日志中没有 code / token | `tests/test_player_web_oauth.py` |
| QQ 指令 | `command_probe` 驱动：`网页`（view / formal / 关闭 / 未建角色 / 群聊按钮限定）、`分享名片` / `确认分享名片` / `关闭名片` / `重置名片`、`邀请码 <名片码>` 与 `邀请码 <ID>` 两种写法；按钮开关关闭时 7.6 清单指令的回复与基线一致 | `tests/test_player_web_commands.py` |
| 规则同源 | 同一 fixture 下，网页动作与 `command_probe` 驱动 QQ 指令的数值结果、冷却、扣费一致（修炼、灵石修炼、出关、直接突破、渡厄突破、使用物品各一组） | `tests/test_player_web_action_parity.py` |
| 幂等与回执 | 同一 `Idempotency-Key` 重放只结算一次；参数不同被拒；执行中进程中断后由账本重建回执；`unknown` 不写“未扣费” | `tests/test_player_web_actions.py` |
| 推送 | outbox 去重、不可重试错误进死信、可重试退避、推送失败不改业务状态、未加好友状态 | `tests/test_player_web_push.py` |
| 修炼补结算 | 只结算 `web:` 前缀、到期 + grace 后才结算、与懒结算并发只结算一次、不触碰 QQ 修炼 | `tests/test_player_web_training.py` |
| 身份采集 | 采集写库失败不影响事件处理；LRU 节流；私聊刷新推送目标 | `tests/test_player_web_identity.py` |
| 部署配置 | `.env` 写入：替换已有键、追加新键、保留其他行和注释、重复键处理、拒绝换行 / 引号 / `$` 注入、时间戳备份不覆盖、原子替换失败时原文件不变、新文件权限 600；接口：未登录 401、APPKey 不回显、校验失败整体不写入、待重启标记、环境变量覆盖提示、审计不含值；启动时读取快照，运行期改文件不生效 | `tests/test_player_web_env_file.py`、`tests/test_player_web_deploy_config.py` |
| 回归 | 受影响的现有测试组：邀请（compensation）、修炼与闭关（buff）、突破（base）、背包（back）、消息投递、配置编辑 | 现有测试 |

本机执行方式（本机没有 `flock`，用 Python 文件锁；解释器 `.venv/bin/python`）：

```bash
set -a; source bin/runtime.env; set +a
export XIUXIAN_MYSQL_SCHEMA_PREFIX=test_fix_
.venv/bin/python - <<'EOF'
import fcntl, subprocess, sys
with open('/tmp/nonebot-project-validation.lock', 'a') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    sys.exit(subprocess.call([
        '.venv/bin/python', '-m', 'pytest', '-p', 'no:cacheprovider', '-q',
        'tests/test_player_web_tokens.py', 'tests/test_player_web_routes.py',
    ]))
EOF
```

**必须真机 / 真平台实测、不能只靠测试宣称通过的项**：QQ 互联授权在手 Q 内置浏览器的表现、Union_openid 与互联 unionid 的一致性、链接按钮域名登记、主动私聊额度、`mqqapi://` 拉起、360px 布局与首屏 ≤ 3 秒。

## 20. 里程碑与交付批次

每个批次“实现 + 测试”完整交付，白名单提交到 `feature/web-player` 并核对 CI；合并 `develop` / `main`、打 tag、部署需要单独授权。

| 批次 | 内容 | 依赖 | 验收（对应需求第 11 节） |
|---|---|---|---|
| **M0-1 基础** | `features/player_web` 骨架、迁移 `player_web.001`（identities / tickets / accounts / share_cards / audit）、运行配置项、**部署配置页与 `.env` 写入（14.1–14.4）**、独立 server 与 `create_player_app`、安全头、限频、身份采集 preprocessor | 无 | 6（玩家端关闭不可访问、与管理端隔离） |
| **M0-2 查阅模式** | 指令 `网页`、`view` 票据、`/v/`、H5 外壳与只读页（档案、背包、修为与突破、排行）、失效页、非手 Q 引导页、写操作拦截与玩法指引弹层 | M0-1；公网 HTTPS 域名 | 16、7（360px） |
| **M0-3 分享名片** | `分享名片` / `确认分享名片` / `关闭名片` / `重置名片`、`/s/` 名片页、`邀请码` 扩展与 `bind(source)`、管理端名片查询与停用 | M0-1 | 18、19 |
| **M0-4 链接按钮** | `link_buttons` + 7.6 清单指令附加按钮（开关默认关） | M0-2；域名登记（V1） | 15、10（查阅部分） |
| **M1-1 互联接入** | `qq_connect.py`、`/t/`、`/oauth/callback`、确认页、`player_web.002`（sessions）、会话与 CSRF、退出、新玩家引导页、模式切换与纪元 | APPID / APPKey；Union_openid 开通；V2–V4 实测 | 10、11、12、13、17 |
| **M1-2 管理端** | 停用 / 启用网页登录、强制下线、会话查询 | M1-1 | 13 |
| **M2-1 写操作框架** | `player_web.003`（operations / messages）、动作注册表、幂等与回执、结果页四态、消息中心 | M1-1 | 4 |
| **M2-2 P0 动作** | 修炼（补结算任务）、灵石修炼、闭关 / 出关、直接 / 渡厄突破、签到 / 礼包 / 奇缘、使用物品（按 9.4 核对结果） | M2-1；薄包装 | 1、2、5、14 |
| **M2-3 推送** | outbox 投递任务、推送目标解析、推送状态展示、“我的”页推送信息 | M2-1；V6 实测 | 8、9 |

M0 全部批次不依赖主体申请进度，可先上线；M1 起需要 Union_openid 开通。M3（P1 玩法页）另出方案。

## 21. 待验证项与需要服主提供的信息

| 编号 | 待验证 / 待提供 | 时间点 | 影响 |
|---|---|---|---|
| V1 | QQ 官方机器人链接按钮的域名登记要求（是否需要在机器人管理端配置、是否要求备案） | M0-2 前 | 链接按钮能否显示；不行时先用纯文本链接 |
| V2 | QQ 互联网站应用审核通过，回调地址填管理端显示的 `<公网访问地址>/oauth/callback`；APPID / APPKey 在管理端“部署配置”填写并重启 | M1 前 | 正式模式 |
| V3 | 机器人事件 `author.union_openid` 与 QQ 互联 `/me?unionid=1` 返回的 `unionid` 是否同值、是否需要换算；私聊与群事件是否都带 | M1-1 第一步 | 身份核对算法 |
| V4 | 手 Q 内置浏览器中 QQ 互联授权是否需要手动确认、`display=mobile` 页面表现 | M1-1 | 首屏耗时与体验 |
| V5 | H5 能否通过 `mqqapi://` 回到 QQ / 打开机器人资料页 | M0-2 | 引导页按钮；不行时只显示二维码和文字 |
| V6 | 主动私聊条件与额度（好友、24 小时窗口、每日条数） | M2-3 前 | 推送降级策略（Q16） |
| P1 | 公网 HTTPS 域名与反向代理（服主搭建），在管理端“部署配置”填写公网访问地址并重启 | M0-2 前 | 必需 |
| P2 | 机器人添加链接 / 二维码链接（服主在管理端“部署配置”填写并重启） | M0-2 | 新玩家引导、名片“我也要修仙” |
| Q24 | 名片邀请是否计入现有邀请奖励人数（需求文档） | M0-3 前 | 默认计入 |

## 22. 明确不改动的内容

- 不改任何玩法的概率、冷却、体力、收益、扣费规则和 QQ 回复文案（7.6 清单只在开关打开时追加按钮行）。
- 不改现有管理面板的登录、权限和路由；不修复管理面板已有问题（另立任务），只确保玩家端不受其影响。
- 不改 `user_xiuxian` 主键与现有 openid 体系；不合并群聊与私聊角色。
- 不改现有邀请规则与奖励发放逻辑（只增加 `source` 参数和名片邀请码解析）。
- 不新增数据库、缓存中间件或 Python 依赖。
- 不在真实数据库上做写入测试；迁移只在隔离库验证。
