#!/usr/bin/env bash
# Linux deployment and upgrade on MySQL; the counterpart of install_macos.sh.
set -euo pipefail

usage() {
  cat <<'EOF'
用法: bash scripts/install_linux.sh [选项]            # 全新安装
      bash scripts/install_linux.sh update [选项]    # 升级已有 bin/ 部署

更新选项:
  --yes                   不询问确认（非交互时自动视为确认）
  --apply-migrations      同步后执行待处理迁移并运行健康检查
  --restart               一键：停止本部署的 Bot，更新完成后启动（原本未运行也会启动）
  --mysql-backup[=DIR]    升级前用 mysqldump 备份五个业务库。不带 DIR 时存入本次升级备份目录
                          （随升级备份保留最近 3 份）；带 DIR 时存入该目录（绝对路径）
  --no-mysql-backup       不备份 MySQL 数据
  交互式运行且未指定时，会询问是否备份以及备份到哪里；非交互且未指定时不备份。
更新流程是固定的：确认 Bot 已停止 -> 持互斥锁 -> 冷备配置/数据并校验 -> (可选) 备份 MySQL 数据
-> 按受 Git 跟踪的文件同步插件源码（含未提交改动）-> 同步依赖 -> 编译与逐文件比对 -> 刷新启动脚本
-> 补全核心结构（仅加法，幂等）-> 预览待执行迁移 -> 清理较早的升级备份，只保留最近 3 个。
默认不启动 Bot；带 --restart 时在锁内先停止、更新后启动（原本未运行也会启动），更新失败则保持停止。
已删除的源码文件被移入备份而非删除。MySQL 备份失败时中止，此时尚未改动任何文件。

安装选项:
  --interactive            首次安装交互输入 MySQL 信息（无连接参数且有终端时默认启用）
  --non-interactive        不交互，使用参数/密码环境变量；未指定地址时探测本地 socket
  --mysql-config-file PATH 生成的 MySQL 配置保存位置，默认 bin/mysql-client.cnf；不覆盖已有文件
  --mysql-socket PATH       本机 MySQL Unix socket（非交互时默认依次探测 mysql_config、
                            /var/run/mysqld/mysqld.sock、/run/mysqld/mysqld.sock、/tmp/mysql.sock）
  --mysql-host HOST         改用 TCP 连接（远程或容器中的 MySQL）；与 --mysql-socket 互斥
  --mysql-port PORT         TCP 端口，默认 3306
  --mysql-user USER         连接实例的账号（默认 root）
  --mysql-password-env NAME 保存密码的环境变量名（默认 XIUXIAN_MYSQL_INSTALL_PASSWORD）。
                            密码写入 bin/mysql-client.cnf（权限 0600），不出现在命令行
  --mysql-option-file PATH  可选，权限为 0600 的客户端选项文件（例如密码）
  --mysql-datadir PATH      可选，指定后核对服务器数据目录
  --import-dump PATH        可选，导入已有数据：目录内含 <库名>.sql[.gz]，或单个这样的文件
  --port PORT               NoneBot 本机端口，默认 18080
  --web-port PORT           Web 管理端本机端口，默认 15888
  --superuser ID            可选，QQ 管理员数字 ID；不提供则不启用管理端登录
  --systemd                 生成 bin/xiuxian.service 单元文件（不安装、不启用）
  --no-install-deps         缺少 python3/git/mysql 客户端/uv 时只报错，不自动安装
  --allow-older-mysql       允许低于 8.0.36 的 MySQL 8.0.16+ 实例（未在该版本验证，风险自担）
  -h, --help                显示帮助

连接方式为 Unix socket 或 TCP；密码只经权限 0600 的选项文件传递。不会自动启动 MySQL。
目标五库不存在时创建；若已存在空库则复用库名并建表；存在表/历史数据时不修改并停止。
前提: Linux，以及 lower_case_table_names=1 或 2 的 MySQL 8.0.36+ 实例。
Linux 上该参数默认为 0，必须在初始化数据目录之前设为 1。
依赖 python3、git、mysql 客户端和 uv 在询问任何信息之前检查，缺少时自动安装：
mysql 客户端经系统包管理器安装（需要 root 或 sudo），只装客户端，不装 MySQL 服务端；
uv 装到当前用户目录，不需要 root：先运行官方安装脚本（限时 90 秒），未完成时改用 pip
从镜像安装，镜像可用环境变量 XIUXIAN_UV_PIP_INDEX 覆盖（默认清华 PyPI 镜像）。

全新安装的顺序: 建环境与复制源码 -> 导入 DDL（核对 602 张表）-> 导入 --import-dump 指定的数据
-> 运行迁移和健康检查。备份文件须由 mysqldump 对五个业务库逐库导出（不带 --databases）；
其中的 DROP TABLE IF EXISTS 会覆盖同名空表，因此目标库必须为空。

只会新建仓库根目录 bin/，不搬运 SQLite 数据、不清空数据库、不覆盖已安装目录，不会自动启动 Bot。
安装失败时保留现场，请先排查，不要对部分完成的实例盲目重跑。
EOF
}

fail() { printf '安装中止: %s\n' "$*" >&2; exit 1; }

read_install_value() {
  local name=$1 label=$2 default=${3:-} value
  IFS= read -r -p "$label${default:+ [$default]}: " value || fail '输入已取消'
  printf -v "$name" '%s' "${value:-$default}"
}

prompt_mysql_install() {
  local password confirmation
  printf '首次安装：请输入 MySQL 连接信息（不会安装本地 MySQL 服务端）。\n'
  if [[ -z $socket ]]; then
    read_install_value mysql_host '云 MySQL 地址（仅域名或 IP）' "$mysql_host"
    [[ -n $mysql_host ]] || fail 'MySQL 地址不能为空'
    read_install_value mysql_port 'MySQL 端口' "$mysql_port"
  fi
  read_install_value user 'MySQL 用户名' "$user"
  if [[ -z $option_file && -z "${!password_env:-}" ]]; then
    IFS= read -r -s -p 'MySQL 密码（不回显，空密码直接回车）: ' password || fail '输入已取消'
    printf '\n'
    IFS= read -r -s -p '再次输入 MySQL 密码: ' confirmation || fail '输入已取消'
    printf '\n'
    [[ $password == "$confirmation" ]] || fail '两次输入的 MySQL 密码不一致'
    printf -v "$password_env" '%s' "$password"
    export "$password_env"
  fi
  if [[ -z $option_file ]]; then
    read_install_value config_file 'MySQL 配置保存文件' "${config_file:-$local_dir/mysql-client.cnf}"
  fi
}

write_mysql_client_config() {
  XIUXIAN_INSTALL_CNF_USER="$user" XIUXIAN_INSTALL_CNF_SOCKET="$socket" \
  XIUXIAN_INSTALL_CNF_HOST="$mysql_host" XIUXIAN_INSTALL_CNF_PORT="$mysql_port" \
  python3 - "$1" <<'PY'
import os
import re
import sys


def quote(value):
    if "\n" in value or "\r" in value:
        raise SystemExit("MySQL 配置值不能包含换行符")
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def password_value(value):
    # mysql-connector keeps the password exactly as written: quotes are never
    # stripped, unlike for the other options. So the password stays unquoted,
    # which rules out the characters an option file cannot hold that way.
    if value != value.strip() or (value[:1] and value[:1] in "#;") \
            or any(char in value for char in "\"'\\") \
            or re.search(r"\s[#;]", value) or any(ord(char) < 32 for char in value):
        raise SystemExit(
            "MySQL 密码不能以空白开头或结尾，也不能包含引号、反斜杠、# 或 ;，"
            "无法保存到配置文件，请修改数据库密码后重试"
        )
    return "password=" + value


lines = ["[client]", "user=" + quote(os.environ["XIUXIAN_INSTALL_CNF_USER"]),
         password_value(os.environ.get("XIUXIAN_INSTALL_PASSWORD", ""))]
socket = os.environ["XIUXIAN_INSTALL_CNF_SOCKET"]
if socket:
    lines.append("socket=" + quote(socket))
else:
    lines += ["host=" + quote(os.environ["XIUXIAN_INSTALL_CNF_HOST"]),
              "port=" + quote(os.environ["XIUXIAN_INSTALL_CNF_PORT"])]
fd = os.open(sys.argv[1], os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW)
with os.fdopen(fd, "w", encoding="utf-8") as stream:
    os.fchmod(stream.fileno(), 0o600)
    stream.write("\n".join(lines) + "\n")
PY
}

