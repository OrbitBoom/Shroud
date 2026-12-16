import SwiftUI
import SpriteKit

private let amber = Color(red:1,green:0.8,blue:0.47)
private let pine = Color(red:0.055,green:0.12,blue:0.11)

final class Story: ObservableObject {
    enum Page { case home, trail, map, chest, journal, help, settings, play, paused, lost, won }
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
    @Published var picks = [Int:Bool]()
    @Published var unlocked = false
    @Published var coaching = ""
    private var recent = [Trail.Reading]()
    var style: Trail.Style { Trail.Style(journal,picks:picks) }
    func eraseHistory() {
        journal = []
        recent = []
        picks = [:]
        coaching = ""
        defaults.removeObject(forKey:"story.picks")
        saveJournal()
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
        guard page == .chest, gift == -1, (1..<18).contains(lit),
              Trail.Boost.pair(for:lit).contains(choice) else { return }
        gift = choice.rawValue
        if recording {
            picks[lit] = choice.aggressive
            defaults.set(try? JSONEncoder().encode(picks),forKey:"story.picks")
        }
        stage = next
        showRoute()
    }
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
    @Published var lesson: Int?
    @Published var selected = 0
    let preview = TrailAudio()
    func welcome() {
        if ProcessInfo.processInfo.arguments.contains("-story-benchmark") { return }
        if page == .home && lit == 0 && scene == nil && !defaults.bool(forKey:"story.intro") { start(0,practice:true) }
    }
    func leavePractice() {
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
        recent = value ? journal : []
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
        recent = Array((recent + [room.reading]).suffix(60))
        coaching = ""
        if let role = room.reading.endedBy {
            let count = Trail.losses(to:role,in:recent)
            coaching = (count >= 2 ? "\(role.title) ended \(count) recent runs here. " : "\(role.title)  ·  ")+role.advice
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
        if recording { recent = journal }
        if let data = defaults.data(forKey:"story.picks") {
            picks = (try? JSONDecoder().decode([Int:Bool].self,from:data)) ?? [:]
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
            start(17,benchmark:true)
        }
    }
    #endif
    func start(_ index: Int, practice: Bool = false, benchmark: Bool = false) {
        guard !loading, maps.indices.contains(index), index <= lit else { return }
        if !practice && !benchmark && index > 0 && index == lit && gift == -1 { openChest(); return }
        loading = true
        unlocked = false
        stage = index
        let pace = max(0,min(2,defaults.integer(forKey:"trail1.pace")))
        let room = Trail(maps[index],stage:index,pace:pace,gift:index == lit ? gift : -1)
        if practice { room.beginLesson() }
        lesson = room.lesson
        let display = InkScene(room:room)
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
            if won && self.stage == self.lit {
                self.unlocked = true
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
                link("Your path","map") { book.showRoute() }
                link("Profile","person.crop.circle.fill") { showStyle = true; book.page = .journal }
                Spacer()
                if !compact && size.width > 650 { link(["Gentle","Balanced","Demanding"][min(2,max(0,pace))],"gauge.medium") { book.inspect(.settings) } }
            }.padding(.top,compact ? 2 : 10)
        }.padding(.horizontal,24).padding(.vertical,compact ? 5 : 14)
    }
    private var atlas: some View {
        let n = book.selected
        let chapter = n/3
        let terrain = Trail.Biome.allCases[chapter]
        return VStack(spacing:6) {
            HStack {
                link("Home","chevron.left",book.home)
                Spacer()
                caption("Chapter \(chapter+1) of 6")
                Text(book.chapters[chapter]).font(.headline)
                Spacer()
                Text("\(book.lit)/18 lit").font(.subheadline.bold())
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
                        }.stroke(chapter*3+i < book.lit ? amber : .white.opacity(0.55),
                                 style:StrokeStyle(lineWidth:3,lineCap:.round,dash:chapter*3+i < book.lit ? [] : [3,8]))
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
                    if n == book.lit, let item = Trail.Boost(rawValue:book.gift) {
                        Text(item.title+" equipped  ·  "+item.detail).foregroundColor(amber)
                    } else if n > book.lit {
                        Text("Light \(book.maps[n-1].name) to open this level.")
                    } else if n%3 == 2 {
                        Text(book.seals.contains(chapter) ? book.inks[chapter]+" trail earned" :
                            book.inks[chapter]+" trail  ·  "+Trail.goals[chapter])
                    } else {
                        Text("Unlocks "+book.maps[n+1].name+" and a chest.")
                    }
                }.font(.subheadline).frame(maxWidth:.infinity,alignment:.leading)
                if n == book.lit && n > 0 && book.gift == -1 {
                    action("Open chest","shippingbox.fill",book.openChest)
                } else if n <= book.lit {
                    action(n == book.lit ? "Play" : "Replay","play.fill") { book.start(n) }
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
        let active = n == book.selected, open = n <= book.lit
        let state = n < book.lit ? "Lit" : open ? "Next" : "Locked"
        return Button { book.selected = n } label: {
            VStack(spacing:3) {
                HStack(spacing:3) {
                    Image(systemName:n < book.lit ? "checkmark" : open ? "flame.fill" : "lock.fill").font(.caption)
                    Text("\(n+1)").font(.headline)
                }.frame(width:52,height:52).foregroundColor(active ? pine : open ? amber : .white)
                    .background(active ? amber : pine,in:Circle())
                    .overlay(Circle().stroke(open ? amber : .white.opacity(0.6),lineWidth:2))
                    .shadow(color:active ? amber.opacity(0.8) : .clear,radius:10)
                Text(book.maps[n].name).font(.caption.bold()).lineLimit(1).minimumScaleFactor(0.62)
                    .padding(.horizontal,6).padding(.vertical,4).background(pine.opacity(0.9),in:Capsule())
            }.frame(maxWidth:148)
        }.accessibilityLabel("Level \(n+1), \(book.maps[n].name), \(state)")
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
                Text("\(room.remaining) left  ·  White = you   Coral = guards   Purple = boss   Green = bamboo   Gold = shrine").font(.footnote.bold())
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
                        Text("\(book.lit) / 18 shrines   ·   \(book.seals.count) / 6 seals").bold()
                        Toggle("Track my play style on this device",isOn:Binding(
                            get:{ book.recording },set:{ book.setRecording($0) }))
                            .frame(minHeight:44)
                        Text(book.recording ? "On this phone only · Last 60 clears and defeats, plus chest choices." : "Turn on to save your routes, chest choices and combat results here.").font(.footnote)
                        if !book.journal.isEmpty || !book.picks.isEmpty {
                            tactics
                            Picker("Controls",selection:$assistedRuns) {
                                Text("Manual play").tag(false)
                                Text("Guide or auto-slash").tag(true)
                            }.pickerStyle(.segmented)
                            ForEach([4,3,2,1],id:\.self) { version in
                                if book.journal.contains(where:{ ($0.rules ?? 1) == version && $0.assisted == assistedRuns }) {
                                    caption(version == 4 ? "Current combat" : "Earlier combat · rules \(version)")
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
                            let item = style.picks[index].map { Trail.Boost.pair(for:index)[$0 ? 1 : 0].title } ?? "—"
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
                if version == 4 { Text("Slow aim used in \(rows.filter{$0.focused == true}.count) of \(rows.count) runs").font(.footnote) }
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
                    Label("Tap Slash when an incoming star is close to deflect it. Cut bamboo to interrupt nearby guards.",systemImage:"shield.fill")
                    Label("Hold Throw to briefly slow time. Drag toward a guard and release on a mint ring. Tap to auto-aim.",systemImage:"scope")
                    Label("Drag Dash to place the gold landing marker, then release. Drag back to center to cancel Dash or Throw.",systemImage:"location.fill")
                    Label("Drag Slash and release quickly to aim a cut. Hold until gold, then release to dash. Attack within three seconds and your shadow repeats it.",systemImage:"moon.fill")
                    Label("Tap the map to pause and see the lantern. Guide follows the route.",systemImage:"map")
                    Text("Each chapter has three shrines. Clear the guards and walk to the lantern. Every lit shrine saves your progress.")
                    Label("Drag the round pad to move. Tap Guide to walk toward the next target. Drag again to take over.",systemImage:"move.3d")
                    Label("Check Profile for your play style. On the map, Quiet slows patrols and Alert speeds them up.",systemImage:"person.crop.circle")
                    Label("White outlines warn of an attack. Move out or dash through it.",systemImage:"forward.fill")
                    Label("Choose one boost for the next level. Change pace from Home or enable auto-slash in Settings.",systemImage:"sparkles")
                }.frame(maxWidth:.infinity,alignment:.leading)
            }
        }.frame(maxWidth:620).padding()
    }

    private var hint: String {
        if let step = book.lesson { return Trail.lessons[step] }
        if activePad == .dash { return "Aim the gold marker  ·  Release to dash" }
        if activePad == .star { return "Mint ring locks on  ·  Release to throw" }
        if charged { return "Release Slash to dash" }
        if book.remaining == 0 { return "Reach the gold square  ·  Lantern open" }
        if !book.boss.isEmpty { return "\(book.boss)  ·  \(book.percent)%" }
        if book.stage == 0 {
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
            Text(charged ? "Dash" : "Slash").font(.caption.bold())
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
                Text(hint).font(.subheadline.bold()).lineLimit(2).minimumScaleFactor(0.72)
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
                    link(step >= 5 ? "Finish" : "Skip practice","chevron.right",book.leavePractice)
                }.padding(.horizontal,12).background(pine.opacity(0.78),in:Capsule())
            } else if let room = book.scene?.room {
                HStack(alignment:.top) {
                    Button(action:book.showMap) {
                        TimelineView(.periodic(from:.now,by:0.14)) { _ in
                            radar(room,expanded:false).frame(width:120,height:78)
                        }
                    }.accessibilityLabel("Map")
                    Spacer()
                    Text(room.biome.name).font(.caption.bold()).padding(6).background(pine.opacity(0.74),in:Capsule())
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
        return VStack(spacing:12) {
            caption("Level \(book.stage+1)  ·  \(book.maps[book.stage].name)")
            heading(paused ? "Take a breath" : lost ? "The flame is still yours" : end ? "The bells ring at dawn" : "Shrine lit")
            if book.earned { Text(book.inks[book.chapter]+" trail unlocked and equipped").foregroundColor(amber) }
            if paused && book.stage%3 == 2 { Text("Seal  ·  "+Trail.goals[book.chapter]).foregroundColor(amber) }
            if paused && book.lesson != nil {
                action("Resume","play.fill",book.resume)
                link("Skip practice","house",book.leavePractice)
            } else if paused || lost {
                Text(lost ? (book.coaching.isEmpty ? "Try Auto-slash in Settings." : book.coaching) : "Clear every guard and reach the lantern. Tap Slash near an incoming star to deflect.")
                if let item = book.scene.flatMap({ Trail.Boost(rawValue:$0.room.gift) }) {
                    Text(item.title+"  ·  "+item.detail).foregroundColor(amber)
                }
                HStack(spacing:18) {
                    action(paused ? "Resume" : "Try again","play.fill") { if paused { book.resume() } else { book.start(book.stage) } }
                    link("Help","questionmark.circle") { book.inspect(.help) }
                    link("Settings","slider.horizontal.3") { book.inspect(.settings) }
                    link("Home","house",book.home)
                }
            } else {
                travel
                if let route = book.scene?.room.reading.alertRoute {
                    Text(route ? "Alert patrol  ·  Aggressive route" : "Quiet approach  ·  Safe route").font(.subheadline)
                }
                if end {
                    Text("Eighteen flames guide the villagers home. The valley is awake again.")
                } else if book.unlocked {
                    Text("Unlocked  ·  "+book.maps[book.next].name).bold()
                } else {
                    Text("Replay complete  ·  \(book.lit) of 18 lit")
                }
                HStack(spacing:24) {
                    if book.unlocked && !end { action("Open chest","shippingbox.fill",book.openChest) }
                    else { action("Your path","map",book.showRoute) }
                    link("Profile","person.crop.circle") { book.home(); showStyle = true; book.page = .journal }
                    link("Home","house",book.home)
                }
            }
        }.multilineTextAlignment(.center).padding(.horizontal,12)
    }
    private var travel: some View {
        let from = book.stage, to = book.unlocked ? book.next : book.stage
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
    private var chest: some View {
        VStack(spacing:10) {
            HStack {
                Image(uiImage:Self.treasure).resizable().scaledToFit().frame(width:88,height:75)
                VStack(alignment:.leading) {
                    caption("Shrine chest  ·  Level \(book.next+1)")
                    heading(book.maps[book.next].name)
                }
                Spacer()
                link("Later","house",book.home)
            }
            Text(book.recording ? "Choose one for this level and its retries. Profile records your choice." : "Choose one for this level and its retries. Play style tracking is off.").font(.subheadline)
            HStack(spacing:16) {
                ForEach(Trail.Boost.pair(for:book.next),id:\.rawValue) { item in
                    Button { book.claim(item) } label: {
                        VStack(spacing:6) {
                            Image(systemName:item.icon).font(.title2)
                            caption(item.aggressive ? "Aggressive" : "Safe")
                            Text(item.title).font(.title3.bold())
                            Text(item.detail).font(.subheadline)
                        }.frame(maxWidth:.infinity).padding(12)
                        .background((item.aggressive ? amber : Color.mint).opacity(0.14),in:RoundedRectangle(cornerRadius:23))
                        .overlay(RoundedRectangle(cornerRadius:23).stroke(item.aggressive ? amber : Color.mint))
                    }.accessibilityLabel(item.title).accessibilityHint(item.detail)
                }
            }
        }.frame(maxWidth:590).padding()
    }
}
