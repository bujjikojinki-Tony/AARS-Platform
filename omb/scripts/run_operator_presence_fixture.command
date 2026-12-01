#!/bin/sh
set -eu
umask 077
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"

if [ ! -t 0 ] || [ ! -x artifacts/omb-native-fixture ]; then
    printf '%s\n' '请在 Mac 桌面终端运行。需要先构建原生合成验收组件。' >&2
    exit 2
fi

mode=${1:-}
if [ -z "$mode" ]; then
    printf '%s\n' 'OMB-003 本人确认验收（独立合成库）' '1. 批准   2. 拒绝   3. 取消系统认证   其他键. 退出'
    printf '请选择：'
    IFS= read -r choice || exit 2
    case "$choice" in
        1) mode=approve ;;
        2) mode=reject ;;
        3) mode=cancel ;;
        *) exit 0 ;;
    esac
fi

case "$mode" in
    approve) decision=APPROVE_RESULT; expected=APPROVE_RESULT ;;
    reject) decision=REJECT_RESULT; expected=REJECT_RESULT ;;
    cancel) decision=APPROVE_RESULT; expected=SYSTEM_CANCELLED ;;
    *) printf '%s\n' '用法：run_operator_presence_fixture.command approve|reject|cancel' >&2; exit 2 ;;
esac

export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$root:$root/src:$root/frozen_payload/source/src"
report=$(mktemp "$root/artifacts/operator-presence-fixture.XXXXXXXX")
set -- artifacts/omb-native-fixture "$decision"
if [ "$mode" = cancel ]; then
    printf '%s\n' '取消用例：在 AARS 审核窗口继续，再在系统认证弹窗点击取消。'
    set -- "$@" --expect-system-cancel
fi
if .venv/bin/python scripts/check_operator_presence_bridge.py "$@" >"$report"; then
    cat "$report"
    printf '报告：%s\n' "$report"
    .venv/bin/python -c 'import json,sys; sys.exit(json.load(open(sys.argv[1]))["result"] != sys.argv[2])' "$report" "$expected"
else
    cat "$report"
    printf '报告：%s\n' "$report"
    printf '%s\n' '未完成本人确认，未生成通过报告。' >&2
    exit 1
fi
