from shroud import interface as UI
"""Arena artwork, HUD, effects, and debug drawing; no gameplay decisions."""
import math
import random
import pygame
from pygame import Vector2
from shroud import settings as S, arena_art, guardians, mastery
from shroud.ink import style_image
from shroud.player import PlayerState, EchoState, AnimationController, SpriteLibrary
from shroud.enemy import EnemyState
from shroud.tutorial import DRILLS, TOUCH_DRILLS
from shroud.journey import TRIAL_HINTS
from shroud.level import Camera, Prop
from shroud.assets import CATALOG, BIOME_NAMES, asset_path
from shroud.campaign import LEVEL_IDS, BIOME_IDS, SELECTOR_ROWS, load_level
from shroud.reward_ui import RewardUI
from shroud import navigation as nav

INK = UI.INK


PAPER = UI.PAPER


MUTED = UI.MUTED


RED = UI.RED


GOLD = (255, 221, 133)


MINT = UI.SAGE


class Renderer:
    def __init__(self, world, camera=None, sprites=None) -> None:
        UI.font.cache_clear()
        UI.rendered.cache_clear()
        self.sprites = sprites or SpriteLibrary()
        self.animation = AnimationController(self.sprites.animations)
        self.last_action = -1
        self.font = UI.font(22)
        self.small = UI.font(20)
        self.title = UI.font(38, True)
        self.large = UI.font(48, True)
        self.reward_ui = RewardUI()
        # Opaque layers prevent transparent sprite pixels making holes in the pause overlay.
        self.scene = pygame.Surface((S.WIDTH, S.HEIGHT), depth=32)
        self.camera = camera if camera is not None else Camera(world.room.bounds)
        self.world_layer = self.scene.subsurface(pygame.Rect(self.camera.viewport))
        self.zoomed_layer = pygame.Surface(self.camera.display_view.size, depth=self.scene)
        self.environment = {}
        palette = world.room.palette
        region, tiles = arena_art.materials(world.room)
        self.lamp, self.tint = arena_art.REGIONS[region]
        self.mark_layer = pygame.Surface(self.camera.viewport.size, pygame.SRCALPHA) if world.warden else None
        self.flipped = {}
        names = set(world.room.tiles.values()) | set(tiles.values()) | {palette["outside"], palette["fence"], self.lamp}
        names.update(prop.asset for prop in world.room.props + world.room.decorations)
        if world.room.bamboo:
            names.update(("bamboo_cluster", "bamboo_cut"))
        names.update(("snow_shrine_gate", "temple_lantern", "autumn_shrine_marker", "temple_sliding_wall"))
        names.update(enemy.sprite for enemy in world.enemies)
        if getattr(world, "warden", None):
            from shroud.bosses import PATTERNS
            prefix = PATTERNS[world.warden.boss or "warden"].prefix
            names.update(name for name in CATALOG if name.startswith(prefix))
        names.update(name for name in CATALOG if name.startswith(("enemy_ranged_", "enemy_heavy_", "enemy_sword_", "enemy_chain_duelist_", "fx_", "shadow_echo_", "projectile_")))
        for name in names:
            source = pygame.image.load(asset_path(name)).convert_alpha()
            if source.get_size() == (320, 320):
                size = (S.SPRITE_SIZE, S.SPRITE_SIZE)
            else:
                size = tuple(round(value * S.ENVIRONMENT_SCALE) for value in source.get_size())
            self.environment[name, 0] = pygame.transform.smoothscale(source, size)
        self.floors = arena_art.floors(tiles, self.environment, self.tint)
        self.lantern_glow = pygame.Surface((80, 80), pygame.SRCALPHA)
        for radius in range(39, 1, -2):
            pygame.draw.circle(self.lantern_glow, (255, 206, 112, 80 - radius * 2), (40, 40), radius)
        self.outer_floor = self.environment[palette["outside"], 0].copy()
        self.outer_floor.fill((*palette["tint"], 255), special_flags=pygame.BLEND_RGBA_MULT)
        self.accent = palette["accent"]
        self.room = world.room
        self.ground_origin = None
        self.ground_cache = pygame.Surface((self.world_layer.get_width() + S.TILE_SIZE*2,
                                            self.world_layer.get_height() + S.TILE_SIZE*2),depth=32)
        self.props = [(p.rect, max((c.bottom for c in p.colliders()), default=p.position.y), p)
                      for p in world.room.props]
        self.minimap = self.overview = self.phone_map = None
        self.signposts = []
        if world.room.data:
            self.minimap = nav.RoomMap(world.room, pygame.Rect(982, 9, 178, 116), compact=True)
            self.phone_map = nav.RoomMap(world.room, pygame.Rect(0, 0, 120, 74), compact=True)
            self.overview = nav.RoomMap(world.room, pygame.Rect(120, 132, 1040, 570), compact=False)
            for text, x, y in world.room.data["signs"]:
                name, arrow = text.rsplit(" ", 1)
                direction = {"^": "north", "v": "south", "<": "west", ">": "east"}[arrow]
                self.signposts.append((Vector2(x, y) * S.TILE_SIZE, nav.sign_art([(direction, name.title())])))
            for fork in world.room.data.get("choices", []):
                board = fork.get("route_board") if world.reading.rules >= 14 and not world.practice else None
                board = board or fork.get("signpost")
                if board:
                    anchor = Vector2(fork["start"]) * S.TILE_SIZE
                    self.signposts.append((anchor, nav.sign_art(board)))
        self.trails = []
        self.trail_timer = 0.0
        self.rng = random.Random(6)
        self.mist = None
        rules = world.room.rules
        if rules.fade_radius:
            # Cache the radial alpha field; moving it costs one blit per frame.
            self.mist = pygame.Surface((S.WIDTH * 2, S.HEIGHT * 2), pygame.SRCALPHA)
            self.mist.fill((24, 43, 42, 255))
            for radius in range(math.ceil(rules.fade_radius), math.floor(rules.clear_radius), -2):
                alpha = round(255 * min(1, (radius - rules.clear_radius) / (rules.fade_radius - rules.clear_radius)))
                pygame.draw.circle(self.mist, (24, 43, 42, alpha), (S.WIDTH, S.HEIGHT), radius)
            pygame.draw.circle(self.mist, (24, 43, 42, 0), (S.WIDTH, S.HEIGHT), round(rules.clear_radius))

    def text(self, surface: pygame.Surface, text: str, position: tuple[float, float],
             color: tuple = PAPER, font: pygame.font.Font | None = None) -> None:
        chosen = font or self.font
        size = 48 if chosen is self.large else 38 if chosen is self.title else 20 if chosen is self.small else 22
        UI.text(surface, text, position, size, color, chosen in (self.title, self.large))

    def reset(self) -> None:
        self.trails.clear()
        self.last_action = -1
        self.animation.elapsed = 0

    def update(self, world, dt: float) -> None:
        player = world.player
        self.animation.play(player.animation_name, restart=player.action_serial != self.last_action)
        self.last_action = player.action_serial
        # Action visuals share the simulation's clock, including startup and active frames.
        if player.state in (PlayerState.DASHING, PlayerState.ATTACKING, PlayerState.THROWING):
            self.animation.elapsed = (player.state_time if player.state == PlayerState.DASHING
                                      else player.timing.animation_time(player.state_time))
        else:
            self.animation.update(dt)
        self.trails = [(pos, frame, age - dt) for pos, frame, age in self.trails if age > dt]
        self.trail_timer -= dt
        if player.state == PlayerState.DASHING and self.trail_timer <= 0:
            self.trails.append((player.position.copy(),style_image(self.frame,getattr(world,"gear",{}).get("Trail")),0.16))
            self.trail_timer = 0.025

    @property
    def frame(self) -> pygame.Surface:
        return self.sprites.frames[self.animation.name][self.animation.frame_index]

    def point(self, position):
        return self.camera.world_to_scene(position)

    def _asset(self, name, angle=0):
        if (name, angle) not in self.environment:
            self.environment[name, angle] = pygame.transform.rotate(self.environment[name, 0], angle)
        return self.environment[name, angle]

    def _ground(self, world):
        self.scene.set_clip(self.camera.viewport)
        visible = self.camera.visible_rect
        tile = S.TILE_SIZE
        # Keep an opaque patch a tile wider on each side. A stationary camera needs one blit.
        x, y = round(self.camera.offset.x), round(self.camera.offset.y)
        if self.ground_origin is None or not self.ground_origin.contains((x,y,self.world_layer.get_width(),self.world_layer.get_height())):
            left, top = x-tile, y-tile
            self.ground_origin = self.ground_cache.get_rect(topleft=(left,top))
            self.ground_cache.fill(INK)
            for row in range(top//tile, math.ceil(self.ground_origin.bottom/tile)):
                for col in range(left//tile, math.ceil(self.ground_origin.right/tile)):
                    self.ground_cache.blit(self.floors.get((col,row),self.outer_floor),
                                           (col*tile-left,row*tile-top))
        self.world_layer.blit(self.ground_cache,(0,0),(x-self.ground_origin.x,y-self.ground_origin.y,
                                                       *self.world_layer.get_size()))
        arena_art.light(self, world)
        for prop in world.room.decorations:
            if visible.colliderect(prop.rect):
                self._prop(prop, world)
        if world.room.data:
            self._markers(world)

    def _markers(self, world):
        room = world.room
        center = self.point(room.exit_rect.center)
        gate = self._asset("snow_shrine_gate")
        self.scene.blit(gate, gate.get_rect(center=center))
        if not world.exit_open:
            shutter = self._asset("temple_sliding_wall")
            self.scene.blit(shutter, shutter.get_rect(center=center + Vector2(0, 9)))
        for side in (-1, 1):
            self._lantern(center + Vector2(side * 55, 26), world.exit_open)
        for checkpoint in room.data.get("checkpoints", []):
            center = self.point(Vector2(checkpoint["spawn"]) * S.TILE_SIZE)
            shrine = self._asset("autumn_shrine_marker")
            self.scene.blit(shrine, shrine.get_rect(center=center))
            self._lantern(center + Vector2(30, 10), set(checkpoint["requires"]) <= room.open_gates)
            self._lantern(center + Vector2(-30, 10), checkpoint == world.checkpoint)

    def _lantern(self, position, lit):
        lamp = self._asset(self.lamp)
        if lit:
            glow = self.lantern_glow
            self.scene.blit(glow, glow.get_rect(center=position))
        self.scene.blit(lamp, lamp.get_rect(center=position))

    def _prop(self, prop, world):
        image = self._asset(prop.asset, prop.angle)
        if prop.rect.inflate(30, 36).collidepoint(world.player.position):
            image = image.copy()
            image.set_alpha(105)
        self.scene.blit(image, image.get_rect(center=self.point(prop.position)))

    def _bamboo(self, screen, world):
        prop = screen.prop
        image = self._asset(prop.asset).copy()
        if not screen.broken:
            # Telegraphs and actors stay readable through the dense walls.
            overlapping = any(prop.rect.collidepoint(actor.position)
                              for actor in [world.player, *world.enemies] if actor.alive)
            image.set_alpha(85 if overlapping else 230)
            center = self.point(screen.position)
            pygame.draw.ellipse(self.scene, (139, 190, 107), (center.x - 30, center.y - 10, 60, 20), 1)
            for notch in range(screen.shots_taken):
                x = 30 + notch * 24
                pygame.draw.lines(image, (241, 219, 139), False,
                                  [(x - 5, 48), (x + 4, 53), (x - 3, 59)], 3)
        self.scene.blit(image, image.get_rect(center=self.point(prop.position)))

    def draw(self, screen, world, debug, fps, paused):
        self._ground(world)
        self.dim_flash = getattr(world, "reduce_flash", False)
        if world.warden and world.warden.marks and self.mist is None:
            arena_art.warnings(self, world.warden)
        visible = self.camera.visible_rect.inflate(180, 180)
        for position, frame, age in self.trails:
            ghost = frame.copy()
            ghost.set_alpha(int(100 * age / .16))
            if getattr(world, "gear", {}).get("Trail") == "Plum rain":
                center = self.point(position)
                for i in range(3):
                    drift = Vector2(1,0).rotate(i*120 + age*480) * (45 - age*145)
                    pygame.draw.ellipse(self.scene, (248,172,190), (*tuple(center + drift),7,4))
            self.scene.blit(ghost, ghost.get_rect(center=self.point(position)))
        objects = []
        for cache in world.caches:
            if visible.collidepoint(cache.position):
                objects.append((cache.position.y + 12, "cache", cache))
        for rect, depth, prop in self.props:
            if visible.colliderect(rect):
                objects.append((depth, "prop", prop))
        for screen_cover in world.room.bamboo:
            if visible.colliderect(screen_cover.prop.rect):
                objects.append((screen_cover.position.y + 12, "bamboo", screen_cover))
        for anchor, image in self.signposts:
            if visible.collidepoint(anchor) and world.room.rules.visible_enemy(world.player.position, anchor):
                objects.append((anchor.y, "signpost", (anchor, image)))
        for enemy in world.enemies:
            if visible.collidepoint(enemy.position):
                objects.append((enemy.position.y + 24, "enemy", enemy))
        objects.append((world.player.position.y + 24, "player", world.player))
        if world.echo is not None:
            objects.append((world.echo.position.y + 24, "echo", world.echo))
        for _, kind, entity in sorted(objects, key=lambda item: item[0]):
            if kind == "prop":
                self._prop(entity, world)
            elif kind == "signpost":
                anchor, image = entity
                self.scene.blit(image, image.get_rect(midbottom=self.point(anchor)))
            elif kind == "bamboo":
                self._bamboo(entity, world)
            elif kind == "cache":
                self.reward_ui.cache(self.scene, entity, world, self.camera)
            elif kind == "enemy":
                self._enemy(entity)
            elif kind == "echo":
                self._echo(entity)
            else:
                self._player(world)
        for name, rect in world.room.gates:
            if name in world.room.open_gates or not visible.colliderect(rect):
                continue
            vertical = rect.height > rect.width
            count = round(max(rect.size) / S.TILE_SIZE)
            for i in range(count):
                position = Vector2(rect.center)
                position[1 if vertical else 0] = (rect.top if vertical else rect.left) + (i + .5) * S.TILE_SIZE
                self._prop(Prop(world.room.palette["fence"], position, 90 if vertical else 0), world)
        if world.practice and world.tutorial.stage == "Block with cover":
            spot = self.point(world.tutorial.shelter)
            pygame.draw.ellipse(self.scene, MINT, pygame.Rect(spot.x-23, spot.y-10, 46, 20), 3)
        # Mist and gust indicators carry information even with reduced motion.
        self._weather(world)
        if self.mist is not None and world.warden and world.warden.marks:
            arena_art.warnings(self, world.warden)
        # Telegraphs and every incoming projectile stay readable above the mist.
        for enemy in world.enemies:
            if enemy.state == EnemyState.ATTACK and visible.collidepoint(enemy.position):
                position = self.point(enemy.position)
                if enemy.boss and world.reading.rules < 17:
                    from shroud.bosses import warning
                    warning(self.scene,position,enemy,GOLD)
                for angle in (() if enemy.boss else enemy.shot_angles()):
                    direction = (enemy.locked_target-enemy.position if enemy.role == "skirmisher" else enemy.aim)
                    d = direction.normalize() if direction else enemy.aim
                    if enemy.role == "tank":
                        arc = [position+d.rotate(i)*105 for i in range(-90,91,6)]
                        pygame.draw.lines(self.scene, GOLD, True, [position,*arc], 2)
                    else:
                        reach = max(295, enemy.locked_target.distance_to(enemy.position) + 24)
                        tip = position + d.rotate(angle) * reach
                        pygame.draw.line(self.scene, INK, position, tip, 4)
                        pygame.draw.line(self.scene, GOLD, position, tip, 2)
                progress = 1 - enemy.timer / enemy.warning_duration
                pygame.draw.circle(self.scene, GOLD, position, int(42 - progress * 10), 2)
        for projectile in world.projectiles:
            if not visible.collidepoint(projectile.position):
                continue
            position = self.point(projectile.position)
            if projectile.kind == "shuriken":
                source = self._asset("projectile_echo_shuriken") if projectile.owner == "echo" else self.sprites.shuriken
                if not getattr(world,"quiet_fx",False):
                    from shroud.ink import art
                    axis = projectile.velocity.normalize() if projectile.velocity.length_squared() else Vector2(1,0)
                    trail = pygame.transform.rotate(art("shuriken-trail",(31,15)),-Vector2(1,0).angle_to(axis))
                    self.scene.blit(trail,trail.get_rect(center=position-axis*14))
                source=style_image(source,getattr(world,"gear",{}).get("Shuriken")) if projectile.owner=="player" else source
                if projectile.owner == "player" and getattr(world,"gear",{}).get("Shuriken") == "Sunwheel":
                    pygame.draw.circle(self.scene, GOLD, position, 17, 2)
                star = pygame.transform.rotate(source,-world.time*950)
                self.scene.blit(star, star.get_rect(center=position))
            elif projectile.velocity.length_squared():
                color = MINT if projectile.team == "player" else GOLD
                tail = position - projectile.velocity.normalize() * 17
                pygame.draw.line(self.scene, (84, 100, 83), tail, position, 7)
                pygame.draw.line(self.scene, color, tail, position, 3)
                pygame.draw.circle(self.scene, PAPER, position, 4)
                arrow = pygame.transform.rotate(self._asset("projectile_gold_arrow"), -Vector2(1, 0).angle_to(projectile.velocity))
                self.scene.blit(arrow, arrow.get_rect(center=position))
        self._impacts(world)
        self.scene.set_clip(None)
        screen.fill(INK)
        offset = (self.rng.uniform(-world.shake, world.shake), self.rng.uniform(-world.shake, world.shake))
        if debug:
            draw_debug(self.scene, world, self.small, fps, self.camera)
        view = self.camera.display_view
        if (not world.shake and screen.get_masks() == self.world_layer.get_masks()
                and screen.get_rect().contains(view)):
            # Scale straight into the final RGB surface, avoiding a full viewport copy.
            pygame.transform.scale(self.world_layer, view.size, screen.subsurface(view))
        else:
            pygame.transform.scale(self.world_layer, view.size, self.zoomed_layer)
            screen.blit(self.zoomed_layer, Vector2(view.topleft) + Vector2(offset))
        self._hud(screen, world)
        if world.complete:
            self._completion(screen, world)
        elif paused or not world.player.alive:
            UI.clear_text(screen)
            shade = pygame.Surface((S.WIDTH, S.HEIGHT), pygame.SRCALPHA)
            shade.fill((12, 22, 23, 170))
            screen.blit(shade, (0, 0))
            title = "Paused" if paused else "Back to the shadows"
            subtitle = "P to resume · Esc for menu" if paused else "ENTER to retry refuge  /  R to restart level  /  F2 levels"
            if not paused and world.checkpoint is None:
                subtitle = "ENTER or R to restart level  /  F2 levels"
            for text, font, y, color in ((title, self.large, 343, PAPER), (subtitle, self.font, 404, MINT)):
                UI.text(screen,text,(640,y),48 if font is self.large else 22,color,font is self.large,True)

    def _weather(self, world):
        if self.mist is not None:
            self.scene.blit(self.mist, self.point(world.player.position) - Vector2(S.WIDTH, S.HEIGHT))
        # Deterministic ambience consumes neither simulation RNG nor extra entities.
        biome=world.room.biome
        quiet = getattr(world, "quiet_fx", False)
        if not quiet and biome in ("snow","bamboo","marsh"):
            now=world.biome_elapsed
            for i in range(18 if biome=="snow" else 10):
                x=(i*163+now*(14 if biome=="snow" else 24))%self.scene.get_width()
                y=(i*97+now*(31 if biome=="snow" else 42))%self.scene.get_height()
                if biome=="snow":
                    pygame.draw.circle(self.scene,(197,209,210),(round(x),round(y)),1+i%2)
                elif biome=="bamboo":
                    pygame.draw.line(self.scene,(134,147,112),(x,y),(x+3,y+2),1)
                else:
                    pygame.draw.line(self.scene,(129,148,144),(x,y),(x-2,y+6),1)
        rules = world.room.rules
        if rules.wind_acceleration:
            phase, _ = rules.wind_phase(world.biome_elapsed)
            if phase != "calm":
                direction = Vector2(rules.wind_direction).normalize()
                color = GOLD if phase == "warning" else MINT
                origin = Vector2(self.camera.viewport.right - 100, self.camera.viewport.top + 36)
                tip = origin + direction * 32
                pygame.draw.line(self.scene, color, origin - direction * 25, tip, 3)
                for angle in (-30, 30):
                    pygame.draw.line(self.scene, color, tip, tip - direction.rotate(angle) * 12, 3)
                if phase == "gust" and not quiet:
                    for i in range(18):
                        offset = direction * world.biome_elapsed * 180
                        start = Vector2((i * 173 + offset.x) % self.camera.viewport.w,
                                        self.camera.viewport.top + (i * 97 + offset.y) % self.camera.viewport.h)
                        pygame.draw.line(self.scene, (136, 165, 162), start, start + direction * 24, 1)

    def _completion(self, screen, world):
        UI.clear_text(screen)
        shade = pygame.Surface((S.WIDTH, S.HEIGHT), pygame.SRCALPHA)
        shade.fill((12, 22, 23, 225))
        screen.blit(shade, (0, 0))
        data = world.room.data
        following = getattr(world, "next_layout", None)
        rows = ["Path cleared" if following else "Journey complete", data["name"],
                f"{getattr(world, 'run_position', 1)} / {getattr(world, 'run_length', 1)}  ·  {BIOME_NAMES[world.room.biome]}",
                "Next: " + following if following else "All levels in this run are complete.",
                "Enter  Continue" if following else "Esc  Open menu for a new journey",
                "Esc  Menu"]
        if not following and hasattr(world, "journey"):
            rows[3] = f"Final score   {world.journey.result()['score']} / 100"
        for i, text in enumerate(rows):
            font = self.large if i == 0 else self.font
            UI.text(screen, text, (640,245+i*49),48 if i==0 else 22, PAPER, i==0, True)

    def _enemy(self, enemy):
        position = self.point(enemy.position)
        if enemy.role in ("tank", "skirmisher", "deflector", "warden"):
            from shroud.bosses import PATTERNS
            chain = enemy.role == "skirmisher" or enemy.boss=="duelist"
            state = "move" if enemy.moving else "idle"
            if not enemy.alive:
                state = "defeated"
            elif enemy.flash > 0:
                state = "hurt"
            elif enemy.marks and enemy.clock >= enemy.warning_duration:
                state = "chain_attack" if chain else "attack"
            elif enemy.boss == "duelist" and enemy.state == EnemyState.COOLDOWN:
                state = "interrupted" if enemy.clock < enemy.warning_duration else "recovery"
            elif enemy.state == EnemyState.ATTACK:
                state = "chain_windup" if chain else "windup"
            elif enemy.state == EnemyState.COOLDOWN and enemy.timer > S.ENEMY_COOLDOWN * enemy.difficulty[1] - .18:
                state = "chain_attack" if chain else "attack"
            family = PATTERNS[enemy.boss].prefix if enemy.boss else {"tank": "enemy_heavy_", "skirmisher": "enemy_chain_duelist_", "deflector": "enemy_sword_",
                                 "warden": "enemy_bell_"}[enemy.role]
            image = self._asset(family + state)
            if enemy.aim.x < 0:
                if image not in self.flipped:
                    self.flipped[image] = pygame.transform.flip(image, True, False)
                image = self.flipped[image]
        elif enemy.sprite == "enemy_ranged_idle":
            state = "idle"
            if not enemy.alive:
                state = "defeated"
            elif enemy.flash > 0:
                state = "hurt"
            elif enemy.state == EnemyState.ATTACK:
                state = "telegraph" if enemy.timer > S.ENEMY_TELEGRAPH * enemy.difficulty[0] / 2 else "aim"
            elif enemy.state == EnemyState.COOLDOWN and enemy.timer > S.ENEMY_COOLDOWN * enemy.difficulty[1] - .15:
                state = "fire"
            image = self._asset(f"enemy_ranged_{state}")
            if enemy.aim.x < 0:
                if image not in self.flipped:
                    self.flipped[image] = pygame.transform.flip(image, True, False)
                image = self.flipped[image]
        else:
            image = self._asset(enemy.sprite)
        if not enemy.alive and enemy.sprite not in ("enemy_ranged_idle", "enemy_bell_idle"):
            image = pygame.transform.rotate(image, 90)
            image.set_alpha(75)
        elif enemy.flash > 0 and not getattr(self,"dim_flash",False):
            image = image.copy()
            image.fill((150, 150, 130, 0), special_flags=pygame.BLEND_RGBA_ADD)
        if enemy.boss and enemy.alive:
            open_guard = enemy.state == EnemyState.COOLDOWN and not enemy.pending
            if open_guard:
                pygame.draw.circle(self.scene, INK, position, 46, 5)
                pygame.draw.circle(self.scene, MINT, position, 45, 3)
            elif enemy.boss == "guardian":
                for i in range(4):
                    pygame.draw.arc(self.scene, GOLD, (position.x-44,position.y-44,88,88),
                                    i*math.pi/2+.18,(i+1)*math.pi/2-.18,4)
        self.scene.blit(image, image.get_rect(center=position))
        if enemy.alive:
            if enemy.ward:
                pygame.draw.circle(self.scene, MINT, position, 40, 3)
            pygame.draw.rect(self.scene, INK, (position.x - 25, position.y - 39, 50, 4), border_radius=2)
            pygame.draw.rect(self.scene, RED, (position.x - 25, position.y - 39,
                             50 * enemy.health / enemy.max_health, 4), border_radius=2)
            if self.room.marks_guard(enemy.group):
                center = position + Vector2(0, -49)
                pygame.draw.polygon(self.scene, GOLD, [center + Vector2(0, -4), center + Vector2(4, 0),
                                                       center + Vector2(0, 4), center + Vector2(-4, 0)])
            if enemy.shooting:
                pygame.draw.circle(self.scene, GOLD if enemy.state == EnemyState.ATTACK else RED,
                                   position + enemy.aim * 14, 4)

    def _player(self, world) -> None:
        player, pos = world.player, self.point(world.player.position)
        pygame.draw.ellipse(self.scene, (98, 119, 102), (pos.x - 23, pos.y + 20, 46, 14))
        frame = UI.outfit_frame(self.frame, world.outfit)
        frame=style_image(frame,getattr(world,"gear",{}).get("Mask"),band=True)
        if player.flash > 0 and not getattr(world,"reduce_flash",False):
            frame = frame.copy()
            frame.fill((180, 180, 150, 0), special_flags=pygame.BLEND_RGBA_ADD)
        elif player.invulnerability > 0 and (getattr(world,"reduce_flash",False) or int(world.time * 18) % 2):
            frame = frame.copy()
            frame.set_alpha(125)
        if not player.alive:
            frame = pygame.transform.rotate(frame, 90)
        self.scene.blit(frame, frame.get_rect(center=pos))
        aim = player.aim_direction if player.mouse_aiming else player.facing
        marker = pos + aim * 42
        perpendicular = Vector2(-aim.y, aim.x)
        if player.alive:
            pygame.draw.polygon(self.scene, MINT, [marker + aim * 7,
                                marker - aim * 4 + perpendicular * 4,
                                marker - aim * 4 - perpendicular * 4])
            self._aim_guide(player, aim)
        if player.attack is not None and player.attack.kind == "slash":
            self._effect("fx_slash", player.timing.animation_time(player.state_time) / S.SLASH_DURATION, player.position, player.facing, getattr(world,"gear",{}).get("Blade"))
            angle = math.atan2(-player.facing.y, player.facing.x)
            reach = player.attack.reach
            rect = pygame.Rect(0, 0, reach * 2, reach * 2)
            rect.center = pos
            pygame.draw.arc(self.scene, MINT if player.action_charge > 0.5 else PAPER,
                            rect, angle - math.pi / 2, angle + math.pi / 2,
                            4 if player.damage_active else 1)
        if player.parry_active:
            angle = math.atan2(-player.facing.y, player.facing.x)
            rect = pygame.Rect(0, 0, S.PARRY_REACH * 2, S.PARRY_REACH * 2)
            rect.center = pos
            pygame.draw.arc(self.scene, GOLD, rect, angle - math.pi / 2, angle + math.pi / 2, 3)
        if player.state == PlayerState.DASHING:
            self._effect("fx_dash", player.state_time / S.DASH_DURATION, player.position, player.facing)
        elif player.state == PlayerState.MOVING:
            self._effect("fx_movement_dust", (world.time % .45) / .45, player.position + Vector2(0, 24))

    def _aim_guide(self, player, aim):
        if player.held_action is None:
            return
        pos, progress = self.point(player.position), player.hold_progress
        color = MINT if progress >= 1 else GOLD
        if player.held_action == "throw":
            # The guide includes the star's 24-pixel spawn offset.
            distance = S.SHURIKEN_RANGE + 24
            spread = S.SHURIKEN_SPREAD * (1 - progress)
            for sign in (-1, 1):
                direction = aim.rotate(sign * spread)
                pygame.draw.aaline(self.scene, color, pos + direction * 49, pos + direction * distance)
            tip = pos + aim * distance
            pygame.draw.circle(self.scene, color, tip, 5, 1)
            label = "PRECISE" if progress >= 1 else f"FOCUS {progress:.0%}"
        else:
            reach = player.rewards.effective().slash_reach * (1 + progress * (S.SLASH_CHARGE_REACH - 1))
            angle = math.atan2(-aim.y, aim.x)
            rect = pygame.Rect(0, 0, reach * 2, reach * 2)
            rect.center = pos
            pygame.draw.arc(self.scene, color, rect, angle - math.pi / 2, angle + math.pi / 2, 2)
            label = "CHARGED" if progress >= 1 else f"CHARGE {progress:.0%}"
        pygame.draw.rect(self.scene, INK, (pos.x - 30, pos.y + 43, 60, 5), border_radius=2)
        pygame.draw.rect(self.scene, color, (pos.x - 30, pos.y + 43, 60 * progress, 5), border_radius=2)
        text = self.small.render(label, True, color)
        self.scene.blit(text, text.get_rect(center=(pos.x, pos.y + 61)))

    def _echo(self, echo):
        pose = "idle"
        if echo.state == EchoState.FADING:
            pose = "fade"
        elif echo.state == EchoState.ATTACKING:
            pose = "slash" if echo.action == "slash" else "shuriken"
        elif echo.state == EchoState.ATTACK_QUEUED:
            pose = "activation"
        # Single-pose Echo exports have no north/south variants. Keep the original
        # four-direction body animation so its face agrees with its captured attack.
        animation = self.sprites.animations[echo.animation_name]
        frames = self.sprites.frames[echo.animation_name]
        elapsed = echo.timing.animation_time(echo.state_time) if echo.state in (EchoState.ATTACKING, EchoState.FADING) else echo.state_time
        index = int(elapsed / animation.frame_duration)
        index = index % len(frames) if animation.looping else min(index, len(frames) - 1)
        frame = frames[index].copy()
        frame.fill((25, 52, 58, 0), special_flags=pygame.BLEND_RGBA_ADD)
        frame.fill((100, 155, 165, 255), special_flags=pygame.BLEND_RGBA_MULT)
        frame.set_alpha(echo.alpha)
        self.scene.blit(frame, frame.get_rect(center=self.point(echo.position)))
        if echo.state == EchoState.WAITING and echo.state_time < .32:
            self._effect("fx_echo_spawn", echo.state_time / .32, echo.position)
        elif echo.state == EchoState.ATTACK_QUEUED:
            self._effect("fx_echo_activation", echo.state_time / S.ECHO_DELAY, echo.position)
        elif echo.state == EchoState.ATTACKING:
            trace = self._asset(f"shadow_echo_{pose}_trace")
            trace = pygame.transform.rotate(trace, -Vector2(1, 0).angle_to(echo.facing))
            self.scene.blit(trace, trace.get_rect(center=self.point(echo.position)))
        marker = pygame.Surface((76, 24), pygame.SRCALPHA)
        pygame.draw.ellipse(marker, (*MINT, echo.alpha), (1, 1, 74, 22), 1)
        self.scene.blit(marker, (self.point(echo.position).x - 38, self.point(echo.position).y + 16))
        if echo.parry_active:
            angle = math.atan2(-echo.facing.y, echo.facing.x)
            rect = pygame.Rect(0, 0, S.PARRY_REACH * 2, S.PARRY_REACH * 2)
            rect.center = self.point(echo.position)
            pygame.draw.arc(self.scene, MINT, rect, angle - math.pi / 2, angle + math.pi / 2, 2)

    def _impacts(self, world) -> None:
        for effect in world.impacts:
            position = self.point(effect.position)
            progress = 1 - effect.remaining / 0.32
            name = {"parry": "fx_deflect", "echo": "fx_echo_activation", "wall": "fx_impact_dust", "bamboo": "fx_impact_dust", "bamboo_hit": "fx_impact_dust",
                    "defeat": "fx_defeat"}.get(effect.kind, "fx_hit")
            self._effect(name, progress, effect.position)
            color = {"parry": MINT, "echo": MINT, "hurt": RED, "defeat": GOLD, "bamboo": (177, 223, 127), "bamboo_hit": (241, 219, 139)}.get(effect.kind, PAPER)
            radius = int(8 + progress * (44 if effect.kind == "parry" else 24))
            pygame.draw.circle(self.scene, color, position, radius, max(1, int(3 * (1 - progress))))
            if effect.kind != "wall" and not getattr(world, "quiet_fx", False):
                for i in range(6):
                    direction = Vector2(1, 0).rotate(i * 60 + 20)
                    pygame.draw.line(self.scene, color, position + direction * radius,
                                     position + direction * (radius + 9 * (1 - progress)), 2)
            if effect.kind == "parry":
                label = self.font.render("DEFLECT", True, INK)
                rect = label.get_rect(center=(position.x, position.y - 42 - progress * 12))
                pygame.draw.rect(self.scene, MINT, rect.inflate(16, 8), border_radius=3)
                self.scene.blit(label, rect)

    def _effect(self, name, progress, position, direction=None, style=None):
        index = min(3, max(1, int(progress * 3) + 1))
        image = style_image(self._asset(f"{name}_{index:02}"),style)
        if direction is not None:
            image = pygame.transform.rotate(image, -Vector2(1, 0).angle_to(direction))
        self.scene.blit(image, image.get_rect(center=self.point(position)))

    def field_note(self, screen, title, message):
        width = min(830, max(390, UI.font(23).size(message)[0] + 56))
        lines = [""]
        for word in message.split():
            line = (lines[-1] + " " + word).strip()
            if lines[-1] and UI.font(23).size(line)[0] > width - 48:
                lines.append(word)
            else:
                lines[-1] = line
        panel = pygame.Rect(0, 0, width, 42 + 26 * len(lines))
        panel.midbottom = (640, 665)
        pygame.draw.rect(screen, INK, panel, border_radius=5)
        pygame.draw.rect(screen, (148, 130, 93), panel, 1, border_radius=5)
        pygame.draw.line(screen, GOLD, (panel.x + 2, panel.y + 9), (panel.x + 2, panel.bottom - 9), 3)
        UI.text(screen, title, (panel.x + 20, panel.y + 5), 18, GOLD)
        for index, line in enumerate(lines):
            UI.text(screen, line, (panel.x + 20, panel.y + 28 + 26 * index), 23, PAPER)

    def _phone_hud(self,screen,world):
        from shroud.ink import COLORS as c
        top,bottom,_=world.mobile_layout
        y=round(top+16)
        for box in ((42,y,226,64),(350,y,565,64)):
            pygame.draw.rect(screen,c["ink"],box,border_radius=5)
            pygame.draw.rect(screen,c["jade"],box,1,border_radius=5)
        UI.text(screen,"VITALITY",(56,y+4),19,c["muted"])
        UI.text(screen,f"{world.player.health}/{world.player.max_health}",(198,y+3),20,PAPER)
        for i in range(world.player.max_health):
            w=192/world.player.max_health
            pygame.draw.rect(screen,RED if i<world.player.health else c["jade"],(57+i*w,y+37,w-4,10))
        name=world.room.data["name"] if world.room.data else "Training grounds"
        done,total=world.room.guard_progress(world.enemies)
        line=("Reach the shrine" if done==total else f"Clear the patrol   ·   {done} / {total}")
        if world.practice and not world.tutorial.done:
            name,line=DRILLS[world.tutorial.index]
            line=TOUCH_DRILLS.get(name,line)
        boss=world.warden if world.room.gates_cleared else None
        if not world.practice and world.room.data and world.room.data["id"] == "training_01" and not done:
            line = "Move with the stick   ·   Tap the blade near a guard"
        if boss and boss.alive:
            from shroud.bosses import PATTERNS
            name=PATTERNS[boss.boss or "warden"].name+("   II" if boss.phase==2 else "   I")
            line=guardians.prompt(boss) if world.reading.rules >= 17 else "Watch the marked attack"
            pygame.draw.rect(screen,c["jade"],(350,y+66,565,8))
            pygame.draw.rect(screen,RED,(350,y+66,round(565*boss.health/boss.max_health),8))
        if world.counter_hint_until>world.time and not (boss and boss.alive):
            line=world.counter_hint
        elif getattr(world,"reward_notice","") and not (boss and boss.alive):
            line=world.reward_notice
        if self.room.data and not world.practice and not (boss and boss.alive):
            from shroud.rewards import nearby_cache
            if nearby_cache(world):
                line = "Tap the chest to choose a scroll"
        UI.text(screen,name,(365,y+2),24,PAPER,True)
        size = 22
        while size > 15 and UI.font(round(size * UI.TEXT_SCALE)).size(line)[0] > 540:
            size -= 1
        UI.text(screen,line,(365,y+31),size,c["gold"])
        if self.phone_map and not world.practice:
            # Reposition only the cached map. Walls and floor tiles are drawn once per room.
            self.phone_map.frame.midtop = (1197, y+82)
            pygame.draw.rect(screen,c["muted"],self.phone_map.frame.inflate(4,4),1)
            self.phone_map.draw(screen,world)
        if world.room.biome!="grounds" and not world.practice and world.elapsed<5:
            UI.text(screen,BIOME_NAMES[world.room.biome],(62,y+68),19,c["paper"])

    def _hud(self, screen: pygame.Surface, world) -> None:
        if getattr(world,"mobile_layout",None):
            self._phone_hud(screen,world)
            return
        pygame.draw.rect(screen, INK, (0, 0, S.WIDTH, 128))
        pygame.draw.rect(screen, INK, (0, 737, S.WIDTH, 63))
        brass = (198, 159, 93)
        lacquer = (50, 40, 37)
        pygame.draw.line(screen, brass, (0, 127), (S.WIDTH, 127))
        if world.practice:
            UI.text(screen, "Training courtyard", (48, 33), 36, PAPER, serif=True)
            training = world.tutorial
            if not training.done:
                title, detail = DRILLS[training.index]
                if getattr(world, "touch_mode", False):
                    detail = TOUCH_DRILLS.get(title, detail)
                self.field_note(screen, f"{training.index+1} / {len(DRILLS)}   ·   {title}", detail)
            controls = ("Skip   Next drill      Pause   Leave tutorial" if getattr(world, "touch_mode", False)
                        else "Enter   Skip this drill       Esc   Leave tutorial")
            self.text(screen, controls, (48, 758), MUTED, self.small)
            return
        # Keep guard warnings in the arena below these three HUD panels.
        from shroud.ink import COLORS
        for box in ((24,12,286,98),(331,12,622,98)):
            pygame.draw.rect(screen,COLORS["panel"],box,border_radius=5)
            pygame.draw.rect(screen,COLORS["jade"],box,1,border_radius=5)
        UI.text(screen,"VITALITY",(44,24),18,brass)
        UI.text(screen,f"{world.player.health} / {world.player.max_health}",(211,22),21,PAPER)
        for i in range(world.player.max_health):
            width=242/world.player.max_health
            pygame.draw.rect(screen,RED if i<world.player.health else (66,68,60),(44+i*width,58,width-4,11))
        UI.text(screen,BIOME_NAMES[world.room.biome]+"   /   "+str(world.run_position)+" of "+str(world.run_length),(44,77),18,MUTED)
        earned,total=world.room.guard_progress(world.enemies)
        boss_fight=earned==total and world.warden and world.warden.alive
        label=world.room.data["name"] if world.room.data else "Training grounds"
        caption="Reach the shrine" if earned==total else f"Clear the patrol   ·   {earned} / {total}"
        if world.room.route_quotas and earned<total:
            caption+="   ·   Either route counts"
        if boss_fight:
            from shroud.bosses import PATTERNS
            boss=PATTERNS[world.warden.boss or "warden"]
            label=boss.name+("   ·   Phase II" if world.warden.phase==2 else "   ·   Phase I")
            caption=guardians.prompt(world.warden) if world.reading.rules>=17 else boss.hint
        UI.text(screen,label,(352,21),28,PAPER,serif=True)
        UI.text(screen,caption,(352,61),20,COLORS["muted"])
        if boss_fight:
            pygame.draw.rect(screen,RED,(352,93,round(575*world.warden.health/world.warden.max_health),4))
        else:
            pygame.draw.line(screen,COLORS["jade"],(352,94),(926,94),2)
            if total:
                pygame.draw.line(screen,brass,(352,94),(352+round(574*earned/total),94),3)
        hint = "Bamboo walls: slash a path or go around. Three shots break a cluster." if world.room.bamboo and not world.room.gates_cleared else self._objective(world)
        if world.room.biome == "snow" and not world.room.gates_cleared:
            hint = "Ice: release movement early to brake; sprinting needs more stopping room."
        elif world.room.biome == "marsh" and not world.room.gates_cleared:
            hint = "Mist: scout the next clearing. TAB shows landmarks; distant enemies stay hidden."
        elif world.room.rules.wind_acceleration:
            phase, remaining = world.room.rules.wind_phase(world.biome_elapsed)
            direction = Vector2(world.room.rules.wind_direction)
            bearing = ("EAST" if direction.x > 0 else "WEST") if abs(direction.x) >= abs(direction.y) else ("SOUTH" if direction.y > 0 else "NORTH")
            hint = {"calm": f"Wind calm / warning in {remaining:.1f}s",
                    "warning": f"WIND {bearing} IN {remaining:.1f}s / shots will drift",
                    "gust": f"WIND {bearing} / {remaining:.1f}s / all shots drift; close in or wait"}[phase]
            if world.exit_open:
                hint += " / Seals open: reach the exit."
            elif boss_fight:
                hint += " / Defeat the guardian."
        if self.minimap:
            panel = pygame.Rect(973, 5, 287, 124)
            pygame.draw.rect(screen, nav.BORDER, panel, 1, border_radius=5)
            self.minimap.draw(screen, world)
            nav.player_marker(screen, (1177, 21), 5)
            screen.blit(self.minimap.enemy_icon, (1172, 37))
            screen.blit(self.minimap.chest_icons[True], (1172, 58))
            pygame.draw.rect(screen, nav.EXIT, (1172, 80, 10, 10), 2)
            for y, label in ((11, "You"), (32, "Enemy"), (53, "Chest"), (74, "Exit")):
                UI.text(screen, label, (1190, y), 17, PAPER)
            if not getattr(world, "touch_mode", False):
                UI.text(screen, "Tab  Map", (1169, 100), 18, MUTED)
        if boss_fight and world.reading.rules >= 17:
            hint = mastery.progress(world.reading) or "A green ring means the guard is open."
        elif world.time < world.counter_hint_until:
            self.field_note(screen, "Guard counter", world.counter_hint)
        elif getattr(world, "reward_notice", ""):
            self.field_note(screen, "Scrolls", world.reward_notice)
        elif world.elapsed < 4:
            effect = {"snow": "Release movement early. Ice takes longer to brake.",
                      "wind": "Gusts bend shots. Watch the wind arrow before throwing.",
                      "bamboo": "Slash through bamboo cover to open a path.",
                      "marsh": "Move into the mist to reveal the next guard.",
                      "grounds": "Firm footing and open sightlines."}
            if world.reading.layout=="training_01":
                self.field_note(screen, "First steps", "WASD to move. E opens the chest. Click to slash.")
            else:
                self.field_note(screen, BIOME_NAMES[world.room.biome], effect[world.room.biome])
        elif world.reading.trial and world.elapsed < 9 and not world.room.gates_cleared:
            self.field_note(screen, "Next patrol", TRIAL_HINTS[world.reading.trial])
        if not world.developer_view:
            self.text(screen, self._objective(world) if world.elapsed < 4 else hint, (32, 758), PAPER, self.small)
        if getattr(world, "developer_view", False):
            traits = world.journey.scores()
            line = (f"Fortitude  {traits['fortitude']}     Adaptability  {traits['adaptability']}"
                    f"     Risk taking  {traits['risk_taking']}")
            self.text(screen, line, (380, 758), MINT, self.small)
            deadline = world.reading.pressure_until if world.reading.rules >= 8 else world.reading.recovery_until
            remaining = deadline - world.time
            feedback = (f"Pressure  {remaining:.1f}s left" if remaining >= 0
                        else world.reading.reasons.get("fortitude", ""))
            self.text(screen, feedback, (380, 778), MINT, self.small)
        if not getattr(world, "touch_mode", False):
            self.text(screen, "Esc  Pause", (1103, 758), PAPER, self.small)
            value = world.player.cooldowns["dash"]
            self.text(screen, f"Dash  {value:.1f}s" if value > 0 else "Dash  ready", (951, 758), brass, self.small)

    def _objective(self, world):
        area, objective = world.room.area_at(world.player.position)
        if world.difficulty == "gentle" and area == "Echo lesson":
            objective = "Clear the two marked targets to open the exit."
        if world.room.gates_cleared and not world.exit_open:
            from shroud.bosses import PATTERNS
            objective = (guardians.prompt(world.warden) if world.reading.rules >= 17
                         else PATTERNS[world.warden.boss or "warden"].hint)
        elif world.exit_open:
            objective = "All seals open — reach the mint exit. TAB shows the route."
        elif area == "Combat courtyard" and "courtyard" in world.room.open_gates:
            objective = "North gate open — follow the path"
        elif area == "Final challenge" and "final" in world.room.open_gates:
            objective = "West gate open — reach the exit garden"
        if area == "Arrival": objective = "Explore the courtyard and open a chest."
        if "WASD" in objective: objective = "Explore the courtyard and open a chest."
        return objective

    def draw_selector(self, screen, selected, biome=None):
        screen.fill(INK)
        self.text(screen, "CHOOSE LAYOUT AND BIOME", (52, 34), PAPER, self.title)
        self.text(screen, "WASD / arrows: layout    B: biome    ENTER: new run    F2 / ESC: cancel", (54, 86), MUTED)
        for index, level_id in enumerate(LEVEL_IDS):
            data = load_level(level_id)
            x, y = 54 + (index // SELECTOR_ROWS) * 620, 134 + (index % SELECTOR_ROWS) * 45
            if index == selected:
                pygame.draw.rect(screen, (48, 70, 65), (x - 12, y - 7, 586, 39), border_radius=6)
            self.text(screen, f"{index + 1:02}  {data['name']}", (x, y), MINT if index == selected else PAPER)
            self.text(screen, f"{data['size'][0]} x {data['size'][1]} tiles", (x + 440, y + 2), MUTED, self.small)
        self.text(screen, "BIOME / B TO CHANGE", (54, 555), MUTED, self.small)
        labels = {None: "Random", "grounds": "Grounds", "snow": "Snow",
                  "marsh": "Marsh", "wind": "Wind", "bamboo": "Bamboo"}
        for index, choice in enumerate((None, *BIOME_IDS)):
            x = 54 + index * 196
            pygame.draw.rect(screen, (48, 70, 65) if choice == biome else (28, 42, 43),
                             (x - 12, 580, 182, 38), border_radius=6)
            self.text(screen, labels[choice], (x, 590), MINT if choice == biome else MUTED)
        descriptions = {
            None: "Open with a random biome. Later rooms can adapt during the journey.",
            "grounds": "Grounds: immediate movement and full visibility.",
            "snow": "Snow: slippery starts, wider turns and longer braking distances.",
            "marsh": "Marsh: distant scenery and enemies fade; incoming shots stay visible.",
            "wind": "Wind: 3s calm, 1s warning, then 8s of strong gusts that bend every shot.",
            "bamboo": "Bamboo: solid walls on every layout; one slash or three shots cut a cluster.",
        }
        self.text(screen, descriptions[biome], (54, 636), PAPER)
        self.text(screen, "A chosen biome stays selected for the run and restarts. Layout names do not set the biome.",
                  (54, 666), MUTED, self.small)
        selected_data = load_level(LEVEL_IDS[selected])
        # Wrap by measured font width so authored briefings cannot run off screen.
        words, line, y = selected_data["briefing"].split(), "", 704
        for word in words:
            if self.font.size(line + word)[0] > 1140:
                self.text(screen, line, (54, y), GOLD)
                line, y = "", y + 25
            line += word + " "
        self.text(screen, line, (54, y), GOLD)

    def draw_map(self, screen, world):
        if self.overview is None:
            return
        UI.clear_text(screen)
        screen.fill(INK)
        self.text(screen, world.room.data["name"], (48, 30), PAPER, self.title)
        nav.player_marker(screen, (57, 99), 7)
        screen.blit(self.overview.enemy_icon, (129, 90))
        screen.blit(self.overview.chest_icons[True], (233, 90))
        pygame.draw.circle(screen, nav.SEAL, (347, 99), 9, 1)
        pygame.draw.rect(screen, nav.EXIT, (483, 93, 12, 12), 2)
        pygame.draw.circle(screen, nav.REFUGE, (558, 99), 6, 1)
        for x, label in ((73, "You"), (155, "Enemy"), (259, "Chest"), (364, "Seal target"),
                         (503, "Exit"), (571, "Refuge"),
                         (1041, "Tap to return" if getattr(world, "touch_mode", False) else "Tab / Esc  Return")):
            self.text(screen, label, (x, 86), MUTED)
        self.overview.draw(screen, world)
        hint = ("Defeat guards along either route to open the exit." if world.room.route_quotas
                else "Clear the seal targets to open the exit. Other sentries are optional.")
        if world.warden and world.warden.alive:
            hint = "Open the guard seals, then defeat the Bell Warden at the marked shrine."
        self.text(screen, hint, (48, 735), PAPER)


def draw_debug(surface: pygame.Surface, world, font: pygame.font.Font, fps: float, camera) -> None:
    player = world.player
    point = camera.world_to_scene
    surface.set_clip(camera.viewport)
    for entity in [player, *world.enemies]:
        if entity.alive:
            pygame.draw.circle(surface, (85, 245, 209), point(entity.position), entity.radius, 1)
    for wall in world.room.walls_near(camera.visible_rect):
        if camera.visible_rect.colliderect(wall):
            pygame.draw.rect(surface, (255, 194, 74), wall.move(point((0, 0))), 1)
    for cover in world.room.bamboo:
        if not cover.broken:
            pygame.draw.rect(surface, (177, 223, 127), cover.hitbox.move(point((0, 0))), 1)
    if player.damage_active:
        reach = player.attack.reach if player.attack.kind == "slash" else player.radius + 10
        pygame.draw.circle(surface, (255, 92, 97), point(player.position), reach, 1)
        pygame.draw.line(surface, (255, 92, 97), point(player.position), point(player.position + player.facing * reach), 2)
    if player.parry_active:
        pygame.draw.circle(surface, (251, 237, 136), point(player.position), S.PARRY_REACH, 2)
    for projectile in world.projectiles:
        pygame.draw.circle(surface, (255, 255, 255), point(projectile.position), projectile.radius, 1)
        pygame.draw.line(surface, (255, 255, 255), point(projectile.previous), point(projectile.position), 1)
    for position in [world.room.spawn, *world.room.enemy_spawns]:
        if camera.visible_rect.collidepoint(position):
            pygame.draw.circle(surface, GOLD, point(position), 8, 1)
    pygame.draw.rect(surface, MINT, world.room.bounds.move(point((0, 0))), 2)
    lines = [f"WORLD {player.position.x:.1f}, {player.position.y:.1f}",
             f"CAMERA {camera.offset.x:.1f}, {camera.offset.y:.1f}", f"{fps:5.1f} FPS  |  simulation 120 Hz", f"STATE  {player.state.name}  {player.state_time:.3f}s",
             f"VELOCITY  {player.velocity.x:.1f}, {player.velocity.y:.1f}",
             f"DASH  {player.cooldowns['dash']:.2f}s  |  SLASH  {player.cooldowns['slash']:.2f}s",
             f"PARRY  {'ACTIVE' if player.parry_active else 'closed'} / {player.timing.parry_window:.2f}s",
             f"HITBOX  {'active' if player.damage_active else 'off'}  |  projectiles {len(world.projectiles)}",
             "MINT: hurtboxes   RED: reach (front arc)   GOLD: parry"]
    echo = world.echo
    if echo is not None:
        position = point(echo.position)
        pygame.draw.line(surface, MINT, position - Vector2(8, 0), position + Vector2(8, 0), 2)
        pygame.draw.line(surface, MINT, position - Vector2(0, 8), position + Vector2(0, 8), 2)
        if echo.damage_active:
            pygame.draw.circle(surface, MINT, position, echo.attack.reach, 1)
            pygame.draw.line(surface, MINT, position, position + echo.facing * echo.attack.reach, 2)
        if echo.parry_active:
            pygame.draw.circle(surface, GOLD, position, S.PARRY_REACH, 1)
        lines.append(f"ECHO  {echo.state.name}  /  {echo.timer:.2f}s")
        lines.append(f"AT  {echo.position.x:.0f}, {echo.position.y:.0f}  /  HITBOX {'active' if echo.damage_active else 'off'}")
    else:
        lines.append("ECHO  none")
    surface.set_clip(None)
    panel = pygame.Surface((440, 17 + len(lines) * 23), pygame.SRCALPHA)
    panel.fill((12, 23, 26, 235))
    surface.blit(panel, (64, 152))
    for i, line in enumerate(lines):
        surface.blit(font.render(line, True, (220, 235, 223)), (77, 162 + i * 23))
