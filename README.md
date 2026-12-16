# 修仙 2 魔改版

适用于 QQ 群的修仙文字游戏插件，兼容 OneBot V11 与 QQ 官方适配器，并包含 Web 管理、娱乐、媒体解析、定时任务等扩展功能。

数据存储只使用 MySQL（8.0+，且 `lower_case_table_names=1` 或 `2`）。安装器不安装、不启动 MySQL，只连接已有实例。

## 能力概览

- 修仙玩法：修炼、突破、宗门、秘境、悬赏、宠物、拍卖、炼丹等
- [虚空幻境](docs/features/void_realm.md)：独立三轮漫游、技能装备构筑与自动PVP，无需注册修仙角色
- 双适配器：OneBot V11 / QQ 官方机器人
- Web 管理：配置、数据库、消息、定时任务、备份、日志和更新
- 娱乐功能：链接解析、点歌、番剧、WebDAV、NewAPI、小游戏等
- 多平台部署：Linux、Docker、macOS

## 快速安装

### Linux

```bash
curl -fsSL https://raw.githubusercontent.com/joezjm/qqbot_nonebot_plugin_xiuxian/main/scripts/install.sh | bash
```

安装器会询问已有的 MySQL 实例信息（地址、端口、用户、密码），写入安装目录的 `runtime.env`（权限 0600）并连接检查；实例上没有业务库时导入随插件发布的建库 SQL。连不上时打印错误原因和配置指引，可选重新填写或保留配置退出。安装器不安装 MySQL 本体；没有实例时可用 Docker 启动一个（必须带 `--lower-case-table-names=1`，且只能在创建容器时指定）：

```bash
docker run -d --name xiuxian-mysql -p 3306:3306 -e MYSQL_ROOT_PASSWORD=你的密码 \
  mysql:8.0 --lower-case-table-names=1
```

### Docker

```bash
curl -fsSL https://raw.githubusercontent.com/joezjm/qqbot_nonebot_plugin_xiuxian/main/scripts/install_docker.sh | bash
```

Docker 同样只连接已有 MySQL 实例：首次 `install` / `start` 询问实例信息并写入 `config/runtime.env`；容器内的 `127.0.0.1` 是容器自己，宿主机实例填 `host.docker.internal`。详见 [Docker 说明](docker/README.md)。

Docker 更新支持自动判断、仅更新插件或完整更新：

```bash
curl -fsSL https://raw.githubusercontent.com/joezjm/qqbot_nonebot_plugin_xiuxian/main/scripts/install_docker.sh \
  | bash -s -- update

curl -fsSL https://raw.githubusercontent.com/joezjm/qqbot_nonebot_plugin_xiuxian/main/scripts/install_docker.sh \
  | bash -s -- update --plugin

curl -fsSL https://raw.githubusercontent.com/joezjm/qqbot_nonebot_plugin_xiuxian/main/scripts/install_docker.sh \
  | bash -s -- update --full
```

完整安装、更新和 NapCat 连接说明见 [安装文档](docs/installation.md)。

### Linux 部署与升级

| 场景 | 入口 | 步骤 |
|:-----|:-----|:-----|
| 全新部署 | 一键安装器 | 准备可用的 MySQL 实例（8.0+，`lower_case_table_names=1` 或 `2`）→ 运行上面的安装命令 → 按提示填写实例信息 → `xiu2 start` |
| 升级一键部署 | `xiu2 update` | `xiu2 stop` → `xiu2 update` → `xiu2 start`；`runtime.env` 的实例信息沿用，更新时会重新做连接检查 |
| 启停与日志 | `xiu2` | `start` / `stop` / `restart` / `status` / `logs` / `login` |
| 从源码部署或升级 | [install_linux.sh](docs/linux_mysql_deploy.md) | 面向仓库 checkout：`bash scripts/install_linux.sh` 安装，`bash scripts/install_linux.sh update` 升级；升级前可选用 `mysqldump` 备份五个业务库，也可 `--import-dump` 导入已有数据 |

安装器不安装、不启动 MySQL，只连接已有实例；连不上时会打印错误原因并引导重新配置。

### macOS 本地 MySQL 隔离试运行（开发分支）