save_mysql_client_config() {
  python3 - "$1" "$2" <<'PY'
import os
import shutil
import sys
from pathlib import Path

source, target = map(Path, sys.argv[1:3])
target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
try:
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    raise SystemExit("MySQL 配置文件已存在，不会覆盖：" + str(target))
with os.fdopen(fd, "wb") as output, source.open("rb") as input_file:
    shutil.copyfileobj(input_file, output)
PY
}

# ---- MySQL 版本：8.0.36 是建表脚本完整验证过的最低版本 ----
allow_older_mysql=0

# Compares the version captured by the last =~ match with major.minor.patch.
mysql_version_at_least() {
  local -a have=("${BASH_REMATCH[1]}" "${BASH_REMATCH[2]}" "${BASH_REMATCH[3]}") want=("$1" "$2" "$3")
  local index
  for index in 0 1 2; do
    if (( have[index] != want[index] )); then
      (( have[index] > want[index] )) && return 0
      return 1
    fi
  done
  return 0
}

require_mysql_version() {
  local version=$1
  [[ $version =~ ^([0-9]+)\.([0-9]+)\.([0-9]+) ]] || fail '无法解析 MySQL 版本'
  if mysql_version_at_least 8 0 36; then return 0; fi
  (( allow_older_mysql == 1 )) \
    || fail "要求 MySQL 8.0.36+（当前实例版本: ${version}）；确认要在更低版本上使用可加 --allow-older-mysql"
  # CHECK constraints are only enforced from 8.0.16: older engines silently ignore them.
  mysql_version_at_least 8 0 16 || fail "当前实例版本 $version 过低，无法强制安装（至少 MySQL 8.0.16）"
  printf '警告: MySQL %s 低于已验证的版本 8.0.36，建表脚本没有在这个版本上验证过，继续安装...\n' "$version" >&2
}

# ---- 安装依赖：缺失时自动安装，--no-install-deps 可关闭 ----
install_deps=1
uv_installer_url=${XIUXIAN_UV_INSTALLER_URL:-https://astral.sh/uv/install.sh}
# Seconds the official installer may take; it downloads its binary from GitHub releases.
uv_installer_timeout=90
uv_pip_index=${XIUXIAN_UV_PIP_INDEX:-https://pypi.tuna.tsinghua.edu.cn/simple}

# uv installs into the user's own bin directory; a fresh shell may not have it yet.
add_user_bin_to_path() {
  local directory
  for directory in "$HOME/.local/bin" "$HOME/.cargo/bin"; do
    [[ -d $directory && :$PATH: != *":$directory:"* ]] || continue
    PATH="$directory:$PATH"
  done
  export PATH
}

detect_package_manager() {
  local manager
  for manager in dnf yum apt-get zypper pacman; do
    if command -v "$manager" >/dev/null; then printf '%s\n' "$manager"; return 0; fi
  done
  return 1
}

# System packages need root; sudo is used only when the account is not root.
install_system_packages() {
  local manager
  local -a command_line=()
  manager=$(detect_package_manager) || fail "未找到包管理器，请手动安装: $*"
  printf '安装系统依赖: %s\n' "$*"
  case $manager in
    apt-get) command_line=(env DEBIAN_FRONTEND=noninteractive apt-get install -y "$@") ;;
    zypper) command_line=(zypper --non-interactive install "$@") ;;
    pacman) command_line=(pacman -S --noconfirm "$@") ;;
    *) command_line=("$manager" install -y "$@") ;;
  esac
  if (( EUID != 0 )); then
    command -v sudo >/dev/null || fail "安装 $* 需要 root 权限，请用 root 运行或手动安装"
    command_line=(sudo "${command_line[@]}")
  fi
  "${command_line[@]}" || fail "系统依赖安装失败: $*（请检查网络、软件源或 sudo 权限）"
}

install_uv_with_pip() {
  local -a command_line=(python3 -m pip install --user --disable-pip-version-check --no-input -q)
  python3 -m pip --version >/dev/null 2>&1 || install_system_packages python3-pip
  "${command_line[@]}" --index-url "$uv_pip_index" uv >/dev/null 2>&1 \
    || "${command_line[@]}" --break-system-packages --index-url "$uv_pip_index" uv >/dev/null 2>&1 \
    || "${command_line[@]}" --break-system-packages --index-url https://pypi.org/simple uv >/dev/null 2>&1 \
    || return 1
  add_user_bin_to_path
}

# The official installer fetches its binary from GitHub releases, which can be very
# slow or unreachable on some networks. It gets a time limit; pip is the fallback.
install_uv() {
  local installer status=1
  command -v curl >/dev/null || install_system_packages curl
  printf '安装 uv（官方安装脚本，限时 %s 秒）: %s\n' "$uv_installer_timeout" "$uv_installer_url"
  installer=$(mktemp) || fail '无法创建临时文件'
  if curl -fsSL --retry 3 --retry-delay 2 --connect-timeout 20 --max-time 60 -o "$installer" "$uv_installer_url" \
      && timeout "$uv_installer_timeout" sh "$installer"; then
    status=0
  fi
  rm -f -- "$installer"
  add_user_bin_to_path
  if (( status == 0 )) && command -v uv >/dev/null; then return 0; fi
  printf '官方安装脚本未能完成，改用 pip 安装 uv: %s\n' "$uv_pip_index"
  install_uv_with_pip || fail 'uv 安装失败，请手动安装后重试: https://docs.astral.sh/uv/getting-started/installation/'
  add_user_bin_to_path
}

