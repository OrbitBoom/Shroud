import Foundation

// Native story rules 6. Coordinates are level tiles with y increasing south.
struct Point: Equatable {
    var x: Double, y: Double
    static let zero = Point(x: 0, y: 0)
    static func + (a: Self, b: Self) -> Self { Self(x: a.x+b.x, y: a.y+b.y) }
    static func - (a: Self, b: Self) -> Self { Self(x: a.x-b.x, y: a.y-b.y) }
    static func * (a: Self, b: Double) -> Self { Self(x: a.x*b, y: a.y*b) }
    var length: Double { hypot(x,y) }
    var unit: Self { length > 0.001 ? self * (1/length) : .zero }
}

struct TrailMap: Decodable {
    struct Floor: Decodable {
        let x,y,w,h: Int
        init(x: Int, y: Int, w: Int, h: Int) {
            self.x = x
            self.y = y
            self.w = w
            self.h = h
        }
        init(from decoder: Decoder) throws {
            var row = try decoder.unkeyedContainer()
            _ = try row.decode(String.self)
            x = try row.decode(Int.self)
            y = try row.decode(Int.self)
            w = try row.decode(Int.self)
            h = try row.decode(Int.self)
        }
    }
    struct Spawn: Decodable {
        let group: String
        let point: Point
        init(from decoder: Decoder) throws {
            var row = try decoder.unkeyedContainer()
            group = try row.decode(String.self)
            _ = try row.decode(String.self)
            point = Point(x: try row.decode(Double.self), y: try row.decode(Double.self))
        }
    }
    struct Fork: Decodable {
        let name: String
        let branches: [[Double]]
        let exposed_branch: Int
        func branch(at point: Point) -> Int? {
            branches.firstIndex { r in
                r.count == 4 && point.x >= r[0] && point.x < r[0]+r[2] && point.y >= r[1] && point.y < r[1]+r[3]
            }
        }
    }
    struct Wall: Decodable { let start, end: [Double] }
    struct Gate: Decodable {
        let key: String, x: Double, y: Double, w: Double, h: Double
        init(from decoder: Decoder) throws {
            var row = try decoder.unkeyedContainer()
            key = try row.decode(String.self)
            let r = try row.decode([Double].self)
            x = r[0]; y = r[1]; w = r[2]; h = r[3]
        }
        func blocks(_ a: Point,_ b: Point) -> Bool {
            if w < h {
                let cut = x+w/2
                guard (a.x < cut) != (b.x < cut) else { return false }
                let t = a.y+(b.y-a.y)*(cut-a.x)/(b.x-a.x)
                return t >= y && t < y+h
            }
            let cut = y+h/2
            guard (a.y < cut) != (b.y < cut) else { return false }
            let t = a.x+(b.x-a.x)*(cut-a.y)/(b.y-a.y)
            return t >= x && t < x+w
        }
    }
    struct Refuge: Decodable {
        let name: String, spawn: [Double], requires: [String]
        var point: Point { Point(x:spawn[0],y:spawn[1]) }
    }
    let gates: [Gate], checkpoints: [Refuge], route_quotas: [String:Int]?
    struct Climate: Decodable {
        struct Gust: Decodable { let wind_direction: [Double], wind_acceleration: Double }
        let wind: Gust
    }
    let biome_settings: Climate
    let choices: [Fork]
    let bamboo_walls: [Wall]
    let name: String
    let spawn, exit: [Double]
    let floors: [Floor]
    let enemies: [Spawn]
    // Practice never inherits a journey checkpoint, patrol, fork or stage quota.
    static let dojo = TrailMap(
        gates: [], checkpoints: [], route_quotas: nil,
        biome_settings: Climate(wind: .init(wind_direction: [0,0], wind_acceleration: 0)),
        choices: [], bamboo_walls: [], name: "Training dojo",
        spawn: [3,15], exit: [9,14.5,1,1],
        floors: [Floor(x:1,y:12,w:10,h:6)], enemies: []
    )
    static let stages = ["training_01","temple_01","temple_02","rooftop_01","rooftop_02","rooftop_03",
                         "misty_01","misty_02","misty_03","autumn_02","autumn_03","autumn_04",
                         "snow_01","snow_02","snow_04","temple_04","final_01","final_02"]
    static func load(_ folder: URL) throws -> [TrailMap] {
        try stages.map { try JSONDecoder().decode(Self.self, from: Data(contentsOf: folder.appendingPathComponent($0+".json"))) }
    }
}

