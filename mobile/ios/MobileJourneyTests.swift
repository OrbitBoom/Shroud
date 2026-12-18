import XCTest

final class MobileJourneyTests: XCTestCase {
    #if targetEnvironment(macCatalyst) || os(macOS)
    func testMacKeys() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-story-test","-story.intro","YES","-trail1.mute","YES"]
        app.launch()
        let play = app.buttons["Start journey"].firstMatch
        XCTAssertTrue(play.waitForExistence(timeout:15))
        play.click()
        XCTAssertTrue(app.buttons["Continue"].waitForExistence(timeout:12))
        app.buttons["Continue"].click()
        let keys = app.staticTexts.matching(NSPredicate(format:"label CONTAINS 'WASD'")).firstMatch
        XCTAssertTrue(keys.waitForExistence(timeout:15))
        app.typeKey("k",modifierFlags:[])
        let hit = app.staticTexts.matching(NSPredicate(format:"label CONTAINS '2 left'")).firstMatch
        XCTAssertTrue(hit.waitForExistence(timeout:8))
        app.typeKey("m",modifierFlags:[])
        XCTAssertTrue(app.buttons["Resume"].firstMatch.waitForExistence(timeout:8))
    }
    #else
    func testNewPlayer() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-story-test","-trail1.lit","4","-trail1.mute","YES"]
        app.launch()
        func tap(_ name: String) {
            let button = app.buttons[name].firstMatch
            XCTAssertTrue(button.waitForExistence(timeout:12),name)
            button.tap()
        }
        tap("Profile")
        tap("Switch player")
        tap("New profile")
        // iOS may present one-time keyboard onboarding above the profile dialog.
        let intro = app.buttons["Continue"].firstMatch
        if intro.waitForExistence(timeout:3) && intro.isHittable { intro.tap() }
        tap("Start fresh")
        XCTAssertTrue(app.staticTexts.matching(NSPredicate(format:"label CONTAINS 'Drag the pad'")).firstMatch.waitForExistence(timeout:15))
        tap("Pause")
        tap("Switch player")
        let first = app.buttons.matching(NSPredicate(format:"label CONTAINS 'Player 1'")).firstMatch
        XCTAssertTrue(first.waitForExistence(timeout:8))
        first.tap()
        XCTAssertTrue(app.buttons["Open chest"].waitForExistence(timeout:8))
    }
    func testWardrobe() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-story-test","-story.intro","YES","-trail1.mute","YES"]
        app.launch()
        func tap(_ name: String) {
            let control = app.buttons[name].firstMatch
            XCTAssertTrue(control.waitForExistence(timeout:15),name)
            control.tap()
        }
        func capture(_ name: String) {
            Thread.sleep(forTimeInterval:0.85) // Capture the action after the opening turn.
            let shot = XCTAttachment(screenshot:XCUIScreen.main.screenshot())
            shot.name = name
            shot.lifetime = .keepAlways
            add(shot)
        }
        tap("Customize")
        XCTAssertTrue(app.buttons["Equipped"].exists)
        let origin = app.coordinate(withNormalizedOffset:CGVector(dx:0.34,dy:0.56))
        origin.press(forDuration:0.12,thenDragTo:origin.withOffset(CGVector(dx:-120,dy:0)))
        let locked = app.buttons["Find in chests"].firstMatch
        XCTAssertTrue(locked.waitForExistence(timeout:6))
        XCTAssertFalse(locked.isEnabled)
        capture("Crimson preview")
        tap("Turn")
        tap("Ronin")
        tap("Blade")
        tap("Frost Blade")
        XCTAssertFalse(app.buttons["Ronin · 10% per chest"].isEnabled)
        capture("Frost lash")
        tap("Ink")
        tap("Star")
        tap("Iris Star")
        capture("Star preview")
        tap("Trail")
        tap("Next skin")
        capture("Trail preview")
        tap("Home")
        tap("Customize")
        XCTAssertTrue(app.buttons["Equipped"].exists)
        XCTAssertEqual(app.buttons["Original Outfit"].value as? String,"Equipped")
        tap("Chest rewards")
        tap("Done")
    }
    func testAimedPads() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-story-test","-story.intro","YES"]
        app.launch()
        func tap(_ label: String) {
            let control = app.buttons[label]
            XCTAssertTrue(control.waitForExistence(timeout:12))
            control.tap()
        }
        func drag(_ label: String, dx: CGFloat, dy: CGFloat) {
            let control = app.buttons[label]
            XCTAssertTrue(control.waitForExistence(timeout:12))
            let center = control.coordinate(withNormalizedOffset:CGVector(dx:0.5,dy:0.5))
            center.press(forDuration:0.3,thenDragTo:center.withOffset(CGVector(dx:dx,dy:dy)),withVelocity:.fast,thenHoldForDuration:1.6)
        }
        tap("Start journey")
        tap("Continue")
        drag("Throw",dx:44,dy:12)
        let second = app.staticTexts.matching(NSPredicate(format:"label CONTAINS '2 left'")).firstMatch
        XCTAssertTrue(second.waitForExistence(timeout:10))
        drag("Dash",dx:-58,dy:-25)
        tap("Map")
        XCTAssertTrue(app.buttons["Resume"].waitForExistence(timeout:6))
        let shot = XCTAttachment(screenshot:XCUIScreen.main.screenshot())
        shot.name = "After aimed dash"
        shot.lifetime = .keepAlways
        add(shot)
    }

    func testPractice() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-story-test"]
        app.launch()
        func waitForHint(_ text: String) {
            let hint = app.staticTexts.matching(NSPredicate(format:"label CONTAINS[c] %@",text)).firstMatch
            XCTAssertTrue(hint.waitForExistence(timeout:12), text)
        }
        waitForHint("Drag the pad")
        XCTAssertFalse(app.buttons["Skip practice"].exists)
        let pad = app.descendants(matching:.any)["Movement pad"].firstMatch
        XCTAssertTrue(pad.waitForExistence(timeout:5))
        let center = pad.coordinate(withNormalizedOffset:CGVector(dx:0.5,dy:0.5))
        let near = app.staticTexts.matching(NSPredicate(format:"label CONTAINS 'In reach'")).firstMatch
        for _ in 0..<3 {
            center.press(forDuration:0.1,thenDragTo:center.withOffset(CGVector(dx:35,dy:0)),withVelocity:.fast,thenHoldForDuration:0.44)
            if near.waitForExistence(timeout:3) { break }
        }
        waitForHint("In reach")
        app.buttons["Slash"].tap()
        waitForHint("far dummy")
        app.buttons["Throw"].tap()
        waitForHint("until it glows")
        app.buttons["Slash"].press(forDuration:0.55)
        let echo = XCTAttachment(screenshot:XCUIScreen.main.screenshot())
        echo.name = "Echo timing"
        echo.lifetime = .keepAlways
        add(echo)
        waitForHint("shadow will copy")
        app.buttons["Throw"].tap()
        waitForHint("Echo mastered")
        let shot = XCTAttachment(screenshot:XCUIScreen.main.screenshot())
        shot.name = "Bonus"
        shot.lifetime = .keepAlways
        add(shot)
        app.buttons["Finish"].tap()
        XCTAssertTrue(app.buttons["Start journey"].waitForExistence(timeout:6))
    }

    func testExpedition() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-story-test","-test-ronin","-trail1.lit","3","-trail1.mute","YES"]
        app.launch()
        func tap(_ name: String) {
            let button = app.buttons[name].firstMatch
            XCTAssertTrue(button.waitForExistence(timeout:15),name)
            if !button.isHittable { app.swipeUp() }
            button.tap()
        }
        func capture(_ name: String) {
            Thread.sleep(forTimeInterval:0.85) // Capture the action after the opening turn.
            let shot = XCTAttachment(screenshot:XCUIScreen.main.screenshot())
            shot.name = name
            shot.lifetime = .keepAlways
            add(shot)
        }
        tap("Customize")
        tap("Open chest")
        XCTAssertTrue(app.buttons["Tap to open"].waitForExistence(timeout:10))
        capture("Sealed chest")
        XCTAssertFalse(app.buttons["Continue"].exists)
        tap("Tap to open")
        XCTAssertTrue(app.buttons["Continue"].waitForExistence(timeout:20))
        capture("Ronin unlocked")
        tap("Continue")
        tap("Equip reward")
        capture("Dye")
        tap("Start expedition")
        tap("Continue")
        tap("Smoke Veil")
        let countdown = app.buttons.matching(NSPredicate(format:"label MATCHES '[0-9]+s'")).firstMatch
        XCTAssertTrue(countdown.waitForExistence(timeout:6))
        capture("Veil")
        tap("Pause")
        tap("Home")
        tap("Open chest")
        tap("Tap to open")
        tap("Reveal power-ups")
        XCTAssertTrue(app.buttons["Reed Step"].waitForExistence(timeout:8))
        capture("Journey techniques")
    }

    func testNightfallAndDojo() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-story-test","-trail1.lit","18","-trail1.mute","YES"]
        app.launch()
        func tap(_ name: String) {
            let button = app.buttons[name].firstMatch
            XCTAssertTrue(button.waitForExistence(timeout:18),name)
            button.tap()
        }
        func capture(_ name: String) {
            Thread.sleep(forTimeInterval:0.4)
            let shot = XCTAttachment(screenshot:XCUIScreen.main.screenshot())
            shot.name = name
            shot.lifetime = .keepAlways
            add(shot)
        }
        tap("Customize")
        tap("Ronin")
        tap("Home")
        tap("Upgrades")
        tap("Health · 0 / 2")
        tap("Spend 5 coins")
        XCTAssertTrue(app.buttons.matching(NSPredicate(format:"label CONTAINS 'Health' AND label CONTAINS '1 / 2'")).firstMatch.waitForExistence(timeout:7))
        capture("Dojo")
        tap("Home")
        tap("Your path")
        capture("Night path")
        tap("Home")
        tap("Play Nightfall")
        tap("Continue")
        XCTAssertTrue(app.buttons["Map"].waitForExistence(timeout:15))
        capture("Night combat")
        tap("Pause")
        tap("Home")
        tap("Upgrades")
        XCTAssertTrue(app.buttons.matching(NSPredicate(format:"label CONTAINS 'Health' AND label CONTAINS '1 / 2'")).firstMatch.waitForExistence(timeout:7))
    }

    func testNativeStory() {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-story-test", "-story.intro","YES", "-trail1.assist", "YES", "-trail1.meter", "YES", "-trail1.pace", "0"]
        app.launch()
        func tap(_ name: String) {
            let button = app.buttons[name].firstMatch
            XCTAssertTrue(button.waitForExistence(timeout:12), name)
            button.tap()
        }
        func capture(_ name: String) {
            Thread.sleep(forTimeInterval:0.45)
            let image = XCTAttachment(screenshot:XCUIScreen.main.screenshot())
            image.name = name
            image.lifetime = .keepAlways
            add(image)
        }
        capture("Home")
        tap("Profile")
        tap("Trails")
        capture("Trails")
        tap("Play style")
        let enabled = app.buttons["History and privacy"].firstMatch
        XCTAssertTrue(enabled.waitForExistence(timeout:8))
        tap("Home")
        tap("How to play")
        capture("Help")
        tap("Back")
        tap("Your path")
        capture("Route")
        tap("Next chapter")
        capture("Locked")
        tap("Previous chapter")
        tap("Home")
        tap("Start journey")
        XCTAssertTrue(app.buttons["Continue"].waitForExistence(timeout:15))
        XCTAssertTrue(app.staticTexts["Courtyard"].firstMatch.exists)
        capture("Encounter")
        tap("Continue")
        XCTAssertTrue(app.staticTexts.matching(NSPredicate(format:"label CONTAINS 'FPS' AND NOT label BEGINSWITH '0 '")).firstMatch.waitForExistence(timeout:12))
        tap("Map")
        capture("Map")
        tap("Resume")
        tap("Pause")
        tap("Resume")
        let star = app.buttons["Throw"].firstMatch
        XCTAssertTrue(star.waitForExistence(timeout:5))
        let start = star.coordinate(withNormalizedOffset:CGVector(dx:0.5,dy:0.5))
        start.press(forDuration:0.15,thenDragTo:start.withOffset(CGVector(dx:-65,dy:-26)))
        tap("Guide")
        capture("Movement")
        XCTAssertTrue(app.buttons["Tap to open"].waitForExistence(timeout:45))
        tap("Tap to open")
        tap("Continue")
        XCTAssertTrue(app.staticTexts["Level cleared"].firstMatch.waitForExistence(timeout:8))
        capture("Reward")
        XCTAssertFalse(app.staticTexts.matching(NSPredicate(format:"label CONTAINS 'Fortitude'")).firstMatch.exists)
        tap("Pick power-up")
        tap("Later")
        tap("Pick power-up")
        capture("Scrolls")
        tap("Lantern’s Blessing")
        capture("Unlocked")
        XCTAssertFalse(app.buttons["Pick power-up"].exists)
        tap("Play")
        if app.buttons["Continue"].waitForExistence(timeout:3) { tap("Continue") }
        tap("Pause")
        tap("Home")
        XCTAssertTrue(app.buttons["Continue journey"].waitForExistence(timeout:5))
        app.terminate()
        app.launchArguments += ["-resume-test"]
        app.launch()
        tap("Profile")
        capture("Profile")
        XCTAssertTrue(app.staticTexts.matching(NSPredicate(format:"label CONTAINS 'Risk taking' AND label CONTAINS '38'")).firstMatch.exists)
        let origin = app.coordinate(withNormalizedOffset:CGVector(dx:0.42,dy:0.8))
        origin.press(forDuration:0.1,thenDragTo:origin.withOffset(CGVector(dx:0,dy:-185)),withVelocity:.slow,thenHoldForDuration:0.35)
        capture("Reasons")
        tap("History and privacy")
        XCTAssertTrue(app.staticTexts.matching(NSPredicate(format:"label CONTAINS '0 aggressive choices out of 1'")).firstMatch.waitForExistence(timeout:6))
        let assisted = app.buttons["Guide or auto-slash"].firstMatch
        XCTAssertTrue(assisted.waitForExistence(timeout:5))
        if !assisted.isHittable { app.swipeUp() }
        assisted.tap()
        app.swipeUp()
        capture("Assisted journal")
        XCTAssertTrue(app.staticTexts.matching(NSPredicate(format:"label CONTAINS 'Aimed hits' AND label CONTAINS '0 / 1'")).firstMatch.exists)
        let share = app.buttons["Review and share play data"].firstMatch
        XCTAssertTrue(share.waitForExistence(timeout:6))
        if !share.isHittable { app.swipeDown() }
        share.tap()
        XCTAssertTrue(app.switches["I am 18 or older"].firstMatch.waitForExistence(timeout:10))
        XCTAssertFalse(app.buttons["Choose where to share"].firstMatch.isEnabled)
        capture("Privacy")
        tap("Back")
        tap("Home")
        tap("Continue journey")
        if app.buttons["Continue"].waitForExistence(timeout:4) { tap("Continue") }
        tap("Pause")
        XCTAssertTrue(app.staticTexts.matching(NSPredicate(format:"label CONTAINS[c] 'Pilgrim'")).firstMatch.exists)
        XCTAssertTrue(app.staticTexts.matching(NSPredicate(format:"label CONTAINS 'Lantern’s Blessing'")).firstMatch.exists)
    }

    func testChapterOpensAndSurvivesRelaunch() {
        let app = XCUIApplication()
        XCUIDevice.shared.orientation = .landscapeLeft
        app.launchArguments = ["-classic"]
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
    #endif
}
