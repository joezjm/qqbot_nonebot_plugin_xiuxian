# Web 玩家端（H5）技术方案 · 一期 MVP

> 分支：`feature/web-player`（基于 `develop` @ `4219d287`）。
> 依据：[`Web玩家端需求设计方案.md`](Web玩家端需求设计方案.md) v0.9（一期 MVP：临时票据跳转 H5 只读查看）与原型 17、18（主）、10、12、14、15。
> 状态：**技术方案 v2.1（一期 MVP），待确认**。v2.0 已于 2026-12-29 确认（含帮助页按钮 11.3、链接按钮 11.2）；v2.1 对应需求 v0.10：角色档案一屏全状态；底部标签改为“总览 / 日常 / 排行榜 / 背包”，修炼、突破改为二级页；链接有效期改为默认 24 小时（T4、6.1、6.2、9、11.1、12.3、13、16）；网页链接只在私聊出现，取消“预制按钮 + 改去重函数”，新增私聊 / 群聊 openid 一致性验证 V6（已用本机真实消息记录核实为一致，不再阻塞）（2、4、5.1、6.2、7.1、8.2、11、13、14、16、17、19、20）；补数据库访问约束：票据读写走 `DatabaseUnitOfWork`、不占游戏主连接锁、不清游戏读缓存，玩家端读并发上限，更正榜单快照失效说法，新增 5.3 数据库访问汇总（2、5、6.2、7.1、7.2、14、16）。第 2 节补读取路径的副作用与榜单事实，7.1 / 7.2 / 7.3 改接口与计算抽取，新增 7.4 排名读取，8.1 加日常指令，并同步 5 / 9 / 16 / 19 / 20 节。确认（回复“没问题”）后按第 19 节分批编码；本文未改动任何业务代码。
> 范围：一期只做“QQ 发 `网页`（或点 `帮助` 页末尾按钮“修仙状态查看”）→ 机器人签发临时票据链接 → 手机 QQ 内打开 H5 → 只读查看角色状态 → 需要操作时复制指令回 QQ”。QQ 互联正式模式、会话、新玩家引导、分享名片、消息中心、链接按钮附加等全部放到二期；v1.0 的完整设计存档在 [`Web玩家端技术方案-v1.0-二期参考.md`](Web玩家端技术方案-v1.0-二期参考.md)，二期开工时以它为起点重新评估。
> 约定：文中路径均相对 `nonebot_plugin_xiuxian_2/`；“新增”指本方案新建的文件或表；“待验证”指必须在真实平台实测后才能下结论的项，实测前不宣称通过。

## 1. 结论摘要

| 编号 | 决策 | 理由 |
|---|---|---|
| T1 | 新增独立的玩家端 Flask 应用 `create_player_app()`，**单独监听**（默认 `127.0.0.1:5889`），由服主的反向代理提供公网 HTTPS；管理面板（5888）保持内网，两者不共享 app、secret、cookie、路由和权限代码 | 满足 D8 隔离；现有管理端有 `ADMIN_IDS` 为空时放行、信任 `X-Role` 头、弱默认 secret 等问题，不能暴露到公网 |
| T2 | 玩家端用 Flask + Werkzeug 线程（与管理面板同栈），不挂到 NoneBot 的 ASGI 应用上 | 读取链是同步数据库调用；独立线程避免网页流量阻塞机器人事件循环；不引入新框架、不新增依赖 |
| T3 | 新建 feature `features/player_web/`，一期**只建一张表** `player_web_tickets`（`game_db`，迁移 `player_web.001`） | MVP 只需要票据；会话、身份、名片、消息等表随二期再建 |
| T4 | **静态临时票据**：`secrets.token_urlsafe(32)` 生成，库里只存 SHA-256 摘要；默认 24 小时、可配 300–86400 秒，有效期内可重复打开；首次打开后把票据写入 HttpOnly Cookie 并 302 去掉 URL 中的票据 | 链接不含玩家身份、不可伪造；落库可随总开关整体失效；Cookie 让页面间跳转无需每个链接都带票据 |
| T5 | **全站只读**：玩家端只注册 GET 路由，并在 `before_request` 中对 GET / HEAD 以外的任何方法统一返回 405 + `player_web_read_only`；玩家端线程**不写任何表** | 需求 D19 / 第 8 节规则 5“服务端只读守卫”；MVP 没有会话，连“进入 / 退出”写请求都不存在，守卫可以做到“零写入” |
| T6 | “去 QQ”引导用统一的**指令对照表** `guide_commands.py`（操作键 → 指令模板 + 参数规则），测试断言每条指令的首词都在 `build_registry().command_index()` 中且为普通用户权限 | 需求第 8 节规则 3“指令正确”；指令改名时测试先失败 |
| T7 | 读模型只调用 application / repository 的读方法；`我的修为` 的数值目前在 handler 里计算（`features/buff/presentation/buff_commands.py:1261`），抽成纯函数后 QQ 与网页共用，抽取前后 QQ 回复逐字一致 | 规则同源，页面数值与 QQ 查询一致（需求验收 4） |
| T8 | 前端不引入构建链：Jinja 渲染 H5 外壳 + 原生 JS（ES2017）+ 一份 CSS；接口 JSON 信封沿用 `adapters/web/app.py` 的 `{ok, data, error, request_id}` | 仓库没有 Node 构建链；手 Q 内置浏览器兼容性好；二期可复用接口 |
| T9 | 部署配置“公网访问地址（反向代理域名）”在 Web 管理端填写，写入 `.env`，**重启生效**；写 `.env` 的模块做成通用的，二期再加机器人添加链接、QQ 互联 APPID / APPKey 时直接复用 | 用户已确认的配置方式；一期只有这一项是必需的 |

## 2. 现状与约束（代码事实）

| 事实 | 位置 | 对方案的影响 |
|---|---|---|
| 管理面板是全局 Flask `app`，`start_web_server()` 用 `make_server(..., threaded=True)` 在 `xiuxian-web` 线程监听；启停挂在 `register_legacy_startup/shutdown` | `adapters/web/server.py:53`、`adapters/web/core.py` | 玩家端照同样方式起第二个 server，独立启停 |
| 另有 `create_app()`（`/api/v1`、统一信封），但带 `X-Role` 头信任和弱默认 secret | `adapters/web/app.py:63`、`:82` | 只借鉴信封格式，不复用这个 app |
| 迁移：`Migration(version, name, apply)`，统一在 `build_migrations()` 注册；未列入其他库的迁移默认落到 `game_db`；迁移 SQL 用 SQLite 方言，由数据库层翻译到 MySQL | `plugin.py:345`、`plugin.py:833`、`infrastructure/database/migrations.py:26` | 新表写在 `features/player_web/migrations.py`；同步更新 `infrastructure/database/schema/10-game_data.sql`（`tests/test_mysql_schema_files_match.py` 会校验） |
| 指令注册表：`build_registry().command_index()` 返回“指令名 / 别名 → (feature, 权限)” | `plugin.py:870`、`bootstrap/registry.py:115` | 指令对照表的校验来源（T6） |
| `修仙签到` 由 `features/sign_in/manifest.py` 注册（`adapters/nonebot/commands.py:357`）；`base_commands.py:221` 的旧处理器默认不注册（`XIUXIAN_SIGN_IN_LEGACY_HANDLER`） | 同左 | 校验必须用注册表，不能只扫源码里的 `on_command` |
| `使用` 指令：`使用 物品名 [数量]`，数量缺省为 1，第二个参数按整数解析 | `features/back/presentation/back_commands.py:500`、`:1028-1036` | 引导层生成 `使用 <物品名> <数量>` |
| 拒绝原因：白名单文案表 `REASONS`，不渲染异常消息 | `core/player_reasons.py` | 新增 `player_web_*` 原因码并入 |
| 定位号：`uuid4().hex[:12]`，记录日志 | `adapters/nonebot/command_guard.py` | 网页未知异常沿用 |
| 链接按钮：`qq_inline_command_button` 遇到 `http(s)` 自动设 `action_type=0`（链接），`permission_type` 默认 2；QQ 键盘权限 `0` = 指定用户可点（配合 `specify_user_ids`）、`2` = 所有人可点 | `adapters/nonebot/event_bridge.py:643-694` | 一期链接只发私聊，默认 `permission_type=2` 即可（私聊只有本人），不需要限定点击者（11.2） |
| `reply_enhanced(keyboard_rows=[[(文案, 指令或链接)]])` 经 `MessageSegment.markdown_keyboard` 发送，二元组一律转成所有人可点的按钮；不支持 Markdown 时退回 `fallback_text` 纯文本；Markdown 发送异常也退回纯文本 | `infrastructure/messaging/delivery.py:318-384` | 链接按钮要指定权限（11.2） |
| `qq_inline_keyboard` 对行内的 `QQKeyboardButton` 实例原样透传；但 `reply_enhanced` 先调 `_deduplicate_message_actions`，它用 `for label, command in row` 拆二元组，**放入按钮对象会抛错，整条消息退回纯文本** | `adapters/nonebot/event_bridge.py:727`、`infrastructure/messaging/delivery.py:38-72`、`:351` | 一期只用二元组 `(文案, 链接)`，不放按钮对象；链接不出现在正文中，不会被去重；去重函数不改（11.2） |
| 帮助：`help_in = on_command("修仙帮助", aliases=帮助/菜单/修仙菜单)`，`Cooldown(cd_time=0)`（无冷却）；无关键词时 `send_help_message(..., button_id=XiuConfig().button_id2)`；有关键词时走检索 | `features/base/presentation/base_commands.py:231-232`、`:1113-1150`；名单 `adapters/nonebot/cooldown.py:35` | 帮助按钮只加在无关键词分支；帮助高频且无冷却，签发必须复用（6.2） |
| `send_help_message`：静态 Markdown 与按钮行由 `_cached_help_message_payload`（`lru_cache`）缓存，发送时复制成新列表；只有 `markdown_button_status` 开启且无 `button_id` 时带按钮行；`markdown_status` 关闭或场景不允许时走纯文本 `handle_send2` | `adapters/nonebot/message_helpers.py:1017-1059`、`:509-566` | 动态按钮必须在缓存之外追加，不能进缓存 |
| 群里修仙功能关闭时，`Cooldown` 对帮助只回复“本群修仙功能已关闭”并结束，帮助处理函数不执行；私聊未启用同理 | `adapters/nonebot/cooldown.py:449-471` | 这两种情况天然不出按钮，无需额外判断 |
| 管理员伪装：`get_impersonating_target(user_id)` 非空表示正在以其他角色身份操作 | `features/admin/impersonation_state.py:8` | 伪装中不出帮助按钮，`网页` 也拒绝签发，避免为被伪装角色签发链接 |
| 角色主键：事件里的场景 openid（`event.get_user_id()`）经 `effective_user_id` 换成化身（`身外化身`）当前 ID；QQ 官方机器人私聊取 `user_openid`、群聊取 `member_openid` | `adapters/nonebot/player_checks.py:45-65`、`:270`；`features/info/avatar_application.py:19`；`adapters/nonebot/qq/context.py:124-152` | 票据 `user_id` 取签发时的化身当前 ID。**已核实（V6）**：本机 `message_data.messages` 中 QQ 官方适配器的入站记录里，同一玩家私聊与群聊的 32 位 ID 相同，且在 3 个群中相同，该 ID 即其角色主键（样本 1 人；平台文档不保证，上线后监控） |
| 档案：`PlayerProfileApplication.get_user_profile(user_id)` | `features/info/profile_application.py:20` | 总览 / 档案数据 |
| 修炼进度：`buff_application.training_status(user_id)` 返回未结算的修炼记录（含 `scheduled_time`）或 `None` | `features/buff/application.py:296` | 修炼倒计时 |
| 闭关状态：`user_cd`（`game_storage.get_user_cd`、`in_closing`） | `infrastructure/database/game_storage.py:1871`、`:2075` | 闭关中 / 已闭关时长 |
| `我的修为`：境界、修为、突破加成、修炼效率等在 handler 内计算 | `features/buff/presentation/buff_commands.py:1261-1330` | 抽成纯函数（T7、8.3） |
| `我的修仙信息`：`get_user_xiuxian_info` 汇总档案、灵根加成、战力、突破状态、宗门职位、功法装备、关系、本命法宝、称号、排名，返回 `DETAIL_MAP`；**中途调用 `update_last_check_info_time(user_id)` 写库** | `features/info/presentation/user_info.py:95-306`（写入在 `:231`） | 网页不能直接调用；抽出无副作用的纯计算（7.3） |
| `我的状态`：气血 / 真元、攻击、会心、减伤、抗暴、穿透、速度、BOSS 增伤、修炼效率、饰品、套装、双修保护；**调用 `update_last_check_info_time` 写库，且 `UserBuffDate(user_id)` 默认 `initialize_missing=True`，缺 buff 行时会建行** | `features/buff/presentation/buff_commands.py:1062-1258`；`features/buff/buff_catalog.py:52` | 网页用 `initialize_missing=False` + 抽出的纯计算（7.3） |
| `日常`：13 项状态分别读签到、双修、灵田、宗门任务 / 丹药、悬赏、讨伐、虚神界、秘境、历练、幻境、副本；**`IllusionData.get_or_create_user_illusion_info` 会创建 / 重置用户 JSON 文件，`dungeon_manager.get_player_status` → `ensure_player_status` 会初始化副本状态**；秘境读进程内 `group_rift`；`UserBuffDate(user_id)` 同上 | `buff_commands.py:1443-1703`；`features/illusion/presentation/IllusionData.py:451`；`features/dungeon/presentation/dungeon_manager.py:454` | 这两项要新增只读查询；整体抽成纯计算（7.3） |
| `我的体力`：`user_info['user_stamina']` + `XiuConfig().stamina_recovery_points` | `features/base/presentation/base_commands.py:1589` | 直接读 |
| 榜单：`排行榜` 指令的 5 个榜单 `realm_top` / `stone_top` / `power_top`（前 50）、`scale_top`（全部宗门，QQ 只显示前 50）、`root_top`（前 50），均经 `_shared_rank_snapshot` 走进程级快照缓存（TTL 1 小时，`RLock` 保护）。**普通写入不会使快照失效**（`_commit_write` 只调 `invalidate_database`，不清快照）；只有重连、数据恢复和个别管理操作调用 `invalidate_snapshot_database`，所以榜单最多滞后 1 小时（v2.1 写成“库变更即失效”，已更正） | `features/base/presentation/base_commands.py:1360-1423`、`infrastructure/database/game_storage.py:2119-2207`、`infrastructure/cache/shared_read_cache.py` | 玩家端直接调用同一批方法，与 QQ 共用快照，两边一致且不额外扫表；排行榜页注明“榜单每小时更新”（7.1） |
| 游戏主连接写入：`_repository_connection` 持 `_conn_lock`（`RLock`）使用主连接；`_commit_write` 提交后清空整个游戏库的 2 秒读缓存（`_clear_read_cache`）并调用 `process_read_cache.invalidate_database` | `infrastructure/database/game_storage.py:714-728` | 票据写入**不走**这条路径，否则帮助回复要排队等主连接锁，且每签发一张票据都清一次全局读缓存（5.3） |
| `DatabaseUnitOfWork(database)`：从进程级连接池取连接，退出时提交 / 回滚，不持游戏主连接锁、不清游戏读缓存；feature 仓储（如 `features/info/avatar_repository.py`）都用它 | `infrastructure/database/mysql_uow.py:576-665` | 票据仓储照此实现（5.3） |
| 全进程共用一个 MySQL 连接池，大小 `XIUXIAN_MYSQL_POOL_SIZE`（默认 8，上限 64；本机未设置，取默认）；`game_storage` 的读连接、工作单元最终都从这个池取连接 | `infrastructure/database/mysql_settings.py:131`、`mysql_uow.py:443-469`、`mysql_connection.py` | 玩家端线程与机器人共用连接池，必须限制玩家端读并发（7.2） |
| QQ `日常` 回复按钮的指令来自 `daily_action_buttons`；其中 `悬赏令查看`、`秘境查看`、`历练` 在源码中没有找到同名 `on_command`（已注册的有 `探索秘境`、`开始历练`；悬赏令入口未定位到） | `features/info/status_card.py:160-194` | 日常页的“去 QQ”指令必须过注册表校验（8.1），不直接照搬 |
| 排名：`run_exact_rank_read` 在线程池里执行 `manager.get_exp_and_stone_ranks`（全表扫描），绑定 NoneBot 事件循环、并发上限 2 | `infrastructure/database/exact_rank_reader.py:38-87` | 玩家端线程不能调用它，也不应占用 QQ 的扫描名额（7.4） |
| `我的背包`：按分类组装背包分区（`_build_main_backpack_sections_for_md` 等） | `features/back/presentation/back_commands.py:2321` | 背包读模型从仓储取数据，分类规则与 QQ 端一致（8.3） |
| 指令冷却：`Cooldown(cd_time=...)` 依赖 | 各 `*_commands.py` | `网页` 指令用它防刷 |
| 依赖已有 flask、Werkzeug、cryptography | `requirements.txt` | 不新增依赖 |