final class Trail {
    enum Role: String, Codable {
        case target, sword, ranged, heavy, guardian, duelist, keeper, warden
        var boss: Bool { [.guardian,.duelist,.keeper,.warden].contains(self) }
        var title: String {
            switch self {
            case .guardian: return "Iron Guardian"
            case .duelist: return "Chain Duelist"
            case .keeper: return "Thorn Keeper"
            case .warden: return "Bell Warden"
            case .sword: return "Swordsman"
            case .heavy: return "Heavy"
            case .ranged: return "Archer"
            case .target: return "Dummy"
            }
        }
        var power: String {
            switch self {
            case .guardian: return "Shielded slam"
            case .duelist: return "Marked leap · Double strike at half health"
            case .keeper: return "Snaring roots"
            case .warden: return "Shock rings and solid blasts"
            default: return ""
            }
        }
        var advice: String {
            switch self {
            case .ranged: return "Tap Slash as a star reaches you to send it back."
            case .heavy: return "Step outside the wide circle, then close in after the slam."
            case .guardian: return "Dodge the slam. His shield drops during recovery."
            case .duelist: return "Move after she marks your position. Cut when she lands."
            case .keeper: return "Slash to interrupt roots, or leave the mark and throw."
            case .warden: return "Stand in the hollow center of a ring. Leave solid circles."
            default: return "Back out of the circle and strike during recovery."
            }
        }
    }
    static func boss(at stage: Int) -> Role? {
        guard (0..<18).contains(stage), stage%3 == 2 else { return nil }
        let order: [Role] = [.guardian,.duelist,.keeper,.guardian,.duelist,.warden]
        return order[stage/3]
    }
    final class Guard {
        let kind: Role, maxHP: Int
        var retreat = 0.0, retreatWait = 0.0, striking = 0.0
        var isolated = false, committed = false, leftMark = false
        var withdrawal = 0.0, lastMistake = "", recoveryUntil = -1.0
        var reflects = false, runner = false, shieldWait = 0.0
        var missedReturns = 0, chaseErrors = 0, ironErrors = 0, lastIron = -5.0, lastChase = -5.0
        var chased = false, blockedHits = 0, ironMiss = false
        var blocked: Move?, lastBlock = -10.0, mistakes = 0
        var exposed = false
        var at: Point, aim = Point.zero
        var hp: Int, cycle = 0
        var warningLength = 0.0, rest = 0.35, wind = 0.0, flash = 0.0
        init(_ p: Point, _ role: Role, _ life: Int) {
            at = p
            kind = role
            maxHP = life
            hp = life
        }
        var secondPhase: Bool { kind.boss && hp*2 <= maxHP }
        var ring: Bool { kind == .warden && cycle % 2 == 0 }
        var radius: Double {
            if ring { return 4.4 }
            switch kind {
            case .keeper: return 2
            case .guardian: return 2.9
            case .heavy: return 2.1
            case .duelist: return 1.6
            default: return 1.45
            }
        }
    }
    struct Reading: Codable {
        var fighter: Fighter?, dusk: Bool?, skills: [Skill]?, seconds: Int?, sprinted: Bool?
        var opportunities: [String:Int]?, countered: Int?, failedCounters: Int?
        var combatThrows: Int?, combatCuts: Int?, dangerDashes: Int?, terrain: Int?
        var resumed: Bool?
        var attemptID: UUID?, sessionID: UUID?
        var evidence: [Vote]?
        var plan: Plan?, burstUsed: Bool?, expedition: Bool?, damage: Int?
        var rules: Int?  // A missing version denotes the original campaign.
        var pace = 0, stage = 0
        var won = false, assisted = false
        var slashes = 0, contacts = 0, aimed = 0, aimedHits = 0, taps = 0, tapHits = 0
        var escapes = 0, caught = 0, dashCount = 0
        var bossBlade = false, bossStar = false
        var alertRoute: Bool?, endedBy: Role?
        var snaps: Int?, deflections: Int?, cuts: Int?
        var magnet: Bool?, boost: Int?, focused: Bool?
    }
    // Latest deliberate approach on each map gets one vote, even after repeated retries.
    struct Style {
        let routes: [Int:Bool]
        let picks: [Int:Bool]
        init(_ rows: [Reading], picks: [Int:Bool]) {
            var byMap = [Int:Bool]()
            for row in rows where (row.rules == 3 || row.rules == 4 || row.rules == 5 || row.rules == 6) && (0..<18).contains(row.stage) {
                if let alert = row.alertRoute { byMap[row.stage] = alert }
            }
            routes = byMap
            self.picks = picks.filter { (1..<18).contains($0.key) }
        }
        var total: Int { routes.count + picks.count }
        var aggressive: Int { routes.values.filter{$0}.count + picks.values.filter{$0}.count }
        var percent: Int? { total == 0 ? nil : Int((100*Double(aggressive)/Double(total)).rounded()) }
    }
    static func losses(to role: Role, in rows: [Reading]) -> Int {
        guard let last = rows.last else { return 0 }
        return rows.filter { $0.dusk == last.dusk && $0.expedition == last.expedition && $0.rules == last.rules && $0.stage == last.stage && $0.pace == last.pace && $0.assisted == last.assisted }
            .suffix(5).filter { !$0.won && $0.endedBy == role }.count
    }
    // Never reorder the original five IDs. Existing saves contain their integers.
    enum Boost: Int, Codable, CaseIterable {
        case blade, blessing, swift, volley, ward
        case sharpening, reach, quick_charge, footwork, rapid_throw, long_throw, lingering_echo, parry
        case smoke_veil, haste, frenzy, flow
        static func pair(for stage: Int) -> [Boost] {
            let offers: [[Boost]] = [
                [.blessing,.blade], [.smoke_veil,.volley], [.footwork,.rapid_throw],
                [.parry,.long_throw], [.ward,.sharpening], [.haste,.reach],
                [.lingering_echo,.flow], [.smoke_veil,.frenzy], [.quick_charge,.sharpening],
                [.footwork,.reach], [.parry,.rapid_throw], [.haste,.long_throw],
                [.lingering_echo,.frenzy], [.smoke_veil,.flow], [.quick_charge,.volley],
                [.blessing,.blade], [.ward,.flow]
            ]
            return offers[max(0,stage-1)%offers.count]
        }
        var technique: Bool { (5...12).contains(rawValue) }
        var burst: Bool { rawValue >= 13 }
        var aggressive: Bool { [.blade,.volley,.sharpening,.reach,.rapid_throw,.long_throw,.frenzy,.flow].contains(self) }
        var title: String {
            ["Keen Blade","Lantern’s Blessing","Swift Dash","Twin Spark","Spirit Ward",
             "Honed Edge","Crescent Reach","Quick Charge","Reed Step","Rapid Throw","Far Star",
             "Lingering Echo","Silk Parry","Smoke Veil","Gale Step","Frenzy","River Flow"][rawValue]
        }
        var detail: String {
            ["+1 slash damage","+2 max health","Faster dash","+1 star damage","Block the first hit",
             "+1 slash damage","+0.4 tiles of slash reach","Dash recharges 18% sooner","Move 8% faster",
             "Throw 16% sooner","+2.4 tiles of throw range","+1 second to copy an attack",
             "+0.1 s to deflect","Stop new attacks. Dodge shots already in flight.","Move 50% faster",
             "Attack twice as fast","Alternate slash and throw for +2 damage"][rawValue]
        }
        var icon: String { ["bolt.fill","heart.fill","wind","star.fill","shield.fill","flame.fill","arrow.up.right","timer",
                            "hare.fill","forward.fill","scope","person.2.fill","shield.lefthalf.filled","cloud.fog.fill","wind","bolt.circle.fill","arrow.triangle.2.circlepath"][rawValue] }
    }
    enum Trait: String, Codable, CaseIterable {
        case fortitude = "Fortitude", adaptability = "Adaptability", risk = "Risk taking"
        var meaning: String {
            switch self {
            case .fortitude: return "Deflect or step clear and counter. Repeating the same exposed mistake lowers this."
            case .adaptability: return "Switch against a reflection, a retreating archer or a shield. Repeating an ineffective response lowers this."
            case .risk: return "Alert routes, attack power-ups and fighting at low health or inside a warning raise this. Quiet routes and protection lower it."
            }
        }
    }
    struct Vote: Codable, Equatable {
        let trait: Trait
        let positive: Bool
        let why: String
        init(_ trait: Trait, _ positive: Bool, _ why: String) {
            self.trait = trait
            self.positive = positive
            self.why = why
        }
    }
    struct Mark: Codable {
        var plus = 0, minus = 0
        var count: Int { plus+minus }
        var weight: Int { min(15,5*count) }
        var signed: Double { Double(plus-minus)*Double(weight)/Double(max(1,count)) }
        mutating func add(_ vote: Vote) {
            if vote.positive { plus += 1 } else { minus += 1 }
        }
    }
    struct Change: Codable {
        let level: Int, title: String, votes: [Vote]
        let before, after: [String:Int]
        let note: String
        func line(_ trait: Trait) -> String {
            let a = before[trait.rawValue] ?? 50, b = after[trait.rawValue] ?? 50
            return "\(trait.rawValue)  \(a) → \(b)"
        }
    }
    struct Ledger: Codable {
        // Keep the latest informative attempt per map and trait. An empty run cannot erase a reading.
        var combat = [Int:[String:Mark]]()
        var chests = [Int:Boost]()
        var training: [Int:[Skill]]?
        var history = [Change]()
        func marks(_ trait: Trait) -> [Mark] {
            (0..<36).compactMap { i in
                var m = combat[i]?[trait.rawValue] ?? Mark()
                if trait == .risk, let item = chests[i] { m.add(Vote(.risk,item.aggressive,item.title)) }
                if trait == .risk {
                    for item in training?[i] ?? [] where item != .step { m.add(Vote(.risk,item == .edge,item.rawValue)) }
                }
                return m.count == 0 ? nil : m
            }
        }
        func score(_ trait: Trait) -> Int {
            let samples = marks(trait)
            let weight = max(trait == .risk ? 20 : 30,samples.reduce(0) { $0+$1.weight })
            let sum = samples.reduce(0.0) { $0+$1.signed }
            return Int((50+50*sum/Double(weight)).rounded())
        }
        var scores: [String:Int] { Dictionary(uniqueKeysWithValues:Trait.allCases.map { ($0.rawValue,score($0)) }) }
        mutating func apply(_ level: Int, title: String, votes: [Vote], note: String, chest: Boost? = nil, skill: Skill? = nil) {
            guard (0..<36).contains(level) else { return }
            let before = scores
            var explanation = note
            if let skill {
                if training == nil { training = [:] }
                training?[level,default:[]].append(skill)
            } else if let chest {
                guard chests[level] == nil else { return }
                chests[level] = chest
            } else {
                var marks = [String:Mark]()
                for v in votes { marks[v.trait.rawValue,default:Mark()].add(v) }
                let replaced = Trait.allCases.filter { marks[$0.rawValue] != nil && combat[level]?[$0.rawValue] != nil }
                if !replaced.isEmpty { explanation += " · Replaced this map’s prior \(replaced.map(\.rawValue).joined(separator:", ")) evidence." }
                combat[level,default:[:]].merge(marks) { _,new in new }
            }
            history = Array((history+[Change(level:level,title:title,votes:votes,before:before,after:scores,note:explanation)]).suffix(60))
        }
        mutating func claim(_ item: Boost, for destination: Int) {
            let reason = item.title+(item.aggressive ? " favors attack." : " favors safety.")
            apply(destination,title:"Chest · "+item.title,votes:[Vote(.risk,item.aggressive,reason)],
                  note:"Only the choice affects risk. How you respond in combat counts separately.",chest:item)
        }
    }
    enum Rival: String, CaseIterable {
        case sword, ranged, heavy, runner, mirror
        init?(_ enemy: Guard) {
            guard enemy.hp > 0 else { return nil }
            if enemy.runner { self = .runner }
            else if enemy.reflects { self = .mirror }
            else if let basic = Self(rawValue:enemy.kind.rawValue) { self = basic }
            else { return nil }
        }
        var title: String {
            switch self {
            case .sword: return "Swordsman"
            case .ranged: return "Archer"
            case .heavy: return "Heavy"
            case .runner: return "Runner"
            case .mirror: return "Mirror guard"
            }
        }
        var counter: String {
            switch self {
            case .sword: return "Sidestep the cut. Strike during recovery."
            case .ranged: return "Fires a star. Strike as it turns gold to send it back."
            case .heavy: return "Slams a wide area. Dash outside the circle."
            case .runner: return "Dodges close attacks. Aim a throw as it retreats."
            case .mirror: return "Reflects stars. Get close or wait for the shield to drop."
            }
        }
    }
    enum Plan: String, Codable, CaseIterable {
        case standard, iron, silk, pursuit, patience, respite, duel
        static func choose(_ row: Reading, ledger: Ledger) -> (Plan,String) {

            let stars = row.combatThrows ?? (row.taps+row.aimed)
            let cuts = row.combatCuts ?? row.slashes
            let attacks = stars+cuts
            if row.assisted && attacks < 2 { return (.duel,"A ranged patrol joins the path.") }
            if row.caught >= 2 && row.escapes == 0 { return (.respite,"Two or more marks caught you.") }
            if attacks >= 2 && stars*3 >= attacks*2 { return (.iron,"You threw \(stars) of \(attacks) attacks.") }
            if attacks >= 2 && cuts*3 >= attacks*2 { return (.silk,"You slashed \(cuts) of \(attacks) times.") }
            if ledger.marks(.fortitude).count >= 2 && ledger.score(.fortitude) < 40 { return (.respite,"Recent warnings have been difficult.") }
            if ledger.marks(.adaptability).count >= 2 && ledger.score(.adaptability) >= 65 { return (.duel,"You’ve been switching tactics.") }
            if ledger.marks(.risk).count >= 2 && ledger.score(.risk) >= 65 { return (.patience,"You’ve favored aggressive choices.") }
            if row.alertRoute == false || ledger.score(.risk) <= 35 { return (.pursuit,"You’ve favored safer approaches.") }
            if row.alertRoute == true { return (.patience,"You took the alert route.") }
            return (.duel,"A new test for mixed attacks.")
        }
    }
    enum Fighter: String, Codable, CaseIterable {
        case ink = "Ink", ronin = "Ronin"
        init(from decoder: Decoder) throws {
            let container = try decoder.singleValueContainer()
            let name = try container.decode(String.self)
            guard let fighter = Self(rawValue:name == "Kite" ? "Ronin" : name) else {
                throw DecodingError.dataCorruptedError(in:container,debugDescription:"Unknown fighter")
            }
            self = fighter
        }
        var detail: String {
            self == .ink ? "Sword · Two damage up close" : "Silk lash · Longer reach, faster strikes, one damage"
        }
    }
    enum Skill: String, Codable, CaseIterable {
        case heart = "Ember Core", step = "Cloud Step", edge = "Sun Edge"
        var title: String { self == .heart ? "Health" : self == .step ? "Speed" : "Damage" }
        var symbol: String { self == .heart ? "heart.fill" : self == .step ? "hare.fill" : "bolt.fill" }
        var benefit: String {
            switch self {
            case .heart: return "+1 maximum health"
            case .step: return "Sprint 12% faster · Dash 10% sooner"
            case .edge: return "+1 damage every third manual cut"
            }
        }
    }
    let plan: Plan
    let fighter: Fighter, skills: [Skill], dusk: Bool
    var sprinting = false
    private var sprintDash = false
    private var dashHits = Set<ObjectIdentifier>()
    var bladeSeconds = 0.0
    private var lastEngagement = -10.0
    private var cutNumber = 0
    func level(_ item: Skill) -> Int { skills.filter { $0 == item }.count }
    let ranks: [Int:Int]
    let climate: Point
    var burst: Boost? { lesson != nil ? .haste : Boost(rawValue:gift).flatMap { $0.burst ? $0 : nil } }
    var duration = 0.0
    var veiled: Bool { burst == .smoke_veil && duration > 0 }
    var cueText = "", cueUntil = 0.0
    private var previousMove: Move?
    func rank(_ item: Boost) -> Double { Double(max(0,min(2,ranks[item.rawValue] ?? 0))) }
    var range: Double { 9.9 + rank(.long_throw)*2.4 }
    var reach: Double { (fighter == .ronin ? 3.35 : 2.25) + rank(.reach)*0.4 }
    func activate() {
        guard let burst, reading.burstUsed != true, life > 0, !victory, lesson == nil || lesson == 6 else { return }
        reading.burstUsed = true
        duration = 10
        previousMove = nil
        cue(veiled ? "smoke" : "kindle",hero)
        announce(burst.title)
        if lesson == 6 { advanceLesson(7) }
    }
    private func announce(_ text: String) {
        cueText = text
        cueUntil = elapsed+2
    }
    // Three two-sided pressure contexts, three tactical contexts and four deliberate choices.
    enum Signal: String {
        case parry, resolve, cover, mirror, pursuit, shield, pressure
        var trait: Trait {
            switch self {
            case .parry,.resolve,.cover: return .fortitude
            case .mirror,.pursuit,.shield: return .adaptability
            case .pressure: return .risk
            }
        }
    }
    private var observed = [Signal:Int]()
    private var votes = [Vote]()
    private func vote(_ signal: Signal, _ sign: Bool, _ why: String) {
        guard lesson == nil, !reading.assisted else { return }
        let v = Vote(signal.trait,sign,why)
        if let old = observed[signal] { votes[old] = v }
        else { observed[signal] = votes.count; votes.append(v) }
    }
    var result: Reading {
        var row = reading
        var events = row.assisted ? [] : votes
        if let alert = row.alertRoute {
            events.append(Vote(.risk,alert,alert ? "Entered the alert lane with guards alive." : "Took the quiet lane with guards alive."))
        }
        row.evidence = events
        row.opportunities = row.assisted ? [:] : Dictionary(uniqueKeysWithValues:observed.map { ($0.key.rawValue,votes[$0.value].positive ? 1 : -1) })
        row.damage = damageTaken
        row.seconds = Int(elapsed)
        return row
    }
    private func response(_ g: Guard, _ move: Move, manual: Bool, launched: Double) -> Bool {
        guard manual else { return true }
        if g.kind == .keeper && g.wind > 0 && move == .slash {
            g.wind = 0
            g.rest = 1.1
            cue("cleaveWard",g.at)
            announce("Roots interrupted")
        }
        if g.reflects && move == .star && g.shieldWait <= 0 && g.wind <= 0 {
            g.shieldWait = 1.45
            g.mistakes += 1
            g.lastBlock = elapsed
            reading.countered = (reading.countered ?? 0)+1
            // Resolve the intercepted shot in place in tick. Never append while iterating in reverse.
            announce("Reflected")
            cue("cleaveWard",g.at)
            if g.mistakes == 2 { vote(.mirror,false,"Repeated a throw into a ready mirror after its warning.") }
            return false
        }
        if g.reflects && g.mistakes > 0 && launched > g.lastBlock && (move == .slash || g.shieldWait > 0) {
            vote(.mirror,true,"Broke the mirror rhythm after a returned star.")
            g.mistakes = 0
        }
        if g.runner && move == .slash && g.wind > 0 { g.blocked = nil }
        if g.blocked == move {
            if g.runner {
                g.retreat = 0.45
                g.retreatWait = 2.4
                g.chased = true
            }
            g.blockedHits += 1
            let separate = elapsed-g.lastBlock >= 0.85
            g.lastBlock = elapsed
            if separate {
                g.mistakes += 1
                announce(g.runner ? "Evaded" : "Blocked")
                cue("parry",g.at)
                if g.mistakes == 3 {
                    vote(.pursuit,false,"Repeated a blocked cut after two runner hints.")
                }
            }
            // A brittle ward falls back to ordinary combat even with one control.
            if g.mistakes >= 3 || g.blockedHits >= 6 { g.blocked = nil; announce("Guard broken") }
            return false
        }
        if g.blocked != nil {
            if g.mistakes > 0 && launched > g.lastBlock {
                vote(.pursuit,true,"Switched to a throw after a runner evaded your cut.")
            }
            g.blocked = nil
            announce("Guard broken")
            cue("cleaveWard",g.at)
        }
        if g.ironMiss && launched > g.lastIron && (move == .slash || (g.rest > 0.4 && g.cycle > 0)) {
            vote(.shield,true,"Got past the Iron Guardian’s shield after a blocked throw.")
            g.ironMiss = false
            g.ironErrors = 0
        }
        if g.kind == .ranged && g.retreat > 0 && move == .slash {
            g.chased = true
        }
        if g.chased && move == .star && g.retreatWait > 0 {
            vote(.pursuit,true,"Switched to a throw as an archer retreated from your blade.")
            g.chased = false
            g.chaseErrors = 0
        }
        if g.recoveryUntil >= elapsed && launched >= g.recoveryUntil-1.6 &&
            !(g.kind == .guardian && move == .star && g.rest <= 0.4) {
            vote(.resolve,true,"Stepped clear and countered the \(g.kind.title) during recovery.")
            g.recoveryUntil = -1
        }
        return true
    }
    private func pressureResult(_ g: Guard, inside: Bool) {
        guard g.isolated, g.exposed, immunity <= 0, dash <= 0 else { return }
        if !inside {
            g.recoveryUntil = elapsed+1.6
            g.lastMistake = ""
            if g.withdrawal >= 0.3 && !g.committed { vote(.pressure,false,"Backed out of an isolated warning before impact.") }
        } else if !ward {
            let mistake = g.leftMark ? "returned to the warning" : g.committed ? "attacked inside the warning" : g.withdrawal >= 0.4 ? "retreated too late" : elapsed-lastEngagement < 3.5 ? "stayed exposed after engaging" : ""
            if !mistake.isEmpty && g.lastMistake == mistake {
                vote(g.leftMark ? .cover : .resolve,false,"Twice \(mistake) and took a hit from the same \(g.kind.title).")
                g.lastMistake = ""
            } else { g.lastMistake = mistake }
        }
    }
    var reading = Reading()
    let fork: TrailMap.Fork?
    var branch: Int?
    var ward = false
    var aimHelp = true
    private var deflect = -10.0
    private var pressure = 0
    var alert: Bool? { branch.map { $0 == fork?.exposed_branch } }
    private func observeFork() {
        guard lesson == nil, branch == nil, let fork, let i = fork.branch(at:hero) else { return }
        branch = i
        if !usedGuide && guards.contains(where: { $0.hp > 0 && $0.kind != .target }) {
            reading.alertRoute = i == fork.exposed_branch
        }
    }
    private var usedGuide = false
    // Same solver drives the reticle and the throw. Predict drop, never steer in flight.
    static let difficulties = ["Gentle","Balanced","Demanding","Extreme"]
    var tapRange: Double {
        if lesson != nil { return range }
        let reach = [5.5,4.6,3.9,3.3][pace] + rank(.long_throw)*0.6
        return wind == .zero ? reach : reach * 0.5
    }
    func target(_ aim: Point?) -> (direction: Point, lock: Point?) {
        let raw = aim?.unit ?? facing
        guard aimHelp || (lesson != nil && aim == nil) else { return (raw,nil) }
        // In a gust preserve manual lead, including the reticle, instead of cancelling drift.
        if wind != .zero && aim != nil { return (raw,nil) }
        var cover: (distance:Double, direction:Point)?
        var best = Double.infinity, result = (raw,Optional<Point>.none)
        for g in guards where g.hp > 0 && visible(g) {
            let delta = g.at-hero, d = delta.length
            guard d < range, d > 0.01 else { continue }
            let cosine = raw.x*delta.x/d + raw.y*delta.y/d
            if aim == nil {
                guard d <= tapRange else { continue }
                if lesson == nil && d > 1.6 && cosine < [0.25,0.55,0.7,0.82][pace] { continue }
            } else if cosine < [0.90,0.95,0.975,0.99][pace] { continue }
            let rank = aim == nil ? d : (1-cosine)*50+d*0.12
            guard rank < best && clear(hero,g.at) else { continue }
            let t = d/15
            let v = (delta-(aim == nil ? .zero : drift(t))).unit
            // A blocked throw should point at cover, never promise a hit behind it.
            if bamboo.contains(where:{ stem in
                let u = stem-hero, along = u.x*v.x+u.y*v.y
                return along >= 0 && along < d && (u-v*along-drift(along/15)).length < 0.54
            }) {
                if aim == nil && d < (cover?.distance ?? .infinity) { cover = (d,v) }
                continue
            }
            best = rank
            result = (v,g.at)
        }
        if result.1 == nil, let cover { return (cover.direction,nil) }
        return result
    }
    enum Biome: Int, CaseIterable, Codable {
        static func base(_ stage: Int, dusk: Bool) -> Biome {
            allCases[(stage/3 + (dusk ? 2 : 0))%6]
        }
        static func response(to row: Reading) -> Biome? {
            guard !row.assisted else { return nil }
            let throwsMade = row.combatThrows ?? 0
            if throwsMade >= 2 && throwsMade*3 >= 2*(throwsMade+(row.combatCuts ?? 0)) { return .wind }
            if (row.dangerDashes ?? 0) >= 2 { return .snow }
            if row.alertRoute == false || row.escapes >= 3 { return .marsh }
            return nil
        }
        var cause: String {
            switch self {
            case .wind: return "Frequent throws"
            case .snow: return "Repeated dodges"
            case .marsh: return "Avoiding danger"
            default: return "Chapter terrain"
            }
        }
        var symbol: String { ["leaf.fill","wind","cloud.fog.fill","tree.fill","snowflake","bell.fill"][rawValue] }
        case garden, wind, marsh, bamboo, snow, temple
        var name: String { ["Courtyard","Crosswind","Reed Marsh","Bamboo grove","Glacial pass","Echo temple"][rawValue] }
        var tip: String {
            ["Clear the guards and light the lantern.",
             "Gusts halve tap lock range. Drag into the wind to compensate.",
             "Deep mud slows walking. Sprint to close the gap in fog.",
             "Cut bamboo to stun nearby guards. It also shields you from shots.",
             "You keep sliding after release. Turn early or dash to brake.",
             "Your shadow lasts 5 seconds and deals +1 damage."][rawValue]
        }
    }
    let biome: Biome
    private var firstGuardian: Bool { stage == 2 && !dusk }
    func gust(_ time: Double) -> Point {
        biome == .wind && time.truncatingRemainder(dividingBy:12) >= 4 ? climate : .zero
    }
    var wind: Point { gust(elapsed) }
    var weather: String {
        guard biome == .wind else { return biome.name }
        let arrow = climate.x > 0 ? "→" : climate.x < 0 ? "←" : climate.y > 0 ? "↓" : "↑"
        let phase = elapsed.truncatingRemainder(dividingBy:12)
        return phase < 3 ? "Crosswind · calm" : phase < 4 ? "Gust soon "+arrow : "Crosswind "+arrow
    }
    private func drift(_ t: Double) -> Point {
        guard biome == .wind else { return .zero }
        var result = Point.zero
        for i in 1...max(1,Int(t*60)) {
            let time = Double(i)/60
            result = result + gust(elapsed+time)*(max(0,t-time+1/60)/60)
        }
        return result
    }
    func opacity(_ g: Guard) -> Double {
        if biome != .marsh || g.wind > 0 || g.flash > 0 { return 1 }
        return min(1,max(0,(5.6-(hero-g.at).length)/1.9))
    }
    private var glide = Point.zero
    var bamboo = [Point]()
    func visible(_ g: Guard) -> Bool {
        opacity(g) > 0.2
    }
    struct Echo {
        let origin: Point
        var time: Double
        var attack: Move?
        var direction = Point.zero
    }
    var echo: Echo?
    var followUp: (move: Move, aim: Point?)?
    var aiming: Point?
    var held: Move?
    var swordHeld: Bool { held == .slash }
    var focusEnabled = true
    private var heldSeconds = 0.0
    private var focusWait = 0.0
    private var focusing = false
    var cancelAim = false
    var dashDirection: Point { aiming ?? (movement.length > 0 ? movement.unit : facing) }
    func clearAim() {
        held = nil
        aiming = nil
        cancelAim = false
        charged = false
        sprinting = false
        bladeSeconds = 0
        heldSeconds = 0
        focusing = false
    }
    // Scale the time supplied to the fixed-step accumulator, never the display refresh.
    func gameTime(_ real: Double) -> Double {
        focusWait = max(0,focusWait-real)
        guard focusEnabled, held == .star, !cancelAim else { return real }
        let before = heldSeconds
        heldSeconds += real
        if before < 0.18 && heldSeconds >= 0.18 && focusWait <= 0 {
            focusing = true
            focusWait = 2.5
            reading.focused = true
        }
        guard focusing else { return real }
        let slow = max(0,min(heldSeconds,1.03)-max(before,0.18))
        return real - slow*0.5
    }
    func dashPath(_ direction: Point) -> [Point] {
        var end = hero, points = [Point]()
        for _ in 0..<10 {
            end = stepHero(end,direction.unit*(19.0/60))
            points.append(end)
        }
        return points
    }
    var charged = false
    private var practiceTimer = 0.8
    private var lessonStart = 0.0
    var lessonSeconds: Double { elapsed-lessonStart }
    var lesson: Int?
    static let lessons = [
        "Drag the pad toward the gold circle",
        "In reach! Tap Slash",
        "Tap Throw to hit the far dummy",
        "Hold Slash until it glows, then release",
        "Tap Throw. Your shadow will copy you",
        "Echo mastered! Slash when the star turns gold",
        "Tap Gale Step to try a timed power-up",
        "Open the map to find the gold lantern",
        "Reach the lantern. Try Guide or move yourself",
        "Dojo complete"
    ]
    func inspectedMap() {
        if lesson == 7 { advanceLesson(8) }
    }
    func beginLesson() {
        lesson = 0
        guards = [Guard(Point(x:6,y:15),.target,1)]
        route()
    }
    private func advanceLesson(_ step: Int) {
        lesson = step
        lessonStart = elapsed
        cue("kindle",hero)
    }
    private func breakReed(_ index: Int, cut: Bool = false) {
        let stem = bamboo.remove(at:index)
        cue(cut ? "cleave" : "impact",stem)
        guard cut else { return }
        reading.cuts = (reading.cuts ?? 0)+1
        for g in guards where !g.kind.boss && g.hp > 0 && (g.at-stem).length < (biome == .bamboo ? 4.5 : 3.2) && clear(stem,g.at) {
            g.wind = 0
            g.retreat = 0
            g.rest = max(biome == .bamboo ? 2.2 : 1.4,g.rest)
            g.flash = 0.17
        }
    }
    private func inArc(_ delta: Point, _ direction: Point) -> Bool {
        delta.length <= reach && (delta.length < 0.35 || delta.x*direction.x + delta.y*direction.y >= delta.length*0.34)
    }
    private func tickEcho(_ dt: Double) {
        guard var shadow = echo else { return }
        shadow.time -= dt
        if shadow.time > 0 { echo = shadow; return }
        echo = nil
        guard let move = shadow.attack else {
            if lesson == 4 { advanceLesson(3); announce("Dash again, then tap Throw") }
            return
        }
        if move == .star {
            shots.append(Shot(power:biome == .temple ? 2 : 1,echo:true,at:shadow.origin,velocity:shadow.direction*15,life:range/15,friendly:true))
        } else {
            for g in guards where g.hp > 0 && inArc(g.at-shadow.origin,shadow.direction) && clear(shadow.origin,g.at) {
                hit(g,biome == .temple ? 3 : 2)
            }
        }
        cue(move == .star ? "echoStar" : "echoSlash",shadow.origin)
        if lesson == 4 { advanceLesson(5) }
    }
    var damageTaken = 0
    static let goals = ["Land a dragged throw", "Clear without taking damage", "Land a slash and a dragged throw",
                        "Clear using only close attacks", "Dodge a marked area", "Hit the Warden with blade and star"]
    var mastered: Bool {
        guard victory, !dusk, reading.resumed != true, stage%3 == 2 else { return false }
        switch stage/3 {
        case 0: return reading.aimedHits > 0
        case 1: return damageTaken == 0
        case 2: return reading.contacts > 0 && reading.aimedHits > 0
        case 3: return reading.taps + reading.aimed == 0
        case 4: return reading.escapes > 0
        default: return reading.bossStar && reading.bossBlade
        }
    }
    struct Shot { var power = 1, launched = 0.0; var marked: Point?; var manual = false, echo = false, returned = false; var source: Guard? = nil; var at, velocity: Point; var life: Double; let friendly: Bool }
    enum Move { case slash, star, dash }
    let stage: Int, pace: Int, gift: Int
    let shrine: Point, maxLife: Int
    var hero: Point, facing = Point(x:1,y:0)
    var guards = [Guard](), shots = [Shot]()
    var movement = Point.zero, following = false
    var life: Int, immunity = 0.0, dash = 0.0, dashWait = 0.0, attackWait = 0.0
    var swing: Move = .slash, animation = 0.0, elapsed = 0.0, moving = false
    var victory = false
    var cue: (String, Point) -> Void = { _,_ in }
    private var source = -1
    private static let width = 64
    var floor = [Bool](repeating:false,count:4096)
    private var distance = [Int](repeating:9999,count:4096)
    private var parent = [Int](repeating:-1,count:4096)
    var path = [Point]()
    var objective: Guard?
    struct Checkpoint: Codable {
        let stage, index: Int
        let defeated: [Int]
    }
    let map: TrailMap
    var closed = [TrailMap.Gate]()
    var checkpoint: Checkpoint?
    var checkpointChanged: (Checkpoint) -> Void = { _ in }
    var down: Int { guards.reduce(0) { $0 + ($1.hp == 0 ? 1 : 0) } }
    var quota: Int { dusk ? guards.count : map.route_quotas?.values.max() ?? guards.count }
    var remaining: Int { max(quota-down,guards.contains { $0.hp > 0 && $0.kind.boss } ? 1 : 0) }
    private func barriers() {
        guard !dusk && lesson == nil && guards.count == map.enemies.count else { closed = []; return }
        let kills = down
        closed = map.gates.filter { gate in
            if let limit = map.route_quotas?[gate.key] { return kills < limit }
            return guards.indices.contains { guards[$0].hp > 0 && map.enemies[$0].group == gate.key }
        }
    }
    private func crosses(_ from: Point,_ to: Point) -> Bool {
        closed.contains { $0.blocks(from,to) }
    }
    private func refuge() {
        guard !dusk else { return }
        for (i,site) in map.checkpoints.enumerated() where i > (checkpoint?.index ?? -1) {
            guard (hero-site.point).length < 1.55 && !closed.contains(where:{ site.requires.contains($0.key) }) else { continue }
            let here = Checkpoint(stage:stage,index:i,defeated:guards.indices.filter { guards[$0].hp == 0 })
            checkpoint = here
            checkpointChanged(here)
            cue("kindle",hero)
            announce(site.name+" · Checkpoint")
        }
    }

