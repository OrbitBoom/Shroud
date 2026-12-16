import Foundation

@main struct TrailChecks {
    static func main() throws {
        let levels = try TrailMap.load(URL(fileURLWithPath:"data/levels"))
        precondition(levels.count == 18)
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
                precondition(guardian.rest == 1.05)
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
        fallen.life = 1
        iron.aim = fallen.hero
        fallen.strike(iron)
        precondition(fallen.reading.endedBy == .guardian)
        precondition(Trail.losses(to:.guardian,in:[fallen.reading,fallen.reading]) == 2)
        let spark = Trail(levels[2],stage:2,pace:2,gift:Trail.Boost.volley.rawValue)
        spark.guards = [Trail.Guard(spark.hero+Point(x:3,y:0),.target,3)]
        spark.bamboo = []
        spark.act(.star,aim:loose)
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
        let dojo = Trail(levels[0],stage:0,pace:0,gift:-1)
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
        advance(dojo,24)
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
        let shadow = Trail(levels[0],stage:0,pace:0,gift:-1)
        shadow.act(.dash,aim:Point(x:0,y:-1))
        advance(shadow,12)
        shadow.guards[0].at = Point(x:4,y:15)
        shadow.act(.slash,aim:east)
        shadow.movement = west
        advance(shadow,24)
        precondition(shadow.guards[0].hp == 0 && shadow.reading.contacts == 0)
        let roof = Trail(levels[3],stage:3,pace:0,gift:-1)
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
        let buffered = Trail(levels[15],stage:15,pace:0,gift:-1)
        buffered.act(.dash,aim:east)
        buffered.act(.star,aim:west)
        buffered.act(.slash)
        precondition(buffered.reading.aimed == 0 && buffered.echo?.time == 5)
        advance(buffered,11)
        precondition(buffered.reading.aimed == 1 && buffered.reading.slashes == 0)
        precondition(buffered.echo?.direction == west && buffered.followUp == nil)
        let old = try JSONDecoder().decode(Trail.Reading.self,from:JSONEncoder().encode(Trail.Reading()))
        precondition(old.rules == nil && buffered.reading.rules == 4)
        let manual = Trail(levels[0],stage:0,pace:0,gift:-1)
        manual.act(.star,aim:Point(x:0,y:-3))
        precondition(manual.shots[0].velocity == Point(x:0,y:-15))
        manual.act(.star)
        precondition(manual.reading.taps == 0 && manual.reading.aimed == 1)
        for _ in 0..<45 { manual.tick(1/60,assist:false) }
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
