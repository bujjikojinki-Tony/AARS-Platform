import AppKit
import Darwin
import Foundation

@main
struct OperatorPresenceFixtureApp {
    @MainActor
    static func main() {
        do {
            let signer = try OperatorPresenceSigner()
            print(signer.publicPoint.base64EncodedString())
            fflush(nil)
            guard let line = readLine(), line.utf8.count <= 21_848,
                  let message = Data(base64Encoded: line) else { return }
            let app = NSApplication.shared
            app.setActivationPolicy(.regular)
            app.activate()
            switch try signer.confirm(message) {
            case .signed(let signature): print(signature.base64EncodedString())
            case .reviewCancelled: print("REVIEW_CANCELLED")
            case .systemCancelled: print("SYSTEM_CANCELLED")
            }
            fflush(nil)
        } catch {
            let failure = error as NSError
            FileHandle.standardError.write(
                Data("NATIVE_FIXTURE_ERROR \(failure.domain) \(failure.code)\n".utf8))
            exit(2)
        }
    }
}