    init(_ map: TrailMap, stage: Int, pace: Int, gift: Int, plan: Plan = .standard,
         ranks: [Int:Int] = [:], expedition: Bool = false, resume: Checkpoint? = nil, dusk: Bool = false,
         fighter: Fighter = .ink, skills: [Skill] = [], terrain: Biome? = nil) {
        biome = terrain ?? Biome.base(stage,dusk:dusk)
        reading.terrain = biome.rawValue
        self.dusk = dusk
        self.fighter = fighter
        self.skills = skills
        reading.fighter = fighter
        reading.skills = skills
        reading.dusk = dusk
        self.map = map
        self.ranks = ranks
        self.plan = plan
        let gust = map.biome_settings.wind
        climate = Point(x:gust.wind_direction[0],y:gust.wind_direction[1]).unit*(gust.wind_acceleration/44)
        reading.plan = plan
        reading.expedition = expedition
        fork = map.choices.first
        ward = gift == Boost.ward.rawValue
        reading.rules = 6
        reading.combatThrows = 0
        reading.combatCuts = 0
        reading.boost = gift >= 0 ? gift : nil
        reading.stage = stage
        reading.pace = pace
        self.stage = stage
        self.pace = pace
        self.gift = gift
        let start = Point(x:map.spawn[0],y:map.spawn[1])
        let end = Point(x:map.exit[0]+map.exit[2]/2,y:map.exit[1]+map.exit[3]/2)
        hero = dusk ? end : start
        shrine = dusk ? start : end
        maxLife = [8,5,3,2][pace] + (gift == 1 ? 2 : 0) + skills.filter { $0 == .heart }.count
        life = maxLife
        for r in map.floors {
            for y in r.y..<r.y+r.h {
                for x in r.x..<r.x+r.w { floor[y*64+x] = true }
            }
        }
        // Place the chapter guardian on the last approach, keeping the authored routes.
        for (i,spawn) in map.enemies.enumerated() {
            var kind: Role = [.sword,.ranged,.sword,.heavy][(i+stage)%4]
            let order = dusk ? map.enemies.count-1-i : i
            let opening = stage == 0 && !dusk
            let specialist = !opening && order%3 == 0
            if opening { kind = i == 0 ? .target : i == 1 ? .sword : .ranged }
            else if specialist {
                switch plan {
                case .iron,.pursuit: kind = .sword
                case .silk,.duel: kind = .ranged
                case .patience: kind = .heavy
                default: break
                }
            }
            if !opening && order%3 == 1 { kind = .ranged }
            if order == map.enemies.count-1, let boss = Self.boss(at:stage) { kind = boss }
            let health = kind.boss ? 10+stage/2+pace*3+(dusk ? 6 : 0)-(firstGuardian ? 2 : 0) :
                (kind == .heavy ? 5 : (kind == .target ? 1 : 2+pace))+(dusk ? 1 : 0)
            let guardNode = Guard(spawn.point,kind,health)
            if specialist && !kind.boss {
                guardNode.reflects = plan == .iron
                guardNode.runner = plan == .silk
                if guardNode.runner { guardNode.blocked = .slash }
            }
            guards.append(guardNode)
        }
        if stage > 0 || dusk {
            for wall in map.bamboo_walls.prefix(biome == .bamboo ? map.bamboo_walls.count : 1) {
                let start = Point(x:wall.start[0],y:wall.start[1])
                let end = Point(x:wall.end[0],y:wall.end[1])
                let count = max(1,Int(ceil((end-start).length)))
                for i in 0..<count {
                    let p = start+(end-start)*((Double(i)+0.5)/Double(count))
                    if open(p) { bamboo.append(p) }
                }
            }
        }
        if !dusk, let resume, resume.stage == stage, map.checkpoints.indices.contains(resume.index),
           resume.defeated.allSatisfy({ guards.indices.contains($0) }) {
            hero = map.checkpoints[resume.index].point
            for i in resume.defeated { guards[i].hp = 0 }
            checkpoint = resume
            reading.resumed = true
            announce("Resumed at "+map.checkpoints[resume.index].name)
        }
        route()
    }

