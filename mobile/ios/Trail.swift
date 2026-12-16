import Foundation

// Native story rules 4. Coordinates are level tiles with y increasing south.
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
        let point: Point
        init(from decoder: Decoder) throws {
            var row = try decoder.unkeyedContainer()
            _ = try row.decode(String.self)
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
    let choices: [Fork]
    let bamboo_walls: [Wall]
    let name: String
    let spawn, exit: [Double]
    let floors: [Floor]
    let enemies: [Spawn]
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
        var advice: String {
            switch self {
            case .ranged: return "Tap Slash as a star reaches you to send it back."
            case .heavy: return "Step outside the wide circle, then close in after the slam."
            case .guardian: return "Dodge the slam. His shield drops during recovery."
            case .duelist: return "Move after she marks your position. Cut when she lands."
            case .keeper: return "Keep moving sideways until the roots strike, then throw."
            case .warden: return "Stand in the hollow center of a ring. Leave solid circles."
            default: return "Back out of the circle and strike during recovery."
            }
        }
    }
    final class Guard {
        let kind: Role, maxHP: Int
        var retreat = 0.0, retreatWait = 0.0
        var exposed = false
        var at: Point, aim = Point.zero
        var hp: Int, cycle = 0
        var rest = 0.35, wind = 0.0, flash = 0.0
        init(_ p: Point, _ role: Role, _ life: Int) {
            at = p
            kind = role
            maxHP = life
            hp = life
        }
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
            for row in rows where (row.rules == 3 || row.rules == 4) && (0..<18).contains(row.stage) {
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
        return rows.filter { $0.rules == last.rules && $0.stage == last.stage && $0.pace == last.pace && $0.assisted == last.assisted }
            .suffix(5).filter { !$0.won && $0.endedBy == role }.count
    }
    enum Boost: Int {
        case blade, hearts, swift, volley, ward
        static func pair(for stage: Int) -> [Boost] { stage.isMultiple(of:2) ? [.ward,.volley] : [.hearts,.blade] }
        var aggressive: Bool { self == .blade || self == .volley }
        var title: String { ["Keen blade","Extra hearts","Swift dash","Twin spark","Spirit ward"][rawValue] }
        var detail: String { ["+1 slash damage","+2 hearts","Faster dash","+1 star damage","Block the first hit"][rawValue] }
        var icon: String { ["flame.fill","heart.fill","wind","sparkles","shield.fill"][rawValue] }
    }
    var reading = Reading()
    let fork: TrailMap.Fork?
    var branch: Int?
    var ward = false
    var aimHelp = true
    private var deflect = 0.0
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
    func target(_ aim: Point?) -> (direction: Point, lock: Point?) {
        let raw = aim?.unit ?? facing
        guard aim == nil || aimHelp else { return (raw,nil) }
        var cover: (distance:Double, direction:Point)?
        var best = Double.infinity, result = (raw,Optional<Point>.none)
        for g in guards where g.hp > 0 && visible(g) {
            let delta = g.at-hero, d = delta.length
            guard d < 9.9, d > 0.01 else { continue }
            let cosine = raw.x*delta.x/d + raw.y*delta.y/d
            guard aim == nil || cosine >= 0.90 else { continue }
            let rank = aim == nil ? d : (1-cosine)*50+d*0.12
            guard rank < best && clear(hero,g.at) else { continue }
            let t = d/15
            let v = (delta-wind*(0.5*t*t)).unit
            // A blocked throw should point at cover, never promise a hit behind it.
            if bamboo.contains(where:{ stem in
                let u = stem-hero, along = u.x*v.x+u.y*v.y
                return along >= 0 && along < d && (u-v*along-wind*(0.5*along*along/225)).length < 0.54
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
    enum Biome: Int, CaseIterable {
        case garden, wind, marsh, bamboo, snow, temple
        var name: String { ["Courtyard","Crosswind","Reed mist","Bamboo grove","Glacial pass","Echo temple"][rawValue] }
        var tip: String {
            ["Clear the guards and light the lantern.",
             "The rooftop wind bends every throw south.",
             "Mist conceals distant guards. Close the gap to reveal them.",
             "Cut bamboo to stun nearby guards. It also shields you from shots.",
             "Ice carries you forward. Brake early or dash to turn.",
             "The bells sustain your shadow for five seconds."][rawValue]
        }
    }
    var biome: Biome { Biome(rawValue:stage/3) ?? .garden }
    var wind: Point { biome == .wind ? Point(x:0,y:5) : .zero }
    private var glide = Point.zero
    var bamboo = [Point]()
    func visible(_ g: Guard) -> Bool {
        biome != .marsh || (hero-g.at).length <= 7.5 || g.wind > 0 || g.flash > 0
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
            end = slide(end,direction.unit*(19.0/60))
            points.append(end)
        }
        return points
    }
    var charged = false
    private var practiceTimer = 0.8
    var lesson: Int?
    static let lessons = ["Drag the pad to move toward the dummy", "In reach! Tap Slash to hit the dummy",
                          "Tap Throw or drag and release to hit the far dummy",
                          "Hold Slash until it glows, then release to dash",
                          "Tap Throw now. Your shadow will copy you.",
                          "Echo mastered! Bonus · Tap Slash as the orange star reaches you.",
                          "Deflected! You can send an archer’s star back."]
    func beginLesson() {
        lesson = 0
        guards = [Guard(Point(x:6,y:15),.target,1)]
        route()
    }
    private func advanceLesson(_ step: Int) {
        lesson = step
        cue("kindle",hero)
    }
    private func breakReed(_ index: Int, cut: Bool = false) {
        let stem = bamboo.remove(at:index)
        cue(cut ? "cleave" : "impact",stem)
        guard cut else { return }
        reading.cuts = (reading.cuts ?? 0)+1
        for g in guards where !g.kind.boss && g.hp > 0 && (g.at-stem).length < 3.2 && clear(stem,g.at) {
            g.wind = 0
            g.retreat = 0
            g.rest = max(1.4,g.rest)
            g.flash = 0.17
        }
    }
    private func inArc(_ delta: Point, _ direction: Point) -> Bool {
        delta.length <= 2.25 && (delta.length < 0.35 || delta.x*direction.x + delta.y*direction.y >= delta.length*0.34)
    }
    private func tickEcho(_ dt: Double) {
        guard var shadow = echo else { return }
        shadow.time -= dt
        if shadow.time > 0 { echo = shadow; return }
        echo = nil
        guard let move = shadow.attack else {
            if lesson == 4 { advanceLesson(3) }
            return
        }
        if move == .star {
            shots.append(Shot(echo:true,at:shadow.origin,velocity:shadow.direction*15,life:0.66,friendly:true))
        } else {
            for g in guards where g.hp > 0 && inArc(g.at-shadow.origin,shadow.direction) && clear(shadow.origin,g.at) {
                hit(g,2)
            }
        }
        cue(move == .star ? "echoStar" : "echoSlash",shadow.origin)
        if lesson == 4 { advanceLesson(5) }
    }
    var damageTaken = 0
    static let goals = ["Land a dragged throw", "Clear without taking damage", "Land a slash and a dragged throw",
                        "Clear using only close attacks", "Dodge a marked area", "Hit the Warden with blade and star"]
    var mastered: Bool {
        guard victory, stage%3 == 2 else { return false }
        switch stage/3 {
        case 0: return reading.aimedHits > 0
        case 1: return damageTaken == 0
        case 2: return reading.contacts > 0 && reading.aimedHits > 0
        case 3: return reading.taps + reading.aimed == 0
        case 4: return reading.escapes > 0
        default: return reading.bossStar && reading.bossBlade
        }
    }
    struct Shot { var manual = false, echo = false, returned = false; var source: Guard? = nil; var at, velocity: Point; var life: Double; let friendly: Bool }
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
    var remaining: Int { guards.reduce(0) { $0 + ($1.hp > 0 ? 1 : 0) } }

    init(_ map: TrailMap, stage: Int, pace: Int, gift: Int) {
        fork = map.choices.first
        ward = gift == Boost.ward.rawValue
        reading.rules = 4
        reading.boost = gift >= 0 ? gift : nil
        reading.stage = stage
        reading.pace = pace
        self.stage = stage
        self.pace = pace
        self.gift = gift
        hero = Point(x:map.spawn[0],y:map.spawn[1])
        shrine = Point(x:map.exit[0]+map.exit[2]/2,y:map.exit[1]+map.exit[3]/2)
        maxLife = [8,5,3][pace] + (gift == 1 ? 2 : 0)
        life = maxLife
        for r in map.floors {
            for y in r.y..<r.y+r.h {
                for x in r.x..<r.x+r.w { floor[y*64+x] = true }
            }
        }
        // Place the chapter guardian on the last approach, keeping the authored routes.
        let bosses: [Role] = [.guardian,.duelist,.keeper,.guardian,.duelist,.warden]
        for (i,spawn) in map.enemies.enumerated() {
            var kind: Role = [.sword,.ranged,.sword,.heavy][(i+stage)%4]
            if stage == 0 { kind = i == 1 ? .sword : .target }
            if stage%3 == 2 && i == map.enemies.count-1 { kind = bosses[stage/3] }
            let health = kind.boss ? 10+stage/2+pace*3 : (kind == .heavy ? 5 : (kind == .target ? 1 : 2+pace))
            guards.append(Guard(spawn.point,kind,health))
        }
        if stage > 0 {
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
        route()
    }

    func cell(_ p: Point) -> Int { Int(p.y)*64+Int(p.x) }
    func center(_ i: Int) -> Point { Point(x:Double(i%64)+0.5,y:Double(i/64)+0.5) }
    func open(_ p: Point) -> Bool {
        p.x >= 0 && p.y >= 0 && p.x < 64 && p.y < 64 && floor[cell(p)]
    }
    func clear(_ a: Point,_ b: Point) -> Bool {
        let n = max(1,Int(ceil((b-a).length*4)))
        for i in 1...n where !open(a+(b-a)*(Double(i)/Double(n))) { return false }
        return true
    }
    func slide(_ at: Point,_ delta: Point) -> Point {
        var p = at
        if open(Point(x:p.x+delta.x,y:p.y)) { p.x += delta.x }
        if open(Point(x:p.x,y:p.y+delta.y)) { p.y += delta.y }
        return p
    }
    // Rebuild only on crossing a tile. One flood serves both the guide and every pursuer.
    func route() {
        source = cell(hero)
        distance = [Int](repeating:9999,count:4096)
        distance[source] = 0
        var queue = [source], cursor = 0
        while cursor < queue.count {
            let i = queue[cursor]
            cursor += 1
            for j in [i-1,i+1,i-64,i+64] where floor[j] && distance[j] == 9999 {
                distance[j] = distance[i]+1
                parent[j] = i
                queue.append(j)
            }
        }
        objective = guards.filter{$0.hp > 0}.min{distance[cell($0.at)] < distance[cell($1.at)]}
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
        g.hp = max(0,g.hp-power)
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
        immunity = pace == 0 ? 1.6 : 0.85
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
            reading.dashCount += 1
            dash = 0.16
            dashWait = gift == 2 ? 0.56 : 1
            immunity = max(immunity,0.29)
            if let aim, aim.length > 0 { facing = aim.unit }
            else if movement.length > 0 { facing = movement.unit }
            animation = 0
            glide = .zero
            echo = Echo(origin:hero,time:biome == .temple ? 5 : 3)
            if lesson == 3 { advanceLesson(4) }
            cue("dash",hero)
            return
        }
        // Keep one intentional attack through the short dash lockout.
        if dash > 0 && !automatic && followUp == nil {
            followUp = (move,aim)
            return
        }
        guard attackWait <= 0, dash <= 0 else { return }
        let near = guards.filter { $0.hp > 0 && visible($0) && ($0.at-hero).length < 10 && clear(hero,$0.at) }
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
        swing = move
        animation = 0.24
        if move == .slash {
            let struck = near.filter { inArc($0.at-hero,facing) }
            for index in bamboo.indices.reversed() where inArc(bamboo[index]-hero,facing) && clear(hero,bamboo[index]) { breakReed(index,cut:true) }
            if automatic { reading.assisted = true }
            else {
                deflect = 0.25
                pressure = min(3,pressure+1)
                reading.slashes += 1
                if !struck.isEmpty { reading.contacts += 1 }
            }
            if struck.contains(where:{ $0.kind.boss }) { reading.bossBlade = true }
            attackWait = 0.32
            cue("slash",hero)
            for g in struck { hit(g,gift == 0 ? 3 : 2) }
        } else {
            attackWait = 0.4
            if aim == nil { reading.taps += 1 } else { reading.aimed += 1 }
            shots.append(Shot(manual:aim != nil,at:hero,velocity:facing*15,life:0.66,friendly:true))
            cue("throw",hero)
        }
    }
    func strike(_ g: Guard) {
        if g.kind == .ranged {
            shots.append(Shot(source:g,at:g.at,velocity:(g.aim-g.at).unit*7,life:1.4,friendly:false))
        } else {
            if g.kind == .duelist { g.at = g.aim }
            let d = (hero-g.aim).length
            let inside = d <= g.radius && (!g.ring || d >= 1.7)
            if g.exposed && immunity <= 0 && dash <= 0 {
                if inside { reading.caught += 1 } else { reading.escapes += 1 }
            }
            if inside { hurt(by:g.kind) }
            cue("impact",g.aim)
        }
        g.cycle += 1
        g.rest = [1.55,1.05,0.74][pace] * (g.kind.boss && g.hp*2 <= g.maxHP ? 0.64 : 1)
        if !g.kind.boss, let alert { g.rest *= alert ? 0.85 : 1.15 }
    }
    func tick(_ dt: Double, assist: Bool) {
        guard !victory, life > 0 else { return }
        elapsed += dt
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
        moving = direction.length > 0
        if dash > 0 {
            hero = slide(hero,facing*(19*dt))
            dash -= dt
        } else {
            if moving && animation <= 0 { facing = direction.unit }
            if biome == .snow && !following {
                glide = glide + (direction-glide)*min(1,dt*(moving ? 10 : 5))
                direction = glide
            }
            hero = slide(hero,direction*(5.6*dt))
            if lesson == 0 && (hero-guards[0].at).length <= 2.15 { advanceLesson(1) }
            if lesson == 1 && guards[0].hp > 0 && (hero-guards[0].at).length > 2.25 { lesson = 0 }
        }
        if lesson != nil {
            // Keep the stationary targets in view, even after a dash away.
            hero = Point(x:max(2,min(8.6,hero.x)),y:max(13,min(16,hero.y)))
        }
        observeFork()
        if cell(hero) != source { route() }
        if let action = followUp, dash <= 0, attackWait <= 0 {
            followUp = nil
            act(action.move,aim:action.aim)
        }
        if assist && lesson == nil && held == nil && aiming == nil && attackWait <= 0 && guards.contains(where:{$0.hp > 0 && ($0.at-hero).length <= 2.15 && clear(hero,$0.at)}) { act(.slash, automatic:true) }
        for g in guards where g.hp > 0 {
            g.flash -= dt
            guard g.kind != .target else { continue }
            if g.wind > 0 {
                g.wind -= dt
                if g.wind <= 0 { strike(g) }
                continue
            }
            g.rest -= dt
            let d = (hero-g.at).length
            guard d < 10, distance[cell(g.at)] <= 12 else { continue }
            // Commit to warnings. Only reposition during a free movement window.
            g.retreatWait -= dt
            if g.kind == .ranged && pressure > 0 && !following && d < 3.5 && g.rest <= 0.35 && g.retreatWait <= 0 {
                g.retreat = 0.44
                g.retreatWait = 3
            }
            if g.retreat > 0 {
                g.retreat -= dt
                let old = cell(g.at)
                g.at = slide(g.at,(g.at-hero).unit*(dt*3.25))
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
                    g.wind = [0.97,0.73,0.54][pace] + (g.kind.boss ? 0.18 : 0)
                    cue("warning",g.aim)
                }
            } else if g.rest <= 0.4 {
                let next = parent[cell(g.at)]
                let goal = clear(g.at,hero) || next < 0 ? hero : center(next)
                let speed = [1.38,1.85,2.35][pace] + (g.kind == .sword && pressure <= -2 ? 0.55 : 0) + (g.kind.boss ? 0.65 : 0)
                let old = cell(g.at)
                g.at = slide(g.at,(goal-g.at).unit*(dt*speed))
                if g === objective && old != cell(g.at) { route() }
            }
        }
        if lesson == 5 {
            practiceTimer -= dt
            if practiceTimer <= 0 {
                let side = hero.x > 5.3 ? -1.0 : 1.0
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
            if !open(s.at) || s.life <= 0 { shots.remove(at:j); continue }
            if let index = bamboo.firstIndex(where:{ ($0-s.at).length < 0.54 }) {
                breakReed(index)
                shots.remove(at:j)
                continue
            }
            if s.friendly {
                if let g = guards.first(where:{$0.hp > 0 && ($0.at-s.at).length < 0.78}) {
                    if g.kind != .guardian || (g.rest > 0.4 && g.cycle > 0) {
                        if !s.echo && !s.returned {
                            if s.manual { reading.aimedHits += 1 } else { reading.tapHits += 1 }
                            if g.kind.boss { reading.bossStar = true }
                        }
                        hit(g,s.returned || (!s.echo && gift == Boost.volley.rawValue) ? 2 : 1)
                    }
                    else { cue("parry",g.at) }
                    shots.remove(at:j)
                }
            } else if deflect > 0 && (hero-s.at).length < 1.65 && clear(hero,s.at) {
                let back = s.source.map { ($0.at-s.at).unit } ?? s.velocity.unit * -1
                shots[j] = Shot(returned:true,at:s.at,velocity:back*15,life:0.8,friendly:true)
                reading.deflections = (reading.deflections ?? 0)+1
                cue("return",s.at)
                if lesson == 5 { advanceLesson(6) }
            } else if (hero-s.at).length < 0.55 {
                if lesson == nil { hurt(by:s.source?.kind) }
                shots.remove(at:j)
            }
        }
        if let step = lesson {
            if step == 1 && remaining == 0 {
                guards[0] = Guard(Point(x:8,y:15),.target,1)
                advanceLesson(2)
                route()
            } else if step == 2 && remaining == 0 { advanceLesson(3) }
            return
        }
        if life > 0 && objective == nil && (hero-shrine).length < 1 {
            victory = true
            reading.won = true
            cue("shrine",shrine)
        }
    }
}
