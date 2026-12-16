import SwiftUI
import SpriteKit

private let amber = Color(red:1,green:0.8,blue:0.47)
private let pine = Color(red:0.055,green:0.12,blue:0.11)

final class Story: ObservableObject {
    enum Page { case home, trail, map, chest, relics, dojo, journal, share, help, settings, play, paused, lost, won }
    let maps = (try? TrailMap.load(Bundle.main.bundleURL.appendingPathComponent("levels"))) ?? []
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
    var firstPractice: Bool { !defaults.bool(forKey:"story.intro") && lit == 0 }
    var night: Bool { scene?.room.dusk == true }
    var second: Bool { lit == 18 }
    func crack() {
        guard page == .chest, save.crack() else { return }
        save.write(defaults)
        if !defaults.bool(forKey:"trail1.mute") { preview.preview(save.reveal == 1 ? "break_seal" : "kindle") }
        if !defaults.bool(forKey:"trail1.noBuzz") { UIImpactFeedbackGenerator(style:save.reveal == 1 ? .light : .medium).impactOccurred() }
    }
    func train(_ skill: Trail.Skill) {
        guard page == .dojo, save.learn(skill) else { return }
        save.write(defaults)
        if !defaults.bool(forKey:"trail1.mute") { preview.preview("kindle") }
    }
    func choose(_ fighter: Trail.Fighter) {
        guard fighter == .ink || save.hasKite else { return }
        save.selectedFighter = fighter
        save.write(defaults)
    }
    @Published var discovery = ""
    @Published var bonus = ""
    var expedition: Bool { scene?.room.reading.expedition == true }
    func embark() {
        guard lit >= 3 else { return }
        save.beginRoute()
        save.write(defaults)
        start(save.route[save.leg],voyage:true)
    }
    func openRelic() {
        guard let item = save.open() else { return }
        discovery = StorySave.name(item)+" discovered"
        save.write(defaults)
        if !defaults.bool(forKey:"trail1.mute") {
            preview.effectsLevel = Float(defaults.object(forKey:"story.effects") as? Double ?? 0.8)
            preview.preview("break_seal")
        }
        if !defaults.bool(forKey:"trail1.noBuzz") { UIImpactFeedbackGenerator(style:.light).impactOccurred() }
    }
    func toggle(_ item: Int) {
        save.toggle(item)
        save.write(defaults)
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
        save.write(defaults,purge:true)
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
        save.write(defaults)
        stage = next
        showRoute()
    }
    private let defaults: UserDefaults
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
        if page == .home && lit == 0 && scene == nil && !defaults.bool(forKey:"story.intro") { start(0,practice:true) }
    }
    func leavePractice() {
        if firstPractice && (lesson ?? 0) < 5 { return }
        defaults.set(true,forKey:"story.intro")
        home()
    }
    func showRoute() {
        scene = nil
        selected = next
        page = .trail
    }
    func showMap() {
        pause()
        page = .map
    }
    @Published var earned = false
    let inks = ["Honey","Glacier","Jade","Ember","Iris","Dawn"]
    let colors: [UIColor] = [.systemYellow,.systemCyan,.systemMint,.systemOrange,.systemPurple,.white]
    func setRecording(_ value: Bool) {
        save.recording = value
        if !value { save.reason = "" }
        recent = value ? journal : []
        save.write(defaults)
    }
    func equip(_ index: Int) {
        save.ink = index
        save.wear[4] = nil
        save.write(defaults)
    }
    private func record(_ room: Trail) {
        let row = room.result
        earned = room.mastered && !seals.contains(room.stage/3)
        unlocked = row.won && row.expedition != true && (room.dusk ? stage == save.road : stage == lit)
        let credit = save.credits
        let flawless = save.flawless.contains(stage)
        save.record(row,mastered:room.mastered,session:sessionID)
        save.write(defaults)
        bonus = save.credits > credit ? "Cache earned · Open Relics" : !flawless && save.flawless.contains(stage) ? "Flawless mark earned" : ""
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
        #if targetEnvironment(simulator) || STORY_TIMING
        let args = ProcessInfo.processInfo.arguments
        if args.contains("-story-test"), let test = UserDefaults(suiteName:"io.orbitboom.story.tests") {
            if !args.contains("-resume-test") { test.removePersistentDomain(forName:"io.orbitboom.story.tests") }
            defaults = test
        } else { defaults = .standard }
        #else
        defaults = .standard
        #endif
        save = StorySave.load(defaults)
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
        let room = Trail(maps[index],stage:index,pace:pace,gift:item,plan:plan,
                         ranks:current ? save.ranks : [:],expedition:voyage,resume:current ? save.checkpoint : nil,dusk:dusk,
                         fighter:practice || benchmark ? .ink : save.fighter,
                         skills:current ? save.skills : [])
        if current {
            room.checkpointChanged = { [weak self] point in
                guard let self else { return }
                self.save.checkpoint = point
                self.save.write(self.defaults)
            }
        }
        bonus = ""
        if practice { room.beginLesson() }
        lesson = room.lesson
        var dyes = [Int:UIColor]()
        if room.fighter == .kite { dyes[0] = .systemIndigo; dyes[1] = .white }
        for (slot,item) in save.wear { dyes[slot] = [UIColor.systemRed,.systemPurple,.white][item/5] }
        let display = InkScene(room:room,dyes:dyes)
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
    @State private var showStyle = true
    @State private var adult = false
    @State private var consent = false
    @State private var dataURL: URL?
    @State private var shareError = false
    @State private var moonMap = false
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
                        case .trail: atlas
                        case .map: fullMap
                        case .chest: chest
                        case .journal: journal
                        case .relics: relics
                        case .dojo: dojo
                        case .share: sharing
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
        let done = book.save.storyComplete
        let progress = book.second ? book.save.road : book.lit
        let compact = size.height < 345
        return VStack(alignment:.leading,spacing:4) {
            HStack(spacing:18) {
                Text("SHROUD").font(.system(size:22,design:.serif)).tracking(5)
                Spacer()
                HStack(spacing:18) {
                    link(book.save.pending > 0 ? "Relics · \(book.save.pending)" : "Relics","sparkles") { book.discovery = ""; book.page = .relics }
                    link("How to play","questionmark.circle") { book.inspect(.help) }
                    link("Settings","slider.horizontal.3") { book.inspect(.settings) }
                }.padding(.horizontal,15).background(pine.opacity(0.68),in:Capsule())
            }
            Spacer(minLength:0)
            caption(done ? "36 crossings complete" : book.second ? "Nightfall · Return road" : "Chapter \(book.chapter+1) of 6   ·   \(book.chapters[book.chapter])")
            Text(done ? "The road home" : book.maps[book.stage].name)
                .font(.system(size:compact ? 32 : 42,weight:.medium,design:.serif)).minimumScaleFactor(0.75).lineLimit(1)
            Text(done ? "The bells are safe. Try an expedition or return for a flawless mark." : book.second ? "Retrace the road in changed weather. Clear the full patrol and carry the light home." : book.lines[book.stage])
                .font(compact ? .subheadline : .body).lineSpacing(2).frame(maxWidth:min(400,size.width*0.62),alignment:.leading)
                .fixedSize(horizontal:false,vertical:true).shadow(radius:3)
            Spacer(minLength:2)
            HStack(spacing:10) {
                ForEach(0..<3,id:\.self) { i in
                    let idx = 3*book.chapter+i
                    if i > 0 { Capsule().fill(idx <= progress ? amber : .white.opacity(0.4)).frame(width:22,height:2) }
                    Image(systemName:idx < progress ? "checkmark.circle.fill" : idx == progress ? "flame.fill" : "circle")
                        .foregroundColor(idx <= progress ? amber : .white.opacity(0.6)).accessibilityHidden(true)
                }
                Text(done ? "Journey complete" : "Level \(book.lit+book.save.road+1) of 36  ·  \(book.save.trainingPoints) embers").font(.subheadline.bold())
            }
            HStack(spacing:22) {
                action(done ? "Replay finale" : book.second ? "Play Nightfall" : book.stage == 0 ? "Start journey" : "Continue journey","play.fill") { book.start(book.stage,dusk:book.second) }
                link("Your path","map") { moonMap = book.second; book.showRoute() }
                link("Dojo","flame.fill") { book.page = .dojo }
                link("Profile","person.crop.circle.fill") { showStyle = true; book.page = .journal }
                Spacer()
                if !compact && size.width > 820 { link(["Gentle","Balanced","Demanding"][min(2,max(0,pace))],"gauge.medium") { book.inspect(.settings) } }
            }.padding(.top,compact ? 2 : 10)
        }.padding(.horizontal,24).padding(.vertical,compact ? 5 : 14)
    }
    private var atlasProgress: Int { moonMap ? book.save.road : book.lit }
    private var atlas: some View {
        let n = book.selected
        let chapter = n/3
        let terrain = Trail.Biome.allCases[(chapter+(moonMap ? 2 : 0))%6]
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
                Text("\(atlasProgress)/18 lit").font(.subheadline.bold())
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
                    if n == atlasProgress && n > 0 { Text(book.save.plan.hint).foregroundColor(.mint) }
                    if n == atlasProgress, let item = Trail.Boost(rawValue:book.gift) {
                        Text(item.title+" equipped  ·  "+item.detail).foregroundColor(amber)
                    } else if n > atlasProgress {
                        Text("Light \(book.maps[n-1].name) to open this level.")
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
                    action("Open chest","shippingbox.fill",book.openChest)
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
    private func routeNode(_ n: Int) -> some View {
        let active = n == book.selected, open = n <= atlasProgress
        let state = n < atlasProgress ? "Lit" : open ? "Next" : "Locked"
        return Button { book.selected = n } label: {
            VStack(spacing:3) {
                HStack(spacing:3) {
                    Image(systemName:n < atlasProgress ? "checkmark" : open ? "flame.fill" : "lock.fill").font(.caption)
                    Text("\(n+1+(moonMap ? 18 : 0))").font(.headline)
                }.frame(width:52,height:52).foregroundColor(active ? pine : open ? amber : .white)
                    .background(active ? amber : pine,in:Circle())
                    .overlay(Circle().stroke(open ? amber : .white.opacity(0.6),lineWidth:2))
                    .shadow(color:active ? amber.opacity(0.8) : .clear,radius:10)
                Text(book.maps[n].name).font(.caption.bold()).lineLimit(1).minimumScaleFactor(0.62)
                    .padding(.horizontal,6).padding(.vertical,4).background(pine.opacity(0.9),in:Capsule())
            }.frame(maxWidth:148)
        }.accessibilityLabel("Level \(n+1+(moonMap ? 18 : 0)), \(book.maps[n].name), \(state)")
    }
    private func radar(_ room: Trail, expanded: Bool) -> some View {
        let floors = book.maps[room.stage].floors
        let width = CGFloat(floors.map{$0.x+$0.w}.max() ?? 1)+1
        let height = CGFloat(floors.map{$0.y+$0.h}.max() ?? 1)+1
        return Canvas { ctx, size in
            let scale = min(size.width/width,size.height/height)
            ctx.translateBy(x:(size.width-width*scale)/2,y:(size.height-height*scale)/2)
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
                        let name = (room.branch == i ? "✓ " : "")+(i == fork.exposed_branch ? "Alert" : "Quiet")
                        ctx.draw(Text(name).font(.caption2.bold()).foregroundColor(color),at:CGPoint(x:center.x*scale,y:r[1]*scale-7))
                    }
                }
            }
            for gate in room.closed {
                let box = CGRect(x:gate.x*scale,y:gate.y*scale,width:max(2,gate.w*scale),height:max(2,gate.h*scale))
                ctx.fill(Path(box),with:.color(.red))
            }
            for site in room.map.checkpoints where !room.dusk { mark(site.point,expanded ? 5 : 2,.cyan,true) }
            for stem in room.bamboo { mark(stem,expanded ? 2 : 1,.green,true) }
            for g in room.guards where g.hp > 0 && room.visible(g) {
                if g.kind.boss { mark(g.at,expanded ? 7 : 3.6,.purple,true) }
                else { mark(g.at,expanded ? 4.5 : 2.6,.init(red:1,green:0.45,blue:0.38)) }
            }
            mark(room.shrine,expanded ? 6 : 3,amber,true)
            mark(room.hero,expanded ? 7 : 4,pine)
            mark(room.hero,expanded ? 5 : 3,.white)
            let tip = room.hero*scale + room.facing*(expanded ? 13 : 7)
            var pointer = Path()
            pointer.move(to:CGPoint(x:room.hero.x*scale,y:room.hero.y*scale))
            pointer.addLine(to:CGPoint(x:tip.x,y:tip.y))
            ctx.stroke(pointer,with:.color(.white),lineWidth:2)
        }.padding(4).background(pine.opacity(0.85),in:RoundedRectangle(cornerRadius:12))
    }
    private var fullMap: some View {
        VStack {
            HStack {
                heading(book.maps[book.stage].name)
                Spacer()
                link("Resume","play.fill",book.resume)
            }
            if let room = book.scene?.room { radar(room,expanded:true) }
            if let room = book.scene?.room {
                Text("\(room.remaining) left  ·  White · you   Coral · guards   Purple · boss   Green · bamboo   Gold · shrine").font(.footnote.bold())
                if !room.dusk && !room.map.checkpoints.isEmpty { Text("Red gates open as guards fall. Visit a blue refuge for a Story checkpoint.").font(.caption) }
                Text(room.alert.map { $0 ? "Alert route · shorter enemy rests" : "Quiet route · longer enemy rests" } ?? "Choose a lane. Alert patrols recover faster. Quiet patrols recover slower.").font(.footnote).foregroundColor(amber)
            }
        }.padding().frame(maxWidth:640)
    }
    private var journal: some View {
        VStack {
            HStack { heading("My profile"); Spacer(); link("Home","house",book.home) }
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
                        Text("\(book.lit+book.save.road) / 36 levels   ·   \(book.seals.count) / 6 seals").bold()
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
                        Text(book.recording ? "Private to this phone · Last 60 runs and 60 changes. Map scores stay until erased." : "Enable to keep the reasons and scores here. The next patrol can still respond to your last level.").font(.footnote)
                        traitCards
                        if book.journal.contains(where:{ $0.rules == 6 }) {
                            link("Review and share play data","square.and.arrow.up") { book.page = .share }
                        }
                        if !book.journal.isEmpty || !book.picks.isEmpty || !book.save.ledger.history.isEmpty {
                            tactics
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
                    VStack(alignment:.leading,spacing:5) {
                        Text(trait.rawValue).font(.subheadline.bold())
                        Text(marks.isEmpty ? "—" : "\(score) / 100").font(.title3.monospacedDigit()).foregroundColor(amber)
                        ProgressView(value:Double(score),total:100).opacity(marks.isEmpty ? 0.25 : 1)
                        Text(marks.isEmpty ? "Unobserved" : "\(marks.count) \(marks.count == 1 ? "level" : "levels") · +\(plus)  −\(minus)").font(.caption)
                        if !marks.isEmpty {
                            Text(marks.count < 3 ? "Early reading" : plus > 0 && minus > 0 ? "Mixed evidence" : "Consistent so far").font(.caption).foregroundColor(.mint)
                        }
                    }.padding(10).frame(maxWidth:.infinity,alignment:.leading)
                        .background(pine.opacity(0.88),in:RoundedRectangle(cornerRadius:16))
                }
            }
            if !book.save.reason.isEmpty { Text("Patrol choice · "+book.save.reason+" "+book.save.plan.hint).font(.footnote).foregroundColor(.mint) }
            if let change = ledger.history.last {
                caption("Latest · Level \(change.level+1) · "+change.title)
                breakdown(change)
                if ledger.history.count > 1 {
                    DisclosureGroup("Earlier levels and chests") {
                        ForEach(ledger.history.indices.dropLast().reversed(),id:\.self) { i in
                            let event = ledger.history[i]
                            DisclosureGroup("Level \(event.level+1) · "+event.title) { breakdown(event) }.padding(.vertical,6)
                        }
                    }
                }
            }
            DisclosureGroup("What changes a trait?") {
                VStack(alignment:.leading,spacing:8) {
                    ForEach(Trail.Trait.allCases,id:\.self) { trait in Text(trait.rawValue+" · "+trait.meaning) }
                    Text("Scores start at 50. A deliberate response counts once per reason. Each map has at most three votes of weight per trait. Training in health or damage also counts toward risk. A replay replaces only traits it shows. A chest counts once for its destination. The first six votes move a score gradually.")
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
    private var dojo: some View {
        let save = book.save
        return VStack {
            HStack {
                heading("Dojo")
                Spacer()
                Label("\(save.trainingPoints) embers",systemImage:"flame.fill").foregroundColor(amber)
                link("Home","house",book.home)
            }
            ScrollView {
                VStack(alignment:.leading,spacing:12) {
                    HStack {
                        ForEach(Trail.Fighter.allCases,id:\.self) { hero in
                            let open = hero == .ink || save.hasKite
                            Button { book.choose(hero) } label: {
                                VStack(alignment:.leading,spacing:5) {
                                    Label(hero.rawValue,systemImage:!open ? "lock.fill" : save.fighter == hero ? "checkmark.circle.fill" : "circle")
                                        .font(.headline).foregroundColor(save.fighter == hero ? amber : .white)
                                    Text(open ? hero.detail : "Joins in one of the first three chests").font(.subheadline)
                                }.frame(maxWidth:.infinity,alignment:.leading).padding(12).background(pine,in:RoundedRectangle(cornerRadius:15))
                            }.disabled(!open).accessibilityLabel(hero.rawValue).accessibilityHint(hero.detail)
                        }
                    }
                    Text("Earn an ember for every new crossing and a bonus from each third chest. Both heroes share training on the current Story level. Replays and expeditions use base skills.").font(.subheadline)
                    ForEach(Trail.Skill.allCases,id:\.self) { skill in
                        let rank = save.rank(skill)
                        let cost = save.cost(skill)
                        HStack {
                            VStack(alignment:.leading,spacing:3) {
                                Text(skill.rawValue+" · \(rank) / 2").font(.headline)
                                Text(skill.benefit+" per rank").font(.subheadline)
                            }
                            Spacer()
                            if rank == 2 { Label("Mastered",systemImage:"checkmark.seal.fill").foregroundColor(.mint) }
                            else {
                                Button { purchase = skill } label: {
                                    Label("Learn · \(cost)",systemImage:"flame.fill").bold().padding(.horizontal,18)
                                        .frame(minHeight:44).background(amber,in:Capsule()).foregroundColor(pine)
                                }.accessibilityLabel("Learn · \(cost)").accessibilityHint(skill.rawValue).disabled(save.trainingPoints < cost).opacity(save.trainingPoints < cost ? 0.55 : 1)
                            }
                        }.padding(12).background(pine.opacity(0.85),in:RoundedRectangle(cornerRadius:15))
                    }
                    link("Wardrobe and expeditions","sparkles") { book.discovery = ""; book.page = .relics }
                }
            }
        }.frame(maxWidth:640).padding()
            .confirmationDialog("Learn "+(purchase?.rawValue ?? "")+"?",isPresented:Binding(get:{ purchase != nil },set:{ if !$0 { purchase = nil } }),titleVisibility:.visible) {
                if let item = purchase {
                    Button("Spend \(save.cost(item)) embers") { book.train(item); purchase = nil }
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
    private var relics: some View {
        let save = book.save
        return VStack {
            HStack { heading("Relics"); Spacer(); link("Home","house",book.home) }
            ScrollView {
                VStack(alignment:.leading,spacing:14) {
                    HStack {
                        Image(uiImage:InkArt.ink(save.pending > 0 ? save.nextCache.lowercased()+"-cache" : "cache-open"))
                            .resizable().scaledToFit().frame(width:92,height:84)
                        VStack(alignment:.leading,spacing:5) {
                            caption("\(save.opened) / 15 looks · \(save.flawless.count) / 18 flawless")
                            if save.pending > 0 {
                                action("Open "+save.nextCache+" cache","sparkles",book.openRelic)
                            } else if save.opened < 15 {
                                Text("Next · "+StorySave.name(save.opened)).font(.headline)
                            }
                            if !book.discovery.isEmpty { Text(book.discovery).foregroundColor(amber) }
                        }
                    }
                    Text("Earn a cache for each chapter, each first flawless guardian level and every three expeditions. All 15 looks are unique. Tap a dye to wear it or remove it.").font(.subheadline)
                    if save.opened > 0 {
                        LazyVGrid(columns:[GridItem(.adaptive(minimum:125))]) {
                            ForEach(0..<save.opened,id:\.self) { i in
                                Button { book.toggle(i) } label: {
                                    Label(StorySave.name(i),systemImage:save.wear[i%5] == i ? "checkmark.circle.fill" : "circle")
                                        .font(.subheadline.bold()).foregroundColor(Color(uiColor:[UIColor.systemRed,.systemPurple,.white][i/5]))
                                        .frame(maxWidth:.infinity,minHeight:44).background(pine,in:Capsule())
                                }
                            }
                        }
                    }
                    Divider()
                    caption("Expedition \(save.voyages+1) · \(save.voyages%3) / 3 toward a Spirit cache")
                    if book.lit >= 3 {
                        Text("Three lit maps, a new patrol and a borrowed burst each stop. Your Story chest stays safe.").font(.subheadline)
                        if !save.route.isEmpty {
                            Text(save.route.map { book.maps[$0].name }.joined(separator:"  →  ")).foregroundColor(amber)
                        }
                        Text(save.routePlan.hint+" · "+save.routeGift.title)
                        action(save.route.isEmpty ? "Start expedition" : "Resume · \(save.leg+1) of 3","map",book.embark)
                    } else { Text("Light three shrines to unlock three-stop expeditions.") }
                    Divider()
                    caption("Chapter medals · \(save.chapters) / 6")
                    ForEach(0..<6,id:\.self) { i in
                        HStack {
                            Label(book.chapters[i],systemImage:i < save.chapters ? "medal.fill" : "lock")
                            Spacer()
                            ForEach(0..<3,id:\.self) { j in
                                let n = 3*i+j
                                Button { book.start(n) } label: {
                                    Label("\(n+1)",systemImage:save.flawless.contains(n) ? "star.fill" : "star").frame(width:64,height:44)
                                }.disabled(n >= book.lit).opacity(n < book.lit ? 1 : 0.45)
                            }
                        }
                    }
                    Text("Tap a lit level to try for a star. Reach the lantern without taking damage. Guardian seals have separate goals in Profile.").font(.footnote)
                    caption("Journey techniques")
                    ForEach(Trail.Boost.allCases.filter(\.technique),id:\.rawValue) { item in
                        Text(item.title+" · Rank \(save.ranks[item.rawValue] ?? 0) · "+item.detail).font(.subheadline)
                    }
                }
            }
        }.frame(maxWidth:620).padding()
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
                    Toggle("Show FPS and frames over 25 ms",isOn:$meter)
                    if book.scene == nil {
                        DisclosureGroup("Privacy and play data") {
                            VStack(alignment:.leading,spacing:8) {
                                Text("Story stores progress, settings and optional play style records on this device. New players start with local play style on. In Profile you can switch it off or erase the records. Progress and rewards stay.")
                                Text("Story has no advertising or automatic uploads. Invited adults can choose to send a play report for playtesting and future gameplay model training. You can inspect it before sharing. Your chosen app and recipient then control copies. Contact the organizer with your report ID to withdraw.")
                                Text("Classic uses a separate local save. This build has no configured research server.")
                            }.padding(.vertical,6).font(.footnote)
                        }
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
                    if book.scene == nil {
                        action("Practice","figure.run") { book.start(0,practice:true) }
                    }
                    Label("Tap Slash when an incoming star is close to deflect it. Cut bamboo to open a path and interrupt nearby guards.",systemImage:"shield.fill")
                    Label("Hold Throw to briefly slow time. Drag toward a guard and release on a mint ring. Tap to auto-aim.",systemImage:"scope")
                    Label("Drag Dash to place the gold landing marker, then release. Drag back to center to cancel Dash or Throw.",systemImage:"location.fill")
                    Label("Drag Slash and release quickly to aim a cut. Hold toward a direction to sprint. Release when gold to dash. Attack within three seconds and your shadow repeats it.",systemImage:"moon.fill")
                    Label("Tap the map to pause and see the lantern. Guide follows the route.",systemImage:"map")
                    Text("Each chapter has three shrines. Follow the count, defeat the boss and reach the lantern. Later levels let you choose which guards to face. Visit a blue refuge for a Story checkpoint. Replay from the start to earn a flawless mark.")
                    Label("Drag the round pad to move. Tap Guide to walk toward the next target. Drag again to take over.",systemImage:"move.3d")
                    Label("Check Profile for your play style. On the map, Quiet slows patrols and Alert speeds them up.",systemImage:"person.crop.circle")
                    Label("White outlines warn of an attack. Move out or dash through it.",systemImage:"forward.fill")
                    Label("Mirror guards reflect stars. Slash or throw while they recover. Runners retreat and throw back.",systemImage:"shield")
                    Label("Choose one scroll. Techniques last through the journey. Tap a burst beside the weather to activate it once per attempt for ten seconds.",systemImage:"sparkles")
                    Label("Visit Relics after three shrines for a new look and an offline expedition. Open Profile to track three traits on this phone.",systemImage:"map")
                }.frame(maxWidth:.infinity,alignment:.leading)
            }
        }.frame(maxWidth:620).padding()
    }

    private var hint: String {
        if let step = book.lesson { return Trail.lessons[step] }
        if activePad == .dash { return "Aim the gold marker  ·  Release to dash" }
        if activePad == .star { return "Mint ring locks on  ·  Release to throw" }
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
            Text(charged ? "Dash" : book.scene?.room.fighter == .kite ? "Lash" : "Slash").font(.caption.bold())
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
            .accessibilityElement(children:.ignore).accessibilityLabel("Slash").accessibilityAddTraits(.isButton)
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
    private func controls(_ size: CGSize) -> some View {
        VStack {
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
            if let step = book.lesson {
                HStack {
                    Text("Practice  ·  \(min(5,step+1))/5").bold()
                    Spacer()
                    if step >= 5 || !book.firstPractice {
                        link(step >= 5 ? "Finish" : "Skip practice","chevron.right",book.leavePractice)
                    } else {
                        Button { book.setRecording(!book.recording) } label: {
                            Text(book.recording ? "Play style saved locally · Turn off" : "Local play style off · Enable").font(.caption.bold()).frame(minHeight:44)
                        }
                    }
                }.padding(.horizontal,12).background(pine.opacity(0.78),in:Capsule())
            } else if let room = book.scene?.room {
                HStack(alignment:.top) {
                    Button(action:book.showMap) {
                        TimelineView(.periodic(from:.now,by:0.14)) { _ in
                            radar(room,expanded:false).frame(width:120,height:78)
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
            if meter { Text("\(book.fps) FPS  ·  \(book.slow) late").monospacedDigit().padding(5).background(pine,in:Capsule()) }
            Spacer()
            HStack(alignment:.bottom) {
                if !left { pad }
                else { attacks }
                Spacer()
                if book.lesson == nil {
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
    private var summary: some View {
        let paused = book.page == .paused, lost = book.page == .lost, end = book.stage == 17
        let voyage = book.expedition
        let title = paused ? "Take a breath" : lost ? "The flame is still yours" : voyage && book.save.route.isEmpty ? "Expedition complete" : end && !voyage ? "The bells ring at dawn" : "Shrine lit"
        return VStack(spacing:5) {
            caption((voyage ? "Expedition · " : "")+"Level \(book.stage+1+(book.night ? 18 : 0))  ·  "+book.maps[book.stage].name)
            heading(title)
            ScrollView {
                VStack(spacing:7) {
                    if book.earned { Text(book.inks[book.chapter]+" trail unlocked and equipped").foregroundColor(amber) }
                    if !book.bonus.isEmpty { Text(book.bonus).foregroundColor(.mint) }
                    if paused && !book.night && book.stage%3 == 2 { Text("Seal  ·  "+Trail.goals[book.chapter]).foregroundColor(amber) }
                    if paused || lost {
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
                            Text(book.save.route.isEmpty ? "Three lanterns lit. Your Story checkpoint is safe." : "Next · "+book.maps[book.save.route[book.save.leg]].name+" · "+book.save.routePlan.hint)
                        } else if end {
                            Text(book.night ? "The last caravan is home. All 36 crossings are safe." : "Nightfall unlocked. Travel each road in reverse through new weather.")
                        } else if book.unlocked {
                            Text("Unlocked  ·  "+book.maps[book.next].name).bold()
                            Text(book.save.plan.hint).foregroundColor(.mint)
                        } else { Text("Replay complete  ·  \(book.lit) of 18 lit") }
                    }
                    if book.unlocked { Text("+1 ember  ·  \(book.save.trainingPoints) ready in the Dojo").foregroundColor(amber).bold() }
                }.frame(maxWidth:.infinity)
            }
            HStack(spacing:18) {
                if paused && book.lesson != nil {
                    action("Resume","play.fill",book.resume)
                    if !book.firstPractice || (book.lesson ?? 0) >= 5 {
                        link("Leave practice","house",book.leavePractice)
                    } else { link("Help","questionmark.circle") { book.inspect(.help) } }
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
                    else if book.unlocked && !end { action("Open chest","shippingbox.fill",book.openChest) }
                    else { action("Your path","map") { moonMap = book.second; book.showRoute() } }
                    if !paused {
                        if !lost { link("Dojo","flame.fill") { book.home(); book.page = .dojo } }
                        if !lost && (book.save.pending > 0 || voyage) { link("Relics","sparkles") { book.home(); book.discovery = ""; book.page = .relics } }
                    }
                    link("Home","house",book.home)
                }
            }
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
                Text(to == from ? "Lit" : "Level \(to+1)").bold()
            }.frame(width:380)
            TimelineView(.animation(minimumInterval:1.0/12,paused:gentle)) { context in
                let frame = gentle ? 0 : Int(context.date.timeIntervalSinceReferenceDate*12)%6
                Image(uiImage:Self.runner[frame]).resizable().scaledToFit()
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
        if item.technique { return "Journey · Rank \((book.save.ranks[item.rawValue] ?? 0)+1)" }
        return "Next level"
    }
    private var chest: some View {
        VStack(spacing:10) {
            HStack {
                Image(uiImage:book.save.reveal < 2 ? InkArt.ink("shrine-seal") : Self.treasure).resizable().scaledToFit().frame(width:70,height:60)
                VStack(alignment:.leading) {
                    caption("Shrine chest  ·  Level \(book.next+1)")
                    heading(book.maps[book.next].name)
                }
                Spacer()
                link("Later","house",book.home)
            }
            if book.save.reveal < 2 {
                Button(action:book.crack) {
                    VStack(spacing:6) {
                        Image(uiImage:InkArt.ink(book.save.reveal == 0 ? "cache-closed" : "cache-breaking"))
                            .resizable().scaledToFit().frame(height:104).shadow(color:amber,radius:14)
                        Text(book.save.reveal == 0 ? "Break the seal" : "Reveal the scrolls").font(.headline).foregroundColor(pine)
                            .padding(.horizontal,24).frame(minHeight:44).background(amber,in:Capsule())
                    }
                }.id(book.save.reveal).accessibilityLabel(book.save.reveal == 0 ? "Break the seal" : "Reveal the scrolls")
                    .transition(gentle ? .opacity : .scale.combined(with:.opacity))
            } else {
            if book.save.recruitAt == book.lit { Text("Kite joined you · Equip the silk lash in Dojo").bold().foregroundColor(amber) }
            else if book.lit%3 == 0 { Text("+1 bonus ember · Spend in Dojo").bold().foregroundColor(amber) }
            else { Text("Choose a scroll. Retries keep your choice.").font(.subheadline) }
            HStack(spacing:16) {
                ForEach(Trail.Boost.pair(for:book.next),id:\.rawValue) { item in
                    Button { book.claim(item) } label: {
                        VStack(spacing:6) {
                            if item.technique || item.burst {
                                Image(uiImage:InkArt.image("powerups/icon_\(String(describing:item)).png")).resizable().scaledToFit().frame(height:32)
                            } else { Image(systemName:item.icon).font(.title2) }
                            caption(item.burst ? "Burst" : item.technique ? "Technique" : "Blessing")
                            Text(item.title).font(.title3.bold())
                            Text(item.detail).font(.subheadline)
                            Text(term(item)).font(.caption.bold()).foregroundColor(.mint)
                        }.frame(maxWidth:.infinity).padding(12)
                        .background((item.aggressive ? amber : Color.mint).opacity(0.14),in:RoundedRectangle(cornerRadius:23))
                        .overlay(RoundedRectangle(cornerRadius:23).stroke(item.aggressive ? amber : Color.mint))
                    }.accessibilityLabel(item.title).accessibilityHint(item.detail+" · "+term(item))
                }
            }
            }
        }.frame(maxWidth:590).padding().animation(gentle ? nil : .spring(response:0.33,dampingFraction:0.73),value:book.save.reveal)
    }
}
