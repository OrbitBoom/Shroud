import SwiftUI
import SpriteKit

private let amber = Color(red:1,green:0.8,blue:0.47)
private let pine = Color(red:0.055,green:0.12,blue:0.11)

final class Story: ObservableObject {
    enum Page { case home, trail, journal, help, settings, play, paused, lost, won }
    let maps = (try? TrailMap.load(Bundle.main.bundleURL.appendingPathComponent("levels"))) ?? []
    let chapters = ["The First Flame","Above the City","Across the Reeds","The Last Harvest","Over the Pass","Bells at Dawn"]
    let lines = [
        "Fog swallowed the road home. Carry the last flame to the first shrine so the villagers can follow.",
        "The temple lamps have gone dark. Follow the gold sparks and light the fork in the road.",
        "The Iron Guardian bars the gate. Dodge the wide circle and strike while he recovers.",
        "A bell rings above the fog. Carry the flame over the rooftops to find its keeper.",
        "The chimneys hide archers. Dash across their lines of fire to light the high road.",
        "The Chain Duelist hunts the flame. Leave the marked circle before she lands.",
        "The bell falls silent. Lanterns in the reeds mark the ferryman’s lost crossing.",
        "The ferryman left a trail between islands. Find each stranded guard in the mist.",
        "The Thorn Keeper traps your footsteps. Keep moving when the ground turns red.",
        "Beyond the marsh, an orchard hides the old pilgrim road. Follow the sparks inward.",
        "Leaves cover the river path. Relight the far bank to guide the harvest boats.",
        "The Iron Guardian returns. His shield turns stars aside until his slam ends.",
        "A single light flickers on the pass. Climb to it before the snow covers the road.",
        "The glacier splits the caravan. Clear both paths to reunite the travelers.",
        "One last duel above the clouds. Dash away from the Chain Duelist’s landing mark.",
        "The mountain opens onto a silent temple. Find the door that leads to the bells.",
        "The roads meet again. Carry the flame past the last watch to the tower stairs.",
        "The Bell Warden guards the dawn. Stand inside the hollow ring or dash beyond its edge."
    ]
    let gifts = ["Keen blade","Extra hearts","Swift dash"]
    private let defaults: UserDefaults
    @Published var loading = false
    @Published var page = Page.home
    @Published var lit = 0
    @Published var stage = 0
    @Published var scene: InkScene?
    @Published var life = 0
    @Published var remaining = 0
    @Published var boss = ""
    @Published var percent = 0
    @Published var ready = true
    @Published var fps = 0
    @Published var slow = 0
    @Published var following = false
    @Published var journal = [Trail.Reading]()
    @Published var recording = false
    @Published var seals = Set<Int>()
    @Published var equipped = -1
    @Published var earned = false
    let inks = ["Honey","Glacier","Jade","Ember","Iris","Dawn"]
    let colors: [UIColor] = [.systemYellow,.systemCyan,.systemMint,.systemOrange,.systemPurple,.white]
    func setRecording(_ value: Bool) {
        recording = value
        defaults.set(value,forKey:"story.record")
    }
    func saveJournal() {
        defaults.set(try? JSONEncoder().encode(journal),forKey:"story.journal1")
    }
    func equip(_ index: Int) {
        equipped = index
        defaults.set(index+1,forKey:"story.ink")
    }
    private func record(_ room: Trail) {
        earned = room.mastered && seals.insert(room.stage/3).inserted
        if earned {
            defaults.set(Array(seals),forKey:"story.seals")
            equip(room.stage/3)
        }
        if recording {
            journal = Array((journal + [room.reading]).suffix(60))
            saveJournal()
        }
    }
    var classic: () -> Void = {}
    private var previous = Page.home
    var chapter: Int { stage/3 }
    var next: Int { min(17,lit) }
    var gift: Int {
        get { defaults.integer(forKey:"trail1.gift")-1 }
        set { defaults.set(newValue+1,forKey:"trail1.gift") }
    }
    init() {
        #if targetEnvironment(simulator) || STORY_TIMING
        let args = ProcessInfo.processInfo.arguments
        if args.contains("-story-test"), let test = UserDefaults(suiteName:"io.orbitboom.story.tests") {
            if !args.contains("-resume-test") { test.removePersistentDomain(forName:"io.orbitboom.story.tests") }
            defaults = test
        } else { defaults = .standard }
        #else
        defaults = .standard
        #endif
        recording = defaults.bool(forKey:"story.record")
        if let data = defaults.data(forKey:"story.journal1") {
            journal = (try? JSONDecoder().decode([Trail.Reading].self,from:data)) ?? []
        }
        seals = Set((defaults.array(forKey:"story.seals") as? [Int] ?? []).filter { (0..<6).contains($0) })
        let ink = defaults.integer(forKey:"story.ink")-1
        if seals.contains(ink) { equipped = ink }
        lit = max(0,min(18,defaults.integer(forKey:"trail1.lit")))
        stage = next
    }
    #if targetEnvironment(simulator) || STORY_TIMING
    func runBenchmarkIfRequested() {
        let args = ProcessInfo.processInfo.arguments
        if scene == nil && args.contains("-story-test") && args.contains("-story-benchmark") {
            lit = 17
            start(17)
        }
    }
    #endif
    func start(_ index: Int) {
        guard !loading, maps.indices.contains(index), index <= lit else { return }
        loading = true
        stage = index
        let pace = max(0,min(2,defaults.integer(forKey:"trail1.pace")))
        let room = Trail(maps[index],stage:index,pace:pace,gift:index%3 == 0 || index != lit ? -1 : gift)
        let display = InkScene(room:room)
        earned = false
        if colors.indices.contains(equipped) { display.trailColor = colors[equipped] }
        display.report = { [weak self] hp,count,pct,name,available in
            guard let self else { return }
            self.life = hp
            self.remaining = count
            self.percent = pct
            self.boss = name
            self.ready = available
        }
        display.meter = { [weak self] value,late in
            self?.fps = value
            self?.slow = late
        }
        display.finish = { [weak self,weak room] won in
            guard let self, let room else { return }
            self.record(room)
            if won && self.stage == self.lit {
                self.lit += 1
                self.defaults.set(self.lit,forKey:"trail1.lit")
                self.gift = -1
            }
            self.page = won ? .won : .lost
        }
        scene = display
        life = room.life
        remaining = room.remaining
        boss = ""
        ready = true
        fps = 0
        display.prepareFrames { [weak self,weak display] in
            guard let self, let display, self.scene === display else { return }
            self.loading = false
            self.resume()
            #if targetEnvironment(simulator) || STORY_TIMING
            let args = ProcessInfo.processInfo.arguments
            if args.contains("-story-test") && args.contains("-story-benchmark") {
                display.assist = true
                display.room.following = true
                self.following = true
                display.benchmark = true
            }
            #endif
            if UIApplication.shared.applicationState != .active { self.pause() }
        }
    }
    func resume() {
        guard let scene else { return }
        scene.sound.enabled = !defaults.bool(forKey:"trail1.mute")
        scene.assist = defaults.bool(forKey:"trail1.assist")
        scene.buzz = !defaults.bool(forKey:"trail1.noBuzz")
        scene.calm = UIAccessibility.isReduceMotionEnabled || defaults.bool(forKey:"trail1.calm")
        scene.pauseGame(false)
        following = false
        page = .play
    }
    func pause() {
        if page == .play {
            scene?.pauseGame(true)
            page = .paused
        }
    }
    func inspect(_ overlay: Page) { previous = page; page = overlay }
    func back() { page = previous }
    func home() {
        scene?.pauseGame(true)
        scene = nil
        stage = next
        page = .home
    }
}

