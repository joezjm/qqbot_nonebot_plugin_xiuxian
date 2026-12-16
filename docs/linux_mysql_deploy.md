# Linux 部署与升级（MySQL）

`scripts/install_linux.sh` 是 `scripts/install_macos.sh` 的 Linux 对应版本，流程和保护措施一致，只在系统差异处做了调整。MySQL 是唯一的存储后端，没有 SQLite 回退。

本文只覆盖 `bin/` 目录部署。Docker 部署见 `docker/`。

## 前提条件

| 项 | 要求 |
|---|---|
| 系统 | Linux |
| MySQL | 8.0.36 及以上，并且 `lower_case_table_names` 为 1 或 2 |
| 客户端 | `mysql`、`mysqldump`、`git`、`uv`、Python 3.11（`uv` 可代为安装） |

`lower_case_table_names` 在 Linux 上默认是 0，而且只能在初始化数据目录之前设置。对全新实例，在首次启动前写入配置文件：

```ini
[mysqld]
lower-case-table-names=1
```

如果实例已经初始化过，这个值改不了，只能换一个全新实例。安装脚本会检查该值，不满足时停止，不会修改已有数据。

## 全新安装

只会在仓库根目录新建 `bin/`。如果 `bin/` 已存在，脚本直接停止，不会覆盖。

用 Unix socket 连接（本机 MySQL）：

```bash
bash scripts/install_linux.sh --mysql-socket /var/run/mysqld/mysqld.sock --mysql-user root
```

不给 `--mysql-socket` 时，依次探测 `mysql_config` 的返回值和 `/var/run/mysqld/mysqld.sock`、`/run/mysqld/mysqld.sock`、`/tmp/mysql.sock`。

用 TCP 连接（远程或容器里的 MySQL）：

```bash
bash scripts/install_linux.sh --mysql-host 127.0.0.1 --mysql-port 3306 --mysql-user root
```

带密码时，把密码放进一个环境变量，不要写在命令行里：

```bash
read -rs XIUXIAN_MYSQL_INSTALL_PASSWORD
export XIUXIAN_MYSQL_INSTALL_PASSWORD
bash scripts/install_linux.sh --mysql-user root --mysql-password-env XIUXIAN_MYSQL_INSTALL_PASSWORD
unset XIUXIAN_MYSQL_INSTALL_PASSWORD
```

密码会写入 `bin/mysql-client.cnf`，权限为 0600，`runtime.env` 通过 `XIUXIAN_MYSQL_CONFIG` 指向它。也可以用 `--mysql-option-file` 指定一个已有的选项文件，同样要求权限不允许同组或其他用户读取。

### 安装做了什么

1. 核对 MySQL 版本、数据目录和 `lower_case_table_names`。
2. 检查五个业务库：都不存在时创建；已存在且为空（没有表、没有函数，排序规则是 `utf8mb4_bin`）时复用；已经有表时停止，不修改。
3. 创建 `bin/venv`，安装 `requirements.lock` 里的依赖。
4. 复制受 Git 跟踪的源码和静态资源，不复制运行数据。
5. 写出 `.env`、`.env.dev`、`runtime.env` 和 `start.sh`。
6. 导入 9 个建库文件，核对表数是 602。
7. 导入 `--import-dump` 指定的数据（如果给了）。
8. 运行迁移和健康检查。

安装完成后 Bot 不会自动启动。

### 部署时导入已有数据

把旧部署的数据带到新机器分两步。

在旧机器上导出五个业务库，逐库一个文件：

```bash
mkdir -p ~/xiuxian-export && cd ~/xiuxian-export
for s in game_data player_data trade_data impart_data message_data; do
  mysqldump --single-transaction --routines --triggers --events --hex-blob \
    -u 用户 -p "$s" | gzip > "$s.sql.gz"
done
```

不要加 `--databases`，否则导出文件里会带 `CREATE DATABASE`，和安装脚本的建库步骤冲突。

在新机器上安装时导入：

```bash
bash scripts/install_linux.sh --mysql-socket /var/run/mysqld/mysqld.sock \
  --import-dump ~/xiuxian-export
```

`--import-dump` 接受一个目录（里面是 `<库名>.sql` 或 `<库名>.sql.gz`），或者单个这样的文件。没有提供的库保持为空。导出文件里的 `DROP TABLE IF EXISTS` 只会覆盖刚建好的空表，因为导入发生在建库之后、迁移之前。

导入之后仍会运行迁移和健康检查。如果导入的数据和当前代码的结构不一致，健康检查会报出来。

仓库里没有把旧 SQLite 数据导入 MySQL 的工具，所以这里只支持导入 MySQL 的导出文件。

## 启动与停止

```bash
bash bin/start.sh start     # 后台启动
bash bin/start.sh status
bash bin/start.sh stop      # 先发 TERM，超时后需要 --force 才会 KILL
bash bin/start.sh restart
```

日志在 `bin/log/bot-<日期>.log`。启动脚本只操作工作目录是本部署的 Bot 进程，同一台机器上其他项目的 Bot 不受影响。

### systemd

