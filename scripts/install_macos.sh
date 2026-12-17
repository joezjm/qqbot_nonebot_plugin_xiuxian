#!/usr/bin/env bash
# macOS local MySQL trial install; existing deployments upgrade with `update`.
set -euo pipefail
# Everything the two platforms share; this file keeps only what is macOS-specific.
self=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)/$(basename "${BASH_SOURCE[0]}")
lock_file=/tmp/nonebot-project-validation.lock
schemas=(game_data player_data trade_data impart_data message_data)
PRUNE_DATE_ARGS=('-v-'"${XIUXIAN_LOG_KEEP:-5}"'d')
process_cwd() { lsof -a -p "$1" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -n 1; }
source "$(dirname "${BASH_SOURCE[0]}")/install_common.sh"

usage() {
  cat <<'EOF'
用法: bash scripts/install_macos.sh [选项]            # 全新安装
      bash scripts/install_macos.sh update [选项]    # 升级已有 bin/ 部署

更新选项:
  --yes                   不询问确认（非交互时自动视为确认）
  --apply-migrations      同步后执行待处理迁移并运行健康检查
  --restart                一键：停止本部署的 Bot，更新完成后启动（原本未运行也会启动）
  --mysql-backup[=DIR]    升级前用 mysqldump 备份五个业务库。不带 DIR 时存入本次升级备份目录
                          （随升级备份保留最近 3 份）；带 DIR 时存入该目录（绝对路径）
  --no-mysql-backup       不备份 MySQL 数据
  交互式运行且未指定时，会询问是否备份以及备份到哪里；非交互且未指定时不备份。
更新流程是固定的：确认 Bot 已停止 -> 持互斥锁 -> 冷备配置/数据并校验
-> 按受 Git 跟踪的文件同步插件源码（含未提交改动）-> 同步依赖 -> 编译与逐文件比对 -> 刷新启动脚本
-> 补全核心结构（仅加法，幂等）-> 预览待执行迁移 -> 清理较早的升级备份，只保留最近 3 个。
默认不启动 Bot；带 --restart 时在锁内先停止、更新后启动（原本未运行也会启动），更新失败则保持停止。
已删除的源码文件被移入备份而非删除。
备份只含 bin/ 里 Git 管不到的内容：配置文件、data/xiuxian、被移走的旧源码，以及上次部署的提交号
和未提交改动清单。源码不复制；MySQL 数据用 --mysql-backup 单独备份。

无参数时通过 mysql_config 检测本机默认 Unix socket，以 root 账号连接，
从服务器读取数据目录；不会自动启动 MySQL。目标五库不存在时创建；
若已存在空库则复用库名并建表；存在表/历史数据时不修改并停止。
前提: macOS、Python 3.11 (uv 可安装)、uv、mysql 客户端，以及
      lower_case_table_names=1 或 2 的本机 MySQL 8.0.36+ 实例。
选项:
  --mysql-socket PATH       本机 MySQL Unix socket (默认 mysql_config --socket)
  --mysql-user USER         连接实例的账号 (默认 root)
  --mysql-datadir PATH      可选，指定后核对服务器数据目录
  --mysql-option-file PATH  可选，权限为 0600 的客户端选项文件 (例如密码)
  --port PORT               NoneBot 本机端口，默认 18080
  --web-port PORT           Web 管理端本机端口，默认 15888
  --superuser ID            可选，QQ 管理员数字 ID；不提供则不启用管理端登录
  -h, --help                显示帮助

只会新建仓库根目录 bin/，不搬运 SQLite 数据、不清空数据库、不覆盖已安装目录，
不会自动启动 Bot。安装失败时保留现场，请先排查，不要对部分完成的实例盲目重跑。
EOF
}



# A Python parent owns the validation lock while the script runs; macOS ships no flock(1).
# A Bot started by an older launcher inherited this lock and keeps it held for as
# long as it runs. With --restart the Bot has to be stopped anyway, so when the lock
# is held only by this deployment's Bot, its watchdog and their sleeps, the Bot is
# stopped before the lock is taken. Otherwise the update would wait for the very
# process it is about to stop.