private struct Press: ButtonStyle {
    @Environment(\.accessibilityReduceMotion) var reduce
    @AppStorage("trail1.calm") var calm = false
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .opacity(configuration.isPressed ? 0.72 : 1)
            .scaleEffect(configuration.isPressed && !reduce && !calm ? 0.94 : 1)
            .animation(reduce || calm ? nil : .spring(response:0.24,dampingFraction:0.68),value:configuration.isPressed)
    }
}

private struct Motes: View {
    @State var drift = false
    var body: some View {
        GeometryReader { box in
            ForEach(0..<23,id:\.self) { i in
                Circle().fill(amber).frame(width:CGFloat(i%3+1),height:CGFloat(i%3+1))
                    .shadow(color:amber,radius:4)
                    .position(x:box.size.width*Double(i*37%99)/100,y:box.size.height*Double(i*23%97)/100)
                    .offset(x:drift ? 22 : -14,y:drift ? -38 : 4)
                    .opacity(drift ? 0.28 : 0.9)
                    .animation(.easeInOut(duration:Double(i%5)+3).repeatForever().delay(Double(i%7)*0.23),value:drift)
            }
        }.onAppear { drift = true }.allowsHitTesting(false).accessibilityHidden(true)
    }
}

// The scene and display have separate pause flags. Explicitly bind both on resume.
private struct TrailDisplay: UIViewRepresentable {
    let scene: InkScene
    let playing: Bool
    func makeUIView(context: Context) -> SKView {
        let view = SKView()
        view.preferredFramesPerSecond = 60
        view.ignoresSiblingOrder = true
        view.shouldCullNonVisibleNodes = true
        view.isUserInteractionEnabled = false
        return view
    }
    func updateUIView(_ view: SKView, context: Context) {
        if view.scene !== scene { view.presentScene(scene) }
        let pause = !playing || scene.frozen
        if view.isPaused != pause { view.isPaused = pause }
        if scene.isPaused != pause { scene.isPaused = pause }
    }
    static func dismantleUIView(_ view: SKView, coordinator: ()) {
        view.presentScene(nil)
    }
}

