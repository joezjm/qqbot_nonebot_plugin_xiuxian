#!/usr/bin/env bash
# 修仙2 Docker 一键脚本（base 分片 + plugin 单包 + manifest md5）
# 用法:
#   bash install_docker.sh install [DIR]
#   bash install_docker.sh update [DIR]              # smart
#   bash install_docker.sh update --plugin [DIR]
#   bash install_docker.sh update --full [DIR]
#   bash install_docker.sh start|stop|status|logs [DIR]
set -euo pipefail

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; NC='\033[0m'

FILE_REPO_OWNER="liyw0205"
FILE_REPO_NAME="nonebot_plugin_xiuxian_2_pmv_file"
RELEASE_TAG="${XIUXIAN_DOCKER_RELEASE_TAG:-docker-latest}"
IMAGE_TAG="${XIUXIAN_DOCKER_IMAGE:-xiuxian2:latest}"
BASE_IMAGE_TAG="${XIUXIAN_DOCKER_BASE_IMAGE:-xiuxian2-base:latest}"
CONTAINER_NAME="${XIUXIAN_DOCKER_NAME:-xiuxian2}"
DEFAULT_DIR="${HOME}/xiuxian2-docker"
HOST_PORT="${XIUXIAN_DOCKER_PORT:-8080}"
WEB_BIND="${XIUXIAN_DOCKER_WEB_BIND:-127.0.0.1}"
PLUGIN_MOUNT_REL="plugin/nonebot_plugin_xiuxian_2"

# 旧整包兼容（无 manifest 时回退）
LEGACY_ASSET_PREFIX="${XIUXIAN_DOCKER_ASSET_PREFIX:-xiuxian2-docker-latest-amd64.tar.gz}"
LEGACY_PART_FROM="${XIUXIAN_DOCKER_PART_FROM:-0}"
LEGACY_PART_TO="${XIUXIAN_DOCKER_PART_TO:-5}"

ui() { local c=$1; shift; case $c in red) echo -e "${RED}$*${NC}" >&2;; green) echo -e "${GREEN}$*${NC}" >&2;; yellow) echo -e "${YELLOW}$*${NC}" >&2;; blue) echo -e "${BLUE}$*${NC}" >&2;; *) echo "$*" >&2;; esac; }
ok() { ui green "✓ $*"; }
fail() { ui red "✗ $*"; exit 1; }
info() { ui blue "→ $*"; }
warn() { ui yellow "! $*"; }

need_cmd() { command -v "$1" >/dev/null 2>&1 || fail "缺少命令: $1"; }

resolve_dir() {
  local d="${1:-$DEFAULT_DIR}"
  d="${d/#\~/$HOME}"
  mkdir -p "$d"
  (cd "$d" && pwd -P)
}

ensure_docker() {
  if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    ok "Docker 已就绪"
    return 0
  fi
  if ! command -v docker >/dev/null 2>&1; then
    info "安装 Docker（需要 root / sudo）"
    if command -v apt-get >/dev/null 2>&1; then
      sudo apt-get update -y
      sudo apt-get install -y docker.io
      sudo systemctl enable --now docker || true
    elif command -v yum >/dev/null 2>&1; then
      sudo yum install -y docker
      sudo systemctl enable --now docker || true
    else
      fail "请先手动安装 Docker，再重试"
    fi
  fi
  if ! docker info >/dev/null 2>&1; then
    if command -v sudo >/dev/null 2>&1; then
      sudo systemctl start docker || true
    fi
  fi
  docker info >/dev/null 2>&1 || fail "Docker 无法访问，请检查服务/权限"
  ok "Docker 可用"
}

download_one() {
  local url="$1" dest="$2"
  local url_proxy="https://gh-proxy.com/${url}"
  if command -v curl >/dev/null 2>&1; then
    if ! curl -fL --retry 3 --retry-delay 2 --connect-timeout 20 --speed-limit 51200 --speed-time 30 -o "$dest" "$url_proxy"; then
      warn "代理失败，尝试直连: $(basename "$dest")"
      curl -fL --retry 3 --retry-delay 2 --connect-timeout 20 -o "$dest" "$url" || return 1
    fi
  elif command -v wget >/dev/null 2>&1; then
    wget -O "$dest" "$url_proxy" || wget -O "$dest" "$url" || return 1
  else
    fail "需要 curl 或 wget"
  fi
  [[ -s "$dest" ]] || return 1
  return 0
}

file_md5() {
  md5sum "$1" 2>/dev/null | awk '{print $1}'
}

verify_md5() {
  local file="$1" expect="$2"
  [[ -n "$expect" ]] || return 0
  local got
  got="$(file_md5 "$file")"
  [[ "$got" == "$expect" ]] || return 1
  return 0
}

release_url() {
  local name="$1"
  echo "https://github.com/${FILE_REPO_OWNER}/${FILE_REPO_NAME}/releases/download/${RELEASE_TAG}/${name}"
}

state_path() { echo "$1/state.json"; }

read_state() {
  local dir="$1" key="$2"
  python3 - "$dir" "$key" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1])/"state.json"
key=sys.argv[2]
if not p.exists():
    print("")
    raise SystemExit
try:
    d=json.loads(p.read_text(encoding="utf-8"))
except Exception:
    print("")
    raise SystemExit
print(d.get(key,""))
PY
}