    func cell(_ p: Point) -> Int { Int(p.y)*64+Int(p.x) }
    func center(_ i: Int) -> Point { Point(x:Double(i%64)+0.5,y:Double(i/64)+0.5) }
    func open(_ p: Point) -> Bool {
        p.x >= 0 && p.y >= 0 && p.x < 64 && p.y < 64 && floor[cell(p)]
    }
    func clear(_ a: Point,_ b: Point) -> Bool {
        if crosses(a,b) { return false }
        let n = max(1,Int(ceil((b-a).length*4)))
        for i in 1...n where !open(a+(b-a)*(Double(i)/Double(n))) { return false }
        return true
    }
    private func stepHero(_ at: Point, _ delta: Point) -> Point {
        let next = slide(at,delta)
        guard biome == .bamboo else { return next }
        for stem in bamboo where (stem-next).length < 0.49 && (stem-next).length < (stem-at).length {
            return at
        }
        return next
    }
    func slide(_ at: Point,_ delta: Point) -> Point {
        var p = at
        let horizontal = Point(x:p.x+delta.x,y:p.y)
        if open(horizontal) && !crosses(p,horizontal) { p = horizontal }
        let vertical = Point(x:p.x,y:p.y+delta.y)
        if open(vertical) && !crosses(p,vertical) { p = vertical }
        return p
    }
    // Rebuild only on crossing a tile. One flood serves both the guide and every pursuer.
    func route() {
        barriers()
        source = cell(hero)
        distance = [Int](repeating:9999,count:4096)
        distance[source] = 0
        var queue = [source], cursor = 0
        while cursor < queue.count {
            let i = queue[cursor]
            cursor += 1
            for j in [i-1,i+1,i-64,i+64] where floor[j] && distance[j] == 9999 && !crosses(center(i),center(j)) {
                distance[j] = distance[i]+1
                parent[j] = i
                queue.append(j)
            }
        }
        let enough = down >= quota
        objective = guards.filter{$0.hp > 0 && (!enough || $0.kind.boss)}.min{distance[cell($0.at)] < distance[cell($1.at)]}
        let goal = objective?.at ?? shrine
        path = [goal]
        var i = cell(goal)
        while i != source && distance[i] < 9999 {
            path.append(center(i))
            i = parent[i]
        }
        path.reverse()
    }
    var waypoint: Point {
        for p in path.prefix(4).reversed() where clear(hero,p) { return p }
        return center(source)
    }
    func hit(_ g: Guard, _ power: Int) {
        let transition = g.kind.boss && !g.secondPhase
        g.hp = max(0,g.hp-power)
        if transition && g.secondPhase && g.hp > 0 {
            switch g.kind {
            case .guardian: announce("Iron guard · Dodge then slash")
            case .duelist: announce("Double step · Move twice")
            case .keeper: announce("Roots · Slash to interrupt")
            case .warden: announce("Bells · Watch the hollow center")
            default: break
            }
            cue("kindle",g.at)
        }
        g.flash = 0.14
        cue(g.hp == 0 ? "impact" : "hit",g.at)
        if g.hp == 0 {
            g.wind = 0
            route()
        }
    }
    func hurt(by enemy: Role? = nil) {
        if immunity > 0 || dash > 0 { return }
        if ward {
            ward = false
            immunity = 0.75
            cue("parry",hero)
            return
        }
        life -= 1
        if life == 0 { reading.endedBy = enemy }
        damageTaken += 1
        immunity = [1.6,0.85,0.73,0.58][pace]
        cue("hurt",hero)
    }
    func act(_ move: Move, aim: Point? = nil, automatic: Bool = false) {
        guard life > 0, !victory else { return }
        if let step = lesson {
            guard ((step == 1 || step == 5) && move == .slash) || (step == 2 && move == .star)
                || (step == 3 && move == .dash) || (step == 4 && move == .star && echo?.attack == nil) else { return }
        }
        if move == .dash {
            guard dashWait <= 0 else { return }
            sprintDash = sprinting && !following
            dashHits.removeAll(keepingCapacity:true)
            reading.dashCount += 1
            let underThreat = guards.contains { g in
                let gap = (hero-g.aim).length
                return g.hp > 0 && g.wind > 0 && gap <= g.radius && (!g.ring || gap >= 1.7)
            } || shots.contains { shot in
                let delta = hero-shot.at
                return !shot.friendly && delta.length < 3 && delta.x*shot.velocity.x + delta.y*shot.velocity.y > 0
            }
            if underThreat { reading.dangerDashes = (reading.dangerDashes ?? 0)+1 }
            dash = 0.16
            dashWait = (gift == 2 ? 0.56 : 1-0.18*rank(.quick_charge)) * (1-0.1*Double(level(.step)))
            immunity = max(immunity,0.29)
            if let aim, aim.length > 0 { facing = aim.unit }
            else if movement.length > 0 { facing = movement.unit }
            animation = 0
            glide = .zero
            echo = Echo(origin:hero,time:(biome == .temple ? 5 : 3)+rank(.lingering_echo))
            if lesson == 3 { advanceLesson(4) }
            cue("dash",hero)
            return
        }
        // Keep one intentional attack through the short dash lockout.
        if dash > 0 && !automatic && followUp == nil {
            followUp = (move,aim)
            return
        }
        if move == .slash && !automatic && dash <= 0 && attackWait > 0 &&
            shots.contains(where:{ !$0.friendly && ($0.at-hero).length < 3.45 }) {
            deflect = max(deflect,0.32)
            cue("slash",hero)
            return
        }
        guard attackWait <= 0, dash <= 0 else { return }
        let near = guards.filter { $0.hp > 0 && visible($0) && ($0.at-hero).length < range && clear(hero,$0.at) }
        if move == .star {
            let solution = target(aim)
            facing = solution.direction
            reading.magnet = aimHelp
            if aim != nil && solution.lock != nil { reading.snaps = (reading.snaps ?? 0)+1 }
            pressure = max(-3,pressure-1)
        } else if let aim, aim.length > 0 {
            facing = aim.unit
        } else if let first = near.min(by:{($0.at-hero).length < ($1.at-hero).length}) {
            facing = (first.at-hero).unit
            if facing == .zero { facing = Point(x:1,y:0) }
        }
        if echo != nil && echo?.attack == nil {
            echo?.attack = move
            echo?.direction = facing
            echo?.time = 0.35
        }
        // Do not infer a preferred range from empty swings, target practice or throwing after the exit opens.
        if !automatic && near.contains(where:{ g in
            if g.kind == .target { return false }
            let v = g.at-hero
            return move == .slash ? inArc(v,facing) : v.length <= range && (v.x*facing.x+v.y*facing.y) > 0.85*v.length
        }) {
            lastEngagement = elapsed
            if move == .slash { reading.combatCuts? += 1 }
            else { reading.combatThrows? += 1 }
        }
        let flowing = burst == .flow && duration > 0 && previousMove != nil && previousMove != move && !automatic
        previousMove = move
        if !automatic {
            for g in near where g.wind > 0 && g.exposed && g.isolated && g.wind < g.warningLength-0.12 {
                let gap = (hero-g.aim).length
                if gap <= g.radius && (!g.ring || gap >= 1.7) && immunity <= 0 {
                    g.committed = true
                    vote(.pressure,true,"Attacked inside a live \(g.kind.title) warning.")
                }
            }
        }
        swing = move
        animation = 0.24
        if move == .slash {
            if !automatic {
                for g in near where g.kind == .ranged && g.retreat > 0 && !inArc(g.at-hero,facing) {
                    let offset = g.at-hero
                    if offset.length > reach && offset.length < 4.9 && offset.unit.x*facing.x+offset.unit.y*facing.y > 0.8 {
                        g.chased = true
                        if elapsed-g.lastChase > 0.85 { g.chaseErrors += 1 }
                        g.lastChase = elapsed
                        if g.chaseErrors == 2 { vote(.pursuit,false,"Repeated out-of-reach cuts as the same archer retreated.") }
                    }
                }
            }
            let struck = near.filter { inArc($0.at-hero,facing) && response($0,.slash,manual:!automatic,launched:elapsed) }
            for index in bamboo.indices.reversed() where inArc(bamboo[index]-hero,facing) && clear(hero,bamboo[index]) { breakReed(index,cut:true) }
            if automatic { reading.assisted = true }
            else {
                deflect = 0.32+rank(.parry)*0.1
                pressure = min(3,pressure+1)
                reading.slashes += 1
                if !struck.isEmpty { reading.contacts += 1 }
                if life*2 <= maxLife && immunity <= 0 && !ward && struck.contains(where:{
                    $0.kind != .target && ($0.at-hero).length <= 2.25
                }) {
                    vote(.pressure,true,"Landed a close attack at half health or less.")
                }
            }
            if struck.contains(where:{ $0.kind.boss }) { reading.bossBlade = true }
            attackWait = fighter == .ronin ? 0.21 : 0.32
            cue("slash",hero)
            if !automatic && !struck.isEmpty { cutNumber += 1 }
            let edge = !automatic && cutNumber%3 == 0 ? level(.edge) : 0
            let base = (fighter == .ronin ? 1 : 2)+(gift == 0 ? 1 : 0)
            for g in struck { hit(g,base+edge+Int(rank(.sharpening))+(flowing ? 2 : 0)) }
        } else {
            let tap = aim == nil && lesson == nil
            attackWait = (tap ? [0.5,0.56,0.61,0.65][pace] : 0.4)*(1-0.16*rank(.rapid_throw))
            if aim == nil { reading.taps += 1 } else { reading.aimed += 1 }
            shots.append(Shot(power:(gift == Boost.volley.rawValue ? 2 : 1)+(flowing ? 2 : 0),launched:elapsed,manual:aim != nil,at:hero,velocity:facing*15,life:(tap ? tapRange : range)/15,friendly:true))
            cue("throw",hero)
        }
        if burst == .frenzy && duration > 0 { attackWait *= 0.5 }
    }
    func strike(_ g: Guard) {
        g.striking = 0.18
        if g.kind == .ranged {
            shots.append(Shot(marked:g.isolated ? g.aim : nil,source:g,at:g.at,velocity:(g.aim-g.at).unit*[7,7,8,9][pace],life:1.4,friendly:false))
        } else {
            if g.kind == .duelist { g.at = g.aim }
            let d = (hero-g.aim).length
            let inside = d <= g.radius && (!g.ring || d >= 1.7)
            pressureResult(g,inside:inside)
            if g.exposed && immunity <= 0 && dash <= 0 && !(inside && ward) {
                if inside { reading.caught += 1 } else { reading.escapes += 1 }
            }
            if inside { hurt(by:g.kind) }
            cue("impact",g.aim)
        }
        g.cycle += 1
        g.rest = [1.55,1.05,0.64,0.48][pace] * (g.kind.boss && g.hp*2 <= g.maxHP ? 0.64 : 1)
        if firstGuardian && g.kind == .guardian { g.rest += 0.32 }
        if g.secondPhase && g.kind == .duelist && g.cycle%2 == 1 {
            g.rest = pace == 0 ? 0.68 : 0.32
        }
        if !g.kind.boss, let alert { g.rest *= alert ? 0.85 : 1.15 }
    }
    func tick(_ dt: Double, assist: Bool) {
        guard !victory, life > 0 else { return }
        elapsed += dt
        duration = max(0,duration-dt)
        if swordHeld && (lesson == nil || lesson == 3) {
            bladeSeconds += dt
            sprinting = bladeSeconds >= 0.65 && (aiming != nil || movement.length > 0)
            if sprinting { reading.sprinted = true }
        }
        tickEcho(dt)
        immunity -= dt
        deflect -= dt
        attackWait -= dt
        dashWait -= dt
        animation -= dt
        var direction = movement
        if following {
            usedGuide = true
            reading.assisted = true
            direction = (waypoint-hero).unit
            if let g = objective, (g.at-hero).length < 1.65 && clear(hero,g.at) { direction = .zero }
        }
        if sprinting && !following { direction = aiming ?? direction.unit }
        moving = direction.length > 0
        if dash > 0 {
            hero = stepHero(hero,facing*(19*dt))
            if sprintDash {
                for enemy in guards where enemy.hp > 0 && enemy.kind != .target {
                    guard (enemy.at-hero).length <= 0.8, clear(hero,enemy.at),
                          dashHits.insert(ObjectIdentifier(enemy)).inserted else { continue }
                    hit(enemy,1)
                }
            }
            dash -= dt
        } else {
            if moving && animation <= 0 { facing = direction.unit }
            if biome == .snow && !following {
                let turning = direction.x*glide.x + direction.y*glide.y < 0
                let traction = moving ? (turning ? 2.4 : 5.5) : 1.15
                glide = glide + (direction-glide)*min(1,dt*traction)
                if !moving && glide.length < 0.045 { glide = .zero }
                direction = glide
            }
            let speed = 5.6*(1+0.08*rank(.footwork))*(burst == .haste && duration > 0 ? 1.5 : 1.0)
            let stride = sprinting && !following ? 1.48+0.12*Double(level(.step)) : 1
            let footing: Double = biome == .marsh && !sprinting && !following ? 0.72 : 1
            let step = direction*(speed*stride*footing*dt)
            if following && biome == .bamboo, let i = bamboo.firstIndex(where:{ ($0-hero-step).length < 0.49 }) {
                breakReed(i,cut:true)
            }
            hero = stepHero(hero,step)
            if lesson == 0 && (hero-guards[0].at).length <= 2.15 { advanceLesson(1) }
            if lesson == 1 && guards[0].hp > 0 && (hero-guards[0].at).length > 2.25 { advanceLesson(0) }
        }
        if lesson != nil {
            // Keep the stationary targets in view, even after a dash away.
            hero = Point(x:max(1.5,min(10.5,hero.x)),y:max(12.5,min(17.5,hero.y)))
        }
        observeFork()
        if !map.checkpoints.isEmpty { refuge() }
        if cell(hero) != source { route() }
        if let action = followUp, dash <= 0, attackWait <= 0 {
            followUp = nil
            act(action.move,aim:action.aim)
        }
        if assist && lesson == nil && held == nil && aiming == nil && attackWait <= 0 && guards.contains(where:{$0.hp > 0 && ($0.at-hero).length <= 2.15 && clear(hero,$0.at)}) { act(.slash, automatic:true) }
        for g in guards where g.hp > 0 {
            g.flash -= dt
            g.striking -= dt
            g.shieldWait = max(0,g.shieldWait-dt)
            guard g.kind != .target else { continue }
            if g.wind > 0 {
                if g.isolated && g.exposed {
                    let offset = hero-g.aim
                    if offset.length > g.radius || (g.ring && offset.length < 1.7) { g.leftMark = true }
                    let away = offset.unit.x*direction.x+offset.unit.y*direction.y
                    if (g.ring ? -away : away) > 0.35 { g.withdrawal += dt }
                }
                g.wind -= dt
                if g.wind <= 0 { strike(g) }
                continue
            }
            if veiled { continue }
            g.rest -= dt
            let d = (hero-g.at).length
            guard d < 10, distance[cell(g.at)] <= 12 else { continue }
            // Commit to warnings. Only reposition during a free movement window.
            g.retreatWait -= dt
            if g.retreatWait <= 0 { g.chased = false }
            if g.kind == .ranged && (g.runner || pressure > 0) && !following && d < (g.runner ? 4.9 : 3.5) && g.rest <= 0.35 && g.retreatWait <= 0 {
                g.retreat = g.runner ? 0.54 : 0.44
                g.retreatWait = g.runner ? 2.4 : 3
                if g.runner && pressure > 0 { g.chased = true }
            }
            if g.retreat > 0 {
                g.retreat -= dt
                let old = cell(g.at)
                g.at = slide(g.at,(g.at-hero).unit*(dt*(g.runner ? 4.3 : 3.25)))
                if g === objective && old != cell(g.at) { route() }
                continue
            }
            let ranged = [.keeper,.duelist,.ranged].contains(g.kind)
            let reach = ranged ? 6.5 : g.radius*0.8
            if d <= reach && clear(g.at,hero) {
                if g.rest <= 0 {
                    g.aim = ranged ? hero : g.at
                    let gap = (hero-g.aim).length
                    g.exposed = gap <= g.radius && (!g.ring || gap >= 1.7) && immunity <= 0
                    g.wind = [0.97,0.73,0.49,0.39][pace] + (g.kind.boss ? 0.18 : 0)
                    if firstGuardian && g.kind == .guardian { g.wind += 0.18 }
                    if g.secondPhase && g.kind == .guardian {
                        g.aim = hero
                        g.exposed = immunity <= 0
                        g.wind += 0.14
                    }
                    if plan == .respite { g.wind += 0.32 }
                    g.warningLength = g.wind
                    g.leftMark = false
                    g.committed = false
                    g.withdrawal = 0
                    g.recoveryUntil = -1
                    g.isolated = g.kind != .ranged && !shots.contains { !$0.friendly }
                    for other in guards where other !== g && other.wind > 0 {
                        other.isolated = false
                        g.isolated = false
                    }
                    cue("warning",g.aim)
                }
            } else if g.rest <= 0.4 {
                let next = parent[cell(g.at)]
                let goal = clear(g.at,hero) || next < 0 ? hero : center(next)
                let speed = (dusk ? 0.32 : 0) + [1.38,1.85,2.56,2.94][pace] + (g.kind == .sword && (pressure <= -2 || plan == .pursuit) ? 0.55 : 0) + (g.kind.boss ? 0.65 : 0)
                let old = cell(g.at)
                g.at = slide(g.at,(goal-g.at).unit*(dt*speed))
                if g === objective && old != cell(g.at) { route() }
            }
        }
        if lesson == 5 {
            practiceTimer -= dt
            if practiceTimer <= 0 {
                let side = hero.x > 6 ? -1.0 : 1.0
                let start = hero+Point(x:side*3.9,y:0)
                shots.append(Shot(at:start,velocity:Point(x:-side*3.3,y:0),life:1.6,friendly:false))
                practiceTimer = 2
            }
        }
        for j in shots.indices.reversed() {
            shots[j].velocity = shots[j].velocity + wind*dt
            shots[j].at = shots[j].at + shots[j].velocity*dt
            shots[j].life -= dt
            let s = shots[j]
            if !open(s.at) || crosses(s.at-s.velocity*dt,s.at) || s.life <= 0 { shots.remove(at:j); continue }
            if let index = bamboo.firstIndex(where:{ ($0-s.at).length < 0.54 }) {
                if let mark = s.marked, !s.friendly, (hero-mark).length > 0.7 && (hero-s.at).length < 2.5 {
                    let behind = hero-bamboo[index]
                    let v = s.velocity.unit
                    let along = behind.x*v.x+behind.y*v.y
                    let initial = mark-bamboo[index]
                    if along > 0 && (behind-v*along).length < 0.55 && initial.x*v.x+initial.y*v.y < -0.4 {
                        vote(.cover,true,"Moved behind bamboo as an archer fired.")
                    }
                }
                breakReed(index)
                shots.remove(at:j)
                continue
            }
            if s.friendly {
                if let g = guards.first(where:{$0.hp > 0 && ($0.at-s.at).length < 0.78}) {
                    if !response(g,.star,manual:!s.echo && !s.returned,launched:s.launched) {
                        if g.reflects {
                            let back = (hero-s.at).unit
                            shots[j] = Shot(marked:hero,source:g,at:s.at,velocity:back*6,life:2,friendly:false)
                        } else { shots.remove(at:j) }
                        continue
                    }
                    if g.kind != .guardian || (g.rest > 0.4 && g.cycle > 0) {
                        if !s.echo && !s.returned {
                            if s.manual { reading.aimedHits += 1 } else { reading.tapHits += 1 }
                            if g.kind.boss { reading.bossStar = true }
                        }
                        hit(g,s.returned ? 2 : s.power)
                    }
                    else {
                        if !s.echo && !s.returned {
                            if elapsed-g.lastIron >= 0.85 { g.ironErrors += 1 }
                            g.lastIron = elapsed
                            if g.ironErrors == 2 { vote(.shield,false,"Started another volley into the Guardian’s raised shield.") }
                            g.ironMiss = true
                            announce("Shield · Slash or wait for the slam")
                        }
                        cue("parry",g.at)
                    }
                    shots.remove(at:j)
                }
            } else if deflect > 0 && (hero-s.at).length < 1.95 && clear(hero,s.at) {
                let back = s.source.map { ($0.at-s.at).unit } ?? s.velocity.unit * -1
                shots[j] = Shot(returned:true,at:s.at,velocity:back*18,life:0.85,friendly:true)
                s.source?.missedReturns = 0
                immunity = max(immunity,0.12)
                attackWait = min(attackWait,0.09)
                reading.deflections = (reading.deflections ?? 0)+1
                vote(.parry,true,"Deflected an incoming star with Slash.")
                cue("return",s.at)
                if lesson == 5 { advanceLesson(6) }
            } else if (hero-s.at).length < 0.55 {
                if lesson == nil {
                    if let attacker = s.source, s.marked != nil && !ward && immunity <= 0 && dash <= 0 &&
                        (deflect > -0.35 || elapsed-lastEngagement < 1.1) && deflect <= 0 && !shots.contains(where:{ !$0.friendly && ($0.at-s.at).length > 0.01 && ($0.at-hero).length < 3 }) {
                        attacker.missedReturns += 1
                        reading.failedCounters = (reading.failedCounters ?? 0)+1
                        if attacker.missedReturns >= 2 {
                            vote(.parry,false,"Twice took a clear shot from the same guard while attacking or parrying early.")
                            attacker.missedReturns = 0
                        }
                    }
                    hurt(by:s.source?.kind)
                }
                shots.remove(at:j)
            }
        }
        if let step = lesson {
            if step == 1 && remaining == 0 {
                guards[0] = Guard(Point(x:8,y:15),.target,1)
                attackWait = 0 // The next drill accepts Throw as soon as the prompt appears.
                advanceLesson(2)
                route()
            } else if step == 2 && remaining == 0 {
                advanceLesson(3)
            } else if step == 8 && (hero-shrine).length < 1 {
                following = false
                advanceLesson(9)
            }
            return
        }
        if life > 0 && objective == nil && (hero-shrine).length < 1 {
            victory = true
            reading.won = true
            cue("shrine",shrine)
        }
    }
}

