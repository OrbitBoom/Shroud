"""Input, the arena simulation, and the main loop."""
from dataclasses import dataclass, asdict
import random
import sqlite3
import sys
import pygame
from pygame import Vector2
from shroud import settings as S
from shroud.player import Player, PlayerState, Command, InputFrame, ShadowEcho, EchoState
from shroud.enemy import Enemy, EnemyState
from shroud.combat import Projectile, deal_damage, in_arc, segment_circle, resolve_melee, resolve_projectiles
from shroud.drawing import Renderer
from shroud.rewards import RunRewards, Choice, load_caches, nearby_cache, trail_cache
from shroud.history import RunHistory
from shroud.interface import Menu, DIFFICULTIES
from shroud.desktop import Desktop
from shroud.level import Camera, Room
from shroud.campaign import CHAPTERS, PACES, guided_pace, LEVEL_IDS, BIOME_IDS, SELECTOR_ROWS, load_level, Run
from shroud.journey import CLOSE_DISTANCE, JOURNEY_RULES, Journey, RoomReading, TRIAL_HINTS, TRIAL_REASONS
from shroud.save_slots import SaveConflict
from shroud.playtest import Delivery, room_event, service_config
from shroud import guardians, mastery as stage_goals
from shroud import checkpoint, access, relic_menu, relics, journal
from shroud.tutorial import Tutorial
from shroud.touch import TouchControls

class EventBus:
    """Synchronous callbacks; RunHistory optionally retains detached event snapshots."""
    def __init__(self):
        self.listeners = {}

    def subscribe(self, name, handler):
        self.listeners.setdefault(name, []).append(handler)

    def emit(self, name, **payload):
        for handler in tuple(self.listeners.get(name, [])):
            handler(payload)


class InputHandler:
    def __init__(self) -> None:
        self.keys = {action: tuple(pygame.key.key_code(key) for key in names)
                     for action, names in S.BINDINGS.items()}
        self.combat_keys = frozenset(code for action in ("up","down","left","right","slash","throw","dash","burst","interact")
                                     for code in self.keys[action])
        self.cursor = None
        self.mouse_buttons = set()
        self.space_pressed_at = None

    def cancel_space(self) -> None:
        """Require a fresh press after focus loss, overlays, or reset."""
        self.space_pressed_at = None

    def read(self, events: list[pygame.event.Event], player_position: Vector2) -> InputFrame:
        result = InputFrame()
        now = pygame.time.get_ticks()
        for event in events:
            if event.type == pygame.KEYDOWN and not getattr(event, "repeat", False):
                for action, codes in self.keys.items():
                    if event.key in codes:
                        if action == "dash":
                            if self.space_pressed_at is None:
                                self.space_pressed_at = now
                        else:
                            result.commands.append(Command(action))
                            if action in ("pause", "reset", "map", "select_level", "confirm", "quit"):
                                self.cancel_space()
            elif event.type == pygame.KEYUP and event.key in self.keys["dash"]:
                if (self.space_pressed_at is not None
                        and now - self.space_pressed_at < S.SPRINT_HOLD_TIME * 1000):
                    result.commands.append(Command("dash"))
                self.cancel_space()
            elif event.type == pygame.MOUSEMOTION:
                if pygame.FRect(S.WORLD_VIEW).collidepoint(event.pos):
                    self.cursor = Vector2(event.pos)
            elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP) and event.button in S.MOUSE_BINDINGS:
                inside = pygame.FRect(S.WORLD_VIEW).collidepoint(event.pos)
                if event.type == pygame.MOUSEBUTTONDOWN:
                    if not inside:
                        continue
                    self.mouse_buttons.add(event.button)
                else:
                    self.mouse_buttons.discard(event.button)
                if inside:
                    self.cursor = Vector2(event.pos)
                prefix = "hold_" if event.type == pygame.MOUSEBUTTONDOWN else "release_"
                result.commands.append(Command(prefix + S.MOUSE_BINDINGS[event.button]))
            elif event.type == pygame.WINDOWFOCUSLOST:
                self.cursor = None
                self.mouse_buttons.clear()
                self.cancel_space()
        result.aim_target = self.cursor.copy() if self.cursor is not None else None
        keys = pygame.key.get_pressed()
        def held(action):
            return any(keys[key] for key in self.keys[action])
        result.sprint = (self.space_pressed_at is not None
                         and now - self.space_pressed_at >= S.SPRINT_HOLD_TIME * 1000)
        result.movement = Vector2(held("right") - held("left"), held("down") - held("up"))
        if result.movement.length_squared() > 1:
            result.movement.normalize_ip()
        return result


@dataclass
class Impact:
    position: Vector2
    kind: str
    remaining: float = 0.32


