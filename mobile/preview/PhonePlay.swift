#if PHONE_PLAY
import SwiftUI

final class Host: ObservableObject {
    @Published var link = ""
    @Published var status = "Starting the game on this Mac…"
    @Published var starting = false
    private var activity: NSObjectProtocol?
    private var process: Process?
    private var control: Pipe?

    func start() {
        guard process == nil else { return }
        guard let ip = localAddress(), let url = Bundle.main.url(forAuxiliaryExecutable: "ShroudHost") else {
            status = "Join a private Wi-Fi network and check the app bundle."
            return
        }
        let defaults = UserDefaults.standard
        let code = defaults.string(forKey: "phoneRoute") ?? UUID().uuidString
        defaults.set(code, forKey: "phoneRoute")
        let child = Process(), input = Pipe(), output = Pipe()
        child.executableURL = url
        child.arguments = [ip, code]
        child.standardInput = input
        child.standardOutput = output
        child.terminationHandler = { [weak self] task in
            DispatchQueue.main.async {
                guard let self, self.process === task else { return }
                self.stop()
                self.process = nil
                self.link = ""
                self.starting = false
                self.status = "Couldn’t start. Close other Shroud Play windows and check Wi-Fi."
            }
        }
        do {
            starting = true
            process = child
            control = input
            try child.run()
            activity = ProcessInfo.processInfo.beginActivity(options: .userInitiatedAllowingIdleSystemSleep,
                                                            reason: "Serve the local game while the window is open")
            DispatchQueue.global().async {
                while true {
                    let data = output.fileHandleForReading.availableData
                    if data.isEmpty { return }
                    if String(decoding: data, as: UTF8.self).contains("READY") {
                        DispatchQueue.main.async {
                            guard self.process === child else { return }
                            self.starting = false
                            self.link = "http://\(ip):8168/\(code)/"
                            self.status = "Scan with Camera on the same Wi-Fi. In Safari, use Share → Add to Home Screen."
                        }
                    }
                }
            }
        } catch {
            starting = false
            process = nil
            status = error.localizedDescription
        }
    }

    func stop() {
        if let activity {
            ProcessInfo.processInfo.endActivity(activity)
            self.activity = nil
        }
        control?.fileHandleForWriting.closeFile()
        control = nil
    }
}

@main
struct ShroudPlay: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var delegate
    @StateObject var host = Host()
    var body: some Scene {
        Window("Shroud Play", id: "play") {
            VStack(spacing: 15) {
                Text("SHROUD").font(.system(size: 32, design: .serif)).tracking(5)
                Text("Play on your phone  ·  Powered by this Mac").foregroundStyle(.secondary)
                if !host.link.isEmpty, let image = codeImage(host.link) {
                    Image(nsImage: image).interpolation(.none).resizable().frame(width: 226, height: 226)
                        .padding(23).background(Color.white).cornerRadius(10)
                        .accessibilityLabel("Phone play QR code")
                }
                Text(host.status).multilineTextAlignment(.center).frame(width: 335)
                if host.starting { ProgressView() }
                else if host.link.isEmpty { Button("Retry") { host.start() } }
                else {
                    Button("Copy game link") {
                        NSPasteboard.general.clearContents()
                        NSPasteboard.general.setString(host.link, forType: .string)
                    }
                }
                Text("Keep this window open. Audio and a separate save stay on this Mac. Anyone with this link on your Wi-Fi can play this save. Keep the code private.")
                    .font(.caption).multilineTextAlignment(.center).foregroundStyle(.secondary).frame(width: 340)
            }.padding(25).frame(width: 440, height: 580)
                .background(Color(red: 0.08, green: 0.13, blue: 0.12))
                .preferredColorScheme(.dark)
                .onAppear { host.start() }.onDisappear { host.stop() }
        }.windowResizability(.contentSize)
    }
}
#endif
