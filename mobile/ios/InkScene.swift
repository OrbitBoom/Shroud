import SpriteKit
import AVFoundation

enum InkArt {
    static let root = (Bundle.main.resourceURL ?? Bundle.main.bundleURL).appendingPathComponent("assets")
    static func image(_ name: String) -> UIImage {
        UIImage(contentsOfFile:root.appendingPathComponent(name).path) ?? UIImage()
    }
    static func ink(_ name: String) -> UIImage { image("living-ink/"+name+".png") }

    static let pigments = [UIColor(red:1,green:0.16,blue:0.28,alpha:1),
                           UIColor(red:0.68,green:0.37,blue:1,alpha:1),
                           UIColor(red:0.62,green:0.96,blue:1,alpha:1)]
    static func palette(_ wear: [Int:Int]) -> [Int:UIColor] {
        wear.mapValues { pigments[$0/5] }
    }

    // Tint the red mask and dark fabric independently on the original animation frames.
    // This work happens once in the texture cache, never on the render loop.
    static func costume(_ image: UIImage, dyes: [Int:UIColor], silk: Bool = false) -> UIImage {
        guard dyes[0] != nil || dyes[1] != nil, let cg = image.cgImage else { return image }
        let w = cg.width, h = cg.height
        guard let ctx = CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:w*4,
            space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue | CGBitmapInfo.byteOrder32Big.rawValue),
              let bytes = ctx.data?.assumingMemoryBound(to:UInt8.self) else { return image }
        ctx.draw(cg,in:CGRect(x:0,y:0,width:w,height:h))
        let colors = (0...1).map { slot -> (CGFloat,CGFloat,CGFloat)? in
            guard let dye = dyes[slot] else { return nil }
            var r: CGFloat = 0, g: CGFloat = 0, b: CGFloat = 0, a: CGFloat = 0
            guard dye.getRed(&r,green:&g,blue:&b,alpha:&a) else { return nil }
            return (r,g,b)
        }
        // Classify the original pixel once. A crimson coat must never turn into scarf material.
        for i in stride(from:0,to:w*h*4,by:4) where bytes[i+3] > 128 {
            let red = Int(bytes[i]), green = Int(bytes[i+1]), blue = Int(bytes[i+2])
            let scarf = silk ? red > 150 && blue > green && red > green+45 : red > green*2 && red > blue*2 && red > 65
            let cloth = silk ? blue > red+20 && blue > green+14 : max(red,green,blue) < 50 && red > 2
            guard scarf || cloth, let (r,g,b) = colors[scarf ? 1 : 0] else { continue }
            let value = scarf ? red+20 : silk ? 62+blue*5/4 : 96+red*4
            let light = min(CGFloat(bytes[i+3]),CGFloat(value))
            bytes[i] = UInt8(clamping:Int(r*light))
            bytes[i+1] = UInt8(clamping:Int(g*light))
            bytes[i+2] = UInt8(clamping:Int(b*light))
        }
        return ctx.makeImage().map { UIImage(cgImage:$0) } ?? image
    }
    // Horizontal strips retain the same transparent square and floor in every cel.
    static func frames(_ name: String) -> [UIImage] {
        guard let sheet = image("story/"+name+".png").cgImage else { return [] }
        let side = sheet.height
        return (0..<sheet.width/side).compactMap { index in
            sheet.cropping(to:CGRect(x:side*index,y:0,width:side,height:side)).map { UIImage(cgImage:$0) }
        }
    }

    static func dojo() -> SKTexture {
        func tile(_ name: String) -> UIImage { image("environments/temple/env_temple_"+name+"_01.png") }
        let wood = tile("floor_wood"), mat = tile("floor_tatami"), wall = tile("sliding_wall")
        let format = UIGraphicsImageRendererFormat()
        format.scale = 2
        let art = UIGraphicsImageRenderer(size:CGSize(width:1120,height:560),format:format).image { renderer in
            let ctx = renderer.cgContext
            for x in stride(from:0,to:1120,by:80) {
                for y in stride(from:0,to:560,by:80) {
                    wood.draw(in:CGRect(x:x,y:y,width:80,height:80))
                }
                wall.draw(in:CGRect(x:x,y:68,width:80,height:80))
            }
            ctx.setFillColor(UIColor.black.withAlphaComponent(0.24).cgColor)
            ctx.fill(CGRect(x:0,y:0,width:1120,height:560))
            for x in stride(from:360,to:760,by:80) {
                for y in stride(from:160,to:400,by:40) {
                    mat.draw(in:CGRect(x:x,y:y,width:80,height:40))
                }
            }
            ctx.setStrokeColor(UIColor(red:0.91,green:0.73,blue:0.41,alpha:0.78).cgColor)
            ctx.setLineWidth(2)
            ctx.stroke(CGRect(x:356,y:156,width:408,height:248))
            ctx.strokeEllipse(in:CGRect(x:490,y:210,width:140,height:140))
            ctx.strokeEllipse(in:CGRect(x:497,y:217,width:126,height:126))
            for x in [288,832] {
                tile("armour_stand").draw(in:CGRect(x:x-44,y:150,width:88,height:88))
                tile("weapon_rack").draw(in:CGRect(x:x-42,y:256,width:84,height:84))
            }
            for x in [360,760] {
                tile("pillar").draw(in:CGRect(x:x-15,y:68,width:30,height:90))
                tile("banner").draw(in:CGRect(x:x-30,y:82,width:60,height:60))
                for y in [152,408] {
                    ink("shrine-halo").draw(in:CGRect(x:x-54,y:y-54,width:108,height:108))
                    tile("lantern").draw(in:CGRect(x:x-18,y:y-22,width:36,height:44))
                }
            }
        }
        return SKTexture(image:art)
    }

    // Compose only once per stage. Stone edges coincide with the navigation grid.
    static func terrain(_ room: Trail) -> SKTexture {
        let chapter = room.biome.rawValue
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
            let wash = UIColor(hue:[0.12,0.56,0.44,0.06,0.55,0.11][chapter],saturation:chapter == 4 ? 0.13 : 0.43,brightness:chapter == 4 ? 0.95 : 0.63,alpha:1)
            for i in 0..<48*64 {
                let x = i%64, y = i/64
                let box = CGRect(x:x*40,y:y*40,width:40,height:40)
                if room.floor[i] {
                    trail.addRect(box)
                    wash.setFill()
                    ctx.fill(box)
                    tile.draw(in:box,blendMode:.normal,alpha:0.47)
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
                               blendMode:.normal,alpha:chapter == 0 ? 0.42 : 0.14)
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
    var effectsLevel: Float = 0.8
    var musicLevel: Float = 0.6
    private func activate() {
        let session = AVAudioSession.sharedInstance()
        do {
            try session.setCategory(.playback, mode:.default, options:[.mixWithOthers])
            try session.setActive(true)
        } catch { print("Unable to open Story audio: \(error)") }
    }
    func preview(_ cue: String = "kindle") {
        let volume = effectsLevel
        audio.async { [self] in
            activate()
            if let sound = try? AVAudioPlayer(contentsOf:InkArt.root.appendingPathComponent("audio/"+cue+".wav")) {
                players["preview"] = sound
                sound.volume = volume
                sound.play()
            }
        }
    }
    func prepare(_ boss: Bool) {
        audio.async { [self] in
            for key in ["break_seal","kindle","victory","hit","hurt","shrine","impact","warning","throw","slash","dash","parry",boss ? "boss" : "explore"] {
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
        let volume = effectsLevel
        audio.async { [self] in
            guard let sound = players[name] else { return }
            sound.volume = volume * (name == "warning" ? 0.32 : 0.84)
            sound.currentTime = 0
            sound.play()
        }
    }
    func music(_ on: Bool) {
        let audible = on && enabled
        let volume = musicLevel
        audio.async { [self] in
            if audible { activate() }
            for (key,player) in players {
                if audible && (key == "explore" || key == "boss") {
                    player.numberOfLoops = -1
                    player.volume = volume*0.55
                    player.play()
                } else if !audible { player.pause() }
            }
        }
    }
}

final class InkScene: SKScene {
    let dyes: [Int:UIColor]
    private var gates = [SKSpriteNode]()
    private var wardLabels = [Int:SKLabelNode]()
    let room: Trail
    let sound = TrailAudio()
    let player = SKSpriteNode()
    private var strips = [String:[SKTexture]]()
    private var defeated = Set<Int>()
    private var phaseTwo = Set<Int>()
    private var phaseStart = [Int:Double]()
    private var parryUntil = 0.0, hurtUntil = 0.0
    private let lessonRing = SKShapeNode(ellipseOf:CGSize(width:56,height:22))
    private let lantern = SKNode()
    private var lastGuard = [Point]()
    private let raised = SKShapeNode()
    let eye = SKCameraNode()
    let ground = SKNode()
    private var actors = [SKSpriteNode](), warnings = [SKShapeNode](), bars = [SKSpriteNode]()
    private var dots = [SKSpriteNode](), stars = [SKSpriteNode]()
    private var cache = [String:SKTexture]()
    private var defeatTime = 0.0
    private var last = 0.0, debt = 0.0, seconds = 0.0, samples = 0, slow = 0
    #if targetEnvironment(simulator) || STORY_TIMING
    var benchmark = false
    private var intervals = [Double]()
    #endif
    var assist = false, calm = false, buzz = true, frozen = true
    var report: (Int, Int, Int, String, Bool) -> Void = { _,_,_,_,_ in }
    var lessonChanged: (Int) -> Void = { _ in }
    private var lastLesson: Int?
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
            t = SKTexture(image:name.contains("ninja_shuriken") ? clean : InkArt.costume(clean,dyes:dyes))
        } else { t = SKTexture(image:raw) }
        cache[name] = t
        return t
    }
    private var roninFrames = [String:[UIImage]]()
    func roninFrame(_ side: String, _ pose: String, _ frame: Int) -> UIImage {
        let direction = side == "west" ? "east" : side
        let key = "ronin-"+direction+"-"+(pose == "slash" ? "lash" : pose)
        if roninFrames[key] == nil {
            roninFrames[key] = InkArt.frames(key).map { InkArt.costume($0,dyes:dyes,silk:true) }
        }
        guard let images = roninFrames[key], !images.isEmpty else { return InkArt.ink("player-ink") }
        return images[frame % images.count]
    }
    private func heroTexture(_ side: String, _ pose: String, _ frame: Int) -> SKTexture {
        guard room.fighter == .ronin else {
            return texture("characters/player/\(side)/\(pose)/ninja_\(side)_\(pose)_0\(frame+1)")
        }
        let direction = side == "west" ? "east" : side
        let key = "ronin/\(direction)/\(pose)/\(frame)"
        if let found = cache[key] { return found }
        let sprite = SKTexture(image:roninFrame(direction,pose,frame))
        cache[key] = sprite
        return sprite
    }

    private func actorName(_ guardNode: Trail.Guard) -> String {
        if guardNode.runner { return "runner" }
        if guardNode.reflects { return "mirror" }
        return guardNode.kind.rawValue
    }
    private func poses(_ g: Trail.Guard) -> [String] {
        if g.kind.boss { return ["idle","walk","windup","strike","recovery","stagger","phase_change","defeat"] }
        if g.kind == .target { return ["idle","hit","break"] }
        return ["idle","move","warning","hurt","recovery","defeated"] + (g.runner ? ["retreat","throw"] : ["attack"])
    }
    private func animate(_ g: Trail.Guard, index: Int, walking: Bool) {
        let boss = g.kind.boss
        let node = actors[index]
        let name = actorName(g)
        let t = room.elapsed
        if boss && g.secondPhase && phaseTwo.insert(index).inserted { phaseStart[index] = t }
        var state = "idle"
        var progress = calm ? 0 : (t+Double(index)*0.21).truncatingRemainder(dividingBy:1)
        if g.wind > 0 {
            state = boss ? "windup" : "warning"
            progress = 1-g.wind/max(0.01,g.warningLength)
        } else if g.striking > 0 {
            state = boss ? "strike" : g.runner ? "throw" : "attack"
            progress = 1-g.striking/0.18
        } else if g.flash > 0 {
            state = boss ? "stagger" : g.kind == .target ? "hit" : "hurt"
            progress = 1-g.flash/0.17
        } else if let start = phaseStart[index], t-start < 0.45 {
            state = "phase_change"
            progress = (t-start)/0.45
        } else if g.runner && g.retreat > 0 {
            state = "retreat"
            progress = 1-g.retreat/0.54
        } else if walking && g.kind != .target {
            state = boss ? "walk" : "move"
            progress = (t*(g.runner ? 2.6 : 2)).truncatingRemainder(dividingBy:1)
        } else if g.cycle > 0 && g.striking > -0.24 {
            state = "recovery"
            progress = -g.striking/0.24
        }
        if let frames = strips[name+"-"+state], !frames.isEmpty {
            node.texture = frames[min(frames.count-1,max(0,Int(progress*Double(frames.count))))]
        }
    }
    private func defeat(_ g: Trail.Guard, index: Int) {
        guard defeated.insert(index).inserted, !calm, !actors[index].isHidden else { return }
        let pose = g.kind.boss ? "defeat" : g.kind == .target ? "break" : "defeated"
        guard let frames = strips[actorName(g)+"-"+pose], let first = frames.first else { return }
        let fading = SKSpriteNode(texture:first)
        fading.size = actors[index].size
        fading.xScale = actors[index].xScale
        fading.position = pos(g.at)
        add(fading,3.9)
        fading.run(.sequence([.animate(with:frames,timePerFrame:0.055,resize:false,restore:false),
                              .fadeOut(withDuration:0.1),.removeFromParent()]))
    }
    private func add(_ node: SKNode,_ z: Double) {
        node.zPosition = z
        ground.addChild(node)
    }

    init(room: Trail,dyes: [Int:UIColor] = [:]) {
        self.dyes = dyes
        trailColor = dyes[4]
        self.room = room
        super.init(size:CGSize(width:920,height:440))
        scaleMode = .resizeFill
        backgroundColor = UIColor(red:0.075,green:0.14,blue:0.135,alpha:1)
        addChild(ground)
        addChild(eye)
        camera = eye
        let terrain = SKSpriteNode(texture:room.lesson == nil ? InkArt.terrain(room) : InkArt.dojo())
        terrain.anchorPoint = CGPoint(x:0,y:1)
        if room.lesson != nil {
            terrain.position = CGPoint(x:-320,y:-320)
            lessonRing.strokeColor = .systemYellow
            lessonRing.lineWidth = 3
            lessonRing.glowWidth = 3
            add(lessonRing,2)
        }
        add(terrain,0)
        for _ in 0..<9 {
            let dot = SKSpriteNode(color:.init(red:1,green:0.87,blue:0.48,alpha:1),size:CGSize(width:7,height:7))
            dot.zRotation = .pi/4
            dots.append(dot)
            add(dot,1)
        }
        let glow = SKSpriteNode(texture:texture("living-ink/shrine-halo"),size:CGSize(width:102,height:102))
        glow.position = pos(room.shrine)
        add(lantern,1)
        lantern.addChild(glow)
        let shrine = SKSpriteNode(texture:texture("living-ink/lantern-ready"),size:CGSize(width:47,height:55))
        shrine.position = pos(room.shrine)
        shrine.zPosition = 1
        lantern.addChild(shrine)
        for gate in room.map.gates {
            let rail = SKSpriteNode(color:.systemRed,size:CGSize(width:gate.w*scale,height:gate.h*scale))
            rail.position = pos(Point(x:gate.x+gate.w/2,y:gate.y+gate.h/2))
            let seal = SKSpriteNode(texture:texture("living-ink/shrine-seal"),size:CGSize(width:35,height:35))
            seal.zPosition = 0.1
            rail.addChild(seal)
            gates.append(rail)
            add(rail,2.8)
        }
        for site in room.map.checkpoints where !room.dusk {
            let marker = SKSpriteNode(texture:texture("living-ink/lantern-ready"),size:CGSize(width:46,height:54))
            marker.position = pos(site.point)
            marker.color = .cyan
            marker.colorBlendFactor = 0.88
            add(marker,2)
        }
        for g in room.guards {
            lastGuard.append(g.at)
            let name = actorName(g)
            for pose in poses(g) {
                let key = name+"-"+pose
                if strips[key] == nil {
                    strips[key] = InkArt.frames(key).map { SKTexture(image:$0) }
                }
            }
            let node = SKSpriteNode(texture:strips[name+"-idle"]?.first)
            let side: CGFloat = g.kind.boss ? 226 : g.kind == .target ? 112 : 121
            node.size = CGSize(width:side,height:side)
            node.color = .white
            if g.kind.boss {
                let aura = SKSpriteNode(texture:texture("living-ink/shrine-halo"),size:CGSize(width:220,height:220))
                aura.color = .systemRed
                aura.colorBlendFactor = 1
                aura.alpha = 0.83
                aura.zPosition = -0.6
                node.addChild(aura)
            }
            let bar = SKSpriteNode(color:.init(red:1,green:0.48,blue:0.32,alpha:1),size:CGSize(width:44,height:5))
            bar.anchorPoint = CGPoint(x:0,y:0.5)
            bars.append(bar)
            if g.reflects {
                let label = SKLabelNode(fontNamed:"AvenirNext-Bold")
                label.text = "◆"
                label.fontSize = 14
                label.fontColor = .white
                let plate = SKShapeNode(rectOf:CGSize(width:60,height:23),cornerRadius:10)
                plate.fillColor = UIColor.black.withAlphaComponent(0.85)
                plate.strokeColor = .systemMint
                plate.position.y = 5
                plate.zPosition = -0.1
                label.addChild(plate)
                wardLabels[actors.count] = label
                add(label,7)
            }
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
        let bladePath = CGMutablePath()
        bladePath.move(to:.zero)
        bladePath.addLine(to:CGPoint(x:4,y:40))
        bladePath.addLine(to:CGPoint(x:0,y:53))
        bladePath.addLine(to:CGPoint(x:-3,y:5))
        bladePath.closeSubpath()
        raised.path = bladePath
        raised.fillColor = .white
        raised.strokeColor = dyes[2] ?? .systemYellow
        raised.glowWidth = 3
        raised.zPosition = 0.3
        raised.isHidden = true
        player.addChild(raised)
        shade.texture = texture("characters/shadow_echo/shadow_echo_idle_01")
        shade.size = player.size
        shade.color = UIColor(red:0.12,green:0.94,blue:1,alpha:1)
        shade.colorBlendFactor = 0.94
        let echoRing = SKShapeNode(ellipseOf:CGSize(width:58,height:18))
        echoRing.position.y = -26
        echoRing.strokeColor = .cyan
        echoRing.lineWidth = 2
        echoRing.glowWidth = 3
        shade.addChild(echoRing)
        add(shade,3.8)
        for _ in room.bamboo {
            let node = SKSpriteNode(texture:texture("environments/bamboo/env_bamboo_cluster_01"),size:CGSize(width:60,height:90))
            bambooNodes.append(node)
            add(node,3.2)
        }
        if room.biome == .snow || room.biome == .wind || room.biome == .marsh {
            let weather = SKEmitterNode()
            weather.name = "weather"
            weather.particleTexture = SKTexture(image:UIGraphicsImageRenderer(size:CGSize(width:6,height:6)).image { ctx in
                ctx.cgContext.setFillColor(UIColor.white.cgColor)
                ctx.cgContext.fillEllipse(in:CGRect(x:0,y:0,width:6,height:6))
            })
            weather.position.y = 260
            weather.particlePositionRange = CGVector(dx:1300,dy:50)
            weather.particleBirthRate = room.biome == .marsh ? 5 : 44
            weather.particleLifetime = 7
            weather.particleSpeed = room.biome == .wind ? 250 : 85
            weather.emissionAngle = room.biome == .snow ? -1.9 : -.pi/2
            weather.particleAlpha = room.biome == .marsh ? 0.1 : 0.55
            weather.particleScale = room.biome == .marsh ? 28 : 0.32
            weather.particleBlendMode = .alpha
            weather.zPosition = 2
            if room.biome == .wind {
                let direction = room.climate.unit
                weather.emissionAngle = atan2(-direction.y,direction.x)
                weather.position = CGPoint(x:-direction.x*520,y:direction.y*260)
                weather.particlePositionRange = CGVector(dx:abs(direction.y)*1400,dy:abs(direction.x)*550)
                weather.particleRotation = weather.emissionAngle
                weather.particleTexture = SKTexture(image:UIGraphicsImageRenderer(size:CGSize(width:78,height:5)).image { ctx in
                    UIColor.white.setFill()
                    ctx.cgContext.fillEllipse(in:CGRect(x:0,y:0,width:78,height:5))
                })
                weather.particleBirthRate = 0
            }
            eye.addChild(weather)
        }
        sightEdge.strokeColor = UIColor.black.withAlphaComponent(0.78)
        sightEdge.lineWidth = 6
        sightEdge.lineCap = .round
        add(sightEdge,5.8)
        sight.lineCap = .round
        sight.lineWidth = 3
        sight.strokeColor = .white
        add(sight,6)
        ribbon.lineWidth = dyes[4] == nil ? 5 : 9
        ribbon.glowWidth = dyes[4] == nil ? 0 : 4
        ribbon.lineCap = .round
        add(ribbon,3.5)
        // Cache one dark silhouette, expanded in eight directions around the cleaned star.
        let art = texture("characters/player/ninja_shuriken")
        let source = UIImage(cgImage:art.cgImage())
        let edgeArt = UIGraphicsImageRenderer(size:CGSize(width:44,height:44)).image { context in
            for i in 0..<8 {
                let angle = Double(i)*Double.pi/4
                source.draw(in:CGRect(x:2+cos(angle)*1.75,y:2+sin(angle)*1.75,width:40,height:40))
            }
            context.cgContext.setBlendMode(.sourceIn)
            context.cgContext.setFillColor(UIColor.black.cgColor)
            context.cgContext.fill(CGRect(x:0,y:0,width:44,height:44))
        }
        let edge = SKTexture(image:edgeArt)
        for _ in 0..<24 {
            let star = SKSpriteNode(texture:art,size:CGSize(width:40,height:40))
            let shadow = SKSpriteNode(texture:edge,size:CGSize(width:44,height:44))
            shadow.zPosition = -0.1
            star.addChild(shadow)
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
        room.fighter == .ink && (side == "south" || side == "west") ? 5 : 6
    }
    private let shade = SKSpriteNode()
    private var bambooNodes = [SKSpriteNode]()
    private let sight = SKShapeNode(), sightEdge = SKShapeNode()
    private let ribbon = SKShapeNode()
    var trailColor: UIColor?
    private var history = [CGPoint]()
    func prepareFrames(_ completion: @escaping () -> Void) {
        for side in ["east","north","south","west"] {
            for (state,count) in [("idle",4),("run",runFrames(side)),("slash",5),("throw",5),("dash",4)] {
                for frame in 0..<count { _ = heroTexture(side,state,frame) }
            }
        }
        for symbol in ["dash-smoke","control-slash","sword-impact"] { _ = texture("living-ink/"+symbol) }
        if room.fighter == .ronin {
            for side in ["east","north","south"] {
                for (state,count) in [("sprint",6),("parry",4),("charge",4),("hurt",3)] {
                    for frame in 0..<count { _ = heroTexture(side,state,frame) }
                }
            }
        }
        SKTexture.preload(Array(cache.values)+strips.values.flatMap { $0 }) { DispatchQueue.main.async { completion() } }
    }

    override func didChangeSize(_ oldSize: CGSize) {
        eye.setScale(room.lesson == nil ? 440/max(1,size.height) : max(440/max(1,size.height),670/max(1,size.width)))
    }
    func pauseGame(_ pause: Bool) {
        frozen = pause
        last = 0
        room.clearAim()
        eye.childNode(withName:"weather")?.isHidden = calm
        room.followUp = nil
        room.movement = .zero
        room.following = false
        sound.music(!pause)
        isPaused = pause
    }
    private func effect(_ key: String,_ p: Point) {
        if key == "shrine" { return }
        if key == "return" { parryUntil = room.elapsed+0.24 }
        if key == "hurt" {
            hurtUntil = room.elapsed+0.18
            let loss = SKLabelNode(fontNamed:"AvenirNext-Heavy")
            loss.text = "−1 ♥"
            loss.fontSize = 26
            loss.fontColor = .white
            loss.position = pos(p)
            loss.position.y += 44
            let plate = SKShapeNode(rectOf:CGSize(width:84,height:36),cornerRadius:16)
            plate.position.y = 9
            plate.fillColor = UIColor(red:0.76,green:0.07,blue:0.11,alpha:1)
            plate.strokeColor = .white
            plate.zPosition = -0.1
            loss.addChild(plate)
            add(loss,12)
            if !calm { loss.run(.moveBy(x:0,y:26,duration:0.55)) }
            loss.run(.sequence([.wait(forDuration:0.48),.fadeOut(withDuration:0.28),.removeFromParent()]))
            let rim = SKShapeNode(rectOf:CGSize(width:size.width-8,height:size.height-8))
            rim.lineWidth = 14
            rim.strokeColor = .systemRed
            rim.glowWidth = calm ? 0 : 22
            rim.zPosition = 14
            eye.addChild(rim)
            rim.run(.sequence([.fadeOut(withDuration:0.46),.removeFromParent()]))
        }
        if key == "smoke" || key == "cleaveWard" {
            sound.play(key == "smoke" ? "dash" : "break_seal")
            let veil = SKSpriteNode(texture:texture("living-ink/dash-smoke"),size:CGSize(width:126,height:126))
            veil.position = pos(p)
            add(veil,5)
            if !calm { veil.run(.scale(to:1.6,duration:0.4)) }
            veil.run(.sequence([.fadeOut(withDuration:0.55),.removeFromParent()]))
            return
        }
        if key == "slash" && room.fighter == .ronin {
            let lash = SKShapeNode()
            let origin = pos(p)
            let v = room.facing
            let tip = pos(p+v*room.reach)
            let path = CGMutablePath()
            path.move(to:origin)
            path.addQuadCurve(to:tip,control:pos(p+v*(room.reach*0.6)+Point(x:v.y,y:-v.x)*1.1))
            lash.path = path
            lash.lineWidth = dyes[2] == nil ? 4 : 6
            lash.lineCap = .round
            lash.strokeColor = dyes[2] ?? .systemMint
            lash.glowWidth = dyes[2] == nil ? 2 : 5
            add(lash,6)
            lash.run(.sequence([.fadeOut(withDuration:0.18),.removeFromParent()]))
        }
        if key == "return" || key == "cleave" {
            let reflected = key == "return"
            sound.play(reflected ? "parry" : "break_seal")
            if buzz && reflected { pulse.impactOccurred(intensity:1) }
            if reflected && !calm {
                for i in 0..<7 {
                    let spark = SKSpriteNode(color:i%2 == 0 ? .white : .systemMint,size:CGSize(width:13,height:3))
                    spark.zRotation = Double(i)*2*Double.pi/7
                    spark.position = pos(p)
                    add(spark,8)
                    let flight = SKAction.moveBy(x:cos(spark.zRotation)*48,y:sin(spark.zRotation)*48,duration:0.17)
                    spark.run(.sequence([.group([flight,.fadeOut(withDuration:0.18)]),.removeFromParent()]))
                }
            }
            let pulseRing = SKShapeNode(circleOfRadius:reflected ? 28 : 128)
            pulseRing.strokeColor = reflected ? .systemCyan : .systemGreen
            pulseRing.lineWidth = 3
            pulseRing.position = pos(p)
            add(pulseRing,6)
            if !calm { pulseRing.setScale(0.45); pulseRing.run(.scale(to:1,duration:0.2)) }
            pulseRing.run(.sequence([.fadeOut(withDuration:0.35),.removeFromParent()]))
            let word = SKLabelNode(fontNamed:"AvenirNext-Bold")
            word.text = reflected ? "DEFLECT" : "BAMBOO CUT"
            word.position = pos(p)
            word.position.y += 44
            word.fontSize = 16
            word.fontColor = .white
            add(word,8)
            word.run(.sequence([.wait(forDuration:0.28),.fadeOut(withDuration:0.36),.removeFromParent()]))
            return
        }
        if key == "echoStar" || key == "echoSlash" {
            sound.play("parry")
            let trace = key == "echoStar" ? "shuriken" : "slash"
            let flash = SKSpriteNode(texture:texture("characters/shadow_echo/shadow_echo_"+trace+"_trace_01"),size:CGSize(width:108,height:108))
            flash.position = pos(p)
            add(flash,6)
            flash.run(.sequence([.fadeOut(withDuration:0.32),.removeFromParent()]))
            return
        }
        sound.play(key)
        if key == "dash" && buzz { pulse.impactOccurred(intensity:0.65) }
        if buzz && ["hurt","shrine","parry"].contains(key) { pulse.impactOccurred() }
        guard ["hit","hurt","impact","dash","slash","parry"].contains(key) else { return }
        let symbol = key == "dash" ? "dash-smoke" : (key == "slash" ? "control-slash" : "sword-impact")
        let sprite = SKSpriteNode(texture:texture("living-ink/"+symbol),size:CGSize(width:62,height:62))
        if key == "slash", let dye = dyes[2] { sprite.color = dye; sprite.colorBlendFactor = 0.96 }
        sprite.position = pos(key == "slash" ? p+room.facing*1.2 : p)
        add(sprite,8)
        if !calm { sprite.run(.scale(to:1.6,duration:0.2)) }
        sprite.run(.sequence([.fadeOut(withDuration:0.24),.removeFromParent()]))
    }
    private func paint() {
        let t = room.elapsed
        if room.biome == .wind, let gusts = eye.childNode(withName:"weather") as? SKEmitterNode {
            let active = room.wind != .zero && !calm
            if !active && gusts.particleBirthRate > 0 { gusts.resetSimulation() }
            gusts.particleBirthRate = active ? 42 : 0
        }
        let target = pos(room.hero)
        let lag = calm ? 1.0 : 0.22
        if let step = room.lesson {
            eye.position = pos(Point(x:6,y:15))
            lantern.isHidden = step < 7
            lessonRing.isHidden = step > 2 && step != 8
            lessonRing.position = pos(step == 8 ? room.shrine : room.guards[0].at)
            lessonRing.position.y -= 23
            lessonRing.alpha = calm ? 1 : 0.8+0.2*sin(t*5)
        } else {
            eye.position.x += (target.x-eye.position.x)*lag
            eye.position.y += (target.y-eye.position.y)*lag
        }
        player.position = target
        shade.isHidden = room.echo == nil
        if let echo = room.echo {
            shade.position = pos(echo.origin)
            if room.fighter == .ronin {
                let aim = echo.direction
                let side = abs(aim.x) > abs(aim.y) ? (aim.x < 0 ? "west" : "east") : (aim.y < 0 ? "north" : "south")
                shade.texture = heroTexture(side,"idle",0)
                shade.xScale = side == "west" ? -1 : 1
            }
            shade.alpha = min(calm ? 0.52 : 0.54+0.1*sin(8*t),echo.time*2)
        }
        for (i,node) in gates.enumerated() {
            let key = room.map.gates[i].key
            node.isHidden = !room.closed.contains { $0.key == key }
        }
        for (i,node) in bambooNodes.enumerated() {
            node.isHidden = i >= room.bamboo.count
            if !node.isHidden { node.position = pos(room.bamboo[i]) }
        }
        let solution = room.held == .star ? room.target(room.aiming) : nil
        let isDash = room.held == .dash || room.charged
        let preview = room.cancelAim ? nil : solution?.direction ?? (room.held == .dash ? room.dashDirection : room.aiming ?? (room.swordHeld ? room.facing : nil))
        sight.isHidden = preview == nil
        sightEdge.isHidden = sight.isHidden
        if let aim = preview {
            let path = CGMutablePath()
            sight.strokeColor = .white
            if isDash {
                let points = room.dashPath(aim)
                sight.strokeColor = room.dashWait > 0 ? .lightGray : .systemYellow
                let end = pos(points.last ?? room.hero)
                for i in [2,4,6] {
                    let p = pos(points[i])
                    if hypot(p.x-end.x,p.y-end.y) > 18 {
                        path.move(to:CGPoint(x:p.x-2,y:p.y))
                        path.addLine(to:CGPoint(x:p.x+2,y:p.y))
                    }
                }
                path.addEllipse(in:CGRect(x:end.x-15,y:end.y-15,width:30,height:30))
            } else if room.swordHeld {
                let angle = atan2(-aim.y,aim.x)
                path.addArc(center:target,radius:room.reach*scale,startAngle:angle-1.22,endAngle:angle+1.22,clockwise:false)
            } else {
                var end = room.hero, velocity = aim*15
                let lock = solution?.lock
                for step in 1...Int((room.aiming == nil && room.lesson == nil ? room.tapRange : room.range)*4) {
                    velocity = velocity + room.gust(room.elapsed+Double(step)/60)*(1.0/60)
                    let next = end + velocity*(1.0/60)
                    if !room.clear(end,next) { break }
                    end = next
                    if let lock, (lock-end).length < 0.85 { break }
                    if room.bamboo.contains(where:{ ($0-end).length < 0.54 }) { break }
                    if step.isMultiple(of:4) {
                        path.move(to:pos(end-velocity*(0.018)))
                        path.addLine(to:pos(end))
                    }
                }
                let tip = pos(lock ?? end)
                let r: CGFloat = lock == nil ? 12 : 32
                if lock != nil { sight.strokeColor = .systemMint }
                path.addEllipse(in:CGRect(x:tip.x-r,y:tip.y-r,width:2*r,height:2*r))
            }
            sight.path = path
            sightEdge.path = path
        }
        if (room.dash > 0 || room.sprinting) && !calm {
            history.append(target)
            if history.count > 9 { history.removeFirst() }
            let path = CGMutablePath()
            path.addLines(between:history)
            ribbon.strokeColor = trailColor ?? .systemMint
            ribbon.path = path
            ribbon.alpha = trailColor != nil ? (room.dash > 0 ? 0.92 : 0.65) : (room.dash > 0 ? 0.58 : 0.24)
        } else if !history.isEmpty {
            history.removeAll(keepingCapacity:true)
            ribbon.run(.fadeOut(withDuration:0.14))
        }
        player.color = .systemRed
        player.colorBlendFactor = t < hurtUntil ? 0.62 : 0
        player.alpha = room.veiled ? 0.57 : room.immunity > 0 ? 0.68 : 1
        let f = preview ?? room.facing
        let side = abs(f.x) > abs(f.y) ? (f.x < 0 ? "west" : "east") : (f.y < 0 ? "north" : "south")
        let state = room.dash > 0 ? "dash" : room.animation > 0 ? (room.swing == .slash ? "slash" : "throw") : room.moving ? "run" : "idle"
        let frame: Int
        switch state {
        case "dash": frame = min(3,Int((0.16-room.dash)*25))
        case "throw","slash": frame = min(4,Int((0.24-room.animation)*20))
        case "run": frame = Int(t*(room.sprinting ? 19 : 13))%runFrames(side)
        default: frame = calm ? 0 : Int(t*4)%4
        }
        player.xScale = room.fighter == .ronin && side == "west" ? -1 : 1
        if room.fighter == .ronin && room.dash <= 0 && t < parryUntil {
            player.texture = heroTexture(side,"parry",min(3,Int((0.24+t-parryUntil)*16)))
        } else if room.fighter == .ronin && room.dash <= 0 && t < hurtUntil {
            player.texture = heroTexture(side,"hurt",min(2,Int((0.18+t-hurtUntil)*16)))
        } else if room.fighter == .ronin && room.sprinting && state == "run" {
            player.texture = heroTexture(side,"sprint",frame)
        } else if room.fighter == .ronin && room.charged && state == "idle" {
            player.texture = heroTexture(side,"charge",calm ? 0 : Int(t*8)%4)
        } else {
            player.texture = heroTexture(side,state,frame)
        }
        let sign: CGFloat = side == "west" ? -1 : 1
        raised.isHidden = !room.sprinting || state != "run" || room.fighter != .ink
        raised.position = CGPoint(x:sign*20,y:calm ? 0 : sin(t*19)*3)
        raised.zRotation = sign*(calm ? 0.32 : 0.32+0.09*sin(t*19))
        player.zRotation = room.sprinting && !calm ? -sign*0.12 : 0
        let guide = room.waypoint-room.hero
        let direction = guide.unit
        for (i,dot) in dots.enumerated() {
            let d = 0.9+Double(i)*0.48
            dot.position = pos(room.hero+direction*d)
            dot.isHidden = !room.following || preview != nil || d > guide.length || i > 3
            dot.alpha = 1-Double(i)*0.06
        }
        var boss = "", percent = 0
        for (i,g) in room.guards.enumerated() {
            let a = actors[i], w = warnings[i], b = bars[i]
            if g.hp <= 0 { defeat(g,index:i) } else { defeated.remove(i) }
            a.isHidden = g.hp <= 0 || !room.visible(g)
            w.isHidden = g.wind <= 0
            a.alpha = room.opacity(g)
            if let label = wardLabels[i] {
                label.isHidden = a.isHidden
                let title = g.shieldWait > 0 || g.wind > 0 ? "OPEN" : "◆"
                if label.text != title { label.text = title }
                label.fontColor = title == "OPEN" ? .systemYellow : .white
                let halfWidth = size.width*eye.xScale*0.5
                let point = pos(g.at)
                if abs(point.x-eye.position.x) > halfWidth || abs(point.y-eye.position.y) > 215 { label.isHidden = true }
                let inset = max(0,halfWidth-122)
                label.position.x = min(eye.position.x+inset,max(eye.position.x-inset,point.x))
                label.position.y = point.y-eye.position.y > 54 ? point.y-51 : point.y+48
            }
            b.isHidden = a.isHidden
            guard !a.isHidden else { continue }
            let walking = (lastGuard[i]-g.at).length > 0.001 || g.retreat > 0
            lastGuard[i] = g.at
            animate(g,index:i,walking:walking)
            a.position = pos(g.at)
            let facing: CGFloat = room.hero.x < g.at.x ? -1 : 1
            a.xScale = g.kind == .guardian ? -facing : facing
            a.colorBlendFactor = max(0,g.flash*3)
            b.position = CGPoint(x:a.position.x-22,y:a.position.y+(g.kind.boss ? 69 : 37))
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
                let parry = !shot.friendly && (shot.at-room.hero).length < 2.65
                s.setScale(parry || shot.returned ? 1.26 : shot.friendly && dyes[3] != nil ? 1.16 : 1)
                s.zRotation = t*9
                s.color = shot.returned || shot.echo ? .systemMint : shot.friendly ? (dyes[3] ?? .white) : parry ? .systemYellow : .orange
                s.colorBlendFactor = 0.87
            }
        }
        if let step = room.lesson, lastLesson != step {
            lastLesson = step
            lessonChanged(step)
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
        debt += room.gameTime(min(dt,0.1))
        while debt >= 1/60.0 {
            room.tick(1/60,assist:assist)
            debt -= 1/60
        }
        paint()
        // Trail.tick stops at zero life. Let SpriteKit finish showing the last hit.
        if room.life <= 0 {
            defeatTime += min(dt,0.1)
            if defeatTime < 0.65 { return }
        }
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
            if room.victory { sound.play(room.stage%3 == 2 ? "victory" : "shrine") }
            finish(room.victory)
        }
    }
}
