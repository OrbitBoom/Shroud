import SwiftUI
import Network
import CoreImage.CIFilterBuiltins

// Host only a prebuilt, ordinary Shroud site on a private LAN interface.
func localAddress() -> String? {
    var head: UnsafeMutablePointer<ifaddrs>?
    guard getifaddrs(&head) == 0, let first = head else { return nil }
    defer { freeifaddrs(head) }
    var entry: UnsafeMutablePointer<ifaddrs>? = first
    while let current = entry {
        let info = current.pointee
        entry = info.ifa_next
        guard String(cString: info.ifa_name).hasPrefix("en"),
              let ip = info.ifa_addr, ip.pointee.sa_family == AF_INET else { continue }
        var buffer = [CChar](repeating: 0, count: Int(NI_MAXHOST))
        guard getnameinfo(ip, socklen_t(ip.pointee.sa_len), &buffer, socklen_t(buffer.count),
                          nil, 0, NI_NUMERICHOST) == 0 else { continue }
        let host = String(cString: buffer)
        let parts = host.split(separator: ".").compactMap { Int($0) }
        if parts.count == 4 && (parts[0] == 10 || (parts[0] == 192 && parts[1] == 168)
            || (parts[0] == 172 && (16...31).contains(parts[1]))) { return host }
    }
    return nil
}

func codeImage(_ text: String) -> NSImage? {
    let qr = CIFilter.qrCodeGenerator()
    qr.message = Data(text.utf8)
    guard let output = qr.outputImage?.transformed(by: CGAffineTransform(scaleX: 8, y: 8)),
          let image = CIContext().createCGImage(output, from: output.extent) else { return nil }
    return NSImage(cgImage: image, size: output.extent.size)
}

#if !PHONE_PLAY
final class Preview: ObservableObject {
    @Published var link = ""
    @Published var status = "Connecting to your local network…"
    private var server: NWListener?
    private let queue = DispatchQueue(label: "Shroud preview")
    private let port: NWEndpoint.Port = 8167
    private let prefix = "/" + UUID().uuidString + "/"
    private let files: Set<String> = {
        guard let url = Bundle.main.url(forResource: "site", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let paths = try? JSONDecoder().decode([String].self, from: data) else { return [] }
        return Set(paths)
    }()

    func start() {
        server?.cancel()
        link = ""
        guard let ip = localAddress() else {
            status = "Join a private Wi-Fi network on this Mac, then retry."
            return
        }
        let params = NWParameters.tcp
        params.requiredLocalEndpoint = .hostPort(host: .init(ip), port: port)
        do {
            let listener = try NWListener(using: params)
            server = listener
            listener.newConnectionHandler = { [weak self] connection in
                guard let self else { return }
                connection.start(queue: self.queue)
                self.queue.asyncAfter(deadline: .now() + 25) { connection.cancel() }
                self.read(connection, Data())
            }
            listener.stateUpdateHandler = { [weak self, weak listener] state in
                DispatchQueue.main.async {
                    guard let self, let listener, self.server === listener else { return }
                    switch state {
                    case .ready:
                        self.link = "http://\(ip):\(self.port.rawValue)\(self.prefix)"
                        self.status = "Scan with your phone camera, open the link and tap Play Shroud."
                    case .failed, .waiting:
                        self.link = ""
                        self.status = "Check Local Network access, close any other Shroud Link window and retry."
                    default: break
                    }
                }
            }
            listener.start(queue: queue)
        } catch {
            status = error.localizedDescription
        }
    }

    private func read(_ connection: NWConnection, _ partial: Data) {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 8192) { [weak self] bytes, _, done, error in
            guard let self, let bytes, error == nil else { connection.cancel(); return }
            let request = partial + bytes
            guard request.count <= 16384 else { connection.cancel(); return }
            guard request.range(of: Data("\r\n\r\n".utf8)) != nil else {
                if done { connection.cancel() } else { self.read(connection, request) }
                return
            }
            let line = String(decoding: request, as: UTF8.self).components(separatedBy: "\r\n")[0]
            let words = line.split(separator: " ")
            var status = "404 Not Found", mime = "text/plain", payload = Data()
            if words.count == 3, words[0] == "GET", words[1].hasPrefix(self.prefix) {
                let suffix = String(words[1].dropFirst(self.prefix.count)).components(separatedBy: "?")[0]
                let name = suffix.isEmpty ? "index.html" : suffix
                if self.files.contains(name), let file = Bundle.main.resourceURL?.appendingPathComponent("site/" + name),
                   let data = try? Data(contentsOf: file, options: .mappedIfSafe) {
                    let types = ["html":"text/html; charset=utf-8","wasm":"application/wasm",
                                 "js":"application/javascript","css":"text/css","svg":"image/svg+xml",
                                 "json":"application/json","webmanifest":"application/manifest+json",
                                 "jpg":"image/jpeg","png":"image/png","ttf":"font/ttf","otf":"font/otf"]
                    status = "200 OK"
                    mime = types[file.pathExtension] ?? "application/octet-stream"
                    payload = data
                }
            }
            let headers = "HTTP/1.1 \(status)\r\nContent-Type: \(mime)\r\nContent-Length: \(payload.count)\r\nCache-Control: private, max-age=3600\r\nConnection: close\r\n\r\n"
            connection.send(content: Data(headers.utf8) + payload, completion: .contentProcessed { _ in connection.cancel() })
        }
    }
}

#endif

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

#if !PHONE_PLAY
@main
struct ShroudLink: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var delegate
    @StateObject var preview = Preview()
    var body: some Scene {
        Window("Shroud Link", id: "preview") {
            VStack(spacing: 14) {
                Text("Play on your phone").font(.system(size: 28, design: .serif))
                Text("Join the same Wi-Fi as this Mac.").foregroundStyle(.secondary)
                if !preview.link.isEmpty, let image = codeImage(preview.link) {
                    Image(nsImage: image).interpolation(.none).resizable().frame(width: 228, height: 228)
                        .padding(26).background(Color.white).cornerRadius(10)
                        .accessibilityLabel("Game link QR code")
                }
                Text(preview.status).multilineTextAlignment(.center).frame(width: 320)
                if preview.link.isEmpty {
                    Button("Retry") { preview.start() }
                } else {
                    HStack {
                        Button("Copy link") {
                            NSPasteboard.general.clearContents()
                            NSPasteboard.general.setString(preview.link, forType: .string)
                        }
                        Button("Open on this Mac") {
                            if let url = URL(string: preview.link) { NSWorkspace.shared.open(url) }
                        }
                    }
                }
                Text("Keep this window open while playing. Close it to stop sharing.")
                    .foregroundStyle(.secondary).font(.caption)
            }.padding(28).frame(width: 424, height: 532)
                .background(Color(red: 0.08, green: 0.13, blue: 0.12))
                .preferredColorScheme(.dark)
                .onAppear { preview.start() }
        }.windowResizability(.contentSize)
    }
}
#endif