class Sandbox:
    def __init__(self, events: EventBus | None = None, room=None, rewards=None, history=None, progress=(1, 1), difficulty="balanced", practice=False, reading=None, developer_view=False, mastery=0) -> None:
        self.events = events if events is not None else EventBus()
        self.room = room if room is not None else Room()
        self.time = 0.0
        self.rewards = rewards if rewards is not None else RunRewards()
        self.entry_ranks = self.rewards.ranks.copy()
        self.history = history if history is not None else RunHistory()
        self.run_position, self.run_length = progress
        self.practice = practice
        self.developer_view = developer_view
        self.reading = reading or RoomReading(self.room.data["id"] if self.room.data else "arena",
                                               planned_rooms=self.run_length)
        self.reading.mastery_at_entry = mastery
        self.difficulty = difficulty
        self.reading.pace = difficulty
        if not self.reading.entry_pace:
            self.reading.entry_pace = difficulty
        self.mastery = mastery
        self.outfit = "Ink"
        self.study_id = None
        self.events.subscribe("reward_confirmed", self.score_power_choice)
        self.history.attach(self)
        self.reset(clear_rewards=False)

    def reset(self, clear_rewards=True, reason="restart") -> None:
        if clear_rewards:
            self.rewards.reset()
            if self.reading.rules >= 11:
                self.rewards.ranks.update(self.entry_ranks)
            self.sample_area(force=True)
            self.history.clear(reason)
            self.reading.reset_attempt()
        self.caches = load_caches(self.room.data)
        if self.room.data and self.room.data["id"] == "training_01":
            if self.difficulty == "gentle":
                self.caches = [c for c in self.caches if c.key == "first-technique"]
                for cache in self.caches:
                    cache.pool = ("reach", "sharpening")
            elif self.difficulty == "balanced":
                self.caches = [c for c in self.caches if c.key in ("first-technique", "lesson-burst")]
                for cache in self.caches:
                    if cache.key == "first-technique" and {"sharpening", "rapid_throw"} <= set(self.rewards.eligible("technique")):
                        cache.pool = ("sharpening", "rapid_throw")
                    if cache.category == "burst":
                        cache.pool = ("haste", "smoke_veil")
        if self.practice:
            self.caches = []
        elif self.room.data and not self.caches and self.reading.rules >= 11:
            self.caches = [trail_cache(self.room, self.run_position, self.mastery, self.difficulty)]
        if self.reading.rules >= 14:
            for cache in self.caches:
                cache.contrast_risk = True
                if cache.category == "burst" and cache.pool and "frenzy" not in cache.pool:
                    cache.pool += ("frenzy",)
        self.checkpoint = None
        self.refuge_defeats = None
        for screen in self.room.bamboo:
            screen.broken = False
            screen.shots_taken = 0
        self.player = Player(self.room.spawn.copy(), self.room.rules, self.rewards)
        self.player.chain_inputs = self.reading.rules >= 18
        self.player.max_health = self.player.health = S.PACE_HEALTH[self.difficulty]
        self.biome_elapsed = 0.0
        self.echo = None
        self.enemies = []
        if self.room.data:
            for i, (group, sprite, x, y, shoots) in enumerate(self.room.data["enemies"]):
                self.enemies.append(Enemy(
                    i + 1, Vector2(x, y) * S.TILE_SIZE, 1.2 + (i % 3) * .4,
                    shooting=shoots and not self.practice, respawn=False, group=group, sprite=sprite,
                    activation_range=S.ENEMY_ACTIVATION_RANGE,
                ))
        else:
            self.enemies = [Enemy(i + 1, position.copy(), 1.2 + i * .9)
                            for i, position in enumerate(self.room.enemy_spawns)]
        required = {name for name, _ in self.room.gates}
        ward = self.reading.trial if self.reading.trial in ("close", "throw") else ""
        formations = {
            "legacy": ("ninja", "tank", "skirmisher"),
            "mixed": ("ninja", "tank", "skirmisher", "deflector"),
            "close": ("deflector", "tank", "ninja", "deflector"),
            "throw": ("skirmisher", "ninja", "skirmisher", "tank"),
            "regroup": ("ninja", "skirmisher", "ninja", "tank"),
        }
        formation = formations[self.reading.roster]
        varied = (self.reading.rules >= 17 and self.reading.chapter > 1
                  and not self.practice and self.difficulty != "gentle")
        if varied and self.reading.roster == "mixed":
            # Chapter signatures apply only to neutral patrols. Honour the director's counter trial.
            formation = {
                2: ("skirmisher", "ninja", "deflector", "ninja"),
                3: ("ninja", "deflector", "tank", "ninja"),
                4: ("tank", "ninja", "skirmisher", "tank", "deflector"),
                5: ("deflector", "skirmisher", "ninja", "tank"),
                6: ("ninja", "tank", "deflector", "skirmisher", "ninja"),
            }[self.reading.chapter]
        relentless = (self.reading.rules >= 18 and not self.practice and self.difficulty == "demanding")
        for enemy in self.enemies:
            enemy.adaptive_move = varied or relentless
            if enemy.sprite == "enemy_ranged_idle":
                enemy.configure(formation[(enemy.entity_id - 1) % len(formation)])
            enemy.difficulty = DIFFICULTIES[self.difficulty][2:]
            if relentless:
                # Stagger first locks on approach. Preserve the full warning even on re-entry.
                enemy.alert_delay = .24 + .08 * (enemy.entity_id % 4)
                enemy.timer = min(enemy.timer, enemy.alert_delay)
            elif self.difficulty == "demanding":
                enemy.difficulty = (.8, .85, 1.15)  # Legacy saves and practice.
            enemy.fan = (enemy.role == "ninja" and enemy.shooting and (self.run_position > 1 or relentless) and self.difficulty != "gentle"
                         and self.reading.trial != "regroup"
                         and (self.difficulty == "demanding" or enemy.entity_id % 2 == 1))
            if ward and enemy.shooting:
                if self.room.route_quotas:
                    enemy.ward = ward
                elif enemy.group in required:
                    enemy.ward = ward
                    ward = ""
        self.warden = None
        chapter_boss = self.reading.rules>=16 and self.reading.chapter>0
        if (self.reading.rules >= 11 and not self.practice and self.run_position == self.run_length >= 3
                and self.room.data and (chapter_boss or self.room.data["id"].startswith("final_"))):
            self.warden = Enemy(len(self.enemies) + 1, Vector2(self.room.exit_rect.center), 1.2,
                                respawn=False, group="shrine", sprite="enemy_bell_idle",
                                activation_range=S.ENEMY_ACTIVATION_RANGE)
            self.warden.configure("warden")
            if self.reading.rules>=16:
                from shroud.ink import REGIONS
                self.warden.boss = REGIONS[self.reading.chapter-1]["boss"] if self.reading.chapter else "warden"
                if self.warden.boss=="guardian":
                    self.warden.health = self.warden.max_health = 135
            if self.reading.rules >= 17:
                self.warden.timer = .45
                # A fully upgraded ranged hit should always be within encounter range.
                self.warden.activation_range = max(S.ENEMY_ACTIVATION_RANGE, S.SHURIKEN_RANGE*1.50+96)
                if self.difficulty == "demanding":
                    self.warden.health = self.warden.max_health = 225
            self.warden.difficulty = DIFFICULTIES[self.difficulty][2:]
            if self.difficulty == "demanding":
                self.warden.difficulty = (.8, .68 if relentless else .85, 1.15)
            if self.difficulty == "gentle":
                self.warden.health = self.warden.max_health = 120
            self.enemies.append(self.warden)
        self.room.open_gates.clear()
        self.room.refresh_gates(self.enemies)
        self.tutorial = Tutorial(self) if self.practice else None
        self.counter_attempts = {}
        self.counter_hint = ""
        self.counter_hint_until = 0.0
        self.elapsed = 0.0
        self.complete = False
        self.stats = {"targets": 0, "damage": 0, "deflections": 0, "echo_hits": 0}
        self.projectiles: list[Projectile] = []
        self.impacts: list[Impact] = []
        self.shake = 0.0
        self.sample_time = self.history.elapsed
        self.sample_area_name = self.room.area_at(self.player.position)[0]
        self.route_state = "unseen"
        self.wind_phase = None
        self.events.emit("room_entered", timestamp=self.time, room=self.room.data["id"] if self.room.data else "arena", position=tuple(self.player.position))

    @property
    def assessed(self):
        return not self.practice and not self.history.developer

    @property
    def exit_open(self):
        return self.room.gates_cleared and not (self.warden and self.warden.alive)

    def observe(self, name, **details):
        if self.history.recording or name in ("route_offered", "route_taken", "level_completed"):
            self.events.emit(name, **details)

    def sample_area(self, force=False):
        if not self.history.recording or self.history.status != "playing":
            return
        area = self.room.area_at(self.player.position)[0]
        interval = self.history.elapsed - self.sample_time
        if interval > 0 and (force or interval >= 2 or area != self.sample_area_name):
            self.observe("area_sample", area=self.sample_area_name, seconds=interval,
                         position=tuple(self.player.position))
            self.sample_time = self.history.elapsed
        self.sample_area_name = area

    def observe_environment(self):
        self.sample_area()
        if self.room.rules.wind_acceleration:
            phase, _ = self.room.rules.wind_phase(self.biome_elapsed)
            if phase != self.wind_phase:
                self.observe("wind_changed", phase=phase, position=tuple(self.player.position))
                self.wind_phase = phase
        if self.room.data and self.room.data["id"] == "temple_01" and self.route_state != "taken":
            fork = self.room.data["choices"][0]
            if self.route_state == "unseen" and self.room.area_at(self.player.position)[0] == "Pilgrim entry":
                board = fork.get("signpost")
                anchor = Vector2(fork["start"]) * S.TILE_SIZE
                offset = anchor - self.player.position
                # Only arm the signed fork near the board, before entering either branch.
                nearby = abs(offset.x) <= 3.5 * S.TILE_SIZE and abs(offset.y) <= 1.5 * S.TILE_SIZE
                if not board or (nearby and self.room.rules.visible_enemy(self.player.position, anchor)):
                    self.observe("route_offered", fork=fork["name"], alternatives=["sheltered", "exposed"],
                                 navigation_version=2 if board else 1, signpost=board,
                                 position=tuple(self.player.position))
                    self.route_state = "offered"
            if self.route_state == "offered":
                tile = self.player.position / S.TILE_SIZE
                for branch, rect in zip(("sheltered", "exposed"), fork["branches"]):
                    if pygame.FRect(rect).collidepoint(tile):
                        guard_count = sum(enemy.alive and enemy.group == "shortcut" for enemy in self.enemies)
                        self.observe("route_taken", fork=fork["name"], branch=branch,
                                     causeway_guards=guard_count, position=tuple(self.player.position))
                        if self.assessed and self.reading.rules < 14 and guard_count == 2 and not self.reading.fork_scored:
                            self.reading.fork_scored = True
                            self.reading.vote("risk_taking", 1 if branch == "exposed" else -1,
                                              f"Chose the {branch} route with both archers on watch.")
                        self.route_state = "taken"
                        break

    def retry_checkpoint(self):
        """Rebuild combat, then restore only the authored cleared stage and refuge spawn."""
        checkpoint = self.checkpoint
        refuge_defeats = self.refuge_defeats
        failed = self.history.status == "death"
        if failed and self.reading.guided and self.difficulty != "gentle":
            self.difficulty = PACES[PACES.index(self.difficulty) - 1]
            self.reading.pace = self.difficulty
            self.reading.pace_drops += 1
        setback_area = self.room.area_at(self.player.position)[0] if failed else None
        self.reset(reason="retry" if failed else "restart")
        if checkpoint is not None:
            self.checkpoint = checkpoint
            self.refuge_defeats = refuge_defeats
            self.player.position = Vector2(checkpoint["spawn"]) * S.TILE_SIZE
            for enemy in self.enemies:
                cleared = (enemy.entity_id in refuge_defeats if refuge_defeats is not None
                           else enemy.group in checkpoint["requires"])
                if cleared:
                    enemy.health = 0
                    enemy.state = EnemyState.DEAD
            if self.room.route_quotas and any(not guard.alive for guard in self.enemies):
                for guard in self.enemies:
                    guard.ward = ""
            self.room.refresh_gates(self.enemies)

        self.sample_area_name = self.room.area_at(self.player.position)[0]
        if failed:
            self.observe("retry_started", checkpoint=checkpoint, setback_area=setback_area, position=tuple(self.player.position))

    def update_checkpoint(self):
        if not self.room.data or not self.player.alive:
            return
        checkpoints = self.room.data.get("checkpoints", [])
        current = checkpoints.index(self.checkpoint) if self.checkpoint in checkpoints else -1
        for index, checkpoint in enumerate(checkpoints):
            if (index > current and set(checkpoint["requires"]) <= self.room.open_gates
                    and self.player.position.distance_to(Vector2(checkpoint["spawn"]) * S.TILE_SIZE) < 65):
                self.checkpoint = checkpoint
                if self.room.route_quotas:
                    self.refuge_defeats = [enemy.entity_id for enemy in self.enemies if not enemy.alive]
                self.player.health = self.player.max_health
                self.reading.feats["refuge"] = 1
                self.events.emit("shrine_lit")
                self.observe("checkpoint_reached", checkpoint=checkpoint)

    def impact(self, position: Vector2, kind: str) -> None:
        self.impacts.append(Impact(position.copy(), kind))
        strength = {"hit": 2, "hurt": 4, "parry": 6, "defeat": 5}.get(kind, 0)
        self.shake = max(self.shake, strength)

    def score_power_choice(self, event):
        if self.assessed:
            self.reading.feats["scroll"] = 1
            self.reading.power_choice(event)

    def observe_branch(self):
        forks = self.room.data.get("choices", []) if self.room.data else []
        if self.reading.branch is None and forks:
            tile = self.player.position / S.TILE_SIZE
            for index, rect in enumerate(forks[0]["branches"]):
                if pygame.FRect(rect).collidepoint(tile):
                    self.reading.branch = index
                    if self.reading.rules >= 14 and "exposed_branch" in forks[0] and any(e.alive and e.shooting for e in self.enemies):
                        self.reading.fork_scored = True
                        exposed = index == forks[0]["exposed_branch"]
                        self.reading.vote("risk_taking", 1 if exposed else -1,
                                          "Took the alert patrol route." if exposed else "Took the quiet approach.")
                    break

    def hint_after_repeat(self, enemy, kind, message):
        key = (enemy.entity_id, kind)
        count = self.counter_attempts.get(key, 0) + 1
        self.counter_attempts[key] = count
        if count >= 2:
            self.counter_hint = message
            self.counter_hint_until = self.time + 5
            if kind == "ward" and self.reading.rules >= 9 and self.reading.ward_hint_serial is None:
                # Ignore shots that were already in flight when help appeared.
                self.reading.ward_hint_serial = self.history.action_serial

    def observe_attack(self, action, captured):
        player = self.player
        reach = (captured.max_range + 24 if action == "throw" else
                 S.DASH_SPEED * S.DASH_DURATION if action == "dash" else captured.reach)
        candidates = []
        for enemy in self.enemies:
            # Boss-specific mastery prompts would bias the ordinary patrol observations.
            if enemy.boss and self.reading.rules >= 17:
                continue
            offset = enemy.position - player.position
            distance = offset.length()
            in_reach = distance <= reach + enemy.radius
            chasing = enemy.role == "skirmisher" and action != "throw" and distance < 235
            if (not enemy.alive or not enemy.shooting or (enemy is self.warden and not self.room.gates_cleared) or not (in_reach or chasing)
                    or player.facing.dot(offset) < distance * .65
                    or not self.room.rules.visible_enemy(player.position, enemy.position)):
                continue
            if self.reading.rules >= 9:
                blocked = self.room.projectile_contact(player.position, enemy.position, 0) is not None
            else:
                blocked = self.room.projectile_blocked(player.position, enemy.position, 0)
            if not blocked:
                candidates.append((not in_reach, distance, enemy.entity_id, enemy))
        if candidates:
            outside_reach, distance, _, enemy = min(candidates)
            if (self.reading.rules >= 15 and action == "throw" and enemy.role == "deflector" and not enemy.ward
                    and self.reading.enemy_responses.get(str(enemy.entity_id)) == "tried"):
                captured.deflector_at_launch = (enemy.entity_id, enemy.state.name)
            if (self.reading.rules >= 14 and not outside_reach and not enemy.ward
                    and enemy.state == EnemyState.ATTACK):
                self.reading.risk_response(enemy.entity_id, 1, "Engaged a guard during its live attack warning.")
            if (self.reading.rules >= 14 and not outside_reach and not enemy.ward and enemy.role == "ninja"
                    and enemy.state == EnemyState.IDLE and distance < CLOSE_DISTANCE and self.room.biome != "wind"):
                self.reading.risk_response(enemy.entity_id, 1, "Chose close range against a ready, unwarded archer.")
            if (self.reading.rules >= 11 and not outside_reach and not enemy.ward
                    and enemy.entity_id == self.reading.pressure_guard and self.time <= self.reading.pressure_until):
                if enemy.state == EnemyState.ATTACK:
                    if self.reading.rules >= 18:
                        self.reading.warned_attack = True
                    self.reading.risk_response(enemy.entity_id, 1, "Attacked in the open while this guard had aim locked.")
                elif enemy.state == EnemyState.COOLDOWN and self.reading.dodged_guard and self.clear_to_counter():
                    self.reading.risk_response(enemy.entity_id, -1, "Waited for the aimed shot to pass before countering.")
            if self.reading.rules >= 9 and not enemy.ward:
                if enemy.role == "skirmisher" and self.difficulty != "gentle":
                    if action != "throw" and distance < 235 and enemy.retreating:
                        self.reading.enemy_response(enemy.entity_id, False, "retreating guard")
                    elif action == "throw" and distance >= CLOSE_DISTANCE and not outside_reach:
                        self.reading.enemy_response(enemy.entity_id, True, "retreating guard")
                elif enemy.role in ("deflector", "tank") and action != "throw" and not outside_reach:
                    self.reading.enemy_response(enemy.entity_id, True, enemy.role)
            if enemy.role == "skirmisher" and not enemy.ward and action != "throw" and self.difficulty != "gentle":
                if self.reading.rules == 8:
                    self.reading.pursue_runner(enemy.entity_id)
                if self.reading.rules < 9 or enemy.retreating:
                    self.hint_after_repeat(enemy, "pursuit", "This guard retreats. Aim ahead and throw a shuriken.")
            if not enemy.ward and not outside_reach:
                if (self.reading.rules >= 10 and enemy.role == "ninja" and self.room.biome == "wind"
                        and self.room.rules.wind_force(self.biome_elapsed).length_squared()):
                    self.reading.gust_attacks += 1
                    self.reading.gust_throws += int(action == "throw")
                self.reading.approach("shuriken" if action == "throw" else action, distance, self.time, enemy.entity_id)
            elif enemy.ward and not outside_reach and self.reading.rules >= 9:
                self.reading.pressure_attack(self.time, enemy.entity_id)

    def tap_aim(self, weapon):
        reach = self.rewards.effective()
        limit = reach.shuriken_range if weapon == "throw" else reach.slash_reach
        best = None
        for enemy in self.enemies:
            if not enemy.alive or enemy is self.warden and not self.room.gates_cleared:
                continue
            delta = enemy.position - self.player.position
            distance = delta.length()
            if (0 < distance <= limit + enemy.radius and self.player.facing.dot(delta) >= .3 * distance
                    and self.room.rules.visible_enemy(self.player.position, enemy.position)
                    and self.room.projectile_contact(self.player.position, enemy.position, 0) is None
                    and (best is None or distance < best[0])):
                best = distance, delta
        if best:
            self.reading.assisted_taps += 1
            return best[1].normalize()
        return None

    def clear_to_counter(self):
        position = self.player.position
        for guard in self.enemies:
            if (guard.alive and guard.state == EnemyState.ATTACK and self.room.rules.visible_enemy(position, guard.position)
                    and self.room.projectile_contact(guard.position, position, 6) is None):
                return False
        return not any(bolt.team == "enemy" and segment_circle(bolt.position, bolt.position + bolt.velocity * .35,
                       position, self.player.radius + bolt.radius) is not None for bolt in self.projectiles)

    def track_pressure(self, before, movement, dt):
        reading = self.reading
        if reading.rules == 8 and movement.length_squared():
            threats = (e for e in self.enemies if e.alive and e.shooting
                       and self.room.rules.visible_enemy(before, e.position)
                       and before.distance_to(e.position) <= S.ENEMY_ACTIVATION_RANGE
                       and not self.room.projectile_blocked(before, e.position, 0))
            nearest = min(threats, key=lambda e: before.distance_squared_to(e.position), default=None)
            if nearest and (before - nearest.position).dot(self.player.position - before) > 0:
                self.reading.withdrawing += dt
        if reading.rules < 9:
            return
        guard = next((e for e in self.enemies if e.entity_id == reading.pressure_guard), None)
        if not guard or not guard.alive or not self.player.alive or self.rewards.active == "smoke_veil":
            reading.pressure_until = -1
            return
        origin = Vector2(reading.pressure_origin)
        position = self.player.position
        away = position - origin
        if self.room.projectile_contact(origin, position, 6) is not None:
            reading.advancing = 0
            if reading.rules >= 10:
                reading.withdrawing = 0
            reading.covered += dt
            if reading.covered >= .35:
                if reading.rules >= 10:
                    reading.risk_response(guard.entity_id, -1, "Took cover after this guard aimed.")
                reading.answer_pressure("cover")
            return
        reading.covered = 0
        if (reading.rules >= 15 and guard.role != "tank" and guard.state == EnemyState.ATTACK
                and away.dot(guard.aim) > 0):
            lane = away.cross(guard.aim)
            previous = (before - origin).cross(guard.aim)
            reading.aim_lane(abs(lane), abs(previous), self.player.radius + 6, dt,
                             movement.cross(guard.aim) * previous < 0, self.player.parry_active)
        if reading.rules >= 11 and guard.state != EnemyState.ATTACK:
            incoming = any(bolt.team == "enemy" and bolt.source_id == guard.entity_id
                           and bolt.velocity.dot(position - bolt.position) > 0 for bolt in self.projectiles)
            if not incoming:
                reading.withdrawing = reading.advancing = 0
                if not reading.dodged_guard and not reading.pressure_hurt:
                    reading.pressure_until = -1
                return
        if reading.rules >= 10:
            if (movement.dot(away) < -.6 * away.length() and (position - before).dot(away) < 0
                    and self.room.rules.visible_enemy(position, guard.position)):
                reading.advancing += dt
                if reading.advancing >= .35:
                    reading.risk_response(guard.entity_id, 1, "Advanced in the open after this guard aimed.")
            else:
                reading.advancing = 0
        if (self.room.rules.visible_enemy(position, guard.position)
                and (reading.rules >= 11 or away.length_squared() <= S.SHURIKEN_RANGE ** 2)
                and movement.dot(away) > .6 * away.length()
                and (position - before).dot(away) > 0):
            reading.withdrawing += dt
            if (reading.rules >= 11 and reading.withdrawing >= .6
                    and (reading.engaged_at < 0 or self.time - reading.engaged_at >= .9)):
                reading.risk_response(guard.entity_id, -1, "Opened distance while a guard threatened the open lane.")
                if reading.rules < 15:
                    reading.answer_pressure("withdrawal")
            elif (reading.rules == 10 and reading.withdrawing >= 1
                    and reading.first_response < 0 and not reading.pressure_attempted):
                reading.answer_pressure("withdrawal")
        elif reading.rules >= 10:
            reading.withdrawing = 0

    def observe_guard_attempt(self):
        player = self.player
        for bolt in self.projectiles:
            if bolt.team != "enemy" or bolt.source_id is None:
                continue
            if player.facing.dot(bolt.position - player.position) <= 0:
                continue
            end = bolt.position + bolt.velocity * .24
            arrives = segment_circle(bolt.position, end, player.position, player.radius + bolt.radius)
            if arrives is not None and not self.room.projectile_contact(bolt.position, bolt.position.lerp(end, arrives), bolt.radius):
                self.reading.answer_pressure("guard")
                break

    def step(self, dt: float, inputs: InputFrame) -> None:
        if dt <= 0 or self.complete:
            return
        self.time += dt
        self.reading.finish_pressure(self.time)
        if self.history.status == "playing":
            self.history.elapsed += dt
        self.biome_elapsed += dt
        if self.player.alive:
            self.elapsed += dt
            if self.assessed:
                self.reading.seconds_played += dt
        for effect in self.impacts:
            effect.remaining -= dt
        self.impacts = [effect for effect in self.impacts if effect.remaining > 0]
        self.shake = max(0, self.shake - dt * 28)
        self.update_echo(dt)
        self.player.update_aim(dt, inputs.aim_target)
        self.player.set_sprint(inputs.sprint)
        player_shuriken = sum(
            p.kind == "shuriken" and p.owner == "player" for p in self.projectiles
        )
        if (self.difficulty == "gentle" and self.player.alive and self.rewards.stored and not self.rewards.active
                and any(enemy.state == EnemyState.ATTACK for enemy in self.enemies)):
            self.rewards.activate(self.events, trigger="automatic")
        for command in inputs.commands:
            if command.action == "burst" and self.player.alive:
                self.rewards.activate(self.events)
                continue
            if command.action == "throw" and player_shuriken >= S.MAX_SHURIKEN:
                continue
            self.player.queue(command)
        if (player_shuriken >= S.MAX_SHURIKEN and self.player.buffered is not None
                and self.player.buffered.action == "throw"):
            self.player.buffered = None
        # Ease into a faster walk between encounters without changing attack,
        # sprint, ice or dodge timing. Cancel before the first combat frame.
        if self.reading.rules >= 18 and self.room.data and not self.practice:
            p = self.player
            travelling = (not self.projectiles and not p.sprinting and not p.held_action and not p.buffered
                          and p.state in (PlayerState.IDLE, PlayerState.MOVING)
                          and not p.motion.acceleration and inputs.movement.length_squared() > .25
                          and not any(e.alive and e.shooting and
                                      e.position.distance_squared_to(p.position) <= (e.activation_range or 620)**2
                                      for e in self.enemies))
            p.travel_scale = min(1.25, p.travel_scale + dt) if travelling else 1.
        action = self.player.tick(dt, inputs.movement)
        if action:
            captured = self.player.projectile if action == "throw" else self.player.attack
            if self.assessed:
                self.reading.actions_used[action] = self.reading.actions_used.get(action, 0) + 1
                if self.reading.rules >= 9 and self.reading.pressure_until >= self.time:
                    if action in ("slash", "throw"):
                        self.reading.pressure_attempted = True
                    if action == "slash" and self.reading.rules < 11:
                        self.observe_guard_attempt()
                self.observe_attack(action, captured)
            volley = self.reading.weapon_volley(action, self.time)
            if action == "throw":
                captured.volley = volley
            captured.action_id = self.history.next_action()
            name = {"slash": "player_slash", "dash": "player_dash", "throw": "player_throw_shuriken"}[action]
            self.events.emit(name, timestamp=self.time, position=tuple(self.player.position),
                             direction=tuple(self.player.facing), action_id=captured.action_id,
                             owner="player", damage=captured.damage, flow_bonus=captured.flow_bonus,
                             reach=captured.max_range if action == "throw" else captured.reach,
                             timing=asdict(self.player.timing) if action != "dash" else dict(duration=S.DASH_DURATION),
                             modifiers=self.player.action_modifiers)
            if self.player.flow_transition:
                self.events.emit("flow_transition", action_id=captured.action_id, **self.player.flow_transition)
        if action == "throw":
            self.projectiles.append(self.player.projectile)
        if action == "dash" and self.difficulty != "gentle":
            # Capture before movement, and replace even an already queued Echo.
            self.echo = ShadowEcho(self.player.position, self.player.facing, self.rewards.effective().echo_lifetime)
        elif action in ("slash", "throw") and self.echo is not None:
            self.echo.queue(action, self.player.facing, self.player.action_charge, self.player.attack,
                            self.player.projectile, self.player.timing)
        before = self.player.position.copy()
        displacement = self.player.velocity * dt
        self.player.position = self.room.move(before, displacement, self.player.radius)
        if self.assessed and self.reading.pressure_until >= self.time:
            self.track_pressure(before, inputs.movement, dt)
        for axis in (0, 1):
            if abs(self.player.position[axis] - before[axis] - displacement[axis]) > .001:
                self.player.velocity[axis] = 0  # No stored ice momentum pushing into a wall.
        if self.history.recording or (self.room.data and self.room.data.get("id") == "temple_01" and self.route_state != "taken"):
            self.observe_environment()
        if self.assessed:
            self.observe_branch()
            self.reading.expire_recovery(self.time)
        resolve_melee(self, self.player)
        if self.echo is not None:
            resolve_melee(self, self.echo)
        for enemy in self.enemies:
            if not enemy.alive and not enemy.respawn:
                continue
            if (enemy.activation_range and not enemy.boss and not enemy.respawn
                    and enemy.state == EnemyState.IDLE and enemy.flash <= 0
                    and enemy.position.distance_squared_to(self.player.position) > enemy.activation_range**2):
                enemy.timer = enemy.alert_delay
                enemy.retreating = False
                continue
            can_attack = self.player.alive and self.rewards.active != "smoke_veil" and self.room.rules.visible_enemy(self.player.position, enemy.position)
            if enemy.activation_range and enemy.position.distance_squared_to(self.player.position) > enemy.activation_range**2:
                # A committed area attack persists even if the player moves away.
                if not (enemy.boss and enemy.marks):
                    can_attack = False
            if self.room.data and can_attack:
                can_attack = not self.room.projectile_blocked(enemy.position, self.player.position, 0)
            if enemy.boss and self.reading.rules >= 17:
                guardians.tick(self, enemy, dt, can_attack)
                continue
            if enemy is self.warden and not self.room.gates_cleared:
                can_attack = False
            if self.room.data and self.room.data.get("enemies") and can_attack and self.difficulty != "gentle" and not self.practice:
                enemy.reposition(self.room, self.player.position, dt)
            else:
                enemy.retreating = False
            previous_state = enemy.state
            projectile = enemy.tick(dt, self.player.position, can_attack)
            if (previous_state == EnemyState.ATTACK and enemy.state == EnemyState.COOLDOWN
                    and self.reading.rules >= 14 and self.reading.fork_scored):
                exposed = self.room.data["choices"][0]["exposed_branch"]
                enemy.timer *= .8 if self.reading.branch == exposed else 1.2
            warning = enemy.state == EnemyState.ATTACK and previous_state != enemy.state
            if (warning and self.assessed and self.reading.rules >= 9
                    and self.room.projectile_contact(enemy.position, self.player.position, 6) is None):
                reading = self.reading
                if reading.rules >= 18 and reading.pressure_guard == enemy.entity_id:
                    reading.pressure_until = -1
                if reading.pressure_until < 0:
                    reading.open_pressure(self.time, enemy.entity_id, enemy.position)
                elif reading.rules >= 15 and enemy.entity_id != reading.pressure_guard and not reading.overlapping:
                    other = next((e for e in self.enemies if e.entity_id == reading.pressure_guard), None)
                    if other and other.alive and other.state == EnemyState.ATTACK and self.room.projectile_contact(other.position, self.player.position, 6) is None:
                        reading.overlapping = True
                        reading.pressure_counts["overlap"] = reading.pressure_counts.get("overlap", 0) + 1
            if self.history.recording and warning:
                reach = self.rewards.effective()
                distance = self.player.position.distance_to(enemy.position)
                slash_ready = self.player.cooldowns["slash"] == 0 and distance <= reach.slash_reach + enemy.radius
                stars = sum(p.kind == "shuriken" and p.owner == "player" for p in self.projectiles)
                throw_ready = (self.player.cooldowns["throw"] == 0 and stars < S.MAX_SHURIKEN
                               and distance <= reach.shuriken_range)
                ready = (self.player.state in (PlayerState.IDLE, PlayerState.MOVING)
                         and not self.player.sprinting and self.player.held_action is None
                         and self.player.buffered is None and (slash_ready or throw_ready))
                self.observe("enemy_warning", enemy=enemy.entity_id, group=enemy.group,
                             position=tuple(enemy.position), attack_available=ready)
            if (enemy.role == "tank" and previous_state == EnemyState.ATTACK and enemy.state == EnemyState.COOLDOWN
                    and in_arc(enemy.position, enemy.aim, self.player.position, self.player.radius, 105)):
                deal_damage(self, self.player, 2, "heavy_strike", "enemy", source_id=enemy.entity_id)
            if enemy.boss:
                from shroud.bosses import advance
                if warning:
                    self.events.emit("boss_warning", boss=enemy.boss, phase=enemy.phase)
                shots = advance(enemy, dt, can_attack)
                if shots:
                    shots[0].aimed_at = enemy.locked_target.copy()
                    if self.assessed:
                        self.reading.aimed_bolts += 1
                    self.projectiles.extend(shots)
            if projectile:
                projectile.source_id = enemy.entity_id
                if self.practice:
                    projectile.damage = 0
                if self.assessed:
                    projectile.aimed_at = enemy.locked_target.copy()
                    self.reading.aimed_bolts += 1
                self.observe("enemy_fired", enemy=enemy.entity_id, group=enemy.group)
                self.projectiles.append(projectile)
                for angle in enemy.shot_angles():
                    if angle:
                        direction = enemy.aim.rotate(angle)
                        self.projectiles.append(Projectile(enemy.position + direction * 30,
                            projectile.velocity.rotate(angle), projectile.damage, "enemy",
                            projectile.max_range, "bolt", projectile.radius, source_id=enemy.entity_id))
        if self.history.recording:
            self.before_move = before
        resolve_projectiles(self, dt)
        if self.tutorial:
            self.tutorial.update(self, action, dt)
        self.update_checkpoint()
        was_haste = self.rewards.active == "haste"
        self.rewards.tick(dt, self.events)
        if was_haste and self.rewards.active != "haste" and self.player.state != PlayerState.DASHING:
            limit = S.SPRINT_SPEED if self.player.sprinting else self.rewards.effective().move_speed
            self.player.velocity = self.player.velocity.clamp_magnitude(limit)
        if not self.player.alive:
            self.sample_area(force=True)
            self.history.finish(self, "death")
            self.echo = None
            self.rewards.reset()
        elif (not self.practice and self.room.data and self.room.exit_rect.collidepoint(self.player.position)
              and self.exit_open):
            self.sample_area(force=True)
            self.complete = True
            if self.reading.rules >= 9:
                self.reading.pressure_until = -1
            if self.assessed and self.reading.rules < 8 and not self.reading.cleared and self.reading.injuries == 0:
                self.reading.adjust("fortitude", 10, "Cleared the map without taking damage (+10).")
            self.reading.cleared = True
            journey = getattr(self, "journey", None)
            if self.assessed and journey and len(journey.rooms) >= 2:
                self.reading.assess_range_switch(journey.rooms[-2])
            self.observe("level_completed", journey_rules=self.reading.rules, reading=asdict(self.reading),
                         enemy_roles=[e.role for e in self.enemies if e.shooting])
            self.player.cancel_hold()
            self.player.buffered = None
            self.echo = None
            self.projectiles.clear()
            if getattr(self, "run_position", 1) == getattr(self, "run_length", 1):
                self.history.finish(self, "completed")
                self.rewards.reset()

    def update_echo(self, dt):
        if self.echo is None:
            return
        action = self.echo.tick(dt)
        if action:
            self.impact(self.echo.position, "echo")
            captured = self.echo.projectile if action == "throw" else self.echo.attack
            self.events.emit("echo_attack", action=action, action_id=captured.action_id,
                             owner="echo", damage=captured.damage, flow_bonus=captured.flow_bonus,
                             timing=asdict(self.echo.timing))
        if action == "throw":
            self.projectiles.append(self.echo.projectile)
        if self.echo.state == EchoState.EXPIRED:
            self.echo = None