struct StoryView: View {
    @ObservedObject var book: Story
    @Environment(\.accessibilityReduceMotion) var reduce
    @AppStorage("trail1.calm") var calm = false
    @AppStorage("trail1.mute") var mute = false
    @AppStorage("trail1.assist") var assist = false
    @AppStorage("trail1.noBuzz") var noBuzz = false
    @AppStorage("trail1.pace") var pace = 0
    @AppStorage("trail1.meter") var meter = false
    @AppStorage("trail1.left") var left = false
    @State private var dragged = false
    @State private var showStyle = false
    @State private var assistedRuns = false
    @State private var erase = false
    @State private var thumb = CGSize.zero
    private static let controlsArt = ["slash","dash","throw"].reduce(into:[String:UIImage]()) { result, name in
        result[name] = InkArt.ink("control-"+name)
    }
    private static let homeArt = InkArt.image("living-ink/home.jpg")
    private static let atlasArt = InkArt.image("living-ink/atlas.jpg")
    private var gentle: Bool { calm || reduce }

    var body: some View {
        GeometryReader { geo in
            ZStack {
                pine.ignoresSafeArea()
                if let scene = book.scene, !book.loading {
                    TrailDisplay(scene:scene,playing:book.page == .play)
                        .ignoresSafeArea().accessibilityHidden(true)
                    if book.page != .play { pine.opacity(0.86).ignoresSafeArea() }
                } else {
                    Image(uiImage:book.page == .trail ? Self.atlasArt : Self.homeArt)
                        .resizable().scaledToFill().frame(width:geo.size.width+geo.safeAreaInsets.leading+geo.safeAreaInsets.trailing,
                                                         height:geo.size.height+geo.safeAreaInsets.bottom)
                        .clipped().ignoresSafeArea().accessibilityHidden(true)
                    LinearGradient(colors:[pine,pine.opacity(0.85),pine.opacity(0.12),.clear],
                                   startPoint:.leading,endPoint:.trailing).ignoresSafeArea()
                    LinearGradient(colors:[.clear,pine.opacity(0.9)],startPoint:.center,endPoint:.bottom).ignoresSafeArea()
                    if book.page != .home { pine.opacity(0.67).ignoresSafeArea() }
                    if !gentle { Motes().ignoresSafeArea() }
                }
                Group {
                    if book.loading {
                        ProgressView("Lighting the path…")
                    } else if book.maps.count != 18 { action("Open classic game","book",book.classic) }
                    else {
                        switch book.page {
                        case .home: landing(geo.size)
                        case .trail: atlas
                        case .journal: journal
                        case .settings: preferences
                        case .help: help
                        case .play: controls(geo.size)
                        case .paused,.lost,.won: summary
                        }
                    }
                }
                .frame(width:geo.size.width,height:geo.size.height)
                .id(book.page)
                .transition(gentle ? .identity : .opacity.combined(with:.offset(y:10)))
            }
            .frame(width:geo.size.width,height:geo.size.height)
            .animation(gentle ? nil : .easeOut(duration:0.24),value:book.page)
        }.foregroundColor(.white).tint(amber).buttonStyle(Press()).statusBarHidden()
            .persistentSystemOverlays(.hidden).preferredColorScheme(.dark)
    }

