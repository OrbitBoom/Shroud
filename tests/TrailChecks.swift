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
        let dojo = Trail(levels[0],stage:0,pace:0,gift:-1)
        dojo.beginLesson()
        let east = Point(x:1,y:0), west = Point(x:-1,y:0)
        func advance(_ room: Trail,_ ticks: Int) {
            for _ in 0..<ticks { room.tick(1/60,assist:false) }
        }
        dojo.movement = east
        advance(dojo,14)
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
        precondition(old.rules == nil && buffered.reading.rules == 2)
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
