import XCTest

final class MobileJourneyTests: XCTestCase {
    func testChapterOpensAndSurvivesRelaunch() {
        let app = XCUIApplication()
        XCUIDevice.shared.orientation = .landscapeLeft
        app.launch()
        let play = app.buttons["Play Shroud"].firstMatch
        XCTAssertTrue(play.waitForExistence(timeout: 15))
        play.tap()
        let entry = app.buttons.matching(NSPredicate(format: "label == %@ OR label == %@", "Play locally", "Lantern trail")).firstMatch
        XCTAssertTrue(entry.waitForExistence(timeout: 75))
        let intro = app.buttons["Play locally"].firstMatch
        if intro.exists { intro.tap() }
        let trail = app.buttons["Lantern trail"].firstMatch
        guard trail.waitForExistence(timeout: 75) else {
            XCTFail("Startup screen: \(app.webViews.firstMatch.staticTexts.allElementsBoundByIndex.map(\.label))")
            return
        }
        trail.tap()
        // WebKit replaces the action list asynchronously. Wait for either legitimate
        // destination before choosing the branch, including on an existing save.
        let chapter = app.buttons.matching(NSPredicate(format: "label IN %@",
            ["Start chapter", "Resume chapter", "Replay chapter"])).firstMatch
        guard chapter.waitForExistence(timeout: 30) else {
            XCTFail("Atlas actions: \(app.webViews.firstMatch.buttons.allElementsBoundByIndex.map(\.label))")
            return
        }
        chapter.tap()
        let game = app.descendants(matching: .any).matching(identifier: "Shroud game").firstMatch
        XCTAssertTrue(game.waitForExistence(timeout: 15))
        let controls = game.coordinate(withNormalizedOffset: CGVector(dx: 0.11, dy: 0.74))
        controls.press(forDuration: 0.1, thenDragTo: controls.withOffset(CGVector(dx: 36, dy: 0)))
        game.coordinate(withNormalizedOffset: CGVector(dx: 0.81, dy: 0.75)).tap()
        let capture = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        capture.name = "Gameplay after movement"
        capture.lifetime = .keepAlways
        add(capture)
        // Return to the home screen while in a real room. The iOS scene callback checkpoints it.
        XCUIDevice.shared.press(.home)
        app.activate()
        app.terminate()
        app.launch()
        let reopen = app.buttons["Play Shroud"].firstMatch
        guard reopen.waitForExistence(timeout: 45) else {
            XCTFail("The opening screen did not return after relaunch: \(app.webViews.firstMatch.staticTexts.allElementsBoundByIndex.map(\.label))")
            return
        }
        reopen.tap()
        let saved = app.buttons["Continue journey"].firstMatch
        XCTAssertTrue(saved.waitForExistence(timeout: 75))
        saved.tap()
        XCTAssertTrue(game.waitForExistence(timeout: 15))
    }
}
