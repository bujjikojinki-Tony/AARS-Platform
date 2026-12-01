import AppKit
import CryptoKit
import Foundation
import LocalAuthentication
import Security

enum OperatorReviewError: Error {
    case invalidStatement
    case hardwareUnavailable
}

struct OperatorReviewStatement: Decodable {
    static let domain = "AARS-OMB-TASK-APPROVAL-V1"
    private static let decisions = [
        "APPROVE_RESULT": "批准结果",
        "REJECT_RESULT": "拒绝结果",
        "REQUEST_CHANGES": "要求修改",
    ]

    let domain: String
    let workspace_id: String
    let task_id: String
    let review_id: String
    let subject_version: Int
    let definition_hash: String
    let evidence_set_hash: String
    let purpose: String
    let decision: String
    let reason: String
    let expires_at: String

    static func decode(_ bytes: Data) throws -> Self {
        let header = Data((domain + "\n").utf8)
        guard bytes.count <= 16_384, bytes.starts(with: header) else {
            throw OperatorReviewError.invalidStatement
        }
        let body = Data(bytes.dropFirst(header.count))
        let record = try JSONDecoder().decode(Self.self, from: body)
        guard record.domain == domain, decisions[record.decision] != nil,
              record.subject_version > 0,
              record.purpose == "LOCAL_SYNTHETIC_VALIDATION",
              matches(record.workspace_id, #"^workspace\.[0-9a-f]{32}$"#),
              matches(record.task_id, #"^task\.[0-9a-f]{32}$"#),
              matches(record.review_id, #"^review\.[0-9a-f]{32}$"#),
              [record.definition_hash, record.evidence_set_hash].allSatisfy({
                  matches($0, #"^sha256:[0-9a-f]{64}$"#)
              }),
              matches(record.expires_at, #"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+Z$"#)
        else { throw OperatorReviewError.invalidStatement }
        return record
    }

    private static func matches(_ value: String, _ expression: String) -> Bool {
        value.range(of: expression, options: [.regularExpression, .anchored]) == value.startIndex..<value.endIndex
    }

    var decisionLabel: String { Self.decisions[decision] ?? decision }

    var details: String {
        let safeReason = reason.unicodeScalars.map { scalar in
            switch scalar.properties.generalCategory {
            case .control, .format, .lineSeparator, .paragraphSeparator:
                return String(format: "\\u{%X}", scalar.value)
            default:
                return String(scalar)
            }
        }.joined()
        return """
        决定：\(decisionLabel)
        工作区：\(workspace_id)
        任务：\(task_id)
        审核：\(review_id)
        版本：\(subject_version)
        定义指纹：\(definition_hash)
        证据集合指纹：\(evidence_set_hash)
        用途：\(purpose)
        到期时间（UTC）：\(expires_at)
        理由：\(safeReason)
        """
    }
}

@MainActor
final class OperatorPresenceSigner {
    enum Confirmation {
        case signed(Data)
        case reviewCancelled
        case systemCancelled
    }
    private let sealedKey: Data
    let publicPoint: Data

    init() throws {
        guard SecureEnclave.isAvailable,
              let access = SecAccessControlCreateWithFlags(nil, kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
                                                          [.privateKeyUsage, .userPresence], nil)
        else { throw OperatorReviewError.hardwareUnavailable }
        let creator = context(interactive: false)
        defer { creator.invalidate() }
        let key = try SecureEnclave.P256.Signing.PrivateKey(compactRepresentable: false,
                                                            accessControl: access, authenticationContext: creator)
        sealedKey = key.dataRepresentation
        publicPoint = key.publicKey.x963Representation
    }

    func confirm(_ bytes: Data) throws -> Confirmation {
        let review = try OperatorReviewStatement.decode(bytes)
        let panel = NSAlert()
        panel.messageText = "AARS 本人审批"
        panel.informativeText = review.details
        panel.addButton(withTitle: "取消")
        panel.addButton(withTitle: "认证并\(review.decisionLabel)")
        guard panel.runModal() == .alertSecondButtonReturn else { return .reviewCancelled }

        let auth = context(interactive: true, reason: "AARS \(review.decisionLabel)：\(review.task_id) v\(review.subject_version)")
        defer { auth.invalidate() }
        do {
            let key = try SecureEnclave.P256.Signing.PrivateKey(dataRepresentation: sealedKey,
                                                               authenticationContext: auth)
            return .signed(try key.signature(for: bytes).derRepresentation)
        } catch {
            if authenticationError(error as NSError, expectedLA: .userCancel,
                                   expectedSec: errSecUserCanceled) != nil { return .systemCancelled }
            throw error
        }
    }
}
