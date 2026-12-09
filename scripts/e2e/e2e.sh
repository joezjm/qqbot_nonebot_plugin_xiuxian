#!/usr/bin/env bash
# 端到端测试手动启动脚本（无需经过 AI）。
#
# 用法：
#   bash scripts/e2e/e2e.sh                      # 新手旅程（默认，21 步）
#   bash scripts/e2e/e2e.sh journey              # 同上
#   bash scripts/e2e/e2e.sh journey first_breakthrough   # 指定旅程
#   bash scripts/e2e/e2e.sh climb                # 爬塔：0 级升到最高等级
#   bash scripts/e2e/e2e.sh climb 50             # 爬塔到第 50 级（0..76）
#   bash scripts/e2e/e2e.sh sweep                # 全量指令扫描
#   bash scripts/e2e/e2e.sh menu                   # 帮助入口覆盖：修仙帮助“功能入口”每一项 + 其帮助文本里的指令
#   bash scripts/e2e/e2e.sh menu --only 灵庄帮助,背包帮助 --scene both   # 只验证指定帮助项
#   bash scripts/e2e/e2e.sh sweep --limit 20     # 全量的其余参数原样透传（娱乐帮助菜单下的指令不在扫描范围）
#   bash scripts/e2e/e2e.sh sweep --only 仙途奇缘,我的修为   # 只跑指定指令
#   bash scripts/e2e/e2e.sh sweep --limit 20 --scene both     # 群聊、私聊各跑一遍（默认 --scene group，可选 private）
#   bash scripts/e2e/e2e.sh --help
#
# 场景：数字 QQ 号走 OneBot 群聊/私聊事件；白名单里是非数字的 openid 时走 QQ 官方机器人事件
#   （群聊 = GROUP_AT_MESSAGE_CREATE，私聊 = C2C_MESSAGE_CREATE），发送 API 在探针内被拦截，不产生真实消息。
# MySQL 连接取 bin/runtime.env（安装脚本写入的 XIUXIAN_MYSQL_SOCKET / XIUXIAN_MYSQL_USER），
# 可用环境变量 E2E_MYSQL_SOCKET / E2E_MYSQL_USER 覆盖。
# 报告：doc/e2e-reports/latest/report.md（以及带 run_id 的历史目录）。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

MODE="journey"
if [[ $# -gt 0 && "$1" != -* ]]; then
  MODE="$1"
  shift
fi

case "$MODE" in
  journey) ARGS=(--journey "${1:-first_breakthrough}")
           [[ $# -gt 0 && "$1" != -* ]] && shift ;;
  climb)   ARGS=(--climb); [[ $# -gt 0 && "$1" != -* ]] && ARGS+=(--max-level "$1") && shift ;;
  sweep)   ARGS=() ;;
  menu)    ARGS=(--menu) ;;
  *) echo "未知模式: $MODE（可选 journey | climb | sweep | menu）" >&2; exit 2 ;;
esac
[[ $# -eq 0 ]] || ARGS+=("$@")

PY="$ROOT/.venv/bin/python"
[[ -x "$PY" ]] || PY="$ROOT/bin/venv/bin/python"
[[ -x "$PY" ]] || { echo "找不到 Python 虚拟环境（.venv 或 bin/venv）" >&2; exit 2; }

if [[ -z "${E2E_MYSQL_SOCKET:-}" && -f "$ROOT/bin/runtime.env" ]]; then
  SOCKET="$(sed -n 's/^XIUXIAN_MYSQL_SOCKET=//p' "$ROOT/bin/runtime.env" | tail -1 | sed "s/^['\"]//; s/['\"]$//")"
  [[ -n "$SOCKET" ]] && export E2E_MYSQL_SOCKET="$SOCKET"
fi
if [[ -z "${E2E_MYSQL_USER:-}" && -f "$ROOT/bin/runtime.env" ]]; then
  USER_="$(sed -n 's/^XIUXIAN_MYSQL_USER=//p' "$ROOT/bin/runtime.env" | tail -1 | sed "s/^['\"]//; s/['\"]$//")"
  [[ -n "$USER_" ]] && export E2E_MYSQL_USER="$USER_"
fi
: "${E2E_MYSQL_SOCKET:?"缺少 MySQL socket：请设置 E2E_MYSQL_SOCKET 或确认 bin/runtime.env 里的 XIUXIAN_MYSQL_SOCKET"}"
[[ -S "$E2E_MYSQL_SOCKET" ]] || { echo "MySQL socket 不存在: $E2E_MYSQL_SOCKET（MySQL 没启动？）" >&2; exit 2; }

echo "== 端到端测试: 模式=$MODE 玩家固定为白名单账号，报告输出到 doc/e2e-reports/latest/ =="
set +e
PYTHONPATH="$ROOT" "$PY" scripts/e2e/run.py "${ARGS[@]}" --mysql-socket "$E2E_MYSQL_SOCKET" --mysql-user "${E2E_MYSQL_USER:-root}"
RC=$?
set -e
echo "报告: $ROOT/doc/e2e-reports/latest/report.md"
exit $RC
