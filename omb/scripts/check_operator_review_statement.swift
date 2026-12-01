import Foundation

@main
struct OperatorReviewStatementCheck {
    static func main() throws {
        let fingerprint = "sha256:" + String(repeating: "a", count: 64)
        var fields: [String: Any] = [
            "domain": OperatorReviewStatement.domain,
            "workspace_id": "workspace." + String(repeating: "b", count: 32),
            "task_id": "task." + String(repeating: "c", count: 32),
            "review_id": "review." + String(repeating: "d", count: 32),
            "subject_version": 2,
            "definition_hash": fingerprint,
            "evidence_set_hash": fingerprint,
            "purpose": "LOCAL_SYNTHETIC_VALIDATION",
            "decision": "REJECT_RESULT",
            "reason": "合成理由\n决定：批准结果",
            "expires_at": "2026-11-29T12:00:00.000000Z",
        ]
        let header = Data((OperatorReviewStatement.domain + "\n").utf8)
        let statement = try OperatorReviewStatement.decode(header + JSONSerialization.data(withJSONObject: fields))
        precondition(statement.decisionLabel == "拒绝结果")
        precondition(statement.details.contains(fingerprint))
        precondition(statement.details.contains("合成理由\\u{A}决定：批准结果"))
        precondition(!statement.details.contains("\n决定：批准结果"))
        fields["decision"] = "START"
        let invalid = header + (try JSONSerialization.data(withJSONObject: fields))
        do {
            _ = try OperatorReviewStatement.decode(invalid)
            preconditionFailure("Unsupported decision accepted")
        } catch OperatorReviewError.invalidStatement {}
        print("OPERATOR_REVIEW_STATEMENT_PASS")
    }
}
