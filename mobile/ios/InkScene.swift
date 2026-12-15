import SpriteKit
import AVFoundation

enum InkArt {
    static let root = Bundle.main.bundleURL.appendingPathComponent("assets")
    static func image(_ name: String) -> UIImage {
        UIImage(contentsOfFile:root.appendingPathComponent(name).path) ?? UIImage()
    }
    static func ink(_ name: String) -> UIImage { image("living-ink/"+name+".png") }

    // Compose only once per stage. Stone edges coincide with the navigation grid.
    static func terrain(_ room: Trail) -> SKTexture {
        let chapter = room.stage/3
        let tile = image("environments/"+["training/env_training_floor_earth_01","rooftops/env_roof_tile_01",
            "misty/env_marsh_floor_damp_01","autumn/env_autumn_floor_earth_01",
            "snow/env_snow_floor_packed_01","temple/env_temple_floor_stone_01"][chapter]+".png")
        let tree = image("environments/"+["training/env_training_tree_01","rooftops/env_roof_tower_01",
            "misty/env_marsh_reed_base_01","autumn/env_autumn_tree_crown_01",
            "snow/env_snow_conifer_crown_01","bamboo/env_bamboo_canopy_01"][chapter]+".png")
        let grass = image("environments/training/env_training_grass_01.png")
        let leaves = image("environments/autumn/env_autumn_leaf_scatter_01.png")
        let rock = image("environments/training/env_training_rock_01.png")
        let grain = image("materials/courtyard-wash.jpg")
        let lamp = image("environments/training/env_training_lantern_01.png")
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        let art = UIGraphicsImageRenderer(size: CGSize(width:48*40,height:48*40),format:format).image { c in
            let ctx = c.cgContext
            let trail = CGMutablePath()
            let halo = CGGradient(colorsSpace:CGColorSpaceCreateDeviceRGB(),
                colors:[UIColor(red:1,green:0.75,blue:0.3,alpha:0.54).cgColor,
                        UIColor(red:1,green:0.76,blue:0.34,alpha:0).cgColor] as CFArray,locations:nil)
            let bounds = CGRect(x:0,y:0,width:1920,height:1920)
            grain.draw(in:bounds,blendMode:.normal,alpha:0.18)
            for i in 0..<48*64 where !room.floor[i] && i%64 < 48 {
                let n = (i*9319+i*i*97+room.stage*439)%16381
                if n%6 > 1 { continue }
                let edge = CGFloat(54+n%70)
                let box = CGRect(x:CGFloat(i%64*40)-edge/2,y:CGFloat(i/64*40)-edge/2,width:edge,height:edge)
                (n%6 == 0 ? tree : rock).draw(in:box,blendMode:.normal,alpha:0.28+Double(n%23)/100)
            }
            let wash = UIColor(hue:[0.12,0.56,0.44,0.06,0.55,0.11][chapter],saturation:0.26,brightness:chapter == 4 ? 0.83 : 0.58,alpha:1)
            for i in 0..<48*64 {
                let x = i%64, y = i/64
                let box = CGRect(x:x*40,y:y*40,width:40,height:40)
                if room.floor[i] {
                    trail.addRect(box)
                    wash.setFill()
                    ctx.fill(box)
                    tile.draw(in:box,blendMode:.normal,alpha:0.63)
                    ctx.setStrokeColor(UIColor(red:0.93,green:0.79,blue:0.51,alpha:0.75).cgColor)
                    ctx.setLineWidth(2)
                    for (j,a,b) in [(i-1,CGPoint(x:0,y:0),CGPoint(x:0,y:40)),(i+1,CGPoint(x:40,y:0),CGPoint(x:40,y:40)),
                                    (i-64,CGPoint(x:0,y:0),CGPoint(x:40,y:0)),(i+64,CGPoint(x:0,y:40),CGPoint(x:40,y:40))] where !room.floor[j] {
                        ctx.move(to:CGPoint(x:box.minX+a.x,y:box.minY+a.y))
                        ctx.addLine(to:CGPoint(x:box.minX+b.x,y:box.minY+b.y))
                        ctx.strokePath()
                    }
                }
            }
            ctx.saveGState()
            ctx.addPath(trail)
            ctx.clip()
            for x in 0..<4 {
                for y in 0..<4 {
                    grain.draw(in:CGRect(x:x*480,y:y*480,width:480,height:480),
                               blendMode:.normal,alpha:chapter == 4 ? 0.2 : 0.45)
                }
            }
            for i in 65..<48*64 where room.floor[i] {
                let n = (i*7919+i*i*17+room.stage*103)%3571
                let box = CGRect(x:i%64*40,y:i/64*40,width:40,height:40)
                if n%13 == 0 { leaves.draw(in:box,blendMode:.normal,alpha:0.52) }
                if !room.floor[i-64] || !room.floor[i-1] {
                    ctx.setFillColor(UIColor.black.withAlphaComponent(0.09).cgColor)
                    ctx.fill(box)
                    if n%3 == 1 { grass.draw(in:box,blendMode:.normal,alpha:0.75) }
                }
            }
            ctx.restoreGState()
            for i in 65..<48*64 where !room.floor[i] && room.floor[i+64] && i%5 == 0 {
                let origin = CGPoint(x:i%64*40+20,y:i/64*40+14)
                if let halo {
                    ctx.drawRadialGradient(halo,startCenter:origin,startRadius:1,endCenter:origin,endRadius:114,options:[])
                }
                lamp.draw(in:CGRect(x:i%64*40,y:i/64*40-10,width:40,height:50))
            }
        }
        return SKTexture(image:art)
    }
}