write_state() {
  local dir="$1"
  shift
  python3 - "$dir" "$@" <<'PY'
import json,sys
from pathlib import Path
from datetime import datetime
dirp=Path(sys.argv[1])
pairs=sys.argv[2:]
p=dirp/"state.json"
data={}
if p.exists():
    try: data=json.loads(p.read_text(encoding="utf-8"))
    except Exception: data={}
it=iter(pairs)
for k in it:
    v=next(it, "")
    data[k]=v
data["updated_at"]=datetime.now().astimezone().isoformat(timespec="seconds")
p.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
PY
}

fetch_manifest() {
  local dir="$1"
  local mf="$dir/manifest.json"
  local url
  url="$(release_url manifest.json)"
  info "下载 manifest.json"
  if download_one "$url" "$mf"; then
    python3 - "$mf" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1])
d=json.loads(p.read_text(encoding="utf-8"))
assert int(d.get("version",0)) >= 2
assert d.get("format")=="base+plugin"
assert "base" in d and "plugin" in d
print("ok")
PY
    ok "manifest 有效"
    echo "$mf"
    return 0
  fi
  warn "未找到新版 manifest，将尝试旧整包分片"
  return 1
}

download_base_from_manifest() {
  local dir="$1" mf="$2" force="${3:-0}"
  python3 - "$dir" "$mf" "$force" <<'PY' || exit 1
import json, hashlib, subprocess, sys
from pathlib import Path

dirp=Path(sys.argv[1]); mf=Path(sys.argv[2]); force=sys.argv[3]=="1"
man=json.loads(mf.read_text(encoding="utf-8"))
base=man["base"]
parts_dir=dirp/"parts"
parts_dir.mkdir(parents=True, exist_ok=True)
merged=dirp/base["name"]

def md5(p: Path)->str:
    h=hashlib.md5()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

def sh(cmd):
    print("→", " ".join(cmd), file=sys.stderr)
    r=subprocess.run(cmd, check=False)
    if r.returncode!=0:
        raise SystemExit(r.returncode)

owner="liyw0205"; repo="nonebot_plugin_xiuxian_2_pmv_file"; tag=man.get("release_tag") or "docker-latest"
# tag fixed by env externally; URL constructed in bash helper via download_one — call curl here
import os
tag=os.environ.get("XIUXIAN_DOCKER_RELEASE_TAG","docker-latest")

def download(name, dest: Path):
    url=f"https://github.com/{owner}/{repo}/releases/download/{tag}/{name}"
    proxy="https://gh-proxy.com/"+url
    for u in (proxy, url):
        extra=["--speed-limit","51200","--speed-time","30"] if u==proxy else []
        r=subprocess.run(["curl","-fL","--retry","3","--retry-delay","2","--connect-timeout","20",*extra,"-o",str(dest),u])
        if r.returncode==0 and dest.exists() and dest.stat().st_size>0:
            return
    raise SystemExit(f"download failed: {name}")

# skip whole base if merged ok and not force
if merged.exists() and not force and md5(merged)==base.get("md5"):
    print(f"✓ base 整包 md5 命中，跳过: {merged.name}", file=sys.stderr)
    print(merged)
    raise SystemExit(0)

need_merge=False
for part in base.get("parts") or []:
    name=part["name"]; expect=part.get("md5",""); path=parts_dir/name
    if path.exists() and expect and md5(path)==expect and not force:
        print(f"✓ 已有分片: {name}", file=sys.stderr)
        continue
    if force and path.exists():
        path.unlink()
    print(f"→ 下载 {name}", file=sys.stderr)
    download(name, path)
    if expect and md5(path)!=expect:
        path.unlink(missing_ok=True)
        raise SystemExit(f"md5 mismatch: {name}")
    print(f"✓ {name} md5 ok", file=sys.stderr)
    need_merge=True

if force or need_merge or not merged.exists() or md5(merged)!=base.get("md5"):
    print(f"→ 合并 base -> {merged.name}", file=sys.stderr)
    with merged.open("wb") as out:
        for part in base.get("parts") or []:
            p=parts_dir/part["name"]
            assert p.exists(), p
            out.write(p.read_bytes())
    got=md5(merged)
    if base.get("md5") and got!=base["md5"]:
        raise SystemExit(f"merged md5 mismatch: got {got} expect {base['md5']}")
    print(f"✓ 合并校验通过 ({merged.stat().st_size} bytes)", file=sys.stderr)
else:
    print(f"✓ base 无需重下", file=sys.stderr)
print(merged)
PY
}

