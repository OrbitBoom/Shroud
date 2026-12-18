import Foundation

@main struct TrailChecks {
    static func storyProgress(_ levels: [TrailMap]) throws {
        let east = Point(x:1,y:0)
        func advance(_ room: Trail,_ ticks: Int) {
            for _ in 0..<ticks { room.tick(1/60,assist:false) }
        }
        func duel(_ plan: Trail.Plan = .pursuit,_ item: Trail.Boost? = nil) -> Trail {
            let r = Trail(levels[0],stage:1,pace:1,gift:item?.rawValue ?? -1,plan:plan)
            r.guards = [r.guards[0]]
            r.guards[0].at = r.hero+east*1.45
            r.guards[0].rest = 100
            r.bamboo = []
            r.route()
            return r
        }
        var ledger = Trail.Ledger()
        precondition(ledger.score(.risk) == 50 && ledger.marks(.risk).isEmpty)
        ledger.claim(.blessing,for:1)
        ledger.claim(.blade,for:1)
        precondition(ledger.score(.risk) == 38 && ledger.history.count == 1)
        let sprint = duel()
        let victim = sprint.guards[0]
        let initialHP = victim.hp
        sprint.sprinting = true
        sprint.act(.dash,aim:east)
        sprint.clearAim()
        advance(sprint,10)
        precondition(victim.hp == initialHP-1)
        let ordinary = duel()
        ordinary.act(.dash,aim:east)
        advance(ordinary,10)
        precondition(ordinary.guards[0].hp == initialHP)
        precondition((0..<18).compactMap { Trail.boss(at:$0) } == [.guardian,.duelist,.keeper,.guardian,.duelist,.warden])
        var legacyRonin = StorySave()
        legacyRonin.lit = 2
        legacyRonin.recruitAt = 2
        legacyRonin.chestSteps = [2:2]
        precondition(legacyRonin.hasRonin)
        var veteran = StorySave()
        veteran.lit = 9
        veteran.recruited = nil
        let veteranData = try JSONEncoder().encode(veteran)
        precondition(StorySave.decode(veteranData)?.hasRonin == true)
        for roll in 0..<100 {
            var reward = StorySave()
            reward.lit = 9
            precondition(!reward.hasRonin && reward.open(roninRoll:roll) != nil)
            precondition(reward.hasRonin == (roll < 10))
            reward.seenBiomes = [.snow,.wind]
            reward.introductions = ["runner","mirror"]
            let data = try JSONEncoder().encode(reward)
            let copy = StorySave.decode(data)
            precondition(copy?.hasRonin == reward.hasRonin && copy?.introductions == reward.introductions && copy?.seenBiomes == reward.seenBiomes)
        }
        var prizes = StorySave()
        var loss = Trail.Reading()
        loss.rules = 6
        let session = UUID()
        precondition(prizes.finishMatch(loss,mastered:false,session:session,roll:3,roninRoll:10)?.rare == nil)
        precondition(!prizes.hasRonin)
        let rare = prizes.finishMatch(loss,mastered:false,session:session,roll:2,roninRoll:9)?.rare
        precondition(prizes.hasRonin)
        precondition(rare != nil && prizes.collection == [rare!] && rare! >= 10)
        precondition(prizes.finishMatch(loss,mastered:false,session:session,roll:99)?.coin == true)
        precondition(prizes.trainingPoints == 1 && prizes.coinPieces == 0)
        var victory = loss
        victory.won = true
        precondition(prizes.finishMatch(victory,mastered:false,session:session,roll:12)?.rare == nil)
        precondition(prizes.trainingPoints == 2)
        for _ in 0..<4 {
            precondition(prizes.finishMatch(victory,mastered:false,session:session,roll:11)?.rare != nil)
        }
        precondition(Set(prizes.collection) == Set(10..<15))
        precondition(prizes.finishMatch(victory,mastered:false,session:session,roll:0)?.rare == nil)
        let encodedPrizes = try JSONEncoder().encode(prizes)
        precondition(StorySave.decode(encodedPrizes)?.trainingPoints == 7)
        let danger = duel()
        danger.life = 2
        danger.act(.slash)
        let pressure = danger.result.evidence!
        precondition(pressure.contains { $0.trait == .risk && $0.positive })
        ledger.apply(2,title:"Risk",votes:pressure,note:"")
        precondition(ledger.score(.risk) == 50)
        ledger.claim(.blade,for:3)
        precondition(ledger.score(.risk) == 63)
        var weather = Trail.Reading()
        weather.combatThrows = 2
        weather.combatCuts = 1
        weather.won = true
        weather.rules = 6
        var testSave = StorySave()
        testSave.record(weather,mastered:false)
        precondition(testSave.terrain(1,dusk:false) == .wind && testSave.terrain(0,dusk:false) == .garden)
        weather.stage = 1
        weather.won = false
        weather.combatThrows = 0
        weather.dashCount = 30
        precondition(Trail.Biome.response(to:weather) == nil)
        weather.dangerDashes = 2
        precondition(Trail.Biome.response(to:weather) == .snow)
        testSave.record(weather,mastered:false)
        precondition(testSave.forecast == .wind)
        weather.dangerDashes = 0
        weather.alertRoute = false
        precondition(Trail.Biome.response(to:weather) == .marsh)
        weather.assisted = true
        precondition(Trail.Biome.response(to:weather) == nil)
        let dodge = duel()
        dodge.guards[0].wind = 0.5
        dodge.guards[0].aim = dodge.hero
        dodge.act(.dash)
        precondition(dodge.result.dangerDashes == 1)
        let hit = Trail.Vote(.fortitude,true,"Return")
        let lost = Trail.Vote(.fortitude,false,"Overcommit")
        ledger.apply(1,title:"Test",votes:[hit],note:"")
        precondition(ledger.score(.fortitude) == 58)
        for _ in 1...70 { ledger.apply(1,title:"Test",votes:[lost],note:"") }
        precondition(ledger.score(.fortitude) == 42 && ledger.history.count == 60)
        ledger.apply(1,title:"No evidence",votes:[],note:"")
        precondition(ledger.score(.fortitude) == 42)
        ledger.apply(1,title:"Mixed",votes:[hit,hit,lost,lost],note:"")
        precondition(ledger.score(.fortitude) == 50 && ledger.marks(.fortitude)[0].weight == 15)
        let grove = Trail(levels[9],stage:9,pace:1,gift:-1)
        grove.bamboo = [grove.hero+east]
        let end = grove.dashPath(east).last!
        let origin = grove.hero
        grove.act(.dash,aim:east)
        advance(grove,10)
        precondition(end == grove.hero && (end-origin).length < 0.6)
        grove.act(.slash,aim:east)
        precondition(grove.bamboo.isEmpty)
        let thorn = duel()
        let keeper = Trail.Guard(thorn.hero+east,.keeper,20)
        thorn.guards = [keeper]
        keeper.wind = 0.3
        thorn.act(.slash)
        precondition(keeper.wind == 0 && keeper.rest == 1.1 && keeper.hp == 18)
        let chain = Trail.Guard(thorn.hero+east,.duelist,16)
        chain.aim = thorn.hero+east*3
        chain.hp = 8
        thorn.strike(chain)
        precondition(chain.rest == 0.32 && chain.at == chain.aim)
        thorn.strike(chain)
        precondition(chain.rest > 0.6)
        let empty = duel()
        for _ in 1...3 { empty.act(.star,aim:east * -1); advance(empty,28) }
        precondition(empty.reading.combatThrows == 0 && empty.reading.aimed == 3)
        let early = duel()
        let source = early.guards[0]
        source.at = early.hero+east*4
        for i in 1...2 {
            early.immunity = 0
            early.act(.slash)
            advance(early,24)
            early.shots = [Trail.Shot(marked:early.hero,source:source,at:early.hero,velocity:east * -7,life:1,friendly:false)]
            advance(early,1)
            precondition((early.result.opportunities?["parry"] == -1) == (i == 2))
        }
        early.immunity = 0
        early.shots = [Trail.Shot(marked:early.hero,source:source,at:early.hero+east,velocity:east * -7,life:1,friendly:false)]
        early.act(.slash)
        advance(early,1)
        precondition(early.result.opportunities?["parry"] == 1)
        let reentry = duel()
        let guardNode = reentry.guards[0]
        guardNode.at = reentry.hero+east
        for _ in 0..<2 {
            reentry.immunity = 0
            guardNode.rest = 0
            advance(reentry,5)
            reentry.movement = east * -1
            advance(reentry,9)
            reentry.movement = east
            advance(reentry,9)
            reentry.movement = .zero
            advance(reentry,25)
        }
        precondition(reentry.result.opportunities?["cover"] == -1)
        let shelter = duel()
        shelter.bamboo = [shelter.hero+east]
        shelter.shots = [Trail.Shot(marked:shelter.hero+east*2,at:shelter.hero+east*1.5,velocity:east * -7,life:1,friendly:false)]
        advance(shelter,1)
        precondition(shelter.result.evidence!.contains { $0.trait == .fortitude && $0.positive })
        let r = duel(.iron)
        r.act(.star)
        advance(r,36)
        precondition(r.guards[0].mistakes == 1 && r.result.evidence?.isEmpty == true)
        r.act(.slash)
        precondition(r.result.evidence!.contains { $0.trait == .adaptability && $0.positive })
        r.reading.assisted = true
        precondition(r.result.evidence!.isEmpty)
        let spam = duel(.silk)
        for _ in 1...4 { spam.guards[0].at = spam.hero+east; spam.act(.slash); advance(spam,22) }
        precondition(spam.guards[0].mistakes == 1 && spam.result.evidence!.isEmpty)
        for _ in 1...2 { advance(spam,60); spam.guards[0].at = spam.hero+east; spam.act(.slash) }
        precondition(spam.result.evidence!.contains { $0.trait == .adaptability && !$0.positive })
        let reckless = duel()
        let attacker = reckless.guards[0]
        attacker.hp = 30
        attacker.at = reckless.hero+east
        for i in 1...2 {
            attacker.rest = 0
            reckless.immunity = 0
            advance(reckless,12)
            reckless.act(.slash)
            advance(reckless,36)
            precondition(reckless.damageTaken == i)
            let negative = reckless.result.evidence!.contains { !$0.positive && $0.trait == .fortitude }
            precondition(negative == (i == 2))
        }
        let calm = duel()
        calm.guards[0].at = calm.hero+east
        calm.guards[0].rest = 0
        advance(calm,34)
        calm.movement = east * -1
        advance(calm,9)
        calm.movement = .zero
        advance(calm,4)
        calm.act(.slash)
        precondition(calm.reading.escapes == 1 && calm.result.evidence!.contains { $0.positive && $0.trait == .fortitude })
        let smoke = duel(.standard,.smoke_veil)
        smoke.guards[0].rest = 0
        smoke.guards[0].at = smoke.hero+east
        smoke.activate()
        smoke.shots = [Trail.Shot(at:smoke.hero,velocity:.zero,life:1,friendly:false)]
        advance(smoke,550)
        smoke.activate()
        precondition(smoke.damageTaken == 1 && smoke.guards[0].wind == 0 && smoke.duration < 1)
        advance(smoke,60)
        precondition(!smoke.veiled && smoke.guards[0].wind > 0)
        for item in [Trail.Boost.flow,.frenzy,.haste] {
            let test = duel(.standard,item)
            test.guards[0].hp = 20
            test.activate()
            if item == .haste {
                test.movement = east
                advance(test,10)
                precondition(test.hero.x > 4.3)
            } else {
                test.act(.slash)
                if item == .frenzy { precondition(test.attackWait == 0.16) }
                advance(test,22)
                test.act(.star)
                advance(test,8)
                precondition(test.guards[0].hp == (item == .flow ? 15 : 17))
            }
        }
        let suite = "io.orbitboom.story.checks."+UUID().uuidString
        let defaults = UserDefaults(suiteName:suite)!
        defer { defaults.removePersistentDomain(forName:suite) }
        defaults.set(true,forKey:"story.record")
        defaults.set(1,forKey:"trail1.lit")
        var legacy = Trail.Reading()
        legacy.rules = 4
        legacy.won = true
        defaults.set(try JSONEncoder().encode([legacy]),forKey:"story.journal1")
        var saved = StorySave.load(defaults)
        precondition(saved.lit == 1 && saved.rows.count == 1 && saved.recording && saved.ledger.history.isEmpty)
        precondition(saved.crack() && saved.crack() && !saved.crack())
        precondition(saved.claim(.blessing) && !saved.claim(.blade))
        var won = Trail.Reading()
        won.stage = 1
        won.rules = 6
        won.won = true
        won.damage = 0
        won.aimed = 3
        saved.record(won,mastered:false)
        precondition(saved.plan == .iron && saved.lit == 2 && saved.gift == -1)
        precondition(saved.crack() && saved.crack() && !saved.crack())
        precondition(saved.claim(.smoke_veil))
        saved.write(defaults)
        var fail = won
        fail.stage = 2
        fail.won = false
        saved.record(fail,mastered:false)
        saved.record(fail,mastered:false)
        precondition(saved.plan == .respite && saved.gift == Trail.Boost.smoke_veil.rawValue)
        saved.write(defaults)
        precondition(StorySave.load(defaults).plan == .respite)
        defaults.set(Data("invalid".utf8),forKey:StorySave.key)
        saved = StorySave.load(defaults)
        precondition(saved.plan == .iron && saved.gift == Trail.Boost.smoke_veil.rawValue)
        won.stage = 2
        won.aimed = 0
        won.slashes = 6
        saved.record(won,mastered:true)
        saved.record(won,mastered:true)
        precondition(saved.plan == .silk && saved.credits == 2 && saved.seals == [0])
        precondition(saved.crack() && saved.crack() && !saved.crack())
        precondition(saved.claim(.footwork) && !saved.claim(.footwork))
        precondition(saved.ranks[Trail.Boost.footwork.rawValue] == 1)
        for _ in 0..<3 {
            saved.beginRoute()
            let maps = saved.route
            precondition(Set(maps).count == 3)
            for stage in maps {
                saved.write(defaults)
                saved = StorySave.load(defaults)
                precondition(saved.route[saved.leg] == stage)
                saved.finishLeg(stage)
            }
        }
        precondition(saved.voyages == 3 && saved.credits == 3 && saved.lit == 3 && saved.plan == .silk)
        for _ in 0..<3 {
            let item = saved.open()!
            saved.toggle(item)
            precondition(saved.wear[item%5] == item)
        }
        precondition(saved.open() == nil && Set(saved.collection).count == 3)
        saved.write(defaults)
        precondition(StorySave.load(defaults,slot:1).lit == 0)
        testSave.write(defaults,slot:1)
        testSave.erase()
        testSave.write(defaults,purge:true,slot:1)
        precondition(StorySave.load(defaults,slot:1).lit == 1 && StorySave.load(defaults,slot:1).rows.isEmpty)
        precondition(StorySave.load(defaults).collection == saved.collection && !StorySave.load(defaults).rows.isEmpty)
        saved.erase()
        saved.write(defaults,purge:true)
        for key in [StorySave.key,StorySave.backup] {
            let clean = StorySave.decode(defaults.data(forKey:key)!)!
            precondition(clean.lit == 3 && clean.rows.isEmpty && clean.ledger.history.isEmpty && clean.picks.isEmpty && clean.opened == 3)
        }
        precondition(defaults.data(forKey:"story.journal1") == nil)
        // Every active patrol must be navigable, including branches with a quota.
        for i in levels.indices where i > 0 {
            for plan in Trail.Plan.allCases {
                let patrol = Trail(levels[i],stage:i,pace:0,gift:-1,plan:plan)
                patrol.following = true
                for _ in 0..<5400 {
                    patrol.tick(1/60,assist:true)
                    if patrol.victory || patrol.life <= 0 { break }
                }
                precondition(patrol.victory,"\(plan) could not complete \(levels[i].name)")
                precondition(patrol.guards.allSatisfy { !$0.kind.boss || $0.hp == 0 })
            }
            for (index,refuge) in levels[i].checkpoints.enumerated() {
                let test = Trail(levels[i],stage:i,pace:0,gift:-1)
                test.hero = refuge.point
                test.tick(1/60,assist:false)
                precondition(test.checkpoint == nil)
                let quota = refuge.requires.compactMap { levels[i].route_quotas?[$0] }.max()!
                for g in test.guards.prefix(quota) { test.hit(g,100) }
                test.tick(1/60,assist:false)
                precondition(test.checkpoint?.index == index)
                let retry = Trail(levels[i],stage:i,pace:0,gift:-1,resume:test.checkpoint)
                precondition(retry.reading.resumed == true && retry.hero == refuge.point && retry.down == quota)
                retry.following = true
                for _ in 0..<5400 where !retry.victory { retry.tick(1/60,assist:true) }
                precondition(retry.victory && !retry.mastered)
            }
        }
        var trial = StorySave()
        trial.recording = false
        var fresh = Trail.Reading()
        fresh.rules = 6
        fresh.won = true
        fresh.taps = 4
        fresh.evidence = [hit]
        trial.record(fresh,mastered:false)
        precondition(trial.plan == .iron && trial.reason.isEmpty && trial.rows.isEmpty && trial.ledger.history.isEmpty)
        precondition(trial.crack() && trial.crack() && !trial.crack())
        precondition(trial.claim(.blade) && trial.picks.isEmpty)
        let techniques = Trail.Boost.allCases.filter(\.technique)
        let ranks = Dictionary(uniqueKeysWithValues:techniques.map { ($0.rawValue,2) })
        let trained = Trail(levels[1],stage:1,pace:1,gift:-1,ranks:ranks)
        precondition(trained.reach == 3.05 && abs(trained.range-14.7) < 0.001)
        trained.act(.dash)
        precondition(trained.echo?.time == 5 && abs(trained.dashWait-0.64) < 0.001)
        advance(trained,12)
        trained.act(.star,aim:east)
        precondition(trained.attackWait < 0.28 && trained.shots.first!.life > 0.95)
        var fitting = StorySave()
        fitting.dress(slot:1,column:2)
        precondition(fitting.wear.isEmpty)
        fitting.lit = 18
        fitting.flawless = Set(0..<18)
        fitting.voyages = 9
        fitting.opened = 15
        for column in 1...3 {
            for part in 0..<5 {
                let expected = (column-1)*5+part
                precondition(StorySave.look(slot:part,column:column) == expected)
                fitting.dress(slot:part,column:column)
                fitting.dress(slot:part,column:column)
                precondition(fitting.wornColumn(part) == column && fitting.wear[part] == expected)
            }
        }
        fitting.dress(slot:0,column:0)
        fitting.dress(slot:4,column:7)
        fitting.dress(slot:-1,column:1)
        let dressed = try JSONEncoder().encode(fitting)
        precondition(StorySave.decode(dressed)?.wear == [1:11,2:12,3:13,4:14])
        print("Checked all 15 cosmetics, locked previews, restore and save round trip")
        var completed = StorySave()
        completed.lit = 18
        completed.flawless = Set(0..<18)
        completed.voyages = 9
        completed.opened = 3
        precondition(completed.collection == [0,1,2])
        for _ in 3..<15 { precondition(completed.open() != nil) }
        precondition(Set(completed.collection) == Set(0..<15))
        precondition(completed.pending == 0 && completed.open() == nil)
        print("Cleared all 119 patrol variants, six refuge retries and 15 unique relics")
        let all = Set((1..<18).flatMap { Trail.Boost.pair(for:$0) })
        precondition(Trail.Boost.allCases.allSatisfy { $0 == .swift || all.contains($0) })
        for i in 3...5 {
            let roof = Trail(levels[i],stage:i,pace:0,gift:-1)
            precondition(roof.gust(3.9) == .zero && roof.gust(12) == .zero)
            precondition(roof.gust(4).unit == [Point(x:0,y:1),east,Point(x:0,y:-1)][i-3])
        }
        for (stage,map) in levels.enumerated() {
            for dusk in [false,true] {
                for terrain in [Trail.Biome.wind,.snow,.marsh] {
                    let room = Trail(map,stage:stage,pace:0,gift:-1,dusk:dusk,terrain:terrain)
                    precondition(room.biome == terrain && room.result.terrain == terrain.rawValue)
                    if terrain == .wind { precondition(room.gust(5).length > 0) }
                    room.following = true
                    for _ in 0..<7200 {
                        room.tick(1/60,assist:true)
                        if room.victory || room.life <= 0 { break }
                    }
                    precondition(room.victory,"Adaptive weather \(stage) · \(dusk) · \(terrain)")
                }
            }
        }
        print("Cleared 108 adaptive weather crossings")
        print("Passed native profile, adaptation, protection, rewards, migration and checkpoint checks")
    }
    static func nightfall(_ levels: [TrailMap]) throws {
        for fighter in Trail.Fighter.allCases {
            for (i,map) in levels.enumerated() {
                let room = Trail(map,stage:i,pace:0,gift:-1,plan:i%2 == 0 ? .iron : .silk,dusk:true,fighter:fighter)
                precondition(room.hero.x == map.exit[0]+map.exit[2]/2 && room.open(room.shrine) && room.closed.isEmpty)
                precondition(room.biome.rawValue != i/3 && room.remaining == room.guards.count)
                precondition(room.guards.contains { $0.kind == .ranged })
                room.following = true
                for _ in 0..<7200 {
                    room.tick(1/60,assist:true)
                    if room.victory || room.life == 0 { break }
                }
                precondition(room.victory && !room.mastered,"Nightfall \(i) · \(fighter) hp \(room.life) left \(room.remaining)")
            }
        }
        var save = StorySave()
        precondition(save.recording && save.skills.isEmpty && !save.hasRonin && !save.learn(.edge))
        var row = Trail.Reading()
        row.won = true
        row.rules = 6
        row.combatCuts = 0
        row.combatThrows = 4
        save.record(row,mastered:false)
        precondition(save.trainingPoints == 1 && save.plan == .iron)
        precondition(save.rows[0].attemptID != nil)
        let mirrors = Trail(levels[1],stage:1,pace:1,gift:-1,plan:save.plan)
        precondition(mirrors.guards.filter(\.reflects).count >= 2)
        let runners = Trail(levels[1],stage:1,pace:1,gift:-1,plan:.silk)
        precondition(runners.guards.filter(\.runner).count >= 2)
        for i in 1..<18 {
            precondition(!save.claim(.blade))
            precondition(save.crack())
            let resumed = try JSONDecoder().decode(StorySave.self,from:JSONEncoder().encode(save))
            precondition(resumed.reveal == 1 && resumed.recruitAt == save.recruitAt)
            precondition(save.crack() && !save.crack())
            let after = save.trainingPoints
            precondition(save.claim(Trail.Boost.pair(for:i)[0]) && save.trainingPoints == after)
            precondition(!save.hasRonin)
            row.stage = i
            save.record(row,mastered:false)
        }
        precondition(save.lit == 18 && save.nextLevel == 0 && save.trainingPoints == 23)
        row.dusk = true
        for i in 0..<18 {
            row.stage = i
            save.record(row,mastered:false)
            save.record(row,mastered:false)
        }
        precondition(save.storyComplete && save.trainingPoints == 41 && save.ledger.history.count <= 60)
        for skill in Trail.Skill.allCases {
            precondition(save.learn(skill) && save.learn(skill) && !save.learn(skill))
        }
        precondition(save.trainingPoints == 5 && save.ledger.training?[35]?.count == 6)
        let shared = try JSONSerialization.jsonObject(with:save.report()) as! [String:Any]
        precondition(Set(shared.keys) == ["format","consent","report","rows","history","decisions","training"])
        let swift = Trail(levels[0],stage:0,pace:1,gift:-1)
        swift.held = .slash
        swift.aiming = Point(x:1,y:0)
        for _ in 0..<45 { swift.tick(1/60,assist:false) }
        precondition(swift.sprinting && swift.hero.x > 3.5 && swift.reading.sprinted == true)
        swift.act(.dash,aim:swift.aiming)
        swift.clearAim()
        precondition(!swift.sprinting && swift.dash > 0)
        let mirror = Trail(levels[1],stage:1,pace:1,gift:-1,plan:.iron)
        mirror.bamboo = []
        mirror.guards = [mirror.guards.first!]
        mirror.guards[0].at = mirror.hero+Point(x:4,y:0)
        mirror.guards[0].rest = 5
        mirror.act(.star)
        for _ in 0..<16 { mirror.tick(1/60,assist:false) }
        precondition(mirror.shots.contains { !$0.friendly } && mirror.reading.countered == 1)
        mirror.act(.slash)
        for _ in 0..<25 { mirror.tick(1/60,assist:false) }
        precondition(mirror.reading.deflections == 1 && mirror.life == mirror.maxLife)
        // Exercise the same JSON that a consenting player can inspect in Profile.
        if let output = ProcessInfo.processInfo.environment["SHROUD_SYNTHETIC_STORY"] {
            var demo = StorySave()
            demo.record(mirror.result,mastered:false,session:UUID())
            try demo.report().write(to:URL(fileURLWithPath:output),options:.atomic)
        }
        print("Nightfall cleared with both fighters. Sprint, return parry, career, chest and export checks passed.")
    }
    static func main() throws {
        let levels = try TrailMap.load(URL(fileURLWithPath:"data/levels"))
        precondition(levels.count == 18)
        try storyProgress(levels)
        try nightfall(levels)
        for (i,map) in levels.enumerated() {
            let room = Trail(map,stage:i,pace:0,gift:-1)
            precondition(room.open(room.hero) && room.open(room.shrine))
            for g in room.guards { precondition(room.open(g.at), "\(map.name) guard \(g.at)") }
            room.following = true
            for _ in 0..<10800 {
                room.tick(1/60,assist:true)
                if room.victory || room.life <= 0 { break }
            }
            print("Cleared",map.name,Int(room.elapsed*60),"ticks")
            precondition(room.victory && room.remaining == 0)
            let demanding = Trail(map,stage:i,pace:2,gift:-1)
            precondition(demanding.maxLife < room.maxLife)
            precondition(demanding.guards.filter { $0.kind.boss }.count == (i%3 == 2 ? 1 : 0))
            demanding.act(.dash)
            demanding.hurt()
            precondition(demanding.life == demanding.maxLife)
            for _ in 0..<60 { demanding.tick(1/60,assist:false) }
            demanding.hurt()
            let hp = demanding.life
            demanding.hurt()
            precondition(hp == demanding.maxLife-1 && demanding.life == hp)
        }
        for (i,map) in levels.enumerated() {
            guard let fork = map.choices.first else { fatalError("Missing fork") }
            for (branch,r) in fork.branches.enumerated() {
                let run = Trail(map,stage:i,pace:1,gift:-1)
                run.hero = Point(x:r[0]+r[2]/2,y:r[1]+r[3]/2)
                precondition(run.open(run.hero),map.name)
                run.tick(1/60,assist:false)
                precondition(run.reading.alertRoute == (branch == fork.exposed_branch))
                let other = fork.branches[1-branch]
                run.hero = Point(x:other[0]+other[2]/2,y:other[1]+other[3]/2)
                run.tick(1/60,assist:false)
                precondition(run.branch == branch)
                let patrol = Trail.Guard(run.hero,.sword,3)
                run.strike(patrol)
                precondition((patrol.rest < 1.05) == (branch == fork.exposed_branch))
                let guardian = Trail.Guard(run.hero,.guardian,10)
                run.strike(guardian)
                precondition(guardian.rest == (run.stage == 2 && !run.dusk ? 1.05 + 0.32 : 1.05))
            }
        }
        let routed = Trail(levels[0],stage:0,pace:1,gift:-1)
        routed.following = true
        routed.hero = Point(x:12,y:7)
        routed.tick(1/60,assist:false)
        precondition(routed.branch == 0 && routed.reading.alertRoute == nil)
        var safe = Trail.Reading()
        safe.rules = 3
        safe.alertRoute = false
        var risky = safe
        risky.alertRoute = true
        let style = Trail.Style([safe,risky,risky],picks:[1:false])
        precondition(style.total == 2 && style.percent == 50)
        precondition(Trail.Style([],picks:[:]).percent == nil)
        precondition(Trail.Style([risky,safe],picks:[:]).percent == 0)
        precondition(Trail.Style([safe,risky],picks:[:]).percent == 100)
        let duel = Trail(levels[0],stage:0,pace:1,gift:-1)
        duel.guards = [Trail.Guard(Point(x:7,y:15),.ranged,3)]
        let archer = duel.guards[0]
        let extreme = Trail(levels[0],stage:0,pace:3,gift:-1)
        precondition(extreme.maxLife == 2 && extreme.tapRange < duel.tapRange)
        extreme.guards = [archer]
        precondition(extreme.target(nil).lock == nil && extreme.target(Point(x:1,y:0)).lock == archer.at)
        extreme.act(.star)
        precondition(extreme.shots[0].life < 4/15.0)
        duel.facing = Point(x:-1,y:0)
        precondition(duel.target(nil).lock == nil)
        duel.facing = Point(x:1,y:0)
        let loose = Point(x:1,y:0.30)
        precondition(duel.target(loose).lock == archer.at)
        precondition(duel.target(Point(x:0,y:1)).lock == nil)
        duel.aimHelp = false
        precondition(duel.target(loose).direction == loose.unit && duel.target(loose).lock == nil)
        duel.aimHelp = true
        duel.bamboo = [Point(x:5,y:15)]
        precondition(duel.target(loose).lock == nil)
        archer.wind = 0.3
        duel.shots = [Trail.Shot(source:archer,at:Point(x:4.5,y:15),velocity:Point(x:-7,y:0),life:1,friendly:false)]
        duel.act(.slash)
        precondition(archer.wind == 0 && archer.rest >= 1 && duel.reading.cuts == 1)
        advance(duel,16)
        precondition(duel.reading.deflections == 1 && archer.hp == 1 && duel.life == duel.maxLife)
        precondition(duel.reading.aimedHits == 0 && duel.reading.tapHits == 0)
        archer.at = Point(x:6,y:15)
        archer.rest = 0
        advance(duel,3)
        precondition(archer.at.x > 6 && archer.retreat > 0)
        duel.life = 1
        duel.shots = [Trail.Shot(source:archer,at:duel.hero,velocity:.zero,life:1,friendly:false)]
        advance(duel,1)
        precondition(duel.reading.endedBy == .ranged)
        var other = duel.reading
        other.stage = 1
        precondition(Trail.losses(to:.ranged,in:[other,duel.reading,duel.reading]) == 2)
        let fallen = Trail(levels[2],stage:2,pace:2,gift:-1)
        let iron = fallen.guards.last!
        precondition(iron.maxHP == 15)
        let nightIron = Trail(levels[2],stage:2,pace:2,gift:-1,dusk:true)
        precondition(nightIron.guards.first { $0.kind == .guardian }?.maxHP == 23)
        fallen.life = 1
        iron.aim = fallen.hero
        fallen.strike(iron)
        precondition(fallen.reading.endedBy == .guardian)
        precondition(Trail.losses(to:.guardian,in:[fallen.reading,fallen.reading]) == 2)
        let spark = Trail(levels[2],stage:2,pace:2,gift:Trail.Boost.volley.rawValue)
        spark.guards = [Trail.Guard(spark.hero+Point(x:3,y:0),.target,3)]
        spark.bamboo = []
        precondition(spark.target(loose).lock == nil)
        spark.act(.star,aim:Point(x:1,y:0.15))
        advance(spark,16)
        precondition(spark.reading.snaps == 1 && spark.reading.aimedHits == 1 && spark.guards[0].hp == 1)
        let cover = Trail(levels[0],stage:0,pace:0,gift:-1)
        cover.bamboo = [Point(x:4,y:15)]
        cover.shots = [Trail.Shot(at:Point(x:4.3,y:15),velocity:Point(x:-7,y:0),life:1,friendly:false)]
        advance(cover,8)
        precondition(cover.bamboo.isEmpty && cover.shots.isEmpty && cover.life == cover.maxLife)
        let ward = Trail(levels[2],stage:2,pace:2,gift:Trail.Boost.ward.rawValue)
        ward.hurt(by:.guardian)
        precondition(!ward.ward && ward.life == 3)
        ward.immunity = 0
        ward.hurt(by:.guardian)
        precondition(ward.life == 2)
        for stage in 1..<18 {
            precondition(Trail.Boost.pair(for:stage).map(\.aggressive) == [false,true])
        }
        // A marker should predict the actual sliding dash, including a wall and opposing thumb.
        for direction in [Point(x:-1,y:-0.4),Point(x:0,y:1),Point(x:1,y:0)] {
            let dash = Trail(levels[0],stage:0,pace:0,gift:-1)
            dash.held = .dash
            dash.movement = direction.unit * -1
            dash.aiming = direction.unit
            let predicted = dash.dashPath(dash.dashDirection).last!
            dash.act(.dash,aim:dash.aiming)
            dash.clearAim()
            advance(dash,10)
            precondition((predicted-dash.hero).length < 0.001 && dash.open(dash.hero))
        }
        let focus = Trail(levels[0],stage:0,pace:0,gift:-1)
        focus.held = .star
        precondition(focus.gameTime(0.1) == 0.1)
        var seconds = 0.1
        for _ in 0..<70 { seconds += focus.gameTime(1/60) }
        precondition(abs(seconds-(0.1+70.0/60-0.425)) < 0.00001 && focus.reading.focused == true)
        focus.clearAim()
        focus.held = .star
        precondition(focus.gameTime(0.3) == 0.3)
        focus.cancelAim = true
        precondition(focus.gameTime(1) == 1)
        focus.clearAim()
        focus.focusEnabled = false
        focus.held = .star
        precondition(focus.gameTime(3) == 3 && focus.gameTime(0.5) == 0.5)
        let oldFighter = try! JSONDecoder().decode(Trail.Fighter.self,from:Data("\"Kite\"".utf8))
        precondition(oldFighter == .ronin)
        let dojo = Trail(.dojo,stage:0,pace:0,gift:-1)
        dojo.beginLesson()
        let east = Point(x:1,y:0), west = Point(x:-1,y:0)
        func advance(_ room: Trail,_ ticks: Int) {
            for _ in 0..<ticks { room.tick(1/60,assist:false) }
        }
        dojo.movement = east
        advance(dojo,6)
        precondition(dojo.lesson == 0)
        advance(dojo,8)
        dojo.movement = .zero
        precondition(dojo.lesson == 1)
        dojo.act(.slash,aim:west)
        advance(dojo,24)
        precondition(dojo.lesson == 1 && dojo.reading.contacts == 0)
        dojo.act(.slash,aim:east)
        advance(dojo,1)
        precondition(dojo.lesson == 2)
        dojo.act(.star)
        advance(dojo,30)
        precondition(dojo.lesson == 3)
        let origin = dojo.hero
        dojo.movement = west
        dojo.act(.dash,aim:east)
        advance(dojo,11)
        dojo.movement = .zero
        precondition(dojo.lesson == 4 && dojo.echo?.origin == origin && dojo.hero.x > origin.x+2.8)
        dojo.act(.star,aim:west)
        advance(dojo,24)
        precondition(dojo.lesson == 5 && dojo.echo == nil && dojo.reading.aimed == 1)
        precondition(!dojo.victory && !dojo.mastered)
        let practiceHP = dojo.life
        advance(dojo,126)
        precondition(dojo.life == practiceHP && dojo.lesson == 5)
        for _ in 0..<180 where dojo.lesson == 5 {
            if dojo.shots.contains(where:{ !$0.friendly && ($0.at-dojo.hero).length < 1.6 }) { dojo.act(.slash) }
            advance(dojo,1)
        }
        precondition(dojo.lesson == 6 && dojo.reading.deflections == 1 && dojo.life == practiceHP)
        dojo.activate()
        precondition(dojo.lesson == 7 && dojo.duration == 10)
        dojo.inspectedMap()
        dojo.following = true
        advance(dojo,180)
        precondition(dojo.lesson == 9 && !dojo.victory && !dojo.following)
        let shadow = Trail(levels[0],stage:0,pace:0,gift:-1)
        shadow.act(.dash,aim:Point(x:0,y:-1))
        advance(shadow,12)
        shadow.guards[0].at = Point(x:4,y:15)
        shadow.act(.slash,aim:east)
        shadow.movement = west
        advance(shadow,24)
        precondition(shadow.guards[0].hp == 0 && shadow.reading.contacts == 0)
        let windy = Trail(levels[0],stage:0,pace:1,gift:-1,terrain:.wind)
        windy.guards = [Trail.Guard(windy.hero+east*3,.sword,2)]
        precondition(windy.target(nil).lock != nil && windy.target(east).lock != nil)
        windy.elapsed = 5
        precondition(windy.target(nil).lock == nil && windy.target(east).lock == nil)
        windy.guards[0].at = windy.hero+east
        precondition(windy.target(nil).lock != nil)
        windy.elapsed = 12
        precondition(windy.target(east).lock != nil)
        let roof = Trail(levels[3],stage:3,pace:0,gift:-1)
        precondition(roof.wind == .zero)
        roof.elapsed = 4
        roof.act(.star,aim:east)
        advance(roof,8)
        precondition(roof.shots.first!.velocity.y > 0)
        let mist = Trail(levels[6],stage:6,pace:0,gift:-1)
        precondition(!mist.visible(mist.guards.last!))
        let grove = Trail(levels[9],stage:9,pace:0,gift:-1)
        grove.bamboo = [grove.hero+east]
        grove.act(.slash,aim:east)
        precondition(grove.bamboo.isEmpty)
        let ice = Trail(levels[12],stage:12,pace:0,gift:-1)
        ice.movement = east
        advance(ice,12)
        ice.movement = .zero
        let before = ice.hero.x
        advance(ice,3)
        precondition(ice.hero.x > before)
        advance(ice,15)
        precondition(ice.hero.x > before + 0.87)
        let buffered = Trail(levels[15],stage:15,pace:0,gift:-1)
        buffered.act(.dash,aim:east)
        buffered.act(.star,aim:west)
        buffered.act(.slash)
        precondition(buffered.reading.aimed == 0 && buffered.echo?.time == 5)
        advance(buffered,11)
        precondition(buffered.reading.aimed == 1 && buffered.reading.slashes == 0)
        precondition(buffered.echo?.direction == west && buffered.followUp == nil)
        let old = try JSONDecoder().decode(Trail.Reading.self,from:JSONEncoder().encode(Trail.Reading()))
        precondition(old.rules == nil && buffered.reading.rules == 6)
        let manual = Trail(levels[0],stage:0,pace:0,gift:-1)
        manual.act(.star,aim:Point(x:0,y:-3))
        precondition(manual.shots[0].velocity == Point(x:0,y:-15))
        manual.act(.star)
        precondition(manual.reading.taps == 0 && manual.reading.aimed == 1)
        for _ in 0..<45 { manual.tick(1/60,assist:false) }
        manual.facing = (manual.guards[0].at-manual.hero).unit
        manual.act(.star)
        for _ in 0..<20 { manual.tick(1/60,assist:false) }
        precondition(manual.reading.tapHits == 1 && manual.reading.aimedHits == 0)
        let copy = try JSONDecoder().decode(Trail.Reading.self,from:JSONEncoder().encode(manual.reading))
        precondition(!copy.assisted && copy.aimed == 1 && copy.tapHits == 1)
        let seal = Trail(levels[2],stage:2,pace:0,gift:-1)
        seal.reading.aimedHits = 1
        precondition(!seal.mastered)
        seal.victory = true
        precondition(seal.mastered)
        let first = Trail(levels[0],stage:0,pace:0,gift:-1)
        first.following = true
        for _ in 0..<120 { first.tick(1/60,assist:false) }
        precondition(first.remaining == 3)
        first.act(.slash)
        precondition(first.remaining == 2)
        precondition(first.reading.assisted && first.reading.contacts == 1)
        first.act(.star)
        precondition(first.shots.isEmpty)
        let last = Trail(levels[17],stage:17,pace:2,gift:1)
        precondition(last.maxLife == 5)
        if let warden = last.guards.last {
            warden.aim = last.hero
            last.strike(warden)
            precondition(last.life == 5)
            last.strike(warden)
            precondition(last.life == 4)
        }
    }
}
