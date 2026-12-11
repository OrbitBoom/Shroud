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
        let resume = app.buttons["Resume chapter"].firstMatch
        if resume.exists { resume.tap() }
        else { app.buttons["Start chapter"].firstMatch.tap() }
        let game = app.descendants(matching: .any).matching(identifier: "Shroud game").firstMatch
        XCTAssertTrue(game.waitForExistence(timeout: 15))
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