final class TrailAudio {
    // Serial ownership keeps session activation, decoding and playback off the render thread.
    private let audio = DispatchQueue(label:"io.orbitboom.story.audio",qos:.userInitiated)
    private var players = [String:AVAudioPlayer]()
    var enabled = true
    func prepare(_ boss: Bool) {
        audio.async { [self] in
            for key in ["hit","hurt","shrine","impact","warning","throw","slash","dash","parry",boss ? "boss" : "explore"] {
                if let sound = try? AVAudioPlayer(contentsOf:InkArt.root.appendingPathComponent("audio/"+key+".wav")) {
                    sound.volume = key == "warning" ? 0.19 : 0.48
                    sound.prepareToPlay()
                    players[key] = sound
                }
            }
        }
    }
    func play(_ name: String) {
        guard enabled else { return }
        audio.async { [self] in
            guard let sound = players[name] else { return }
            sound.currentTime = 0
            sound.play()
        }
    }
    func music(_ on: Bool) {
        let audible = on && enabled
        audio.async { [self] in
            for (key,player) in players {
                if audible && (key == "explore" || key == "boss") {
                    player.numberOfLoops = -1
                    player.volume = 0.24
                    player.play()
                } else if !audible { player.pause() }
            }
        }
    }
}

final class InkScene: SKScene {
    let room: Trail
    let sound = TrailAudio()
    let player = SKSpriteNode()
    let eye = SKCameraNode()
    let ground = SKNode()
    private var actors = [SKSpriteNode](), warnings = [SKShapeNode](), bars = [SKSpriteNode]()
    private var dots = [SKSpriteNode](), stars = [SKSpriteNode]()
    private var cache = [String:SKTexture]()
    private var last = 0.0, debt = 0.0, seconds = 0.0, samples = 0, slow = 0
    #if targetEnvironment(simulator) || STORY_TIMING
    var benchmark = false
    private var intervals = [Double]()
    #endif
    var assist = false, calm = false, buzz = true, frozen = true
    var report: (Int, Int, Int, String, Bool) -> Void = { _,_,_,_,_ in }
    var finish: (Bool) -> Void = { _ in }
    var meter: (Int,Int) -> Void = { _,_ in }
    private var previous = ""
    private let pulse = UIImpactFeedbackGenerator(style:.light)
    private let scale = 40.0
    private func pos(_ p: Point) -> CGPoint { CGPoint(x:p.x*scale,y:-p.y*scale) }
    private func texture(_ name: String) -> SKTexture {
        if let found = cache[name] { return found }
        let file = name.hasSuffix("ninja_south_run_01") ? name+" (1)" : name
        let raw = InkArt.image(file+".png")
        let t: SKTexture
        if name.hasPrefix("characters/player/"), let cg = raw.cgImage {
            // Clear the source canvas outline before SpriteKit tints the projectile.
            let format = UIGraphicsImageRendererFormat()
            format.scale = 1
            let clean = UIGraphicsImageRenderer(size:raw.size,format:format).image { renderer in
                renderer.cgContext.clip(to:CGRect(x:4,y:4,width:cg.width-4,height:cg.height-4))
                raw.draw(at:.zero)
            }
            t = SKTexture(image:clean)
        } else { t = SKTexture(image:raw) }
        cache[name] = t
        return t
    }
    private func add(_ node: SKNode,_ z: Double) {
        node.zPosition = z
        ground.addChild(node)
    }

