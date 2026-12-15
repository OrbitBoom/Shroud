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
        let first = Trail(levels[0],stage:0,pace:0,gift:-1)
        first.following = true
        for _ in 0..<120 { first.tick(1/60,assist:false) }
        precondition(first.remaining == 3)
        first.act(.slash)
        precondition(first.remaining == 2)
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