以下是**从本地源码部署一个全新、空数据的试运行实例**的流程，不是正式版安装器的升级步骤。不要将已有 `data/xiuxian/`、正在运行的 Bot 或其他实例的业务库直接切换到新的 MySQL 实例。历史数据的逐行对账和真实 QQ 收发尚未完成验收。安装目录统一为仓库根目录的 `bin/`，该目录不纳入 Git；原有 `doc/local-deploy` 不会自动搬迁到 `bin/`，尤其不能移动运行中的 MySQL 数据目录。修改已有部署前须先停机、冷备并核验配置和数据。

**推荐使用安装脚本**：在仓库根目录执行，无需填写 MySQL 参数。脚本从 `mysql_config --socket` 获取本机默认 socket，以 `root` 账号连接，并从服务器读取实际数据目录；MySQL 必须已在本机运行，且允许该账号通过 Unix socket 登录。自动检测不等于自动启动或安装 MySQL。

```bash
bash scripts/install_macos.sh
# 使用非默认 socket、账号或需要核对数据目录时：
# bash scripts/install_macos.sh --mysql-socket /绝对路径/mysql.sock \
#   --mysql-user 本地实例用户 --mysql-datadir /绝对路径/数据目录
# 如果账号需要密码，额外传入 --mysql-option-file /权限为0600的客户端配置文件
# 安装成功后手动启动：bash bin/start.sh
```

**升级已有部署**使用同一个脚本的固定 `update` 动作，不要手工往 `bin/` 拷文件：

```bash
# 1. 先停止 Bot；脚本检测到 Bot 在运行会拒绝更新
bash bin/start.sh stop                        # 只停本部署的 Bot：先 TERM 并等待正常退出
# 2. 更新
bash scripts/install_macos.sh update          # 交互确认
bash scripts/install_macos.sh update --yes    # 非交互
bash scripts/install_macos.sh update --yes --apply-migrations   # 同步后顺带执行迁移和健康检查
bash scripts/install_macos.sh update --yes --restart              # 一键：停止 Bot -> 更新 -> 重新启动（原本未运行则不启动）
# 3. 重新启动
bash bin/start.sh
```

`bin/start.sh` 还支持 `restart`（先停止、确认退出后再启动）和 `status`（查看本部署是否在运行）。它按工作目录识别进程，不会影响同一台机器上其他部署的 Bot；已在运行时拒绝重复启动；30 秒内未退出的进程**不会**被强制终止，确认没有正在结算的任务后可用 `stop --force`。

更新流程固定为：确认 Bot 已停止 → 持项目互斥锁 → 冷备 `bin/` 的配置和数据到 `bin/backup-update-<时间>/` 并逐项校验 → 按受 Git 跟踪的文件清单同步插件源码（**以工作区为准，含未提交改动**）→ 同步依赖 → 编译并逐文件比对 → 刷新启动脚本 → 补全核心结构 → 预览待执行的迁移。它不会启动 Bot，默认也不执行迁移（Bot 启动时会自动迁移）；源码里已删除的文件会被移入备份而不是删除。任何一步失败都会中止并保留现场，冷备可用于回退。备份只含 Git 管不到的内容：`.env`、`.env.dev`、`runtime.env`、`data/xiuxian/`、被移走的旧源码，以及记录上次部署提交号和未提交改动清单的 `deployment.txt`；源码本身不复制，由 Git 负责。**MySQL 中的玩家数据不在备份范围内**，需要单独用 `mysqldump` 备份。核心结构补全来自 `docs-bk/database-info/mysql-db/91-core-runtime.sql`，只做加法且可重复执行：建缺失的迁移记录表和热点索引、把过窄的列加宽，不修改已有数据；MySQL 上运行期不会执行 DDL，已有部署只能靠这一步拿到新代码需要的结构。更新成功后只保留最近 3 个 `backup-update-*` 备份，更早的自动删除（更新失败时不清理）；需要长期留存某一版时，请在下一次更新前把它移出 `bin/`。

脚本仅连接通过 socket 确认的本机 MySQL（8.0.36+，`lower_case_table_names=1` 或 `2`）；若服务器还开放 TCP，会提示但**安装器及 Bot 仍使用 socket**。五个目标库均不存在时会新建；已存在且排序规则为 `utf8mb4_bin`、无表或函数的**空库**不重复创建，只建缺失的库及表；任一目标库已有表、函数或数据时会在写入前中止，**不会在旧库上重复导入索引、运行迁移或健康检查**。没有五库的其他业务库不会被安装器修改。脚本在通过上述检查后安装依赖、复制受 Git 跟踪的源码与静态资源、创建 `bin/` 配置、导入 DDL 并执行迁移和健康检查；**不搬迁旧数据库，不启动 Bot**。已有 `bin/` 时拒绝覆盖，失败后请保留现场排查。可用 `bash scripts/install_macos.sh --help` 查看所有可选参数；旧的 `doc/local-deploy` 实例不能直接作为空实例再次运行安装器。

