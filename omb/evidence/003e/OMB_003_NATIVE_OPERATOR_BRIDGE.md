# OMB-003 原生本人审批桥接补验

隔离合成审核驱动连接原生 Swift 确认组件和现有审批事务。原生进程启动后输出当次临时公钥，并通过私有标准输入管道接收一份待签收据内容。界面直接读取待签内容。现有事务验证返回的签名、当前版本及挑战后方可保存决定。测试用公钥登记只存在于临时 SQLite 夹具。

Swift 编译及 Python、shell 语法检查通过。本机执行到原生组件启动时，现有终端会话报告 Secure Enclave 密钥不可用，未返回公钥、未进入认证弹窗，正式结果为 `DESKTOP_PRESENCE_PENDING`。

桌面 Terminal 使用 `scripts/run_operator_presence_fixture.command approve|reject|cancel` 测试。批准、拒绝和取消各使用独立合成数据库。脚本核对实际结果与所选用例，错误或不一致返回非零。生产信任登记和 Bot 进程隔离单独验收。Apple Developer 代码签名不属于本轮验收要求。

```diff
diff --git a/scripts/operator_presence_fixture_app.swift b/scripts/operator_presence_fixture_app.swift
new file mode 100644
index 0000000..aaabb85
--- /dev/null
+++ b/scripts/operator_presence_fixture_app.swift
@@ -0,0 +1,28 @@
+import AppKit
+import Darwin
+import Foundation
+
+@main
+struct OperatorPresenceFixtureApp {
+    @MainActor
+    static func main() {
+        do {
+            let signer = try OperatorPresenceSigner()
+            print(signer.publicPoint.base64EncodedString())
+            fflush(nil)
+            guard let line = readLine(), line.utf8.count <= 21_848,
+                  let message = Data(base64Encoded: line) else { return }
+            let app = NSApplication.shared
+            app.setActivationPolicy(.regular)
+            app.activate()
+            let signature = try signer.confirm(message)
+            print(signature?.base64EncodedString() ?? "CANCELLED")
+            fflush(nil)
+        } catch {
+            let failure = error as NSError
+            FileHandle.standardError.write(
+                Data("NATIVE_FIXTURE_ERROR \(failure.domain) \(failure.code)\n".utf8))
+            exit(2)
+        }
+    }
+}
diff --git a/scripts/check_operator_presence_bridge.py b/scripts/check_operator_presence_bridge.py
new file mode 100644
index 0000000..fe957af
--- /dev/null
+++ b/scripts/check_operator_presence_bridge.py
@@ -0,0 +1,102 @@
+"""Run one real native confirmation against a disposable synthetic review."""
+import argparse
+import base64
+import hashlib
+import json
+from pathlib import Path
+import selectors
+import subprocess
+import tempfile
+import time
+
+from aars_task_manager import Binding, Repository, State, TaskRuntime
+from aars_task_manager.approval_enrollment import EnrollmentAnchor
+from aars_task_manager.approval_transactions import ResultDecisionStore
+from aars_task_manager.domain import new_id, stamp
+from aars_task_manager.mcp_server import ToolAdapter, protected_roots
+from aars_task_manager.operator_presence import decide_result
+from aars_task_manager.service import Clock
+from tests.support import seed_precondition
+from tests.test_review_gate import request_args
+
+
+def line(pipe, timeout):
+    with selectors.DefaultSelector() as ready:
+        ready.register(pipe, selectors.EVENT_READ)
+        if not ready.select(timeout):
+            raise TimeoutError('Native fixture stopped responding')
+        result = pipe.readline(256)
+    if not result.endswith(b'\n'):
+        raise RuntimeError('Native fixture protocol ended before a complete response')
+    return result.rstrip(b'\n')
+
+
+def run(binary, decision):
+    clock = Clock()
+    binding = Binding(new_id('binding'), new_id('principal'),
+                      ('task.create', 'task.read', 'task.work', 'evidence.link', 'review.request'))
+    workspace = new_id('workspace')
+    with tempfile.TemporaryDirectory(prefix='omb-operator-fixture-') as temporary:
+        directory = Path(temporary).resolve()
+        repo = Repository.create(directory / 'tasks.sqlite', allowed_root=directory,
+                                 protected_roots=protected_roots(), workspace_id=workspace,
+                                 bindings=(binding,), created_at=stamp(clock.now()))
+        with TaskRuntime(repo, clock=clock) as runtime:
+            manager = runtime.manager(binding.binding_id)
+            fixture = runtime.register_frozen_fixture()
+            task, attempt = seed_precondition(repo, manager, State.RUNNING, clock)
+            linked = manager.execute('evidence_link', {
+                **request_args(task, attempt), 'snapshot_id': fixture['evidence_snapshot_id'],
+            })
+            adapter = ToolAdapter(manager)
+            request = adapter.call('aars_task_review_request_v1', request_args(linked['data']['task'], attempt))
+            assert request['ok'] and request['execution_authorized'] is False
+            review = request['data']['review']
+            assert 'submit_receipt' not in adapter.inputs and 'prepare_challenge' not in adapter.inputs
+            with subprocess.Popen([str(binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as native:
+                try:
+                    point = base64.b64decode(line(native.stdout, 15), validate=True)
+                    if len(point) != 65 or point[0] != 4:
+                        raise RuntimeError('Invalid public point from native fixture')
+                    instance = repo.read(lambda db: db.execute('SELECT db_instance_id FROM workspaces').fetchone()[0])
+                    anchor = EnrollmentAnchor(workspace, instance, new_id('principal'), 'native-synthetic-fixture',
+                                              'sha256:' + hashlib.sha256(point).hexdigest())
+                    # Active pin is confined to this disposable fixture; production enrollment is separate.
+                    repo.write(lambda db: db.execute('INSERT INTO result_operator_pins VALUES (?,?,?,?,?,1)',
+                        (workspace, anchor.operator_id, anchor.key_id, point, anchor.pin_sha256)))
+                    store = ResultDecisionStore(repo, boot_id=runtime.boot_id, anchor=anchor,
+                                                now=clock.now, monotonic_now=time.monotonic)
+
+                    def confirm(display, message):
+                        native.stdin.write(base64.b64encode(message) + b'\n')
+                        native.stdin.flush()
+                        reply = line(native.stdout, 125)
+                        if reply == b'CANCELLED':
+                            return None
+                        return base64.b64decode(reply, validate=True)
+
+                    result = decide_result(store, confirm, task_id=review['task_id'],
+                                           expected_version=review['subject_version'], decision=decision,
+                                           reason='合成审核夹具。不会批准实际任务。')
+                    if native.wait(timeout=5) != 0:
+                        raise RuntimeError('Native fixture exited with an error')
+                finally:
+                    if native.poll() is None:
+                        native.kill()
+                        native.wait(timeout=5)
+            state = manager.get(review['task_id'])['data']['task']['state']
+            decisions = repo.read(lambda db: db.execute('SELECT count(*) FROM result_approval_decisions').fetchone()[0])
+            expected = 'REVIEW_PENDING' if result is None else {
+                'APPROVE_RESULT': 'COMPLETED', 'REJECT_RESULT': 'REJECTED',
+            }[decision]
+            assert state == expected and decisions == int(result is not None) and repo.check_integrity()
+            return {'scope': 'DISPOSABLE_SYNTHETIC_REVIEW', 'result': 'CANCELLED' if result is None else decision,
+                    'task_state': state, 'decisions': decisions, 'production_enrollment': 'NOT_RUN'}
+
+
+if __name__ == '__main__':
+    parser = argparse.ArgumentParser(description=__doc__)
+    parser.add_argument('binary', type=Path)
+    parser.add_argument('decision', choices=('APPROVE_RESULT', 'REJECT_RESULT'))
+    args = parser.parse_args()
+    print(json.dumps(run(args.binary.resolve(strict=True), args.decision), indent=2))
diff --git a/scripts/run_operator_presence_fixture.command b/scripts/run_operator_presence_fixture.command
new file mode 100755
index 0000000..1f9fb8e
--- /dev/null
+++ b/scripts/run_operator_presence_fixture.command
@@ -0,0 +1,32 @@
+#!/bin/sh
+set -eu
+umask 077
+root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
+cd "$root"
+
+if [ ! -t 0 ] || [ ! -x artifacts/omb-native-fixture ]; then
+    printf '%s\n' '请在 Mac 桌面终端运行。需要先构建原生合成验收组件。' >&2
+    exit 2
+fi
+
+case "${1:-}" in
+    approve) decision=APPROVE_RESULT; expected=APPROVE_RESULT ;;
+    reject) decision=REJECT_RESULT; expected=REJECT_RESULT ;;
+    cancel) decision=APPROVE_RESULT; expected=CANCELLED ;;
+    *) printf '%s\n' '用法：run_operator_presence_fixture.command approve|reject|cancel' >&2; exit 2 ;;
+esac
+
+export PYTHONDONTWRITEBYTECODE=1
+export PYTHONPATH="$root:$root/src:$root/frozen_payload/source/src"
+report=$(mktemp "$root/artifacts/operator-presence-fixture.XXXXXXXX")
+if [ "$1" = cancel ]; then
+    printf '%s\n' '取消用例：在 AARS 审核窗口继续，再在系统认证弹窗点击取消。'
+fi
+if .venv/bin/python scripts/check_operator_presence_bridge.py artifacts/omb-native-fixture "$decision" >"$report"; then
+    cat "$report"
+    printf '报告：%s\n' "$report"
+    .venv/bin/python -c 'import json,sys; sys.exit(json.load(open(sys.argv[1]))["result"] != sys.argv[2])' "$report" "$expected"
+else
+    printf '%s\n' '未完成本人确认，未生成通过报告。' >&2
+    exit 1
+fi
```