    private func action(_ title: String,_ icon: String,_ callback: @escaping () -> Void) -> some View {
        Button(action:callback) {
            Label(title,systemImage:icon).font(.headline).foregroundColor(pine)
                .padding(.horizontal,22).frame(minHeight:50)
                .background(LinearGradient(colors:[.init(red:1,green:0.9,blue:0.64),amber],startPoint:.topLeading,endPoint:.bottomTrailing),in:Capsule())
                .shadow(color:amber.opacity(0.18),radius:16)
        }
    }
    private func link(_ title: String,_ icon: String,_ callback: @escaping () -> Void) -> some View {
        Button(action:callback) {
            Label(title,systemImage:icon).font(.subheadline.weight(.semibold))
                .frame(minHeight:44).contentShape(Rectangle()).shadow(radius:4)
        }
    }
    private func heading(_ string: String) -> some View {
        Text(string).font(.system(size:32,weight:.medium,design:.serif)).minimumScaleFactor(0.7).accessibilityAddTraits(.isHeader)
    }
    private func caption(_ string: String) -> some View {
        Text(string.uppercased()).font(.caption.weight(.bold)).tracking(1.6).foregroundColor(amber)
    }

    private func landing(_ size: CGSize) -> some View {
        let done = book.lit == 18
        let compact = size.height < 345
        return VStack(alignment:.leading,spacing:4) {
            HStack(spacing:18) {
                Text("SHROUD").font(.system(size:22,design:.serif)).tracking(5)
                Spacer()
                HStack(spacing:18) {
                    link("How to play","questionmark.circle") { book.inspect(.help) }
                    link("Settings","slider.horizontal.3") { book.inspect(.settings) }
                }.padding(.horizontal,15).background(pine.opacity(0.68),in:Capsule())
            }
            Spacer(minLength:0)
            caption(done ? "18 shrines lit" : "Chapter \(book.chapter+1) of 6   ·   \(book.chapters[book.chapter])")
            Text(done ? "The road home" : book.maps[book.stage].name)
                .font(.system(size:compact ? 32 : 42,weight:.medium,design:.serif)).minimumScaleFactor(0.75).lineLimit(1)
            Text(done ? "All six roads glow again. Return to a favorite shrine or try a harder pace." : book.lines[book.stage])
                .font(compact ? .subheadline : .body).lineSpacing(2).frame(maxWidth:min(400,size.width*0.62),alignment:.leading)
                .fixedSize(horizontal:false,vertical:true).shadow(radius:3)
            Spacer(minLength:2)
            HStack(spacing:10) {
                ForEach(0..<3,id:\.self) { i in
                    let idx = 3*book.chapter+i
                    if i > 0 { Capsule().fill(idx <= book.lit ? amber : .white.opacity(0.4)).frame(width:22,height:2) }
                    Image(systemName:idx < book.lit ? "checkmark.circle.fill" : idx == book.lit ? "flame.fill" : "circle")
                        .foregroundColor(idx <= book.lit ? amber : .white.opacity(0.6)).accessibilityHidden(true)
                }
                Text(done ? "Journey complete" : "Level \(book.stage+1) of 18  ·  \(book.lit) lit").font(.subheadline.bold())
            }
            HStack(spacing:22) {
                action(done ? "Replay finale" : book.stage == 0 ? "Start journey" : "Continue journey","play.fill") { book.start(book.stage) }
                link("Your path","map") { book.page = .trail }
                link("Journal","book") { book.page = .journal }
                Spacer()
                if !compact && size.width > 650 { link(["Gentle","Balanced","Demanding"][min(2,max(0,pace))],"gauge.medium") { book.inspect(.settings) } }
            }.padding(.top,compact ? 2 : 10)
        }.padding(.horizontal,24).padding(.vertical,compact ? 5 : 14)
    }
    private var atlas: some View {
        VStack(alignment:.leading) {
            HStack { heading("Your path"); Spacer(); caption("\(book.lit) of 18 lit"); Spacer(); link("Home","house",book.home) }
            ScrollViewReader { reader in
                ScrollView {
                    VStack(alignment:.leading,spacing:18) {
                        ForEach(0..<6,id:\.self) { chapter in
                            VStack(alignment:.leading,spacing:3) {
                                caption("\(chapter+1)   \(book.chapters[chapter])")
                                ForEach(0..<3,id:\.self) { i in
                                    let n = chapter*3+i
                                    Button { book.start(n) } label: {
                                        HStack {
                                            Image(systemName:n < book.lit ? "checkmark.circle" : n == book.lit ? "flame.fill" : "lock")
                                                .frame(width:36)
                                            Text("\(n+1)   "+book.maps[n].name)
                                            if i == 2 { Image(systemName:book.seals.contains(chapter) ? "seal.fill" : "seal").foregroundColor(amber) }
                                            Spacer()
                                            Text(n < book.lit ? "Replay" : n == book.lit ? "Play" : "Locked").font(.subheadline)
                                        }.frame(minHeight:44).contentShape(Rectangle())
                                    }.disabled(n > book.lit).foregroundColor(n == book.lit ? amber : .white.opacity(n > book.lit ? 0.65 : 1))
                                }
                            }.id(chapter)
                        }
                    }
                }.onAppear { reader.scrollTo(book.chapter,anchor:.top) }
            }
        }.frame(maxWidth:640).padding()
    }
    private var journal: some View {
        VStack {
            HStack { heading("Field journal"); Spacer(); link("Home","house",book.home) }
            Picker("Journal section",selection:$showStyle) {
                Text("Guardian seals").tag(false)
                Text("Play style").tag(true)
            }.pickerStyle(.segmented)
            ScrollView {
                VStack(alignment:.leading,spacing:12) {
                    if !showStyle {
                        caption("Guardian seals  ·  \(book.seals.count) of 6")
                        Text("Clear a guardian level with its challenge to earn a new trail. Tap an earned color to wear it or take it off.").font(.subheadline)
                        ForEach(0..<6,id:\.self) { i in
                            let level = i*3+2
                            HStack {
                                Button { book.equip(book.equipped == i ? -1 : i) } label: {
                                    Label(book.inks[i],systemImage:book.equipped == i ? "checkmark.seal.fill" : "seal.fill")
                                        .foregroundColor(Color(uiColor:book.colors[i])).frame(width:105,alignment:.leading).frame(minHeight:44)
                                }.disabled(!book.seals.contains(i))
                                Text("\(level+1)  ·  "+Trail.goals[i]).font(.subheadline)
                                Spacer()
                                if level <= book.lit {
                                    link(book.seals.contains(i) ? "Replay" : "Try","play.fill") { book.start(level) }
                                } else { Image(systemName:"lock") }
                            }
                        }
                    } else {
                        Toggle("Track my play style on this device",isOn:Binding(
                            get:{ book.recording },set:{ book.setRecording($0) }))
                            .frame(minHeight:44)
                        Text("Keeps the last 60 clears and defeats locally. Turning this off pauses recording.").font(.footnote)
                        if !book.journal.isEmpty {
                            Picker("Controls",selection:$assistedRuns) {
                                Text("Manual play").tag(false)
                                Text("Guide or auto-slash").tag(true)
                            }.pickerStyle(.segmented)
                            ForEach(0..<3,id:\.self) { difficulty in
                                observations(difficulty)
                            }
                            Button("Erase play history") { erase = true }.frame(minHeight:44)
                                .confirmationDialog("Erase play history?",isPresented:$erase) {
                                    Button("Erase history and keep rewards",role:.destructive) {
                                        book.journal = []
                                        book.saveJournal()
                                    }
                                }
                        }
                    }
                }
            }
        }.frame(maxWidth:650).padding()
    }
    @ViewBuilder private func observations(_ difficulty: Int) -> some View {
        let rows = book.journal.filter { $0.pace == difficulty && $0.assisted == assistedRuns }
        if !rows.isEmpty {
            let wins = rows.filter(\.won).count
            let name = ["Gentle","Balanced","Demanding"][difficulty]
            caption("\(name)  ·  Cleared \(wins) of \(rows.count)")
            if rows.contains(where: { $0.slashes > 0 }) {
                Text("Manual slash contacts  \(rows.map(\.contacts).reduce(0,+)) / \(rows.map(\.slashes).reduce(0,+))")
            }
            if rows.contains(where: { $0.aimed > 0 }) {
                Text("Aimed hits  \(rows.map(\.aimedHits).reduce(0,+)) / \(rows.map(\.aimed).reduce(0,+))")
            }
            if rows.contains(where: { $0.taps > 0 }) {
                Text("Quick hits  \(rows.map(\.tapHits).reduce(0,+)) / \(rows.map(\.taps).reduce(0,+))")
            }
            Text("Marked attacks  ·  \(rows.map(\.escapes).reduce(0,+)) stepped clear, \(rows.map(\.caught).reduce(0,+)) caught")
            Text("Counts area warnings that started on you. Protected hits and ranged shots are excluded.").font(.footnote)
            if let last = rows.last, book.maps.indices.contains(last.stage) {
                Text("Latest  ·  \(book.maps[last.stage].name)  ·  \(last.won ? "Cleared" : "Defeat")").bold()
                if last.caught > 0 { Text("Try stepping out as soon as the outline appears, then counter during recovery.") }
                else if last.aimed == 0 { Text("Try dragging Throw to pick a target beyond the nearest guard.") }
            }
        } else if rows.isEmpty && difficulty == 0 && !book.journal.contains(where:{$0.assisted == assistedRuns}) {
            Text("Finish a level in this control group to see your observations.")
        }
    }

