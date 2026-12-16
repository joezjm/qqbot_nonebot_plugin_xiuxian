#!/usr/bin/env bash
# macOS local MySQL trial install; existing deployments upgrade with `update`.
set -euo pipefail

usage() {
  cat <<'EOF'
用法: bash scripts/install_macos.sh [选项]            # 全新安装
      bash scripts/install_macos.sh update [选项]    # 升级已有 bin/ 部署

更新选项:
  --yes                   不询问确认（非交互时自动视为确认）
  --apply-migrations      同步后执行待处理迁移并运行健康检查
  --restart                一键：停止本部署的 Bot，更新完成后启动（原本未运行也会启动）
更新流程是固定的：确认 Bot 已停止 -> 持互斥锁 -> 冷备配置/数据并校验
-> 按受 Git 跟踪的文件同步插件源码（含未提交改动）-> 同步依赖 -> 编译与逐文件比对 -> 刷新启动脚本
-> 补全核心结构（仅加法，幂等）-> 预览待执行迁移 -> 清理较早的升级备份，只保留最近 3 个。
默认不启动 Bot；带 --restart 时在锁内先停止、更新后启动（原本未运行也会启动），更新失败则保持停止。
已删除的源码文件被移入备份而非删除。
备份只含 bin/ 里 Git 管不到的内容：配置文件、data/xiuxian、被移走的旧源码，以及上次部署的提交号
和未提交改动清单。源码不复制；MySQL 中的数据不在备份范围内，需要单独用 mysqldump 备份。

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

fail() { printf '安装中止: %s\n' "$*" >&2; exit 1; }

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
  cutoff=$(date -v-"$log_keep"d +%F)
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
bot_pids() {
  local pid cwd
  for pid in $(pgrep -f 'venv/bin/python ([.]/)?bot[.]py' || true); do
    cwd=$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p')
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
# Probing by bind is instant; lsof (slow on macOS) runs only for a taken port.
check_ports() {
  local bot_port port taken pids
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
    pids=$( { lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null || true; } | sort -u | tr '\n' ' ')
    fail "端口 $port 已被其他程序占用${pids:+ (PID ${pids% })}；请先停止它，或修改 .env.dev / runtime.env 中的端口"
  done
}

load_runtime() {
  unset XIUXIAN_MYSQL_HOST XIUXIAN_MYSQL_PORT XIUXIAN_MYSQL_PASSWORD XIUXIAN_MYSQL_CONFIG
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


# A Python parent owns the validation lock while the script runs; macOS ships no flock(1).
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
  exec python3 -c '
import fcntl, os, subprocess, sys, time
waited = False
with open("/tmp/nonebot-project-validation.lock", "a+") as lock:
    deadline = time.monotonic() + 600
    while True:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if not waited:
                print("安装互斥锁正被其他安装、更新或测试进程占用，等待中（最多 600 秒）；可用 lsof /tmp/nonebot-project-validation.lock 查看占用者。", file=sys.stderr, flush=True)
                waited = True
            if time.monotonic() >= deadline:
                sys.exit("等待安装互斥锁超时（600 秒）。请先用 lsof /tmp/nonebot-project-validation.lock 查看是哪个进程占着锁。")
            time.sleep(0.2)
    env = dict(os.environ, XIUXIAN_MAC_INSTALL_LOCKED="1")
    sys.exit(subprocess.call(["bash", *sys.argv[1:]], env=env))
' "$@"
}

# Fixed upgrade path for an existing bin/ deployment. Nothing here starts the Bot
# unless --restart was given, which stops it first and starts it after the update.
run_update() {
  local assume_yes=0 apply_migrations=0 restart=0 arg
  for arg in "$@"; do
    case "$arg" in
      --locked) ;;
      --yes|-y) assume_yes=1 ;;
      --apply-migrations) apply_migrations=1 ;;
      --restart) restart=1 ;;
      *) fail "未知更新参数: ${arg} (可用: --yes, --apply-migrations, --restart)" ;;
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
  local pid
  for pid in $(pgrep -f "venv/bin/python ([.]/)?bot[.]py" || true); do
    if [[ $(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p') == "$local_dir" ]]; then
      (( restart )) || fail 'Bot 正在运行 (PID '"$pid"')：请先执行 bash bin/start.sh stop 停止，再更新（或用 update --restart 一键停止、更新、重启）'
    fi
  done
  # --restart, all under the same validation lock: stop -> update -> start. The Bot
  # is started afterwards whether or not it was running; a stop that fails aborts
  # before anything is touched.
  if (( restart )); then
    bash "$local_dir/start.sh" stop || fail '未能停止本部署的 Bot，未做任何更新'
  fi
  local dirty
  dirty=$(git -C "$repo" status --porcelain -- nonebot_plugin_xiuxian_2 docker requirements.lock | wc -l | tr -d ' ')
  if (( assume_yes == 0 )) && [[ -t 0 ]]; then
    printf '将把工作区源码同步到 bin/（%s 个源码文件有未提交改动），并先冷备配置和数据。继续? [y/N] ' "$dirty"
    local reply
    read -r reply
    [[ $reply == y || $reply == Y ]] || fail '已取消更新'
  fi

  # 1. Cold backup of configuration and data; verified before anything changes.
  #    Source code is not copied: Git holds it. What Git does not hold is written
  #    instead: the commit the deployment came from and which files were uncommitted.
  umask 077
  local stamp dest name
  stamp=$(date +%Y%m%d-%H%M%S)
  dest="$local_dir/backup-update-$stamp"
  mkdir -p "$dest/config" "$dest/data" "$dest/stale"
  local -a config_files=(.env .env.dev runtime.env)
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

  # 2. Sync exactly the tracked plugin files (working tree, including uncommitted edits).
  local source_root="$repo/nonebot_plugin_xiuxian_2" target_root="$local_dir/src/plugins/nonebot_plugin_xiuxian_2"
  local rel sub synced=0 stale=0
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
  local report copied
  report=$("$local_dir/venv/bin/python" - "$source_root" "$target_root" "$dest/tracked.txt" <<'PY'
import shutil, sys
from pathlib import Path

source, target, listing = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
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
  #    compared byte for byte with its source, exactly as the former per-file
  #    cmp loop did; one process lists the files that differ.
  "$local_dir/venv/bin/python" -m compileall -q "$target_root" >/dev/null || fail '更新后的插件源码编译失败'
  "$local_dir/venv/bin/python" - "$source_root" "$target_root" "$dest/tracked.txt" > "$dest/mismatched.txt" <<'PY'
import sys
from pathlib import Path

source, target, listing = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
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
  # and indexes are never changed.
  (
    set -a; source "$local_dir/runtime.env"; set +a
    unset XIUXIAN_MYSQL_HOST XIUXIAN_MYSQL_PORT XIUXIAN_MYSQL_PASSWORD MYSQL_PWD
    [[ ${XIUXIAN_DB_BACKEND:-} == mysql ]] || exit 0
    command -v mysql >/dev/null || { printf '缺少 mysql 客户端，无法补全核心结构\n' >&2; exit 1; }
    if [[ -n ${XIUXIAN_MYSQL_CONFIG:-} ]]; then
      cli=(mysql "--defaults-extra-file=$XIUXIAN_MYSQL_CONFIG")
    else
      cli=(mysql --no-defaults)
    fi
    cli+=(--protocol=socket "--socket=$XIUXIAN_MYSQL_SOCKET" "--user=${XIUXIAN_MYSQL_USER:-root}"
          --default-character-set=utf8mb4)
    "${cli[@]}" < "$repo/docs-bk/database-info/mysql-db/91-core-runtime.sql"
  ) || fail '核心结构补全失败（只做加法，未修改已有表）；备份在 '"$dest"'，请先排查再启动'
  printf '核心结构已核对/补全（91-core-runtime.sql，幂等）。\n'

  # 4c. Refresh the launcher so stop/restart/status fixes reach existing deployments.
  write_start_script

  # 5. Show pending migrations; apply them only when asked.
  (
    cd "$local_dir/src/plugins"
    set -a; source "$local_dir/runtime.env"; set +a
    unset XIUXIAN_MYSQL_HOST XIUXIAN_MYSQL_PORT XIUXIAN_MYSQL_PASSWORD MYSQL_PWD
    if (( apply_migrations == 1 )); then
      "$local_dir/venv/bin/python" -W ignore -m nonebot_plugin_xiuxian_2 migrate --data-dir "$XIUXIAN_DATA_DIR"
      "$local_dir/venv/bin/python" -W ignore -m nonebot_plugin_xiuxian_2 health --data-dir "$XIUXIAN_DATA_DIR"
    else
      "$local_dir/venv/bin/python" -W ignore -m nonebot_plugin_xiuxian_2 migrate --data-dir "$XIUXIAN_DATA_DIR" --dry-run
    fi
  ) || fail "代码已更新但迁移检查失败；备份在 ${dest}，请先排查再启动"

  printf '更新完成: 核对 %s 个文件, 复制 %s 个有变化的文件, 移走 %s 个已删除的源码文件, 备份 %s\n' "$synced" "$copied" "$stale" "$dest"

  # 6. Keep only the three newest update backups, this one included. Runs after
  # success only, so a failed update never removes anything. Only directories
  # named exactly like an update backup under bin/ qualify.
  local -a backups=()
  local entry removed=0
  while IFS= read -r entry; do
    [[ ${entry##*/} =~ ^backup-update-[0-9]{8}-[0-9]{6}$ ]] && backups+=("$entry")
  done < <(find "$local_dir" -maxdepth 1 -type d -name 'backup-update-*' | sort -r)
  if ((${#backups[@]} > 3)); then
    for entry in "${backups[@]:3}"; do
      rm -rf -- "$entry"
      removed=$((removed + 1))
    done
  fi
  (( removed == 0 )) || printf '已清理 %s 个较早的升级备份，保留最近 3 个\n' "$removed"
  (( apply_migrations == 1 )) || printf '提示: 未执行待处理迁移；Bot 启动时会自动迁移，或运行 update --apply-migrations。\n'
  if (( restart )); then
    bash "$local_dir/start.sh" || fail '代码已更新但 Bot 启动失败；备份在 '"$dest"'，可稍后执行 bash bin/start.sh 排查启动'
  else
    printf '启动: bash %s/start.sh\n' "$local_dir"
  fi
}

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  usage
  exit 0
fi

if [[ ${1:-} == update ]]; then
  shift
  if [[ ${XIUXIAN_MAC_INSTALL_LOCKED:-} != 1 ]]; then
    export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
    release_lock_held_by_bot "$@"
    with_validation_lock "$0" update --locked "$@"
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
if [[ ${XIUXIAN_MAC_INSTALL_LOCKED:-} != 1 ]]; then
  args=(--mysql-socket "$socket" --mysql-user "$user" --port "$port" --web-port "$web_port")
  if [[ -n $expected_datadir ]]; then args+=(--mysql-datadir "$expected_datadir"); fi
  if [[ -n $option_file ]]; then args+=(--mysql-option-file "$option_file"); fi
  if [[ -n $superuser ]]; then args+=(--superuser "$superuser"); fi
  with_validation_lock "$0" "${args[@]}"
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
