# OMB-003 原生本人确认组件

已编译原生审批组件并执行审核文本检查。界面字段直接从待签字节解析，显示决定、任务与审核标识、版本、用途、证据指纹、截止时间和理由。取消是默认按钮。理由中的换行和控制字符作为文字显示，未知决定被拒绝。

组件在内存中生成受 Secure Enclave 用户在场约束的临时 P-256 密钥。每次签署创建新的认证上下文，关闭复用时限，并在结束后销毁上下文。界面取消或系统返回用户取消时，不返回签名。组件没有 MCP 或独立命令入口。

Swift 实际构建和审核文本检查通过，输出 `OPERATOR_REVIEW_STATEMENT_PASS`。本次可执行检查仅调用文本解析与呈现逻辑。Secure Enclave 交互、正式宿主桥接及 Bot 进程权限隔离仍需完成。Apple Developer 证书不属于当前验收条件，正式冻结保持 `BLOCKED`。

## 候选补丁

```diff
diff --git a/scripts/operator_presence_signer.swift b/scripts/operator_presence_signer.swift
new file mode 100644
index 0000000..05a29f8
--- /dev/null
+++ b/scripts/operator_presence_signer.swift
@@ -0,0 +1,122 @@
+import AppKit
+import CryptoKit
+import Foundation
+import LocalAuthentication
+import Security
+
+enum OperatorReviewError: Error {
+    case invalidStatement
+    case hardwareUnavailable
+}
+
+struct OperatorReviewStatement: Decodable {
+    static let domain = "AARS-OMB-TASK-APPROVAL-V1"
+    private static let decisions = [
+        "APPROVE_RESULT": "批准结果",
+        "REJECT_RESULT": "拒绝结果",
+        "REQUEST_CHANGES": "要求修改",
+    ]
+
+    let domain: String
+    let workspace_id: String
+    let task_id: String
+    let review_id: String
+    let subject_version: Int
+    let definition_hash: String
+    let evidence_set_hash: String
+    let purpose: String
+    let decision: String
+    let reason: String
+    let expires_at: String
+
+    static func decode(_ bytes: Data) throws -> Self {
+        let header = Data((domain + "\n").utf8)
+        guard bytes.count <= 16_384, bytes.starts(with: header) else {
+            throw OperatorReviewError.invalidStatement
+        }
+        let body = Data(bytes.dropFirst(header.count))
+        let record = try JSONDecoder().decode(Self.self, from: body)
+        guard record.domain == domain, decisions[record.decision] != nil,
+              record.subject_version > 0,
+              record.purpose == "LOCAL_SYNTHETIC_VALIDATION",
+              matches(record.workspace_id, #"^workspace\.[0-9a-f]{32}$"#),
+              matches(record.task_id, #"^task\.[0-9a-f]{32}$"#),
+              matches(record.review_id, #"^review\.[0-9a-f]{32}$"#),
+              [record.definition_hash, record.evidence_set_hash].allSatisfy({
+                  matches($0, #"^sha256:[0-9a-f]{64}$"#)
+              }),
+              matches(record.expires_at, #"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+Z$"#)
+        else { throw OperatorReviewError.invalidStatement }
+        return record
+    }
+
+    private static func matches(_ value: String, _ expression: String) -> Bool {
+        value.range(of: expression, options: [.regularExpression, .anchored]) == value.startIndex..<value.endIndex
+    }
+
+    var decisionLabel: String { Self.decisions[decision] ?? decision }
+
+    var details: String {
+        let safeReason = reason.unicodeScalars.map { scalar in
+            switch scalar.properties.generalCategory {
+            case .control, .format, .lineSeparator, .paragraphSeparator:
+                return String(format: "\\u{%X}", scalar.value)
+            default:
+                return String(scalar)
+            }
+        }.joined()
+        return """
+        决定：\(decisionLabel)
+        工作区：\(workspace_id)
+        任务：\(task_id)
+        审核：\(review_id)
+        版本：\(subject_version)
+        定义指纹：\(definition_hash)
+        证据集合指纹：\(evidence_set_hash)
+        用途：\(purpose)
+        到期时间（UTC）：\(expires_at)
+        理由：\(safeReason)
+        """
+    }
+}
+
+@MainActor
+final class OperatorPresenceSigner {
+    private let sealedKey: Data
+    let publicPoint: Data
+
+    init() throws {
+        guard SecureEnclave.isAvailable,
+              let access = SecAccessControlCreateWithFlags(nil, kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
+                                                          [.privateKeyUsage, .userPresence], nil)
+        else { throw OperatorReviewError.hardwareUnavailable }
+        let creator = context(interactive: false)
+        defer { creator.invalidate() }
+        let key = try SecureEnclave.P256.Signing.PrivateKey(compactRepresentable: false,
+                                                            accessControl: access, authenticationContext: creator)
+        sealedKey = key.dataRepresentation
+        publicPoint = key.publicKey.x963Representation
+    }
+
+    func confirm(_ bytes: Data) throws -> Data? {
+        let review = try OperatorReviewStatement.decode(bytes)
+        let panel = NSAlert()
+        panel.messageText = "AARS 本人审批"
+        panel.informativeText = review.details
+        panel.addButton(withTitle: "取消")
+        panel.addButton(withTitle: "认证并\(review.decisionLabel)")
+        guard panel.runModal() == .alertSecondButtonReturn else { return nil }
+
+        let auth = context(interactive: true, reason: "AARS \(review.decisionLabel)：\(review.task_id) v\(review.subject_version)")
+        defer { auth.invalidate() }
+        do {
+            let key = try SecureEnclave.P256.Signing.PrivateKey(dataRepresentation: sealedKey,
+                                                               authenticationContext: auth)
+            return try key.signature(for: bytes).derRepresentation
+        } catch {
+            if authenticationError(error as NSError, expectedLA: .userCancel,
+                                   expectedSec: errSecUserCanceled) != nil { return nil }
+            throw error
+        }
+    }
+}
diff --git a/scripts/check_operator_review_statement.swift b/scripts/check_operator_review_statement.swift
new file mode 100644
index 0000000..c78626f
--- /dev/null
+++ b/scripts/check_operator_review_statement.swift
@@ -0,0 +1,34 @@
+import Foundation
+
+@main
+struct OperatorReviewStatementCheck {
+    static func main() throws {
+        let fingerprint = "sha256:" + String(repeating: "a", count: 64)
+        var fields: [String: Any] = [
+            "domain": OperatorReviewStatement.domain,
+            "workspace_id": "workspace." + String(repeating: "b", count: 32),
+            "task_id": "task." + String(repeating: "c", count: 32),
+            "review_id": "review." + String(repeating: "d", count: 32),
+            "subject_version": 2,
+            "definition_hash": fingerprint,
+            "evidence_set_hash": fingerprint,
+            "purpose": "LOCAL_SYNTHETIC_VALIDATION",
+            "decision": "REJECT_RESULT",
+            "reason": "合成理由\n决定：批准结果",
+            "expires_at": "2026-11-29T12:00:00.000000Z",
+        ]
+        let header = Data((OperatorReviewStatement.domain + "\n").utf8)
+        let statement = try OperatorReviewStatement.decode(header + JSONSerialization.data(withJSONObject: fields))
+        precondition(statement.decisionLabel == "拒绝结果")
+        precondition(statement.details.contains(fingerprint))
+        precondition(statement.details.contains("合成理由\\u{A}决定：批准结果"))
+        precondition(!statement.details.contains("\n决定：批准结果"))
+        fields["decision"] = "START"
+        let invalid = header + (try JSONSerialization.data(withJSONObject: fields))
+        do {
+            _ = try OperatorReviewStatement.decode(invalid)
+            preconditionFailure("Unsupported decision accepted")
+        } catch OperatorReviewError.invalidStatement {}
+        print("OPERATOR_REVIEW_STATEMENT_PASS")
+    }
+}
```