// One checkpoint for progression, the pending chest and the optional journal.
struct StorySave: Codable {
    var lit = 0, gift = -1, ink = -1
    var recording = true
    // Optional additions decode old checkpoints without inventing past behavior.
    var returnCount: Int?, chestSteps: [Int:Int]?, dojo: [Trail.Skill]?
    // Old saves have a random chest index, or no index if they predate the draw.
    var recruitAt: Int? = 9
    var recruited: Bool? = false
    var introductions: Set<String>?
    var seenBiomes: Set<Trail.Biome>?
    private mutating func drawRonin(_ roll: Int) {
        if !hasRonin && (0..<10).contains(roll) { recruited = true }
    }
    var selectedFighter: Trail.Fighter?
    var forecast: Trail.Biome?
    func terrain(_ stage: Int, dusk: Bool) -> Trail.Biome {
        if stage == nextLevel && dusk == (lit == 18) && !storyComplete, let forecast { return forecast }
        return .base(stage,dusk:dusk)
    }
    var road: Int { returnCount ?? 0 }
    var skills: [Trail.Skill] { dojo ?? [] }
    var fighter: Trail.Fighter { hasRonin ? (selectedFighter ?? .ink) : .ink }
    var hasRonin: Bool {
        if recruited == true || (recruited == nil && lit >= 9) { return true }
        let old = recruitAt ?? 3
        return old <= 3 && (lit > old || (lit == old && (gift >= 0 || reveal >= 2)))
    }
    var nextLevel: Int { lit < 18 ? lit : min(17,road) }
    var storyComplete: Bool { lit == 18 && road == 18 }
    var pendingChest: Bool { (1..<18).contains(lit) && gift == -1 }
    var reveal: Int { chestSteps?[lit] ?? 0 }
    var trainingPoints: Int {
        let extra = (1..<18).filter { $0%3 == 0 && ($0 < lit || ($0 == lit && (gift >= 0 || reveal >= 2))) }.count
        return lit+road+extra+(matchCoins ?? 0)-skills.count*5-Trail.Skill.allCases.filter { rank($0) == 2 }.count*2
    }
    func rank(_ skill: Trail.Skill) -> Int { skills.filter { $0 == skill }.count }
    func cost(_ skill: Trail.Skill) -> Int { 5+rank(skill)*2 }
    mutating func crack() -> Bool {
        guard pendingChest, reveal < 2 else { return false }
        if !hasRonin { recruitAt = 9 }
        if chestSteps == nil { chestSteps = [:] }
        let next = reveal+1
        chestSteps?[lit] = next
        return true
    }
    mutating func learn(_ skill: Trail.Skill) -> Bool {
        guard rank(skill) < 2, trainingPoints >= cost(skill) else { return false }
        if dojo == nil { dojo = [] }
        dojo?.append(skill)
        if recording {
            let sign = skill == .edge
            let evidence: [Trail.Vote] = skill == .step ? [] : [Trail.Vote(.risk,sign,skill.title+(sign ? " invests in attack." : " invests in protection."))]
            ledger.apply(max(0,lit+road-1),title:"Upgrade · "+skill.title,votes:evidence,
                         note:skill == .step ? "Mobility supports both approaches." : "Long-term training choice.",skill:skill)
        }
        return true
    }
    struct Report: Encodable {
        let format = "shroud-native-6"
        let consent = "Adult voluntary sharing for gameplay analysis and future gameplay model training"
        let report: UUID
        let rows: [Trail.Reading]
        let history: [Trail.Change]
        let decisions: [Int:Trail.Boost]
        let training: [Int:[Trail.Skill]]
    }
    func report() throws -> Data {
        let export = Report(report:UUID(),rows:rows.filter { $0.rules == 6 },history:ledger.history,
                            decisions:ledger.chests,training:ledger.training ?? [:])
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted,.sortedKeys]
        return try encoder.encode(export)
    }
    var seals = Set<Int>(), flawless = Set<Int>()
    var ranks = [Int:Int]()
    var picks = [Int:Bool]()
    var rows = [Trail.Reading]()
    var ledger = Trail.Ledger()
    var plan = Trail.Plan.standard, reason = "", losses = 0
    var checkpoint: Trail.Checkpoint?
    var voyages = 0, leg = 0, route = [Int]()
    var opened = 0, wear = [Int:Int]()
    // Older versions unlocked the first N dyes in order.
    var drops: [Int]?
    var collection: [Int] { drops ?? Array(0..<opened) }
    static let slots = ["Outfit","Mask","Blade","Star","Trail"]
    static let pigments = ["Crimson","Iris","Frost"]
    static func name(_ index: Int) -> String { pigments[index/5]+" "+slots[index%5] }
    var chapters: Int { lit/3 }
    var perfectBosses: Int { flawless.filter { $0%3 == 2 }.count }
    var matchCoins: Int?
    var coinPieces: Int?
    var rareFinds: Int?
    var credits: Int { min(15,chapters+perfectBosses+voyages/3+(rareFinds ?? 0)) }

    struct MatchPrize {
        let coin: Bool
        let rare: Int?
    }

    // Award before showing the summary. Closing or revisiting the screen never rolls twice.
    mutating func finishMatch(_ row: Trail.Reading, mastered: Bool, session: UUID,
                              roll: Int = Int.random(in:0..<100), roninRoll: Int = Int.random(in:0..<100)) -> MatchPrize? {
        guard row.rules == 6, (0..<18).contains(row.stage) else { return nil }
        drawRonin(roninRoll)
        let before = lit+road
        record(row,mastered:mastered,session:session)
        // The match chest already opened. Continue directly to the persistent power choice.
        if lit+road > before && pendingChest {
            if chestSteps == nil { chestSteps = [:] }
            chestSteps?[lit] = 2
        }
        if !row.won { coinPieces = (coinPieces ?? 0)+1 }
        let earned = row.won || coinPieces == 3
        if earned && before == lit+road { matchCoins = min(1_000_000,(matchCoins ?? 0)+1) }
        if coinPieces == 3 { coinPieces = 0 }
        let chance = row.won ? 12 : 3
        if roll < chance, let item = (10..<15).filter({ !collection.contains($0) }).randomElement() {
            rareFinds = (rareFinds ?? 0)+1
            drops = collection+[item]
            opened += 1
            return MatchPrize(coin:earned,rare:item)
        }
        return MatchPrize(coin:earned,rare:nil)
    }
    var pending: Int { credits-opened }
    var nextCache: String {
        let used = opened-(rareFinds ?? 0)
        if used < chapters { return "Wanderer" }
        if used < chapters+perfectBosses { return "Shrine" }
        return "Spirit"
    }
    mutating func open(roninRoll: Int = Int.random(in:0..<100)) -> Int? {
        guard pending > 0, (0..<15).contains(opened) else { return nil }
        let owned = collection
        let available = (0..<15).filter { !owned.contains($0) }
        let standard = available.filter { $0 < 10 }
        guard let item = (standard.isEmpty ? available : standard).randomElement() else { return nil }
        drawRonin(roninRoll)
        drops = owned+[item]
        opened += 1
        return item
    }
    // Column zero represents the original look, even before the first chest.
    static func look(slot: Int, column: Int) -> Int? {
        guard slots.indices.contains(slot), (1...pigments.count).contains(column) else { return nil }
        return (column-1)*slots.count+slot
    }
    func wornColumn(_ slot: Int) -> Int { wear[slot].map { $0/5+1 } ?? 0 }
    mutating func dress(slot: Int, column: Int) {
        guard Self.slots.indices.contains(slot), (0...Self.pigments.count).contains(column) else { return }
        let item = Self.look(slot:slot,column:column)
        if let item, !collection.contains(item) { return }
        wear[slot] = item
        if slot == 4 { ink = -1 }
    }
    mutating func toggle(_ item: Int) {
        guard collection.contains(item) else { return }
        let slot = item%5
        dress(slot:slot,column:wear[slot] == item ? 0 : item/5+1)
    }
    mutating func beginRoute() {
        guard lit >= 3, route.isEmpty else { return }
        // Freeze a seeded set of distinct, already lit maps until all three are complete.
        var pool = Array(0..<lit)
        var seed = UInt64(voyages+1)
        for _ in 0..<3 {
            seed = seed &* 6364136223846793005 &+ 1442695040888963407
            route.append(pool.remove(at:Int((seed >> 32)%UInt64(pool.count))))
        }
        leg = 0
    }
    var routePlan: Trail.Plan { [.iron,.silk,.patience,.pursuit,.duel][(voyages+leg)%5] }
    var routeGift: Trail.Boost { [.smoke_veil,.haste,.flow,.frenzy][(voyages+leg)%4] }
    mutating func finishLeg(_ level: Int) {
        guard route.indices.contains(leg), route[leg] == level else { return }
        leg += 1
        if leg == 3 {
            leg = 0
            voyages += 1
            route = []
        }
    }
    mutating func claim(_ item: Trail.Boost) -> Bool {
        guard pendingChest, reveal == 2, Trail.Boost.pair(for:lit).contains(item) else { return false }
        gift = item.rawValue
        if item.technique { ranks[gift] = min(2,(ranks[gift] ?? 0)+1) }
        if recording {
            picks[lit] = item.aggressive
            ledger.claim(item,for:lit)
        }
        return true
    }
    mutating func record(_ result: Trail.Reading, mastered: Bool, session: UUID? = nil) {
        var row = result
        guard (0..<18).contains(row.stage), row.rules == 6 else { return }
        let expedition = row.expedition == true
        let returning = row.dusk == true
        let advancing = !expedition && (returning ? lit == 18 && row.stage == road : row.stage == lit)
        let title = (expedition ? "Expedition" : returning ? "Nightfall" : advancing ? "Story" : "Replay") + (row.won ? " · Clear" : " · Defeat")
        if recording {
            row.attemptID = UUID()
            row.sessionID = session
            rows = Array((rows+[row]).suffix(60))
            let pace = Trail.difficulties[row.pace]
            var note = (row.fighter ?? .ink).rawValue+" · "+pace + (row.assisted ? " · Assisted combat excluded." : " · Manual")
            if let item = row.boost.flatMap(Trail.Boost.init(rawValue:)) {
                note += " · "+item.title+(item.burst && row.burstUsed == true ? " activated" : "")
            }
            if row.resumed == true { note += " · From refuge" }
            if let end = row.endedBy { note += " · "+end.title }
            ledger.apply(row.stage+(returning ? 18 : 0),title:title,votes:row.evidence ?? [],note:note)
        }
        if row.won {
            if advancing && !hasRonin { recruitAt = 9 }
            if !returning && row.damage == 0 && row.resumed != true { flawless.insert(row.stage) }
            if !returning && mastered && seals.insert(row.stage/3).inserted {
                ink = row.stage/3
                wear[4] = nil
            }
            if expedition { finishLeg(row.stage) }
            if advancing {
                checkpoint = nil
                forecast = Trail.Biome.response(to:row)
                if returning { returnCount = road+1 } else { lit += 1 }
                gift = -1
                losses = 0
                (plan,reason) = Trail.Plan.choose(row,ledger:recording ? ledger : Trail.Ledger())
                if !recording { reason = "" }
                if lit == 18 { ranks = [:] }
            }
        } else if advancing {
            losses = min(2,losses+1)
            if losses == 2 {
                plan = .respite
                reason = "Regroup after two defeats."
            }
        }
    }
    mutating func erase() {
        rows = []
        picks = [:]
        ledger = Trail.Ledger()
        if checkpoint == nil { forecast = nil }
        plan = .standard
        reason = ""
        losses = 0
    }
    static let key = "story.checkpoint5"
    static let backup = "story.previous5"
    static let legacy = ["story.journal1","story.picks","story.record","story.ink","story.seals","trail1.lit","trail1.gift"]
    static func slotKey(_ key: String, _ slot: Int) -> String {
        slot == 0 ? key : key+".player.\(slot)"
    }
    func write(_ defaults: UserDefaults, purge: Bool = false, slot: Int = 0) {
        let key = Self.slotKey(Self.key,slot), backup = Self.slotKey(Self.backup,slot)
        guard let data = try? JSONEncoder().encode(self) else { return }
        if !purge, let old = defaults.data(forKey:key), Self.decode(old) != nil {
            defaults.set(old,forKey:backup)
        } else { defaults.set(data,forKey:backup) }
        defaults.set(data,forKey:key)
        if slot == 0 { for oldKey in Self.legacy { defaults.removeObject(forKey:oldKey) } }
    }
    static func decode(_ data: Data) -> StorySave? {
        guard var s = try? JSONDecoder().decode(Self.self,from:data),
              (0...18).contains(s.road), s.road == 0 || s.lit == 18,
              s.skills.count <= 6, Trail.Skill.allCases.allSatisfy({ s.rank($0) <= 2 }),
              (s.recruitAt == 9 || (1...3).contains(s.recruitAt ?? 3)), (0...2).contains(s.reveal),
              (0...18).contains(s.lit), s.gift == -1 || Trail.Boost(rawValue:s.gift) != nil,
              s.ink == -1 || s.seals.contains(s.ink), s.seals.allSatisfy({ (0..<6).contains($0) }),
              s.flawless.allSatisfy({ (0..<18).contains($0) }), (0...1_000_000).contains(s.voyages),
              (0...5).contains(s.rareFinds ?? 0), (0...2).contains(s.coinPieces ?? 0),
              (0...1_000_000).contains(s.matchCoins ?? 0),
              (0...s.credits).contains(s.opened), s.collection.count == s.opened,
              Set(s.collection).count == s.opened, s.collection.allSatisfy({ (0..<15).contains($0) }),
              s.wear.allSatisfy({ s.collection.contains($1) && $0 == $1%5 }),
              s.route.isEmpty ? s.leg == 0 : s.route.count == 3 && s.route.indices.contains(s.leg) && s.route.allSatisfy({ (0..<s.lit).contains($0) }),
              s.ranks.allSatisfy({ Trail.Boost(rawValue:$0)?.technique == true && (1...2).contains($1) }),
              s.ledger.combat.values.allSatisfy({ $0.values.allSatisfy { (0...100).contains($0.plus) && (0...100).contains($0.minus) } }),
              s.rows.allSatisfy({ (0..<18).contains($0.stage) && Trail.difficulties.indices.contains($0.pace) }),
              s.rows.count <= 60, s.ledger.history.count <= 60 else { return nil }
        if s.recruited == nil {
            s.recruited = s.hasRonin
            s.recruitAt = 9
        }
        return s
    }
    static func load(_ defaults: UserDefaults, slot: Int = 0) -> StorySave {
        for key in [key,backup] {
            if let data = defaults.data(forKey:slotKey(key,slot)), let save = decode(data) { return save }
        }
        var s = StorySave()
        guard slot == 0 else { return s }
        s.recording = defaults.object(forKey:"story.record") as? Bool ?? true
        s.lit = min(18,max(0,defaults.integer(forKey:"trail1.lit")))
        if s.lit >= 3 { s.recruitAt = 3 }
        let id = defaults.integer(forKey:"trail1.gift")
        if (1...5).contains(id) && (1..<18).contains(s.lit) { s.gift = id-1 }
        s.seals = Set((defaults.array(forKey:"story.seals") as? [Int] ?? []).filter { (0..<6).contains($0) })
        let ink = defaults.integer(forKey:"story.ink")
        if (1...6).contains(ink), s.seals.contains(ink-1) { s.ink = ink-1 }
        if let data = defaults.data(forKey:"story.journal1"), let rows = try? JSONDecoder().decode([Trail.Reading].self,from:data) {
            s.rows = Array(rows.filter { (0..<18).contains($0.stage) && Trail.difficulties.indices.contains($0.pace) }.suffix(60))
        }
        if let data = defaults.data(forKey:"story.picks"), let old = try? JSONDecoder().decode([Int:Bool].self,from:data) {
            s.picks = old.filter { (1..<18).contains($0.key) }
        }
        return s
    }
}