如需手动安装，可按以下步骤操作：

1. 准备 Python 3.11、`uv` 和 MySQL 8.0.36+；本地实例的五个目标库必须不存在或均不含表，其他已有库不得修改。优先使用数据目录独立、私有 socket 且禁用 TCP 的实例；默认本地实例还开放 TCP 时，请先确认访问权限。**不得把已运行的旧实例或含业务数据的五库直接切换**。
2. 在仓库根目录创建全新 `bin/` 安装目录（若已有安装则跳过，不覆盖已有目录）。`bin/` 被 Git 忽略，新 clone 不包含这里的安装产物：

   ```bash
   LOCAL="$PWD/bin"
   umask 077
   mkdir -p "$LOCAL/src/plugins" "$LOCAL/data/xiuxian"
   uv venv --python 3.11 "$LOCAL/venv"
   uv pip install --python "$LOCAL/venv/bin/python" -r requirements.lock nonebot-adapter-onebot
   cp -R nonebot_plugin_xiuxian_2 "$LOCAL/src/plugins/"
   cp docker/bot.py docker/pyproject.toml "$LOCAL/"
   ```

   将仓库 `data/xiuxian/` 中需要的静态图片、字体和玩法 JSON 单独复制到 `$LOCAL/data/xiuxian/`；**不得复制** `*.db*`、`config.json`、`boss_info.json`、运行缓存或旧备份。若所需字体尚不存在，应单独补齐静态资源，不要把旧数据库随资源一起复制。
3. 仅在确认五个目标库均无表、已停机且做好必要冷备时，检查 MySQL 版本与数据目录，再按顺序导入 `docs-bk/database-info/mysql-db/` 下的 DDL。以下示例仅适用于**私有 socket 下无密码的独立试运行账号**；其他账号使用权限为 `0600` 的 MySQL 客户端选项文件，不要在命令行传密码。

   ```bash
   MYSQL_SOCKET=/绝对路径/mysql.sock
   MYSQL_USER=root
   mysql --no-defaults --protocol=socket --socket="$MYSQL_SOCKET" -u "$MYSQL_USER" \
     -N -e "SELECT @@version, @@datadir, @@skip_networking, @@lower_case_table_names; SELECT table_schema, COUNT(*) FROM information_schema.tables WHERE table_schema IN ('game_data','player_data','trade_data','impart_data','message_data') GROUP BY table_schema"
   # 人工确认数据目录确为目标实例、lower_case_table_names=1或2，且第二个查询没有返回任何表后，才导入：
   for name in 00-create-schemas 10-game_data 20-player_data 30-trade_data 40-impart_data 50-message_data 90-indexes 91-core-runtime 95-triggers; do
     mysql --no-defaults --protocol=socket --socket="$MYSQL_SOCKET" -u "$MYSQL_USER" \
       < "nonebot_plugin_xiuxian_2/infrastructure/database/schema/$name.sql" || break
   done
   ```

   任一步失败就停止并排查，不要盲目重跑索引脚本；不能把建表成功当成数据完好。首次导入共 602 张表。
4. 在 `$LOCAL/.env.dev` 配置 NoneBot，绑定本机并避开已有实例的 `8080/5888` 端口，例如：

   ```dotenv
   LOG_LEVEL=INFO
   SUPERUSERS = []
   COMMAND_START = [""]
   NICKNAME = ["修仙"]
   DEBUG = false
   HOST = 127.0.0.1
   PORT = 18080
   ```

   在 `$LOCAL/runtime.env` 配置插件进程变量（将占位值替换为**新实例**的真实绝对路径及用户）：

   ```dotenv
   XIUXIAN_DB_BACKEND=mysql
   XIUXIAN_MYSQL_USER=<本地实例用户>
   XIUXIAN_MYSQL_SOCKET=<私有目录的mysql.sock绝对路径>
   XIUXIAN_DATA_DIR=<仓库根目录的绝对路径>/bin/data/xiuxian
   XIUXIAN_WEB_STATUS=true
   XIUXIAN_WEB_PORT=15888
   XIUXIAN_AUTO_INSTALL_DEPENDENCIES=false
   XIUXIAN_AUTO_DOWNLOAD_RESOURCES=false
   XIUXIAN_STARTUP_DATABASE_MAINTENANCE=false
   ```

   `.env.dev` 供 NoneBot 读取，`runtime.env` 需要由启动 shell 导出；两者不要混用。若账号需要密码，仅在权限受限的本机进程环境中配置 `XIUXIAN_MYSQL_PASSWORD`，不要写入版本库或终端输出。将两个配置文件权限设为 `0600`。`SUPERUSERS = []` 表示管理端无法登录；要登录时需自行填写真实管理员 ID，勿使用示例值。
