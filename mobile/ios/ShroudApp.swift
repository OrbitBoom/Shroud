import UIKit
import SwiftUI
import WebKit
import UniformTypeIdentifiers

@main
final class ShroudApp: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication, configurationForConnecting session: UISceneSession,
                     options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let config = UISceneConfiguration(name: "Game", sessionRole: session.role)
        config.delegateClass = GameScene.self
        return config
    }
}

// Keyboard events use the same fixed-step movement, cooldowns and targeting as touch.
final class StoryHost: UIHostingController<StoryView> {
    private var keys = Set<UIKeyboardHIDUsage>()
    private var story: Story { rootView.book }
    override var canBecomeFirstResponder: Bool { true }
    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        becomeFirstResponder()
    }
    func clearKeys() { keys.removeAll() }
    private func move(_ room: Trail) {
        let x = (keys.contains(.keyboardD) ? 1 : 0) - (keys.contains(.keyboardA) ? 1 : 0)
        let y = (keys.contains(.keyboardS) ? 1 : 0) - (keys.contains(.keyboardW) ? 1 : 0)
        room.movement = Point(x:Double(x),y:Double(y)).unit
        if room.movement != .zero {
            room.following = false
            story.following = false
        }
    }
    override func pressesBegan(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
        guard let room = story.scene?.room, story.page == .play else {
            super.pressesBegan(presses,with:event)
            return
        }
        for press in presses {
            guard let key = press.key?.keyCode, keys.insert(key).inserted else { continue }
            switch key {
            case .keyboardW,.keyboardA,.keyboardS,.keyboardD: move(room)
            case .keyboardJ: room.act(.slash)
            case .keyboardK: room.act(.star)
            case .keyboardSpacebar: room.act(.dash)
            case .keyboardL: room.activate()
            case .keyboardLeftShift,.keyboardRightShift: if room.held == nil { room.held = .slash }
            case .keyboardEscape,.keyboardP: clearKeys(); story.pause()
            case .keyboardM: if story.lesson == nil || story.lesson == 7 { clearKeys(); story.showMap() }
            default: super.pressesBegan([press],with:event)
            }
        }
    }
    override func pressesEnded(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
        for press in presses {
            guard let key = press.key?.keyCode, keys.remove(key) != nil,
                  story.page == .play, let room = story.scene?.room else {
                super.pressesEnded([press],with:event)
                continue
            }
            if key == .keyboardLeftShift || key == .keyboardRightShift { room.clearAim() }
            if [.keyboardW,.keyboardA,.keyboardS,.keyboardD].contains(key) { move(room) }
        }
    }
    override func pressesCancelled(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
        clearKeys()
        story.scene?.room.movement = .zero
        story.scene?.room.clearAim()
        super.pressesCancelled(presses,with:event)
    }
}

final class GameScene: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    private let story = Story()

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene else { return }
        let window = UIWindow(windowScene: scene)
        story.classic = { [weak window] in window?.rootViewController = GameScreen() }
        if ProcessInfo.processInfo.arguments.contains("-classic") {
            window.rootViewController = GameScreen()
        } else {
            window.rootViewController = StoryHost(rootView: StoryView(book:story))
        }
        self.window = window
        window.makeKeyAndVisible()
    }

    func sceneDidBecomeActive(_ scene: UIScene) {
        guard window?.rootViewController is UIHostingController<StoryView> else { return }
        #if targetEnvironment(simulator) || STORY_TIMING
        story.runBenchmarkIfRequested()
        #endif
        story.welcome()
    }

    func sceneWillResignActive(_ scene: UIScene) {
        story.pause()
        (window?.rootViewController as? StoryHost)?.clearKeys()
        (window?.rootViewController as? GameScreen)?.suspend()
    }
}

final class GameScreen: UIViewController, WKNavigationDelegate, WKScriptMessageHandler {
    private var web: WKWebView!
    override var prefersStatusBarHidden: Bool { true }
    override var prefersHomeIndicatorAutoHidden: Bool { true }

    override func loadView() {
        let config = WKWebViewConfiguration()
        config.setURLSchemeHandler(GameFiles(), forURLScheme: "shroud")
        config.userContentController.add(self, name: "exportPlaytest")
        config.userContentController.add(self, name: "haptic")
        web = WKWebView(frame: .zero, configuration: config)
        web.navigationDelegate = self
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.scrollView.bounces = false
        web.isOpaque = false
        web.backgroundColor = UIColor(red: 0.09, green: 0.12, blue: 0.11, alpha: 1)
        #if DEBUG
        if #available(iOS 16.4, *) { web.isInspectable = true }
        #endif
        view = web
        web.load(URLRequest(url: URL(string: "shroud://game/index.html")!))
    }

    func suspend() {
        web?.evaluateJavaScript("window.shroudSuspend?.()")
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        // A memory eviction loses the current WebAssembly heap. Reopen the last durable save.
        webView.load(URLRequest(url: URL(string: "shroud://game/index.html")!))
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        let url = action.request.url
        decisionHandler(url?.scheme == "shroud" && url?.host == "game" ? .allow : .cancel)
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, message.frameInfo.request.url?.scheme == "shroud",
              message.frameInfo.request.url?.host == "game" else { return }
        if message.name == "haptic" {
            guard let cue = message.body as? String, ["hit", "parry", "relic"].contains(cue) else { return }
            UIImpactFeedbackGenerator(style: cue == "hit" ? .medium : .light).impactOccurred()
            return
        }
        guard message.name == "exportPlaytest",
              let json = message.body as? String, let data = json.data(using: .utf8),
              data.count <= 16 * 1024 * 1024 else { return }
        let file = FileManager.default.temporaryDirectory.appendingPathComponent("shroud-playtest-\(UUID()).json")
        do {
            try data.write(to: file, options: [.atomic, .completeFileProtection])
            let sheet = UIActivityViewController(activityItems: [file], applicationActivities: nil)
            sheet.popoverPresentationController?.sourceView = view
            sheet.popoverPresentationController?.sourceRect = CGRect(x: view.bounds.midX, y: view.bounds.midY, width: 1, height: 1)
            sheet.completionWithItemsHandler = { _, _, _, _ in try? FileManager.default.removeItem(at: file) }
            present(sheet, animated: true)
        } catch {
            let alert = UIAlertController(title: "Could not export playtest", message: error.localizedDescription, preferredStyle: .alert)
            alert.addAction(UIAlertAction(title: "OK", style: .default))
            present(alert, animated: true)
        }
    }
}

final class GameFiles: NSObject, WKURLSchemeHandler {
    private let types = ["js":"application/javascript", "wasm":"application/wasm", "webmanifest":"application/manifest+json"]
    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url, url.host == "game", task.request.httpMethod == "GET",
              let root = Bundle.main.resourceURL?.appendingPathComponent("mobile", isDirectory: true) else {
            task.didFailWithError(URLError(.badURL)); return
        }
        let path = root.appendingPathComponent(url.path).standardizedFileURL
        guard path.path.hasPrefix(root.path + "/") else {
            task.didFailWithError(URLError(.noPermissionsToReadFile)); return
        }
        do {
            let data = try Data(contentsOf: path, options: .mappedIfSafe)
            let mime = types[path.pathExtension] ?? UTType(filenameExtension: path.pathExtension)?.preferredMIMEType ?? "application/octet-stream"
            let response = HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1",
                                           headerFields: ["Content-Type":mime, "Content-Length":"\(data.count)"])!
            task.didReceive(response)
            task.didReceive(data)
            task.didFinish()
        } catch { task.didFailWithError(error) }
    }
    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {}
}