# Runs before any question, so a missing tool is never found after the user typed input.
ensure_install_dependencies() {
  add_user_bin_to_path
  local program manager
  local -a missing=() packages=()
  for program in python3 git mysql uv; do
    command -v "$program" >/dev/null || missing+=("$program")
  done
  ((${#missing[@]} == 0)) && return 0
  (( install_deps == 1 )) || fail "缺少依赖: ${missing[*]}（已用 --no-install-deps 关闭自动安装）"
  printf '缺少依赖: %s，开始自动安装...\n' "${missing[*]}"
  for program in python3 git mysql; do
    [[ " ${missing[*]} " == *" $program "* ]] || continue
    if [[ $program == mysql ]] && [[ $(detect_package_manager) == apt-get ]]; then
      packages+=(default-mysql-client)
    else
      packages+=("$program")
    fi
  done
  ((${#packages[@]} == 0)) || install_system_packages "${packages[@]}"
  [[ " ${missing[*]} " == *" uv "* ]] && install_uv
  add_user_bin_to_path
  missing=()
  for program in python3 git mysql uv; do
    command -v "$program" >/dev/null || missing+=("$program")
  done
  ((${#missing[@]} == 0)) || fail "自动安装后仍缺少: ${missing[*]}，请手动安装后重试"
}

# The tools were installed before taking the lock; here a missing one is only reported.
require_install_dependencies() {
  local program
  for program in "$@"; do
    command -v "$program" >/dev/null || fail "缺少 ${program}；请先安装，或去掉 --no-install-deps 让脚本自动安装"
  done
}

# The launcher is regenerated on install and on every update, so a deployment picks up
# launcher fixes (stop/restart/status) together with the plugin code.
write_start_script() {
cat > "$local_dir/start.sh" <<'EOF'
#!/usr/bin/env bash
# Local launcher: start (default) | stop [--force] | restart [--force] | status
set -euo pipefail
cd "$(dirname "$0")"
local_dir=$(pwd -P)
stop_timeout=${XIUXIAN_STOP_TIMEOUT:-30}

fail() { printf '启动失败: %s\n' "$*" >&2; exit 1; }
usage() {
  cat <<'USAGE'
用法: bash start.sh [start]            后台启动（已在运行时拒绝重复启动），日志写入 ./log/bot-<日期>.log
      bash start.sh stop [--force]     停止本部署的 Bot（先 TERM，超时后需 --force 才 KILL）
      bash start.sh restart [--force]  安全重启：先停止，退出后再启动
      bash start.sh status             查看本部署的 Bot 是否在运行
环境变量: XIUXIAN_FOREGROUND=1   前台运行（调试用，日志只输出到终端）
          XIUXIAN_LOG_MAX_MB=20 单个日志文件上限（MB），超过后滚动为 bot-<日期>.1.log ... bot-<日期>.N.log
          XIUXIAN_LOG_KEEP=5    日志保留天数（每天最多保留同样份数的滚动文件）
          XIUXIAN_STOP_TIMEOUT=30
USAGE
}

# ---- 运行日志：bin/log/bot-<日期>.log，按天切分，单文件超限再按大小滚动 ----
# The Bot writes to a small buffer file; a watchdog moves buffered lines into the
# current day's file, so a long-running Bot still switches files at midnight.
log_dir=$local_dir/log
buffer_file=$log_dir/.bot-buffer.log
log_max_bytes=$(( ${XIUXIAN_LOG_MAX_MB:-20} * 1048576 ))
log_keep=${XIUXIAN_LOG_KEEP:-5}
(( log_keep >= 1 )) || fail "XIUXIAN_LOG_KEEP 必须大于等于 1"

file_size() { wc -c < "$1" 2>/dev/null | tr -d ' '; }
day_file() { printf '%s/bot-%s.log' "$log_dir" "$(date +%F)"; }

# Appends the not-yet-copied bytes of the buffer into today's file. The Bot holds the
# buffer inode open in append mode, so it must never be renamed or deleted here:
# the Bot would keep writing into the unlinked inode and its lines would be lost.
# Tracking the flushed size avoids both that and any rename/truncate race.
buffer_flushed=0
flush_log() {
  local size
  size=$(file_size "$buffer_file")
  if (( size < buffer_flushed )); then buffer_flushed=0; fi
  (( size > buffer_flushed )) || return 0
  tail -c +"$((buffer_flushed + 1))" "$buffer_file" >> "$(day_file)"
  buffer_flushed=$size
}

rotate_log() {
  local file i
  file=$(day_file)
  [[ -f $file && $(file_size "$file") -gt $log_max_bytes ]] || return 0
  for ((i = log_keep - 1; i >= 1; i--)); do
    if [[ -f $file.$i ]]; then mv -f "$file.$i" "$file.$((i + 1))"; fi
  done
  mv -f "$file" "$file.1"
}

# Deletes day files older than XIUXIAN_LOG_KEEP days.
prune_log() {
  local cutoff name
  cutoff=$(date -d "$log_keep days ago" +%F)
  for name in "$log_dir"/bot-????-??-??.log*; do
    if [[ -e $name && ${name##*/bot-} < "$cutoff" ]]; then rm -f "$name"; fi
  done
  return 0
}

# Internal: follows one Bot process and keeps the log files split by day and size.
watch_log() {
  local bot_pid=$1
  while kill -0 "$bot_pid" 2>/dev/null; do
    flush_log
    rotate_log
    prune_log
    sleep 1
  done
  flush_log
}

# The Bot and its watchdog outlive the installer, which holds the project's
# validation lock while it starts them. A descriptor they inherit would keep that
# lock held for as long as the Bot runs, and every later install or update would
# wait on it without output. Everything above the standard streams is closed first.
close_inherited_fds() {
  local fd entry
  for entry in /proc/self/fd/* /dev/fd/*; do
    fd=${entry##*/}
    [[ $fd =~ ^[0-9]+$ ]] && (( fd > 2 )) || continue
    eval "exec $fd>&-" 2>/dev/null || true
  done
  return 0
}

start_bot() {
  local pid i
  mkdir -p "$log_dir"
  if [[ ${XIUXIAN_FOREGROUND:-} == 1 ]]; then
    exec ./venv/bin/python ./bot.py
  fi
  printf '[%s] 启动 Bot，日志按天切分，单文件上限 %s MB，保留 %s 天\n' "$(date '+%F %T')" "$((log_max_bytes / 1048576))" "$log_keep" >> "$(day_file)"
  (
    cd "$local_dir"
    export PYTHONUNBUFFERED=1
    : > "$buffer_file"
    close_inherited_fds
    nohup ./venv/bin/python ./bot.py >> "$buffer_file" 2>&1 < /dev/null &
    printf '%s\n' "$!" > "$log_dir/bot.pid"
  )
  pid=$(< "$log_dir/bot.pid")
  # A watchdog splits the log files; it exits by itself once the Bot is gone.
  (close_inherited_fds
   nohup bash "$local_dir/start.sh" __watch "$pid" > /dev/null 2>&1 < /dev/null &)
  for ((i = 0; i < 5; i++)); do
    sleep 1
    if ! kill -0 "$pid" 2>/dev/null; then
      # Stopped on purpose by "stop"/"restart" during the startup check, not a crash.
      if grep -qx "$pid" "$log_dir/stopped.pid" 2>/dev/null; then
        printf '本部署的 Bot 已被停止 (PID %s)。\n' "$pid"
        exit 0
      fi
      flush_log
      printf '本部署的 Bot 启动后随即退出，日志末尾:\n' >&2
      tail -n 30 "$(day_file)" >&2
      exit 1
    fi
  done
  printf '本部署的 Bot 已在后台启动 (PID %s)。\n日志: %s\n查看: tail -f %s\n停止: bash start.sh stop\n' "$pid" "$(day_file)" "$(day_file)"
}

# Only Bots whose working directory is this deployment; other projects' Bots are never touched.
# Linux has /proc; lsof (which may not be installed) is the fallback.
process_cwd() {
  if [[ -r /proc/$1/cwd ]]; then readlink "/proc/$1/cwd" || true
  else lsof -a -p "$1" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p'; fi
}

bot_pids() {
  local pid cwd
  for pid in $(pgrep -f 'venv/bin/python ([.]/)?bot[.]py' || true); do
    cwd=$(process_cwd "$pid")
    if [[ $cwd == "$local_dir" ]]; then printf '%s\n' "$pid"; fi
  done
}

describe() { printf '%s\n' "$1" | sed '$!s/$/ /' | tr -d '\n'; }

stop_bots() {
  local force=$1 pids i
  pids=$(bot_pids)
  if [[ -z $pids ]]; then
    printf '本部署的 Bot 未在运行。\n'
    return 0
  fi
  printf '正在停止本部署的 Bot (PID %s)，等待其正常退出...\n' "$(describe "$pids")"
  mkdir -p "$log_dir"
  printf '%s\n' $pids > "$log_dir/stopped.pid"
  kill -TERM $pids
  for ((i = 0; i < stop_timeout; i++)); do
    pids=$(bot_pids)
    [[ -n $pids ]] || break
    sleep 1
  done
  pids=$(bot_pids)
  if [[ -n $pids ]]; then
    (( force )) || fail "Bot 在 ${stop_timeout} 秒内未退出 (PID $(describe "$pids"))，未强制终止。确认没有正在结算的任务后可执行: bash start.sh stop --force"
    printf '强制终止 (KILL) PID %s\n' "$(describe "$pids")"
    kill -KILL $pids
    for ((i = 0; i < 10; i++)); do
      pids=$(bot_pids)
      [[ -n $pids ]] || break
      sleep 1
    done
    pids=$(bot_pids)
    [[ -z $pids ]] || fail "无法终止 PID $(describe "$pids")"
  fi
  printf '本部署的 Bot 已停止。\n'
}

# Fail with the owner instead of a bind traceback when a configured port is taken.
# Probing by bind is instant; the owner lookup runs only for a taken port.
check_ports() {
  local bot_port port taken owners
  bot_port=$(sed -n 's/^PORT *= *\([0-9]\{1,\}\).*$/\1/p' .env.dev | head -n 1)
  for port in "$bot_port" $web_port; do
    [[ -n $port ]] || continue
    taken=$(./venv/bin/python - "$port" <<'PY'
import socket, sys
with socket.socket() as sock:
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(("0.0.0.0", int(sys.argv[1])))
    except OSError:
        print("1")
PY
)
    [[ $taken == 1 ]] || continue
    owners=$(ss -ltnpH "sport = :$port" 2>/dev/null | grep -oE 'pid=[0-9]+' | cut -d= -f2 | sort -u | tr '\n' ' ')
    if [[ -z $owners ]]; then owners=$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null | sort -u | tr '\n' ' '); fi
    fail "端口 $port 已被其他程序占用${owners:+ (PID ${owners% })}；请先停止它，或修改 .env.dev / runtime.env 中的端口"
  done
}

load_runtime() {
  unset MYSQL_PWD
  set -a
  source ./runtime.env
  set +a
  if [[ ${XIUXIAN_WEB_STATUS:-} == true && -n ${XIUXIAN_WEB_PORT:-} ]]; then web_port=$XIUXIAN_WEB_PORT; fi
}

action=start force=0
for arg in "$@"; do
  case "$arg" in
    start|stop|restart|status) action=$arg ;;
    --force|-f) force=1 ;;
    -h|--help) usage; exit 0 ;;
    __watch) action=__watch; break ;;
    *) usage; fail "未知参数: $arg" ;;
  esac
done
if [[ $action == __watch ]]; then
  watch_log "${2:-}"
  exit 0
fi
if [[ $action == status ]]; then
  pids=$(bot_pids)
  if [[ -n $pids ]]; then printf '本部署的 Bot 正在运行 (PID %s)。\n' "$(describe "$pids")"; else printf '本部署的 Bot 未在运行。\n'; fi
  exit 0
fi
if [[ $action != start ]]; then stop_bots "$force"; fi
if [[ $action == stop ]]; then exit 0; fi
pids=$(bot_pids)
if [[ -n $pids ]]; then
  fail "本部署的 Bot 已在运行 (PID $(describe "$pids"))，不重复启动。重启请用: bash start.sh restart"
fi
web_port=''
load_runtime
check_ports
start_bot
EOF
  chmod 700 "$local_dir/start.sh"
}

schemas=(game_data player_data trade_data impart_data message_data)
self=$(cd "$(dirname "$0")" && pwd -P)/$(basename "$0")
lock_file=/tmp/nonebot-project-validation.lock

# The same lock file and wait limit as the rest of the project. Linux ships flock(1);
# where it is missing a Python parent owns the lock while the script runs.
# A Bot started by an older launcher inherited this lock and keeps it held for as
# long as it runs. With --restart the Bot has to be stopped anyway, so when the lock
# is held only by this deployment's Bot, its watchdog and their sleeps, the Bot is
# stopped before the lock is taken. Otherwise the update would wait for the very
# process it is about to stop.
release_lock_held_by_bot() {
  [[ " $* " == *" --restart "* ]] || return 0
  local bin_dir pid cwd cmd holders
  bin_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../bin" && pwd -P) || return 0
  holders=$(lsof -t "$lock_file" 2>/dev/null) || true
  [[ -n ${holders} ]] || return 0
  for pid in ${holders}; do
    cwd=$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -n 1)
    cmd=$(ps -o args= -p "$pid" 2>/dev/null) || true
    [[ ${cwd} == "${bin_dir}" ]] || return 0
    case ${cmd} in
      *"venv/bin/python ./bot.py"*|*"start.sh __watch"*|sleep*) ;;
      *) return 0 ;;
    esac
  done
  printf '更新互斥锁正被本部署的 Bot 占着（它由旧版启动脚本启动），先停止它再更新。\n'
  bash "${bin_dir}/start.sh" stop
}

with_validation_lock() {
  if command -v flock >/dev/null; then
    flock -n "$lock_file" true 2>/dev/null ||
      printf '安装互斥锁正被其他安装、更新或测试进程占用，等待中（最多 600 秒）。\n可用 lsof %s 查看占用者。\n' "$lock_file" >&2
    XIUXIAN_LINUX_INSTALL_LOCKED=1 flock -w 600 "$lock_file" bash "$self" "$@"
  else
    exec python3 -c '
import fcntl, os, subprocess, sys, time
waited = False
with open(sys.argv[1], "a+") as lock:
    deadline = time.monotonic() + 600
    while True:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if not waited:
                print("安装互斥锁正被其他安装、更新或测试进程占用，等待中（最多 600 秒）；可用 lsof %s 查看占用者。" % sys.argv[1], file=sys.stderr, flush=True)
                waited = True
            if time.monotonic() >= deadline:
                sys.exit("等待安装互斥锁超时（600 秒）。请先用 lsof %s 查看是哪个进程占着锁。" % sys.argv[1])
            time.sleep(0.2)
sys.exit(subprocess.call(["bash", sys.argv[2], *sys.argv[3:]], env=dict(os.environ, XIUXIAN_LINUX_INSTALL_LOCKED="1")))
' "$lock_file" "$self" "$@"
  fi
}

# Sets CLIENT_ARGS: how mysql / mysqldump reach the instance, read from the
# runtime.env already loaded into the environment. The password travels in a
# 0600 option file (the deployment's, or CLIENT_TMPFILE when runtime.env carries
# XIUXIAN_MYSQL_PASSWORD); never on a command line.
build_client_args() {
  CLIENT_ARGS=() CLIENT_TMPFILE=''
  if [[ -n ${XIUXIAN_MYSQL_CONFIG:-} ]]; then
    CLIENT_ARGS=("--defaults-extra-file=$XIUXIAN_MYSQL_CONFIG")
  elif [[ -n ${XIUXIAN_MYSQL_PASSWORD:-} ]]; then
    CLIENT_TMPFILE=$(mktemp)
    chmod 600 "$CLIENT_TMPFILE"
    python3 - "$CLIENT_TMPFILE" <<'PY'
import os, sys
value = os.environ["XIUXIAN_MYSQL_PASSWORD"]
with open(sys.argv[1], "w", encoding="utf-8") as stream:
    stream.write("[client]\npassword=\"" + value.replace("\\", "\\\\").replace('"', '\\"') + "\"\n")
PY
    CLIENT_ARGS=("--defaults-extra-file=$CLIENT_TMPFILE")
  else
    CLIENT_ARGS=(--no-defaults)
  fi
  if [[ -n ${XIUXIAN_MYSQL_SOCKET:-} ]]; then
    CLIENT_ARGS+=(--protocol=socket "--socket=$XIUXIAN_MYSQL_SOCKET")
  else
    CLIENT_ARGS+=(--protocol=tcp "--host=${XIUXIAN_MYSQL_HOST:-127.0.0.1}" "--port=${XIUXIAN_MYSQL_PORT:-3306}")
  fi
  CLIENT_ARGS+=("--user=${XIUXIAN_MYSQL_USER:?runtime.env 缺少 XIUXIAN_MYSQL_USER}" --default-character-set=utf8mb4)
}

# mysqldump of the five business schemas into $1; each file is verified before the
# next one starts, so an incomplete dump is reported instead of archived as good.
backup_mysql() {
  local dest=$1 schema out
  command -v mysqldump >/dev/null || fail '缺少 mysqldump，无法备份 MySQL 数据'
  mkdir -p "$dest"
  printf '备份 MySQL 数据到 %s\n' "$dest"
  for schema in "${schemas[@]}"; do
    out="$dest/$schema.sql.gz"
    if ! mysqldump "${CLIENT_ARGS[@]}" --single-transaction --quick --no-tablespaces \
        --set-gtid-purged=OFF --routines --triggers --events --hex-blob "$schema" 2> "$out.err" | gzip > "$out"; then
      printf '%s\n' "$(head -c 400 "$out.err")" >&2
      fail "mysqldump 导出 $schema 失败: $out"
    fi
    if ! gzip -t "$out" 2>/dev/null || ! gzip -dc "$out" | tail -c 400 | grep -q 'Dump completed'; then
      fail "mysqldump 导出 $schema 的文件不完整: $out"
    fi
    printf '  %s  %s\n' "$schema" "$(du -h "$out" | cut -f1)"
  done
  (
    cd "$dest" || exit 1
    if command -v sha256sum >/dev/null; then sha256sum -- *.sql.gz > SHA256SUMS
    else shasum -a 256 -- *.sql.gz > SHA256SUMS; fi
  )
  printf 'MySQL 备份完成，校验和见 %s/SHA256SUMS\n' "$dest"
}

# Fixed upgrade path for an existing bin/ deployment. Nothing here starts the Bot
# unless --restart was given, which stops it first and starts it after the update.
run_update() {
  local assume_yes=0 apply_migrations=0 mysql_backup='' restart=0 arg
  for arg in "$@"; do
    case "$arg" in
      --locked) ;;
      --yes|-y) assume_yes=1 ;;
      --apply-migrations) apply_migrations=1 ;;
      --restart) restart=1 ;;
      --no-mysql-backup) mysql_backup=__none__ ;;
      --mysql-backup) mysql_backup=__default__ ;;
      --mysql-backup=*) mysql_backup=${arg#--mysql-backup=} ;;
      *) fail "未知更新参数: ${arg} (可用: --yes, --apply-migrations, --mysql-backup[=DIR], --no-mysql-backup, --restart)" ;;
    esac
  done
  for program in python3 uv git; do
    command -v "$program" >/dev/null || fail "缺少 $program"
  done
  local repo local_dir
  repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
  local_dir="$repo/bin"
  [[ -x $local_dir/venv/bin/python && -f $local_dir/bot.py && \
     -f $local_dir/src/plugins/nonebot_plugin_xiuxian_2/__init__.py ]] \
    || fail "未找到由安装脚本部署的 bin/，请先安装"
  # start.sh execs "./venv/bin/python ./bot.py"; identify this deployment's Bot by its
  # working directory so other projects' Bots on the same machine are not mistaken for it.
  local pid cwd
  for pid in $(pgrep -f "venv/bin/python ([.]/)?bot[.]py" || true); do
    if [[ -r /proc/$pid/cwd ]]; then cwd=$(readlink "/proc/$pid/cwd" || true)
    else cwd=$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p'); fi
    if [[ $cwd == "$local_dir" && ${restart} != 1 ]]; then
      fail 'Bot 正在运行 (PID '"$pid"')：请先执行 bash bin/start.sh stop 停止，再更新（或用 update --restart 一键停止、更新、重启）'
    fi
  done
  # --restart, all under the same validation lock: stop -> update -> start. The Bot
  # is started afterwards whether or not it was running; a stop that fails aborts
  # before anything is touched.
  if [[ ${restart} == 1 ]]; then
    bash "$local_dir/start.sh" stop || fail '未能停止本部署的 Bot，未做任何更新'
  fi
  local dirty reply choice
  dirty=$(git -C "$repo" status --porcelain -- nonebot_plugin_xiuxian_2 docker requirements.lock | wc -l | tr -d ' ')
  if (( assume_yes == 0 )) && [[ -t 0 ]]; then
    printf '将把工作区源码同步到 bin/（%s 个源码文件有未提交改动），并先冷备配置和数据。继续? [y/N] ' "$dirty"
    read -r reply
    [[ $reply == y || $reply == Y ]] || fail '已取消更新'
    if [[ -z $mysql_backup ]]; then
      printf '升级前是否用 mysqldump 备份 MySQL 数据？\n  1) 备份到本次升级备份目录（随升级备份保留最近 3 份）\n  2) 备份到指定目录\n  3) 不备份\n请选择 [1/2/3]: '
      read -r choice
      case $choice in
        1) mysql_backup=__default__ ;;
        2)
          printf '备份目录（绝对路径）: '
          read -r mysql_backup
          ;;
        3) mysql_backup=__none__ ;;
        *) fail '无效的选择' ;;
      esac
    fi
  fi
  [[ -n $mysql_backup ]] || mysql_backup=__none__
  case $mysql_backup in
    __none__|__default__) ;;
    /*) ;;
    *) fail 'MySQL 备份目录必须使用绝对路径' ;;
  esac

  # 1. Cold backup of configuration and data; verified before anything changes.
  #    Source code is not copied: Git holds it. What Git does not hold is written
  #    instead: the commit the deployment came from and which files were uncommitted.
  umask 077
  local stamp dest name
  stamp=$(date +%Y%m%d-%H%M%S)
  dest="$local_dir/backup-update-$stamp"
  mkdir -p "$dest/config" "$dest/data" "$dest/stale"
  local -a config_files=(.env .env.dev runtime.env mysql-client.cnf)
  for name in "${config_files[@]}"; do
    if [[ -f $local_dir/$name ]]; then cp -p "$local_dir/$name" "$dest/config/$name"; fi
  done
  {
    printf 'commit=%s\n' "$(git -C "$repo" rev-parse HEAD 2>/dev/null || printf 'unknown')"
    printf 'uncommitted=%s\n' "$dirty"
    git -C "$repo" -c core.quotepath=off status --porcelain -- nonebot_plugin_xiuxian_2 docker requirements.lock
  } > "$dest/deployment.txt"
  if [[ -d $local_dir/data/xiuxian ]]; then
    cp -R "$local_dir/data/xiuxian" "$dest/data/xiuxian"
    diff -r "$local_dir/data/xiuxian" "$dest/data/xiuxian" >/dev/null || fail '数据冷备校验失败'
  fi
  for name in "${config_files[@]}"; do
    if [[ -f $local_dir/$name ]]; then
      cmp -s "$local_dir/$name" "$dest/config/$name" || fail "配置冷备校验失败: $name"
    fi
  done

  (
    unset XIUXIAN_MYSQL_CONFIG
    source "$local_dir/runtime.env"
    if [[ -n ${XIUXIAN_MYSQL_CONFIG:-} ]]; then
      [[ -f $XIUXIAN_MYSQL_CONFIG ]] || fail 'runtime.env 指定的 MySQL 配置文件不存在'
      cp -p -- "$XIUXIAN_MYSQL_CONFIG" "$dest/config/mysql-client.cnf"
      cmp -s -- "$XIUXIAN_MYSQL_CONFIG" "$dest/config/mysql-client.cnf" || fail 'MySQL 配置冷备校验失败'
    fi
  ) || fail 'MySQL 配置冷备失败，尚未同步代码'

  # 1b. Optional MySQL backup. It runs before anything is changed; a failed or
  #     incomplete dump stops the update here, with nothing modified yet.
  local mysql_target=''
  if [[ $mysql_backup != __none__ ]]; then
    if [[ $mysql_backup == __default__ ]]; then mysql_target="$dest/mysql"; else mysql_target=$mysql_backup; fi
    (
      trap '[[ -z ${CLIENT_TMPFILE:-} ]] || rm -f -- "$CLIENT_TMPFILE"' EXIT
      set -a; source "$local_dir/runtime.env"; set +a
      unset MYSQL_PWD
      build_client_args
      backup_mysql "$mysql_target"
    ) || fail 'MySQL 数据备份失败，未改动任何文件；请先排查'
  fi

  # 2. Sync exactly the tracked plugin files (working tree, including uncommitted edits).
  local source_root="$repo/nonebot_plugin_xiuxian_2" target_root="$local_dir/src/plugins/nonebot_plugin_xiuxian_2"
  local rel synced copied stale=0 report
  # quotepath=off: Git would otherwise print non-ASCII paths octal-escaped and
  # quoted, which are not real paths (Chinese resource folders would never sync).
  git -C "$repo" -c core.quotepath=off ls-files -- nonebot_plugin_xiuxian_2 > "$dest/tracked.txt"
  # Only tracked files are synced below. A new file unknown to Git would be left
  # behind while the modules importing it are copied, and the plugin then fails to
  # import at startup (seen with a new adapter module that was never added).
  local untracked
  untracked=$(git -C "$repo" -c core.quotepath=off ls-files --others --exclude-standard -- nonebot_plugin_xiuxian_2 docker)
  [[ -z $untracked ]] || fail "以下文件还没有加入 git，更新后运行目录会缺少它们，插件将无法加载：
${untracked}
请先执行 git add <文件>（或提交）后重试。"
  # One pass decides what to copy: a file whose bytes already match is left alone,
  # so an update that changes little copies little. Same result as cp -p for the
  # rest (mode and mtime kept), without one process per file.
  report=$("$local_dir/venv/bin/python" - "$source_root" "$target_root" "$dest/tracked.txt" <<'PY'
import shutil, sys
from pathlib import Path

source, target, listing = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
prefix = "nonebot_plugin_xiuxian_2/"
synced = copied = 0
for raw in Path(listing).read_text(encoding="utf-8").splitlines():
    if not raw.startswith(prefix):
        continue
    src = source / raw[len(prefix):]
    if not src.is_file():
        continue
    dst = target / raw[len(prefix):]
    synced += 1
    if dst.is_file() and src.read_bytes() == dst.read_bytes():
        continue
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    copied += 1
print(synced, copied)
PY
  ) || fail '源码同步失败'
  read -r synced copied <<< "$report"
  # Tracked list was read from git; the removal below moves, never deletes.
  (cd "$target_root" && find . -name '*.py' -not -path '*/__pycache__/*' | sed 's#^\./##' | sort) > "$dest/installed.txt"
  sed 's#^nonebot_plugin_xiuxian_2/##' "$dest/tracked.txt" | sort > "$dest/wanted.txt"
  while IFS= read -r rel; do
    mkdir -p "$dest/stale/$(dirname "$rel")"
    mv "$target_root/$rel" "$dest/stale/$rel"
    stale=$((stale + 1))
  done < <(comm -23 "$dest/installed.txt" "$dest/wanted.txt")
  cp -p "$repo/docker/bot.py" "$repo/docker/pyproject.toml" "$local_dir/"

  # 3. Dependencies follow requirements.lock; this is quick when nothing changed.
  UV_CACHE_DIR="$local_dir/uv-cache" uv pip install --python "$local_dir/venv/bin/python" \
    -r "$repo/requirements.lock" websockets > "$dest/dependencies.log" 2>&1 \
    || fail "依赖同步失败，见 $dest/dependencies.log"

  # 4. Verify the deployed copy before handing it back. Every tracked file is
  #    compared byte for byte with its source; one process lists the files that differ.
  "$local_dir/venv/bin/python" -m compileall -q "$target_root" >/dev/null || fail '更新后的插件源码编译失败'
  "$local_dir/venv/bin/python" - "$source_root" "$target_root" "$dest/tracked.txt" > "$dest/mismatched.txt" <<'PY'
import sys
from pathlib import Path

source, target, listing = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
prefix = "nonebot_plugin_xiuxian_2/"
for raw in Path(listing).read_text(encoding="utf-8").splitlines():
    if raw.startswith(prefix) and (source / raw[len(prefix):]).is_file():
        src, dst = source / raw[len(prefix):], target / raw[len(prefix):]
        if not dst.is_file() or src.read_bytes() != dst.read_bytes():
            print(raw)
PY
  local mismatch
  mismatch=$(grep -c '' "$dest/mismatched.txt" || true)
  (( mismatch == 0 )) || fail "有 $mismatch 个文件同步后与源码不一致（清单见 $dest/mismatched.txt）"
  cmp -s "$repo/docker/bot.py" "$local_dir/bot.py" || fail '启动入口 bot.py 同步后不一致'

  # 4b. Core objects the plugin expects at startup (docs-bk/.../91-core-runtime.sql).
  # On MySQL a unit of work never runs DDL, so an existing deployment only gets
  # them from here. The file is additive and idempotent: existing tables, columns
  # and indexes are never changed. 91-core-runtime.sql guards some repairs on Chinese
  # column names; without the explicit utf8mb4 charset those lookups never match.
  (
    trap '[[ -z ${CLIENT_TMPFILE:-} ]] || rm -f -- "$CLIENT_TMPFILE"' EXIT
    set -a; source "$local_dir/runtime.env"; set +a
    unset MYSQL_PWD
    build_client_args
    command -v mysql >/dev/null || { printf '缺少 mysql 客户端，无法补全核心结构\n' >&2; exit 1; }
    mysql "${CLIENT_ARGS[@]}" < "$repo/docs-bk/database-info/mysql-db/91-core-runtime.sql"
  ) || fail '核心结构补全失败（只做加法，未修改已有表）；备份在 '"$dest"'，请先排查再启动'
  printf '核心结构已核对/补全（91-core-runtime.sql，幂等）。\n'

  # 4c. Refresh the launcher so stop/restart/status fixes reach existing deployments.
  write_start_script

  # 5. Show pending migrations; apply them only when asked.
  (
    cd "$local_dir/src/plugins"
    set -a; source "$local_dir/runtime.env"; set +a
    unset MYSQL_PWD
    if (( apply_migrations == 1 )); then
      "$local_dir/venv/bin/python" -W ignore -m nonebot_plugin_xiuxian_2 migrate --data-dir "$XIUXIAN_DATA_DIR"
      "$local_dir/venv/bin/python" -W ignore -m nonebot_plugin_xiuxian_2 health --data-dir "$XIUXIAN_DATA_DIR"
    else
      "$local_dir/venv/bin/python" -W ignore -m nonebot_plugin_xiuxian_2 migrate --data-dir "$XIUXIAN_DATA_DIR" --dry-run
    fi
  ) || fail "代码已更新但迁移检查失败；备份在 ${dest}，请先排查再启动"

  if [[ -n $mysql_target ]]; then printf 'MySQL 数据已备份到 %s\n' "$mysql_target"; fi
  printf '更新完成: 核对 %s 个文件, 复制 %s 个有变化的文件, 移走 %s 个已删除的源码文件, 备份 %s\n' "$synced" "$copied" "$stale" "$dest"

  # 6. Keep only the three newest update backups, this one included. Runs after
  # success only, so a failed update never removes anything. Only directories
  # named exactly like an update backup under bin/ qualify.
  local -a backups=()
  local entry removed=0
  while IFS= read -r entry; do
    if [[ ${entry##*/} =~ ^backup-update-[0-9]{8}-[0-9]{6}$ ]]; then backups+=("$entry"); fi
  done < <(find "$local_dir" -maxdepth 1 -type d -name 'backup-update-*' | sort -r)
  if ((${#backups[@]} > 3)); then
    for entry in "${backups[@]:3}"; do
      rm -rf -- "$entry"
      removed=$((removed + 1))
    done
  fi
  (( removed == 0 )) || printf '已清理 %s 个较早的升级备份，保留最近 3 个\n' "$removed"
  (( apply_migrations == 1 )) || printf '提示: 未执行待处理迁移；Bot 启动时会自动迁移，或运行 update --apply-migrations。\n'
  if [[ ${restart} == 1 ]]; then
    bash "$local_dir/start.sh" || fail '代码已更新但 Bot 启动失败；备份在 '"$dest"'，可稍后执行 bash bin/start.sh 排查启动'
  else
    printf '启动: bash %s/start.sh\n' "$local_dir"
  fi
}

if [[ ${XIUXIAN_LINUX_INSTALLER_LIBRARY_ONLY:-} == 1 ]]; then
  return 0 2>/dev/null || exit 0
fi

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  usage
  exit 0
fi

export PATH="/usr/local/mysql/bin:/usr/local/bin:/usr/bin:$PATH"
add_user_bin_to_path
if [[ ${1:-} == update ]]; then
  shift
  if [[ ${XIUXIAN_LINUX_INSTALL_LOCKED:-} != 1 ]]; then
    ensure_install_dependencies
    release_lock_held_by_bot "$@"
    with_validation_lock update --locked "$@"
    exit $?
  fi
  run_update "$@"
  # Do not fall through into the install option parser with the update's own flags.
  exit $?
fi

socket='' user=root expected_datadir='' option_file='' port=18080 web_port=15888 superuser=''
mysql_host='' mysql_port=3306 password_env=XIUXIAN_MYSQL_INSTALL_PASSWORD import_dump='' systemd=0
input_mode=auto config_file=''
while (($#)); do
  case "$1" in
    --interactive) input_mode=interactive; shift ;;
    --non-interactive) input_mode=non-interactive; shift ;;
    --no-install-deps) install_deps=0; shift ;;
    --allow-older-mysql) allow_older_mysql=1; shift ;;
    --systemd) systemd=1; shift ;;
    --mysql-socket|--mysql-user|--mysql-datadir|--mysql-option-file|--port|--web-port|--superuser|\
    --mysql-host|--mysql-port|--mysql-password-env|--import-dump|--mysql-config-file)
      (($# >= 2)) || fail "$1 缺少参数"
      case "$1" in
        --mysql-socket) socket=$2 ;;
        --mysql-user) user=$2 ;;
        --mysql-datadir) expected_datadir=$2 ;;
        --mysql-option-file) option_file=$2 ;;
        --port) port=$2 ;;
        --web-port) web_port=$2 ;;
        --superuser) superuser=$2 ;;
        --mysql-host) mysql_host=$2 ;;
        --mysql-port) mysql_port=$2 ;;
        --mysql-password-env) password_env=$2 ;;
        --mysql-config-file) config_file=$2 ;;
        --import-dump) import_dump=$2 ;;
      esac
      shift 2 ;;
    *) usage >&2; fail "未知参数: $1" ;;
  esac