5. **安装、迁移、启动与本地验证均须串行**：使用项目规定的 `/tmp/nonebot-project-validation.lock` 独占锁，最多等待 600 秒；macOS 没有 `flock` 命令时使用 Python `fcntl.flock` 等价实现，启动成功后不要让长期运行的 Bot 持锁。先从 `$LOCAL` 导出运行变量，在新目录内执行迁移和健康检查：

   ```bash
   cd "$LOCAL"
   set -a
   . ./runtime.env
   set +a
   cd src/plugins
   ../../venv/bin/python -m nonebot_plugin_xiuxian_2 migrate --data-dir "$XIUXIAN_DATA_DIR"
   ../../venv/bin/python -m nonebot_plugin_xiuxian_2 health --data-dir "$XIUXIAN_DATA_DIR"
   ```

   任一步失败都应停止，不要启动服务。手动安装还必须补上安装脚本自动生成的 `$LOCAL/.env`（与 `docker/entrypoint.sh` 一致），否则 `.env.dev` 不会被读取，驱动会退化为 `~fastapi`，QQ 适配器启动时报 `does not support http client requests`：

   ```dotenv
   ENVIRONMENT=dev
   DRIVER=~fastapi+~httpx+~websockets+~aiohttp
   ```

   同时需按 `docker/pyproject.toml` 的运行时依赖安装 `websockets`（`requirements.lock` 未包含该包）。通过后返回 `$LOCAL` 以前台方式启动，并核对进程、端口和日志：

   ```bash
   cd "$LOCAL"
   ./venv/bin/python ./bot.py
   ```

   只有进程实际启动且管理端可访问后，才访问 `http://127.0.0.1:15888/`；OneBot 本地端口为 `18080`。还需确认健康检查六项 `ready`、新运行数据目录无意外 `.db` 文件，并仅在独立测试库验证读写与回滚。未完成这些检查，不应宣称部署或真实 QQ 通信成功。若要修改**已有**部署，先停机，将配置、凭据和全部数据冷备到权限受限的新目录并校验，保留旧备份。

### 安装包下载

安装器默认下载最新正式版，资产名为 `project.tar.gz`。如需固定版本，设置
`XIUXIAN_RELEASE_TAG=vX.Y.Z`。下载时会尝试测速通过的加速源（`gh-proxy.com`、
`ghfast.top`、`ghproxy.vip`、`gh-proxy.org`），校验归档后再安装；加速源不可用时回退
GitHub 直连。两种方式都失败时安装会停止，不会修改运行数据。最新正式版为 [`v1.3.28`](docs/releases/v1.3.28.md)。

## 最小配置

在 NoneBot 项目的 `.env.dev` 中配置：

```dotenv
LOG_LEVEL=INFO
SUPERUSERS = ["管理员ID"]
COMMAND_START = [""]
NICKNAME = ["修仙"]
DEBUG = false
HOST = 127.0.0.1
PORT = 8080
```

- `HOST` / `PORT` 是 NoneBot 与 OneBot WebSocket 端口。
- 修仙 Web 管理面板复用 NoneBot `HOST`，端口由 `XIUXIAN_WEB_PORT` 控制；缺失时启动自动补入默认 `5888`。
- 插件环境变量、QQ 官方机器人配置、配置优先级和高级 NoneBot 字段见 [配置文档](docs/configuration.md)。

NapCat 的 WebSocket 客户端默认连接：

```text
ws://127.0.0.1:8080/onebot/v11/ws
```

OneBot V11 access token 是可选鉴权，默认无需生成或填写。若需要启用，在 `.env.dev` 设置 `ONEBOT_V11_ACCESS_TOKEN`，并在 NapCat WebSocket 客户端配置相同值；凭据不要提交到 Git。详见 [配置文档](docs/configuration.md)。

