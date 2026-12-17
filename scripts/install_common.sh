#!/usr/bin/env bash
# What install_linux.sh and install_macos.sh have in common: the fixed update
# path, the validation lock, the launcher (start.sh), the Bot's log watchdog and
# the optional MySQL backup. This file is sourced and never run on its own.
#
# A platform script defines these before it calls anything defined here:
#   self              path of the platform script, re-run under the lock
#   lock_file         the validation lock
#   schemas           business schemas written by the deployment
#   PRUNE_DATE_ARGS   arguments of date(1) for "N days ago"
#   process_cwd PID   working directory of a process
#   usage             platform help text

fail() { printf '安装中止: %s\n' "$*" >&2; exit 1; }

read_install_value() {
  local name=$1 label=$2 default=${3:-} value
  IFS= read -r -p "$label${default:+ [$default]}: " value || fail '输入已取消'
  printf -v "$name" '%s' "${value:-$default}"
}

write_start_script() {
cat > "$local_dir/start.sh" <<'BOT_START'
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
  cutoff=$(date __XIUXIAN_PRUNE_DATE__ +%F)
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
BOT_START
  chmod 700 "$local_dir/start.sh"
  # The one launcher line that differs by platform.
  python3 - "$local_dir/start.sh" "${PRUNE_DATE_ARGS[*]}" <<'PY'
import sys
path, args = sys.argv[1:3]
with open(path, encoding="utf-8") as stream:
    text = stream.read()
with open(path, "w", encoding="utf-8") as stream:
    stream.write(text.replace("__XIUXIAN_PRUNE_DATE__", args))
PY
}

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
    XIUXIAN_INSTALL_LOCKED=1 flock -w 600 "$lock_file" bash "$self" "$@"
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
sys.exit(subprocess.call(["bash", sys.argv[2], *sys.argv[3:]], env=dict(os.environ, XIUXIAN_INSTALL_LOCKED="1")))
' "$lock_file" "$self" "$@"
  fi
}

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