## 3. 总体架构

```mermaid
flowchart LR
    subgraph QQ[手机 QQ]
        CHAT[机器人私聊 / 群聊]
        BROWSER[QQ 内置浏览器]
    end
    PROXY[反向代理<br/>HTTPS 公网域名]

    subgraph PROC[NoneBot 进程]
        subgraph LOOP[NoneBot 事件循环]
            ADP[QQ 官方适配器]
            CMD[指令：网页<br/>帮助页按钮]
            JOB[任务：过期票据清理]
        end
        subgraph PW[玩家端线程 xiuxian-player-web :5889]
            PAPP[create_player_app<br/>页面 + /api/p1（只读）]
        end
        subgraph ADM[管理面板线程 :5888（内网）]
            AAPP[现有管理面板 + 部署配置页]
        end
        APP[features/player_web<br/>票据 · 读模型 · 指令对照表]
        FEAT[现有 feature 读方法<br/>info / buff / back / base]
    end
    DB[(MySQL game_data 等)]
    ENV[.env]

    CHAT <--> ADP --> CMD --> APP
    APP -- 签发票据（唯一写入） --> DB
    BROWSER --> PROXY --> PAPP --> APP --> FEAT --> DB
    JOB --> DB
    AAPP -- 写部署配置 --> ENV
```

- **线程模型**：玩家端请求在 Werkzeug 线程中同步执行，只调用读方法；不调用任何 bot API，不写库。票据只由 QQ 指令 `网页` 和帮助页按钮在事件循环侧签发。
- **部署拓扑**：玩家端默认只监听 `127.0.0.1`，由服主的反向代理（Nginx / Caddy 等）终止 HTTPS 并转发到 5889；管理面板端口不做公网转发。一期不做直接 HTTPS 监听。
- **启停**：`adapters/player_web/server.py` 提供 `start_player_web_server()` / `stop_player_web_server()`，挂到 `register_legacy_startup/shutdown`；`player_web_enabled=false`（默认）时不启动、不监听端口。端口占用等启动失败只记日志并在管理端显示，不影响机器人启动。

## 4. 模块划分

```
nonebot_plugin_xiuxian_2/
├── features/player_web/                  # 新增 feature
│   ├── manifest.py                       # FeatureManifest：指令 `网页`、配置、清理任务、迁移版本
│   ├── migrations.py                     # player_web.001：player_web_tickets
│   ├── schemas.py                        # ViewTicket、各读模型 DTO
│   ├── repository.py                     # 票据 SQL（插入、按摘要查询、清理）
│   ├── tokens.py                         # 令牌生成、格式校验、摘要
│   ├── application.py                    # PlayerWebApplication：issue_view_ticket / resolve_view_ticket
│   ├── read_models.py                    # 总览（7 个分区）、日常、排行榜、修炼状态、修为与突破、背包、物品详情
│   ├── guide_commands.py                 # “操作 → 指令”对照表与参数校验
│   ├── reasons.py                        # player_web_* 原因码（并入 core/player_reasons.REASONS）
│   ├── jobs.py                           # 过期票据清理（每日）
│   ├── commands.py                       # 指令 / 按钮文案与有效期文案（不导入框架）
│   ├── presentation/
│   │   ├── player_web_commands.py        # 指令 `网页`（文件名须为 <key>_commands.py，入口加载规则）
│   │   ├── link_delivery.py              # 私聊判定、链接按钮能力判定与发送（11.2）
│   │   └── help_entry.py                 # 帮助页按钮“修仙状态查看”：build_help_web_row（11.3）
│   ├── deploy_config.py                  # 部署配置应用（读取 / 保存 .env、待重启、重启、审计；不导入框架）
│   └── web.py                            # 管理端部署配置接口清单 LEGACY_ROUTES（路由在 adapters/web/player_web_deploy_routes.py，挂到现有管理面板）
├── adapters/player_web/                  # 新增：玩家端 HTTP 适配层
│   ├── app.py                            # create_player_app()：只读守卫、安全头、错误处理、日志脱敏
│   ├── server.py                         # 独立 Werkzeug server 启停
│   ├── runtime.py                        # 启动配置快照（公网地址：环境变量 > env 文件）与 server 状态（供管理端显示）
│   ├── access.py                         # 查阅 Cookie 解析、环境识别、按 IP 限频
│   ├── envelope.py                       # {ok,data,error,request_id} 与原因码映射
│   ├── routes.py                         # /v/<token>、/app（/api/p1/* 在 M0-3 接入；/healthz、/static 在 app.py）
│   ├── pages.py                          # 失效页 / 引导页渲染；页面路径出错返回 HTML，接口返回 JSON
│   ├── templates/                        # _layout.html、app.html（H5 外壳）、notice.html（失效页与“请在手机 QQ 中打开”共用）
│   └── static/                           # player.css、entry.js（复制指令 / 回到 QQ）；M0-3 加 player.js 与图标
└── infrastructure/config/env_file.py     # 新增：通用 .env 定位、按键替换、校验后原子写入
```

改动现有文件（只做接入，不改规则）：

| 文件 | 改动 |
|---|---|
| `plugin.py` | `build_migrations()` 加入 `player_web.001`；注册 feature manifest |
| `core/player_reasons.py` | 合入 `player_web_*` 原因码 |
| `infrastructure/config/main.py`、`features/plugin_config/schema.py` | 新增 `player_web_*` 运行配置（13.3） |
| `infrastructure/database/schema/10-game_data.sql` | 补充 `player_web_tickets` 定义与中文注释 |
| `features/buff/presentation/buff_commands.py` + 新增 `features/buff/exp_summary.py` | `我的修为` 的计算段原样移到纯函数 `build_exp_summary(user_info, ...)`，handler 改为调用它，回复文本不变 |
| `features/info/presentation/user_info.py` + 新增 `features/info/profile_detail.py` | `get_user_xiuxian_info` 的计算移到 `build_profile_detail`（去掉写入），原函数保留签名并先写 `last_check_info_time`（7.3） |
| `features/buff/presentation/buff_commands.py` + 新增 `features/buff/combat_status.py`、`features/buff/daily_status.py` | `我的状态`、`日常` 的计算移到纯函数，handler 用返回值拼原文本（7.3） |
| `features/illusion/presentation/IllusionData.py`、`features/dungeon/application.py`（及仓储） | 各新增一个只读查询 `peek_user_illusion_info`、`peek_player_status`，现有方法不改（7.3） |
| `adapters/nonebot/message_helpers.py` | `send_help_message` 增加可选参数 `extra_rows=None`，追加在缓存按钮行之后；缓存函数不变，不传时输出逐字不变（11.3） |
| `features/base/presentation/base_commands.py` | `help_in_` 无关键词分支调用 `build_help_web_row` 并传 `extra_rows`；失败只记日志不出按钮（11.3） |
| `adapters/web/*` | 不改管理面板现有路由；新增 `player_web_deploy_routes.py`（4 个接口，挂在管理面板 `core.app`，与扫码绑定同一方式）、`access.py` 登记权限、`server.py` 导入路由模块、`panel_templates/config.html` 在扫码绑定下方加“玩家网页端部署配置”面板 |

## 5. 数据模型

### 5.1 `player_web_tickets`（`game_db`，迁移 `player_web.001`）

| 字段 | 类型 | 说明 |
|---|---|---|
| `token_hash` | CHAR(64) PK | `sha256(token)` 十六进制；明文只出现在发给玩家的链接里 |
| `kind` | VARCHAR(16) | 一期固定 `view`；预留给二期的一次性登录票据，避免二期改表 |
| `user_id` | VARCHAR(191) | 角色主键（签发时事件里的场景 openid，即 `user_xiuxian.user_id`） |
| `landing` | VARCHAR(32) | 落地页键，白名单：`home` / `daily` / `rank` / `backpack` / `train` / `breakthrough` |
| `expires_at` | BIGINT | 过期时间，Unix 秒（实现时由 DATETIME(6) 改为整数秒：比较与清理只做整数运算，不受连接时区影响） |
| `created_at` | BIGINT | 签发时间，Unix 秒 |

索引 `idx_player_web_tickets_user (user_id, created_at)`、`idx_player_web_tickets_expires (expires_at)`；隐式 `rowid` + `uk_rowid` 与其他表一致，排序规则 `utf8mb4_bin`。

建表路径（实现时核实）：MySQL 工作单元禁止 DDL，`CREATE TABLE/INDEX IF NOT EXISTS` 在工作单元内只核对对象存在、不存在则抛 `DDLNotAllowedError`，所以迁移 `player_web.001` 只做存在性核对，真正建表靠 SQL 脚本：

