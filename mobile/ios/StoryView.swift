import SwiftUI
import SpriteKit

private let amber = Color(red:1,green:0.8,blue:0.47)
private let pine = Color(red:0.055,green:0.12,blue:0.11)

final class Story: ObservableObject {
    enum Page { case home, profiles, bossIntro, trail, map, chest, relics, dojo, journal, share, help, settings, play, paused, lost, won }
    let maps = (try? TrailMap.load((Bundle.main.resourceURL ?? Bundle.main.bundleURL).appendingPathComponent("levels"))) ?? []
    let chapters = ["The First Flame","Above the City","Across the Reeds","The Last Harvest","Over the Pass","Bells at Dawn"]
    let lines = [
        "Fog swallowed the road home. Carry the last flame to the first shrine so the villagers can follow.",
        "The temple lamps have gone dark. Follow the map to the first lantern and light the fork in the road.",
        "The Iron Guardian bars the gate. Dodge the wide circle and strike while he recovers.",
        "A bell rings above the fog. Carry the flame over the rooftops to find its keeper.",
        "The chimneys hide archers. Dash across their lines of fire to light the high road.",
        "The Chain Duelist hunts the flame. Leave the marked circle before she lands.",
        "The bell falls silent. Lanterns in the reeds mark the ferryman’s lost crossing.",
        "The ferryman left a trail between islands. Find each stranded guard in the mist.",
        "The Thorn Keeper traps your footsteps. Keep moving when the ground turns red.",
        "Beyond the marsh, an orchard hides the old pilgrim road. Follow the path inward.",
        "Leaves cover the river path. Relight the far bank to guide the harvest boats.",
        "The Iron Guardian returns. His shield turns stars aside until his slam ends.",
        "A single light flickers on the pass. Climb to it before the snow covers the road.",
        "The glacier splits the caravan. Clear both paths to reunite the travelers.",
        "One last duel above the clouds. Dash away from the Chain Duelist’s landing mark.",
        "The mountain opens onto a silent temple. Find the door that leads to the bells.",
        "The roads meet again. Carry the flame past the last watch to the tower stairs.",
        "The Bell Warden guards the dawn. Stand inside the hollow ring or dash beyond its edge."
    ]
    @Published var save = StorySave()
    var picks: [Int:Bool] { save.picks }
    var journal: [Trail.Reading] { save.rows }
    var recording: Bool { save.recording }
    var seals: Set<Int> { save.seals }
    var equipped: Int { save.ink }
    var gift: Int { save.gift }
    var lit: Int { save.lit }
    @Published var slot = 0
    @Published var profiles = ["Player 1"]
    var introKey: String { StorySave.slotKey("story.intro",slot) }
    func switchPlayer(_ index: Int) {
        guard page == .profiles, profiles.indices.contains(index) else { return }
        slot = index
        defaults.set(index,forKey:"story.active")
        save = StorySave.load(defaults,slot:index)
        recent = recording ? journal : []
        sessionID = UUID()
        discovery = ""
        coaching = ""
        bonus = ""
        home()
        welcome()
    }
    func newPlayer(_ name: String) {
        guard page == .profiles else { return }
        let clean = String(name.trimmingCharacters(in:.whitespacesAndNewlines).prefix(16))
        profiles.append(clean.isEmpty ? "Player \(profiles.count+1)" : clean)
        defaults.set(profiles,forKey:"story.players")
        switchPlayer(profiles.count-1)
    }
    var firstPractice: Bool { !defaults.bool(forKey:introKey) && lit == 0 }
    var night: Bool { scene?.room.dusk == true }
    var second: Bool { lit == 18 }
    func crack() {
        guard page == .chest, save.crack() else { return }
        save.write(defaults,slot:slot)
        if !defaults.bool(forKey:"trail1.mute") { preview.preview(save.reveal == 1 ? "break_seal" : "kindle") }
        if !defaults.bool(forKey:"trail1.noBuzz") { UIImpactFeedbackGenerator(style:save.reveal == 1 ? .light : .medium).impactOccurred() }
    }
    func train(_ skill: Trail.Skill) {
        guard page == .dojo, save.learn(skill) else { return }
        save.write(defaults,slot:slot)
        if !defaults.bool(forKey:"trail1.mute") { preview.preview("kindle") }
    }
    func choose(_ fighter: Trail.Fighter) {
        guard fighter == .ink || save.hasRonin else { return }
        save.selectedFighter = fighter
        save.write(defaults,slot:slot)
    }
    @Published var discovery = ""
    @Published var bonus = ""
    @Published var matchPrize: StorySave.MatchPrize?
    var expedition: Bool { scene?.room.reading.expedition == true }
    func embark() {
        guard lit >= 3 else { return }
        save.beginRoute()
        save.write(defaults,slot:slot)
        start(save.route[save.leg],voyage:true)
    }
    func openRelic() {
        guard let item = save.open() else { return }
        discovery = StorySave.name(item)+" discovered"
        save.write(defaults,slot:slot)
        if !defaults.bool(forKey:"trail1.mute") {
            preview.effectsLevel = Float(defaults.object(forKey:"story.effects") as? Double ?? 0.8)
            preview.preview("break_seal")
        }
        if !defaults.bool(forKey:"trail1.noBuzz") { UIImpactFeedbackGenerator(style:.light).impactOccurred() }
    }
    func toggle(_ item: Int) {
        save.toggle(item)
        save.write(defaults,slot:slot)
    }
    @Published var unlocked = false
    @Published var coaching = ""
    private var recent = [Trail.Reading]()
    var style: Trail.Style { Trail.Style(journal,picks:picks) }
    func eraseHistory() {
        save.erase()
        sessionID = UUID()
        recent = []
        coaching = ""
        save.write(defaults,purge:true,slot:slot)
    }
    func openChest() {
        guard lit > 0, lit < maps.count, gift == -1 else { return }
        scene = nil
        page = .chest
        if !defaults.bool(forKey:"trail1.mute") {
            preview.effectsLevel = Float(defaults.object(forKey:"story.effects") as? Double ?? 0.8)
            preview.preview("break_seal")
        }
    }
    func claim(_ choice: Trail.Boost) {
        guard page == .chest, save.claim(choice) else { return }
        save.write(defaults,slot:slot)
        stage = next
        showRoute()
    }
    fileprivate let defaults: UserDefaults
    private var sessionID = UUID()
    @Published var loading = false
    @Published var page = Page.home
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
    @Published var lesson: Int?
    @Published var selected = 0
    let preview = TrailAudio()
    func welcome() {
        if ProcessInfo.processInfo.arguments.contains("-story-benchmark") { return }
        if page == .home && lit == 0 && scene == nil && !defaults.bool(forKey:introKey) { start(0,practice:true) }
    }
    func leavePractice() {
        if firstPractice && (lesson ?? 0) < 5 { return }
        defaults.set(true,forKey:introKey)
        home()
    }
    func showRoute() {
        scene = nil
        selected = next
        page = .trail
    }
    func showMap() {
        pause()
        scene?.room.inspectedMap()
        page = .map
    }
    @Published var earned = false
    let inks = ["Honey","Glacier","Jade","Ember","Iris","Dawn"]
    let colors: [UIColor] = [.systemYellow,.systemCyan,.systemMint,.systemOrange,.systemPurple,.white]
    func dyes() -> [Int:UIColor] {
        var dyes = [Int:UIColor]()
        for (slot,item) in save.wear { dyes[slot] = [UIColor.systemRed,.systemPurple,.white][item/5] }
        return dyes
    }
    func setRecording(_ value: Bool) {
        save.recording = value
        if !value { save.reason = "" }
        recent = value ? journal : []
        save.write(defaults,slot:slot)
    }
    func equip(_ index: Int) {
        save.ink = index
        save.wear[4] = nil
        save.write(defaults,slot:slot)
    }
    private func record(_ room: Trail) {
        let row = room.result
        earned = room.mastered && !seals.contains(room.stage/3)
        unlocked = row.won && row.expedition != true && (room.dusk ? stage == save.road : stage == lit)
        let hadRonin = save.hasRonin
        let flawless = save.flawless.contains(stage)
        matchPrize = save.finishMatch(row,mastered:room.mastered,session:sessionID)
        save.write(defaults,slot:slot)
        if !hadRonin && save.hasRonin { bonus = "Ronin unlocked · Equip in Customize" }
        else if !flawless && save.flawless.contains(stage) { bonus = "Perfect win" }
        else { bonus = "" }
        recent = Array((recent + [row]).suffix(60))
        coaching = ""
        if let role = room.reading.endedBy {
            let count = Trail.losses(to:role,in:recent)
            coaching = (count >= 2 ? "\(role.title) ended \(count) recent runs here. " : "\(role.title)  ·  ")+role.advice
        }
    }
    var classic: () -> Void = {}
    private var previous = Page.home
    var chapter: Int { stage/3 }
    var next: Int { save.nextLevel }
    init() {
        #if targetEnvironment(simulator) || STORY_TIMING || (DEBUG && targetEnvironment(macCatalyst))
        let args = ProcessInfo.processInfo.arguments
        if args.contains("-story-test"), let test = UserDefaults(suiteName:"io.orbitboom.story.tests") {
            if !args.contains("-resume-test") { test.removePersistentDomain(forName:"io.orbitboom.story.tests") }
            defaults = test
        } else { defaults = .standard }
        #else
        defaults = .standard
        #endif
        if let names = defaults.stringArray(forKey:"story.players"), !names.isEmpty { profiles = names }
        let active = defaults.integer(forKey:"story.active")
        slot = profiles.indices.contains(active) ? active : 0
        save = StorySave.load(defaults,slot:slot)
        if recording { recent = journal }
        stage = next
    }
    #if targetEnvironment(simulator) || STORY_TIMING
    func runBenchmarkIfRequested() {
        let args = ProcessInfo.processInfo.arguments
        if scene == nil && args.contains("-story-test") && args.contains("-story-benchmark") {
            save.lit = 17
            start(17,benchmark:true)
        }
    }
    #endif
    func start(_ index: Int, practice: Bool = false, benchmark: Bool = false, voyage: Bool = false, dusk: Bool = false) {
        guard !loading, maps.indices.contains(index), index <= lit else { return }
        if !practice && !benchmark && index > 0 && index == lit && gift == -1 { openChest(); return }
        loading = true
        unlocked = false
        stage = index
        let pace = max(0,min(2,defaults.integer(forKey:"trail1.pace")))
        let current = (dusk ? second && index == save.road : index == lit) && !practice && !benchmark && !voyage
        let plan = voyage ? save.routePlan : current ? save.plan : .standard
        let item = voyage ? save.routeGift.rawValue : current ? gift : -1
        let room = Trail(practice ? .dojo : maps[index],stage:index,pace:pace,gift:item,plan:plan,
                         ranks:current ? save.ranks : [:],expedition:voyage,resume:current ? save.checkpoint : nil,dusk:dusk,
                         fighter:practice || benchmark ? .ink : save.fighter,
                         skills:current ? save.skills : [],terrain:current ? save.forecast : nil)
        if current {
            room.checkpointChanged = { [weak self] point in
                guard let self else { return }
                self.save.checkpoint = point
                self.save.write(self.defaults,slot:self.slot)
            }
        }
        bonus = ""
        if practice { room.beginLesson() }
        lesson = room.lesson
        let display = InkScene(room:room,dyes:dyes())
        display.lessonChanged = { [weak self] step in self?.lesson = step }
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
            if !benchmark && !practice && Trail.boss(at:index) != nil {
                self.page = .bossIntro
                return
            }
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
        scene.sound.musicLevel = Float(defaults.object(forKey:"story.music") as? Double ?? 0.6)
        scene.sound.effectsLevel = Float(defaults.object(forKey:"story.effects") as? Double ?? 0.8)
        scene.room.focusEnabled = !defaults.bool(forKey:"story.noFocus")
        scene.room.aimHelp = !defaults.bool(forKey:"story.precise")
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
        lesson = nil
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
    @AppStorage("story.music") var music = 0.6
    @AppStorage("story.effects") var effects = 0.8
    @State private var bladeStart: Date?
    @State private var bladeTask: Task<Void,Never>?
    @State private var charged = false
    @AppStorage("story.noFocus") var noFocus = false
    @State private var activePad: Trail.Move?
    @State private var dragged = false
    @AppStorage("story.precise") var precise = false
    @State private var advanced = false
    @State private var topic = 0
    @State private var showStyle = true
    @State private var adult = false
    @State private var consent = false
    @State private var dataURL: URL?
    @State private var shareError = false
    @State private var moonMap = false
    @State private var naming = false
    @State private var playerName = ""
    @State private var purchase: Trail.Skill?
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
                    if book.page != .home { pine.opacity(book.page == .trail ? 0.32 : 0.67).ignoresSafeArea() }
                    if !gentle { Motes().ignoresSafeArea() }
                }
                Group {
                    if book.loading {
                        ProgressView("Lighting the path…")
                    } else if book.maps.count != 18 { action("Open classic game","book",book.classic) }
                    else {
                        switch book.page {
                        case .home: landing(geo.size)
                        case .profiles: profiles
                        case .trail: atlas
                        case .map: fullMap
                        case .chest: chest
                        case .journal: journal
                        case .relics: relics
                        case .dojo: dojo
                        case .share: sharing
                        case .settings: preferences
                        case .help: help
                        case .bossIntro: bossIntro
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

    private var profiles: some View {
        VStack {
            HStack {
                heading("Players")
                Spacer()
                link("Home","house") { book.home(); book.welcome() }
            }
            ScrollView {
                ForEach(book.profiles.indices,id:\.self) { index in
                    let data = StorySave.load(book.defaults,slot:index)
                    Button { book.switchPlayer(index) } label: {
                        HStack(spacing:14) {
                            Image(systemName:index == book.slot ? "checkmark.circle.fill" : "person.circle")
                                .font(.title).foregroundColor(amber)
                            Text(book.profiles[index]).font(.headline)
                            Spacer()
                            Text("\(data.lit+data.road) / 36 cleared").font(.subheadline)
                            Image(systemName:"chevron.right")
                        }.padding().background(pine,in:RoundedRectangle(cornerRadius:16))
                    }
                }
            }
            action("New profile","person.badge.plus") { playerName = ""; naming = true }
            Text("Each player has a separate journey on this device. Settings are shared.").font(.footnote)
        }.padding().frame(maxWidth:560)
        .alert("New profile",isPresented:$naming) {
            TextField("Player name",text:$playerName)
            Button("Start fresh") { book.newPlayer(playerName) }
            Button("Cancel",role:.cancel) {}
        } message: { Text("Start with practice. Your current progress stays saved.") }
    }

    private func portrait(_ fighter: Trail.Fighter, size: CGFloat) -> some View {
        let dyes = book.dyes()
        let tint = Color(uiColor:dyes[4] ?? (book.equipped >= 0 ? book.colors[book.equipped] : fighter == .ink ? .systemOrange : .systemCyan))
        let art = fighter == .ronin ? InkArt.costume(Self.roninIdle,dyes:dyes,silk:true)
            : InkArt.costume(Self.idle,dyes:dyes)
        return ZStack {
            Circle().fill(RadialGradient(colors:[tint.opacity(0.8),tint.opacity(0.12),.clear],center:.center,startRadius:0,endRadius:size*0.52))
            Circle().trim(from:0.04,to:0.96).stroke(tint,lineWidth:2).rotationEffect(.degrees(90)).padding(size*0.09)
                .shadow(color:tint,radius:6)
            Ellipse().fill(.black.opacity(0.55)).frame(width:size*0.55,height:size*0.08).offset(y:size*0.28)
            Image(uiImage:art).resizable().scaledToFit().scaleEffect(1.26)
                .shadow(color:tint.opacity(0.65),radius:4)
        }.frame(width:size,height:size).accessibilityHidden(true)
    }
    private static let roninIdle = InkArt.frames("ronin-south-idle").first ?? UIImage()
    private static let idle = InkArt.image("characters/player/east/idle/ninja_east_idle_01.png")
    private func wardrobe() { book.discovery = ""; book.page = .relics }
    private static let coinFrames = InkArt.frames("coin")
    private var coins: some View {
        HStack(spacing:2) {
            TimelineView(.periodic(from:.now,by:0.1)) { tick in
                let index = gentle ? 0 : Int(tick.date.timeIntervalSinceReferenceDate*10)%32
                if let coin = Self.coinFrames.dropFirst(index).first ?? Self.coinFrames.first {
                    Image(uiImage:coin).resizable().frame(width:32,height:32)
                }
            }.frame(width:32,height:32)
            Text(book.save.trainingPoints == 1 ? "1 coin" : "\(book.save.trainingPoints) coins")
        }
            .font(.subheadline.bold()).foregroundColor(amber).lineLimit(1)
    }
    private func landing(_ size: CGSize) -> some View {
        let done = book.save.storyComplete
        let progress = book.second ? book.save.road : book.lit
        let compact = size.height < 350
        let pending = book.save.pendingChest
        let primary = pending ? (book.save.reveal == 2 ? "Pick power-up" : "Open chest") : done ? "Replay finale" : book.second ? "Play Nightfall" : book.stage == 0 ? "Start journey" : "Continue journey"
        return VStack(alignment:.leading,spacing:4) {
            HStack(spacing:14) {
                Text("SHROUD").font(.system(size:22,design:.serif)).tracking(5)
                Spacer()
                coins
                link("How to play","questionmark.circle") { book.inspect(.help) }
                link("Settings","slider.horizontal.3") { book.inspect(.settings) }
            }.shadow(radius:4)
            Spacer(minLength:0)
            HStack {
                VStack(alignment:.leading,spacing:8) {
                    caption(done ? "Journey complete" : book.second ? "Nightfall  ·  Chapter \(book.chapter+1)" : "Chapter \(book.chapter+1)  ·  \(book.chapters[book.chapter])")
                    Text(done ? "The road home" : book.maps[book.stage].name)
                        .font(.system(size:compact ? 32 : 42,weight:.medium,design:.serif)).minimumScaleFactor(0.65).lineLimit(1)
                    Text(pending ? "Choose a power-up for this level." : done ? "Try an expedition or replay for a perfect win." : book.second ? "Defeat the full patrol. Return to the entrance." : book.lines[book.stage])
                        .font(compact ? .subheadline : .body).lineLimit(3).minimumScaleFactor(0.82).shadow(radius:3)
                    HStack(spacing:6) {
                        ForEach(0..<3,id:\.self) { i in
                            let idx = 3*book.chapter+i
                            if i > 0 { Capsule().fill(idx <= progress ? amber : .white.opacity(0.4)).frame(width:18,height:2) }
                            Image(systemName:idx < progress ? "checkmark.circle.fill" : idx == progress ? "play.circle.fill" : "lock.circle")
                                .foregroundColor(idx <= progress ? amber : .white.opacity(0.6))
                        }
                        Text(done ? "36 of 36" : "Level \(book.lit+book.save.road+1) of 36").font(.subheadline.bold())
                    }
                }.frame(maxWidth:400,alignment:.leading)
                Spacer(minLength:4)
                Button(action:wardrobe) {
                    VStack(spacing:-6) {
                        portrait(book.save.fighter,size:min(240,size.height*0.43))
                        Label(book.save.pending > 0 ? "\(book.save.pending) outfit chest\(book.save.pending == 1 ? "" : "s")" : "Customize",systemImage:book.save.pending > 0 ? "gift.fill" : "tshirt.fill")
                            .font(.subheadline.bold()).padding(10).background(pine.opacity(0.9),in:Capsule())
                    }
                }.accessibilityLabel("Customize").accessibilityHint("Change fighter or open outfit chests")
            }
            Spacer(minLength:0)
            HStack(spacing:18) {
                action(primary,pending ? "gift.fill" : "play.fill") { book.start(book.stage,dusk:book.second) }
                link("Your path","map") { moonMap = book.second; book.showRoute() }
                link("Upgrades","bolt.fill") { book.page = .dojo }
                link("Profile","person.crop.circle.fill") { showStyle = true; book.page = .journal }
            }.lineLimit(1).minimumScaleFactor(0.75)
        }.padding(.horizontal,20).padding(.vertical,compact ? 4 : 12).frame(maxWidth:970)
    }
    private var atlasProgress: Int { moonMap ? book.save.road : book.lit }
    private var atlas: some View {
        let n = book.selected
        let chapter = n/3
        let terrain = book.save.terrain(n,dusk:moonMap)
        return VStack(spacing:6) {
            HStack {
                link("Home","chevron.left",book.home)
                Spacer()
                caption("Chapter \(chapter+1) of 6")
                if book.second {
                    link(moonMap ? "Nightfall" : "Daylight","arrow.triangle.2.circlepath") {
                        moonMap.toggle()
                        book.selected = moonMap ? book.next : 0
                    }
                } else { Text(book.chapters[chapter]).font(.headline) }
                Spacer()
                Text("\(atlasProgress)/18 cleared").font(.subheadline.bold())
            }
            HStack(spacing:0) {
                chapterArrow(-1,chapter)
                GeometryReader { box in
                    let w = box.size.width, h = box.size.height
                    let points = [CGPoint(x:w*0.17,y:h*0.6),CGPoint(x:w*0.5,y:h*0.32),CGPoint(x:w*0.83,y:h*0.55)]
                    ForEach(0..<2,id:\.self) { i in
                        Path { line in
                            line.move(to:points[i])
                            line.addCurve(to:points[i+1],control1:CGPoint(x:points[i].x+w*0.18,y:points[i].y),
                                          control2:CGPoint(x:points[i+1].x-w*0.18,y:points[i+1].y))
                        }.stroke(chapter*3+i < atlasProgress ? amber : .white.opacity(0.55),
                                 style:StrokeStyle(lineWidth:3,lineCap:.round,dash:chapter*3+i < atlasProgress ? [] : [3,8]))
                    }
                    ForEach(0..<3,id:\.self) { i in
                        routeNode(chapter*3+i).position(points[i])
                    }
                }
                chapterArrow(1,chapter)
            }.id(chapter).transition(.opacity)
            HStack(spacing:14) {
                VStack(alignment:.leading,spacing:4) {
                    Text("\(terrain.name)  ·  "+terrain.tip).font(.subheadline.bold())
                    if n == atlasProgress, let change = book.save.forecast {
                        Label(change.cause+" → "+change.name,systemImage:change.symbol).foregroundColor(.mint)
                    } else if n == atlasProgress && n > 0 { Text(book.save.plan.hint).foregroundColor(.mint) }
                    if n == atlasProgress, let item = Trail.Boost(rawValue:book.gift) {
                        Text(item.title+" equipped  ·  "+item.detail).foregroundColor(amber)
                    } else if n > atlasProgress {
                        Text("Finish \(book.maps[n-1].name) first.")
                    } else if moonMap {
                        Text("Return to the old entrance. Defeat the full patrol.")
                    } else if n%3 == 2 {
                        Text(book.seals.contains(chapter) ? book.inks[chapter]+" trail earned" :
                            book.inks[chapter]+" trail  ·  "+Trail.goals[chapter])
                    } else {
                        Text("Unlocks "+book.maps[n+1].name+" and a chest.")
                    }
                }.font(.subheadline).frame(maxWidth:.infinity,alignment:.leading)
                if !moonMap && n == atlasProgress && n > 0 && book.gift == -1 {
                    action(book.save.reveal == 2 ? "Pick power-up" : "Open chest","shippingbox.fill",book.openChest)
                } else if n <= atlasProgress {
                    action(n == atlasProgress ? "Play" : "Replay","play.fill") { book.start(n,dusk:moonMap) }
                } else {
                    action("Level \(book.next+1)","location.fill") { book.selected = book.next }
                }
            }.padding(12).background(pine.opacity(0.91),in:RoundedRectangle(cornerRadius:20))
        }.padding(.horizontal,18).padding(.vertical,6)
            .animation(gentle ? nil : .easeInOut(duration:0.22),value:n)
    }
    private func chapterArrow(_ delta: Int,_ chapter: Int) -> some View {
        let target = chapter+delta
        return Button {
            if (0..<6).contains(target) { book.selected = target == book.next/3 ? book.next : 3*target }
        } label: {
            Image(systemName:delta < 0 ? "chevron.left" : "chevron.right")
                .frame(width:44,height:44).background(pine.opacity(0.82),in:Circle())
        }.accessibilityLabel(delta < 0 ? "Previous chapter" : "Next chapter")
            .disabled(!(0..<6).contains(target)).opacity((0..<6).contains(target) ? 1 : 0.25)
    }
    private var bossIntro: some View {
        let enemy = Trail.boss(at:book.stage) ?? .guardian
        return ZStack {
            pine.opacity(0.74).ignoresSafeArea()
            HStack(spacing:16) {
                VStack(alignment:.leading,spacing:10) {
                    Text("BOSS · "+book.maps[book.stage].name.uppercased())
                        .font(.caption.bold()).tracking(1.5).foregroundColor(amber)
                    Text(enemy.title).font(.system(size:38,weight:.medium,design:.serif))
                        .lineLimit(1).minimumScaleFactor(0.65)
                    Text(enemy.power).font(.headline).foregroundColor(amber)
                    Text(enemy.advice).font(.subheadline).fixedSize(horizontal:false,vertical:true)
                    HStack {
                        action("Fight","bolt.fill",book.resume)
                        link("Back to trail","map") {
                            let stage = book.stage
                            moonMap = book.night
                            book.showRoute()
                            book.selected = stage
                        }
                    }.padding(.top,6)
                }.frame(maxWidth:.infinity,alignment:.leading)
                Image(uiImage:InkArt.frames(enemy.rawValue+"-idle").first ?? InkArt.ink(enemy.rawValue)).resizable().scaledToFit()
                    .frame(maxWidth:148,maxHeight:148).shadow(color:amber.opacity(0.45),radius:14)
                    .accessibilityHidden(true)
            }
            .padding(22).frame(maxWidth:682,minHeight:248)
            .background(RoundedRectangle(cornerRadius:8).fill(pine))
            .overlay(RoundedRectangle(cornerRadius:8).stroke(Color(red:0.27,green:0.37,blue:0.32)))
            .padding(.horizontal,12)
        }
    }
    private func routeNode(_ n: Int) -> some View {
        let active = n == book.selected, open = n <= atlasProgress
        let enemy = Trail.boss(at:n)
        let state = n < atlasProgress ? "Cleared" : open ? "Next" : "Locked"
        return Button { book.selected = n } label: {
            VStack(spacing:3) {
                HStack(spacing:3) {
                    if let enemy {
                        Image(uiImage:InkArt.frames(enemy.rawValue+"-idle").first ?? InkArt.ink(enemy.rawValue)).resizable().scaledToFit()
                            .frame(width:44,height:44).shadow(color:.red,radius:5)
                    } else {
                        Image(systemName:n < atlasProgress ? "checkmark" : open ? "flame.fill" : "lock.fill").font(.caption)
                    }
                    Text("\(n+1+(moonMap ? 18 : 0))").font(.headline)
                }.frame(width:enemy == nil ? 52 : 78,height:enemy == nil ? 52 : 78).foregroundColor(active ? pine : open ? amber : .white)
                    .background(active ? amber : pine,in:Circle())
                    .overlay(Circle().stroke(open ? amber : .white.opacity(0.6),lineWidth:2))
                    .shadow(color:active ? amber.opacity(0.8) : .clear,radius:10)
                    .overlay(alignment:.topTrailing) {
                        if enemy != nil && n != atlasProgress {
                            Image(systemName:open ? "checkmark.circle.fill" : "lock.fill")
                                .font(.caption).foregroundColor(amber).padding(4).background(pine,in:Circle())
                        }
                    }
                Text(enemy.map { "BOSS · "+$0.title } ?? book.maps[n].name).font(.caption.bold()).lineLimit(1).minimumScaleFactor(0.62)
                    .padding(.horizontal,6).padding(.vertical,4).background(pine.opacity(0.9),in:Capsule())
            }.frame(maxWidth:148)
        }.accessibilityLabel("Level \(n+1+(moonMap ? 18 : 0)), \(enemy?.title ?? book.maps[n].name), \(state)")
    }
    private func radar(_ room: Trail, expanded: Bool) -> some View {
        let floors = room.map.floors
        let width = CGFloat(floors.map{$0.x+$0.w}.max() ?? 1)+1
        let top = CGFloat(floors.map{$0.y}.min() ?? 1)-1
        let height = CGFloat(floors.map{$0.y+$0.h}.max() ?? 1)+1-top
        // Capture values on the main thread. The same mutable Trail instance lives for the entire level.
        let hero = room.hero, facing = room.facing, lantern = room.shrine
        let markers = room.guards.filter { $0.hp > 0 }.map { ($0.at,$0.kind.boss,$0.runner) }
        let closed = room.closed, bamboo = room.bamboo, branch = room.branch
        return Canvas { ctx, size in
            let scale = min(size.width/width,size.height/height)
            ctx.translateBy(x:(size.width-width*scale)/2,y:(size.height-height*scale)/2-top*scale)
            for tile in floors {
                let box = CGRect(x:CGFloat(tile.x)*scale,y:CGFloat(tile.y)*scale,width:CGFloat(tile.w)*scale,height:CGFloat(tile.h)*scale)
                ctx.fill(Path(box),with:.color(Color(white:0.36)))
            }
            func mark(_ at: Point,_ radius: CGFloat,_ color: Color,_ square: Bool = false) {
                let rect = CGRect(x:at.x*scale-radius,y:at.y*scale-radius,width:2*radius,height:2*radius)
                ctx.fill(square ? Path(rect) : Path(ellipseIn:rect),with:.color(color))
            }
            if let fork = room.fork {
                for (i,r) in fork.branches.enumerated() where r.count == 4 {
                    let center = Point(x:r[0]+r[2]/2,y:r[1]+r[3]/2)
                    let color: Color = i == fork.exposed_branch ? .orange : .mint
                    let rect = CGRect(x:r[0]*scale,y:r[1]*scale,width:r[2]*scale,height:r[3]*scale)
                    ctx.fill(Path(rect),with:.color(color.opacity(0.22)))
                    if expanded {
                        let name = (branch == i ? "✓ " : "")+(i == fork.exposed_branch ? "Alert" : "Quiet")
                        ctx.draw(Text(name).font(.caption2.bold()).foregroundColor(color),at:CGPoint(x:center.x*scale,y:r[1]*scale-7))
                    }
                }
            }
            for gate in closed {
                let box = CGRect(x:gate.x*scale,y:gate.y*scale,width:max(2,gate.w*scale),height:max(2,gate.h*scale))
                ctx.fill(Path(box),with:.color(.red))
            }
            for site in room.map.checkpoints where !room.dusk { mark(site.point,expanded ? 5 : 2,.cyan,true) }
            for stem in bamboo { mark(stem,expanded ? 2 : 1,.green,true) }
            for (point,boss,runner) in markers {
                let radius: CGFloat = boss ? (expanded ? 8 : 4) : (expanded ? 5 : 3)
                mark(point,radius+1,pine,boss)
                mark(point,radius,boss ? .purple : .init(red:1,green:0.36,blue:0.32),boss)
                if runner { mark(point,radius/2,.mint) }
            }
            mark(lantern,expanded ? 10 : 6,pine,true)
            mark(lantern,expanded ? 8 : 4.5,amber,true)
            mark(lantern,expanded ? 4 : 2,.white)
            mark(hero,expanded ? 8 : 5,pine)
            mark(hero,expanded ? 6 : 3.6,.white)
            let tip = hero*scale + facing*(expanded ? 13 : 7)
            var pointer = Path()
            pointer.move(to:CGPoint(x:hero.x*scale,y:hero.y*scale))
            pointer.addLine(to:CGPoint(x:tip.x,y:tip.y))
            ctx.stroke(pointer,with:.color(.white),lineWidth:2)
        }.padding(4).background(pine.opacity(0.85),in:RoundedRectangle(cornerRadius:12))
    }
    private var fullMap: some View {
        VStack {
            HStack {
                heading(book.scene?.room.map.name ?? "Map")
                Spacer()
                link("Resume","play.fill",book.resume)
            }
            if let room = book.scene?.room { radar(room,expanded:true) }
            if book.lesson != nil {
                Label("White is you. Reach the gold lantern to finish.",systemImage:"map.fill").foregroundColor(amber)
            } else if let room = book.scene?.room {
                Text("\(room.remaining) left  ·  White · you   Red · guards   Mint center · Runner   Purple · boss   Gold · lantern").font(.footnote.bold())
                if !room.dusk && !room.map.checkpoints.isEmpty { Text("Red gates open as guards fall. Visit a blue refuge for a Story checkpoint.").font(.caption) }
                Text(room.alert.map { $0 ? "Alert route · shorter enemy rests" : "Quiet route · longer enemy rests" } ?? "Choose a lane. Alert patrols recover faster. Quiet patrols recover slower.").font(.footnote).foregroundColor(amber)
            }
        }.padding().frame(maxWidth:640)
    }
    private var journal: some View {
        VStack {
            HStack {
                heading(book.profiles[book.slot]).lineLimit(1)
                Spacer()
                link("Switch player","person.2.fill") { book.page = .profiles }
                link("Home","house",book.home)
            }
            Picker("Journal section",selection:$showStyle) {
                Text("Trails").tag(false)
                Text("Play style").tag(true)
            }.pickerStyle(.segmented)
            ScrollView {
                VStack(alignment:.leading,spacing:12) {
                    if !showStyle {
                        caption("Unlocked trails  ·  \(book.seals.count) of 6")
                        Text("Complete a boss challenge. Tap a color to equip it.").font(.subheadline)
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
                        HStack {
                            Label("\(book.lit+book.save.road) / 36 levels",systemImage:"flag.fill")
                            Spacer()
                            Label("\(book.seals.count) / 6 trails",systemImage:"wind")
                            Spacer()
                            coins
                        }.font(.subheadline.bold())
                        traitCards
                        if book.style.total > 0 { tactics }
                        DisclosureGroup("History and privacy") {
                            VStack(alignment:.leading,spacing:8) {
                                Button { book.setRecording(!book.recording) } label: {
                                    HStack {
                                        Label("Track my play style on this device",systemImage:"lock.shield")
                                        Spacer()
                                        Text(book.recording ? "On" : "Off").bold()
                                            .padding(.horizontal,14).padding(.vertical,6)
                                            .background(book.recording ? Color.mint : .white.opacity(0.22),in:Capsule())
                                            .foregroundColor(book.recording ? pine : .white)
                                    }.frame(minHeight:44).contentShape(Rectangle())
                                }.accessibilityLabel("Track my play style on this device").accessibilityValue(book.recording ? "On" : "Off")
                                Text(book.recording ? "Private to this device · Last 60 runs and 60 changes. Map scores stay until erased." : "Enable to keep the reasons and scores here. The next patrol can still respond to your last level.").font(.footnote)
                                if book.journal.contains(where:{ $0.rules == 6 }) {
                                    link("Review and share play data","square.and.arrow.up") { book.page = .share }
                                }
                                if !book.journal.isEmpty || !book.picks.isEmpty || !book.save.ledger.history.isEmpty {
                                    Picker("Controls",selection:$assistedRuns) {
                                        Text("Manual play").tag(false)
                                        Text("Guide or auto-slash").tag(true)
                                    }.pickerStyle(.segmented)
                                    ForEach([6,5,4,3,2,1],id:\.self) { version in
                                        if book.journal.contains(where:{ ($0.rules ?? 1) == version && $0.assisted == assistedRuns }) {
                                            caption(version == 6 ? "Current combat" : "Earlier combat · rules \(version)")
                                            ForEach(0..<3,id:\.self) { difficulty in
                                                observations(difficulty,version:version)
                                            }
                                        }
                                    }
                                    if !book.journal.contains(where:{$0.assisted == assistedRuns}) {
                                        Text("Finish a level in this control group to see your observations.")
                                    }
                                    Button("Erase play history") { erase = true }.frame(minHeight:44)
                                        .confirmationDialog("Erase play history?",isPresented:$erase) {
                                            Button("Erase history and keep rewards",role:.destructive) {
                                                book.eraseHistory()
                                            }
                                        }
                                }
                            }.padding(.vertical,8)
                        }
                    }
                }
            }
        }.frame(maxWidth:650).padding()
    }
    private var traitCards: some View {
        let ledger = book.save.ledger
        return VStack(alignment:.leading,spacing:12) {
            HStack(alignment:.top,spacing:10) {
                ForEach(Trail.Trait.allCases,id:\.self) { trait in
                    let marks = ledger.marks(trait)
                    let score = ledger.score(trait)
                    let plus = marks.reduce(0) { $0+$1.plus }, minus = marks.reduce(0) { $0+$1.minus }
                    let color: Color = trait == .risk ? .orange : trait == .fortitude ? .mint : .cyan
                    let icon = trait == .risk ? "flame.fill" : trait == .fortitude ? "shield.fill" : "arrow.triangle.2.circlepath"
                    VStack(spacing:5) {
                        HStack {
                            Image(systemName:icon).foregroundColor(color)
                            Text(trait.rawValue).font(.subheadline.bold()).lineLimit(1).minimumScaleFactor(0.8)
                        }
                        ZStack {
                            Circle().stroke(color.opacity(0.16),lineWidth:7)
                            Circle().trim(from:0,to:marks.isEmpty ? 0 : CGFloat(score)/100)
                                .stroke(color,style:StrokeStyle(lineWidth:7,lineCap:.round))
                                .rotationEffect(.degrees(-90)).shadow(color:color.opacity(0.55),radius:4)
                            Text(marks.isEmpty ? "—" : "\(score)").font(.title2.bold().monospacedDigit())
                        }.frame(width:66,height:66).padding(5)
                        Text(marks.isEmpty ? (trait == .risk ? "Choose a route" : trait == .fortitude ? "Try a parry" : "Switch attacks") : "\(marks.count) \(marks.count == 1 ? "level" : "levels")  ·  +\(plus)  −\(minus)").font(.caption)
                    }.padding(9).frame(maxWidth:.infinity)
                        .background(pine.opacity(0.9),in:RoundedRectangle(cornerRadius:16))
                        .accessibilityElement(children:.combine)
                }
            }
            if let change = ledger.history.last {
                DisclosureGroup("Last change · "+change.title) {
                    breakdown(change)
                    if !book.save.reason.isEmpty { Text(book.save.reason+" "+book.save.plan.hint).font(.footnote).foregroundColor(.mint) }
                    ForEach(ledger.history.indices.dropLast().reversed(),id:\.self) { i in
                        let event = ledger.history[i]
                        DisclosureGroup("Level \(event.level+1) · "+event.title) { breakdown(event) }.padding(.vertical,6)
                    }
                }
            }
            DisclosureGroup("What changes a trait?") {
                VStack(alignment:.leading,spacing:8) {
                    ForEach(Trail.Trait.allCases,id:\.self) { trait in Text(trait.rawValue+" · "+trait.meaning) }
                    Text("Scores start at 50. A deliberate response counts once per reason. Each map has at most three votes of weight per trait. Training in health or damage also counts toward risk. A replay replaces only traits it shows. A chest counts once for its destination. The first risk choice moves about 13 points. Other traits move about 8. Later scores reflect the balance of choices.")
                    Text("An empty score means no evidence. Neither end of Risk taking is better. These are patterns in this game. Practice, automatic combat and older records do not supply combat votes.")
                }.font(.subheadline).padding(.vertical,8)
            }
        }
    }
    private func breakdown(_ event: Trail.Change) -> some View {
        VStack(alignment:.leading,spacing:6) {
            Text(event.note).foregroundColor(.mint)
            ForEach(Trail.Trait.allCases,id:\.self) { trait in
                let votes = event.votes.filter { $0.trait == trait }
                Text(event.line(trait)+(votes.isEmpty ? "  ·  No new evidence" : "")).bold()
                ForEach(votes.indices,id:\.self) { i in
                    Text((votes[i].positive ? "+  " : "−  ")+votes[i].why)
                }
            }
        }.font(.subheadline).frame(maxWidth:.infinity,alignment:.leading)
    }
    private func emblem(_ symbol: String, _ tint: Color, active: Bool = true) -> some View {
        ZStack {
            Circle().fill(RadialGradient(colors:[tint.opacity(0.5),pine],center:.center,startRadius:0,endRadius:32))
            Circle().stroke(tint.opacity(0.4),lineWidth:1)
            ForEach(0..<3,id:\.self) { n in
                Circle().trim(from:0.035,to:0.29).stroke(tint,style:StrokeStyle(lineWidth:3,lineCap:.round))
                    .rotationEffect(.degrees(Double(n)*120-90)).padding(5)
            }
            Image(systemName:symbol).font(.system(size:25,weight:.bold))
                .foregroundColor(.white).shadow(color:tint,radius:4)
        }.frame(width:68,height:68).shadow(color:active ? tint.opacity(0.7) : .clear,radius:9)
    }
    private func upgrade(_ skill: Trail.Skill) -> some View {
        let rank = book.save.rank(skill), cost = book.save.cost(skill)
        let ready = book.save.trainingPoints >= cost && rank < 2
        let color: Color = skill == .heart ? .pink : skill == .step ? .cyan : amber
        return Button { purchase = skill } label: {
            VStack(spacing:6) {
                emblem(skill.symbol,color,active:ready || rank > 0)
                HStack(spacing:0) {
                    ForEach(0..<2,id:\.self) { n in
                        if n > 0 { Rectangle().fill(rank == 2 ? color : .white.opacity(0.32)).frame(width:32,height:2) }
                        Rectangle().fill(n < rank ? color : pine).frame(width:10,height:10)
                            .overlay(Rectangle().stroke(color,lineWidth:1.5)).rotationEffect(.degrees(45))
                    }
                }
                Text(skill.title+" · \(rank) / 2").font(.headline)
                Text(skill.benefit).font(.subheadline).multilineTextAlignment(.center).frame(minHeight:36)
                Label(rank == 2 ? "Max" : "\(cost) coins",systemImage:rank == 2 ? "checkmark" : ready ? "plus" : "lock.fill")
                    .font(.subheadline.bold()).padding(.horizontal,14).frame(minHeight:34)
                    .background(ready ? color : .white.opacity(0.1),in:Capsule()).foregroundColor(ready ? pine : .white)
            }.padding(10).frame(maxWidth:.infinity).background(pine.opacity(0.88),in:RoundedRectangle(cornerRadius:20))
                .overlay(RoundedRectangle(cornerRadius:20).stroke(color.opacity(ready ? 0.9 : 0.3)))
        }.disabled(!ready).accessibilityLabel(skill.title+" · \(rank) / 2").accessibilityHint(skill.benefit+" · \(cost) coins")
    }
    private var dojo: some View {
        VStack {
            HStack(spacing:18) {
                heading("Upgrades")
                Spacer()
                coins
                link("Home","house",book.home)
            }
            ScrollView {
                HStack(spacing:12) {
                    ForEach(Trail.Skill.allCases,id:\.self) { skill in upgrade(skill) }
                }.padding(4)
                Text("Win +1 coin  ·  Loss +1 piece  ·  3 pieces make a coin  ·  Every third Story chest +1")
                    .font(.footnote)
                DisclosureGroup("Active Story power-ups") {
                    let active = Trail.Boost.allCases.filter { book.save.ranks[$0.rawValue] != nil }
                    if active.isEmpty { Text("Choose power-ups after clearing levels.").font(.subheadline) }
                    ForEach(active,id:\.rawValue) { item in
                        HStack {
                            Text(item.title+" ×\(book.save.ranks[item.rawValue] ?? 0)").bold()
                            Spacer()
                            Text(item.detail)
                        }.font(.subheadline)
                    }
                }.padding(.vertical,8)
            }
        }.frame(maxWidth:700).padding(.horizontal,14).padding(.vertical,6)
            .confirmationDialog("Upgrade "+(purchase?.title ?? "")+"?",isPresented:Binding(get:{ purchase != nil },set:{ if !$0 { purchase = nil } }),titleVisibility:.visible) {
                if let item = purchase {
                    Button("Spend \(book.save.cost(item)) coins") { book.train(item); purchase = nil }
                    Button("Cancel",role:.cancel) { purchase = nil }
                }
            }
    }
    private struct SharePanel: UIViewControllerRepresentable {
        let file: URL
        func makeUIViewController(context: Context) -> UIActivityViewController {
            UIActivityViewController(activityItems:[file],applicationActivities:nil)
        }
        func updateUIViewController(_ controller: UIActivityViewController,context: Context) {}
    }
    private var sharing: some View {
        VStack {
            HStack { heading("Share play data"); Spacer(); link("Back","chevron.left") { book.page = .journal } }
            ScrollView {
                VStack(alignment:.leading,spacing:10) {
                    Text("Optional · Invited adults only").bold().foregroundColor(amber)
                    Text("This file includes up to 60 results and 60 changes, tactics, settings, assists, choices, skills and random session and attempt IDs. There is no device ID. Patterns or your sharing account may identify you.")
                    Text("Share only with your playtest organizer for game analysis and future gameplay model training. Check the invitation for the organizer’s contact and retention date. Keep the report ID to request deletion. Erasing here cannot recall a shared copy.")
                    DisclosureGroup("Preview the JSON file") {
                        if let report = previewReport {
                            Text(String(decoding:report,as:UTF8.self)).font(.caption.monospaced()).textSelection(.enabled)
                        }
                    }
                    Toggle("I am 18 or older",isOn:$adult)
                    Toggle("I agree to share this report for those purposes",isOn:$consent)
                    action("Choose where to share","square.and.arrow.up") {
                        guard adult && consent, let data = previewReport else { return }
                        do {
                            let file = FileManager.default.temporaryDirectory.appendingPathComponent("Shroud-\(UUID().uuidString).json")
                            try data.write(to:file,options:[.atomic,.completeFileProtection])
                            dataURL = file
                        } catch { shareError = true }
                    }.disabled(!adult || !consent || previewReport == nil).opacity(adult && consent ? 1 : 0.5)
                    if shareError || previewReport == nil { Text("Couldn’t prepare this file. Check free space and reopen this page.") }
                }
            }
        }.frame(maxWidth:600).padding()
            .onAppear { previewReport = try? book.save.report(); adult = false; consent = false; shareError = false }
            .sheet(isPresented:Binding(get:{ dataURL != nil },set:{ if !$0 { removeShareFile() } })) {
                if let file = dataURL { SharePanel(file:file) }
            }
            .onDisappear { removeShareFile(); previewReport = nil }
    }
    @State private var previewReport: Data?
    private func removeShareFile() {
        if let file = dataURL { try? FileManager.default.removeItem(at:file) }
        dataURL = nil
        consent = false
    }
    private func fighterCard(_ hero: Trail.Fighter) -> some View {
        let open = hero == .ink || book.save.hasRonin
        let wearing = book.save.fighter == hero
        return Button { book.choose(hero) } label: {
            HStack(spacing:4) {
                portrait(hero,size:86).opacity(open ? 1 : 0.5)
                VStack(alignment:.leading,spacing:5) {
                    Label(hero.rawValue,systemImage:!open ? "lock.fill" : wearing ? "checkmark.circle.fill" : "circle")
                        .font(.headline).foregroundColor(wearing ? amber : .white)
                    Text(open ? hero.detail : "Beat the Thorn Keeper · Level 9").font(.subheadline).multilineTextAlignment(.leading)
                }
            }.padding(6).frame(maxWidth:.infinity,alignment:.leading).background(pine,in:RoundedRectangle(cornerRadius:16))
            .overlay(RoundedRectangle(cornerRadius:16).stroke(wearing ? amber : .clear))
        }.disabled(!open).accessibilityLabel(hero.rawValue).accessibilityHint(hero.detail)
    }
    private var relics: some View {
        let save = book.save
        return VStack {
            HStack { heading("Customize"); Spacer(); link("Home","house",book.home) }
            ScrollView {
                VStack(alignment:.leading,spacing:12) {
                    HStack {
                        ForEach(Trail.Fighter.allCases,id:\.self) { hero in fighterCard(hero) }
                    }
                    HStack {
                        Image(uiImage:InkArt.ink(save.pending > 0 ? save.nextCache.lowercased()+"-cache" : "cache-open"))
                            .resizable().scaledToFit().frame(width:88,height:80).shadow(color:amber,radius:8)
                        VStack(alignment:.leading,spacing:4) {
                            caption("\(save.opened) / 15 looks")
                            if save.pending > 0 {
                                action("Open outfit chest","gift.fill") { withAnimation(gentle ? nil : .spring()) { book.openRelic() } }
                            } else if save.opened < 15 { Text("Finish a chapter for a random new look.").font(.subheadline) }
                        }
                        Spacer()
                        if !book.discovery.isEmpty, let last = save.collection.last {
                            Button { book.toggle(last) } label: {
                                VStack {
                                    Image(systemName:"sparkles").font(.title)
                                    Text(StorySave.name(last)).bold()
                                    Text(save.wear[last%5] == last ? "Equipped" : "Equip now").font(.caption)
                                }.foregroundColor(amber).shadow(color:amber,radius:9)
                            }.id(last).transition(.scale).accessibilityLabel("Equip reward")
                        }
                    }
                    if save.opened > 0 {
                        LazyVGrid(columns:[GridItem(.adaptive(minimum:124))]) {
                            ForEach(save.collection,id:\.self) { i in
                                Button { book.toggle(i) } label: {
                                    Label((i >= 10 ? "★ " : "")+StorySave.name(i),systemImage:save.wear[i%5] == i ? "checkmark.circle.fill" : ["tshirt.fill","theatermasks.fill","bolt.fill","star.fill","wind"][i%5])
                                        .font(.footnote.bold()).foregroundColor(Color(uiColor:[UIColor.systemRed,.systemPurple,.white][i/5]))
                                        .frame(maxWidth:.infinity,minHeight:44).background(pine,in:Capsule())
                                }
                            }
                        }
                    }
                    DisclosureGroup("More ways to earn outfits") {
                        Text("Match chests can add a rare Frost look. Wins have a 12% chance and losses 3% until all five are yours. Clear a boss level without taking damage for an extra chest. Finish three expeditions for another. No duplicates.").font(.subheadline)
                    }
                    if book.lit >= 3 {
                        action(save.route.isEmpty ? "Start expedition" : "Resume · \(save.leg+1) of 3","map",book.embark)
                        Text("3 completed levels · Borrow a power-up at each stop · \(save.voyages%3) / 3 expeditions").font(.subheadline)
                        if !save.route.isEmpty { Text(save.route.map { book.maps[$0].name }.joined(separator:"  →  ")).foregroundColor(amber) }
                    }
                    DisclosureGroup("Perfect wins · \(save.flawless.count) / 18") {
                        ForEach(0..<6,id:\.self) { i in
                            HStack {
                                Label(book.chapters[i],systemImage:i < save.chapters ? "medal.fill" : "lock")
                                Spacer()
                                ForEach(0..<3,id:\.self) { j in
                                    let n = i*3+j
                                    Button { book.start(n) } label: {
                                        Label("\(n+1)",systemImage:save.flawless.contains(n) ? "star.fill" : "star").frame(width:64,height:44)
                                    }.disabled(n >= book.lit).opacity(n < book.lit ? 1 : 0.45)
                                }
                            }
                        }
                    }
                }
            }
        }.frame(maxWidth:670).padding()
    }
    private var tactics: some View {
        let style = book.style
        return VStack(alignment:.leading,spacing:7) {
            if let value = style.percent {
                HStack {
                    Text("Safe  \(100-value)%")
                    Spacer()
                    Text("Aggressive  \(value)%").foregroundColor(amber)
                }.bold()
                GeometryReader { geo in
                    Capsule().fill(Color.mint).overlay(alignment:.trailing) {
                        Capsule().fill(amber).frame(width:geo.size.width*CGFloat(value)/100)
                    }
                }.frame(height:6)
                Text("\(style.aggressive) aggressive choices out of \(style.total)  ·  "+(style.total < 4 ? "Early snapshot · try more routes" : "Play style, separate from skill")).font(.footnote)
                DisclosureGroup("Routes and chest choices") {
                    Text("Each map counts its latest manual route with enemies left. Guide routes are excluded. Each claimed boost counts once for the level it helps.").font(.footnote)
                    ForEach(book.maps.indices,id:\.self) { index in
                        if style.routes[index] != nil || style.picks[index] != nil {
                            let route = style.routes[index].map { $0 ? "Alert" : "Quiet" } ?? "—"
                            let item = book.save.ledger.chests[index]?.title ?? style.picks[index].map { $0 ? "Attack (legacy)" : "Safety (legacy)" } ?? "—"
                            Text("\(index+1)  ·  \(book.maps[index].name)   /   \(route)   /   \(item)").font(.subheadline)
                        }
                    }
                }
            } else {
                Text("Pick a chest boost or take a fork without Guide to start your play style score.").font(.subheadline)
            }
        }
    }
    @ViewBuilder private func observations(_ difficulty: Int, version: Int) -> some View {
        let rows = book.journal.filter { ($0.rules ?? 1) == version && $0.pace == difficulty && $0.assisted == assistedRuns }
        if !rows.isEmpty {
            let wins = rows.filter(\.won).count
            let name = ["Gentle","Balanced","Demanding"][difficulty]
            caption("\(name)  ·  Cleared \(wins) of \(rows.count)")
            if version >= 3 {
                let returns = rows.reduce(0){$0+($1.deflections ?? 0)}
                let snaps = rows.reduce(0){$0+($1.snaps ?? 0)}
                Text("Deflected  \(returns)   ·   Throws with aim lock  \(snaps)")
                if version >= 4 { Text("Slow aim used in \(rows.filter{$0.focused == true}.count) of \(rows.count) runs").font(.footnote) }
                if let role = rows.last?.endedBy, Trail.losses(to:role,in:rows) >= 2 {
                    Text(role.title+" keeps stopping you. "+role.advice).foregroundColor(amber)
                }
            }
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
                    Toggle("Turn off slow aim",isOn:$noFocus)
                    Toggle("Exact throws · disable aim assist",isOn:$precise)
                    Toggle("Move with right hand",isOn:$left)
                    Toggle("Reduce motion",isOn:$calm)
                    Toggle("Mute sound",isOn:$mute)
                    HStack {
                        Text("Music").frame(width:70,alignment:.leading)
                        Slider(value:$music).accessibilityLabel("Music volume")
                    }
                    HStack {
                        Text("Effects").frame(width:70,alignment:.leading)
                        Slider(value:$effects).accessibilityLabel("Effects volume")
                        link("Test sound","speaker.wave.2") {
                            book.preview.effectsLevel = Float(effects)
                            book.preview.preview()
                        }.disabled(mute)
                    }
                    Toggle("Disable vibration",isOn:$noBuzz)
                    #if DEBUG || STORY_TIMING
                    Toggle("Show FPS and frames over 25 ms",isOn:$meter)
                    #endif
                    if book.scene == nil {
                        HStack(spacing:24) {
                            Link("Privacy policy",destination:URL(string:"https://github.com/OrbitBoom/Shroud/blob/main/docs/PRIVACY.md")!)
                            Link("Support",destination:URL(string:"https://github.com/OrbitBoom/Shroud/blob/main/docs/SUPPORT.md")!)
                        }.frame(minHeight:44)
                        DisclosureGroup("Privacy and play data") {
                            VStack(alignment:.leading,spacing:8) {
                                Text("Story stores progress, settings and optional play style records on this device. New players start with local play style on. In Profile you can switch it off or erase the records. Progress and rewards stay.")
                                Text("Story has no advertising or automatic uploads. Invited adults can choose to send a play report for playtesting and future gameplay model training. You can inspect it before sharing. Your chosen app and recipient then control copies. Contact the organizer with your report ID to withdraw.")
                                Text("Classic saves its own progress on this device.")
                            }.padding(.vertical,6).font(.footnote)
                        }
                        link("Classic game and original saves","books.vertical",book.classic)
                        Text("Story saves each level on this device. Classic has separate profiles and rewards. Reopen the app to return to Story.").font(.footnote)
                    }
                }.padding(.vertical,6)
            }
        }.frame(maxWidth:580).padding()
    }
    private static let topics = ["Controls","Enemies","Journey","Weather","Rewards","Profile"]
    private static let lessonsByTopic: [[(String,String,String)]] = [
        [("move.3d","Move & guide","Drag the pad. Guide walks to your next target. Move to take over."),
         ("scope","Aim","Tap Throw for auto-aim or hold to slow time. Release on the mint ring. Drag back to cancel."),
         ("bolt.fill","Slash & sprint","Tap for a cut. Hold and drag to sprint, then release through enemies for 1 damage each."),
         ("forward.fill","Dash & echo","Aim Dash at a gold landing spot. Attack within three seconds to make your shadow copy you."),
         ("shield.fill","Parry","Slash when a star turns gold to send it back.")],
        [("runner-idle","Runner","Throws while retreating. Dodge across its path and close the gap."),
         ("mirror-idle","Mirror guard","Reflects throws. Strike up close or throw when OPEN appears."),
         ("sword-idle","Swordsman","Step outside the warning, then counter."),
         ("ranged-idle","Archer","Move across its line or return a star with Slash."),
         ("heavy-idle","Heavy","Dash clear of the slam. Strike while it recovers."),
         ("guardian-idle","Bosses","Every third stop has a boss. Check its power and counter before you fight.")],
        [("map.fill","Map","You are white. Red marks guards, mint marks a Runner, purple marks a boss. Reach gold after clearing the guard count."),
         ("arrow.triangle.branch","Choose a path","Quiet slows guards. Alert shortens their recovery. Red gates open as guards fall."),
         ("flame.fill","Refuges","Visit a blue lantern for a checkpoint. Replay from the start for a perfect win."),
         ("moon.stars.fill","Nightfall","After level 18, travel back through each stage and clear every guard."),
         ("signpost.right.fill","Expedition","Pick a power and clear three stops on a separate route.")],
        [("wind","Crosswinds","Frequent throws bring wind. Aim against the moving gusts."),
         ("snowflake","Snow","Dodging can bring snow. Leave room to slide."),
         ("water.waves","Marsh","Quiet routes can bring fog. Sprint through the mud and watch for nearby guards."),
         ("leaf.fill","Bamboo","Cut reeds to open paths and interrupt nearby guards."),
         ("moon.fill","Temple","Your echo lasts longer and hits harder.")],
        [("gift.fill","Match chest","Win for a coin. Three losses also earn a coin. Each chest can reveal a rare cosmetic."),
         ("sparkles","Power-ups","Pick a power after a new clear. Tap a timed power once per attempt. Passive powers work automatically."),
         ("arrow.up.circle.fill","Upgrades","Spend coins on health, speed or damage. Both fighters share upgrades."),
         ("ronin-east-idle","Ronin","Beat the level 9 boss. Equip Ronin in Customize for a faster, longer silk lash.")],
        [("person.crop.circle","New profile","Open Profile → Switch player → New profile for a fresh journey."),
         ("chart.bar.fill","Play style","Profile shows your patterns. Turn recording off or erase saved readings there."),
         ("tshirt.fill","Customize","Tap your fighter at Home. Equip an outfit, scarf, attack color, star or trail."),
         ("slider.horizontal.3","Settings","Adjust pace, aim help, auto-slash, handedness, motion, sound and vibration.")]]
    private var help: some View {
        VStack(alignment:.leading,spacing:10) {
            HStack {
                heading("How to play")
                Spacer()
                if book.scene == nil { link("Training dojo","figure.run") { book.start(0,practice:true) } }
                link("Back","chevron.left",book.back)
            }
            ScrollView(.horizontal,showsIndicators:false) {
                HStack {
                    ForEach(Self.topics.indices,id:\.self) { i in
                        Button { topic = i } label: {
                            Text(Self.topics[i]).font(.subheadline.bold()).padding(.horizontal,14).frame(height:44)
                                .foregroundColor(i == topic ? pine : .white).background(i == topic ? amber : pine,in:Capsule())
                        }
                    }
                }
            }.fixedSize(horizontal:false,vertical:true)
            ScrollView {
                #if targetEnvironment(macCatalyst)
                Text("WASD · Move    Shift · Sprint    J · Slash    K · Throw    Space · Dash    L · Power    M · Map    P · Pause").font(.caption.bold())
                #endif
                LazyVGrid(columns:[GridItem(.adaptive(minimum:270))],spacing:8) {
                    ForEach(Self.lessonsByTopic[topic],id:\.1) { icon,title,detail in
                        HStack {
                            if icon.hasSuffix("-idle") {
                                Image(uiImage:InkArt.frames(icon).first ?? UIImage()).resizable().scaledToFit()
                                    .frame(width:64,height:64).background(amber.opacity(0.62),in:Circle())
                            } else {
                                Image(systemName:icon).font(.title2).frame(width:46).foregroundColor(amber)
                            }
                            VStack(alignment:.leading,spacing:4) {
                                Text(title).bold().foregroundColor(amber)
                                Text(detail).font(.subheadline).fixedSize(horizontal:false,vertical:true)
                            }
                        }.padding(10).frame(maxWidth:.infinity,minHeight:100,alignment:.leading)
                            .background(pine.opacity(0.94),in:RoundedRectangle(cornerRadius:12))
                    }
                }
            }.id(topic)
        }.frame(maxWidth:820).padding()
    }

    private var hint: String {
        if let step = book.lesson {
            #if targetEnvironment(macCatalyst)
            return ["Move toward the dummy with WASD","Press J to slash","Press K to throw at the far dummy","Press Space to dash","Press K to copy the throw","Press J to return an incoming star","Press L to try Gale Step","Press M to open your map","Move to the gold lantern or tap Guide","Dojo complete"][step]
            #else
            return Trail.lessons[step]
            #endif
        }
        if activePad == .dash { return "Aim the gold marker  ·  Release to dash" }
        if activePad == .star { return "Mint ring locks on  ·  Release to throw" }
        if book.scene?.room.sprinting == true { return "Sprint dash · Release through enemies for 1 damage" }
        if charged { return "Aim and hold to sprint · Release to dash" }
        if book.remaining == 0 { return "Reach the gold square  ·  Lantern open" }
        if !book.boss.isEmpty { return "\(book.boss)  ·  \(book.percent)%" }
        if book.stage == 0 && !book.night {
            if book.remaining == 3 { return "Drag to move closer, then tap Slash" }
            return book.remaining == 2 ? "Drag Throw to aim  ·  Release to fire" : "One left  ·  Dash out of danger"
        }
        return "\(book.maps[book.stage].name)  ·  \(book.remaining) left"
    }
    private func clearBlade() {
        bladeTask?.cancel()
        bladeTask = nil
        bladeStart = nil
        charged = false
        if let room = book.scene?.room, room.swordHeld {
            room.clearAim()
        }
    }
    private var bladePad: some View {
        VStack(spacing:2) {
            Image(uiImage:Self.controlsArt["slash"] ?? UIImage()).resizable().frame(width:28,height:28)
            Text(charged ? "Dash" : book.scene?.room.fighter == .ronin ? "Lash" : "Slash").font(.caption.bold())
        }.frame(width:76,height:76)
            .background(charged ? Color.orange.opacity(0.9) : pine.opacity(0.88),in:Circle())
            .overlay(Circle().stroke(amber,lineWidth:charged ? 4 : 2))
            .shadow(color:charged || book.lesson == 1 || book.lesson == 3 || book.lesson == 5 ? amber : .clear,radius:9)
            .contentShape(Circle())
            .gesture(DragGesture(minimumDistance:0).onChanged { value in
                guard book.page == .play, let scene = book.scene else { return }
                let room = scene.room
                guard room.held == nil || room.swordHeld else { return }
                if bladeStart == nil {
                    bladeStart = value.time
                    room.held = .slash
                    bladeTask = Task { @MainActor in
                        try? await Task.sleep(nanoseconds:380_000_000)
                        guard !Task.isCancelled, room.swordHeld, room.dashWait <= 0, book.page == .play else { return }
                        charged = true
                        room.charged = true
                        if scene.buzz { UIImpactFeedbackGenerator(style:.light).impactOccurred() }
                    }
                }
                let v = Point(x:value.translation.width,y:value.translation.height)
                room.aiming = v.length >= 10 ? v.unit : nil
            }.onEnded { value in
                defer { clearBlade() }
                guard let start = bladeStart, book.page == .play, let room = book.scene?.room else { return }
                let v = Point(x:value.translation.width,y:value.translation.height)
                if charged || (value.time.timeIntervalSince(start) >= 0.38 && room.dashWait <= 0) {
                    room.act(.dash,aim:v.length >= 10 ? v.unit : room.facing)
                } else {
                    room.act(.slash,aim:v.length >= 10 ? v.unit : nil)
                }
            })
            .accessibilityElement(children:.ignore).accessibilityLabel(book.scene?.room.fighter == .ronin ? "Lash" : "Slash").accessibilityAddTraits(.isButton)
            .accessibilityAction { book.scene?.room.act(.slash) }
            .onDisappear { clearBlade() }
    }
    private func releasePad(_ move: Trail.Move) {
        guard activePad == move else { return }
        if book.scene?.room.held == move { book.scene?.room.clearAim() }
        activePad = nil
        dragged = false
    }
    private func aimPad(_ move: Trail.Move) -> some View {
        let dash = move == .dash
        let title = dash ? "Dash" : "Throw"
        let active = activePad == move
        return VStack(spacing:1) {
            Image(uiImage:Self.controlsArt[dash ? "dash" : "throw"] ?? UIImage()).resizable().frame(width:28,height:28)
            Text(title).font(.caption.bold())
        }.frame(width:68,height:68)
            .background(pine.opacity(0.87),in:Circle())
            .overlay(Circle().stroke(active ? (dash ? amber : Color.mint) : .white.opacity(0.62),lineWidth:active ? 3 : 2))
            .shadow(color:!dash && (book.lesson == 2 || book.lesson == 4) ? amber : .clear,radius:9)
            .contentShape(Circle())
            .gesture(DragGesture(minimumDistance:0).onChanged { value in
                guard book.page == .play, let room = book.scene?.room,
                      room.held == nil || room.held == move else { return }
                activePad = move
                room.held = move
                let v = Point(x:value.translation.width,y:value.translation.height)
                if v.length >= 10 { dragged = true }
                room.cancelAim = dragged && v.length < 10
                room.aiming = v.length >= 10 ? v.unit : nil
            }.onEnded { value in
                defer { releasePad(move) }
                guard book.page == .play, let room = book.scene?.room, room.held == move else { return }
                let v = Point(x:value.translation.width,y:value.translation.height)
                if v.length >= 10 { room.act(move,aim:v.unit) }
                else if !dragged { room.act(move) }
            })
            .accessibilityElement(children:.ignore).accessibilityLabel(title).accessibilityAddTraits(.isButton)
            .accessibilityHint("Tap or drag to aim and release")
            .accessibilityAction { book.scene?.room.act(move) }
            .onDisappear { releasePad(move) }
    }
    private var pad: some View {
        Circle().fill(pine.opacity(0.5)).overlay(Circle().stroke(.white.opacity(0.65)))
            .overlay(Circle().fill(.white.opacity(0.82)).frame(width:36,height:36).offset(thumb))
            .frame(width:108,height:108).contentShape(Circle())
            .shadow(color:book.lesson == 0 ? amber : .clear,radius:9)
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
            }).accessibilityElement(children:.ignore).accessibilityIdentifier("Movement pad").accessibilityLabel("Movement pad").accessibilityHint("Use Guide for automatic movement")
    }
    private func lessonGuide(_ step: Int) -> some View {
        let symbols = ["move.3d","bolt.fill","star.fill","forward.fill","person.2.fill","shield.fill","sparkles","map.fill","flame.fill"]
        return HStack(spacing:10) {
            VStack(alignment:.leading,spacing:4) {
                HStack(spacing:6) {
                    Text(step == 9 ? "TRAINING COMPLETE" : "TRAINING DOJO   \(step+1) / 9")
                        .font(.caption.bold()).tracking(1).foregroundColor(amber)
                    ForEach(symbols.indices,id:\.self) { i in
                        Image(systemName:i < step ? "checkmark" : i == step ? symbols[i] : "diamond")
                            .font(.caption2.bold()).foregroundColor(i < step ? .mint : i == step ? amber : .white.opacity(0.52))
                    }
                }.accessibilityElement(children:.combine)
                Text(hint).font(.system(size:19,weight:.medium,design:.serif)).lineLimit(2).minimumScaleFactor(0.76)
            }.frame(maxWidth:.infinity,alignment:.leading)
            if step >= 5 || !book.firstPractice {
                link(step >= 5 ? "Finish" : "Skip practice","chevron.right",book.leavePractice)
            }
            Button(action:book.pause) {
                Image(systemName:"pause.fill").frame(width:44,height:44).background(.white.opacity(0.09),in:Circle())
            }.accessibilityLabel("Pause")
        }.padding(.horizontal,14).padding(.vertical,7)
            .background(pine.opacity(0.96),in:RoundedRectangle(cornerRadius:12))
            .overlay(RoundedRectangle(cornerRadius:12).stroke(amber.opacity(0.38)))
            .frame(maxWidth:610)
    }

    @ViewBuilder private func practiceAction(_ step: Int) -> some View {
        switch step {
        case 6: action("Gale Step","sparkles") { book.scene?.room.activate() }
        case 7: action("Map","map",book.showMap)
        case 8:
            action(book.following ? "Stop" : "Guide","location.fill") {
                book.following.toggle()
                book.scene?.room.following = book.following
            }
        case 9: action("Home","house",book.leavePractice)
        default: lessonDemo(step)
        }
    }

    private func lessonDemo(_ step: Int) -> some View {
        TimelineView(.periodic(from:.now,by:0.08)) { _ in
            let seconds = book.scene?.room.lessonSeconds ?? 0
            let phase = seconds.truncatingRemainder(dividingBy:2)/2
            let hold = step == 3
            let drag = step == 0 || step == 3
            let distance: CGFloat = drag ? 44 : 0
            let fraction = CGFloat(gentle ? 1.0 : min(1,phase*1.6))
            if seconds > 2.5 && step < 6 {
                HStack {
                    ZStack {
                        if drag { Image(systemName:"arrow.right").offset(x:20) }
                        Circle().trim(from:0,to:hold ? fraction : 1).stroke(amber,lineWidth:3).frame(width:32,height:32)
                        Image(systemName:"hand.tap.fill").offset(x:distance*fraction)
                            .scaleEffect(gentle || drag || fraction == 1 ? 1 : 0.8)
                    }.padding(.trailing,distance)
                    Text(["Move","Slash","Throw","Drag to sprint","Echo","Parry"][min(5,step)])
                        .font(.caption.bold())
                }.padding(8).background(pine.opacity(0.9),in:Capsule())
            }
        }.allowsHitTesting(false)
    }

    private func controls(_ size: CGSize) -> some View {
        VStack {
            if let step = book.lesson {
                lessonGuide(step)
            } else {
            HStack {
                Text("♥ \(book.life)").font(.headline).foregroundColor(amber).accessibilityLabel("\(book.life) health")
                Spacer()
                TimelineView(.periodic(from:.now,by:0.2)) { _ in
                    if let room = book.scene?.room, room.elapsed < 3.8 && room.plan != .standard && activePad == nil {
                        Text(room.plan.hint)
                    } else { Text(hint) }
                }.font(.subheadline.bold()).lineLimit(2).minimumScaleFactor(0.72)
                    .accessibilityAddTraits(.updatesFrequently)
                Spacer()
                Button(action:book.pause) {
                    Image(systemName:"pause.fill").frame(width:48,height:44).contentShape(Rectangle())
                }.accessibilityLabel("Pause")
            }.padding(.leading,16).background(pine.opacity(0.87),in:Capsule())
            #if targetEnvironment(macCatalyst)
            Text("WASD  Move     Shift  Sprint     J  Slash     K  Throw     Space  Dash     L  Power     M  Map     P  Pause")
                .font(.caption.bold()).padding(5).background(pine.opacity(0.85),in:Capsule())
            #endif
            if let room = book.scene?.room {
                HStack(alignment:.top) {
                    Button(action:book.showMap) {
                        TimelineView(.periodic(from:.now,by:0.08)) { tick in
                            radar(room,expanded:false).id(tick.date).frame(width:142,height:88).transaction { $0.animation = nil }
                        }
                    }.accessibilityLabel("Map")
                    Spacer()
                    TimelineView(.periodic(from:.now,by:0.16)) { _ in
                        HStack(spacing:6) {
                            Text(room.cueUntil > room.elapsed ? room.cueText : room.weather)
                                .font(.caption.bold()).padding(6).background(pine.opacity(0.84),in:Capsule())
                            if let burst = room.burst, room.reading.burstUsed != true || room.duration > 0 {
                                Button { room.activate() } label: {
                                    Label(room.duration > 0 ? "\(Int(ceil(room.duration)))s" : burst.title,systemImage:"sparkles")
                                        .font(.subheadline.bold()).padding(.horizontal,12).frame(minHeight:44)
                                        .foregroundColor(pine).background(amber,in:Capsule())
                                }.disabled(room.reading.burstUsed == true)
                            }
                        }
                    }
                }.frame(height:0,alignment:.top)
            }
            }
            #if DEBUG || STORY_TIMING
            if meter { Text("\(book.fps) FPS  ·  \(book.slow) late").monospacedDigit().padding(5).background(pine,in:Capsule()) }
            #endif
            Spacer()
            HStack(alignment:.bottom) {
                if !left { pad }
                else { attacks }
                Spacer()
                if let step = book.lesson {
                    practiceAction(step).frame(minHeight:54)
                } else {
                Button {
                    book.following.toggle()
                    book.scene?.room.following = book.following
                } label: {
                    Label(book.following ? "Stop" : "Guide",systemImage:"location.fill").font(.subheadline.bold())
                        .padding(.horizontal,14).frame(minHeight:44).background(pine.opacity(0.87),in:Capsule())
                }
                }
                Spacer()
                if left { pad } else { attacks }
            }
        }.padding(.horizontal,12).padding(.vertical,6).onDisappear { thumb = .zero }
    }
    private var attacks: some View {
        HStack(alignment:.bottom,spacing:6) {
            aimPad(.dash).opacity(book.ready ? 1 : 0.45)
            VStack(spacing:6) {
                aimPad(.star)
                bladePad
            }
        }
    }
    private struct MatchChest: View {
        static let sequence = InkArt.frames("chest")
        @State private var frame = 0
        let prize: StorySave.MatchPrize
        let pieces: Int
        let bonusCoin: Bool
        let gentle: Bool
        @State private var revealed = false
        var body: some View {
            HStack(spacing:12) {
                Image(uiImage:Self.sequence.indices.contains(frame) ? Self.sequence[frame] : InkArt.ink("cache-open"))
                    .resizable().scaledToFit().frame(width:80,height:68)
                    .shadow(color:prize.rare == nil ? amber : .cyan,radius:9)
                if revealed {
                    VStack(alignment:.leading,spacing:2) {
                        Label(bonusCoin ? "+2 coins" : prize.coin ? "+1 coin" : "Coin pieces · \(pieces)/3",systemImage:"circle.circle.fill")
                            .font(.headline).foregroundColor(amber)
                        if let item = prize.rare {
                            Label("Rare · "+StorySave.name(item),systemImage:"star.fill").foregroundColor(.cyan)
                        }
                    }.transition(.opacity.combined(with:.scale))
                } else { Text("Match chest").bold() }
            }.frame(minHeight:58)
            .task {
                for (index,delay) in [125,75,75,85,85,90].enumerated() {
                    if !gentle { try? await Task.sleep(nanoseconds:UInt64(delay)*1_000_000) }
                    guard !Task.isCancelled else { return }
                    frame = index+1
                }
                withAnimation(gentle ? nil : .spring()) { revealed = true }
            }
        }
    }

    private var summary: some View {
        let paused = book.page == .paused, lost = book.page == .lost, end = book.stage == 17
        let voyage = book.expedition
        let title = paused ? "Take a breath" : lost ? "The flame is still yours" : voyage && book.save.route.isEmpty ? "Expedition complete" : end && !voyage ? "The bells ring at dawn" : "Level cleared"
        return VStack(spacing:5) {
            caption(book.lesson != nil ? "Training dojo" : (voyage ? "Expedition · " : "")+"Level \(book.stage+1+(book.night ? 18 : 0))  ·  "+book.maps[book.stage].name)
            heading(title)
            ScrollView {
                VStack(spacing:7) {
                    if !paused, let prize = book.matchPrize {
                        MatchChest(prize:prize,pieces:book.save.coinPieces ?? 0,
                                   bonusCoin:book.unlocked && book.save.pendingChest && book.lit%3 == 0,gentle:gentle)
                    }
                    if book.earned { Text(book.inks[book.chapter]+" trail unlocked and equipped").foregroundColor(amber) }
                    if !book.bonus.isEmpty { Text(book.bonus).foregroundColor(.mint) }
                    if paused && !book.night && book.stage%3 == 2 { Text("Trail challenge  ·  "+Trail.goals[book.chapter]).foregroundColor(amber) }
                    if let step = book.lesson {
                        Text(Trail.lessons[step]).font(.headline).foregroundColor(amber)
                        Button { book.setRecording(!book.recording) } label: {
                            Label(book.recording ? "Play style saved locally · Turn off" : "Enable local play style",systemImage:"chart.bar.fill")
                        }.frame(minHeight:44)
                    } else if paused || lost {
                        Text(lost ? (book.coaching.isEmpty ? "Try Auto-slash in Settings." : book.coaching) : "Finish the guard count and reach the lantern. Tap Slash near an incoming star to deflect.")
                        if let room = book.scene?.room {
                            if let item = Trail.Boost(rawValue:room.gift) { Text(item.title+"  ·  "+item.detail).foregroundColor(amber) }
                            Text(room.biome.tip)
                            if let cp = room.checkpoint { Text("Refuge · "+room.map.checkpoints[cp.index].name) }
                            Text(lost && !voyage && book.stage == book.lit ? book.save.plan.hint : room.plan.hint).foregroundColor(.mint)
                        }
                    } else {
                        travel
                        if voyage {
                            Text(book.save.route.isEmpty ? "Three stops complete. Your Story progress is safe." : "Next · "+book.maps[book.save.route[book.save.leg]].name+" · "+book.save.routePlan.hint)
                        } else if end {
                            Text(book.night ? "The last caravan is home. All 36 crossings are safe." : "Nightfall unlocked. Travel each road in reverse through new weather.")
                        } else if book.unlocked {
                            Text("Unlocked  ·  "+book.maps[book.next].name).bold()
                            Text(book.save.plan.hint).foregroundColor(.mint)
                        } else { Text("Replay complete") }
                    }
                    if book.unlocked {
                        if let weather = book.save.forecast, !book.save.storyComplete {
                            Label(weather.cause+" → "+weather.name,systemImage:weather.symbol).foregroundColor(.cyan)
                        }
                    }
                }.frame(maxWidth:.infinity)
            }
            HStack(spacing:18) {
                if paused && book.lesson != nil {
                    action("Resume","play.fill",book.resume)
                    if !book.firstPractice || (book.lesson ?? 0) >= 5 {
                        link("Leave practice","house",book.leavePractice)
                    } else {
                        link("Help","questionmark.circle") { book.inspect(.help) }
                        if book.profiles.count > 1 { link("Switch player","person.2.fill") { book.home(); book.page = .profiles } }
                    }
                } else {
                    if paused || lost {
                        action(paused ? "Resume" : "Try again","play.fill") {
                            if paused { book.resume() } else { book.start(book.stage,voyage:voyage,dusk:book.night) }
                        }
                        link("Help","questionmark.circle") { book.inspect(.help) }
                        link("Settings","slider.horizontal.3") { book.inspect(.settings) }
                    } else if voyage && !book.save.route.isEmpty { action("Next stop","map",book.embark) }
                    else if book.unlocked && book.second && !book.save.storyComplete {
                        action("Play Nightfall","moon.fill") { book.start(book.next,dusk:true) }
                    }
                    else if book.unlocked && !end { action(book.save.reveal == 2 ? "Pick power-up" : "Open chest","shippingbox.fill",book.openChest) }
                    else { action("Your path","map") { moonMap = book.second; book.showRoute() } }
                    if !paused {
                        if !lost { link("Upgrades","bolt.fill") { book.home(); book.page = .dojo } }
                        if !lost && (book.save.pending > 0 || voyage || book.matchPrize?.rare != nil) { link("Customize","tshirt.fill") { book.home(); book.discovery = ""; book.page = .relics } }
                    }
                    link("Home","house",book.home)
                }
            }.lineLimit(1).minimumScaleFactor(0.75).frame(maxWidth:.infinity)
        }.multilineTextAlignment(.center).padding(.horizontal,12).padding(.vertical,6)
    }
    private var travel: some View {
        let from = book.stage+(book.night ? 18 : 0), to = book.unlocked ? min(35,from+1) : from
        let progress = advanced || gentle
        return ZStack {
            Capsule().fill(.white.opacity(0.25)).frame(width:240,height:4)
            Capsule().fill(amber).frame(width:progress ? 240 : 1,height:4).frame(width:240,alignment:.leading)
            HStack {
                Text("✓ \(from+1)").bold()
                Spacer()
                Text(to == from ? "Cleared" : "Level \(to+1)").bold()
            }.frame(width:380)
            TimelineView(.animation(minimumInterval:1.0/12,paused:gentle)) { context in
                let frame = gentle ? 0 : Int(context.date.timeIntervalSinceReferenceDate*12)%6
                let ronin = book.scene.flatMap { $0.room.fighter == .ronin ? $0.roninFrame("east","run",frame) : nil }
                Image(uiImage:ronin ?? Self.runner[frame]).resizable().scaledToFit()
            }.frame(width:102,height:102)
                .shadow(color:amber,radius:6).offset(x:progress ? 112 : -112,y:-14)
        }.frame(height:66)
        .onAppear { withAnimation(gentle ? nil : .easeInOut(duration:0.86).delay(0.22)) { advanced = true } }
        .onDisappear { advanced = false }
    }
    private static let runner = (1...6).map { InkArt.image("characters/player/east/run/ninja_east_run_0\($0).png") }
    private static let treasure = InkArt.ink("cache-open")
    private func term(_ item: Trail.Boost) -> String {
        if item.burst { return "Tap in combat · 10 s" }
        if item.technique { return "Story · Rank \((book.save.ranks[item.rawValue] ?? 0)+1)" }
        return "Next level"
    }
    private var chest: some View {
        VStack(spacing:10) {
            HStack {
                Image(uiImage:book.save.reveal < 2 ? InkArt.ink("shrine-seal") : Self.treasure).resizable().scaledToFit().frame(width:70,height:60)
                VStack(alignment:.leading) {
                    caption("Level \(book.next+1)  ·  Choose one power-up")
                    heading(book.maps[book.next].name)
                }
                Spacer()
                link("Later","house",book.home)
            }
            if book.save.reveal < 2 {
                Button(action:book.crack) {
                    VStack(spacing:6) {
                        Image(uiImage:InkArt.ink(book.save.reveal == 0 ? "cache-closed" : "cache-breaking"))
                            .resizable().scaledToFit().frame(height:150).shadow(color:amber,radius:book.save.reveal == 0 ? 12 : 36).rotationEffect(.degrees(book.save.reveal == 1 && !gentle ? -9 : 0))
                        Text(book.save.reveal == 0 ? "Tap to open" : "Reveal power-ups").font(.headline).foregroundColor(pine)
                            .padding(.horizontal,24).frame(minHeight:44).background(amber,in:Capsule())
                    }
                }.id(book.save.reveal).accessibilityLabel(book.save.reveal == 0 ? "Tap to open" : "Reveal power-ups")
                    .transition(gentle ? .opacity : .scale.combined(with:.opacity))
            } else {
            HStack(spacing:16) {
                ForEach(Trail.Boost.pair(for:book.next),id:\.rawValue) { item in
                    let color: Color = item.aggressive ? amber : .mint
                    Button { book.claim(item) } label: {
                        VStack(spacing:5) {
                            emblem(item.icon,color)
                            Text(item.title).font(.title3.bold())
                            Text(item.detail).font(.subheadline).lineLimit(2).minimumScaleFactor(0.8)
                            Text(term(item)).font(.caption.bold()).foregroundColor(color)
                        }.frame(maxWidth:.infinity).padding(10)
                        .background(LinearGradient(colors:[color.opacity(0.23),pine],startPoint:.top,endPoint:.bottom),in:RoundedRectangle(cornerRadius:23))
                        .overlay(RoundedRectangle(cornerRadius:23).stroke(color,lineWidth:2))
                        .shadow(color:color.opacity(0.25),radius:8)
                    }.accessibilityLabel(item.title).accessibilityHint(item.detail+" · "+term(item))
                }
            }
            }
        }.frame(maxWidth:620).padding(8).animation(gentle ? nil : .spring(response:0.33,dampingFraction:0.73),value:book.save.reveal)
    }
}
