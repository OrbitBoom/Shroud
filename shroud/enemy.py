"""Local patrol movement and telegraphed attacks."""
from enum import Enum, auto
from pygame import Vector2
from shroud import settings as S
from shroud.combat import Entity, Projectile

class EnemyState(Enum):
    IDLE = auto()
    ATTACK = auto()
    COOLDOWN = auto()
    DEAD = auto()


class Enemy(Entity):
    """An authored guard that locks its aim at the start of a warning."""
    def __init__(self, entity_id: int, position: Vector2, delay: float, *,
                 shooting=True, respawn=True, group="", sprite="sentry", activation_range=None) -> None:
        super().__init__(entity_id, position, S.ENEMY_RADIUS, S.ENEMY_HEALTH)
        self.state = EnemyState.IDLE
        self.alert_delay = 1.0
        self.timer = delay
        self.aim = Vector2(-1, 0)
        self.shooting = shooting
        self.respawn = respawn
        self.group = group
        self.sprite = sprite
        self.activation_range = activation_range
        self.difficulty = (1., 1., 1.)
        self.ward = ""
        self.boss = ""
        self.pending = []
        self.marks = []
        self.clock = 0.
        self.adaptive_move = False
        self.beat = 0
        self.phase = 1
        self.bolt_speed = 0.
        self.fan = False
        self.role = "ninja"
        self.home = position.copy()
        self.moving = False
        self.retreating = False
        self.locked_target = position.copy()

    def configure(self, role):
        self.role = role
        self.max_health = {"ninja": S.ENEMY_HEALTH, "tank": 120, "skirmisher": 60, "deflector": 80, "warden": 180}[role]
        self.health = self.max_health

    def reposition(self, room, player, dt):
        self.moving = False
        self.retreating = False
        if self.role == "warden":
            return
        offset = player - self.position
        distance = offset.length()
        if not self.alive or not self.shooting or (self.state == EnemyState.ATTACK and self.role != "skirmisher") or not 0 < distance <= S.ENEMY_ACTIVATION_RANGE:
            return
        direction = offset / distance
        if self.role == "tank":
            speed = 48 if distance > 65 else 0
        elif self.role == "skirmisher" and distance < 235:
            speed = -265
        elif self.adaptive_move and self.role in ("ninja", "deflector"):
            # Hold a useful range. Alternate flanks after each shot instead of sticking at the leash.
            side = 1 if (self.entity_id + self.beat) % 2 else -1
            angle = 42 if distance > 325 else 130 if distance < 120 else 90
            direction = direction.rotate(angle * side)
            speed = 82 if self.state == EnemyState.COOLDOWN else 48
        else:
            direction = direction.rotate(90 if self.entity_id % 2 else -90)
            speed = 32
        desired = self.position + direction * speed * dt
        leash = 210 if self.role == "skirmisher" else 132 if self.adaptive_move else 80
        desired = self.home + (desired - self.home).clamp_magnitude(leash)
        step = (desired - self.position).clamp_magnitude(abs(speed) * dt)
        moved = room.move(self.position, step, self.radius)
        self.moving = moved.distance_squared_to(self.position) > .00001
        self.retreating = self.moving and speed < 0 and (moved - self.position).dot(offset) < 0
        self.position = moved

    def shot_angles(self):
        return (-14, 0, 14) if self.fan else (0,)

    @property
    def warning_duration(self):
        if self.boss:
            from shroud.bosses import PATTERNS
            return PATTERNS[self.boss].windup * self.difficulty[0]
        return S.ENEMY_TELEGRAPH * self.difficulty[0] * (1.5 if self.role == "warden" else 1)

    def tick(self, dt: float, target: Vector2, target_alive: bool) -> Projectile | None:
        self.flash = max(0.0, self.flash - dt)
        self.timer = max(0.0, self.timer - dt)
        if self.state == EnemyState.DEAD:
            if self.respawn and self.timer <= 0:
                self.health = self.max_health
                self.state, self.timer = EnemyState.IDLE, self.alert_delay
            return None
        nearby = self.activation_range is None or self.position.distance_to(target) <= self.activation_range
        if self.role == "tank" and self.state != EnemyState.ATTACK:
            nearby = self.position.distance_to(target) <= 110
        if not target_alive or not nearby or not self.shooting:
            self.state, self.timer = EnemyState.IDLE, self.alert_delay
            return None
        if self.timer > 0:
            return None
        if self.state in (EnemyState.IDLE, EnemyState.COOLDOWN):
            if self.boss:
                self.beat += 1
                self.phase = 2 if self.health*2<=self.max_health else 1
            if self.role == "warden":
                self.fan = self.health * 2 <= self.max_health and self.difficulty[0] <= 1
            self.locked_target = target.copy()
            delta = target - self.position
            if delta.length_squared():
                self.aim = delta.normalize()
            self.state, self.timer = EnemyState.ATTACK, self.warning_duration
        elif self.state == EnemyState.ATTACK:
            self.state, self.timer = EnemyState.COOLDOWN, S.ENEMY_COOLDOWN * self.difficulty[1]
            if self.boss:
                from shroud.bosses import PATTERNS, volleys
                self.pending = volleys(self.boss,self.phase,self.beat)
                self.timer = PATTERNS[self.boss].recovery*self.difficulty[1] + self.pending[-1][0]
                self.bolt_speed = S.ENEMY_PROJECTILE_SPEED * self.difficulty[2]
                return None
            if self.adaptive_move:
                self.beat += 1
            if self.role == "tank":
                return None
            direction = self.aim
            if self.role == "skirmisher" and self.locked_target != self.position:
                direction = (self.locked_target - self.position).normalize()
            return Projectile(self.position + direction * 30, direction * S.ENEMY_PROJECTILE_SPEED * self.difficulty[2],
                              1, "enemy", 1500, "bolt", 6)
        return None

    def receive_damage(self, amount: int) -> bool:
        accepted = super().receive_damage(amount)
        if accepted and not self.alive:
            self.marks.clear()
            self.pending.clear()
            self.state, self.timer = EnemyState.DEAD, S.ENEMY_RESPAWN
        return accepted