- 新装：`10-game_data.sql`（建表）+ `90-indexes.sql`（2 个索引）；
- 已有部署升级：`91-core-runtime.sql` 末尾的“玩家网页端票据表”段（`CREATE TABLE IF NOT EXISTS` + 按 `information_schema` 守卫的 `CREATE INDEX`，只做加法、可重复执行），由 `install_common.sh` update 步骤 4b 执行；
- 上述脚本在 `docs-bk/database-info/mysql-db/` 与 `infrastructure/database/schema/` 各一份，字节一致；
- 测试库 `test_fix_game_data` 由 `scripts/create_test_database.py` 从真实库复制，不会自动出现新表；本机已只对 `test_fix_game_data` 执行 91 号新段补表（真实 `game_data` 未建，部署时随 update 建）。

迁移只在 `XIUXIAN_MYSQL_SCHEMA_PREFIX=test_fix_` 的隔离库验证。

不建会话、身份、名片、消息、审计表（二期）。访问审计一期写日志（第 16 节）。

### 5.2 清理

`jobs.py` 注册每日任务 `player_web.ticket_cleanup`：`DELETE FROM player_web_tickets WHERE expires_at < now - 1 天`（分批 `LIMIT 1000`，每批一个独立的 `DatabaseUnitOfWork` 事务），`concurrency_policy=skip`。

实现口径（实测后）：manifest 的 `JobSpec.schedule` 只登记、不会被调度器自动执行（现有 manifest 任务都靠各自的执行方触发），新增 APScheduler `scheduled_job` 又会被“旧调度任务兼容层”清单门禁要求登记为 legacy 任务。所以：

- `plugin.ensure_jobs` 为 `player_web.ticket_cleanup` 绑定 `cleanup_job_handler`，管理员可经 `POST /api/v1/scheduler/player_web.ticket_cleanup/run` 手动执行；
- 每日自动执行由 `jobs.daily_cleanup_loop` 负责（与 `void_realm` 自有 worker 相同做法），每天本地时间 04:30 在线程中执行一次，失败只记日志、次日照常；由玩家端启动钩子创建、停止钩子取消，玩家端关闭时也运行（关闭后旧票据同样需要回收）；
- 进程内用非阻塞锁互斥，手动执行与每日执行重叠时后者直接跳过；单次最多 1000 批。

### 5.3 数据库访问汇总

**写入**（一期新增的全部写入；玩家端网页线程不写任何表）：

| # | 操作 | 表 | 触发方 | 实现与约束 | 频率 |
|---|---|---|---|---|---|
| W1 | 建表 + 2 个索引 | `player_web_tickets` | 新装 `10`/`90` 号脚本、升级 `91` 号脚本（迁移 `player_web.001` 只核对存在） | 部署脚本执行，运行期不做 DDL；只在隔离库验证 | 一次，幂等 |
| W2 | `INSERT` 一行票据 | `player_web_tickets` | 私聊 `网页`、私聊帮助按钮（事件循环侧） | `repository.py` 用 `DatabaseUnitOfWork(game_db)` 单语句插入并提交；**不用** `game_storage` 主连接、不调 `_commit_write`，因此不等 `_conn_lock`、不清游戏读缓存与进程级缓存（票据表不参与任何游戏缓存，不会读到旧数据） | `网页` 每次一行（10 秒冷却）；帮助经复用缓存，默认约每 23 小时每人最多一行 |
| W3 | 分批 `DELETE` 过期票据 | `player_web_tickets` | 每日任务 | 同 W2 的工作单元，每批独立事务 | 每天一次 |
| W4 | `INSERT` 审计 | `web_audit`（现有） | 管理端保存部署配置 | 现有 `infrastructure/observability/audit.py`，只记键名与操作者 | 管理员手动，极少 |

QQ 侧原有写入不变：`我的修仙信息` / `我的状态` 写 `last_check_info_time`，`我的状态` 补建 buff 行，`日常` 初始化幻境 JSON 与副本状态。

**读取**：

| 入口 | 读取 | 量级 |
|---|---|---|
| 签发前（私聊 `网页`、私聊帮助） | 角色主键查询 | 1 次；群聊不查 |
| 票据解析（`/v/`、`/app`、每个 `/api/p1/*`） | `DatabaseUnitOfWork(read_only=True)` 按 `token_hash` 主键查票据 + 角色存在 | 1–2 次 / 请求 |
| `/me` | 票据、档案 + `build_daily_status` | 约 15 次，切标签即触发 |
| `/overview` | 档案、buff、属性、功法装备、关系、体力、当前状态 + 我的名次 | 约 20–25 次 |
| `/daily` | 签到、双修、灵田、宗门、悬赏、讨伐、虚神界、副本只读查询、历练等（幻境读文件、秘境读进程内字典） | 约 15 次 |
| `/rank` | 5 个榜单走共享快照；我的名次见 7.4 | 命中快照 0 次；未命中 1 次排序查询 |
| 我的名次 | `get_exp_and_stone_ranks` 全表扫描 | 玩家端最多 1 个并发，每人 60 秒缓存 |
| `/training`、`/breakthrough`、`/backpack`、`/items/<id>` | 修炼记录、`user_cd`、buff、背包 | 各 1–3 次 |

所有读取都受 7.2 的玩家端读并发上限约束。

## 6. 票据与访问

### 6.1 令牌

| 令牌 | 出现位置 | 生成 | 存储 | 有效期 |
|---|---|---|---|---|
| 查阅票据 | `https://<公网访问地址>/v/<token>` | `token_urlsafe(32)`（43 字符） | `player_web_tickets.token_hash` | 默认 86400 秒（24 小时），可配 300–86400，有效期内可重复打开 |
| 查阅 Cookie `pw_view` | 浏览器 | 值为查阅票据本身 | 不另存 | `Max-Age` = 票据剩余秒数；`HttpOnly; Secure; SameSite=Lax; Path=/` |

`tokens.py`：先校验长度与字符集（`^[A-Za-z0-9_-]{43}$`），不合格直接判无效、不查库；再按摘要主键查询；比较用 `hmac.compare_digest`。不使用 Flask session，所以不需要签名 secret（`app.secret_key` 用进程内随机值，仅为满足 Flask 要求）。

### 6.2 签发（QQ 指令 `网页`、帮助页按钮）

`PlayerWebApplication.issue_view_ticket(user_id, landing="home", reuse=False)`：

1. 检查：调用方已确认是私聊（群聊不调用，11.1 / 11.3）；玩家端开启、公网访问地址**已生效**且合法、不在管理员伪装中、角色存在（`user_id` 为 `effective_user_id` 得到的化身当前 ID）；任一不满足返回具体原因（11.1）。
2. `reuse=True` 时先查进程内复用缓存（见下），命中直接返回，不写库。
3. 生成令牌，经 `DatabaseUnitOfWork` 插入一行（`expires_at = now + player_web_view_ticket_ttl`；5.3 W2，不走游戏主连接）。
4. 返回 `(url, expires_in)`；明文令牌只在返回值与进程内复用缓存里出现，不写日志、不落盘。

防刷：

- 指令 `网页`：挂 `Cooldown(cd_time=10)`，`reuse=False`，每次签发新票据；**不作废该玩家已有的票据**（需求 Q32），不做按用户删除或更新，旧票据有效到 `expires_at`，过期一天后由 5.2 清理任务删除；回复中的“24 小时内有效”准确（按实际配置的 TTL 生成文案）。
- 帮助页按钮：帮助无冷却且高频，`reuse=True`。复用缓存键为 `(user_id, landing)`，值为 `(token, expires_at)`，上限 4096 条、LRU 淘汰、加锁访问；剩余有效期 ≥ `min(3600, TTL/2)` 秒（默认即 1 小时）时返回同一链接，否则新签发并替换。库里只存摘要，所以复用只能靠这份进程内缓存；进程重启后缓存清空，旧票据照常有效到过期。效果：默认配置下同一玩家约每 23 小时帮助最多写一行票据。
- 清理任务回收过期行（5.2）。

### 6.3 打开与页面访问

```mermaid
sequenceDiagram
    participant U as 玩家（手机 QQ 内置浏览器）
    participant H as 玩家端
    participant A as PlayerWebApplication
    U->>H: GET /v/<token>
    H->>H: 玩家端关闭 → 404 失效页（player_web_disabled）
    H->>H: UA 不是手机 QQ → “请在手机 QQ 中打开”页（不查票据）
    H->>A: resolve_view_ticket(token)
    alt 有效（格式正确、存在、未过期、角色仍存在）
        H-->>U: Set-Cookie pw_view；302 /app#/<landing>（URL 中不再有票据）
        U->>H: GET /api/p1/overview（带 pw_view）
        H->>A: resolve_view_ticket(cookie)
        H-->>U: 只读数据 + expires_in
    else 无效 / 过期 / 角色不存在
        H-->>U: 失效页（具体原因 + “复制指令「网页」”）
    end
```

- 每个 `/api/p1/*` 请求都重新解析 Cookie（一次主键查询），过期即返回 401 + `player_web_ticket_expired`，前端切换到失效页；不做滑动续期。
- 同一浏览器打开另一个玩家的链接时，新 Cookie 覆盖旧 Cookie，页面按新票据显示。
- 环境识别：UA 同时满足“含 `QQ/`”“含 `Mobile` 或 `Android`/`iPhone`”“不含 `MicroMessenger`”视为手机 QQ。**只用于展示引导页，不是安全依据**（安全依据是票据）。UA 特征以真机实测为准（V3）。
- 落地页键只接受白名单值，非法值按 `home`。
- 实现口径：页面路径（除 `/api/`、`/static/`、`/healthz` 外的 GET / HEAD）出错时返回 HTML 失效页（`templates/notice.html`：标题、原因文案、“复制指令「网页」”、“回到 QQ”），`/api/` 等返回 JSON 信封；只读拒绝 405 始终是 JSON。票据无效 / 过期 / 角色不存在 401，玩家端关闭 404，非手机 QQ 引导页 200。角色不存在时复制的指令为 `我要修仙`。页面不含内联脚本（CSP `default-src 'self'`），复制与“回到 QQ”（`window.close()`，失败时显示手动返回提示）在 `static/entry.js`。
- QQ 指令、帮助按钮与玩家端共用 `adapters/player_web/runtime.application()` 单例（同一份启动快照与复用缓存）。

### 6.4 只读守卫

- 路由层：玩家端 app 只注册 `methods=["GET"]` 的路由（Flask 自动附带 HEAD）。
- 守卫层：`before_request` 中，凡是 `request.method not in {"GET", "HEAD"}` 一律返回 405 + `player_web_read_only`（含 OPTIONS；不开启 CORS），在路由匹配之前执行，不论路径是否存在。
- 数据层：玩家端代码只依赖 repository 的读方法和票据查询；`read_models.py` 中不引入任何 application 的写入口（架构测试按导入名检查，见 18 节）。
- 结果：伪造任何写请求都不会触达业务代码；测试对每个路径、每种写方法断言 405，并断言请求前后游戏库快照不变。

## 7. 读模型与接口

### 7.1 接口

| 接口 | 数据来源 | 返回 |
|---|---|---|
| `GET /api/p1/me` | 票据 | `expires_in`、道号、境界（顶部提示条用） |
| `GET /api/p1/me` 补充 | `build_daily_status`（7.3） | 加 `daily_todo`（待办数），供底部“日常”角标；每次切页刷新 |
| `GET /api/p1/overview` | `build_profile_detail`、`build_combat_status`（7.3）+ 体力 + 当前状态 + 排名（7.4） | 角色档案“一屏全状态”，一次取齐 7 个分区：`identity`、`cultivation`、`resources`、`current`、`combat`、`gear`、`relations`；每个分区独立带 `ok` 或 `error{code,error_id}`（7.2） |
| `GET /api/p1/daily` | `build_daily_status`（只读读法，7.3） | 13 项 `{key,label,kind,text,guide_key?}`，按“待办 → 进行中 → 冷却 → 已完成 / 不足 → 未开启”排序；`todo_count`；单项读取失败只影响该项 |
| `GET /api/p1/rank?board=realm\|stone\|power\|sect\|root` | `realm_top` / `stone_top` / `power_top` / `scale_top` / `root_top`（共享快照）+ 7.4 我的名次 | 前 50：`{no, name, level?, value}`（数值为字符串）；`me`：修为 / 灵石名次与“本人是否在榜”；不下发任何玩家 ID，本人高亮按服务端比对后给出的 `is_me` |
| `GET /api/p1/training` | `buff_application.training_status` + `user_cd` | 状态、开始时间、预计结算时间（修炼）、已闭关时长（闭关）、`server_now` |
| `GET /api/p1/breakthrough` | `build_exp_summary`（8.3）+ 突破所用的同一计算 | 下一境界、所需修为、当前突破概率、渡厄丹持有数、突破冷却剩余；各突破方式的指令键 |
| `GET /api/p1/backpack?cat=&q=&page=` | 背包仓储 | 分类、搜索、分页；每项含名称、数量、类型、是否可用 `使用` |
| `GET /api/p1/items/<goods_id>` | 背包仓储 + 物品配置 | 物品说明、持有数、可用数量上限、指令键（`use_item`）与模板 |
| `GET /api/p1/guides` | `guide_commands.py` | 指令对照表（键、操作名、模板、提示），前端引导层用 |

