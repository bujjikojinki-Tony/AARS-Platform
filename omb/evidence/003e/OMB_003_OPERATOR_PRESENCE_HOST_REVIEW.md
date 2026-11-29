# OMB-003 本人在场审批事务接入

当前候选实现内部操作者流程。可信宿主准备一次性挑战，将审核内容与待签字节从同一决定生成，收到确认签名后交给现有事务完成复核和提交。取消时保持待审。此入口未注册到 MCP，也未部署为可调用的桌面服务。

新增四个隔离测试，覆盖批准、拒绝、取消和确认期间审核过期。测试使用明确标识的临时软件密钥。完整回归 336/336 通过。Apple Developer 签名身份已退出必验范围。

本轮状态为 `HOST_FLOW_PASS_NATIVE_PRESENCE_PENDING`。仍需连接原生逐次认证与受保护的本机信任绑定，证明 Bot 进程不能生成有效审批，再完成实际 MacBook 验收。当前部署审批仍锁定，正式冻结为 `BLOCKED`。

## 候选补丁

```diff
diff --git a/src/aars_task_manager/operator_presence.py b/src/aars_task_manager/operator_presence.py
new file mode 100644
index 0000000..b79b597
--- /dev/null
+++ b/src/aars_task_manager/operator_presence.py
@@ -0,0 +1,35 @@
+"""Orchestrate a result decision inside the trusted local operator process."""
+import base64
+from dataclasses import asdict
+from types import MappingProxyType
+from uuid import uuid4
+
+from .approval_receipts import DOMAIN, _signed_bytes
+from .domain import canonical, text
+from .errors import TaskError
+
+
+def decide_result(store, confirm_and_sign, *, task_id, expected_version, decision, reason):
+    """The trusted host supplies the UI and hardware signer, never the Bot."""
+    text(reason, 2000)
+    key = str(uuid4())
+    challenge, nonce = store.prepare(task_id, expected_version=expected_version,
+                                     idempotency_key=key, decision=decision)
+    statement = asdict(challenge.subject)
+    del statement['review_expires_at']
+    statement.update(domain=DOMAIN, decision=challenge.decision, control_action=None,
+                     reason=reason, nonce=nonce, issued_at=challenge.issued_at,
+                     expires_at=challenge.expires_at, key_id=challenge.key_id,
+                     algorithm='ECDSA_P256_SHA256_DER')
+    signing_bytes = _signed_bytes(statement)
+    display = MappingProxyType({field: statement[field] for field in (
+        'workspace_id', 'task_id', 'review_id', 'subject_version', 'definition_hash',
+        'evidence_set_hash', 'purpose', 'decision', 'reason', 'expires_at',
+    )})
+    signature = confirm_and_sign(display, signing_bytes)
+    if signature is None:
+        return None
+    if type(signature) is not bytes or not 1 <= len(signature) <= 72:
+        raise TaskError('APPROVAL_INVALID_SIGNATURE')
+    receipt = {**statement, 'signature_base64': base64.b64encode(signature).decode('ascii')}
+    return store.submit(canonical(receipt).encode('utf-8'), idempotency_key=key)
diff --git a/tests/test_operator_presence.py b/tests/test_operator_presence.py
new file mode 100644
index 0000000..8d9903e
--- /dev/null
+++ b/tests/test_operator_presence.py
@@ -0,0 +1,58 @@
+import json
+
+from cryptography.hazmat.primitives import hashes
+from cryptography.hazmat.primitives.asymmetric import ec
+import pytest
+
+from aars_task_manager.errors import TaskError
+from aars_task_manager.operator_presence import decide_result
+from tests.test_approval_transactions import counts, setup
+
+
+@pytest.mark.parametrize('decision,state', [
+    ('APPROVE_RESULT', 'COMPLETED'),
+    ('REJECT_RESULT', 'REJECTED'),
+])
+def test_operator_display_matches_signed_result(system, decision, state):
+    store, review, signer = setup(system)
+    before = counts(system['repo'])
+
+    def confirm(display, signing_bytes):
+        statement = json.loads(signing_bytes.split(b'\n', 1)[1])
+        assert all(statement[name] == value for name, value in display.items())
+        assert display['decision'] == decision
+        assert display['subject_version'] == review['subject_version']
+        assert display['evidence_set_hash'] == review['evidence_set_hash']
+        return signer.sign(signing_bytes, ec.ECDSA(hashes.SHA256()))
+
+    result = decide_result(store, confirm, task_id=review['task_id'],
+                           expected_version=review['subject_version'], decision=decision,
+                           reason='Synthetic operator confirmation')
+    assert result['decision'] == decision
+    assert counts(system['repo']) == tuple(value + 1 for value in before)
+    assert system['manager'].get(review['task_id'])['data']['task']['state'] == state
+
+
+def test_operator_cancel_commits_no_decision_or_event(system):
+    store, review, _ = setup(system)
+    challenges, decisions, events, revisions = counts(system['repo'])
+    assert decide_result(store, lambda display, message: None, task_id=review['task_id'],
+                         expected_version=review['subject_version'], decision='APPROVE_RESULT',
+                         reason='Synthetic cancellation') is None
+    assert counts(system['repo']) == (challenges + 1, decisions, events, revisions)
+    assert system['manager'].get(review['task_id'])['data']['task']['state'] == 'REVIEW_PENDING'
+
+
+def test_operator_confirmation_that_outlives_challenge_is_rejected(system):
+    store, review, signer = setup(system)
+    challenges, decisions, events, revisions = counts(system['repo'])
+
+    def delayed_signature(display, message):
+        system['clock'].advance(121)
+        return signer.sign(message, ec.ECDSA(hashes.SHA256()))
+
+    with pytest.raises(TaskError, match='^REVIEW_STALE$'):
+        decide_result(store, delayed_signature, task_id=review['task_id'],
+                      expected_version=review['subject_version'], decision='APPROVE_RESULT',
+                      reason='Synthetic expired confirmation')
+    assert counts(system['repo']) == (challenges + 1, decisions, events, revisions)
```
