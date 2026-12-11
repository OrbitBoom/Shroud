"""Shared health, attack geometry, projectiles, and damage resolution."""
from dataclasses import dataclass, field
from pygame import Vector2
from shroud import settings as S

@dataclass
class Entity:
    entity_id: int
    position: Vector2
    radius: float
    max_health: int
    health: int = field(init=False)
    flash: float = 0.0

    def __post_init__(self) -> None:
        self.health = self.max_health

    @property
    def alive(self) -> bool:
        return self.health > 0

    def receive_damage(self, amount: int) -> bool:
        if not self.alive or amount <= 0:
            return False
        self.health = max(0, self.health - amount)
        self.flash = 0.12
        return True


@dataclass
class Attack:
    kind: str
    damage: int
    direction: Vector2
    hit_entities: set[int] = field(default_factory=set)
    reach: float = S.SLASH_REACH
    action_id: int | None = None
    flow_bonus: bool = False


def make_slash(direction, charge=0.0, effective=None, damage_multiplier=1.0):
    charge = max(0.0, min(1.0, charge))
    damage = S.SLASH_DAMAGE if effective is None else effective.slash_damage
    reach = S.SLASH_REACH if effective is None else effective.slash_reach
    return Attack("slash", round(damage * damage_multiplier * (1 + charge * (S.SLASH_CHARGE_DAMAGE - 1))),
                  direction.copy(), reach=reach * (1 + charge * (S.SLASH_CHARGE_REACH - 1)))


def slash_active(elapsed):
    return S.SLASH_ACTIVE_START <= elapsed < S.SLASH_ACTIVE_END


def parry_active(elapsed, window=None):
    # The same slash opens with a brief deflection window.
    return elapsed < (S.PARRY_WINDOW if window is None else window)


def circles_overlap(a: Vector2, ar: float, b: Vector2, br: float) -> bool:
    return a.distance_squared_to(b) <= (ar + br) ** 2


def in_arc(origin: Vector2, direction: Vector2, target: Vector2, radius: float, reach: float) -> bool:
    offset = target - origin
    if offset.length_squared() > (reach + radius) ** 2:
        return False
    # A generous front half-circle keeps close strikes forgiving, but rejects rear attacks.
    return offset.dot(direction) >= -radius * 0.3


def segment_circle(start: Vector2, end: Vector2, center: Vector2, radius: float) -> float | None:
    """Return first contact fraction along a swept projectile, including initial overlap."""
    delta, offset = end - start, start - center
    c = offset.length_squared() - radius * radius
    if c <= 0:
        return 0.0
    a = delta.length_squared()
    if a == 0:
        return None
    b = 2 * offset.dot(delta)
    discriminant = b * b - 4 * a * c
    if discriminant < 0:
        return None
    t = (-b - discriminant ** 0.5) / (2 * a)
    return t if 0 <= t <= 1 else None


def segment_rect(start, end, rect):
    """First contact fraction with a closed rectangle, including initial overlap."""
    enter, leave = 0.0, 1.0
    delta = end - start
    for axis, low, high in ((0, rect.left, rect.right), (1, rect.top, rect.bottom)):
        if abs(delta[axis]) < 1e-12:
            if not low <= start[axis] <= high:
                return None
            continue
        near, far = sorted(((low - start[axis]) / delta[axis], (high - start[axis]) / delta[axis]))
        enter, leave = max(enter, near), min(leave, far)
        if enter > leave:
            return None
    return enter


def damage_bamboo(world, screen, *, cut=False, position=None):
    if screen.broken:
        return
    screen.shots_taken = S.BAMBOO_SHOT_HITS if cut else screen.shots_taken + 1
    screen.broken = screen.shots_taken >= S.BAMBOO_SHOT_HITS
    world.impact(screen.position if position is None else position,
                 "bamboo" if screen.broken else "bamboo_hit")


@dataclass
class Projectile:
    position: Vector2
    velocity: Vector2
    damage: int
    team: str
    max_range: float
    kind: str = "shuriken"
    radius: float = 7.0
    travelled: float = 0.0
    alive: bool = True
    owner: str = "player"
    action_id: int | None = None
    flow_bonus: bool = False
    previous: Vector2 = field(init=False)
    origin: Vector2 | None = None
    aimed_at: Vector2 | None = None
    source_id: int | None = None

    volley: int | None = None
    deflector_at_launch: tuple | None = None

    def __post_init__(self) -> None:
        self.previous = self.position.copy()

    def advance(self, dt: float, acceleration=None) -> None:
        self.previous = self.position.copy()
        acceleration = Vector2() if acceleration is None else acceleration
        displacement = self.velocity * dt + acceleration * (.5 * dt * dt)
        self.velocity += acceleration * dt
        distance = min(displacement.length(), max(0, self.max_range - self.travelled))
        if displacement.length_squared():
            self.position += displacement.normalize() * distance
        self.travelled += distance

    @property
    def expired(self) -> bool:
        return self.travelled >= self.max_range - 1e-8