done

[[ $(uname -s) == Linux ]] || fail '仅支持 Linux'
[[ $password_env =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || fail '--mysql-password-env 必须是合法的环境变量名'
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
local_dir="$repo/bin"
[[ ! -e $local_dir && ! -L $local_dir ]] || fail "安装目录已存在，不会覆盖: $local_dir"
# Before any question: a missing tool is installed here, never reported after the user typed input.
ensure_install_dependencies
if [[ $input_mode == auto && -t 0 && -z $mysql_host && -z $socket && -z $option_file ]]; then
  input_mode=interactive
fi
if [[ $input_mode == interactive ]]; then
  [[ -t 0 ]] || fail '交互安装需要终端；请直接运行脚本，或使用 --non-interactive 和连接参数'
  prompt_mysql_install
fi
[[ $user =~ ^[a-zA-Z0-9_]+$ ]] || fail 'MySQL 用户名仅支持字母、数字与下划线'
[[ -z $mysql_host || ( $mysql_host != *[[:space:]]* && $mysql_host != */* ) ]] || fail 'MySQL 地址只能填写域名或 IP，不能带 URL 或空白'
[[ -z $superuser || $superuser =~ ^[0-9]+$ ]] || fail '管理员 ID 必须为数字'
for value in "$port" "$web_port" "$mysql_port"; do
  [[ $value =~ ^[0-9]+$ ]] || fail '端口必须是数字'
  (( 10#$value >= 1024 && 10#$value <= 65535 )) || fail '端口范围为 1024–65535'
done
(( 10#$port != 10#$web_port )) || fail 'Bot 与 Web 端口不得相同'
[[ -z $socket || -z $mysql_host ]] || fail '--mysql-socket 与 --mysql-host 只能指定一个'

require_install_dependencies python3 uv mysql git
if [[ -z $mysql_host && -z $socket ]]; then
  # No socket given: the server's own default, then the usual Linux locations.
  if command -v mysql_config >/dev/null; then
    socket=$(mysql_config --socket 2>/dev/null || printf '')
  fi
  if [[ -z $socket || ! -S $socket ]]; then
    for candidate in /var/run/mysqld/mysqld.sock /run/mysqld/mysqld.sock /tmp/mysql.sock; do
      if [[ -S $candidate ]]; then socket=$candidate; break; fi
    done
  fi
  [[ -n $socket && -S $socket ]] || fail '未找到 MySQL socket，请用 --mysql-socket 指定，或用 --mysql-host 改走 TCP'
fi
if [[ -n $socket ]]; then
  [[ $socket == /* ]] || fail 'MySQL socket 必须使用绝对路径'
  [[ -S $socket ]] || fail "MySQL socket 不存在: $socket"
fi
if [[ -n $expected_datadir ]]; then
  [[ -d $expected_datadir ]] || fail 'MySQL 数据目录不存在'
  expected_datadir=$(cd "$expected_datadir" 2>/dev/null && pwd -P || printf '%s' "${expected_datadir%/}")
fi
# The password: an existing option file, or one built here from the named variable.
if [[ -n $option_file ]]; then
  [[ -z $config_file ]] || fail '--mysql-option-file 与 --mysql-config-file 不能同时指定'
  [[ -f $option_file && ! -L $option_file ]] || fail '选项文件不存在或是符号链接'
  option_file=$(cd "$(dirname "$option_file")" && pwd -P)/$(basename "$option_file")
  option_mode=$(stat -c %a "$option_file")
  (( (8#$option_mode & 077) == 0 )) || fail '选项文件不得允许同组或其他用户读取'
else
  config_file=$(python3 - "${config_file:-$local_dir/mysql-client.cnf}" <<'PY'
import os
import sys
path = sys.argv[1]
if "\n" in path or "\r" in path:
    raise SystemExit("MySQL 配置路径不能包含换行符")
print(os.path.abspath(os.path.expanduser(path)))
PY
  )
  [[ ! -e $config_file && ! -L $config_file ]] || fail "MySQL 配置文件已存在，不会覆盖: $config_file"
  case "$config_file" in
    "$local_dir"|"$local_dir/.env"|"$local_dir/.env.dev"|"$local_dir/runtime.env"|\
    "$local_dir/start.sh"|"$local_dir/bot.py"|"$local_dir/pyproject.toml"|"$local_dir/xiuxian.service"|\
    "$local_dir/venv"|"$local_dir/venv/"*|"$local_dir/src"|"$local_dir/src/"*|\
    "$local_dir/data"|"$local_dir/data/"*|"$local_dir/log"|"$local_dir/log/"*)
      fail 'MySQL 配置文件不能使用程序入口、运行配置或数据目录的路径' ;;
  esac
  if [[ -n "${!password_env:-}" ]]; then export "$password_env"; fi
fi

# Linux has no macOS ownership rules: the server runs under its own service account.
# The installing account only needs to reach the socket and to be a MySQL account.
if [[ ${XIUXIAN_LINUX_INSTALL_LOCKED:-} != 1 ]]; then
  args=(--non-interactive --mysql-user "$user" --port "$port" --web-port "$web_port" --mysql-password-env "$password_env")
  # Every option that matters after the lock must be forwarded: the re-entry is a new run.
  (( allow_older_mysql == 0 )) || args+=(--allow-older-mysql)
  if [[ -n $config_file ]]; then args+=(--mysql-config-file "$config_file"); fi
  if [[ -n $mysql_host ]]; then args+=(--mysql-host "$mysql_host" --mysql-port "$mysql_port")
  else args+=(--mysql-socket "$socket"); fi
  if [[ -n $expected_datadir ]]; then args+=(--mysql-datadir "$expected_datadir"); fi
  if [[ -n $option_file ]]; then args+=(--mysql-option-file "$option_file"); fi
  if [[ -n $superuser ]]; then args+=(--superuser "$superuser"); fi
  if [[ -n $import_dump ]]; then args+=(--import-dump "$import_dump"); fi
  (( systemd == 1 )) && args+=(--systemd)
  with_validation_lock "${args[@]}"
  exit $?
fi
[[ ! -e $local_dir && ! -L $local_dir ]] || fail '等待锁期间安装目录已被使用'
export XIUXIAN_INSTALL_PASSWORD="${!password_env:-}"
unset XIUXIAN_MYSQL_HOST XIUXIAN_MYSQL_PORT XIUXIAN_MYSQL_PASSWORD XIUXIAN_MYSQL_CONFIG MYSQL_PWD

# CLIENT_ARGS: the mysql client arguments for this run; the password stays in an option file.
tmp_cnf=''
client_args() {
  if [[ -n $option_file ]]; then
    CLIENT_ARGS=("--defaults-extra-file=$option_file")
  else
    tmp_cnf=$(mktemp)
    write_mysql_client_config "$tmp_cnf"
    CLIENT_ARGS=("--defaults-extra-file=$tmp_cnf")
  fi
  if [[ -n $mysql_host ]]; then
    CLIENT_ARGS+=(--protocol=tcp "--host=$mysql_host" "--port=$mysql_port")
  else
    CLIENT_ARGS+=(--protocol=socket "--socket=$socket")
  fi
  CLIENT_ARGS+=("--user=$user" --batch --skip-column-names --default-character-set=utf8mb4)
}
trap '[[ -z $tmp_cnf ]] || rm -f -- "$tmp_cnf"' EXIT
client_args

meta=$(mysql "${CLIENT_ARGS[@]}" -e 'SELECT @@version, @@datadir, @@lower_case_table_names') || fail '无法连接 MySQL 实例或查询版本'
IFS=$'\t' read -r version actual_datadir lower_case_tables <<< "$meta"
[[ $version =~ ^([0-9]+)\.([0-9]+)\.([0-9]+) ]] || fail '无法解析 MySQL 版本'
require_mysql_version "$version"

if [[ -n $expected_datadir && ${actual_datadir%/} != "${expected_datadir%/}" ]]; then
  fail "服务器数据目录 ($actual_datadir) 与 --mysql-datadir 不一致"
fi
[[ $lower_case_tables == 1 || $lower_case_tables == 2 ]] || fail '实例需要 lower_case_table_names=1 或 2；该参数只能在初始化数据目录之前设置，请对全新实例设置后重试'
existing=$(mysql "${CLIENT_ARGS[@]}" -e "SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('game_data','player_data','trade_data','impart_data','message_data') ORDER BY schema_name") || fail '无法列出目标数据库'
if [[ -n $existing ]]; then
  existing_tables=$(mysql "${CLIENT_ARGS[@]}" -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema IN ('game_data','player_data','trade_data','impart_data','message_data')") || fail '无法检查目标库中的表'
  [[ $existing_tables =~ ^[0-9]+$ ]] || fail '目标库表数检查结果无效'
  [[ $existing_tables == 0 ]] || fail '目标库已有表：为避免修改已有业务数据，不会建表或运行迁移；请改用全新实例'
  incompatible=$(mysql "${CLIENT_ARGS[@]}" -e "SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('game_data','player_data','trade_data','impart_data','message_data') AND default_collation_name <> 'utf8mb4_bin'") || fail '无法核对已有目标库的排序规则'
  [[ -z $incompatible ]] || fail '已有目标库的排序规则不是 utf8mb4_bin，请使用全新实例'
  routines=$(mysql "${CLIENT_ARGS[@]}" -e "SELECT COUNT(*) FROM information_schema.routines WHERE routine_schema IN ('game_data','player_data','trade_data','impart_data','message_data')") || fail '无法核对已有目标库中的函数'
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

# The deployment's own option file: the Bot, the launcher and later updates all
# read the password from here (runtime.env points to it with XIUXIAN_MYSQL_CONFIG).
config_line=''
if [[ -n $option_file ]]; then
  config_line="XIUXIAN_MYSQL_CONFIG=$(printf '%q' "$option_file")"
else
  save_mysql_client_config "$tmp_cnf" "$config_file"
  config_line="XIUXIAN_MYSQL_CONFIG=$(printf '%q' "$config_file")"
  printf 'MySQL 连接信息已保存: %s（权限 0600）\n' "$config_file"
fi
unset XIUXIAN_INSTALL_PASSWORD
{
  printf 'XIUXIAN_DB_BACKEND=mysql\nXIUXIAN_MYSQL_USER=%q\nXIUXIAN_DATA_DIR=%q\n' "$user" "$local_dir/data/xiuxian"
  if [[ -n $mysql_host ]]; then
    printf 'XIUXIAN_MYSQL_HOST=%q\nXIUXIAN_MYSQL_PORT=%s\n' "$mysql_host" "$mysql_port"
  else
    printf 'XIUXIAN_MYSQL_SOCKET=%q\n' "$socket"
  fi
  if [[ -n $config_line ]]; then printf '%s\n' "$config_line"; fi
  printf 'XIUXIAN_WEB_STATUS=true\nXIUXIAN_WEB_PORT=%s\nXIUXIAN_AUTO_INSTALL_DEPENDENCIES=false\nXIUXIAN_AUTO_DOWNLOAD_RESOURCES=false\nXIUXIAN_STARTUP_DATABASE_MAINTENANCE=false\n' "$web_port"
} > "$local_dir/runtime.env"
write_start_script
chmod 600 "$local_dir/.env" "$local_dir/.env.dev" "$local_dir/runtime.env"
chmod 700 "$local_dir/start.sh"

# Dependencies may take time to install; refuse if another process populated the target schemas meanwhile.
latest=$(mysql "${CLIENT_ARGS[@]}" -e "SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('game_data','player_data','trade_data','impart_data','message_data') ORDER BY schema_name") || fail '无法重新核对目标数据库'
[[ $latest == "$existing" ]] || fail '依赖安装期间目标库状态发生变化，不执行 DDL'
latest_tables=$(mysql "${CLIENT_ARGS[@]}" -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema IN ('game_data','player_data','trade_data','impart_data','message_data')") || fail '无法重新核对目标表'
[[ $latest_tables == 0 ]] || fail '依赖安装期间目标库出现表，不执行 DDL'
for name in 00-create-schemas 10-game_data 20-player_data 30-trade_data 40-impart_data 50-message_data 90-indexes 91-core-runtime 95-triggers; do
  printf '导入 DDL: %s\n' "$name"
  mysql "${CLIENT_ARGS[@]}" < "$repo/docs-bk/database-info/mysql-db/$name.sql"
done
table_count=$(mysql "${CLIENT_ARGS[@]}" -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema IN ('game_data','player_data','trade_data','impart_data','message_data') AND table_type = 'BASE TABLE'") || fail '无法核对新建表数'
[[ $table_count == 602 ]] || fail "DDL 表数不符(期望 602, 实际 ${table_count})，停止迁移"

# Existing data: one mysqldump file per business schema, plain or gzipped. The
# target schemas were created a moment ago and are empty, so the DROP TABLE
# statements a dump carries only replace those empty tables.
if [[ -n $import_dump ]]; then
  [[ -d $import_dump || -f $import_dump ]] || fail "--import-dump 不存在: $import_dump"
  imported=0
  for schema in "${schemas[@]}"; do
    file=''
    if [[ -d $import_dump ]]; then
      for candidate in "$import_dump/$schema.sql" "$import_dump/$schema.sql.gz"; do
        if [[ -f $candidate ]]; then file=$candidate; break; fi
      done
    elif [[ ${import_dump##*/} =~ ^$schema\.sql(\.gz)?$ ]]; then
      file=$import_dump
    fi
    [[ -n $file ]] || continue
    [[ -f $file && ! -L $file ]] || fail "备份文件无效: $file"
    printf '导入数据: %s\n' "$schema"
    case $file in
      *.gz) gunzip -c "$file" | mysql "${CLIENT_ARGS[@]}" "$schema" ;;
      *) mysql "${CLIENT_ARGS[@]}" "$schema" < "$file" ;;
    esac
    imported=$((imported + 1))
  done
  (( imported > 0 )) || fail "--import-dump 中没有找到五个业务库的备份文件（<库名>.sql 或 <库名>.sql.gz）"
  printf '已导入 %s 个库的数据。\n' "$imported"