download_plugin_from_manifest() {
  local dir="$1" mf="$2" force="${3:-0}"
  python3 - "$dir" "$mf" "$force" <<'PY' || exit 1
import json, hashlib, subprocess, sys, os, tarfile, shutil
from pathlib import Path
dirp=Path(sys.argv[1]); mf=Path(sys.argv[2]); force=sys.argv[3]=="1"
man=json.loads(mf.read_text(encoding="utf-8"))
pl=man["plugin"]
name=pl["name"]; expect=pl.get("md5","")
pkg=dirp/name
plugin_root=dirp/"plugin"
target=plugin_root/"nonebot_plugin_xiuxian_2"
tag=os.environ.get("XIUXIAN_DOCKER_RELEASE_TAG","docker-latest")
owner="liyw0205"; repo="nonebot_plugin_xiuxian_2_pmv_file"

def md5(p: Path)->str:
    h=hashlib.md5()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

def download(name, dest: Path):
    url=f"https://github.com/{owner}/{repo}/releases/download/{tag}/{name}"
    proxy="https://gh-proxy.com/"+url
    for u in (proxy, url):
        extra=["--speed-limit","51200","--speed-time","30"] if u==proxy else []
        r=subprocess.run(["curl","-fL","--retry","3","--retry-delay","2","--connect-timeout","20",*extra,"-o",str(dest),u])
        if r.returncode==0 and dest.exists() and dest.stat().st_size>0:
            return
    raise SystemExit(f"download failed: {name}")

if pkg.exists() and expect and md5(pkg)==expect and target.exists() and not force:
    print(f"✓ plugin 包与目录已是最新: {name}", file=sys.stderr)
    print(target)
    raise SystemExit(0)

if force and pkg.exists():
    pkg.unlink()
if not pkg.exists() or (expect and md5(pkg)!=expect):
    print(f"→ 下载 {name}", file=sys.stderr)
    download(name, pkg)
if expect and md5(pkg)!=expect:
    raise SystemExit(f"plugin md5 mismatch")
print(f"✓ plugin md5 ok ({pkg.stat().st_size} bytes)", file=sys.stderr)

# extract
tmp=dirp/"_plugin_extract"
if tmp.exists(): shutil.rmtree(tmp)
tmp.mkdir(parents=True)
with tarfile.open(pkg, "r:gz") as tf:
    tf.extractall(tmp)
src=tmp/"nonebot_plugin_xiuxian_2"
if not src.exists():
    # allow tarball root = package contents
    cands=list(tmp.iterdir())
    if len(cands)==1 and cands[0].is_dir():
        src=cands[0]
    else:
        raise SystemExit("plugin tarball missing nonebot_plugin_xiuxian_2/")
plugin_root.mkdir(parents=True, exist_ok=True)
if target.exists():
    shutil.rmtree(target)
shutil.move(str(src), str(target))
shutil.rmtree(tmp, ignore_errors=True)
# version stamp for web UpdateManager data path is separate; stamp plugin
(target/"VERSION").write_text(str(pl.get("version",""))+"\n", encoding="utf-8")
print(f"✓ 插件已解压: {target}", file=sys.stderr)
print(target)
PY
}

load_base_image() {
  local tar="$1"
  info "docker load 导入 base 镜像"
  docker load -i "$tar"
  if docker image inspect "$BASE_IMAGE_TAG" >/dev/null 2>&1; then
    docker tag "$BASE_IMAGE_TAG" "$IMAGE_TAG" || true
  fi
  if ! docker image inspect "$IMAGE_TAG" >/dev/null 2>&1; then
    if docker image inspect "xiuxian2:latest" >/dev/null 2>&1; then
      docker tag xiuxian2:latest "$IMAGE_TAG"
    elif docker image inspect "xiuxian2-base:latest" >/dev/null 2>&1; then
      docker tag xiuxian2-base:latest "$IMAGE_TAG"
    else
      fail "导入后未找到镜像 $IMAGE_TAG / $BASE_IMAGE_TAG"
    fi
  fi
  ok "镜像已就绪: $IMAGE_TAG"
}

write_default_config() {
  local dir="$1"
  mkdir -p "$dir/config" "$dir/data" "$dir/logs" "$dir/plugin"
  if [[ ! -f "$dir/config/.env" ]]; then
    cat >"$dir/config/.env" <<'EOF'
ENVIRONMENT=dev
DRIVER=~fastapi+~httpx+~websockets+~aiohttp
EOF
    ok "已生成 config/.env"
  fi
  if [[ ! -f "$dir/config/.env.dev" ]]; then
    cat >"$dir/config/.env.dev" <<'EOF'
LOG_LEVEL=INFO
SUPERUSERS = ["123456"]
COMMAND_START = [""]
NICKNAME = ["修仙"]
DEBUG = false
HOST = 0.0.0.0
PORT = 8080
EOF
    ok "已生成 config/.env.dev（请修改 SUPERUSERS）"
  fi
  if [[ ! -f "$dir/config/runtime.env" ]]; then
    cat >"$dir/config/runtime.env" <<'EOF'
# 插件运行环境变量（按需取消注释）。完整说明见主仓库 README「环境变量」。
# MySQL：插件只使用 MySQL。容器不会安装 MySQL，只连接已有实例；
#   XIUXIAN_MYSQL_HOST / XIUXIAN_MYSQL_PORT / XIUXIAN_MYSQL_USER / XIUXIAN_MYSQL_PASSWORD
#   由安装器询问后写入本文件。容器内的 127.0.0.1 是容器自己，宿主机实例填 host.docker.internal。
XIUXIAN_PROJECT_DIR=/app
XIUXIAN_WEB_STATUS=true
XIUXIAN_WEB_PORT=5888
# XIUXIAN_DATA_DIR=/app/data/xiuxian
# XIUXIAN_WEB_SECRET_KEY=请替换为高强度随机值
# XIUXIAN_FAST_DB_POOL_SIZE=64
# XIUXIAN_READ_CACHE_TTL=2
# XIUXIAN_STAMINA_RECOVERY_BATCH_SIZE=1000
# XIUXIAN_MESSAGE_DB_QUEUE_MAXSIZE=100000
# XIUXIAN_MESSAGE_DB_BATCH_SIZE=200
# XIUXIAN_PIP_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple
# XIUXIAN_SKIP_AUTO_PIP=1
EOF
    chmod 600 "$dir/config/runtime.env"
    ok "已生成 config/runtime.env"
  fi
}

