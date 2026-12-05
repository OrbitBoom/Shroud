"""Safe drills in First Lantern, using the same actions, cover and projectiles as a journey."""
from pygame import Vector2

from shroud.enemy import EnemyState
from shroud.player import EchoState, PlayerState
from shroud.rewards import load_caches


DRILLS = (
    ("Move", "Walk a few steps with WASD or the arrow keys."),
    ("Blade", "Aim and release left click to slash. Close in with the blade when a guard deflects stars."),
    ("Shuriken", "Aim and release right click to throw. Use range against guards that retreat."),
    ("Sprint", "Hold Space while moving to run. Release it before attacking."),
    ("Dash", "Tap and release Space to dash. Look for the shadow where you started."),
    ("Shadow Echo", "Dash, then slash or throw. On Balanced and Demanding your shadow repeats it."),
    ("Deflect", "Face the archer. Release a slash as the gold bolt approaches to send it back."),
    ("Block with cover", "Move to the ring behind the crate. Hold there and let the crate shield you."),
    ("Break a ward", "The mint ring needs a shuriken. Aim at the guard and release right click."),
    ("Technique", "Press E beside the chest. Pick a scroll, then confirm to equip it."),
    ("Burst", "A practice Haste burst is stored. Press E to activate it on Balanced."),
)

TOUCH_DRILLS = {
    "Move": "Move the left thumbstick to walk.",
    "Blade": "Drag from Slash toward the guard and release. A close blade can beat a deflector.",
    "Shuriken": "Drag from Throw to aim, then release. Use range against retreating guards.",
    "Sprint": "Hold Dash while moving to sprint. Release it before an attack.",
    "Dash": "Tap Dash. Your shadow marks where you started.",
    "Break a ward": "Aim Throw at the guard and release to open the mint ring.",
    "Technique": "Tap Use beside the chest. Pick a scroll and confirm.",
    "Burst": "Tap Burst to use the stored Haste.",
}


class Tutorial:
    def __init__(self, world):
        self.index = 0
        self.parried = False
        self.cover_time = 0
        self.archer = next(e for e in world.enemies if e.sprite == "sentry")
        self.archer.sprite = "enemy_ranged_idle"
        crate = next(p for p in world.room.props if p.asset == "crate")
        self.crate = Vector2(crate.colliders()[0].center)
        self.shelter = self.crate + Vector2(96, 0)

    @property
    def done(self):
        return self.index == len(DRILLS)

    @property
    def stage(self):
        return "" if self.done else DRILLS[self.index][0]

    def advance(self, world):
        if self.done:
            return
        self.index += 1
        stage = self.stage
        if stage in ("Deflect", "Block with cover", "Break a ward"):
            # Put both actors in a known firing lane even if the player explored the garden.
            cover = stage == "Block with cover"
            self.archer.position = self.crate + Vector2(-188, 0 if cover else 100)
            world.player.position = self.crate + Vector2(96, 100)
            world.player.velocity.update(0, 0)
            world.player.state = PlayerState.IDLE
            world.player.attack = world.player.buffered = None
            world.player.cancel_hold()
            world.player.facing = (self.archer.position - world.player.position).normalize()
            world.player.aim_direction = world.player.facing.copy()
            self.archer.shooting = stage != "Break a ward"
            self.archer.ward = "throw" if stage == "Break a ward" else ""
            self.archer.state, self.archer.timer = EnemyState.IDLE, .5
            self.archer.health = self.archer.max_health
            self.archer.difficulty = (1.3, .55, .38)
            world.projectiles.clear()
            world.echo = None
        elif stage == "Technique":
            self.archer.shooting = False
            self.archer.ward = ""
            chest = load_caches(world.room.data)[0]
            chest.position = world.player.position.copy()
            chest.pool = ("sharpening", "reach")
            world.caches = [chest]
        elif stage == "Burst":
            world.caches = []
            world.rewards.stored = "haste"

    def update(self, world, action, dt):
        stage = self.stage
        if stage == "Move":
            ready = world.player.position.distance_to(world.room.spawn) >= 48
        elif stage in ("Blade", "Shuriken", "Dash"):
            ready = action == {"Blade": "slash", "Shuriken": "throw", "Dash": "dash"}[stage]
        elif stage == "Sprint":
            ready = world.player.sprinting and world.player.velocity.length_squared() > 0
        elif stage == "Shadow Echo":
            ready = world.echo and world.echo.state == EchoState.ATTACKING
        elif stage == "Deflect":
            ready = self.parried
        elif stage == "Block with cover":
            sheltered = (world.player.position.distance_to(self.shelter) <= 50 and
                         world.room.projectile_contact(self.archer.position, world.player.position, 6) is not None)
            self.cover_time = self.cover_time + dt if sheltered else 0
            ready = self.cover_time >= .35
        elif stage == "Break a ward":
            ready = not self.archer.ward
        elif stage == "Technique":
            ready = any(c.claimed for c in world.caches)
        else:
            ready = world.rewards.active == "haste"
        if ready:
            self.advance(world)