# Fixed upgrade path for an existing bin/ deployment. Nothing here starts the Bot
# unless --restart was given, which stops it first and starts it after the update.

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  usage
  exit 0
fi

if [[ ${1:-} == update ]]; then
  shift
  if [[ ${XIUXIAN_INSTALL_LOCKED:-} != 1 ]]; then
    export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
    release_lock_held_by_bot "$@"
    with_validation_lock update --locked "$@"
  fi
  export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
  run_update "$@"
  # Do not fall through into the install option parser with the update's own flags.
  exit $?
fi

socket='' user=root expected_datadir='' option_file='' port=18080 web_port=15888 superuser=''
while (($#)); do
  case "$1" in
    --mysql-socket|--mysql-user|--mysql-datadir|--mysql-option-file|--port|--web-port|--superuser)
      (($# >= 2)) || fail "$1 缺少参数"
      case "$1" in
        --mysql-socket) socket=$2 ;;
        --mysql-user) user=$2 ;;
        --mysql-datadir) expected_datadir=$2 ;;
        --mysql-option-file) option_file=$2 ;;
        --port) port=$2 ;;
        --web-port) web_port=$2 ;;
        --superuser) superuser=$2 ;;
      esac
      shift 2 ;;
    *) usage >&2; fail "未知参数: $1" ;;
  esac
done