# -------- MySQL：只连接已有实例，不安装、不启动 MySQL --------
# 与 install.sh 的 mysql_tool 保持一致：在镜像的 Python 里连接实例。
#   check  版本、lower_case_table_names 和五个业务库的状态（最后一行 SCHEMAS=状态）
#   import 向没有业务库的实例导入随插件发布的建库 SQL
mysql_tool() {
  # mysql_tool check|import DIR
  local action="$1" dir="$2"
  docker run --rm -i \
    --env-file "$dir/config/runtime.env" \
    --add-host host.docker.internal:host-gateway \
    -v "$dir/$PLUGIN_MOUNT_REL/infrastructure/database:/db:ro" \
    "$IMAGE_TAG" /opt/venv/bin/python - "$action" /db/schemas.json /db <<'PY'
import json
import os
import sys
from pathlib import Path

ACTION, SCHEMAS_FILE, SCHEMA_DIR = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
PREFIX = os.environ.get("XIUXIAN_MYSQL_SCHEMA_PREFIX", "")
SCHEMA_DIR = SCHEMA_DIR / "schema"
FILES = (
    "00-create-schemas", "10-game_data", "20-player_data", "30-trade_data", "40-impart_data",
    "50-message_data", "90-indexes", "91-core-runtime", "95-triggers",
)


def settings():
    options = {
        "user": os.environ.get("XIUXIAN_MYSQL_USER", ""),
        "host": os.environ.get("XIUXIAN_MYSQL_HOST", "127.0.0.1"),
        "port": int(os.environ.get("XIUXIAN_MYSQL_PORT", "3306") or 3306),
        "charset": "utf8mb4",
        "use_pure": True,
        "connection_timeout": 10,
        "time_zone": "+00:00",
        "autocommit": True,
    }
    if "XIUXIAN_MYSQL_PASSWORD" in os.environ:
        options["password"] = os.environ["XIUXIAN_MYSQL_PASSWORD"]
    return options


def endpoint():
    return f"{os.environ.get('XIUXIAN_MYSQL_HOST', '127.0.0.1')}:{os.environ.get('XIUXIAN_MYSQL_PORT', '3306')}"


def connect():
    try:
        import mysql.connector
    except ImportError:
        print("镜像内缺少 MySQL 驱动 mysql-connector-python，请执行 update --full 更新 base 镜像")
        return None, 4
    try:
        return mysql.connector.connect(**settings()), 0
    except Exception as exc:  # noqa: BLE001 - the driver raises its own Error type
        errno = getattr(exc, "errno", None) or 0
        hints = {
            2003: "地址不可达：实例未启动，或 host/端口不对、被防火墙拦截",
            2005: "主机名无法解析",
            2013: "连接中断（端口上有服务，但不是 MySQL 或被代理截断）",
            1045: "账号或密码被拒绝（Access denied）",
            1130: "该账号不允许从容器所在的主机登录（需要在实例上授权来源主机）",
            2059: "认证插件不被驱动支持（请执行 update --full 更新镜像）",
        }
        print(f"无法连接 MySQL 实例 {endpoint()}（错误 {errno}：{str(getattr(exc, 'msg', exc))[:160]}）")
        print(f"  {hints.get(errno, '请核对实例地址、端口、账号与密码')}")
        return None, 1


def schema_state(cnx):
    plain = cnx.cursor()
    try:
        names = tuple(json.loads(SCHEMAS_FILE.read_text(encoding="utf-8"))["schemas"].values())
        schemas = [PREFIX + name for name in names]
        marks = ", ".join(["%s"] * len(schemas))
        plain.execute(f"SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ({marks})", schemas)
        existing = {row[0] for row in plain.fetchall()}
        counts = {name: 0 for name in schemas}
        if existing:
            plain.execute(
                "SELECT table_schema, COUNT(*) FROM information_schema.tables "
                f"WHERE table_schema IN ({marks}) AND table_type = 'BASE TABLE' GROUP BY table_schema",
                schemas,
            )
            for schema, count in plain.fetchall():
                counts[schema] = int(count)
    finally:
        plain.close()
    with_tables = [name for name in schemas if counts[name] > 0]
    if len(with_tables) == len(schemas):
        state = "ready"
    elif not existing or not any(counts.values()):
        state = "missing"
    else:
        state = "partial"
    for name in schemas:
        label = "未创建" if name not in existing else ("空库" if not counts[name] else "已有数据")
        print(f"  {name}: {label}，{counts[name]} 张表")
    return state


def check():
    cnx, code = connect()
    if cnx is None:
        return code
    try:
        plain = cnx.cursor()
        plain.execute("SELECT @@version, @@lower_case_table_names")
        version, lower_case = plain.fetchone()
        plain.close()
        print(f"已连接 MySQL {version}，lower_case_table_names={lower_case}")
        if int(lower_case) not in (1, 2):
            print(
                "实例需要 lower_case_table_names=1 或 2：业务 SQL 按小写表名访问。"
                "该参数只能在初始化数据目录之前设置，请换用带该参数初始化的实例"
            )
            return 2
        if int(str(version).split(".", 1)[0]) < 8:
            print("需要 MySQL 8.0 及以上版本")
            return 2
        print(f"SCHEMAS={schema_state(cnx)}")
        return 0
    finally:
        try:
            cnx.close()
        except Exception:  # noqa: BLE001 - closing a broken connection
            pass


def statements(path):
    """Statements of a dump file: quote-aware, honouring -- comments and DELIMITER.

    ``PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;`` is three
    statements on one line; the driver only runs the first of a multi-statement
    text, so splitting on line ends silently skips the rest.
    """
    text = path.read_text(encoding="utf-8")
    delimiter = ";"
    buffer: list[str] = []
    index, size = 0, len(text)

    def flush() -> str | None:
        statement = "".join(buffer).strip()
        buffer.clear()
        return statement or None

    while index < size:
        if text.startswith("--", index) and (index == 0 or text[index - 1] == "\n"):
            end = text.find("\n", index)
            index = size if end < 0 else end
            continue
        if text[index] == "#" and (index == 0 or text[index - 1] == "\n"):
            end = text.find("\n", index)
            index = size if end < 0 else end
            continue
        directive = re.match(r"DELIMITER +(\S+)", text[index:], flags=re.IGNORECASE) if not "".join(buffer).strip() else None
        if directive is not None:
            statement = flush()
            if statement:
                yield statement
            delimiter = directive.group(1)
            end = text.find("\n", index)
            index = size if end < 0 else end
            continue
        if text.startswith(delimiter, index):
            statement = flush()
            if statement:
                yield statement
            index += len(delimiter)
            continue
        char = text[index]
        buffer.append(char)
        if char in "'\"`":
            quote = char
            index += 1
            while index < size:
                char = text[index]
                buffer.append(char)
                index += 1
                if char == quote:
                    if text.startswith(quote, index) and quote != "`":
                        buffer.append(quote)
                        index += 1
                        continue
                    break
            continue
        index += 1
    statement = flush()
    if statement:
        yield statement


def import_schema():
    names = tuple(json.loads(SCHEMAS_FILE.read_text(encoding="utf-8"))["schemas"].values())
    cnx, code = connect()
    if cnx is None:
        return code
    try:
        for name in FILES:
            path = SCHEMA_DIR / f"{name}.sql"
            if not path.is_file():
                print(f"缺少建库文件：{path}（请先 install/update 下载插件包）")
                return 3
            count = 0
            for statement in statements(path):
                if not statement:
                    continue
                for schema in names:
                    target = f"`{PREFIX}{schema}`"
                    statement = re.sub(rf"^USE\s+`{schema}`\s*;?", f"USE {target};", statement, flags=re.MULTILINE)
                    statement = re.sub(rf"^CREATE DATABASE IF NOT EXISTS `{schema}`\s*;? ", f"CREATE DATABASE IF NOT EXISTS {target} ", statement, flags=re.MULTILINE)
                # cmd_query consumes the whole reply of a DDL statement.
                cnx.cmd_query(statement)
                if cnx.unread_result:
                    cnx.consume_results()
                use = re.match(r"^USE `([^`]+)`", statement)
                if use:
                    # A failed USE must never leave the next statement in another database.
                    cnx.cmd_query("SELECT DATABASE()")
                    rows, _ = cnx.get_rows()
                    if not rows or rows[0][0] != use.group(1):
                        raise RuntimeError(f"USE {use.group(1)} did not take effect")
                if cnx.unread_result:
                    cnx.consume_results()
                count += 1
            print(f"  已导入 {name}.sql（{count} 条语句）")
        cnx.commit()
        try:
            cnx.close()
        except Exception:  # noqa: BLE001 - closing a broken connection
            pass
        cnx, _ = connect()
        print(f"SCHEMAS={schema_state(cnx)}")
        return 0
    except Exception as exc:  # noqa: BLE001 - report the failing statement
        print(f"导入建库 SQL 失败（错误 {getattr(exc, 'errno', '?')}：{str(exc)[:200]}）")
        print("请检查账号是否有建库建表权限；修复后对全新实例重新导入，不要在有数据的库上重复导入")
        return 3
    finally:
        try:
            cnx.close()
        except Exception:  # noqa: BLE001 - closing a broken connection
            pass


if not SCHEMAS_FILE.is_file():
    print(f"找不到 schema 配置文件：{SCHEMAS_FILE}（请先 install/update 下载插件包）")
    raise SystemExit(4)
import re
raise SystemExit(check() if ACTION == "check" else import_schema())
PY
}