## Web 管理面板

默认地址：

```text
http://服务器地址:5888/
```

使用 `SUPERUSERS` 中任一 ID 登录。公网开放前请配置 HTTPS、防火墙和 Host 白名单。

主要页面包括：

| 功能 | 路径 |
|:-----|:-----|
| 首页 | `/` |
| 配置管理 | `/config` |
| 消息面板 | `/messages` |
| 数据库 | `/database` |
| 定时任务 | `/scheduler` |
| 备份管理 | `/backups` |
| 日志 | `/logs` |
| 更新 | `/update` |

详见 [Web 管理面板](docs/web_panel.md)。

## 使用入口

```text
修仙帮助
修仙手册
娱乐帮助
小游戏帮助
```

高频玩法见 [常用玩法说明](docs/gameplay_notes.md)，娱乐扩展见 [娱乐功能](docs/entertainment.md)。

## 文档

### 部署与运维

| 文档 | 说明 |
|:-----|:-----|
| [安装、更新与 QQ 连接](docs/installation.md) | Linux / Docker / macOS / NapCat |
| [配置与环境变量](docs/configuration.md) | NoneBot、插件配置、环境变量与优先级 |
| [Docker](docker/README.md) | base + plugin 发布结构、安装和更新 |
| [Linux 部署与升级（MySQL）](docs/linux_mysql_deploy.md) | 源码部署、导入数据、升级备份与恢复、systemd |
| [Web 管理面板](docs/web_panel.md) | 页面、权限、安全和定时任务 |
| [链接解析](docs/media_parser.md) | 支持平台、发送策略、代理与排错 |

### 玩法与数据

| 文档 | 说明 |
|:-----|:-----|
| [常用玩法](docs/gameplay_notes.md) | 高频玩法与服主注意事项 |
| [娱乐功能](docs/entertainment.md) | 趣味接口、WebDAV、番剧、NewAPI |
| [物品 ID](docs/items.md) | 类型、ID 范围和品阶 |
| [物品系统](docs/buff.md) | 功法、神通、装备、丹药和材料 |

### 接口与运维

| 文档 | 说明 |
|:-----|:-----|
| [开发与交付](CONTRIBUTING.md) | 测试、提交边界和发布要求 |
| [插件模块索引](nonebot_plugin_xiuxian_2/README.md) | 目录职责 |
| [跨适配器兼容层](docs/adapter_compat.md) | 消息段、事件和发送门面 |
| [命令路由配置](docs/on_compat.md) | 空前缀匹配与路由开关 |
| [消息呈现](docs/message_channel.md) | Markdown、纯文本与发送回退 |
| [数据与 Web 运维](docs/database_web_governance.md) | 备份、恢复、迁移和 Web 安全 |

## 数据目录

运行数据默认位于：

```text
data/xiuxian/
```

包括 MySQL 实例连接信息（`runtime.env`）、消息记录、缓存、备份和运行期 JSON。数据库、缓存、日志、备份、Bot token、secret、用户 ID 和群 ID 均不得提交到 Git。

## 依赖与更新

启动时会按根目录 `requirements.txt` 检查缺失依赖。Linux 安装/运行默认使用
`/root/myenv`；可用 `XIUXIAN_VENV_PATH` 或安装器的 `--venv PATH` 覆盖（`--venv`
优先）。手动更新：

```bash
source "${XIUXIAN_VENV_PATH:-/root/myenv}/bin/activate"
python -m pip install -r requirements.txt
```

一键安装用户也可执行：

```text
xiu2 update-deps
```

## 鸣谢

- [NoneBot2](https://github.com/nonebot/nonebot2)
- [nonebot/adapter-qq](https://github.com/nonebot/adapter-qq)
- [nonebot_plugin_xiuxian](https://github.com/s52047qwas/nonebot_plugin_xiuxian)
- [nonebot_plugin_xiuxian_2](https://github.com/QingMuCat/nonebot_plugin_xiuxian_2)
- [nonebot_plugin_xiuxian_2_pmv](https://github.com/MyXiaoNan/nonebot_plugin_xiuxian_2_pmv)
- [yt-dlp](https://github.com/yt-dlp/yt-dlp)

## 许可证

本项目采用 [MIT License](https://choosealicense.com/licenses/mit/)。