    init(room: Trail) {
        self.room = room
        super.init(size:CGSize(width:920,height:440))
        scaleMode = .resizeFill
        backgroundColor = UIColor(red:0.075,green:0.14,blue:0.135,alpha:1)
        addChild(ground)
        addChild(eye)
        camera = eye
        let terrain = SKSpriteNode(texture:InkArt.terrain(room))
        terrain.anchorPoint = CGPoint(x:0,y:1)
        add(terrain,0)
        for _ in 0..<9 {
            let dot = SKSpriteNode(color:.init(red:1,green:0.87,blue:0.48,alpha:1),size:CGSize(width:7,height:7))
            dot.zRotation = .pi/4
            dots.append(dot)
            add(dot,1)
        }
        let glow = SKSpriteNode(texture:texture("living-ink/shrine-halo"),size:CGSize(width:102,height:102))
        glow.position = pos(room.shrine)
        add(glow,1)
        let shrine = SKSpriteNode(texture:texture("living-ink/lantern-ready"),size:CGSize(width:47,height:55))
        shrine.position = pos(room.shrine)
        add(shrine,2)
        for g in room.guards {
            let role = g.kind == .target ? "sword" : g.kind.rawValue
            let file = g.kind == .target ? "environments/training/env_training_straw_dummy_01" :
                (g.kind.boss ? "living-ink/"+role : "characters/enemies/enemy_"+role+"_idle")
            let node = SKSpriteNode(texture:texture(file))
            node.size = CGSize(width:g.kind.boss ? 100 : 106,height:g.kind.boss ? 88 : 106)
            if g.kind == .target { node.size = CGSize(width:63,height:63) }
            node.color = .white
            let bar = SKSpriteNode(color:.init(red:1,green:0.48,blue:0.32,alpha:1),size:CGSize(width:44,height:5))
            bar.anchorPoint = CGPoint(x:0,y:0.5)
            bars.append(bar)
            actors.append(node)
            let warning = SKShapeNode()
            warning.fillColor = UIColor.red.withAlphaComponent(0.32)
            warning.strokeColor = .white
            warning.lineWidth = 2.5
            warnings.append(warning)
            add(warning,3)
            add(node,4)
            add(bar,6)
        }
        let shadow = SKShapeNode(ellipseOf:CGSize(width:51,height:15))
        shadow.fillColor = UIColor.black.withAlphaComponent(0.28)
        shadow.strokeColor = .clear
        shadow.position.y = -26
        shadow.zPosition = -0.5
        player.addChild(shadow)
        player.size = CGSize(width:118,height:118)
        add(player,5)
        sight.lineWidth = 3
        sight.strokeColor = .white
        add(sight,6)
        ribbon.lineWidth = 5
        ribbon.lineCap = .round
        add(ribbon,3.5)
        for _ in 0..<24 {
            let star = SKSpriteNode(texture:texture("characters/player/ninja_shuriken"),size:CGSize(width:34,height:34))
            stars.append(star)
            add(star,7)
            star.isHidden = true
        }
        sound.prepare(room.stage%3 == 2)
        room.cue = { [weak self] in self?.effect($0,$1) }
        eye.position = pos(room.hero)
        paint()
    }
    required init?(coder: NSCoder) { fatalError("Programmatic scene") }