runtime_env_value() { grep -E "^$2=" "$1/config/runtime.env" 2>/dev/null | tail -n 1 | cut -d= -f2-; }

mysql_is_configured() {
  local dir="$1"
  [[ -n "$(runtime_env_value "$dir" XIUXIAN_MYSQL_USER)" ]] || return 1
  [[ -n "$(runtime_env_value "$dir" XIUXIAN_MYSQL_HOST)" ]]
}

read_tty() { # read_tty VAR "提示" 默认值 [silent]
  local input
  if [[ -r /dev/tty ]]; then
    printf "%s (默认: %s): " "$2" "$3" > /dev/tty
    if [[ "${4:-}" == silent ]]; then read -r -s input < /dev/tty || input=""; printf "\n" > /dev/tty
    else read -r input < /dev/tty || input=""; fi
  else
    if [[ "${4:-}" == silent ]]; then read -r -s -p "$2: " input || input=""; printf "\n"
    else read -r -p "$2 ($3): " input || input=""; fi
  fi
  printf -v "$1" '%s' "${input:-$3}"
}

# 询问实例信息；已有的值作为默认值，密码留空表示保持不变。
prompt_mysql() {
  local dir="$1" password
  echo "插件只使用 MySQL：请填写已有的 MySQL 实例信息（不会安装或启动 MySQL）。" >&2
  echo "容器内的 127.0.0.1 是容器自己：宿主机上的实例请填 host.docker.internal。" >&2
  read_tty XIUXIAN_MYSQL_HOST "MySQL 地址（host）" "${XIUXIAN_MYSQL_HOST:-$(runtime_env_value "$dir" XIUXIAN_MYSQL_HOST)}" || true
  [[ -n "$XIUXIAN_MYSQL_HOST" ]] || XIUXIAN_MYSQL_HOST=host.docker.internal
  read_tty XIUXIAN_MYSQL_PORT "MySQL 端口" "${XIUXIAN_MYSQL_PORT:-$(runtime_env_value "$dir" XIUXIAN_MYSQL_PORT)}" || true
  [[ -n "$XIUXIAN_MYSQL_PORT" ]] || XIUXIAN_MYSQL_PORT=3306
  read_tty XIUXIAN_MYSQL_USER "MySQL 用户名（需要对业务库建库建表权限）" "${XIUXIAN_MYSQL_USER:-$(runtime_env_value "$dir" XIUXIAN_MYSQL_USER)}" || true
  [[ -n "$XIUXIAN_MYSQL_USER" ]] || XIUXIAN_MYSQL_USER=root
  read_tty password "MySQL 密码（不回显；直接回车保持不变）" "" silent || true
  [[ -z "$password" ]] || XIUXIAN_MYSQL_PASSWORD="$password"
  write_mysql_settings "$dir"
}