def make_shuriken(position, direction, owner="player", effective=None, damage_multiplier=1.0):
    return Projectile(
        position + direction * 24, direction * S.SHURIKEN_SPEED,
        round(S.SHURIKEN_DAMAGE * damage_multiplier), "player",
        S.SHURIKEN_RANGE if effective is None else effective.shuriken_range,
        radius=S.SHURIKEN_RADIUS, owner=owner, origin=position.copy(),
    )


def deal_damage(world, target: Entity, amount: int, kind: str, owner="player", action_id=None, flow_bonus=False,
                distance=None, source_id=None, volley=None, deflector_at_launch=None) -> None:
    if amount <= 0 or not target.alive:
        return
    is_player = target is world.player
    if target is getattr(world, "warden", None) and not world.room.gates_cleared:
        return
    boss = getattr(target,"boss","")
    if boss and world.reading.rules >= 17:
        from shroud.guardians import adjust_damage
        amount = adjust_damage(world, target, amount, kind, owner)
    elif boss:
        from shroud.enemy import EnemyState
        if target.state==EnemyState.COOLDOWN and not target.pending:
            amount=round(amount*(1.6 if kind in ("slash","reflected") else 1.25))
        elif boss=="guardian" and target.state==EnemyState.ATTACK:
            amount=max(1,amount//2)
        elif boss=="duelist" and target.state==EnemyState.ATTACK and kind=="slash":
            target.state,target.timer=EnemyState.COOLDOWN,1.2
            world.impact(target.position,"parry")
        if boss=="keeper" and kind=="reflected":
            amount*=2
    broke_ward = False
    if target.alive and not is_player and target.ward:
        counters = ("slash", "dash") if target.ward == "close" else ("shuriken",)
        broke_ward = owner == "player" and kind in counters
        if owner == "player" and kind in ("slash", "dash", "shuriken") and world.assessed:
            if broke_ward or world.reading.fresh_resistance("ward", volley):
                world.reading.ward_contact(broke_ward, action_id)
        world.observe("ward_contact", target=target.entity_id, ward=target.ward, source=kind,
                      owner=owner, action_id=action_id, broken=broke_ward)
        if not broke_ward:
            if owner == "player" and kind in ("slash", "dash", "shuriken"):
                hint = "Throw a shuriken to break this ward." if target.ward == "throw" else "Close in and slash to break this ward."
                world.hint_after_repeat(target, "ward", hint)
            world.impact(target.position, "parry")
            return
        world.counter_hint_until = 0.0
        target.ward = ""
        if world.room.route_quotas:
            for guard in world.enemies:
                guard.ward = ""
    if (not is_player and target.role == "deflector" and kind == "shuriken"
            and target.state.name == "ATTACK" and not broke_ward):
        if owner == "player":
            if world.assessed and world.reading.rules >= 15:
                world.reading.deflector_timing(target.entity_id, volley, deflector_at_launch, blocked=True)
            elif world.assessed and world.reading.rules >= 9 and world.reading.fresh_resistance(target.entity_id, volley):
                world.reading.enemy_response(target.entity_id, False, "deflector")
            world.hint_after_repeat(target, "deflect", "Aiming guards deflect stars. Slash, or throw after the shot.")
        world.impact(target.position, "parry")
        return
    if not is_player and target.role == "skirmisher" and kind == "dash":
        amount = round(amount * .7)
    if not is_player and target.role == "tank" and kind in ("reflected", "shuriken"):
        amount = max(1, round(amount * .3))
        if owner == "player" and kind == "shuriken" and not broke_ward:
            if world.assessed and world.reading.rules >= 9 and world.reading.fresh_resistance(target.entity_id, volley):
                world.reading.enemy_response(target.entity_id, False, "tank")
            world.hint_after_repeat(target, "armour", "Your star hits armour. Close in and use the blade.")
    if world.practice and not is_player and target is world.tutorial.archer:
        return
    previous_health = target.health
    modifiers_before = world.rewards.snapshot()
    if not target.receive_damage(amount):
        return
    if is_player:
        world.stats["damage"] += previous_health - target.health
        if world.assessed:
            world.reading.injured(world.time, not target.alive, world.history.action_serial, source_id)
    elif owner == "echo":
        world.stats["echo_hits"] += 1
    elif world.assessed and target.shooting and owner == "player" and kind in ("slash", "dash", "shuriken"):
        reading = world.reading
        if reading.rules >= 15 and kind == "shuriken" and target.role == "deflector" and not broke_ward:
            reading.deflector_timing(target.entity_id, volley, deflector_at_launch, blocked=False)
        reading.hits_by_weapon[kind] = reading.hits_by_weapon.get(kind, 0) + 1
        reading.damage_by_weapon[kind] = reading.damage_by_weapon.get(kind, 0) + previous_health - target.health
        if distance is None:
            distance = world.player.position.distance_to(target.position)
        if reading.rules < 9 and target.role == "skirmisher" and not broke_ward:
            world.reading.runner_contact(kind, distance, target.entity_id)
        from shroud.mastery import contact
        contact(world, target, kind, distance)
        world.reading.contact(kind, distance, world.time, action_id, broke_ward, target.entity_id)
    world.events.emit("player_hit" if is_player else "enemy_hit", timestamp=world.time,
                      position=tuple(target.position), damage=amount, source=kind, owner=owner,
                      target_id=target.entity_id, actual_damage=previous_health - target.health,
                      health_before=previous_health, health_after=target.health,
                      action_id=action_id, flow_bonus=flow_bonus, modifiers_before=modifiers_before)
    world.impact(target.position, "hurt" if is_player else "hit")
    if not is_player and not target.alive:
        world.stats["targets"] += 1
        world.room.refresh_gates(world.enemies)
        if world.history.recording and not any(e.alive and e.group == target.group for e in world.enemies):
            world.observe("encounter_cleared", group=target.group,
                          required_for_exit=(not world.room.route_quotas and
                                             any(group == target.group for group, _ in world.room.gates)),
                          gates=sorted(world.room.open_gates), position=tuple(target.position))
        world.events.emit("enemy_defeated", timestamp=world.time, entity_id=target.entity_id,
                          position=tuple(target.position), owner=owner, action_id=action_id)
        world.impact(target.position, "defeat")


def resolve_melee(world, attacker) -> None:
    attack = attacker.attack
    if attack is None or not attacker.damage_active:
        return
    if attack.kind == "slash":
        for screen in world.room.bamboo:
            if (not screen.broken
                    and in_arc(attacker.position, attack.direction, screen.position,
                               screen.hitbox.width / 2, attack.reach)
                    and not world.room.projectile_blocked(attacker.position, screen.position, 0)):
                damage_bamboo(world, screen, cut=True)
    for enemy in world.enemies:
        if not enemy.alive or enemy.entity_id in attack.hit_entities:
            continue
        if attack.kind == "dash":
            hit = circles_overlap(attacker.position, attacker.radius + 10, enemy.position, enemy.radius)
        else:
            hit = in_arc(attacker.position, attack.direction, enemy.position, enemy.radius, attack.reach)
        if hit and not world.room.projectile_blocked(attacker.position, enemy.position, 0):
            attack.hit_entities.add(enemy.entity_id)
            owner = "echo" if attacker is world.echo else "player"
            deal_damage(world, enemy, attack.damage, attack.kind, owner, attack.action_id, attack.flow_bonus)


def parry_contact(attacker, projectile):
    if not attacker.parry_active or projectile.velocity.dot(attacker.facing) >= 0:
        return None
    contact = segment_circle(
        projectile.previous, projectile.position, attacker.position,
        S.PARRY_REACH + projectile.radius,
    )
    if contact is None:
        return None
    point = projectile.previous.lerp(projectile.position, contact)
    if in_arc(attacker.position, attacker.facing, point, projectile.radius, S.PARRY_REACH):
        return contact
    return None


def resolve_enemy_projectile(world, projectile, stop_at=2.0):
    player = world.player
    defenders = []
    if player.alive:
        defenders.append(player)
    if world.echo is not None:
        defenders.append(world.echo)
    defender = None
    first_contact = stop_at
    for candidate in defenders:
        contact = parry_contact(candidate, projectile)
        if contact is not None and contact < first_contact:
            defender = candidate
            first_contact = contact

    body_contact = None
    if player.alive:
        body_contact = segment_circle(
            projectile.previous, projectile.position, player.position,
            player.radius + projectile.radius,
        )
    if projectile.aimed_at is not None and world.assessed and player.alive:
        crossing = segment_circle(projectile.previous, projectile.position, projectile.aimed_at,
                                  player.radius + projectile.radius)
        if (crossing is not None and crossing < stop_at and body_contact is None and defender is None
                and projectile.velocity.length_squared() > 0
                and abs((player.position - projectile.aimed_at).cross(projectile.velocity.normalize())) > player.radius + projectile.radius):
            world.reading.dodges += 1
            if world.reading.rules >= 14:
                world.reading.last_unanswered_hit = -1
            if (world.reading.rules >= 11 and world.reading.pressure_until >= world.time
                    and projectile.source_id == world.reading.pressure_guard):
                world.reading.dodged_guard = True
            if world.reading.rules == 8:
                world.reading.open_pressure(world.time)
            projectile.aimed_at = None
            world.observe("movement_dodge", position=tuple(player.position))
    # An Echo farther along the bolt's path cannot undo an earlier player hit.
    if body_contact is not None and body_contact < first_contact:
        projectile.position = projectile.previous.lerp(projectile.position, body_contact)
        deal_damage(world, player, projectile.damage, projectile.kind, "enemy", source_id=projectile.source_id)
        projectile.alive = False
    elif (body_contact is None and defender is None and player.alive and world.history.recording
          and getattr(player.state, "name", "") == "DASHING" and hasattr(world, "before_move")):
        # Compare this step's actual path with the collision had the ninja stayed still.
        stationary = segment_circle(projectile.previous, projectile.position, world.before_move,
                                    player.radius + projectile.radius)
        if stationary is not None and stationary < stop_at and not getattr(projectile, "recorded_dodge", False):
            projectile.recorded_dodge = True
            world.observe("dash_avoided_bolt", position=tuple(player.position))
    elif defender is not None:
        world.stats["deflections"] += 1
        if defender is player:
            if world.assessed:
                world.reading.parries += 1
                feats = world.reading.feats
                feats["parry"] = feats.get("parry", 0) + 1
            if world.assessed and world.reading.rules >= 14:
                world.reading.last_unanswered_hit = -1
            if world.practice:
                world.tutorial.parried = True
            elif (world.assessed and world.reading.rules >= 9 and projectile.source_id is not None
                  and (world.reading.rules < 11 or projectile.source_id == world.reading.pressure_guard)):
                world.reading.answer_pressure("guard")
        projectile.position = projectile.previous.lerp(projectile.position, first_contact)
        projectile.velocity *= -1.8
        projectile.team = "player"
        projectile.kind = "reflected"
        projectile.owner = "player" if defender is player else "echo"
        projectile.damage = S.REFLECTED_DAMAGE
        projectile.action_id = defender.attack.action_id if defender.attack else None
        projectile.flow_bonus = False  # Reflection damage is its own unchanged rule.
        projectile.travelled = 0.0
        projectile.max_range = 1500
        world.events.emit(f"{projectile.owner}_parry", timestamp=world.time,
                          position=tuple(defender.position), owner=projectile.owner,
                          action_id=projectile.action_id)
        world.impact(projectile.position, "parry")


def resolve_friendly_projectile(world, projectile, stop_at=2.0):
    nearest_enemy = None
    first_contact = stop_at
    for enemy in world.enemies:
        if not enemy.alive:
            continue
        contact = segment_circle(
            projectile.previous, projectile.position, enemy.position,
            enemy.radius + projectile.radius,
        )
        if contact is not None and contact < first_contact:
            nearest_enemy = enemy
            first_contact = contact
    if nearest_enemy is not None:
        distance = projectile.origin.distance_to(nearest_enemy.position) if projectile.origin is not None else None
        projectile.position = projectile.previous.lerp(projectile.position, first_contact)
        deal_damage(world, nearest_enemy, projectile.damage, projectile.kind, projectile.owner,
                    projectile.action_id, projectile.flow_bonus, distance=distance, volley=projectile.volley,
                    deflector_at_launch=projectile.deflector_at_launch)
        projectile.alive = False


def resolve_projectiles(world, dt: float) -> None:
    wind = world.room.rules.wind_force(world.biome_elapsed)
    for projectile in world.projectiles:
        if not projectile.alive:
            continue
        projectile.advance(dt, wind)
        start, end = projectile.previous, projectile.position
        obstacle = world.room.projectile_contact(start, end, projectile.radius)
        stop_at = obstacle[0] if obstacle else 2.0
        original_team = projectile.team
        if projectile.team == "enemy":
            resolve_enemy_projectile(world, projectile, stop_at)
        elif projectile.team == "player":
            resolve_friendly_projectile(world, projectile, stop_at)
        # A nearer actor/parry resolves first. Reflection cancels the old trajectory.
        if obstacle and projectile.alive and projectile.team == original_team:
            fraction, screen = obstacle
            projectile.position = start.lerp(end, fraction)
            projectile.alive = False
            if projectile.kind == "shuriken" and world.history.recording:
                world.observe("projectile_missed", owner=projectile.owner, action_id=projectile.action_id,
                              reason="bamboo" if screen is not None else "wall", position=tuple(projectile.position))
            if screen is not None:
                damage_bamboo(world, screen, position=projectile.position)
            else:
                world.impact(projectile.position, "wall")
        if projectile.expired:
            if projectile.alive and projectile.kind == "shuriken" and world.history.recording:
                world.observe("projectile_missed", owner=projectile.owner, action_id=projectile.action_id,
                              reason="range", position=tuple(projectile.position))
            projectile.alive = False
    world.projectiles = [projectile for projectile in world.projectiles if projectile.alive]