[[ $(uname -s) == Darwin ]] || fail '仅支持 macOS'
[[ $user =~ ^[a-zA-Z0-9_]+$ ]] || fail 'MySQL 用户名仅支持字母、数字与下划线'
[[ -z $superuser || $superuser =~ ^[0-9]+$ ]] || fail '管理员 ID 必须为数字'
for value in "$port" "$web_port"; do
  [[ $value =~ ^[0-9]+$ ]] || fail '端口必须是数字'
  (( 10#$value >= 1024 && 10#$value <= 65535 )) || fail '端口范围为 1024–65535'
done
(( 10#$port != 10#$web_port )) || fail 'Bot 与 Web 端口不得相同'

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
for program in python3 uv mysql git; do
  command -v "$program" >/dev/null || fail "缺少 $program"
done
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
local_dir="$repo/bin"
[[ ! -e $local_dir && ! -L $local_dir ]] || fail "安装目录已存在，不会覆盖: $local_dir"
if [[ -z $socket ]]; then
  command -v mysql_config >/dev/null || fail '自动检测需要 mysql_config，请改用 --mysql-socket 指定'
  socket=$(mysql_config --socket) || fail '无法检测默认 MySQL socket'
fi
[[ $socket == /* ]] || fail 'MySQL socket 必须使用绝对路径'
[[ -S $socket && ! -L $socket ]] || fail 'MySQL socket 不存在或是符号链接'
[[ $(stat -f %Su "$socket") == "$(id -un)" ]] || fail 'MySQL socket 必须由当前用户持有'
socket_dir=$(cd "$(dirname "$socket")" && pwd -P)
socket_mode=$(stat -f %Lp "$socket_dir")
if [[ $(stat -f %Su "$socket_dir") == "$(id -un)" ]]; then
  (( (8#$socket_mode & 077) == 0 )) || fail '私有 socket 目录不得允许其他用户访问'
else
  tmp_dir=$(cd /tmp && pwd -P)
  [[ $socket_dir == "$tmp_dir" && $(stat -f %Su "$socket_dir") == root ]] || fail 'socket 目录必须属于当前用户或系统 /tmp'
  # macOS stat %Lp 仅含低 9 位；粘滞位等特殊权限位须读取 %Mp。
  special_mode=$(stat -f %Mp "$socket_dir") || fail '无法读取 socket 目录权限'
  (( (8#$special_mode & 1) != 0 )) || fail '系统 /tmp 必须具有粘滞位'
fi
if [[ -n $expected_datadir ]]; then
  expected_datadir=$(cd "$expected_datadir" && pwd -P) || fail 'MySQL 数据目录不存在'
  [[ $(stat -f %Su "$expected_datadir") == "$(id -un)" ]] || fail 'MySQL 数据目录必须由当前用户持有'
fi
if [[ -n $option_file ]]; then
  [[ -f $option_file && ! -L $option_file ]] || fail '选项文件不存在或是符号链接'
  option_file=$(cd "$(dirname "$option_file")" && pwd -P)/$(basename "$option_file")
  option_mode=$(stat -f %Lp "$option_file")
  (( (8#$option_mode & 077) == 0 )) || fail '选项文件不得允许同组或其他用户读取'
  mysql_cli=(mysql "--defaults-extra-file=$option_file")
else
  mysql_cli=(mysql --no-defaults)
fi
mysql_cli+=(--protocol=socket "--socket=$socket" "--user=$user" --batch --skip-column-names
            --default-character-set=utf8mb4)
# 91-core-runtime.sql guards some repairs on Chinese column names; with the
# client's default charset those lookups never match and the repairs are skipped.

# A Python parent owns the lock while this script runs; macOS does not ship flock(1).
if [[ ${XIUXIAN_INSTALL_LOCKED:-} != 1 ]]; then
  args=(--mysql-socket "$socket" --mysql-user "$user" --port "$port" --web-port "$web_port")
  if [[ -n $expected_datadir ]]; then args+=(--mysql-datadir "$expected_datadir"); fi
  if [[ -n $option_file ]]; then args+=(--mysql-option-file "$option_file"); fi
  if [[ -n $superuser ]]; then args+=(--superuser "$superuser"); fi
  with_validation_lock "${args[@]}"
fi
[[ ! -e $local_dir && ! -L $local_dir ]] || fail '等待锁期间安装目录已被使用'
unset XIUXIAN_MYSQL_HOST XIUXIAN_MYSQL_PORT XIUXIAN_MYSQL_PASSWORD XIUXIAN_MYSQL_CONFIG MYSQL_PWD

meta=$("${mysql_cli[@]}" -e 'SELECT @@version, @@datadir, @@skip_networking, @@lower_case_table_names') || fail '无法查询 MySQL 实例'
IFS=$'\t' read -r version actual_datadir skip_networking lower_case_tables <<< "$meta"
[[ $version =~ ^([0-9]+)\.([0-9]+)\.([0-9]+) ]] || fail '无法解析 MySQL 版本'
(( BASH_REMATCH[1] > 8 || (BASH_REMATCH[1] == 8 && (BASH_REMATCH[2] > 0 || (BASH_REMATCH[2] == 0 && BASH_REMATCH[3] >= 36))) )) || fail '要求 MySQL 8.0.36+'
actual_datadir=$(cd "$actual_datadir" && pwd -P) || fail '服务器返回的数据目录无效'
[[ $(stat -f %Su "$actual_datadir") == "$(id -un)" ]] || fail '服务器数据目录必须由当前用户持有'
[[ -z $expected_datadir || $actual_datadir == "$expected_datadir" ]] || fail '服务器数据目录与 --mysql-datadir 不一致'
[[ $skip_networking == 1 || $skip_networking == 0 ]] || fail '服务器网络配置无法识别'
if [[ $skip_networking == 0 ]]; then
  printf '提示: 本机 MySQL 同时启用了 TCP；安装器和 Bot 仍仅经指定 Unix socket 连接。\n' >&2
fi
[[ $lower_case_tables == 1 || $lower_case_tables == 2 ]] || fail '实例需要 lower_case_table_names=1 或 2'
existing=$("${mysql_cli[@]}" -e "SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('game_data','player_data','trade_data','impart_data','message_data') ORDER BY schema_name") || fail '无法列出目标数据库'
if [[ -n $existing ]]; then
  existing_tables=$("${mysql_cli[@]}" -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema IN ('game_data','player_data','trade_data','impart_data','message_data')") || fail '无法检查目标库中的表'
  [[ $existing_tables =~ ^[0-9]+$ ]] || fail '目标库表数检查结果无效'
  [[ $existing_tables == 0 ]] || fail '目标库已有表：为避免修改已有业务数据，不会建表或运行迁移；请改用全新实例'
  incompatible=$("${mysql_cli[@]}" -e "SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('game_data','player_data','trade_data','impart_data','message_data') AND default_collation_name <> 'utf8mb4_bin'") || fail '无法核对已有目标库的排序规则'
  [[ -z $incompatible ]] || fail '已有目标库的排序规则不是 utf8mb4_bin，请使用全新实例'
  routines=$("${mysql_cli[@]}" -e "SELECT COUNT(*) FROM information_schema.routines WHERE routine_schema IN ('game_data','player_data','trade_data','impart_data','message_data')") || fail '无法核对已有目标库中的函数'
  [[ $routines == 0 ]] || fail '已有目标库包含函数或过程，不会覆盖；请使用全新实例'
  printf '检测到已有空业务库；保留这些库，仅创建缺失库及空表。\n'
fi
python3 - "$port" "$web_port" <<'PY'
import socket
import sys
for port in map(int, sys.argv[1:]):
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as exc:
            sys.exit(f"本机端口 {port} 不可用: {exc}")
PY

umask 077
mkdir -p "$local_dir/src/plugins" "$local_dir/data/xiuxian"
printf '创建独立 Python 环境: %s\n' "$local_dir"
uv venv --python 3.11 "$local_dir/venv"
UV_CACHE_DIR="$local_dir/uv-cache" uv pip install --python "$local_dir/venv/bin/python" -r "$repo/requirements.lock" nonebot-adapter-onebot websockets

# Only copy tracked source and static assets; never copy live databases or local configuration.
while IFS= read -r -d '' relative; do
  [[ -f "$repo/$relative" && ! -L "$repo/$relative" ]] || fail "源码文件无效: $relative"
  case "$relative" in
    */config.json|*/boss_info.json|*.db|*.db-*|*.db.*) continue ;;
    data/xiuxian/*)
      case "$relative" in
        *.json|*.png|*.jpg|*.jpeg|*.gif|*.webp|*.ttf|*.otf|*.txt|*.py) ;;
        *) continue ;;
      esac
      destination="$local_dir/$relative" ;;
    nonebot_plugin_xiuxian_2/*) destination="$local_dir/src/plugins/$relative" ;;
    *) fail "意外文件: $relative" ;;
  esac
  mkdir -p "$(dirname "$destination")"
  cp -p "$repo/$relative" "$destination"
done < <(git -C "$repo" ls-files --cached -z -- nonebot_plugin_xiuxian_2 data/xiuxian)
[[ -f "$local_dir/src/plugins/nonebot_plugin_xiuxian_2/__init__.py" ]] || fail '插件源码复制失败'
cp "$repo/docker/bot.py" "$repo/docker/pyproject.toml" "$local_dir/"
if [[ ! -f "$local_dir/data/xiuxian/font/SarasaMonoSC-Bold.ttf" ]]; then
  printf '提示: 仓库不包含字体资源；使用图片玩法前需单独放入 bin/data/xiuxian/font/。\n' >&2
fi

# Same runtime defaults as docker/entrypoint.sh; without them .env.dev is ignored
# and the driver falls back to ~fastapi only, which QQ Adapter cannot use.
{
  printf 'ENVIRONMENT=dev\nDRIVER=~fastapi+~httpx+~websockets+~aiohttp\n'
} > "$local_dir/.env"
{
  printf 'LOG_LEVEL=INFO\nSUPERUSERS = ['
  if [[ -n $superuser ]]; then printf '"%s"' "$superuser"; fi
  printf ']\nCOMMAND_START = [""]\nNICKNAME = ["修仙"]\nDEBUG = false\nHOST = 127.0.0.1\nPORT = %s\n' "$port"
} > "$local_dir/.env.dev"
{
  printf 'XIUXIAN_DB_BACKEND=mysql\nXIUXIAN_MYSQL_USER=%q\nXIUXIAN_MYSQL_SOCKET=%q\nXIUXIAN_DATA_DIR=%q\n' "$user" "$socket" "$local_dir/data/xiuxian"
  if [[ -n $option_file ]]; then printf 'XIUXIAN_MYSQL_CONFIG=%q\n' "$option_file"; fi
  printf 'XIUXIAN_WEB_STATUS=true\nXIUXIAN_WEB_PORT=%s\nXIUXIAN_AUTO_INSTALL_DEPENDENCIES=false\nXIUXIAN_AUTO_DOWNLOAD_RESOURCES=false\nXIUXIAN_STARTUP_DATABASE_MAINTENANCE=false\n' "$web_port"
} > "$local_dir/runtime.env"
write_start_script
chmod 600 "$local_dir/.env" "$local_dir/.env.dev" "$local_dir/runtime.env"
chmod 700 "$local_dir/start.sh"

# Dependencies may take time to install; refuse if another process populated the target schemas meanwhile.
latest=$("${mysql_cli[@]}" -e "SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('game_data','player_data','trade_data','impart_data','message_data') ORDER BY schema_name") || fail '无法重新核对目标数据库'
[[ $latest == "$existing" ]] || fail '依赖安装期间目标库状态发生变化，不执行 DDL'
latest_tables=$("${mysql_cli[@]}" -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema IN ('game_data','player_data','trade_data','impart_data','message_data')") || fail '无法重新核对目标表'
[[ $latest_tables == 0 ]] || fail '依赖安装期间目标库出现表，不执行 DDL'
for name in 00-create-schemas 10-game_data 20-player_data 30-trade_data 40-impart_data 50-message_data 90-indexes 91-core-runtime 95-triggers; do
  printf '导入 DDL: %s\n' "$name"
  "${mysql_cli[@]}" < "$repo/docs-bk/database-info/mysql-db/$name.sql"
done
table_count=$("${mysql_cli[@]}" -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema IN ('game_data','player_data','trade_data','impart_data','message_data') AND table_type = 'BASE TABLE'") || fail '无法核对新建表数'
[[ $table_count == 602 ]] || fail "DDL 表数不符(期望 602, 实际 ${table_count})，停止迁移"
printf '运行迁移及健康检查...\n'
(
  cd "$local_dir/src/plugins"
  export XIUXIAN_DB_BACKEND=mysql XIUXIAN_MYSQL_USER="$user" XIUXIAN_MYSQL_SOCKET="$socket"
  export XIUXIAN_DATA_DIR="$local_dir/data/xiuxian" XIUXIAN_WEB_STATUS=true
  export XIUXIAN_AUTO_INSTALL_DEPENDENCIES=false XIUXIAN_AUTO_DOWNLOAD_RESOURCES=false
  export XIUXIAN_STARTUP_DATABASE_MAINTENANCE=false
  if [[ -n $option_file ]]; then export XIUXIAN_MYSQL_CONFIG="$option_file"; fi
  "$local_dir/venv/bin/python" -m nonebot_plugin_xiuxian_2 migrate --data-dir "$XIUXIAN_DATA_DIR"
  "$local_dir/venv/bin/python" -m nonebot_plugin_xiuxian_2 health --data-dir "$XIUXIAN_DATA_DIR"
)
unexpected_db=$(find "$local_dir/data/xiuxian" -type f \( -name '*.db' -o -name '*.db-wal' -o -name '*.db-shm' \) -print -quit)
[[ -z $unexpected_db ]] || fail "MySQL 安装目录意外出现 SQLite 文件: $unexpected_db"
printf '安装完成（Bot 尚未启动）。启动: bash %s/start.sh   安全重启: bash %s/start.sh restart\n管理端启动后: http://127.0.0.1:%s/\n' "$local_dir" "$local_dir" "$web_port"