不做：其他排行榜（竞技场、通天塔、历练、虚神界、世界 BOSS、道侣、师徒、赛季榜等）、消息、玩法指引、名片（二期）。`/training`、`/breakthrough` 供二级页使用。原 `/api/p1/profile` 合并进 `/overview`，不再单列。

`/daily` 的 `kind` ∈ `done` / `todo` / `cd` / `running` / `fail` / `off`，与 QQ `日常` 的 ✅ / ❗🌱 / ⏳ / 🔄 / ❌ / ⬜ 一一对应；`todo` 的判定复用 `is_can_do_line`（与 QQ 日常按钮同一规则）。

`/overview` 各分区字段（与需求 7.2“角色档案字段”一一对应；文本类字段直接沿用 QQ 端的取值与文字，如 `"还需750修为可突破！"`、`"✅ 今日已签到"`；数值字段另给 `str(int)` 原值供进度条 / 百分比使用）：

| 分区 | 字段 |
|---|---|
| `identity` | `name`、`title`、`level`、`root`（名称、类型、加成 %）、`sect`、`sect_position`、`register_no` |
| `cultivation` | `exp`、`next_level`、`next_need`、`breakthrough_text`、`breakthrough_rate` |
| `resources` | `stone`、`power`、`stamina`、`stamina_recovery_per_min`、`exp_rank`、`stone_rank`、`rank_as_of` |
| `current` | `state`（`idle` / `training` / `closing` / `rift`）、`started_at`、`settle_at`、`server_now`、`awaiting_settlement` |
| `combat` | `hp` / `hp_max`、`mp` / `mp_max`、`atk`、`crit_rate`、`crit_damage`、`damage_reduction`、`crit_resist`、`crit_damage_reduction`、`armor_penetration`、`speed`、`boss_damage_bonus`、`cultivation_efficiency`、`practice`（攻修 / 元血 / 灵海 等级与加成 %） |
| `gear` | `main_buff`、`sub_buff`、`sec_buff`、`effect1`、`effect2`、`weapon`、`armor`（名称、品阶）、`natal_treasure`（名称、等级）、`accessory_bonus[]`、`set_bonus[]` |
| `relations` | `partner`（道号、亲密度档位）、`mentor`、`apprentices`（最多 3 个道号 + `total`）、`dual_protection` |

不下发玩家 ID / openid（`DETAIL_MAP["ID"]` 丢弃）。

### 7.2 约定

- 只读：只调用读方法，不加锁、不写库，不触发任何结算（修炼到期也只显示“等待机器人结算”）。
- 大数：数值一律 `str(int)` 下发，前端不做浮点运算，千分位只在展示层插入；大数读取沿用 `as_int_like`。
- 不调用拼接 QQ 文本 / 图片的 presentation 函数；数据只能在 presentation 中算出时，先把计算原样抽成纯函数（8.3）。
- 读取失败：单个接口失败返回 500 + 定位号 + `player_web_data_unavailable`，页面显示“暂时无法加载（定位号 xxxx）”，不显示旧数据冒充实时。
- `/overview` 分区隔离：先读一次角色档案（失败或角色不存在则整体失败，401 / 500）；7 个分区各自 `try`，未知异常 `logger.exception` + 定位号，该分区返回 `{ok:false, error:{code:"player_web_data_unavailable", error_id}}`，其他分区照常返回，HTTP 仍为 200。`/daily` 细到单项：某一项读不到时该项 `kind="off"`、`text="暂时无法读取"`，不拖垮其余 12 项。
- 零写入：总览、日常、排行榜涉及的读取全部走无副作用路径（7.3），不调用 `update_last_check_info_time`、不用 `initialize_missing=True`、不建 / 不重置幻境 JSON、不初始化副本状态。
- 读并发上限：玩家端与机器人共用 MySQL 连接池（默认 8）。所有 `/api/p1/*` 数据接口与 `/v/`、`/app` 的票据解析进入同一个进程内 `threading.BoundedSemaphore(player_web_max_concurrent_reads)`（默认 2，校验 1–4，且不超过连接池大小的一半）；等待 2 秒仍拿不到时返回 503 + `player_web_busy`，页面提示“访问的人有点多，请稍后刷新”，不排长队、不占满连接池。`/healthz` 与静态资源不受限。
- 缓存：除排名（7.4）外首版不加读缓存；`/overview` 约 20–25 次、`/daily` 约 15 次主键 / 小范围查询（`/me` 带待办数，同样计入），榜单走共享快照，M0-3 用同一 fixture 实测耗时并记录，超过本地 p95 300 ms 时再评估合并查询或短缓存。

### 7.3 计算抽取（只移动代码，不改结果）

| 数据 | 现位置 | 抽取为 | 回归 |
|---|---|---|---|
| 修为、上限、下一境界、突破加成、修炼效率 | `buff_commands.py:1261` `my_exp_` | `features/buff/exp_summary.py: build_exp_summary(user_info, buff_data, ...)` | 同一 fixture 下，`command_probe` 驱动 `我的修为`，抽取前后回复逐字一致 |
| 背包分区与分类 | `back_commands.py:2321` 一带的 `_build_main_backpack_sections_for_md` 等 | 若已是纯函数则直接复用；否则同样抽出 | `我的背包` 回复前后一致 |
| 突破概率 / 所需修为 / 冷却 | `突破`、`我的修为` 使用的计算 | 编码第一步定位；能直接调用就不抽 | 与 `我的修为` / `突破` 指令同一时刻数值一致 |
| 档案全字段（`DETAIL_MAP`） | `user_info.py:95` `get_user_xiuxian_info` | `features/info/profile_detail.py: build_profile_detail(user_info, *, buff_data, rank, title_name, impart_provider)`：原函数体去掉 `update_last_check_info_time` 后原样移入，排名作为参数传入。`get_user_xiuxian_info` 保留原签名，改为“`update_last_check_info_time` → 读排名 → `build_profile_detail`”，所有现有调用方（文本版、图片版）不改 | `我的修仙信息`、`我的修仙信息图片版` 抽取前后回复逐字一致；`last_check_info_time` 照旧更新 |
| 战斗属性（`我的状态`） | `buff_commands.py:1062` `mind_state_` | `features/buff/combat_status.py: build_combat_status(user_info, *, buff_data, base_attr, final_attr, dual_status)` 返回结构化字段；handler 照旧 `update_last_check_info_time` + `UserBuffDate(user_id)`，再用返回值拼原文本 | `我的状态` 前后逐字一致；缺 buff 行时网页（`initialize_missing=False`）与 QQ 建默认行后的显示一致 |
| 今日日常 13 项 | `buff_commands.py:1443` `daily_info_` | `features/buff/daily_status.py: build_daily_status(user_info, readers)`，`readers` 注入各项数据来源；返回 13 项 `{key,label,kind,text}`，handler 用返回值拼原文本与按钮（`daily_action_buttons` 不变）。QQ 传现有读法（含 `get_or_create`、`ensure_player_status`）；网页传只读读法：幻境用新增 `IllusionData.peek_user_illusion_info`（文件不存在或已过重置点时按默认数据判定，不写文件），副本用新增 `DungeonApplication.peek_player_status`（无当日记录按“未开始”判定，不初始化），秘境只读进程内 `group_rift`（同进程，仅读字典） | `日常` 前后逐字一致；只读读法与写入读法在“已有记录 / 无记录 / 跨天”三种夹具下给出相同 `text` |

### 7.4 排名读取

修为排行 / 灵石排行来自 `get_exp_and_stone_ranks` 全表扫描。玩家端线程不能用绑定事件循环的 `run_exact_rank_read`，也不应占用 QQ 侧仅有的 2 个扫描名额，因此：

- 玩家端单独一个 `threading.BoundedSemaphore(1)` 串行调用同一个 `manager.get_exp_and_stone_ranks(user_id)`（同一 SQL，口径一致）；
- 进程内按 `user_id` 缓存 60 秒（上限 4096 条、LRU），接口返回 `rank_as_of`，页面在排名旁注明“1 分钟内更新”；
- 拿不到信号量（2 秒超时）或扫描失败时，只有 `resources` 里的两个排名字段为 `null` 并显示“排名稍后可见”，分区其余字段照常。

这是唯一允许与 QQ 同一时刻结果不一致的字段（最多 60 秒），需求 7.2 已注明；一致性测试在冷缓存下比较。

## 8. “去 QQ”指令对照表

### 8.1 对照表（`guide_commands.py`）

| 键 | 操作名 | 模板 | 出现位置 |
|---|---|---|---|
| `training` | 修炼 | `修炼` | 总览、修炼状态（空闲时） |
| `closing` | 闭关 | `闭关` | 修炼状态（空闲时） |
| `closing_out` | 出关 | `出关` | 修炼状态（闭关中） |
| `breakthrough_direct` | 直接突破 | `直接突破` | 修为与突破 |
| `breakthrough_dr` | 渡厄突破 | `渡厄突破` | 修为与突破 |
| `breakthrough_drjd` | 渡厄金丹突破 | `渡厄金丹突破` | 修为与突破 |
| `use_item` | 使用物品 | `使用 {item_name} {quantity}` | 物品详情 |
| `web_entry` | 重新获取链接 | `网页` | 失效页 |
| `daily_sign` / `daily_field` / `daily_sect_task` / `daily_sect_elixir` / `daily_work` / `daily_rift` / `daily_training` / `daily_dual` | 日常待办 | 默认与 QQ `日常` 按钮一致：`修仙签到`、`灵田收取`、`宗门任务接取`、`宗门丹药领取`、`悬赏令查看`、`秘境查看`、`历练`、`双修` | 日常（仅待办项） |

- 指令全部来自已注册指令（2 节已逐一核对：`修炼`、`闭关`、`出关`、`直接突破`、`渡厄突破`、`渡厄金丹突破`、`使用`；`网页` 为本方案新增）。
- `use_item` 参数规则：`item_name` 由服务端从该玩家背包中取（前端不能自填）；`quantity` 为 1 至“可用数量上限”的整数，前端用步进器选择；物品名含空白字符时不生成指令，提示“请在 QQ 发送「我的背包」查看用法”（`使用` 按空白切分参数）。
- 哪些物品类型可以用 `使用`（丹药、消耗品、装备、功法等）在编码第一步用 `command_probe` 逐类确认；不能用 `使用` 的类型在详情中只显示说明，不给指令。需要二次确认的（如学习功法）引导层提示“按 QQ 提示再发送「确认使用」”。
- 日常指令同样必须通过注册表校验：`修仙签到`、`灵田收取`、`宗门任务接取`、`宗门丹药领取`、`双修` 已确认注册；`悬赏令查看`、`秘境查看`、`历练` 在源码中未找到同名注册，编码第一步用 `command_probe` 实测，不通过时改用已注册入口（如 `探索秘境`、`开始历练`），仍不确定的项只显示状态、不给指令。QQ `日常` 按钮本身是否失效另行记录，不在本方案中修改。
- 一期不做：`灵石修炼 <数量>`、礼包 / 奇缘等其他指令。

### 8.2 引导层（前端）

1. 标题“在 QQ 中完成「操作名」”，展示参考数值（突破概率、消耗等，注明“以 QQ 中的结算为准”）和完整指令文本。
2. 链接只在私聊签发，回到私聊直接发送指令即可，不区分群聊来源。
3. “复制指令并回到 QQ”：`navigator.clipboard.writeText` → 失败时用隐藏 `textarea` + `document.execCommand('copy')` → 仍失败则选中指令文本，提示长按复制。
4. 复制后调用 `window.close()` 尝试关闭网页回到 QQ 会话；页面仍在时提示“指令已复制，请关闭网页回到机器人对话框粘贴发送”。一期不加载 QQ 的 JS SDK（CSP 只允许同源），`mqqapi://` 等协议链接是否可用待实测（V5），实测可用再加。
5. 页面重新可见（`visibilitychange`）时自动刷新一次数据。

## 9. 前端（H5）