# 把实例信息写进 config/runtime.env（只替换这几个变量，其余内容原样保留），权限 0600。
write_mysql_settings() {
  local dir="$1"
  XIUXIAN_MYSQL_PASSWORD="${XIUXIAN_MYSQL_PASSWORD-}" python3 - "$dir/config/runtime.env" <<'PY'
import os
import sys
from pathlib import Path

path = Path(sys.argv[1])
values = {
    "XIUXIAN_MYSQL_HOST": os.environ["XIUXIAN_MYSQL_HOST"],
    "XIUXIAN_MYSQL_PORT": os.environ["XIUXIAN_MYSQL_PORT"],
    "XIUXIAN_MYSQL_USER": os.environ["XIUXIAN_MYSQL_USER"],
    "XIUXIAN_MYSQL_PASSWORD": os.environ.get("XIUXIAN_MYSQL_PASSWORD", ""),
}
kept = [] if not path.exists() else [
    line for line in path.read_text(encoding="utf-8").splitlines()
    if line.split("=", 1)[0] not in values
]
# The previous password is kept when the prompt left it empty.
if not values["XIUXIAN_MYSQL_PASSWORD"] and path.exists():
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("XIUXIAN_MYSQL_PASSWORD="):
            values["XIUXIAN_MYSQL_PASSWORD"] = line.split("=", 1)[1]
if values["XIUXIAN_MYSQL_PASSWORD"] == "" and "XIUXIAN_MYSQL_PASSWORD" not in os.environ:
    values.pop("XIUXIAN_MYSQL_PASSWORD")
path.write_text(
    "\n".join(kept + [f"{key}={value}" for key, value in values.items()]) + "\n", encoding="utf-8"
)
PY
  [[ $? -eq 0 ]] || fail "无法写入 $dir/config/runtime.env"
  chmod 600 "$dir/config/runtime.env"
}

mysql_failure_guidance() {
  local dir="$1" code="$2"
  ui red "✗ 无法使用 MySQL 实例，容器不会安装或启动 MySQL，请配置好实例后重试。" >&2
  ui yellow "实例信息保存在 $dir/config/runtime.env（权限 0600）：XIUXIAN_MYSQL_HOST / XIUXIAN_MYSQL_PORT / XIUXIAN_MYSQL_USER / XIUXIAN_MYSQL_PASSWORD" >&2
  ui white "  容器内的 127.0.0.1 是容器自己：宿主机实例填 host.docker.internal，其他机器填其 IP。" >&2
  ui white "  账号需要对 game_data、player_data、trade_data、impart_data、message_data 的建库建表权限。" >&2
  if [[ "$code" == 2 ]]; then
    ui yellow "实例参数不满足要求，请换一个符合条件的实例，或重新初始化数据目录后填写新实例的信息。" >&2
  fi
  ui yellow "还没有可用的 MySQL 实例时，可以用 Docker 启动一个（必须带 --lower-case-table-names=1，且只能在创建容器时指定）：" >&2
  ui white "    docker run -d --name xiuxian-mysql -p 3306:3306 -e MYSQL_ROOT_PASSWORD=你的密码 mysql:8.0 --lower-case-table-names=1" >&2
  ui white "    之后地址填 host.docker.internal（或把 MySQL 容器加入 bot 所在网络后填容器名），账号 root，密码为上面设置值。" >&2
}

# 询问并写入实例信息，直到实例可用；失败返回非 0。
ensure_mysql() {
  local dir="$1" output code state choice
  [[ -d "$dir/$PLUGIN_MOUNT_REL/infrastructure/database" ]] || fail "插件目录不完整（缺少建库文件）：$dir/$PLUGIN_MOUNT_REL"
  if ! mysql_is_configured "$dir"; then
    prompt_mysql "$dir"
  fi
  while :; do
    output="$(mysql_tool check "$dir" 2>&1)"
    code=$?
    printf '%s\n' "$output" | grep -v '^SCHEMAS=' >&2 || true
    state="$(printf '%s\n' "$output" | sed -n 's/^SCHEMAS=//p' | tail -n 1)"
    if [[ $code -eq 0 && "$state" == ready ]]; then
      ok "连接 MySQL 实例"
      return 0
    fi
    if [[ $code -eq 0 && "$state" == missing ]]; then
      info "实例上还没有业务库，导入建库 SQL"
      mysql_tool import "$dir" >&2
      if [[ $? -eq 0 ]]; then ok "导入建库 SQL"; return 0; fi
      fail "导入建库 SQL 失败"
    fi
    if [[ $code -eq 0 && "$state" == partial ]]; then
      fail "实例上只有部分业务库：已有数据的安装请从备份恢复完整业务库，或换用全新实例"
    fi
    mysql_failure_guidance "$dir" "$code"
    [[ -r /dev/tty ]] || return 1
    read_tty choice "请选择：1 重新填写实例信息并重试  2 保留已写入的配置并退出" 1 || choice=2
    if [[ "$choice" == 2 ]]; then
      warn "已保留配置；实例就绪后重新执行 start"
      return 1
    fi
    prompt_mysql "$dir"
  done
}