    private func runFrames(_ side: String) -> Int {
        side == "south" || side == "west" ? 5 : 6
    }
    private let sight = SKShapeNode()
    private let ribbon = SKShapeNode()
    var trailColor: UIColor?
    private var history = [CGPoint]()
    func prepareFrames(_ completion: @escaping () -> Void) {
        for side in ["east","north","south","west"] {
            for (state,count) in [("idle",4),("run",runFrames(side)),("slash",5),("throw",5),("dash",4)] {
                for i in 1...count { _ = texture("characters/player/\(side)/\(state)/ninja_\(side)_\(state)_0\(i)") }
            }
        }
        for symbol in ["dash-smoke","control-slash","sword-impact"] { _ = texture("living-ink/"+symbol) }
        SKTexture.preload(Array(cache.values)) { DispatchQueue.main.async { completion() } }
    }

    override func didChangeSize(_ oldSize: CGSize) {
        eye.setScale(440/max(1,size.height))
    }
    func pauseGame(_ pause: Bool) {
        frozen = pause
        last = 0
        room.aiming = nil
        room.movement = .zero
        room.following = false
        sound.music(!pause)
        isPaused = pause
    }
    private func effect(_ key: String,_ p: Point) {
        sound.play(key)
        if buzz && ["hurt","shrine","parry"].contains(key) { pulse.impactOccurred() }
        guard ["hit","hurt","impact","dash","slash","parry"].contains(key) else { return }
        let symbol = key == "dash" ? "dash-smoke" : (key == "slash" ? "control-slash" : "sword-impact")
        let sprite = SKSpriteNode(texture:texture("living-ink/"+symbol),size:CGSize(width:62,height:62))
        sprite.position = pos(key == "slash" ? p+room.facing*1.2 : p)
        add(sprite,8)
        if !calm { sprite.run(.scale(to:1.6,duration:0.2)) }
        sprite.run(.sequence([.fadeOut(withDuration:0.24),.removeFromParent()]))
    }
    private func paint() {
        let t = room.elapsed
        let target = pos(room.hero)
        let lag = calm ? 1.0 : 0.22
        eye.position.x += (target.x-eye.position.x)*lag
        eye.position.y += (target.y-eye.position.y)*lag
        player.position = target
        sight.isHidden = room.aiming == nil
        if let aim = room.aiming {
            var end = room.hero
            for step in 1...66 {
                let next = room.hero + aim*(Double(step)*0.15)
                if !room.open(next) { break }
                end = next
            }
            let path = CGMutablePath()
            path.move(to:target)
            path.addLine(to:pos(end))
            path.addEllipse(in:CGRect(origin:pos(end),size:.zero).insetBy(dx:-6,dy:-6))
            sight.path = path.copy(dashingWithPhase:0,lengths:[12,5])
            sight.alpha = room.attackWait > 0 ? 0.38 : 0.95
        }
        if let tint = trailColor {
            history.append(target)
            if history.count > (calm ? 3 : 10) { history.removeFirst() }
            let path = CGMutablePath()
            path.addLines(between:history)
            ribbon.strokeColor = tint
            ribbon.path = path
        }
        player.alpha = room.immunity > 0 ? 0.68 : 1
        let f = room.aiming ?? room.facing
        let side = abs(f.x) > abs(f.y) ? (f.x < 0 ? "west" : "east") : (f.y < 0 ? "north" : "south")
        let state = room.dash > 0 ? "dash" : room.animation > 0 ? (room.swing == .slash ? "slash" : "throw") : room.moving ? "run" : "idle"
        let frame: Int
        switch state {
        case "dash": frame = min(3,Int((0.16-room.dash)*25))
        case "throw","slash": frame = min(4,Int((0.24-room.animation)*20))
        case "run": frame = Int(t*13)%runFrames(side)
        default: frame = calm ? 0 : Int(t*4)%4
        }
        player.texture = texture("characters/player/\(side)/\(state)/ninja_\(side)_\(state)_0\(frame+1)")
        let direction = (room.waypoint-room.hero).unit
        for (i,dot) in dots.enumerated() {
            let d = 0.75+Double(i)*0.36+(calm ? 0 : (t*1.4).truncatingRemainder(dividingBy:0.36))
            dot.position = pos(room.hero+direction*d)
            dot.isHidden = d > (room.waypoint-room.hero).length
            dot.alpha = 1-Double(i)*0.06
        }
        var boss = "", percent = 0
        for (i,g) in room.guards.enumerated() {
            let a = actors[i], w = warnings[i], b = bars[i]
            a.isHidden = g.hp <= 0
            w.isHidden = g.wind <= 0
            b.isHidden = a.isHidden
            guard g.hp > 0 else { continue }
            a.position = pos(g.at)
            if !calm { a.position.y += 2.5*sin(t*4+Double(i)) }
            a.xScale = room.hero.x < g.at.x ? -1 : 1
            a.colorBlendFactor = max(0,g.flash*5)
            b.position = CGPoint(x:a.position.x-22,y:a.position.y+(g.kind.boss ? 50 : 32))
            b.xScale = Double(g.hp)/Double(g.maxHP)
            if g.kind.boss && (room.hero-g.at).length < 9 {
                boss = g.kind.title
                percent = Int(100*b.xScale)
            }
            if g.wind > 0 {
                if w.path == nil {
                    let r = g.radius*scale
                    let path = UIBezierPath(ovalIn:CGRect(x:-r,y:-r,width:2*r,height:2*r))
                    if g.ring { path.append(UIBezierPath(ovalIn:CGRect(x:-68,y:-68,width:136,height:136)).reversing()) }
                    if g.kind == .ranged || g.kind == .duelist {
                        path.move(to:.zero)
                        path.addLine(to:pos(g.at-g.aim))
                    }
                    w.path = path.cgPath
                }
                w.position = pos(g.aim)
                w.alpha = 1-min(0.5,g.wind*0.5)
            } else if w.path != nil { w.path = nil }
        }
        for (i,s) in stars.enumerated() {
            s.isHidden = i >= room.shots.count
            if !s.isHidden {
                let shot = room.shots[i]
                s.position = pos(shot.at)
                s.zRotation = t*9
                s.color = shot.friendly ? .white : .orange
                s.colorBlendFactor = 0.87
            }
        }
        let ready = room.dashWait <= 0
        let key = "\(room.life)/\(room.remaining)/\(percent)/\(boss)/\(ready)"
        if previous != key {
            previous = key
            report(room.life,room.remaining,percent,boss,ready)
        }
    }
    override func update(_ currentTime: TimeInterval) {
        guard !frozen else { return }
        defer { last = currentTime }
        if last == 0 { previous = ""; return }
        let dt = currentTime-last
        #if targetEnvironment(simulator) || STORY_TIMING
        if benchmark { intervals.append(dt) }
        #endif
        seconds += dt
        samples += 1
        if dt > 0.025 { slow += 1 }
        if seconds >= 1 {
            meter(Int((Double(samples)/seconds).rounded()),slow)
            seconds = 0
            slow = 0
            samples = 0
        }
        debt += min(dt,0.1)
        while debt >= 1/60.0 {
            room.tick(1/60,assist:assist)
            debt -= 1/60
        }
        paint()
        if room.life <= 0 || room.victory {
            #if targetEnvironment(simulator) || STORY_TIMING
            if benchmark && !intervals.isEmpty {
                let sorted = intervals.sorted(), n = sorted.count
                let duration = sorted.reduce(0,+)
                let late = sorted.filter { $0 > 0.025 }.count
                print("STORY BENCHMARK victory=\(room.victory) frames=\(n) seconds=\(duration) fps=\(Double(n)/duration) medianMs=\(sorted[n/2]*1000) p95Ms=\(sorted[n*95/100]*1000) late=\(late)")
                fflush(stdout)
            }
            #endif
            pauseGame(true)
            finish(room.victory)
        }
    }
}