- 结构：`templates/app.html` 外壳 + `static/player.js`（hash 路由：底部标签 `#/home`、`#/daily`、`#/rank`、`#/backpack`，二级页 `#/train`、`#/breakthrough`（顶部“‹ 总览”返回、底部标签仍显示总览为选中）；“日常”标签角标来自 `/api/p1/me.daily_todo`；物品详情为底部弹层）+ `static/player.css`。失效页、“请在手机 QQ 中打开”页由服务端渲染，不依赖 JS。
- 布局：按原型 17（主）、10、12、14 实现手机 QQ 单列布局（12、14 只用作二级页“修为与突破”“修炼状态”的内容参考）；底部标签栏“总览 / 日常 / 排行榜 / 背包”，“日常”带待办角标（0 时不显示）；顶部常驻提示条“只能查看，操作请回 QQ · 剩余 hh:mm”（不足 1 小时显示 mm:ss），到期后切到失效页。
- 倒计时：用服务端返回的 `server_now` 计算偏移，前端本地走秒；修炼到期后显示“等待机器人结算”，不触发结算。
- 视觉：按需求 6.1（浅色 · 云岫青瓷）落实配色、字体、卡片、按钮；**云气 / 光晕等氛围动画列为 P1**，一期静态呈现。最小宽度 360px，可点击区域 ≥ 44px，适配安全区。
- 资源：不引用外部 CDN；静态资源带内容哈希查询参数；数据插入只用 `textContent`。

