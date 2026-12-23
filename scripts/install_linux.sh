#!/usr/bin/env bash
# Linux deployment and upgrade on MySQL; the counterpart of install_macos.sh.
set -euo pipefail
# Everything the two platforms share; this file keeps only what is Linux-specific.
self=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)/$(basename "${BASH_SOURCE[0]}")
lock_file=/tmp/nonebot-project-validation.lock
schemas=(game_data player_data trade_data impart_data message_data)
PRUNE_DATE_ARGS=(-d "${XIUXIAN_LOG_KEEP:-5} days ago")
source "$(dirname "${BASH_SOURCE[0]}")/install_common.sh"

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


# The same lock file and wait limit as the rest of the project. Linux ships flock(1);
# where it is missing a Python parent owns the lock while the script runs.
# A Bot started by an older launcher inherited this lock and keeps it held for as
# long as it runs. With --restart the Bot has to be stopped anyway, so when the lock
# is held only by this deployment's Bot, its watchdog and their sleeps, the Bot is
# stopped before the lock is taken. Otherwise the update would wait for the very
# process it is about to stop.

# Sets CLIENT_ARGS: how mysql / mysqldump reach the instance, read from the
# runtime.env already loaded into the environment. The password travels in a
# 0600 option file (the deployment's, or CLIENT_TMPFILE when runtime.env carries
# XIUXIAN_MYSQL_PASSWORD); never on a command line.

# mysqldump of the five business schemas into $1; each file is verified before the
# next one starts, so an incomplete dump is reported instead of archived as good.

# Fixed upgrade path for an existing bin/ deployment. Nothing here starts the Bot
# unless --restart was given, which stops it first and starts it after the update.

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
  if [[ ${XIUXIAN_INSTALL_LOCKED:-} != 1 ]]; then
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
if [[ ${XIUXIAN_INSTALL_LOCKED:-} != 1 ]]; then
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