container_running() { docker ps --format '{{.Names}}' | grep -qx "$CONTAINER_NAME"; }
container_exists() { docker ps -a --format '{{.Names}}' | grep -qx "$CONTAINER_NAME"; }

start_container() {
  local dir="$1"
  write_default_config "$dir"
  local plugin_path="$dir/$PLUGIN_MOUNT_REL"
  [[ -d "$plugin_path" ]] || fail "插件目录不存在: ${plugin_path}（请先 install/update）"

  # 插件只使用 MySQL：连接已有实例并确认可用（不安装、不启动 MySQL）
  ensure_mysql "$dir" || fail "MySQL 实例未就绪，未启动容器；请按上面的提示处理后重新执行 start"

  # 配置写在 --env-file / --add-host 里：容器存在时也重建，让新的实例信息生效
  if container_exists; then
    info "重建容器以应用配置"
    docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
  fi
  info "创建并启动容器（挂载插件目录，Web 更新可写）"
  docker run -d --name "$CONTAINER_NAME" --restart unless-stopped \
    -p "${HOST_PORT}:8080" \
    -p "${WEB_BIND}:5888:5888" \
    -v "$dir/data:/app/data" \
    -v "$dir/logs:/app/logs" \
    -v "$dir/config/.env:/app/.env:ro" \
    -v "$dir/config/.env.dev:/app/.env.dev:ro" \
    -v "$plugin_path:/app/src/plugins/nonebot_plugin_xiuxian_2" \
    --add-host host.docker.internal:host-gateway \
    --env-file "$dir/config/runtime.env" \
    -e TZ=Asia/Shanghai \
    "$IMAGE_TAG" >/dev/null
  ok "已启动 $CONTAINER_NAME"
  echo
  ui green "NapCat / OneBot 请连接:"
  echo "  ws://宿主机IP:${HOST_PORT}/onebot/v11/ws"
  echo
  ui yellow "请编辑: $dir/config/.env.dev 中的 SUPERUSERS"
}

recreate_container() {
  local dir="$1"
  if container_exists; then
    info "重建容器以应用镜像/挂载"
    docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
  fi
  start_container "$dir"
}

stop_container() {
  if container_running; then
    docker stop "$CONTAINER_NAME" >/dev/null
    ok "已停止 $CONTAINER_NAME"
  else
    warn "容器未运行"
  fi
}

status_container() {
  if container_exists; then
    docker ps -a --filter "name=^/${CONTAINER_NAME}$" --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
  else
    warn "容器不存在"
  fi
}

# -------- legacy fallback --------
legacy_download_merge() {
  local dir="$1"
  local merged="$dir/$LEGACY_ASSET_PREFIX"
  mkdir -p "$dir/parts"
  if [[ -f "$merged" && -s "$merged" ]]; then
    ok "已存在旧整包: $merged"
    echo "$merged"; return 0
  fi
  local i part_name part_path url
  for ((i=LEGACY_PART_FROM; i<=LEGACY_PART_TO; i++)); do
    part_name=$(printf '%s.part%02d' "$LEGACY_ASSET_PREFIX" "$i")
    part_path="$dir/parts/$part_name"
    if [[ -f "$part_path" && -s "$part_path" ]]; then
      ok "已有分片: $part_name"; continue
    fi
    url="$(release_url "$part_name")"
    info "下载 $part_name"
    download_one "$url" "$part_path" || fail "下载失败: $part_name"
  done
  info "合并旧整包"
  : >"$merged"
  for ((i=LEGACY_PART_FROM; i<=LEGACY_PART_TO; i++)); do
    part_path=$(printf '%s/parts/%s.part%02d' "$dir" "$LEGACY_ASSET_PREFIX" "$i")
    cat "$part_path" >>"$merged"
  done
  echo "$merged"
}