## 10. HTTP 接口清单

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/healthz` | 存活检查（不暴露版本） |
| GET | `/v/<token>` | 票据进入：设置 Cookie 后 302 到 `/app` |
| GET | `/app` | H5 外壳（需有效 Cookie，否则显示失效页） |
| GET | `/static/*` | 静态资源 |
| GET | `/api/p1/me`、`/overview`、`/daily`、`/rank`、`/training`、`/breakthrough`、`/backpack`、`/items/<goods_id>`、`/guides` | 只读接口 |
| 其他任何方法 | 任何路径 | 405 + `player_web_read_only` |

错误信封：`{ ok:false, error:{ code, message, error_id? }, request_id }`；`message` 只来自原因码白名单。HTTP 状态：票据无效 / 过期 401，玩家端关闭 404，只读拒绝 405，限频 429，未知 500（带定位号）。

## 11. QQ 侧改动

### 11.1 指令 `网页`

| 情况 | 回复 |
|---|---|
| 群聊 | “网页版请私聊机器人发送「网页」获取”（`player_web_private_only`）；不签发票据，消息中没有任何链接或按钮 |
| 管理员伪装中 | “伪装中不能获取网页链接”（`player_web_impersonating`） |
| 玩家端关闭 | “网页版暂未开放”（`player_web_disabled`） |
| 公网访问地址未配置或不合法 | “网页版尚未配置访问地址，请联系服主”（`player_web_not_configured`） |
| 未建角色 | 沿用现有 `check_user` 的建档提示（`我要修仙`） |
| 正常 | 文本“修仙网页版 · 24 小时内有效（有效期内可重复打开），仅供本人查看，请勿转发”+ 链接按钮“打开修仙网页版” |

- 只在私聊签发；群聊判定用 `is_group_event(event)`，命中即回复上表“群聊”一行并结束，不读角色、不写库。实现时收紧为“`get_chat_scene(event) == "private"` 才算私聊”：频道私信（`channel_private`）也按“群聊”一行回复，不签发。
- 判定顺序（实现）：私聊 → 伪装（`get_impersonating_target`）→ 配置（关闭 / 配置不合法 / 未配置公网地址）→ `check_user`（未建角色沿用其提示）→ 签发（线程中执行，失败回复 `player_web_data_unavailable` + 定位号）。前三步不读角色、不写库。
- 私聊中不支持 Markdown / 键盘时退回纯文本链接（私聊只有本人可见）。
- 指令名冲突：编码时用 `command_probe` 确认 `网页` 不与已注册指令或前缀匹配冲突。
- 除新增 `网页` 和帮助页按钮（11.3）外，现有指令的回复一期不改（“在网页查看”按钮附加在二期）。

### 11.2 链接按钮（`网页` 与帮助页共用，仅私聊）

链接只发在私聊，私聊里只有本人能看到和点击，不需要限定点击者，直接用现有二元组：

1. 键盘行写 `[("打开修仙网页版", url)]`（帮助页为 `[("修仙状态查看", url)]`），经 `reply_enhanced` / `send_help_message` 发出；`qq_inline_command_button` 遇到 `http(s)` 自动设为链接按钮（`action_type=0`，`permission_type=2`）。
2. 正文不含该链接，`_deduplicate_message_actions` 不会去掉它；`delivery.py`、`event_bridge.py` 都不改（v2.1 的“预制按钮 + 改去重函数”方案取消）。
3. 群聊路径不调用签发和按钮构造；测试断言群聊回复中不含任何网页链接（16 节）。

链接域名是否需要在 QQ 机器人管理端登记、私聊链接按钮能否正常显示与打开，待验证（V1）。`网页` 不能显示按钮时退回纯文本链接；帮助页按钮不退回纯文本（11.3）。

### 11.3 帮助页按钮“修仙状态查看”

**位置**：**仅私聊**，`帮助` / `修仙帮助` / `菜单` / `修仙菜单` 无关键词时的整页菜单，键盘**最末尾单独一行**，只有一个按钮“修仙状态查看”，落地页 `home`。`帮助 <关键词>` 的检索结果不加。

**实现**：

1. `features/player_web/presentation/help_entry.py`（新增）`async def build_help_web_row(bot, event) -> list[tuple[str, str]] | None`，按开销从小到大判断，任一不满足返回 `None`（不签发、不写库）：
   1. 是私聊（`not is_group_event(event)`），且是 QQ 官方机器人（`is_qq_bot(bot)`）、能发键盘；
   2. `markdown_status`、`markdown_button_status` 开启，`button_id2` 为空（与 `send_help_message` 带按钮行的条件一致，避免签发了却不显示）；
   3. `player_web_enabled` 为真，公网访问地址已生效且合法；
   4. 不在管理员伪装中（`get_impersonating_target` 为空）；
   5. 角色存在。

   全部满足后调用 `issue_view_ticket(user_id, landing="home", reuse=True)`（6.2 复用缓存），返回 `[("修仙状态查看", url)]`（11.2）。
2. `send_help_message(..., extra_rows=None)`：仅当现有按钮行生效（`rows is not None`）时把 `extra_rows` 追加到 `rows` 末尾。`rows` 本来就是从缓存复制出的新列表（`message_helpers.py:1037`），追加不会污染 `lru_cache`；Markdown 正文不加链接，所以纯文本退化（`fallback_msg`）中也不会出现链接；`extra_rows=None` 时输出逐字不变，其他调用方不受影响。
3. `help_in_` 无关键词分支：在 `send_help_message` 之前调用 `build_help_web_row`（函数内延迟导入，避免 base → player_web 的导入环），结果作为 `extra_rows=[row]` 传入。调用包在 `try` 中：未知异常 `logger.exception` + 定位号，按钮不显示，帮助照常发出（帮助是兜底入口，不能因玩家端故障失去回复）；`asyncio.CancelledError` 与 NoneBot 的流程异常（`FinishedException` 等）透传。

**不显示按钮的情况**（帮助回复与改动前逐字一致，不另发原因）：

| 情况 | 原因 |
|---|---|
| 群聊消息 | 1（网页链接只在私聊出现） |
| 玩家端关闭 / 公网访问地址未生效 | 3 |
| 未建角色 | 5；玩家发 `网页` 可得到具体原因 |
| 本群修仙功能关闭、私聊未启用 | `Cooldown` 先行拦截，帮助处理函数不执行（2 节） |
| 非 QQ 官方机器人、未开启 Markdown / 按钮、配置了 `button_id2` 模板按钮 | 1、2 |
| 管理员伪装中 | 4 |
| `build_help_web_row` 异常 | 记日志与定位号 |
| Markdown 发送失败退回纯文本 | 现有降级路径；正文不含链接 |

**写库量**：帮助每次最多一次角色主键查询；票据插入受 6.2 复用缓存约束，每个玩家每个有效期内最多一行。若上线后观测到帮助热路径的查询压力，再把“角色存在”结果并入复用缓存（命中即跳过查询），一期不做。

**展示**：帮助现有的 4 个快捷按钮（存档 / 关系 / 背包 / 地图）按每行 3 个分组，可能被去重函数并入正文链接；无论现有行剩几行，新按钮都在最后一行。链接按钮在 QQ 客户端的样式与点击行为以真机为准（V1）。

## 12. 管理端（挂在现有管理面板，内网）

### 12.1 部署配置页（写 `.env`，重启生效）

| `.env` 键 | 管理端名称 | 校验 |
|---|---|---|
| `XIUXIAN_PLAYER_WEB_PUBLIC_BASE_URL` | 公网访问地址（反向代理域名） | 必须是 `https://域名[:端口]`，不带路径、查询串和 `#`，去掉末尾 `/`；不接受 `localhost` 和内网 IP |

- 页面同时显示“已保存（`.env`）”和“当前生效（运行中）”，不一致时标“待重启”；该键被系统环境变量覆盖时提示“修改 `.env` 不会生效”；显示实际写入的文件路径。
- “重启生效”按钮复用 `adapters/web/qq_restart.py` 的 `detect_restart` / `schedule_restart`，二次确认；不支持自动重启的环境显示现有提示。
- 同页显示玩家端运行状态：未启用 / 运行中 / 启动失败（原因），以及反向代理配置示例（Nginx / Caddy 片段，转发到 `player_web_host:player_web_port`）。
- 接口：`GET/POST /api/player-web/deploy-config`、`GET /api/player-web/restart-capability`、`POST /api/player-web/restart`（`confirm: true`）；沿用管理面板登录与 CSRF；保存写 `web_audit`，只记键名和操作者。
- 实现（实测后的口径）：
  - 路由挂在管理面板 `core.app`（与扫码绑定相同），登录与 CSRF 由面板全局 `before_request` 校验；权限登记在 `adapters/web/access.py`：读 `READ`、保存 `DATABASE_WRITE`、重启 `UPDATE`。
  - “当前生效”取启动快照 `adapters/player_web/runtime.snapshot()`，运行期不重读。实测 NoneBot 会把 env 文件中的自定义键放进 `driver.config`（属性名小写），但不写入 `os.environ`；同名系统环境变量优先于文件。所以取值顺序为 `os.environ` → `driver.config`，来源显示为“系统环境变量 / env 文件 / 未设置”。
  - 审计：`AuditLogger(game_db).record(...)`，`operation_id = player_web.deploy_config:<键名>`，`actor` 为管理员，不含值。审计写入失败只记日志和定位号，保存结果照常返回成功并带 `audit_recorded: false`（文件已写入，不能报成失败）。
  - 失败统一返回具体 `reason`：`invalid_payload`、`unknown_key`、`invalid_value`、`env_read_failed`、`env_decode_failed`、`env_write_failed`、`env_backup_failed`、`deploy_config_unavailable`、`confirm_required`、`restart_unsupported`、`restart_submit_failed`；5xx 带定位号。

### 12.2 `.env` 写入（`infrastructure/config/env_file.py`）

1. 定位：基本沿用 `adapters/web/qq_bind_routes.py:_env_file()` 的规则（优先 NoneBot driver 的 `_env_file`，否则 `.env.dev`、`.env`，都没有时新建 `.env.dev`）；现有 `qq_bind` 代码不改。补充一点：实测 `driver.config._env_file` 是元组（如 `(".env", ".env.dev")`），`qq_bind` 遇到元组会走回退分支，`locate_env_file` 则取元组最后一项，即优先级最高的环境文件。标准部署（`ENVIRONMENT=dev`）下两者都定位到 `.env.dev`。
2. 只改目标键：逐行解析，已存在的键原地替换（重复键替换最后一次并提示），不存在的追加到注释块 `# 修仙玩家网页端（由管理面板写入，重启生效）` 下；其他行、注释、顺序原样保留。
3. 值格式：统一写成 `KEY="value"`；校验阶段拒绝换行、回车、`"`、`\`、`$`、反引号和其他控制字符。
4. 原子写入：先写带时间戳的备份 `<文件名>.bak.<YYYYmmddHHMMSS>`（不覆盖旧备份、权限不高于 600），再写同目录临时文件、`fsync`、`os.replace`；失败时原文件不变，页面显示具体原因和定位号。实现细节：
   - 同一秒内的第二份备份追加 `.1`、`.2` 等后缀；备份按原始字节复制。
   - 按原始字节读写，`\r\n` 换行风格保持不变；多行引号值（如 `QQ_BOTS='...'`）整体识别，值内部的行不会被当成赋值。
   - 目标是符号链接时写入链接指向的文件，链接本身保留；写入后文件权限为 600。
5. 清空：留空表示不修改；勾选“清除此项”写成 `KEY=""`。
6. 允许写入的键用白名单（一期只有 1 个），二期加键只扩白名单和校验器。

### 12.3 运行配置（`XiuConfig`，沿用现有配置页，分类“玩家网页端”）

| 配置 | 默认 | 说明 |
|---|---|---|
| `player_web_enabled` | `false` | 总开关；改动后重启生效（端口监听） |
| `player_web_host` / `player_web_port` | `127.0.0.1` / `5889` | 监听地址；重启生效 |
| `player_web_trusted_proxies` | `127.0.0.1` | 只信任这些来源的 `X-Forwarded-For/Proto`（`ProxyFix` 按跳数） |
| `player_web_view_ticket_ttl` | `86400` | 秒（24 小时）；校验范围 300–86400 |
| `player_web_max_concurrent_reads` | `2` | 玩家端同时进行的读请求上限；校验 1–4，且不超过 `XIUXIAN_MYSQL_POOL_SIZE` 的一半（7.2） |

部署配置在启动时一次性读取为不可变快照，运行期不重读文件；值不合法时玩家端不签发票据，日志与管理端给出具体原因，不影响机器人启动。

## 13. 安全

| 威胁 | 措施 |
|---|---|
| 链接被转发 | 票据有效期有限（默认 24 小时，服主可调短，最短 5 分钟）；链接只发在私聊，群聊消息不含任何网页链接；回复提示“仅供本人查看，请勿转发”；页面只读、不展示完整 QQ 号 / openid；服主可随时关闭玩家端。**票据不能证明打开者是本人**，这是一期已接受的风险（需求 7.1），二期用 QQ 互联解决 |
| 票据枚举 | 256 位随机；格式不合法不查库；按 IP 限频（`/v/` 每分钟 30 次、`/api/p1/*` 每分钟 120 次），超限 429 |
| 伪造写请求 | 6.4 只读守卫；玩家端无写入代码路径 |
| 链接泄露到日志 / Referer | 自定义 Werkzeug 请求日志把 `/v/<token>` 脱敏为 `/v/***`；首跳后 302 去掉 URL 中的票据；`Referrer-Policy: no-referrer` |
| Cookie 窃取 | `HttpOnly; Secure; SameSite=Lax`；寿命不超过票据剩余时间；库里只有摘要 |
| XSS | Jinja 自动转义；前端只用 `textContent`；CSP `default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'` |
| 点击劫持 | `X-Frame-Options: DENY` |
| 缓存泄露 | API 与页面 `Cache-Control: no-store`；`X-Robots-Tag: noindex` |
| 管理面板暴露 | 玩家端 app 不导入管理路由、独立端口；部署文档明确管理端口不转发公网；公网访问地址必须是 https |
| 代理头伪造 | 只信任 `player_web_trusted_proxies` 的 `X-Forwarded-*` |
| `.env` 注入 | 只有管理员能写；键白名单；值白名单校验；原子写入 + 备份；审计不记值 |

## 14. 失败契约与原因码

原因码加到 `core/player_reasons.REASONS`，失效页、接口错误与 QQ 回复使用同一文案。

| 原因码 | 场景 | 玩家看到的下一步 |
|---|---|---|
| `player_web_private_only` | 群聊发 `网页` | 私聊机器人发 `网页` |
| `player_web_impersonating` | 管理员伪装中发 `网页` | 结束伪装后再发 |
| `player_web_disabled` | 玩家端关闭 | — |
| `player_web_not_configured` | 公网访问地址未生效 / 不合法（QQ 指令） | 联系服主 |
| `player_web_config_invalid` | 运行配置项不合法（TTL、端口、读并发、可信代理等越界；实现时新增，与“未配置公网地址”区分），拒绝签发且不启动玩家端 | 联系服主 |
| `player_web_not_in_mobile_qq` | 非手机 QQ 环境（仅引导） | 用手机 QQ 打开 / 回 QQ 发 `网页` |
| `player_web_ticket_invalid` | 格式不对、不存在、被篡改 | 回 QQ 发 `网页` |
| `player_web_ticket_expired` | 已过期 | 回 QQ 发 `网页` |
| `player_web_character_missing` | 票据有效但角色已不存在 | 回 QQ 发 `我要修仙` |
| `player_web_read_only` | 任意写请求 | 复制指令回 QQ |
| `player_web_rate_limited` | 限频 | 稍后再试 |
| `player_web_data_unavailable` | 读取失败（带定位号） | 稍后刷新 |
| `player_web_busy` | 玩家端读并发已满，2 秒内未排到 | 稍后刷新 |
| `player_web_not_found` | 玩家端未知路径（404；实现时新增，保证 404 文案也来自白名单） | 回 QQ 发 `网页` |

未知异常：`logger.exception` + 定位号（`uuid4().hex[:12]`）+ `request_id`，页面显示“暂时无法加载（定位号 xxxx）”，不静默。

## 15. 可观测性

- 日志前缀 `[玩家网页]`：签发（`user_id` 摘要、场景、TTL）、进入（结果与原因码）、只读拒绝（方法、路径）、接口耗时与状态码；令牌一律脱敏。
- 这些日志即一期的访问审计（需求 9 节），保留周期跟随现有日志轮转；二期再落审计表。

## 16. 测试与验证

按 AGENTS 约定：开发中只跑直接相关测试；整批稳定后汇总回归；涉及数据库的测试只在 `XIUXIAN_MYSQL_SCHEMA_PREFIX=test_fix_` 隔离库执行，不对真实库做写入测试；验证加锁串行。

| 层 | 内容 | 文件（新增） |
|---|---|---|
| 令牌与票据 | 生成长度 / 字符集、摘要、格式不合法不查库、TTL 边界（刚好到期）、有效期内可重复解析、过期、角色删除后解析失败、配置 TTL 越界被拒；签发与清理不获取 `game_storage._conn_lock`（另一线程持锁时签发仍立即完成）、不清 `game_storage` 读缓存、`process_read_cache` 的失效计数不变；读并发满时返回 503 + `player_web_busy`，释放后恢复 | `tests/test_player_web_tickets.py` |
| 迁移 | `player_web.001` 在空库与已有库上执行且幂等；`10-game_data.sql` 与迁移一致 | `tests/test_player_web_migrations.py` + 现有 `test_mysql_schema_files_match.py` |
| HTTP | 玩家端关闭时 404；`/v/` 有效 → Cookie 属性正确 + 302 且 Location 不含票据；无效 / 过期 / 篡改 → 失效页且原因正确；非手 Q UA → 引导页；API 无 Cookie / 过期 → 401；安全响应头；访问日志中票据已脱敏；限频 429 | `tests/test_player_web_routes.py` |
| 只读守卫 | 遍历 `url_map`：所有规则的方法 ⊆ {GET, HEAD}；对每个路径（含不存在的路径）发 POST / PUT / PATCH / DELETE / OPTIONS 均为 405 + `player_web_read_only`；请求前后游戏库快照一致；`read_models.py` 与 `adapters/player_web` 不导入任何 application 写入口（架构测试） | `tests/test_player_web_read_only.py` |
| 隔离 | 管理面板 Cookie 访问玩家端无效；玩家端 app 未注册任何管理路由；玩家 Cookie 访问管理面板无效 | `tests/test_player_web_isolation.py` |
| 读模型一致 | 同一 fixture、冷排名缓存下，`/overview` 7 个分区覆盖 `我的修仙信息`（除 ID）、`我的状态`、`我的体力` 的全部字段且取值一致；`/daily` 13 项与 `日常` 一致、`todo_count` 与 `/me.daily_todo` 与 QQ 日常可点项数一致；`/rank` 5 个榜单与 `排行榜` 各子指令一致、本人高亮正确；`/breakthrough`、`/backpack` 与 `我的修为`、`我的背包` 一致；大数以字符串原样返回；响应中不含玩家 ID / openid | `tests/test_player_web_read_models.py` |
| 总览零写入与隔离 | 请求 `/overview`、`/daily`、`/rank`、`/me` 前后：游戏库快照、幻境 / 副本等数据目录文件快照均不变（含 `last_check_info_time`、缺 buff 行不被建、幻境 JSON 不被建或重置、副本状态不被初始化）；逐个让分区读取抛错 → 该分区 `ok:false` 带定位号、其余分区正常、HTTP 200；日常单项抛错只影响该项；排名信号量超时 / 扫描失败 → 只有排名为 `null`；排名 60 秒缓存命中与过期 | `tests/test_player_web_overview.py` |
| 计算抽取 | `我的修为`、`我的修仙信息`（文本版与图片版的 `detail_map`）、`我的状态`、`日常`（含按钮）抽取前后回复逐字一致，且 QQ 侧写入行为不变（`last_check_info_time` 照旧更新）；幻境 / 副本只读读法与原读法在“已有记录 / 无记录 / 跨天”三种夹具下 `text` 相同 | 并入现有 info / buff / back / illusion / dungeon 测试 + `tests/test_player_web_overview.py` |
| 指令对照表 | 每个模板首词在 `build_registry().command_index()` 中且权限为普通用户；`use_item` 数量边界（0、上限、上限+1）、物品名含空白不生成、物品不在背包不生成 | `tests/test_player_web_guide_commands.py` |
| QQ 指令 | `command_probe` 驱动 `网页`：关闭 / 未配置 / 未建角色 / 私聊返回链接按钮 / 群聊只回复去私聊提示、不读角色、不写票据 / 伪装中拒绝 / 化身取当前 ID / 私聊无键盘退回纯文本 / 冷却；现有指令回复不变 | `tests/test_player_web_commands.py` |
| 群聊无链接 | `网页` 与 `帮助` / `修仙帮助` / `菜单` / `修仙菜单` 在群聊事件下：正文、键盘、纯文本退化中都不含 `http(s)://` 与 `/v/`，票据表不新增行 | `tests/test_player_web_commands.py`、`tests/test_player_web_help_button.py` |
| 帮助页按钮 | `command_probe` 驱动 `帮助` / `修仙帮助` / `菜单` / `修仙菜单`：满足条件时键盘最后一行只有“修仙状态查看”，链接为 `https://<公网地址>/v/<43 位>`，只在私聊出现（`type=2`），群聊不出现；有效期内连续两次帮助得到同一链接且票据表只多一行，剩余不足 1 小时时换新；11.3 节表中每种不显示情况下的回复与改动前快照逐字一致；`build_help_web_row` 抛异常时帮助照常发出、日志含定位号；`帮助 <关键词>` 不受影响；连续调用“带按钮 / 不带按钮”后 `_cached_help_message_payload` 的缓存内容不变 | `tests/test_player_web_help_button.py` + 现有 `test_help_command_names.py` |
| 部署配置 | `.env` 替换已有键、追加新键、保留其他行和注释、重复键、拒绝换行 / 引号 / `$` 注入、备份不覆盖、原子替换失败原文件不变、新文件权限 600；接口未登录 401、校验失败不写入、待重启标记、环境变量覆盖提示、审计不含值；运行期改文件不影响生效值 | `tests/test_player_web_env_file.py`、`tests/test_player_web_deploy_config.py` |
| 回归 | 受影响的现有测试组：info（`我的修仙信息` 文本 / 图片版）、buff（`我的修为`、`我的状态`、`日常`）、illusion、dungeon、back（背包）、配置编辑、管理面板 Web、消息发送（`message_helpers` 帮助发送）、帮助指令 | 现有测试 |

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
        'tests/test_player_web_tickets.py', 'tests/test_player_web_read_only.py',
    ]))
EOF
```

**必须真机 / 真平台实测、不能只靠测试宣称通过的项**：链接按钮（`网页` 回复与帮助页“修仙状态查看”）在私聊的显示与打开、群聊中确实不出现、手机 QQ 内置浏览器 UA 与 Cookie 行为、剪贴板与 `window.close()`、360px 布局（含总览在 360×640 内不滚动可见分区 ①–⑤）、从点击到首屏可交互 ≤ 3 秒。

## 17. 待验证项与需要服主提供的信息

| 编号 | 待验证 / 待提供 | 时间点 | 影响 |
|---|---|---|---|
| P1 | 公网 HTTPS 域名与反向代理（服主搭建），在管理端“部署配置”填写公网访问地址并重启 | 真机验证前 | 必需；开发与自动化测试不依赖 |
| V1 | QQ 官方机器人链接按钮：域名是否需要登记 / 备案；私聊中链接按钮能否正常显示与打开；帮助页混排“指令按钮 + 链接按钮”的键盘能否正常发出 | M0-2 真机 | `网页` 退回纯文本链接（私聊）；帮助页按钮发不出时不显示，帮助照常 |
| V2 | 手机 QQ 内置浏览器对 `Secure; SameSite=Lax` Cookie 的处理：302 后是否保留、关闭再从同一链接打开是否仍在 | M0-2 真机 | 若 Cookie 不可靠，改为页面内用 `sessionStorage` 保存票据、接口改用 `Authorization` 头（不放进 URL） |
| V3 | iOS / Android 手机 QQ 内置浏览器的 UA 特征 | M0-2 真机 | 环境识别规则 |
| V4 | 剪贴板写入是否可用 | M0-3 真机 | 不可用时只保留长按复制 |
| V5 | `window.close()` 能否关闭网页回到 QQ 会话；`mqqapi://` 等协议链接是否可用 | M0-3 真机 | 不行时只提示手动返回 |
| V6 | 同一玩家私聊 `user_openid` 与群聊 `member_openid` 是否相同 | **已核实（2026-12-29）** | 只读统计本机 `message_data.messages`（QQ 官方适配器入站、32 位 ID）：私聊 1 人 / 群聊 1 人，交集 1；该 ID 在 3 个群中相同，且是其角色主键。方案不变，不再阻塞 M0-2。样本小且平台文档不保证一致，上线后日志统计私聊 `网页` 返回“未建角色”的次数，出现异常再评估提前二期的 `union_openid` 身份对应表 |
| Q6 | 预期同时在线人数级别 | 上线前 | 是否加读缓存 |

## 18. 二期（不在一期实施）

以下设计见存档 [`Web玩家端技术方案-v1.0-二期参考.md`](Web玩家端技术方案-v1.0-二期参考.md)，二期开工时重新评估：

| 内容 | 与一期的衔接 |
|---|---|
| QQ 互联正式模式：一次性登录票据、OAuth（服务端换 token、`/me?unionid=1`、`client_id` 校验）、Union_openid 核对、7 天会话、退出、CSRF、模式切换与纪元 | `player_web_tickets.kind` 已预留 `login`；`/v/` 与 `/t/` 并存；部署配置页加 APPID / APPKey（复用 `env_file` 白名单）；只读守卫放行 `/enter`、`/logout` 两个写请求 |
| Union_openid 采集、玩家身份表 | 二期按需建表 |
| 新玩家引导页、机器人添加链接 / 二维码配置 | 部署配置页加键 |
| 分享名片与名片邀请码（复用 `invitation_reward_invites`，`bind(source='share_card')`） | 独立表与 `/s/<share_code>` |
| 消息中心（只读收录机器人主动发出的结算 / 提醒 / 公告） | 新表 + 推送点额外记录 |
| 现有回复附加“在网页查看”按钮（需求 7.6 清单） | 复用 11.2 的链接按钮能力 |
| 其他排行榜、玩法指引、灵石修炼数量指令、氛围动画；管理端停用玩家网页、访问记录查询、审计表 | 读模型与对照表扩展 |
| 后续：网页写操作与回执、网页操作结果推送 QQ、网页注册、QQ 小程序 | 需求“后续”阶段 |

## 19. 交付批次（一期）

每个批次“实现 + 测试”完整交付，白名单提交到 `feature/web-player` 并核对 CI；合并 `develop` / `main`、打 tag、部署需要单独授权。

| 批次 | 内容 | 依赖 | 验收（对应需求第 11 节） |
|---|---|---|---|
| **M0-1 基础** | `features/player_web` 骨架、迁移 `player_web.001`、运行配置项、`env_file` + 部署配置页、独立 server 与 `create_player_app`、只读守卫、安全头、限频、日志脱敏、原因码 | 无 | 5（只读）、7（关闭不可访问 / 隔离） |
| **M0-2 票据与入口** | 指令 `网页`（仅私聊）、私聊链接按钮（11.2）、帮助页“修仙状态查看”按钮与签发复用缓存（11.3、6.2）、票据签发 / 解析、`/v/` 与 Cookie、失效页、“请在手机 QQ 中打开”页、清理任务 | M0-1 | 1、2、3、9、11 |
| **M0-3 只读页面** | `我的修为` / `我的修仙信息` / `我的状态` / `日常` 计算抽取与幻境、副本只读查询（7.3）、排名读取（7.4）、读模型与 `/api/p1/*`、H5 外壳、4 个标签页（总览一屏全状态 7 个分区、日常与待办角标、排行榜、背包）与 2 个二级页（修炼状态、修为与突破）、物品详情弹层、指令对照表与引导层 | M0-2 | 4、6、8、10 |
| **真机验证** | 服主配置域名与反向代理后，按第 17 节逐项实测并记录结果；实测前不宣称“真实 QQ 通过” | P1 | 全部 |

CI 说明（实现时核实）：`.github/workflows/main.yml` 只在打 tag / 手动触发时运行发布，分支推送没有测试流水线；各批次以本机加锁测试与 `scripts/check_architecture.py` 逐项检查为准，推送后如实说明“无分支 CI”。

### 19.1 完成登记

| 批次 | 待办项 | 状态 | 完成日期 | 交付与验证 |
|---|---|---|---|---|
| M0-1 | ① `features/player_web` 骨架、迁移 `player_web.001`、运行配置项、原因码 | **已完成** | 2026-12-29 | 新增 `features/player_web/{manifest,settings,reasons,repository,migrations,schemas,application,commands,jobs,web}.py`、`docs/features/player_web.md`；`plugin.py` 注册迁移与 feature（`PET_FEATURE` 之后）；`XiuConfig` + 配置页加 6 项（分类“玩家网页端”）；`core/player_reasons.REASONS` 加 13 条 `player_web_*`；10/90/91 号建表脚本两份副本同步；`tests/fixtures/refactor_inventory.json` 重新生成。测试：`test_player_web_settings`、`test_player_web_migrations`（含隔离库两次执行幂等）、`test_mysql_schema_files_match`、`test_core_runtime_partial_unique_upgrade`、`tests/architecture`、`test_operations_slice_manifests`、`test_plugin_entrypoint`、`test_plugin_config_*`、`test_refactored_job_wiring`、`test_refactor_*`、`test_refactored_web` 通过；架构逐项检查 15 项只剩既有 `features/entertainment/help_menu.py` 问题。既有问题（非本次引入、未修）：`tests/test_parameter_probe_support.py:68` 语法错误使 `check_architecture.py` 整体运行崩溃；`test_plugin_config_owner.py` 的路由用例与任何先于 `nonebot.init()` 导入插件包的测试文件同进程运行时报 `BuildError: login`（基线同样失败），需分开运行 |
| M0-1 | ② `env_file` + 管理端部署配置页（12.1、12.2） | **已完成** | 2026-12-29 | 新增 `infrastructure/config/env_file.py`（定位、解析、白名单校验、备份 + 原子写入）、`features/player_web/deploy_config.py`（读取 / 保存 / 待重启 / 环境变量覆盖 / 重启 / 审计）、`adapters/player_web/runtime.py`（启动快照与 server 状态，供 ③ 复用）、`adapters/web/player_web_deploy_routes.py`（4 个接口）；`access.py` 登记权限，`server.py` 导入路由，`config.html` 加“玩家网页端部署配置”面板（只用 `textContent` 渲染）；`features/player_web/web.py` 改为 `LEGACY_ROUTES`；`docs/features/player_web.md` 补 Web API；清单重新生成（收录 4 个新路由）。测试：新增 `test_player_web_env_file`（21 项）、`test_player_web_deploy_config`（21 项，含管理面板路由：未登录 401、无 CSRF 403、操作者取自会话）；`test_plugin_config_owner`、`test_web_auth`、`test_qq_bind_routes`、`test_qq_bind_application`、`test_qq_bind_slice_contract`、`test_refactored_web`、`test_operations_slice_manifests`、`test_plugin_entrypoint`、`test_refactor_*`、`tests/architecture` 通过（架构测试中只剩既有 `help_menu.py` 的 2 项）；15 项架构逐项检查只剩既有问题。本机沙箱禁止创建 `.env*` 点文件：新测试改用 `bot.env` 文件名，定位回退分支用替换 `Path.exists` 的方式验证；既有 `test_web_qq_bind.py` 中 2 个写 `.env.dev` 的用例在沙箱内报 `PermissionError`（环境限制，与本次改动无关）。页面在真实浏览器中的显示与重启未实测 |
| M0-1 | ③ 独立 server 与 `create_player_app`、只读守卫、安全头、限频、日志脱敏、读并发上限 | **已完成** | 2026-12-29 | 新增 `adapters/player_web/app.py`（`create_player_app`、只读守卫、安全头、错误信封、限频、读并发闸门 `read_slot`、`/healthz`、未知异常定位号）、`access.py`（可信代理中间件、固定窗口限频、`ReadGate`、`redact_path`）、`envelope.py`、`server.py`（独立 Werkzeug server 启停，挂 `register_legacy_startup/shutdown`；`RedactingRequestHandler` 屏蔽 Werkzeug 访问日志并脱敏错误日志）；`__init__.py` 在管理面板 server 之后导入玩家端 server（仅在 NoneBot 已初始化时）；新增原因码 `player_web_not_found`（未知路径 404 的白名单文案）。`PROVIDE_AUTOMATIC_OPTIONS=False`，路由规则只含 GET/HEAD。测试：`test_player_web_app`（安全头、404 文案、未知异常定位号且不泄露异常文本、限频 30/120 与窗口重置、并发满 503 与恢复、代理链与伪造头、限频按还原后的客户端 IP、日志不含令牌）、`test_player_web_read_only`（遍历 `url_map` 方法 ⊆ {GET, HEAD}；对全部路径与额外路径发 5 种写方法均 405 + `player_web_read_only` 且不触达路由；`X-HTTP-Method-Override` 无效）、`test_player_web_isolation`（玩家端只注册 `/healthz`、与管理面板路由无交集、管理会话 Cookie 在玩家端无效、`pw_view` 不能让管理面板登录）、`test_player_web_server`（未启用 / 配置不合法不监听，端口占用记 `failed`，真实端口启动后可访问与停止，Werkzeug 日志脱敏）；`test_plugin_entrypoint`、`test_phase2_legacy_path_gate`、`test_logs_routes`、`test_release_document_boundary`、`test_refactor_inventory`、`test_cli_entrypoint` 通过；清单 `--check` 通过，15 项架构逐项检查只剩既有问题。说明：`/v/`、`/app` 与 `/api/p1/*` 路由在 M0-2 / M0-3 接入；本机未做真实反向代理与手机 QQ 实测 |
| M0-2 | 指令 `网页`、私聊链接按钮、帮助页按钮与复用缓存、票据签发 / 解析、`/v/` 与 Cookie、失效页、手机 QQ 引导页、清理任务 | **已完成** | 2026-12-29 | 新增 `features/player_web/tokens.py`（`token_urlsafe(32)`、`^[A-Za-z0-9_-]{43}$`、sha256、`hmac.compare_digest`）；`repository.py` 加 `character_exists` / `insert` / `find`（同一只读事务查票据与角色）/ `delete_expired_batch`，全部经 `DatabaseUnitOfWork(game_db)`；`application.py` 实现 `issue_view_ticket`（伪装 → 配置 → 角色 → 复用缓存 → 插入；缓存 4096 条 LRU、阈值 `min(3600, TTL/2)`）、`resolve_view_ticket`（关闭 / 格式 / 摘要 / 类型 / 过期 / 角色）、分批清理（进程内互斥）；`schemas.py` 加 `IssueResult` / `ResolveResult`（链接不进 `repr`）；`commands.py` 文案；`jobs.py` 手动处理函数与每日 04:30 循环；`manifest.py` 加指令 `网页`（`user`）与任务 `player_web.ticket_cleanup`；`presentation/player_web_commands.py`（`Cooldown(10)`、仅私聊、私聊无键盘退回纯文本）、`link_delivery.py`、`help_entry.py`；`adapters/player_web/routes.py`（`/v/`、`/app`）、`pages.py`、`templates/`、`static/`，`app.py` 页面路径出错改回 HTML 失效页并加 `/static/`；`runtime.application()` 共享实例；`server.py` 注册入口路由、启停每日清理；`message_helpers.send_help_message` 加 `extra_rows=None`；`base_commands.help_in_` 整页分支追加按钮（异常只记日志与定位号、流程异常透传）；`plugin.ensure_jobs` 绑定清理任务；`bootstrap/entrypoints.py` 加 `player_web`，`test_plugin_entrypoint` 模块数 39→40；文档与清单同步（`docs/features/player_web.md` 写明指令、页面、任务；清单收录指令与任务）。测试：新增 `test_player_web_tickets`（含 `test_fix_` 隔离库真实插入 / 查询 / 清理，以及持有 `XiuxianDateManage._conn_lock` 时签发不阻塞）、`test_player_web_routes`（Cookie 属性与 Max-Age 随剩余时间、302 不带票据、无效 / 过期 / 篡改 / 角色删除失效页、非手 Q 引导页不查库、`/app` 校验与过期、日志脱敏）、`test_player_web_commands`（私聊按钮与一行票据、每次新链接、化身 ID、TTL 文案、各拒绝原因不写库不含链接、群聊与频道私信只回复去私聊、无键盘退纯文本、签发异常定位号、指令无冲突）、`test_player_web_help_button`（走真实 `help_in_` → QQ 载荷：私聊最后一行唯一按钮且 `action_type=0`、有效期内复用只写一行、剩余不足 1 小时换新、8 种不显示情况与基线逐字一致、群聊无链接不查库、按钮异常帮助照常且日志含定位号、`_cached_help_message_payload` 缓存不被污染、关键词检索不受影响）、`test_player_web_jobs`；更新 `test_player_web_app` / `test_player_web_isolation` 以符合页面路径返回 HTML 的新契约。player_web 全部 + `test_plugin_entrypoint`、`test_help_command_names`、`test_player_reply_actions`、`test_beg_command_ingress`、`test_refactored_job_wiring`、`test_refactor_inventory`、`test_phase2_legacy_path_gate`、`test_mysql_schema_files_match`、`test_operations_slice_manifests` 共 254 项通过；`tests/architecture`、help / base 源码契约、`test_cli_entrypoint`、`test_logs_routes`、`test_release_document_boundary`、`test_refactored_web`、`test_web_auth` 通过，仅余既有失败：`help_menu.py` 的 2 项架构用例、`test_source_quality` 中 `features/buff/presentation/buff_commands.py` 直接 `bot.send`（本分支未改动该文件，基线即失败）。清单 `--check` 通过；15 项架构逐项检查与旧调度清单检查只剩既有 `help_menu.py`。说明：私聊链接按钮显示与打开、手机 QQ UA 与 Cookie、`window.close()` 均未真机实测（V1–V3、V5） |
| M0-3 | 计算抽取与幻境 / 副本只读查询、排名读取 | **已完成** | 2026-12-29 | 新增 `features/buff/exp_summary.py`（`build_exp_summary` / `format_exp_summary`）、`features/buff/combat_status.py`（`build_combat_status` / `format_combat_status`，另带原代码已算出但未显示的饰品与套装文本，供网页 gear 分区）、`features/buff/daily_status.py`（13 项 `DailyItem{key,label,kind,text,ok}`、`DailyReaders` 协议、`build_daily_status(user_info, readers, isolate_errors=False)`、`format_daily_message`、`button_flags`）、`features/info/profile_detail.py`（`ProfileDetail` 与 `build_profile_detail(user_info, *, buff_data, rank, title_name, impart_provider, readers)`，`detail_map` / `text` 与原输出一致）；`buff_commands.my_exp_` / `mind_state_` / `daily_info_` 改为调用上述函数，QQ 侧用 `_DailyCommandReaders` 沿用原读法（含 `get_or_create`、`ensure_player_status` 等写入），`mind_state_` 照旧 `update_last_check_info_time` + `UserBuffDate(user_id)`；`user_info.get_user_xiuxian_info` 签名不变，改为“`update_last_check_info_time` → `run_exact_rank_read` → 称号 → `build_profile_detail`”，原读法收在 `_ProfileCommandReaders`（调用时才查模块全局，既有测试 patch 点照常生效）；删去 `buff_commands` / `user_info` 中抽取后不再使用的导入。只读查询：`json_store.peek_json_file`（同一路径锁下只读，缺文件 / 解析失败 / 类型不符返回默认值，不写不备份）、`IllusionData.peek_user_illusion_info`（与 `get_or_create` 共用 `_normalize_user_data`）、`DungeonResetSqlRepository.peek_player_status` / `DungeonApplication.peek_player_status(user_id, business_date)`（只读 UOW；无全局状态、跨天、无玩家行、代次不符均按“未开始”）、`dungeon_commands.dungeon_business_date()`（与管理器同时区口径，不构造管理器）。排名：`features/player_web/rank_reader.py` `PlayerRankReader`（独立 `BoundedSemaphore(1)`、2 秒超时、按 `user_id` 缓存 60 秒 / 4096 条 LRU、`as_of`；繁忙 / 失败 / 无角色返回两个名次为 `None` 且不缓存，日志只记用户摘要）。测试：新增 `test_player_web_extraction`（驱动真实 handler，21 个场景与抽取前代码生成的金样 `tests/fixtures/player_web_extraction_golden.json` 逐字一致，含按钮参数与 `last_check_info_time` 写入）、`test_player_web_readonly_readers`（幻境 5 种夹具：无记录 / 当日已参与 / 跨天 / 重置点前 / 损坏文件；副本：无任何记录 / 当日进行中·已完成·未开始 / 新玩家 / 跨天 / 无库，peek 与写入读法 `text` 相同且 peek 前后文件与库表不变；排名缓存、过期、LRU、繁忙、失败、串行）。回归：illusion / dungeon 重置与状态 / json_store / info 档案与关系 / buff 热路径与回放 / `test_command_guard` 等 120 项通过；`tests/architecture`、`test_source_quality`、`test_refactor_inventory`、`test_phase2_legacy_path_gate`、`test_operations_slice_manifests`、`test_plugin_entrypoint` 共 335 项中只余 3 项既有失败（`help_menu.py` 架构 2 项、`buff_commands.py` 直接 `bot.send`，`HEAD` 基线同样存在）；清单 `--check` 通过，15 项架构逐项检查只剩既有 `help_menu.py`。与方案差异：`build_profile_detail` 增加 `readers` 注入（便于网页传只读读法，纯函数不访问库）；`last_check_info_time` 写入按方案提前到排名读取前，因此“传承属性读取失败”这类拒绝时该时间戳也会更新（仅查看时间，不涉及业务结算）。网页侧只读 `DailyReaders`（双修 / 对决 / 讨伐次数 / CD 等需绕开写入的读法）与“缺 buff 行网页显示与 QQ 一致”比对，随下一项读模型 `/api/p1/daily`、`/overview` 一并实现 |
| M0-3 | 读模型与 `/api/p1/*`、指令对照表、H5 前端 | **已完成** | 2026-12-29 | 新增 `features/player_web/read_models.py`（`PlayerWebSources` 全部只读读取入口，依赖在调用时导入；`PlayerWebReadModels`：`me`、`overview` 7 个分区各自隔离、同一请求内共享读取只算一次（失败也只算一次）、`daily` 13 项单项隔离（`impart_pk` / `impart_explore` 共用一次读取时共用定位号，只给 `ok=false` 的项挂定位号）、`rank` 5 个榜单前 50 名与“我的名次”、`training`、`breakthrough`（冷却、渡劫、三种突破方式与持有数）、`backpack`（与 QQ `我的背包` 同一合并口径与分区排序，5 类、名称搜索、每页 20）、`item`（`使用` 上限：丹药 / 神物 / 礼包为 `min(数量, max_goods_num)`，装备 / 功法 / 聚灵旗为 1；已装备、特殊道具、名称含空白不给指令并说明原因）、`guides`；`CharacterMissing` / `NotFound`；大数一律 `str(int)`，不下发玩家 ID）、`daily_readers.py`（13 项只读读法）、`guide_commands.py`（17 个指令键、`daily_guide_key`、`use_item_command`）；`adapters/player_web/api_routes.py`（9 个 GET 接口，票据解析与读取同在 `read_slot()` 内，401 / 404 / 503 / 500 + 定位号）并在 `server.py` 注册；只读读法 `boss_limit.peek_battle_count`、`two_exp_cd.peek_user`、`impart_pk.peek_user_data`、`training_limit.peek_user_training_info`、`tianti_data.peek_user_tianti_info`、`partner_storage.peek_partner` / `peek_mentor` / `peek_display_apprentice_ids`、`game_storage.peek_user_cd` / `peek_user_accessory_data` / `peek_player_info`、`player_data_manager.peek_player_fields` / `peek_player_fields_by_ids`、`NormalTrainingCompleteSqlRepository.peek_pending`（只读工作单元）。H5 前端：`templates/app.html`（外壳、提示条与剩余时间、底部 4 个标签与待办角标、弹层、失效页）、`static/player.js`（hash 路由 4 个标签 + 2 个二级页、按服务器时间的倒计时、链接到期切失效页、401 / 503 / 404 分别处理、只用 `textContent`、引导层“复制指令并回到 QQ”与复制失败回退、物品弹层数量步进、页面重新可见时刷新）、`static/player.css`（浅色主题、360px 起适配、安全区、`prefers-reduced-motion`）、`app.static_url`（静态资源带内容哈希 `?v=`）；`docs/features/player_web.md` 补网页内容与 `/api/p1/*`。测试：新增 `test_player_web_guide_commands`（9 项：模板首词均为已注册的普通用户指令、`使用` 数量 0 / 1 / 上限 / 上限+1 / 布尔 / `"1.0"` / 名称含各类空白、日常键映射与秘境按“可结算”区分）、`test_player_web_read_models`（25 项：假数据源驱动的字段映射、大数字符串、不含玩家 ID、共享读取只算一次、8 个接口角色不存在、排行上限与本人高亮（含宗门按 ID）、修炼 / 闭关 / 待结算 / 到期、冷却 / 渡劫 / 位面至高、背包合并 / 过滤 / 分类 / 搜索 / 分页 / 参数纠正、物品上限与不给指令的 5 种原因、`NotFound`）、`test_player_web_overview`（9 项：逐个分区抛错只影响该分区且日志含定位号不含 ID；数据源失败只影响依赖它的分区；排名不可用只把名次置空；日常单项 / 共用读取 / 多项失败；`test_fix_` 隔离库上用唯一 ID 建号后调用全部读模型，三个库全部表行数、本人行内容与数据目录 / 幻境 JSON 文件快照前后一致，并反向验证一次真实 `UPDATE` 能被快照发现，结束后清理）；`test_player_web_routes` 增 13 项（API 只注册 GET、无 Cookie / 过期 / 角色删除 401、读模型 `CharacterMissing` 401 与 `NotFound` 404、未知异常 500 带定位号且不含异常文本、读并发占满 503 后恢复、关闭 404、参数透传与默认值、`/app` 引用 `player.js?v=` 且无内联脚本与内联事件、`static_url` 哈希）；`test_player_web_read_only` 增 3 项（生产路由装配下每条规则只含 GET / HEAD 且写方法全部 405、读侧 4 个模块不调用写入口（AST 检查：禁用调用名、`initialize_missing` / `ensure` 只能为 `False`、`UserBuffDate` 必须显式传 `initialize_missing`、`DatabaseUnitOfWork` 必须 `read_only=True`））；`test_player_web_readonly_readers` 增 2 项（`peek_pending` 与 `pending` 结果一致且前后库表不变、只读工作单元与缺库 / 缺表返回 `None`）。player_web 全部 250 项（919 个子测试）通过；清单 `--check` 通过；15 项架构逐项检查只剩既有 `help_menu.py`。前端在本地预览服务（假读模型）上逐页检查 360×640：总览 ①–⑤ 在首屏内（⑤ 底部 576px，标签栏顶 584px）、无横向溢出、分区错误显示定位号、角标、倒计时、二级页返回、引导层参考数值、物品数量步进与指令、旧票据切失效页、控制台无 CSP 违规。与方案差异：① 日常指令中方案写的 `秘境查看`、`历练` 未注册，改为 `探索秘境` / `秘境结算`（按“可结算”区分，新增键 `daily_rift_settle`）与 `开始历练`；② 方案要求用 `build_registry().command_index()` 校验首词，但它只收录 manifest 指令，`闭关`、`使用`、`双修` 等老式 `on_command` 不在其中，改为 manifest 索引（权限 `user`）+ 源码 AST 扫描 `on_command` / `on_regex`（排除 `SUPERUSER`）两路校验；③ 新增 `peek_pending`；④ 未知榜单、背包中没有的物品、非整数物品 ID 返回 404 + `player_web_not_found`；⑤ 静态资源加内容哈希；⑥ 标签页的页头交给 QQ 顶栏，页内页头只在二级页显示（为满足 360×640 首屏 ①–⑤）；⑦ 方案 16 节“读模型与 QQ 指令逐字段一致”未做逐字段比对测试：网页与 QQ 调用同一组抽取后的纯函数（由上一项金样保证），本项只验证读模型映射与真实只读读法，`/rank`、`/backpack` 与 `排行榜`、`我的背包` 的回复未逐项比对。未实测：IDE 浏览器与无头 Chrome 截图均不可用，界面只做了 DOM / 布局检查，未做视觉截图；手机 QQ 内的剪贴板（V4）、`window.close()`（V5）、真实首屏耗时待真机验证 |

## 20. 明确不改动的内容

- 不改任何玩法的概率、冷却、体力、收益、扣费规则和 QQ 回复文案；除新增 `网页` 和帮助页末尾的“修仙状态查看”外不给现有回复加按钮；帮助的正文、现有 4 个快捷按钮、冷却与检索逻辑不变。
- `我的修为`、`我的修仙信息`（文本 / 图片版）、`我的状态`、`日常`（及必要的背包分区）计算只移动代码，回复与按钮逐字不变，QQ 侧原有的写入（`last_check_info_time`、建默认 buff 行、幻境 / 副本初始化）照旧发生。
- 不改消息发送层（`infrastructure/messaging/delivery.py`、`adapters/nonebot/event_bridge.py`）；群聊消息不新增任何网页链接。
- 不改现有管理面板的登录、权限和路由；不修复管理面板已有问题（另立任务），只确保玩家端不受其影响。
- 不改 `user_xiuxian` 主键与现有 openid 体系；不采集 Union_openid。
- 不新增数据库、缓存中间件或 Python 依赖。
- 不在真实数据库上做写入测试；迁移只在隔离库验证。