    private var preferences: some View {
        VStack {
            HStack { heading("Settings"); Spacer(); link("Back","chevron.left",book.back) }
            ScrollView {
                VStack(alignment:.leading,spacing:10) {
                    if book.scene == nil {
                        caption("Enemy pace")
                        Picker("Pace",selection:$pace) {
                            Text("Gentle").tag(0); Text("Balanced").tag(1); Text("Demanding").tag(2)
                        }.pickerStyle(.segmented)
                    }
                    Toggle("Auto-slash nearby enemies",isOn:$assist)
                    Toggle("Move with right hand",isOn:$left)
                    Toggle("Reduce motion",isOn:$calm)
                    Toggle("Mute sound",isOn:$mute)
                    Toggle("Disable vibration",isOn:$noBuzz)
                    Toggle("Show FPS and frames over 25 ms",isOn:$meter)
                    if book.scene == nil {
                        link("Classic game and original saves","books.vertical",book.classic)
                        Text("Story saves each shrine on this iPhone. Classic has separate profiles and rewards. Reopen the app to return to Story.").font(.footnote)
                    }
                }.padding(.vertical,6)
            }
        }.frame(maxWidth:580).padding()
    }
    private var help: some View {
        VStack(alignment:.leading) {
            HStack { heading("Light the road"); Spacer(); link("Back","chevron.left",book.back) }
            ScrollView {
                VStack(alignment:.leading,spacing:15) {
                    Text("Each chapter has three shrines. Clear the guards and walk to the lantern. Every lit shrine saves your progress.")
                    Label("Drag the round pad to move. Tap Guide to follow the gold sparks. Drag again to take over.",systemImage:"move.3d")
                    Label("Tap Throw to auto-aim. Drag it to aim and release to fire. Slide back to the starting point to cancel. Tap Slash up close.",systemImage:"scope")
                    Label("White outlines warn of an attack. Move out or dash through it.",systemImage:"forward.fill")
                    Label("Choose one boost for the next level. Change pace from Home or enable auto-slash in Settings.",systemImage:"sparkles")
                }.frame(maxWidth:.infinity,alignment:.leading)
            }
        }.frame(maxWidth:620).padding()
    }