加 `--systemd` 会生成 `bin/xiuxian.service`，脚本不会安装或启用它：

```bash
cp bin/xiuxian.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now xiuxian
```

## 升级

升级前必须先停 Bot，脚本发现 Bot 在运行会拒绝执行：

```bash
bash bin/start.sh stop
bash scripts/install_linux.sh update
```

升级的顺序是固定的：

1. 确认 Bot 已停止，获取互斥锁。
2. 冷备 `.env`、`.env.dev`、`runtime.env` 和 `bin/data/xiuxian`，并逐个校验。
3. 备份 MySQL 数据（可选，见下一节）。
4. 按受 Git 跟踪的文件同步源码，包括未提交的改动。已删除的源码文件移入备份，不直接删除。
5. 同步依赖，编译，逐文件比对。
6. 刷新 `start.sh`，补全核心结构（只做加法，幂等）。
7. 预览待处理的迁移。
8. 成功后清理升级备份，只保留最近 3 个。

升级不会启动 Bot，默认也不执行待处理的迁移。加上 `--apply-migrations` 会执行迁移并运行健康检查。

### 升级时的 MySQL 备份

这是和 macOS 版的主要差别：macOS 版不备份 MySQL 数据，Linux 版可以选择备份。

交互式运行时，脚本会问三个选项：

| 选项 | 备份到哪里 | 说明 |
|---|---|---|
| 1 | `bin/backup-update-<时间>/mysql/` | 跟随升级备份，只保留最近 3 份 |
| 2 | 指定的目录（绝对路径） | 不受“保留 3 份”的限制，可以放到另一块盘上 |
| 3 | 不备份 | |

非交互运行时默认不备份。用参数明确指定：

```bash
bash scripts/install_linux.sh update --yes --mysql-backup
bash scripts/install_linux.sh update --yes --mysql-backup=/data/backups/xiuxian
bash scripts/install_linux.sh update --yes --no-mysql-backup
bash scripts/install_linux.sh update --yes --no-mysql-backup --restart   # 一键：停止 Bot -> 更新 -> 重新启动
```

备份用 `mysqldump` 导出五个业务库，包含存储例程、触发器和事件。每个文件导出后立即验证完整性，再导出下一个。全部导出完成后生成 `SHA256SUMS`。

备份发生在任何文件被改动之前。如果备份失败，升级直接中止，此时什么都没有改。

`--yes` 会跳过所有询问，包括是否备份的询问。

### 从备份恢复

恢复会覆盖对应库里同名表的数据。恢复前先停 Bot，并对当前状态再做一次备份。

```bash
cd <备份目录> && sha256sum -c SHA256SUMS
for s in game_data player_data trade_data impart_data message_data; do
  gunzip -c "$s.sql.gz" | mysql -u 用户 -p "$s"
done
```

导入文件里带 `DROP TABLE IF EXISTS`，同名表的结构和数据会被替换成备份时的样子。

## 配置文件的位置

本地配置都在 `bin/` 下，整个目录被 Git 忽略，不会进入版本库：

| 文件 | 内容 |
|---|---|
| `bin/runtime.env` | MySQL 连接方式、账号、数据目录、各功能开关 |
| `bin/mysql-client.cnf` | MySQL 密码，权限 0600 |
| `bin/.env`、`bin/.env.dev` | 驱动、端口、管理员、昵称 |
| `bin/data/xiuxian/` | 游戏配置和运行数据 |

仓库里只有样例：`docker/env.example`、`docker/env.dev.example`。

## 和 macOS 版的差异

| 项 | macOS | Linux |
|---|---|---|
| MySQL 连接 | 只有 Unix socket | Unix socket 或 TCP |
| MySQL 密码 | 只能自带选项文件 | 可由环境变量生成 `bin/mysql-client.cnf` |
| 升级时备份 MySQL 数据 | 不支持 | 支持，三种选择 |
| 部署时导入数据 | 不支持 | `--import-dump` |
| socket 和数据目录归属 | 必须归当前用户 | 不要求，服务账号运行即可 |
| 进程识别 | `lsof` | `/proc`，`lsof` 为后备 |
| 进程管理 | `start.sh` | `start.sh`，可选生成 systemd 单元 |

## 验证情况

这个脚本在 macOS 上编写，没有在真实 Linux 环境里完整跑过安装和升级。

已经验证的部分：

- 主脚本和内嵌的 `start.sh` 通过 `bash -n` 语法检查。
- 帮助输出、未知参数拒绝、`update` 的参数解析和停机检查。
- 备份函数对本机真实库做过只读导出：五个库全部成功，校验和一致，表数与库里一致。
- 脚本引用的 9 个建库文件都受 Git 管理，新机器克隆后不缺文件。

没有验证的部分：

- 在 Linux 上的全新安装，包括建库、导入 DDL 和 `--import-dump` 导入数据。
- `flock` 持锁路径。本机没有 `flock`，验证的是 Python 后备路径。
- `stat -c`、`date -d`、`/proc`、`ss` 这些 Linux 命令的实际输出。
- systemd 单元文件是否能让服务正常启动。
- 通过 TCP 加密码连接 MySQL。