class Game:
    def __init__(self, level_id=None, run_length=S.RUN_LENGTH, seed=None, biome=None, title=False, desktop=False, difficulty="balanced", profile_store=None, slots=None, developer=False) -> None:
        pygame.display.set_caption("Shroud")
        self.desktop = Desktop() if desktop else None
        self.touch = TouchControls() if desktop else None
        from shroud.audio import Audio
        self.practice = self.stage_visit = False
        self.menu = Menu()
        self.menu.developer = developer
        self.slots = slots
        config = service_config() if slots else None
        self.delivery = Delivery(config) if config else None
        if self.delivery:
            slots.bind_study(self.delivery.endpoint)
        self.menu.study_available = bool(config)
        self.player_id = None
        self.platform = "desktop"
        self.slot_active = False
        self.save_timer = 0.
        self.save_conflict = False
        self.saved = None
        if slots and title:
            self.open_profiles()
        if slots:
            for group in access.OPTIONS.values():
                for key,(_,values) in group.items():
                    value=slots.preference(0,key,values[0])
                    self.menu.prefs[key]=value if value in values else values[0]
            self.menu.prefs["haptics"]=slots.preference(0,"haptics",False)
            self.menu.music_volume = slots.preference(0, "music", 75)
            self.menu.effects_volume = slots.preference(0, "effects", 75)
            self.menu.reduced_motion = slots.preference(0, "motion", False)
        sound_requested = slots.preference(0, "sound", True) if slots else True
        volumes = self.menu.music_volume, self.menu.effects_volume
        self.audio = Audio(enabled=sound_requested, volume=volumes) if desktop else None
        self.menu.sound_enabled = bool(self.audio and self.audio.enabled)
        if self.touch:
            self.touch.configure(self.menu.prefs)
        self.last_fight = -10.
        if difficulty not in DIFFICULTIES: raise ValueError("Unknown difficulty")
        self.menu.difficulty = difficulty
        self.menu_open = title
        self.screen = self.desktop.canvas if self.desktop else pygame.display.set_mode((S.WIDTH, S.HEIGHT))
        self.clock = pygame.time.Clock()
        self.run_rng = random.Random(seed)
        self.rewards = RunRewards(random.Random(seed))
        self.profile_store = profile_store
        self.history = RunHistory()
        self.choice = None
        self.reward_notice = ""
        self.reward_notice_time = 0.0
        self.menu.run_length = self.run_length = run_length
        self.launch_biome = biome
        self.biome_override = biome
        self.run_state = Run(run_length, first=level_id, rng=self.run_rng, biome=biome)
        self.journey = Journey()
        self.journey.enter(self.run_state.current, planned_rooms=run_length)
        self.input = InputHandler()
        self.debug = False
        self._load_current()

        if not title:
            self.start_recording()

    def start_recording(self):
        if self.practice or self.stage_visit:
            return
        self.history.sink = getattr(self, "profile_store", None)
        if self.history.recording:
            self.history.forward("begin_run")
            for row in self.history.records:
                self.history.forward("record", row)

    def _load_current(self, biome=None, mastery=None):
        """Restore, pin, adapt or roll the biome before constructing the room."""
        if biome is None and not self.biome_override and self.run_state.index:
            biome = self.journey.next_biome(self.run_state.index - 1)
        if mastery is None:
            mastery = self.menu.completed_rooms if self.player_id is not None else self.run_state.index
        world = Sandbox(room=Room(self.run_state.load_current(biome)), rewards=self.rewards,
                        history=self.history, progress=((self.stage_visit[1],3) if self.stage_visit else (self.run_state.index+1,len(self.run_state.level_ids))),
                        difficulty=self.menu.difficulty, practice=self.practice, reading=self.journey.rooms[-1],
                        developer_view=self.menu.developer, mastery=mastery)
        world.mobile_layout=self.touch.mobile_layout if self.touch else None
        world.reading.platform = self.platform
        world.reading.boss_kind = world.warden.boss if world.warden and world.warden.boss else "none"
        world.reading.aim_mode = self.menu.prefs["aim"].lower()
        self.last_fight = -10.
        world.outfit = self.menu.outfit
        world.gear = dict(self.menu.gear)
        if (self.delivery and world.reading.rules == JOURNEY_RULES and self.player_id is not None
                and not self.practice and not self.stage_visit and not self.menu.developer):
            world.study_id = self.slots.participant(self.player_id)
        world.biome_pin = self.biome_override
        world.reading.biome = world.room.biome
        following = self.run_state.following
        world.next_layout = load_level(following)["name"] if following else None
        world.journey = self.journey
        camera = Camera(world.room.bounds, zoom=S.CAMERA_ZOOM)
        camera.follow(world.player.position, 0, snap=True)
        renderer = Renderer(world, camera, sprites=self.renderer.sprites if hasattr(self, "renderer") else None)
        self.world, self.camera, self.renderer = world, camera, renderer
        self.choice = None
        self.reward_notice = ""
        self.reward_notice_time = 0.0
        self.selection = LEVEL_IDS.index(self.run_state.current)
        if self.audio:
            self.audio.attach(world.events)
        for name in ("reward_confirmed", "burst_activated", "burst_expired"):
            world.events.subscribe(name, lambda payload, name=name: self.reward_notification(name, payload))
        world.events.subscribe("level_completed", self.level_cleared)
        for event,cue in (("player_hit","hit"),("player_parry","parry"),("boss_counter","parry"),("shrine_lit","relic")):
            world.events.subscribe(event,lambda data,c=cue:self.feedback(c))
        self.selector_biome = self.biome_override
        self.selecting = self.paused = self.map_open = False

    def load(self, level_id, *, biome_override=..., length=None, finale=False, chapter=0, guided=False, visit=False):
        """Start a run; omitted biome preserves choice, explicit None selects Random."""
        chosen = self.biome_override if biome_override is ... else biome_override
        new_run = Run(self.run_length if length is None else length, first=level_id, rng=self.run_rng, biome=chosen)
        if chapter:
            new_run.level_ids = CHAPTERS[chapter - 1][1]
        elif finale:
            new_run.reserve_finale()
        previous, previous_biome = self.run_state, self.biome_override
        previous_visit, self.stage_visit = self.stage_visit, visit
        previous_rewards = self.rewards
        previous_world = self.world
        previous_history = self.history
        previous_journey = self.journey
        self.journey = Journey()
        first = self.journey.enter(new_run.current, planned_rooms=len(new_run.level_ids))
        first.chapter, first.guided = visit[0] if visit else chapter, guided
        self.history = RunHistory()
        self.rewards = RunRewards(self.rewards.rng)
        self.run_state, self.biome_override = new_run, chosen
        try:
            first_biome = "grounds" if (chapter == 1 or finale and not self.menu.last_result) and not self.biome_override else None
            self._load_current(first_biome)
        except Exception:
            self.run_state, self.biome_override = previous, previous_biome
            self.rewards = previous_rewards
            self.history = previous_history
            self.stage_visit = previous_visit
            self.journey = previous_journey
            raise

        if previous_history.recording:
            previous_world.sample_area(force=True)
        self.start_recording()
        self.slot_active = self.player_id is not None and not self.practice and not self.stage_visit
        self.save_progress()

    def level_cleared(self, payload):
        if (self.stage_visit and not self.menu.developer and self.player_id is not None
                and stage_goals.achieved(self.world.reading)):
            try:
                self.slots.practice_mark(self.player_id, self.world.reading.layout)
                self.menu.marks = self.slots.marks(self.player_id)
            except sqlite3.Error:
                self.menu.message = "Could not save the practice mark. Your journey is unchanged."
        if self.world.assessed and self.run_state.following:
            # Plan from the room just cleared so the result screen can preview the next challenge.
            trial = self.world.reading.next_trial()
            if not self.world.reading.chapter:
                self.run_state.plan_next(trial)
            self.world.next_layout = load_level(self.run_state.following)["name"]
            self.world.events.emit("trial_offered", requested_biome=self.biome_override or self.journey.next_biome(self.run_state.index), trial=trial, layout=self.run_state.following,
                                   reason=TRIAL_REASONS[trial])
        self.save_progress()

    def advance(self):
        if not self.world.complete or self.run_state.following is None:
            return False
        self.run_state.index += 1
        previous = self.world.reading
        if previous.guided:
            self.menu.difficulty = guided_pace(self.journey.rooms)
        room = self.journey.enter(self.run_state.current, previous.next_trial() if self.world.assessed else "", len(self.run_state.level_ids))
        room.chapter, room.guided = previous.chapter, previous.guided
        try:
            self._load_current()
        except Exception:
            self.run_state.index -= 1
            self.journey.rooms.pop()
            self.menu.difficulty = previous.pace
            raise
        self.save_progress()
        return True

    def open_profiles(self):
        self.menu.has_profiles = bool(self.slots.names())
        self.menu.page = "profiles"
        self.menu.focus = 0
        self.menu.message = ""

    def select_profile(self, player_id):
        revision, saved, result = self.slots.read(player_id)
        self.practice = False
        self.biome_override = self.launch_biome
        self.player_id, self.revision, self.saved = player_id, revision, saved
        self.slot_active = self.save_conflict = self.menu.save_conflict = self.menu.save_failed = False
        self.menu.player_name = dict(self.slots.names())[player_id]
        self.menu.has_save = saved is not None
        self.menu.saved_chapter = (saved.get("rooms") or [{}])[0].get("chapter", 0) if saved else 0
        self.menu.saved_stage = saved.get("index",0) + 1 if saved else 1
        self.menu.save_location = "Saved journey"
        if saved and saved.get("version") == 1:
            index = saved["index"]
            name = load_level(saved["layouts"][index])["name"]
            self.menu.save_location = f"Map {index + 1}/{len(saved['layouts'])}  ·  {name}"
        self.menu.last_result = result
        self.refresh_wardrobe()
        self.menu.trail_pace = self.slots.preference(player_id, "trail_pace", "Guided")
        if self.menu.trail_pace not in ("Guided", "Gentle", "Balanced", "Demanding"):
            self.menu.trail_pace = "Guided"
        self.menu.insights = self.slots.preference(player_id,"insights",True)
        self.menu.sharing = bool(self.slots.participant(player_id))
        self.menu.message = self.slots.recovery_message
        self.menu.page, self.menu.focus = "title", 0

    def refresh_wardrobe(self):
        (self.menu.seals, self.menu.completed_rooms, self.menu.owned,
         self.menu.outfit) = self.slots.wardrobe(self.player_id)
        self.menu.medals = self.slots.medals(self.player_id)
        self.menu.stage_marks = self.slots.stage_medals(self.player_id)
        self.menu.marks = self.slots.marks(self.player_id)
        self.menu.grants = relics.shelf(self.slots.db,self.player_id)
        self.menu.collection,self.menu.gear = relics.equipment(self.slots,self.player_id)

    def save_progress(self):
        if not self.slot_active or self.practice or self.save_conflict:
            return not self.save_conflict
        finished = self.world.complete and self.run_state.following is None
        saved = None if finished else checkpoint.capture(self)
        result = self.journey.result() if finished else None
        try:
            report = None
            if finished:
                report = dict(run_id=self.journey.run_id, rules=self.world.reading.rules, difficulty=self.world.difficulty, developer=self.menu.developer,
                              result=result, rooms=self.journey.snapshot(), chapter=self.world.reading.chapter,
                              next_pace=guided_pace(self.journey.rooms) if self.world.reading.guided else self.world.difficulty)
            award = study = None
            if self.world.reading.rules >= 11:
                if self.world.complete and not self.menu.developer:
                    bonus = min(2, self.world.run_length - 1) if finished else 0
                    award = (self.journey.run_id, self.world.run_position, 1 + bonus)
                if self.world.study_id and not self.menu.developer and self.world.assessed:
                    stage = ("clear" if self.world.complete else "death" if not self.world.player.alive else
                             "enter" if self.world.reading.seconds_played == 0 else None)
                    if stage:
                        event=room_event(self.world,self.journey.run_id,stage)
                        if self.world.reading.rules>=16:
                            counts=self.slots.pilot_counts(self.player_id)
                            event["metrics"].update(zip(("cache_opens","seal_purchases","gear_changes"),counts))
                        study=self.world.study_id,event
            stage_clear = None
            r = self.world.reading
            if award and r.chapter and not self.menu.developer:
                stage_clear = (r.chapter,self.world.run_position,1 + int(r.deaths==0) + int(r.injuries==0))
            self.revision = self.slots.write(self.player_id, self.revision, saved, result, report=report,
                                             award=award, study=study, stage_clear=stage_clear,
                                             mark=r.layout if stage_clear and stage_goals.achieved(r) else None)
            if award:
                previous = self.menu.medals
                self.refresh_wardrobe()
                if self.menu.medals.keys() - previous.keys():
                    self.menu.atlas.glow = 1.
        except (sqlite3.Error, SaveConflict) as error:
            self.save_conflict = isinstance(error, SaveConflict)
            self.menu.save_conflict = self.save_conflict
            self.menu.save_failed = not self.save_conflict
            self.menu.message = f"Save failed. {error}"
            print(self.menu.message, file=sys.stderr)
            return False
        self.menu.save_failed = False
        self.saved = saved
        self.menu.saved_stage = saved.get("index",0)+1 if saved else 1
        self.menu.has_save = saved is not None
        self.menu.saved_chapter = (saved.get("rooms") or [{}])[0].get("chapter", 0) if saved else 0
        self.menu.save_location = f"Map {self.world.run_position}/{self.world.run_length}  ·  {self.world.room.data['name']}"
        self.menu.message = ""
        self.save_timer = 0.
        if finished:
            self.menu.last_result = result
            self.slot_active = False
        return True

    def resume_profile(self):
        self.stage_visit = False
        saved = self.saved
        if saved.get("version") != 1:
            self.menu.message = "This save requires another version of Shroud."
            return
        self.practice = False
        self.menu.difficulty = saved["difficulty"]
        self.biome_override = saved["biome_override"]
        route = saved["layouts"]
        self.menu.run_length = self.run_length = len(route)
        run = Run(len(route), first=route[0], rng=self.run_rng, biome=self.biome_override)
        run.level_ids, run.index = tuple(route), saved["index"]
        self.run_state = run
        self.history = RunHistory()
        self.journey = Journey.restore(saved["rooms"])
        if "run_id" in saved:
            self.journey.run_id = saved["run_id"]
        self.rewards = RunRewards(self.rewards.rng)
        self._load_current(saved["biome"], mastery=saved.get("mastery", 0))
        if self.world.study_id != saved.get("study_id"):
            self.world.study_id = None
        checkpoint.restore_scene(self, saved)
        self.menu_open = self.paused = False
        self.slot_active = True
        self.save_timer = 0.

    def feedback(self,cue):
        if self.menu.prefs["haptics"] and getattr(self,"haptic",None):
            self.haptic(cue)

    def aim_help(self):
        if self.world.reading.rules < 16:
            return self.world.reading.guided
        mode=self.menu.prefs["aim"]
        return mode=="Assisted" or mode=="Guided" and self.world.reading.guided

    def cancel_combat_input(self):
        if getattr(self, "touch", None):
            self.touch.reset()
        self.world.player.cancel_hold()
        self.world.player.buffered = None
        self.world.player.set_sprint(False)
        self.input.cancel_space()
        if hasattr(self.input, "mouse_buttons"):
            self.input.mouse_buttons.clear()

    def reward_notification(self, name, payload):
        from shroud.rewards import REWARDS, RANKS
        reward = REWARDS[payload["reward"]]
        if name == "reward_confirmed":
            suffix = f" {RANKS[payload['rank']]} acquired" if reward.category == "technique" else " stored"
        else:
            suffix = " activated / 10 seconds" if name == "burst_activated" else " expired"
        self.reward_notice = reward.name + suffix
        if reward.category == "technique":
            from shroud.rewards import TECHNIQUE_HELP
            self.reward_notice += "  ·  " + TECHNIQUE_HELP[payload["reward"]]
        self.reward_notice_time = 4.0

    def open_cache(self):
        self.reward_notice_time = 3.0
        cache = nearby_cache(self.world)
        if cache is None:
            self.reward_notice = "No available cache nearby."
            return
        if cache.offer(self.world.rewards, self.world.events) is None:
            self.reward_notice = "Not enough eligible techniques for two choices. Cache kept."
            return
        self.choice = Choice(cache)
        self.reward_notice = ""
        self.cancel_combat_input()

    def reward_input(self, events):
        """Consume a whole event batch at the modal boundary, before gameplay reads it."""
        if any(event.type == pygame.WINDOWFOCUSLOST for event in events):
            return False  # Main loop handles focus before any command is accepted.
        if getattr(self, "choice", None) is None:
            if (not self.paused and not self.selecting and not self.map_open
                    and self.world.player.alive and not self.world.complete
                    and any(event.type == pygame.KEYDOWN
                            and event.key in tuple(pygame.key.key_code(key) for key in S.BINDINGS["interact"])
                            and not getattr(event, "repeat", False) for event in events)):
                if self.world.difficulty == "balanced" and self.rewards.stored and nearby_cache(self.world) is None:
                    self.rewards.activate(self.world.events)
                else:
                    self.open_cache()
                self.cancel_combat_input()
                return True
            return False
        from shroud.reward_ui import card_rects, CONFIRM_RECT, CANCEL_RECT
        for event in events:
            if event.type == pygame.KEYDOWN and not getattr(event, "repeat", False):
                if event.key == pygame.K_ESCAPE:
                    if self.choice.cancel():
                        self.choice = None
                    break
                if event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_TAB):
                    self.choice.focused = 0 if self.choice.focused is None else 1-self.choice.focused
                if event.key in (pygame.K_1, pygame.K_2):
                    self.choice.select(event.key - pygame.K_1)
                elif event.key == pygame.K_RETURN:
                    if (not self.choice.replacing and self.choice.focused is not None
                            and self.choice.focused != self.choice.selected):
                        self.choice.select(self.choice.focused)
                        break
                    if self.choice.confirm(self.world.rewards, self.world.events):
                        self.choice = None
                    break
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if CANCEL_RECT.collidepoint(event.pos):
                    if self.choice.cancel():
                        self.choice = None
                    break
                if CONFIRM_RECT.collidepoint(event.pos):
                    if self.choice.confirm(self.world.rewards, self.world.events):
                        self.choice = None
                    break
                for index, rect in enumerate(card_rects()):
                    if rect.collidepoint(event.pos):
                        self.choice.select(index)
        self.cancel_combat_input()
        if self.choice is None and getattr(self, "slot_active", False):
            self.save_progress()
        return True

    def menu_input(self, events):
        if not hasattr(self, "menu"):
            return False
        if not self.menu_open:
            if (not self.choice and not self.selecting and not self.map_open
                    and any(e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE for e in events)):
                self.menu.page, self.menu.focus = ("title" if self.practice else "pause"), 0
                self.menu.visit_pause = bool(self.stage_visit)
                self.menu_open = self.paused = True
                self.cancel_combat_input()
                self.save_progress()
                return True
            return False
        self.paused = True
        result = self.menu.handle(events)
        page = self.menu.page
        if self.menu.save_failed and page in ("pause","finished","complete","retry"):
            if result == "Retry save":
                self.save_progress()
                self.menu.focus=0
                return True
            if result != "Discard changes and switch":
                return True
        if result and self.audio:
            self.audio.play("navigate")
        try:
            if relic_menu.transition(self,result):
                return True
        except (sqlite3.Error,ValueError) as error:
            self.menu.message=f"Could not update your collection. {error}"
            return True
        if page == "settings" and result in ("Touch controls","Accessibility"):
            self.menu.page = "controls_setup" if result=="Touch controls" else "accessibility"
        elif page in access.OPTIONS and result:
            if result in ("Back","back"):
                self.menu.page = "settings"
            else:
                key=access.cycle(page,result,self.menu.prefs)
                if key:
                    if self.slots:
                        self.slots.set_preference(0,key,self.menu.prefs[key])
                    if key=="aim" and self.world.reading.rules>=16:
                        self.world.reading.aim_mode=self.menu.prefs["aim"].lower()
                    if self.touch:
                        self.touch.configure(self.menu.prefs)
        elif page == "settings" and result and result.startswith("Haptics"):
            self.menu.prefs["haptics"]=not self.menu.prefs["haptics"]
            if self.slots:
                self.slots.set_preference(0,"haptics",self.menu.prefs["haptics"])
        elif page == "name" and result == "Continue":
            name = self.menu.name_input.strip().casefold()
            try:
                key = next((k for k, n in self.slots.names() if n.casefold() == name), None)
                if key is None:
                    raise ValueError("Check your local profile name.")
                self.select_profile(key)
                pygame.key.stop_text_input()
            except (ValueError, KeyError, IndexError, sqlite3.Error) as error:
                self.menu.message = str(error)
        elif result in ("Open profile", "New profile"):
            self.menu.opening_profile = result == "Open profile"
            self.menu.page, self.menu.name_input, self.menu.message = "name", "", ""
            pygame.key.start_text_input()
        elif result == "Create profile":
            try:
                key = self.slots.create(self.menu.name_input)
                self.select_profile(key)
                if self.menu.study_available and not self.menu.developer:
                    self.menu.page = "study_invite"
                else:
                    self.menu.page = "onboarding"
                pygame.key.stop_text_input()
            except (ValueError, sqlite3.Error) as error:
                self.menu.message = str(error)
        elif page == "name" and result in ("Back", "back"):
            pygame.key.stop_text_input()
            self.open_profiles()
        elif result in ("Switch profile", "Save and switch profile", "Discard changes and switch"):
            if result == "Discard changes and switch" or not self.slot_active or self.save_progress():
                self.player_id = None
                self.slot_active = False
                self.menu.player_name = ""
                self.open_profiles()
            elif self.save_conflict:
                self.menu.page = "pause"
        elif result in ("Continue journey", "Resume chapter"):
            try:
                self.resume_profile()
            except (ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError) as error:
                # The envelope can be readable while a restored enemy, RNG or cache is damaged.
                self.slot_active = False
                try:
                    backup = self.slots.previous_checkpoint(self.player_id,self.saved.get("run_id"))
                    if backup is not None and backup != self.saved:
                        self.saved = backup
                        self.resume_profile()
                        self.reward_notice = "Recovered the previous checkpoint."
                        self.reward_notice_time = 4.
                        return True
                except (ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError, RecursionError):
                    self.slot_active = False
                self.menu_open = True
                self.menu.message = f"Could not resume this save. {error}"
        elif result in ("Lantern trail","Return to atlas","Start journey"):
            self.stage_visit = False
            self.menu.trail_selection = self.menu.saved_chapter or min(len(self.menu.medals) + 1, len(CHAPTERS))
            self.menu.visit_pause = False
            self.menu.stage_selection = self.menu.saved_stage if self.menu.trail_selection == self.menu.saved_chapter else 1
            self.menu.atlas.locate(self.menu.trail_selection, True)
            self.menu.page, self.menu.message = "trail", ""
            if result == "Start journey":
                self.start_chapter()
        elif page == "trail" and result and result.startswith("Region "):
            self.menu.trail_selection = int(result[7:])
            self.menu.stage_selection = self.menu.saved_stage if self.menu.trail_selection==self.menu.saved_chapter else 1
            self.menu.atlas.locate(self.menu.trail_selection)
        elif page == "trail" and result and result.startswith("Stage "):
            self.menu.stage_selection = int(result[-1])
        elif page == "trail" and result == "Practice stage" and result in self.menu.options():
            self.menu.difficulty = "balanced" if self.menu.trail_pace=="Guided" else self.menu.trail_pace.lower()
            self.load(CHAPTERS[self.menu.trail_selection-1][1][self.menu.stage_selection-1], length=1, visit=(self.menu.trail_selection,self.menu.stage_selection))
            self.menu_open = self.paused = False
        elif page == "trail" and result in ("Previous", "Next"):
            step = 1 if result == "Next" else -1
            self.menu.trail_selection = max(1, min(len(CHAPTERS), self.menu.trail_selection + step))
            self.menu.stage_selection = self.menu.saved_stage if self.menu.trail_selection==self.menu.saved_chapter else 1
            self.menu.atlas.locate(self.menu.trail_selection)
            self.menu.message = ""
        elif page in ("trail", "title") and result and result.startswith("Pace"):
            paces = ("Guided", "Gentle", "Balanced", "Demanding")
            self.menu.trail_pace = paces[(paces.index(self.menu.trail_pace) + 1) % len(paces)]
            self.slots.set_preference(self.player_id, "trail_pace", self.menu.trail_pace)
        elif page == "trail" and result in ("Start chapter", "Replay chapter"):
            if self.menu.has_save:
                self.menu.page = "replace_trail"
            else:
                self.start_chapter()
        elif page == "replace_trail" and result == "Start chapter":
            self.start_chapter()
        elif page in ("trail", "replace_trail") and result in ("Back", "back", "Keep journey"):
            self.menu.page = "title" if page == "trail" else "trail"
        elif result=="Privacy and saves":
            self.menu.page="privacy"
        elif page=="privacy" and result in ("Show insights","Hide insights"):
            self.menu.insights=result=="Show insights"
            self.slots.set_preference(self.player_id,"insights",self.menu.insights)
        elif page=="privacy" and result=="Delete this profile":
            self.menu.page="erase"
        elif page=="privacy" and result=="Research deletion IDs":
            self.menu.research_ids=self.slots.deletion_ids(self.player_id)
            self.menu.page="research_ids"
        elif page=="erase" and result=="Permanently delete this profile":
            try:
                self.slots.delete_profile(self.player_id,self.revision)
            except (SaveConflict,sqlite3.Error) as error:
                self.menu.message=str(error)
            else:
                self.slot_active=False
                self.player_id=self.saved=None
                self.menu.player_name=""
                self.menu.last_result=self.menu.result=None
                self.menu.journal,self.menu.research_ids={},[]
                self.menu.has_save=False
                self.open_profiles()
        elif page in ("research_ids","erase") and result in ("Back","back","Keep profile"):
            self.menu.page="privacy"
        elif page=="privacy" and result in ("Back","back"):
            self.menu.page="settings"
        elif result=="Evidence and history":
            self.menu.page="evidence"
        elif page=="evidence" and result in ("Back","back"):
            self.menu.page="profile"
        elif result == "My profile":
            self.menu.back = page
            self.menu.message = ""
            if page == "finished":
                profile = self.menu.result
            elif self.saved and self.saved.get("version") == 1:
                profile = Journey.restore(self.saved["rooms"]).result()
            else:
                profile = self.menu.last_result or {}
            self.menu.traits = profile.get("traits", Journey().scores())
            self.menu.profile_reasons = profile.get("reasons", {})
            self.menu.room_changes = profile.get("room_changes", {})
            self.menu.evidence = profile.get("evidence", {})
            self.menu.rolling = self.slots.recent_traits(self.player_id, profile.get("rules")) if self.player_id is not None else []
            self.menu.journal=journal.describe(self.slots,self.player_id,self.saved.get("rooms") if self.saved and page!="finished" else None) if self.player_id is not None else {}
            self.menu.page = "profile"
        elif result == "Export playtest data":
            try:
                path = self.slots.export_runs(self.player_id)
                if self.platform == "ios":
                    self.menu.message = "Choose where to share or save your report."
                elif self.platform == "browser":
                    self.menu.message = f"Download started for {path.name}."
                else:
                    self.menu.message = f"Saved {path.name} in {path.parent.name}."
            except (ValueError, OSError, sqlite3.Error) as error:
                self.menu.message = str(error)
        elif result in ("Save and return home","Home") and self.player_id is not None:
            if not self.slot_active or self.save_progress():
                self.select_profile(self.player_id)
                self.menu_open=self.paused=True
        elif result == "Last result":
            self.menu.page = "last_result"
        elif result in ("Settings", "Wardrobe"):
            self.menu.back, self.menu.page = page, result.lower()
            self.menu.message = ""
        elif result == "Playtest sharing":
            self.menu.privacy_origin=page
            self.menu.page = "sharing"
            self.menu.study_status = self.slots.study_status(self.player_id)
        elif page == "study_invite" and result in ("Play locally", "back"):
            self.menu.page, self.menu.message = "title", ""
        elif page in ("sharing","study_invite") and result=="Share future rooms":
            self.menu.consent_origin=page
            self.menu.page="consent"
        elif page=="consent" and result in ("Play locally","back"):
            self.menu.page="title" if self.menu.consent_origin=="study_invite" else "sharing"
        elif (page=="sharing" and result=="Stop sharing") or (page=="consent" and result=="I am 18 or older and consent"):
            if page == "consent" and (not self.delivery or self.menu.developer):
                self.menu.page = "title"
                return True
            self.slots.share(self.player_id,page=="consent")
            self.menu.sharing = bool(self.slots.participant(self.player_id))
            self.menu.study_status = self.slots.study_status(self.player_id)
            self.world.study_id = None
            self.menu.message = "Sharing starts with your next room." if self.menu.sharing else "Sharing is off."
            self.menu.page="title" if page=="consent" and self.menu.consent_origin=="study_invite" else "sharing"
        elif page == "sharing" and result in ("Back", "back"):
            self.menu.page,self.menu.message=self.menu.privacy_origin,""
        elif page == "settings" and result and result.split()[0] in ("Music", "Effects"):
            key = result.split()[0].lower()
            field = key + "_volume"
            level = (getattr(self.menu, field) + 25) % 125
            setattr(self.menu, field, level)
            if self.audio:
                self.audio.levels(self.menu.music_volume, self.menu.effects_volume)
            if self.slots:
                self.slots.set_preference(0, key, level)
        elif result and result.startswith('Reduce motion:'):
            self.menu.reduced_motion = not self.menu.reduced_motion
            if self.slots:
                self.slots.set_preference(0, "motion", self.menu.reduced_motion)
        elif result == 'Toggle fullscreen' and self.desktop:
            self.desktop.toggle_fullscreen()
        elif result in ("Sound on", "Sound off", "Restore sound"):
            if self.audio:
                if result == "Restore sound":
                    self.menu.music_volume = self.menu.effects_volume = 75
                    self.audio.levels(75, 75)
                    if self.slots:
                        self.slots.set_preference(0, "music", 75)
                        self.slots.set_preference(0, "effects", 75)
                    self.audio.start()
                else:
                    self.audio.toggle()
                self.menu.sound_enabled = self.audio.enabled
                self.menu.message = ("Audio unavailable. Check your output device and try again."
                                     if self.audio.error else "")
                if self.slots and not self.audio.error:
                    self.slots.set_preference(0, "sound", self.audio.enabled)
        elif page=="onboarding" and result in ("Play locally","back"):
            self.menu.page="title"
        elif result in ("Tutorial","Practice first"):
            if not self.practice:
                self.practice_prior_biome = self.biome_override
            self.practice = True
            self.menu.difficulty = "balanced"
            self.load("training_01", biome_override="grounds")
            self.menu_open = self.paused = False
        elif result in ("Play", "New journey"):
            self.menu.back = "title" if page == "trained" else page
            self.menu.page = "replace" if self.menu.has_save else "difficulty"
        elif result == "Start new journey":
            self.menu.page = "difficulty"
        elif page == "replace_layout" and result in ("back", "Keep journey"):
            self.menu_open = self.paused = False
        elif result == "Use selected layout":
            self.load(LEVEL_IDS[self.selection], biome_override=self.selector_biome)
            self.menu_open = self.paused = False
        elif result in ('Gentle', 'Balanced', 'Demanding'):
            self.menu.difficulty = result.lower()
            if self.practice:
                self.biome_override = self.practice_prior_biome
                self.practice = False
            self.run_length = self.menu.run_length
            opening = "temple_01" if not self.menu.last_result else self.run_rng.choice(("rooftop_01", "misty_01", "snow_01"))
            self.load(opening, finale=True)
            self.menu_open = self.paused = False
        elif result == 'Continue':
            self.advance(); self.menu_open = self.paused = False
        elif result == 'Retry':
            self.world.retry_checkpoint(); self.renderer.reset()
            self.menu.difficulty = self.world.difficulty
            self.camera.follow(self.world.player.position, 0, snap=True)
            self.save_progress()
            self.menu_open = self.paused = False
        elif result == 'Resume' or (result == 'back' and page == 'pause'):
            self.menu_open = self.paused = False
        elif result in ('Controls','Techniques'):
            self.menu.back = page
            self.menu.page = result.lower()
        elif result == 'Restart level':
            if page == 'restart':
                self.restart_level()
                self.menu_open = self.paused = False
            else: self.menu.page = 'restart'
        elif result == 'Quit': self.menu.back = page; self.menu.page = 'quit'
        elif result == 'Quit game': self.exit_requested = True
        elif result in ('back','Back','Cancel', 'Keep journey'):
            if page in ("profiles", "title"):
                self.menu.back, self.menu.page = page, "quit"
            elif page == "profile":
                self.menu.page = self.menu.back
                self.menu.message = ""
            elif page in ("last_result", "trained"):
                self.menu.page = "title"
            elif page == "restart":
                self.menu.page = "pause"
            else:
                self.menu.page = self.menu.back
        if result and not result.startswith("Pace") and (page != self.menu.page or page not in ("settings", "controls", "wardrobe")):
            self.menu.focus = 0
        self.cancel_combat_input()
        return True

    def start_chapter(self):
        chapter = self.menu.trail_selection
        if chapter > 1 and chapter - 1 not in self.menu.medals:
            return
        guided = self.menu.trail_pace == "Guided"
        self.menu.difficulty = (self.slots.preference(self.player_id, "guided_pace", "balanced")
                                if guided else self.menu.trail_pace.lower())
        self.practice = False
        self.load(CHAPTERS[chapter - 1][1][0], chapter=chapter, guided=guided, length=3, biome_override=self.launch_biome)
        self.menu_open = self.paused = False

    def restart_level(self):
        self.world.sample_area(force=True)
        self.rewards.reset()
        if self.world.reading.rules >= 11:
            self.rewards.ranks.update(self.world.entry_ranks)
        self.history.clear()
        self.world.reading.reset_attempt()
        study_id = self.world.study_id
        self._load_current(self.world.room.biome, self.world.mastery)
        self.world.study_id = study_id
        self.save_progress()

    def frames(self, fps=S.FPS):
        """Yield after presenting each frame so mobile hosts can schedule the next one."""
        running, accumulator = True, 0.0
        pending = []
        while running:
            dt = min(self.clock.tick(fps) / 1000, S.MAX_FRAME_TIME)
            events = pygame.event.get()
            if getattr(self, "desktop", None):
                events = self.desktop.events(events)
                self.desktop.begin()
                if getattr(self, "touch", None):
                    playing = not (self.menu_open or self.map_open or self.selecting or self.choice or self.paused)
                    if playing and any(event.type in (pygame.FINGERDOWN, pygame.MOUSEBUTTONDOWN) for event in events):
                        cache = nearby_cache(self.world)
                        if cache:
                            point = self.camera.world_to_screen(cache.position - Vector2(0, 15))
                            for i, event in enumerate(events):
                                finger = event.type == pygame.FINGERDOWN
                                if finger:
                                    w, h = self.desktop.window.get_size()
                                    pos = self.desktop.point((event.x * w, event.y * h))
                                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not getattr(event, "touch", False):
                                    pos = event.pos
                                else:
                                    continue
                                radius = max(42, 22 / self.touch.mobile_layout[2]) if finger and self.touch.mobile_layout else 36
                                if point.distance_to(pos) <= radius:
                                    events[i] = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_e, from_touch=finger)
                    events = self.touch.events(events, self.desktop, playing, self.practice, self.map_open,
                                               usable=playing and nearby_cache(self.world) is not None,
                                               stored=bool(self.world.rewards.stored))
                    self.menu.touch_used = self.touch.visible
                    self.world.touch_mode = self.touch.visible
            focus_lost = any(event.type == pygame.WINDOWFOCUSLOST for event in events)
            if focus_lost:
                self.paused = True
                self.cancel_combat_input()
                self.input.cursor = None
                if getattr(self, "touch", None) and self.touch.visible and not self.menu_open:
                    self.menu.page, self.menu.focus, self.menu_open = "pause", 0, True
                    self.save_progress()
            blocked_frame = focus_lost or self.menu_input(events) or self.reward_input(events)
            if any(event.type == pygame.QUIT for event in events):
                running = False
            inputs = InputFrame() if blocked_frame else self.input.read(events, self.world.player.position)
            if not blocked_frame and getattr(self,"desktop",None) and not self.menu_open:
                if any(getattr(event, "from_touch", False) for event in events):
                    self.world.reading.used_touch = True
                # Inspect real input before touch commands are merged, including stick releases.
                reading = self.world.reading
                reading.used_keys |= bool(inputs.movement) or any(
                    e.type == pygame.KEYDOWN and e.key in self.input.combat_keys
                    and not getattr(e, "from_touch", False) for e in events)
                reading.used_mouse |= any(e.type == pygame.MOUSEBUTTONDOWN and e.button in S.MOUSE_BINDINGS
                                          and not getattr(e, "touch", False) for e in events)
            if not blocked_frame and getattr(self, "touch", None) and self.touch.visible:
                if self.touch.commands or self.touch.fingers:
                    self.world.reading.used_touch = True
                    self.input.cursor = inputs.aim_target = None
                self.touch.apply(inputs, self.camera.world_to_screen(self.world.player.position),
                                 self.world.tap_aim if self.aim_help() else None)
            if blocked_frame:
                pending.clear()
                accumulator = 0
            for command in inputs.commands:
                if getattr(self, "practice", False) and command.action in ("map", "select_level", "debug", "reset", "pause"):
                    continue
                if command.action == "map" and not self.selecting:
                    self.map_open = not self.map_open
                    blocked_frame = True
                    break
                if self.map_open:
                    if command.action == "quit":
                        self.map_open = False
                        blocked_frame = True
                        break
                    continue
                if command.action == "select_level":
                    self.selecting = not self.selecting
                    if self.selecting:
                        self.selector_biome = self.biome_override
                    blocked_frame = True
                    break
                if self.selecting:
                    if command.action == "quit":
                        self.selecting = False
                        blocked_frame = True
                        break
                    elif command.action in ("up", "down", "left", "right"):
                        change = {"up": -1, "down": 1, "left": -SELECTOR_ROWS, "right": SELECTOR_ROWS}[command.action]
                        self.selection = (self.selection + change) % len(LEVEL_IDS)
                    elif command.action == "select_biome":
                        choices = (None, *BIOME_IDS)
                        self.selector_biome = choices[(choices.index(self.selector_biome) + 1) % len(choices)]
                    elif command.action == "confirm":
                        if self.slot_active:
                            self.menu.page, self.menu.focus = "replace_layout", 0
                            self.menu_open = self.paused = True
                            self.selecting = False
                        else:
                            self.load(LEVEL_IDS[self.selection], biome_override=self.selector_biome)
                        pending.clear()
                        accumulator = 0
                        inputs.movement = Vector2()
                        blocked_frame = True
                        break
                    continue
                if command.action == "quit":
                    self.menu.page, self.menu.focus = "pause", 0
                    self.menu_open = self.paused = True
                    blocked_frame = True
                    break
                elif command.action == "debug":
                    self.debug = not self.debug
                elif command.action == "pause":
                    self.paused = not self.paused
                    blocked_frame = True
                    break
                elif command.action == "reset":
                    self.restart_level()
                    pending.clear()
                    accumulator = 0.0
                    self.paused = False
                    inputs.movement = Vector2()
                    blocked_frame = True
                    break
                elif command.action == "confirm":
                    if self.practice:
                        self.world.tutorial.advance(self.world)
                    elif not self.world.player.alive:
                        self.world.retry_checkpoint()
                        if getattr(self, "menu", None):
                            self.menu.difficulty = self.world.difficulty
                        self.renderer.reset()
                        self.camera.follow(self.world.player.position, 0, snap=True)
                        self.paused = False
                    else:
                        self.advance()
                    pending.clear()
                    accumulator = 0
                    inputs.movement = Vector2()
                    blocked_frame = True
                    break
                elif not self.paused and not self.world.complete:
                    pending.append(command)
            if (not blocked_frame and getattr(self, "choice", None) is None
                    and not self.paused and not self.selecting and not self.map_open and not self.world.complete):
                # A slow frame can need several ticks. Only the first gets the queued presses.
                accumulator += dt
                while accumulator + 1e-9 >= S.SIMULATION_STEP:
                    aim = None
                    if inputs.aim_target is not None:
                        aim = self.camera.screen_to_world(inputs.aim_target)
                    self.world.step(S.SIMULATION_STEP, InputFrame(inputs.movement, pending, aim, inputs.sprint))
                    pending = []
                    accumulator -= S.SIMULATION_STEP
                self.camera.follow(self.world.player.position, dt)
                self.renderer.update(self.world, dt)
            else:
                self.cancel_combat_input()
                pending.clear()
                accumulator = 0
            # Presentation clock only: opening art can animate while the choice pauses play.
            for cache in self.world.caches:
                cache.opening = max(0.0, cache.opening - dt)
            if (getattr(self, "reward_notice_time", 0) > 0 and not self.paused
                    and not self.choice and not self.map_open and not self.selecting):
                self.reward_notice_time = max(0.0, self.reward_notice_time - dt)
                if self.reward_notice_time == 0:
                    self.reward_notice = ""
            if getattr(self, "menu", None) and self.menu.reduced_motion:
                self.world.shake = 0
                self.renderer.trails.clear()
            if hasattr(self.renderer, "reward_ui"): self.renderer.reward_ui.pointer = self.desktop.point(pygame.mouse.get_pos()) if getattr(self,"desktop",None) else pygame.mouse.get_pos()
            self.world.reward_notice = getattr(self, "reward_notice", "")
            if getattr(self,"menu",None):
                from shroud import interface as ui
                prefs=self.menu.prefs
                ui.TEXT_SCALE=1.14 if prefs["large"]=="Large" else 1.
                ui.HIGH_CONTRAST=prefs["contrast"]
                self.world.quiet_fx=self.menu.reduced_motion or prefs["quality"]=="Low"
                self.world.reduce_flash=prefs["flash"]
                if not prefs["shake"] or self.menu.reduced_motion:
                    self.world.shake=0
            if getattr(self,"audio",None):
                if any(e.state==EnemyState.ATTACK for e in self.world.enemies):
                    self.last_fight=self.world.time
                scene=("victory" if self.world.complete and self.menu.page in ("complete","finished","stage_done")
                       else "home" if self.menu_open else
                       "boss" if self.world.warden and self.world.warden.alive and self.world.room.gates_cleared else
                       "combat" if 0<=self.world.time-self.last_fight<3.5 else "explore")
                self.audio.music_scene(scene)
            if not getattr(self,"menu_open",False):
                self.renderer.draw(self.screen, self.world, self.debug, self.clock.get_fps(), self.paused)
            if self.selecting:
                self.renderer.draw_selector(self.screen, self.selection, self.selector_biome)
            elif self.map_open:
                self.renderer.draw_map(self.screen, self.world)
            if hasattr(self.renderer,"reward_ui") and not getattr(self,"menu_open",False):
                modal = self.paused or self.selecting or self.map_open or self.world.complete or getattr(self, "choice", None) is not None
                self.renderer.reward_ui.status(self.screen, self.world, modal)
                if getattr(self, "choice", None) is not None:
                    self.renderer.reward_ui.overlay(self.screen, self.world, self.choice)
                elif self.paused and not self.selecting and not self.map_open:
                    self.renderer.reward_ui.details(self.screen, self.world)
            if getattr(self, "practice", False) and not self.menu_open and self.world.tutorial.done:
                self.menu.page, self.menu.focus = "trained", 0
                self.menu_open = self.paused = True
            if getattr(self,"desktop",None) and not self.menu_open and (self.world.complete or not self.world.player.alive):
                self.menu.page = ("complete" if self.run_state.following else "finished") if self.world.complete else "retry"
                self.menu.traits = self.journey.scores()
                if self.stage_visit and self.world.complete:
                    self.menu.page = "stage_done"
                if self.menu.page == "finished":
                    self.menu.result = self.journey.result()
                self.save_progress()
                self.menu.focus = 0
                self.menu_open = self.paused = True
            if getattr(self, "slot_active", False) and not self.paused:
                self.save_timer += dt
                if self.save_timer >= 5:
                    self.save_timer = 0.
                    self.save_progress()
            if getattr(self,"menu_open",False) and not getattr(self,"html_menu",False):
                self.menu.draw(self.screen, self.world, self.renderer.reward_ui,
                               self.renderer.sprites.frames["south/idle"][0])
            elif getattr(self, "touch", None) and self.touch.visible and not (self.choice or self.paused or self.map_open or self.selecting):
                self.touch.draw(self.screen, self.practice, self.world)
            if getattr(self, "exit_requested", False): running = False
            if getattr(self,"desktop",None):
                if not (self.menu_open and getattr(self,"html_menu",False)):
                    self.desktop.present()
            else: pygame.display.flip()
            if getattr(self, "delivery", None):
                self.delivery.pump(self.slots)
            yield

    def run(self, frame_limit: int | None = None, screenshot: str | None = None) -> None:
        for count, _ in enumerate(self.frames(), start=1):
            if frame_limit is not None and count >= frame_limit:
                break
        if screenshot:
            pygame.image.save(self.desktop.window if getattr(self, "desktop", None) else self.screen, screenshot)