apply_from_manifest() {
  local dir="$1" mode="$2" # full|plugin|smart
  local mf base_tar
  export XIUXIAN_DOCKER_RELEASE_TAG="$RELEASE_TAG"
  if ! mf="$(fetch_manifest "$dir")"; then
    warn "回退旧整包流程"
    local tar
    tar="$(legacy_download_merge "$dir" | tail -n 1)"
    load_base_image "$tar"
    # 旧镜像自带插件；仍创建空挂载点避免路径缺失——若镜像内已有插件，挂载会覆盖
    mkdir -p "$dir/$PLUGIN_MOUNT_REL"
    if [[ ! -f "$dir/$PLUGIN_MOUNT_REL/__init__.py" ]]; then
      info "从镜像复制内置插件到挂载目录"
      local cid
      cid="$(docker create "$IMAGE_TAG")"
      docker cp "$cid:/app/src/plugins/nonebot_plugin_xiuxian_2/." "$dir/$PLUGIN_MOUNT_REL/" || true
      docker rm "$cid" >/dev/null
    fi
    recreate_container "$dir"
    return 0
  fi

  local base_md5 plugin_md5 req_md5 local_base local_plugin local_req
  base_md5="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["base"]["md5"])' "$mf")"
  plugin_md5="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["plugin"]["md5"])' "$mf")"
  req_md5="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["base"].get("requirements_md5",""))' "$mf")"
  local_base="$(read_state "$dir" base_md5)"
  local_plugin="$(read_state "$dir" plugin_md5)"
  local_req="$(read_state "$dir" requirements_md5)"

  local need_base=0 need_plugin=0
  case "$mode" in
    full) need_base=1; need_plugin=1 ;;
    plugin) need_plugin=1 ;;
    smart|*)
      if [[ "$local_base" != "$base_md5" || "$local_req" != "$req_md5" ]]; then need_base=1; fi
      if [[ "$local_plugin" != "$plugin_md5" ]]; then need_plugin=1; fi
      # 首次无插件目录
      if [[ ! -d "$dir/$PLUGIN_MOUNT_REL" ]]; then need_plugin=1; fi
      if ! docker image inspect "$IMAGE_TAG" >/dev/null 2>&1; then need_base=1; fi
      ;;
  esac

  if [[ $need_base -eq 0 && $need_plugin -eq 0 ]]; then
    ok "base/plugin 均已是最新，仅确保容器运行"
    start_container "$dir"
    return 0
  fi

  if [[ $need_base -eq 1 ]]; then
    info "更新 base 镜像"
    base_tar="$(download_base_from_manifest "$dir" "$mf" 0 | tail -n 1)"
    [[ -f "$base_tar" ]] || fail "base 包不存在"
    load_base_image "$base_tar"
    write_state "$dir" base_md5 "$base_md5" requirements_md5 "$req_md5"
  else
    ok "base 未变化，跳过"
  fi

  if [[ $need_plugin -eq 1 ]]; then
    info "更新 plugin 包"
    download_plugin_from_manifest "$dir" "$mf" 0 >/dev/null
    write_state "$dir" plugin_md5 "$plugin_md5" plugin_version "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["plugin"].get("version",""))' "$mf")"
  else
    ok "plugin 未变化，跳过"
  fi

  # 实例信息或插件变了都重建容器，让配置生效
  recreate_container "$dir"
  ok "完成（mode=$mode need_base=$need_base need_plugin=${need_plugin}）"
}

cmd_install() {
  local dir
  dir="$(resolve_dir "${1:-}")"
  info "安装目录: $dir"
  ensure_docker
  need_cmd docker
  need_cmd curl
  need_cmd md5sum
  write_default_config "$dir"
  apply_from_manifest "$dir" full
  ok "安装完成"
}

cmd_update() {
  local mode="smart" dir_arg=""
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --full|full) mode="full"; shift ;;
      --plugin|plugin|--plugin-only) mode="plugin"; shift ;;
      --smart|smart) mode="smart"; shift ;;
      -*) fail "未知参数: $1" ;;
      *) dir_arg="$1"; shift ;;
    esac
  done
  local dir
  dir="$(resolve_dir "$dir_arg")"
  ensure_docker
  need_cmd docker
  need_cmd curl
  need_cmd md5sum
  write_default_config "$dir"
  info "更新模式: $mode  目录: $dir"
  apply_from_manifest "$dir" "$mode"
  ok "更新完成"
}

usage() {
  cat <<EOF
用法: $(basename "$0") <命令> [选项] [目录]

命令:
  install [DIR]              下载 base 分片 + plugin，导入并启动
  update  [DIR]              smart 更新（默认：只下变化层）
  update  --plugin [DIR]     仅更新插件包
  update  --full [DIR]       强制更新 base + plugin
  start   [DIR]              启动容器
  stop                       停止容器
  status                     查看状态
  logs                       查看日志
  help                       帮助

环境变量:
  XIUXIAN_DOCKER_RELEASE_TAG   Release 标签（默认 docker-latest）
  XIUXIAN_DOCKER_IMAGE         运行镜像标签（默认 xiuxian2:latest）
  XIUXIAN_DOCKER_BASE_IMAGE    底座镜像标签（默认 xiuxian2-base:latest）
  XIUXIAN_DOCKER_NAME          容器名（默认 xiuxian2）
  XIUXIAN_DOCKER_PORT          宿主机端口（默认 8080）

目录结构:
  DIR/parts/     base 分片缓存
  DIR/plugin/    插件目录（挂载进容器，Web 更新写这里）
  DIR/config/     NoneBot .env/.env.dev + 插件 runtime.env（含 MySQL 实例信息）

MySQL:
  容器只连接已有的 MySQL 实例，不安装、不启动 MySQL。首次 install/start 会询问
  XIUXIAN_MYSQL_HOST / XIUXIAN_MYSQL_PORT / XIUXIAN_MYSQL_USER / XIUXIAN_MYSQL_PASSWORD
  并写入 config/runtime.env；连不上时打印错误并引导重新配置。宿主机实例的地址填
  host.docker.internal。没有实例时可用 Docker 启动：
    docker run -d --name xiuxian-mysql -p 3306:3306 -e MYSQL_ROOT_PASSWORD=你的密码 \
      mysql:8.0 --lower-case-table-names=1
  DIR/data/ logs/
  DIR/manifest.json  DIR/state.json

Release: https://github.com/${FILE_REPO_OWNER}/${FILE_REPO_NAME}/releases/tag/${RELEASE_TAG}
默认目录: $DEFAULT_DIR
EOF
}

main() {
  local cmd="${1:-install}"
  shift || true
  case "$cmd" in
    install|"") cmd_install "${1:-}" ;;
    update) cmd_update "$@" ;;
    start)
      dir="$(resolve_dir "${1:-}")"
      ensure_docker
      start_container "$dir"
      ;;
    stop) ensure_docker; stop_container ;;
    status) ensure_docker; status_container ;;
    logs) ensure_docker; docker logs -f --tail 200 "$CONTAINER_NAME" ;;
    help|-h|--help) usage ;;
    *) usage; fail "未知命令: $cmd" ;;
  esac
}

main "$@"
