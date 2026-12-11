"""Rules 17 shrine fights. The marks on the ground are the damage volumes."""

from dataclasses import dataclass
from pygame import Vector2

from shroud.bosses import PATTERNS
from shroud.combat import deal_damage
from shroud.enemy import EnemyState

HINTS = {
    "guardian": "Leave the lane. Strike when the armour opens.",
    "duelist": "Slash to interrupt or sidestep the rush.",
    "keeper": "Move off the buds. Throw to prune the centre.",
    "warden": "Cross the rings. Wait for the second chime.",
}


@dataclass
class Mark:
    """Capsule if end is set, otherwise a disc or annulus. Time is relative to lock-on."""
    start: Vector2
    outer: float
    at: float
    duration: float
    end: Vector2 | None = None
    inner: float = 0
    spent: bool = False

    def contains(self, point):
        # Test the player's centre, so grazing a visible edge is always safe.
        delta = point - self.start
        if self.end is not None:
            line = self.end - self.start
            if line.length_squared():
                delta -= line * max(0, min(1, delta.dot(line) / line.length_squared()))
        return self.inner ** 2 <= delta.length_squared() <= self.outer ** 2


def lane(room, origin, direction, length, radius, at, duration):
    end = origin + direction * length
    stop = room.projectile_contact(origin, end, radius)
    if stop:
        end = origin.lerp(end, max(0, stop[0] - .002))
    return Mark(origin.copy(), radius, at, duration, end)


def plan(world, enemy):
    """Lock every impact before the first one lands. No tracking after this point."""
    origin, aim, target = enemy.position.copy(), enemy.aim, enemy.locked_target
    windup = enemy.warning_duration
    second = enemy.phase == 2
    if enemy.boss == "guardian":
        main = lane(world.room, origin, aim, max(580, origin.distance_to(target)+45), 37, windup, .16)
        if not second:
            return [main]
        pivot = origin + aim * min(origin.distance_to(target), main.end.distance_to(origin))
        cross = [lane(world.room, pivot, aim.rotate(angle), 148, 31, windup + .65, .14)
                 for angle in (-90, 90)]
        return [main, *cross]
    if enemy.boss == "duelist":
        dash = lane(world.room, origin, aim, min(410, origin.distance_to(target) + 72),
                    34, windup, .31)
        # A blade sweep on arrival punishes following the rush too closely.
        return [dash, Mark(dash.end, 102, windup + .66, .14)] if second else [dash]
    if enemy.boss == "keeper":
        marks = [Mark(target, 64, windup, 1.55)]
        for sign in (-1, 1):
            marks.append(Mark(target + aim.rotate(90) * sign * 138, 54, windup + .32, 1.12))
        if second:
            marks.append(Mark(target - aim * 112, 56, windup + .52, 1.3))
        return marks
    distance = origin.distance_to(target)
    near = max(0, distance - 63)
    other = distance - 125 if distance > 190 else distance + 125
    # Phase II repeats the first note. Each chime tests position once, independently.
    marks = [Mark(origin, distance + 63, windup, .10, inner=near),
             Mark(origin, other + 54, windup + .94, .10, inner=max(0, other - 54))]
    if second:
        marks.append(Mark(origin, distance + 63, windup + 1.88, .10, inner=near))
    return marks


def recover(enemy):
    enemy.state = EnemyState.COOLDOWN
    enemy.timer = PATTERNS[enemy.boss].recovery * enemy.difficulty[1]
    enemy.marks.clear()
    enemy.moving = False


def adjust_damage(world, enemy, amount, kind, owner):
    """Allow a committed counter. An echo cannot earn a personal mastery mark."""
    reading = world.reading
    if enemy.state == EnemyState.COOLDOWN:
        if owner == "player" and enemy.boss == "guardian" and kind == "slash":
            reading.feats["counter"] = 1
        return round(amount * (1.55 if kind in ("slash", "reflected") else 1.15))
    if enemy.state == EnemyState.ATTACK and enemy.clock < enemy.warning_duration and owner == "player":
        if enemy.boss == "duelist" and kind == "slash":
            recover(enemy)
            reading.feats["interrupt"] = 1
            world.impact(enemy.position, "parry")
            world.events.emit("boss_counter")
            return amount
        if enemy.boss == "keeper" and kind == "shuriken" and not enemy.pruned:
            centre = enemy.marks.pop(0)
            enemy.pruned = True
            reading.feats["prune"] = 1
            world.impact(centre.start, "parry")
            world.events.emit("boss_counter")
    # A short approach cannot erase the fight before the first cue. Every kit still works.
    if enemy.boss == "guardian" or enemy.state == EnemyState.IDLE:
        return max(1, amount // 3)
    return max(1, round(amount * .7))


def tick(world, enemy, dt, visible):
    enemy.flash = max(0., enemy.flash - dt)
    player = world.player
    if not enemy.alive or not player.alive or not world.room.gates_cleared:
        enemy.marks.clear()
        return
    if world.rewards.active == "smoke_veil":
        if enemy.marks:
            recover(enemy)
        return
    enemy.timer = max(0., enemy.timer - dt)
    if enemy.state != EnemyState.ATTACK:
        if not visible or player.position.distance_to(enemy.position) > enemy.activation_range:
            enemy.timer = max(.32, enemy.timer)
            return
        if enemy.timer > 0:
            return
        enemy.beat += 1
        enemy.phase = 2 if enemy.health * 2 <= enemy.max_health else 1
        enemy.locked_target = player.position.copy()
        delta = player.position - enemy.position
        if delta:
            enemy.aim = delta.normalize()
        enemy.state, enemy.timer = EnemyState.ATTACK, enemy.warning_duration
        enemy.clock, enemy.pruned, enemy.struck = 0., False, False
        enemy.marks = plan(world, enemy)
        world.reading.boss_cycles += 1
        world.events.emit("boss_warning", boss=enemy.boss, phase=enemy.phase)
        return
    previous = enemy.clock
    enemy.clock += dt
    enemy.moving = False
    for mark in enemy.marks:
        if not mark.at <= enemy.clock < mark.at + mark.duration:
            continue
        if previous < mark.at:
            world.events.emit("boss_impact", boss=enemy.boss)
            world.impact(mark.end if mark.end is not None else mark.start, "wall")
        rush = enemy.boss == "duelist" and mark.end is not None
        if rush:
            dest = mark.start.lerp(mark.end, (enemy.clock - mark.at) / mark.duration)
            enemy.position = world.room.move(enemy.position, dest - enemy.position, enemy.radius)
            enemy.moving = True
        inside = (enemy.position.distance_to(player.position) <= mark.outer if rush
                  else mark.contains(player.position))
        if (inside and not mark.spent and visible
                and not world.room.projectile_blocked(enemy.position, player.position, 0)):
            mark.spent = True
            before = player.health
            deal_damage(world, player, 1, enemy.boss, "enemy", source_id=enemy.entity_id)
            if player.health < before:
                enemy.struck = True
                world.reading.boss_hits += 1
    if all(enemy.clock >= m.at + m.duration for m in enemy.marks):
        if enemy.boss == "warden" and not enemy.struck:
            world.reading.feats["chimes"] = 1
        recover(enemy)


def prompt(enemy):
    if enemy.state == EnemyState.COOLDOWN:
        return "Guard down   ·   Strike now"
    if enemy.marks and enemy.clock >= enemy.warning_duration:
        return {"duelist": "Stand clear of the landing", "guardian": "Leave the cross lane",
                "keeper": "Keep clear of the thorns", "warden": "Listen for the echo"}[enemy.boss]
    return HINTS[enemy.boss]