    private var hint: String {
        if book.remaining == 0 { return "Follow the sparks to the lantern" }
        if !book.boss.isEmpty { return "\(book.boss)  ·  \(book.percent)%" }
        if book.stage == 0 {
            if book.remaining == 3 { return "Drag to move closer, then tap Slash" }
            return book.remaining == 2 ? "Drag Throw to aim  ·  Release to fire" : "One left  ·  Dash out of danger"
        }
        return "\(book.maps[book.stage].name)  ·  \(book.remaining) left"
    }
    private func combatButton(_ label: String,_ icon: String,_ move: Trail.Move,_ big: Bool = false) -> some View {
        Button { book.scene?.room.act(move) } label: {
            VStack(spacing:1) {
                Image(uiImage:Self.controlsArt[icon] ?? UIImage()).resizable().frame(width:26,height:26)
                Text(label).font(.caption.bold())
            }.frame(width:big ? 76 : 64,height:big ? 76 : 64)
                .background(pine.opacity(0.85),in:Circle())
                .overlay(Circle().stroke(big ? amber : .white.opacity(0.62),lineWidth:big ? 2 : 1))
        }.accessibilityLabel(label)
    }
    private var throwPad: some View {
        VStack(spacing:1) {
            Image(uiImage:Self.controlsArt["throw"] ?? UIImage()).resizable().frame(width:26,height:26)
            Text("Throw").font(.caption.bold())
        }.frame(width:64,height:64)
            .background(pine.opacity(0.87),in:Circle())
            .overlay(Circle().stroke(dragged ? amber : .white.opacity(0.62),lineWidth:2))
            .contentShape(Circle())
            .gesture(DragGesture(minimumDistance:0).onChanged { value in
                let v = Point(x:value.translation.width,y:value.translation.height)
                if v.length >= 10 { dragged = true }
                book.scene?.room.aiming = v.length >= 10 ? v.unit : nil
            }.onEnded { value in
                defer { dragged = false; book.scene?.room.aiming = nil }
                guard book.page == .play else { return }
                let v = Point(x:value.translation.width,y:value.translation.height)
                if v.length >= 10 { book.scene?.room.act(.star,aim:v.unit) }
                else if !dragged { book.scene?.room.act(.star) }
            })
            .accessibilityElement(children:.ignore).accessibilityLabel("Throw").accessibilityAddTraits(.isButton)
            .accessibilityAction { book.scene?.room.act(.star) }
            .onDisappear { dragged = false; book.scene?.room.aiming = nil }
    }
    private var pad: some View {
        Circle().fill(pine.opacity(0.5)).overlay(Circle().stroke(.white.opacity(0.65)))
            .overlay(Circle().fill(.white.opacity(0.82)).frame(width:36,height:36).offset(thumb))
            .frame(width:108,height:108).contentShape(Circle())
            .gesture(DragGesture(minimumDistance:0).onChanged { event in
                let d = Point(x:event.location.x-54,y:event.location.y-54)
                let v = d.length < 6 ? Point.zero : d.unit * min(1,d.length/36)
                thumb = CGSize(width:v.x*36,height:v.y*36)
                book.scene?.room.movement = v
                book.scene?.room.following = false
                book.following = false
            }.onEnded { _ in
                thumb = .zero
                book.scene?.room.movement = .zero
            }).accessibilityLabel("Movement pad").accessibilityHint("Use Guide for automatic movement")
    }
    private func controls(_ size: CGSize) -> some View {
        VStack {
            HStack {
                Text("♥ \(book.life)").font(.headline).foregroundColor(amber).accessibilityLabel("\(book.life) health")
                Spacer()
                Text(hint).font(.subheadline.bold()).lineLimit(2).minimumScaleFactor(0.72)
                    .accessibilityAddTraits(.updatesFrequently)
                Spacer()
                Button(action:book.pause) {
                    Image(systemName:"pause.fill").frame(width:48,height:44).contentShape(Rectangle())
                }.accessibilityLabel("Pause")
            }.padding(.leading,16).background(pine.opacity(0.87),in:Capsule())
            if meter { Text("\(book.fps) FPS  ·  \(book.slow) late").monospacedDigit().padding(5).background(pine,in:Capsule()) }
            Spacer()
            HStack(alignment:.bottom) {
                if !left { pad }
                else { attacks }
                Spacer()
                Button {
                    book.following.toggle()
                    book.scene?.room.following = book.following
                } label: {
                    Label(book.following ? "Stop" : "Guide",systemImage:"location.fill").font(.subheadline.bold())
                        .padding(.horizontal,14).frame(minHeight:44).background(pine.opacity(0.87),in:Capsule())
                }
                Spacer()
                if left { pad } else { attacks }
            }
        }.padding(.horizontal,12).padding(.vertical,6).onDisappear { thumb = .zero }
    }
    private var attacks: some View {
        HStack(alignment:.bottom,spacing:6) {
            combatButton("Dash","dash",.dash).opacity(book.ready ? 1 : 0.45)
            VStack(spacing:6) {
                throwPad
                combatButton("Slash","slash",.slash,true)
            }
        }
    }
    private var summary: some View {
        let paused = book.page == .paused, lost = book.page == .lost, end = book.stage == 17
        return VStack(spacing:12) {
            caption("Level \(book.stage+1)  ·  \(book.maps[book.stage].name)")
            heading(paused ? "Take a breath" : lost ? "The flame is still yours" : end ? "The bells ring at dawn" : "Shrine lit")
            if book.earned { Text(book.inks[book.chapter]+" trail unlocked and equipped").foregroundColor(amber) }
            if paused && book.stage%3 == 2 { Text("Seal  ·  "+Trail.goals[book.chapter]).foregroundColor(amber) }
            if paused || lost {
                Text(lost ? "Dash when the outline appears. Auto-slash is available in Settings." : "Clear every guard, then follow the sparks to the lantern. Home restarts this level.")
                HStack(spacing:18) {
                    action(paused ? "Resume" : "Try again","play.fill") { if paused { book.resume() } else { book.start(book.stage) } }
                    link("Help","questionmark.circle") { book.inspect(.help) }
                    link("Settings","slider.horizontal.3") { book.inspect(.settings) }
                    link("Home","house",book.home)
                }
            } else if end {
                Text("Eighteen flames guide the villagers home. The valley is awake again.")
                action("Return home","house",book.home)
            } else {
                let next = book.stage+1
                Text("Next  ·  "+book.maps[next].name).bold()
                Text(book.lines[next]).frame(maxWidth:580)
                if next%3 != 0 && next == book.lit {
                    caption("Pick a boost to start the next level")
                    HStack(spacing:18) {
                        ForEach(0..<3,id:\.self) { i in
                            link(book.gifts[i],["bolt","heart","wind"][i]) { book.gift = i; book.start(next) }
                        }
                    }
                } else {
                    action("Continue","arrow.right") { book.start(next) }
                }
                link("Home","house",book.home)
            }
        }.multilineTextAlignment(.center).padding(.horizontal,12)
    }
}
