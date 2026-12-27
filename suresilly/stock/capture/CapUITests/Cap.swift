import XCTest
// Types each sample into Apple's own Messages app and photographs the side that receives it.
// Job file (host path): [{"id":"power-1","messages":["...","..."]}]. Pictures go to the same folder as <id>.png
final class Cap: XCTestCase {
    struct Job: Codable { let id: String; let messages: [String] }
    let app = XCUIApplication(bundleIdentifier: "com.apple.MobileSMS")
    func testCapture() throws {
        continueAfterFailure = true
        let dir = ProcessInfo.processInfo.environment["CAP_DIR"]!
        let jobs = try JSONDecoder().decode([Job].self, from: Data(contentsOf: URL(fileURLWithPath: dir + "/jobs.json")))
        for j in jobs where !FileManager.default.fileExists(atPath: "\(dir)/\(j.id).png") {
            for go in 1...3 { if shoot(j, dir) { print("CAP ok \(j.id) try \(go)"); break } else { print("CAP again \(j.id) try \(go)") } }
        }
    }
    func shoot(_ j: Job, _ dir: String) -> Bool {
        app.terminate(); app.launch()                              // a restart empties every chat
        for _ in 0..<4 { let b = app.buttons.matching(NSPredicate(format: "label IN {'OK','Continue'}")).firstMatch; if b.waitForExistence(timeout: 1.2) { b.tap() } else { break } }
        let cells = app.collectionViews.cells
        guard cells.element(boundBy: 1).waitForExistence(timeout: 8) else { return false }
        cells.element(boundBy: 0).tap()
        let f = app.textFields.firstMatch.exists ? app.textFields.firstMatch : app.descendants(matching: .any)["messageBodyField"].firstMatch
        guard f.waitForExistence(timeout: 6) else { return false }
        f.tap()
        let tip = app.buttons.matching(identifier: "Continue").firstMatch; if tip.waitForExistence(timeout: 0.8) { tip.tap() }
        for m in j.messages {
            f.typeText(m)
            guard (f.value as? String) == m else { print("CAP typed", f.value ?? ""); return false }
            let s = app.buttons["Send"]; guard s.waitForExistence(timeout: 4) else { return false }
            s.tap()
            guard app.textViews.matching(NSPredicate(format: "value == %@", m)).firstMatch.waitForExistence(timeout: 6) else { return false }
            Thread.sleep(forTimeInterval: 0.5)
        }
        app.buttons["BackButton"].firstMatch.tap()
        guard cells.element(boundBy: 1).waitForExistence(timeout: 6) else { return false }
        Thread.sleep(forTimeInterval: 0.6)
        cells.element(boundBy: 1).tap()
        guard app.buttons["Report Spam"].waitForExistence(timeout: 6) else { return false }
        Thread.sleep(forTimeInterval: 1.2)
        let got = app.textViews.allElementsBoundByIndex.compactMap { $0.value as? String }
        guard got.filter({ j.messages.contains($0) }) == j.messages else { print("CAP got", got); return false }
        try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "\(dir)/\(j.id).png"))
        return true
    }
}