fi

printf '运行迁移及健康检查...\n'
(
  cd "$local_dir/src/plugins"
  set -a; source "$local_dir/runtime.env"; set +a
  unset MYSQL_PWD
  export XIUXIAN_WEB_STATUS=true XIUXIAN_AUTO_INSTALL_DEPENDENCIES=false XIUXIAN_AUTO_DOWNLOAD_RESOURCES=false
  export XIUXIAN_STARTUP_DATABASE_MAINTENANCE=false
  "$local_dir/venv/bin/python" -m nonebot_plugin_xiuxian_2 migrate --data-dir "$XIUXIAN_DATA_DIR"
  "$local_dir/venv/bin/python" -m nonebot_plugin_xiuxian_2 health --data-dir "$XIUXIAN_DATA_DIR"
)
unexpected_db=$(find "$local_dir/data/xiuxian" -type f \( -name '*.db' -o -name '*.db-wal' -o -name '*.db-shm' \) -print -quit)
[[ -z $unexpected_db ]] || fail "MySQL 安装目录意外出现 SQLite 文件: $unexpected_db"

# A systemd unit is written next to the deployment and not installed: where it
# belongs (system or user) is the operator's choice.
if (( systemd == 1 )); then
  unit_file=$local_dir/xiuxian.service
  printf '[Unit]\nDescription=Xiuxian QQ Bot\nAfter=network-online.target\nWants=network-online.target\n\n[Service]\nType=simple\nWorkingDirectory=%s\nExecStart=%s/venv/bin/python %s/bot.py\nRestart=on-failure\nRestartSec=5\nTimeoutStopSec=60\nKillSignal=SIGTERM\n\n[Install]\nWantedBy=multi-user.target\n' \
    "$local_dir" "$local_dir" "$local_dir" > "$unit_file"
  chmod 644 "$unit_file"
fi

printf '安装完成（Bot 尚未启动）。启动: bash %s/start.sh   安全重启: bash %s/start.sh restart\n管理端启动后: http://127.0.0.1:%s/\n' "$local_dir" "$local_dir" "$web_port"
if (( systemd == 1 )); then
  printf 'systemd 单元文件: %s（未安装）。以 root 运行时:\n  cp %s /etc/systemd/system/ && systemctl daemon-reload && systemctl enable --now xiuxian\n' "$unit_file" "$unit_file"
fi
