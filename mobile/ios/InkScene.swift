import SpriteKit
import AVFoundation

enum InkArt {
    static let root = (Bundle.main.resourceURL ?? Bundle.main.bundleURL).appendingPathComponent("assets")
    static func image(_ name: String) -> UIImage {
        UIImage(contentsOfFile:root.appendingPathComponent(name).path) ?? UIImage()
    }
    static func ink(_ name: String) -> UIImage { image("living-ink/"+name+".png") }

    // Tint the red mask and dark fabric independently on the original animation frames.
    // This work happens once in the texture cache, never on the render loop.
    static func costume(_ image: UIImage, dyes: [Int:UIColor]) -> UIImage {
        guard dyes[0] != nil || dyes[1] != nil, let cg = image.cgImage else { return image }
        let w = cg.width, h = cg.height
        guard let ctx = CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:w*4,
            space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue | CGBitmapInfo.byteOrder32Big.rawValue),
              let bytes = ctx.data?.assumingMemoryBound(to:UInt8.self) else { return image }
        ctx.draw(cg,in:CGRect(x:0,y:0,width:w,height:h))
        for slot in 0...1 {
            guard let dye = dyes[slot] else { continue }
            var r: CGFloat = 0, g: CGFloat = 0, b: CGFloat = 0, a: CGFloat = 0
            dye.getRed(&r,green:&g,blue:&b,alpha:&a)
            for i in stride(from:0,to:w*h*4,by:4) where bytes[i+3] > 128 {
                let red = Int(bytes[i]), green = Int(bytes[i+1]), blue = Int(bytes[i+2])
                if slot == 1 ? (red > green*2 && red > blue*2 && red > 65) : (max(red,green,blue) < 50 && red > 2) {
                    let light = min(CGFloat(bytes[i+3]),slot == 1 ? CGFloat(red) : CGFloat(red*3+24))
                    bytes[i] = UInt8(clamping:Int(r*light))
                    bytes[i+1] = UInt8(clamping:Int(g*light))
                    bytes[i+2] = UInt8(clamping:Int(b*light))
                }
            }
        }
        return ctx.makeImage().map { UIImage(cgImage:$0) } ?? image
    }
    // Kite has a separate silhouette and pose set. The same renderer supplies the wardrobe preview.
    static func kite(side: String, pose: String, frame: Int, dyes: [Int:UIColor]) -> UIImage {
        let format = UIGraphicsImageRendererFormat()
        format.scale = 2
        return UIGraphicsImageRenderer(size:CGSize(width:112,height:112),format:format).image { canvas in
            let ctx = canvas.cgContext
            let outline = UIColor(red:0.07,green:0.10,blue:0.18,alpha:1)
            let paper = UIColor(red:1,green:0.91,blue:0.67,alpha:1)
            let straw = UIColor(red:0.75,green:0.49,blue:0.25,alpha:1)
            let coat = dyes[0] ?? UIColor(red:0.22,green:0.29,blue:0.70,alpha:1)
            let band = dyes[1] ?? UIColor(red:0.82,green:0.24,blue:0.55,alpha:1)
            let lash = dyes[2] ?? UIColor(red:1,green:0.67,blue:0.84,alpha:1)
            let north = side == "north"
            let profile = side == "east" || side == "west"
            let stride = pose == "run" ? cos(CGFloat(frame)*CGFloat.pi/3)*11 : 0
            let bob = pose == "run" ? abs(stride)*0.23 : pose == "idle" ? CGFloat(frame % 3)*0.55 : 0
            let attack = pose == "slash" || pose == "throw"
            let windup = attack && frame < 2
            let offset: CGFloat = profile ? 6 : 0
            if side == "west" {
                ctx.translateBy(x:112,y:0)
                ctx.scaleBy(x:-1,y:1)
            }
            ctx.translateBy(x:0,y:-bob)
            if pose == "dash" {
                ctx.translateBy(x:profile ? 14 : 0,y:5)
                ctx.rotate(by:profile ? 0.23 : 0)
            }
            func shape(_ points: [(CGFloat,CGFloat)], _ color: UIColor) {
                ctx.beginPath()
                ctx.addLines(between:points.map { CGPoint(x:$0.0,y:$0.1) })
                ctx.closePath()
                ctx.setFillColor(color.cgColor)
                ctx.fillPath()
            }
            func line(_ points: [(CGFloat,CGFloat)], _ color: UIColor, width: CGFloat) {
                ctx.beginPath()
                ctx.addLines(between:points.map { CGPoint(x:$0.0,y:$0.1) })
                ctx.setStrokeColor(color.cgColor)
                ctx.setLineCap(.round)
                ctx.setLineJoin(.round)
                ctx.setLineWidth(width)
                ctx.strokePath()
            }
            // Separate boots, two coat tails and a long asymmetric sash keep the silhouette readable.
            line([(49,72),(47-stride,87),(40-stride,91)],outline,width:10)
            line([(61,72),(64+stride,88),(70+stride,91)],outline,width:10)
            line([(46-stride,86),(40-stride,90)],paper,width:3)
            line([(64+stride,87),(70+stride,90)],paper,width:3)
            let flutter = pose == "dash" ? -11 : stride*0.6
            shape([(49,54),(30,67),(14,79+flutter),(30,83+flutter),(52,66)],band)
            shape([(39,43),(66,41),(77,57),(78+stride*0.3,84),(58,77),(43-stride*0.3,86),(36,66)],outline)
            shape([(42,46),(64,44),(73,57),(74+stride*0.3,80),(59,72),(46-stride*0.3,81),(40,65)],coat)
            line([(44,61),(57,65),(70,59)],paper,width:3)
            if !north { line([(54+offset,48),(48+offset,61),(52+offset,73)],band,width:3) }
            let forearm: [(CGFloat,CGFloat)] = windup ? [(68,50),(80,40),(72,33)] :
                attack ? [(67,51),(81,54),(90,48)] : [(65,51),(74+stride*0.3,60),(76+stride*0.3,66)]
            line(forearm,outline,width:10)
            line(forearm,paper,width:5)
            if pose == "slash" && !windup {
                let arc = [CGPoint(x:89,y:48),CGPoint(x:103,y:44),CGPoint(x:108,y:28-CGFloat(frame)*2),CGPoint(x:96,y:23)]
                let curve = CGMutablePath()
                curve.move(to:arc[0])
                curve.addCurve(to:arc[3],control1:arc[1],control2:arc[2])
                ctx.addPath(curve)
                ctx.setStrokeColor(outline.cgColor)
                ctx.setLineWidth(6)
                ctx.strokePath()
                ctx.addPath(curve)
                ctx.setStrokeColor(lash.cgColor)
                ctx.setLineWidth(3)
                ctx.strokePath()
            } else if pose != "throw" {
                let grip = forearm[forearm.count-1]
                line([grip,(grip.0+6,grip.1+6),(grip.0+4,grip.1+13),(grip.0-3,grip.1+11)],lash,width:2.5)
            }
            shape([(40+offset,28),(66+offset,28),(68+offset,42),(57+offset,49),(43+offset,43)],outline)
            if !north {
                shape([(43+offset,33),(65+offset,33),(64+offset,41),(56+offset,45),(45+offset,40)],band)
                line(profile ? [(57+offset,36),(62+offset,37)] : [(48,37),(63,37)],paper,width:2.5)
            }
            // A broad conical hat and its lit brim identify Kite from any direction.
            let tip: CGFloat = 54+offset
            let brim: CGFloat = north ? 35 : 32
            shape([(25+offset,brim),(tip-4,13),(tip+4,13),(82+offset,brim),(68+offset,brim+7),(40+offset,brim+7)],outline)
            shape([(30+offset,brim-1),(tip,16),(77+offset,brim-1),(67+offset,brim+3),(43+offset,brim+3)],paper)
            shape([(tip,16),(77+offset,brim-1),(67+offset,brim+3),(tip+1,brim+2)],straw)
            line([(31+offset,brim-1),(55+offset,brim+3),(76+offset,brim-1)],band,width:2.5)
        }
    }

    // Original fox courier. Stride, trailing scarf and throwing arm share a six-frame cycle.
    static func courier(_ frame: Int) -> UIImage {
        let format = UIGraphicsImageRendererFormat()
        format.scale = 2
        return UIGraphicsImageRenderer(size:CGSize(width:110,height:110),format:format).image { canvas in
            let ctx = canvas.cgContext
            let ink = UIColor(red:0.055,green:0.09,blue:0.15,alpha:1)
            let silk = UIColor(red:0.05,green:0.9,blue:0.79,alpha:1)
            let ivory = UIColor(red:1,green:0.94,blue:0.78,alpha:1)
            let phase = CGFloat(frame)*CGFloat.pi/3
            let stride = frame < 6 ? cos(phase)*12 : 4
            func oval(_ x: CGFloat,_ y: CGFloat,_ w: CGFloat,_ h: CGFloat,_ color: UIColor) {
                ctx.setFillColor(color.cgColor)
                ctx.fillEllipse(in:CGRect(x:x,y:y,width:w,height:h))
            }
            func shape(_ points: [(CGFloat,CGFloat)],_ color: UIColor) {
                ctx.beginPath()
                ctx.addLines(between:points.map { CGPoint(x:$0.0,y:$0.1) })
                ctx.closePath()
                ctx.setFillColor(color.cgColor)
                ctx.fillPath()
            }
            oval(38-stride,78,17,10,ink)
            oval(56+stride,77,18,11,ink)
            ctx.translateBy(x:0,y:frame == 6 ? 4 : -abs(stride)*0.22)
            let tail = 39+sin(phase)*8
            shape([(46,57),(25,55),(3,tail),(15,tail+20),(43,69)],silk)
            shape([(48,62),(21,66),(9,79),(46,69)],.systemTeal)
            oval(32,30,52,55,ink)
            shape([(36,57),(30,15),(54,32),(68,34),(85,17),(83,58)],ink)
            shape([(40,47),(35,23),(55,37),(68,39),(81,25),(80,48),(87,54),(66,65),(46,57)],ivory)
            shape([(45,42),(62,47),(60,53),(51,52)],ink)
            shape([(70,47),(80,41),(77,51),(69,53)],ink)
            shape([(59,56),(71,56),(66,61)],.systemRed)
            shape([(35,55),(62,68),(80,61),(69,74),(34,65)],silk)
            oval(35-stride,64,15,12,.systemTeal)
            let hand: CGFloat = frame == 6 ? 71 : frame == 7 ? 89 : 70+stride
            let y: CGFloat = frame == 6 ? 29 : frame == 7 ? 58 : 66
            oval(hand,y,13,13,ink)
            oval(hand+3,y+3,7,7,.systemOrange)
        }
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
    private var courier = [SKTexture]()
    private var lastGuard = [Point]()
    private let raised = SKShapeNode()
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
    private var kiteFrames = [String:UIImage]()
    func kiteFrame(_ side: String, _ pose: String, _ frame: Int) -> UIImage {
        let key = "kite/\(side)/\(pose)/\(frame)"
        if let image = kiteFrames[key] { return image }
        let image = InkArt.kite(side:side,pose:pose,frame:frame,dyes:dyes)
        kiteFrames[key] = image
        return image
    }
    private func heroTexture(_ side: String, _ pose: String, _ frame: Int) -> SKTexture {
        guard room.fighter == .kite else {
            return texture("characters/player/\(side)/\(pose)/ninja_\(side)_\(pose)_0\(frame+1)")
        }
        let key = "kite/\(side)/\(pose)/\(frame)"
        if let found = cache[key] { return found }
        let sprite = SKTexture(image:kiteFrame(side,pose,frame))
        cache[key] = sprite
        return sprite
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
        if room.guards.contains(where:{ $0.runner }) {
            courier = (0..<8).map { SKTexture(image:InkArt.courier($0)) }
        }
        for g in room.guards {
            lastGuard.append(g.at)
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
            if g.runner || g.reflects {
                let label = SKLabelNode(fontNamed:"AvenirNext-Bold")
                label.text = g.reflects ? "MIRROR" : "RUNNER"
                label.fontSize = 14
                label.fontColor = .white
                let plate = SKShapeNode(rectOf:CGSize(width:128,height:23),cornerRadius:10)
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
        shade.color = .cyan
        shade.colorBlendFactor = 0.38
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
        ribbon.lineWidth = 5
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
        side == "south" || side == "west" ? 5 : 6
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
        SKTexture.preload(Array(cache.values)+courier) { DispatchQueue.main.async { completion() } }
    }

    override func didChangeSize(_ oldSize: CGSize) {
        eye.setScale(440/max(1,size.height))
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
        if key == "smoke" || key == "cleaveWard" {
            sound.play(key == "smoke" ? "dash" : "break_seal")
            let veil = SKSpriteNode(texture:texture("living-ink/dash-smoke"),size:CGSize(width:126,height:126))
            veil.position = pos(p)
            add(veil,5)
            if !calm { veil.run(.scale(to:1.6,duration:0.4)) }
            veil.run(.sequence([.fadeOut(withDuration:0.55),.removeFromParent()]))
            return
        }
        if key == "slash" && room.fighter == .kite {
            let lash = SKShapeNode()
            let origin = pos(p)
            let v = room.facing
            let tip = pos(p+v*room.reach)
            let path = CGMutablePath()
            path.move(to:origin)
            path.addQuadCurve(to:tip,control:pos(p+v*(room.reach*0.6)+Point(x:v.y,y:-v.x)*1.1))
            lash.path = path
            lash.lineWidth = 4
            lash.lineCap = .round
            lash.strokeColor = dyes[2] ?? .systemMint
            lash.glowWidth = 2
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
        if key == "slash", let dye = dyes[2] { sprite.color = dye; sprite.colorBlendFactor = 0.8 }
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
        eye.position.x += (target.x-eye.position.x)*lag
        eye.position.y += (target.y-eye.position.y)*lag
        player.position = target
        shade.isHidden = room.echo == nil
        if let echo = room.echo {
            shade.position = pos(echo.origin)
            if room.fighter == .kite {
                let aim = echo.direction
                let side = abs(aim.x) > abs(aim.y) ? (aim.x < 0 ? "west" : "east") : (aim.y < 0 ? "north" : "south")
                shade.texture = heroTexture(side,"idle",0)
            }
            shade.alpha = min(1,echo.time*4)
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
                for step in 1...Int(room.range*4) {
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
            ribbon.alpha = room.dash > 0 ? 0.58 : 0.24
        } else if !history.isEmpty {
            history.removeAll(keepingCapacity:true)
            ribbon.run(.fadeOut(withDuration:0.14))
        }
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
        player.texture = heroTexture(side,state,frame)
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
            a.isHidden = g.hp <= 0 || !room.visible(g)
            w.isHidden = g.wind <= 0
            a.alpha = room.opacity(g)
            if let label = wardLabels[i] {
                label.isHidden = a.isHidden
                let title = g.reflects ? (g.shieldWait > 0 || g.wind > 0 ? "OPEN" : "MIRROR") : "RUNNER"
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
            let phase = t*(g.runner ? 16 : 11)+Double(i)
            if g.runner {
                let stride = walking && !calm ? Int(phase)%6 : 1
                a.texture = courier[g.wind > 0 ? 6 : g.striking > 0 ? 7 : stride]
            } else if !g.kind.boss && g.kind != .target {
                let ranged = g.kind == .ranged
                let rest = walking && (calm || sin(phase) > 0) ? "move" : "idle"
                let attack = g.striking > 0 ? (ranged ? "fire" : "attack_01") : rest
                let pose = g.flash > 0 ? "hurt" : g.wind > 0 ? (ranged ? "aim" : "windup") : attack
                a.texture = texture("characters/enemies/enemy_"+g.kind.rawValue+"_"+pose)
            }
            a.position = pos(g.at)
            let facing: CGFloat = room.hero.x < g.at.x ? -1 : 1
            a.xScale = facing
            if !calm && g.kind != .target {
                let lunge = max(0,g.striking/0.18)
                a.position.y += walking ? abs(sin(phase))*4 : sin(t*4+Double(i))*1.4
                a.position.x += facing*lunge*7
                a.zRotation = facing*(g.wind > 0 ? 0.12 : -lunge*0.22)
                a.yScale = g.wind > 0 ? 0.93 : 1+lunge*0.07
            } else { a.zRotation = 0; a.yScale = 1 }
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
                let parry = !shot.friendly && (shot.at-room.hero).length < 2.65
                s.setScale(parry || shot.returned ? 1.26 : 1)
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
