"""The submission journey through actual movement, combat, menus and disk-backed profiles."""
import random

import pygame
import pytest
from pygame import Vector2

from shroud import settings as S
from shroud.campaign import BIOME_IDS, LEVEL_IDS, TRIAL_LAYOUTS, Run, load_level
from shroud.combat import deal_damage
from shroud.game import Game, Sandbox
from shroud.journey import Journey
from shroud.level import Room
from shroud.level_validation import path_to, reachable
from shroud.player import Command, InputFrame
from shroud.rewards import nearby_cache
from shroud.save_slots import PlayerSlots, SaveConflict


@pytest.fixture
def desktop(monkeypatch, tmp_path):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.display.init()
    pygame.font.init()
    opened = []

    def launch(length=5, biome="grounds"):
        slots = PlayerSlots(tmp_path / "players.sqlite3")
        opened.append(slots)
        return Game(seed=30, biome=biome, run_length=length, title=True, desktop=True, slots=slots)

    yield launch
    for slots in opened:
        slots.close()
    pygame.quit()


def select(game, label):
    game.menu.focus = game.menu.options().index(label)
    game.menu_input([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)])


def create_player(game, name):
    select(game, "New profile")
    for character in name:
        game.menu_input([pygame.event.Event(pygame.KEYDOWN, key=pygame.key.key_code(character.lower())),
                         pygame.event.Event(pygame.TEXTINPUT, text=character)])
    select(game, "Create profile")
    assert game.menu.page == "title"


def play_map(world, ranged):
    """Follow legal half-tile paths with fixed-step input, fighting required groups."""
    steps = 0

    def tick(movement=None, action=None, target=None):
        nonlocal steps
        steps += 1
        assert world.player.alive and steps <= 30_000, (world.room.data["name"], world.player.position)
        commands = []
        if action and world.run_position > 1:
            for bolt in world.projectiles:
                to_player = world.player.position - bolt.position
                if (bolt.team == "enemy" and 0 < to_player.length() < 130
                        and bolt.velocity.dot(to_player.normalize()) > .92 * bolt.velocity.length()):
                    action, target = "slash", bolt.position
                    break
        if action:
            direction = target - world.player.position
            commands.append(Command(action, direction.normalize() if direction else Vector2(1, 0)))
        world.step(S.SIMULATION_STEP, InputFrame(movement or Vector2(), commands))

    def walk(path, reached):
        for waypoint in path:
            while world.player.position.distance_to(waypoint) > 2:
                if reached():
                    return
                delta = waypoint - world.player.position
                tick(delta.clamp_magnitude(S.PLAYER_SPEED * S.SIMULATION_STEP) / (S.PLAYER_SPEED * S.SIMULATION_STEP))

    while not world.room.gates_cleared:
        paths = reachable(world.room, world.player.position)
        targets = []
        for enemy in world.enemies:
            if enemy.alive and any(name == enemy.group for name, _ in world.room.gates):
                path = path_to(paths, enemy.position)
                if path:
                    targets.append((len(path), enemy.entity_id, path, enemy))
        _, _, path, enemy = min(targets)
        use_range = ranged or enemy.role == "skirmisher" or enemy.ward == "throw"
        attack = "throw" if use_range and enemy.ward != "close" else "slash"
        reach = 300 if attack == "throw" else 70

        def can_hit():
            return (world.player.position.distance_to(enemy.position) <= reach
                    and world.room.projectile_contact(world.player.position, enemy.position, S.SHURIKEN_RADIUS) is None)

        walk(path, can_hit)
        while enemy.alive and can_hit():
            tick(action=attack, target=enemy.position)
            if enemy.role == "tank" and not enemy.ward and attack == "throw" and not ranged:
                break
    walk(path_to(reachable(world.room, world.player.position), Vector2(world.room.exit_rect.center)),
         lambda: world.complete)
    assert world.complete


@pytest.mark.parametrize("biome", ["grounds", None])
def test_full_balanced_journey_reopens_on_clearance_and_saves_final_score(desktop, biome):
    game = desktop(biome=biome)
    create_player(game, "River")
    select(game, "Play")
    select(game, "Balanced")
    game.rewards.rng.seed(12)
    first_cache = next(cache for cache in game.world.caches if cache.key == "first-technique")
    for _ in range(240):
        if nearby_cache(game.world) is first_cache:
            break
        toward_cache = first_cache.position - game.world.player.position
        game.world.step(S.SIMULATION_STEP, InputFrame(movement=toward_cache.normalize()))
    game.reward_input([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_e)])
    assert game.choice
    game.reward_input([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1),
                       pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)])
    kept_ranks = game.rewards.ranks.copy()
    play_map(game.world, ranged=True)
    assert game.world.reading.next_trial() == "close"
    assert game.run_state.following in TRIAL_LAYOUTS["close"]
    assert game.journey.scores()["risk_taking"] < 50
    plan = game.run_state.level_ids

    reopened = desktop()
    select(reopened, "Play as River")
    select(reopened, "Continue journey")
    assert reopened.world.complete and reopened.run_state.level_ids == plan
    assert reopened.rewards.ranks == kept_ranks
    assert reopened.journey.snapshot() == game.journey.snapshot()
    for slot in range(1, 5):
        reopened.run(1)
        assert reopened.menu.page == "complete"
        select(reopened, "Continue")
        if slot == 1:
            assert any(e.ward == "close" for e in reopened.world.enemies)
            assert reopened.rewards.ranks == kept_ranks
        play_map(reopened.world, ranged=False)
    reopened.run(1)
    assert reopened.menu.page == "finished"
    assert reopened.run_state.current == "final_01"
    assert len(set(reopened.run_state.level_ids)) == 5
    if biome is None:
        terrains = [room.biome for room in reopened.journey.rooms]
        assert all(len(set(terrains[i:i+3])) == 3 for i in range(len(terrains) - 2))
    result = reopened.menu.result
    assert result["clear"] == 50 and 50 <= result["score"] <= 100
    assert result == reopened.journey.result()
    assert reopened.journey.rooms[1].ward_answered
    select(reopened, "My profile")
    assert reopened.menu.traits == result["traits"]
    select(reopened, "Back")
    assert reopened.menu.page == "finished"
    final = desktop()
    select(final, "Play as River")
    assert "Continue journey" not in final.menu.options()
    select(final, "My profile")
    assert final.menu.traits == result["traits"]
    select(final, "Back")
    select(final, "Last result")
    assert final.menu.last_result == result
    final.run(1)


def test_midcombat_save_profile_switch_retry_and_tutorial_isolation(desktop):
    game = desktop(2)
    create_player(game, "Pip")
    select(game, "My profile")
    assert game.menu.traits == Journey().scores()
    game.run(1)
    select(game, "Back")
    select(game, "Play")
    select(game, "Balanced")
    world = game.world
    for _ in range(20):
        world.step(S.SIMULATION_STEP, InputFrame(movement=Vector2(1, 0)))
    world.rewards.upgrade("reach")
    world.rewards.stored = "flow"
    world.rewards.activate(world.events)
    enemy = next(e for e in world.enemies if e.shooting)
    deal_damage(world, enemy, 10, "shuriken", distance=240)
    deal_damage(world, world.player, 1, "bolt", "enemy")
    world.step(.1, InputFrame())
    position, timer = world.player.position.copy(), world.rewards.remaining
    game.menu_input([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)])
    select(game, "Save and switch profile")
    create_player(game, "Bea")
    assert "Continue journey" not in game.menu.options()
    select(game, "Switch profile")
    select(game, "Play as Pip")
    select(game, "My profile")
    assert game.menu.traits == world.journey.scores()
    select(game, "Back")
    select(game, "Tutorial")
    game.menu_input([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)])
    select(game, "Continue journey")
    restored = game.world
    assert restored.player.position == position and restored.player.health == S.PLAYER_HEALTH - 1
    assert restored.enemies[enemy.entity_id - 1].health == enemy.max_health - 10
    assert restored.reading.injuries == 1 and restored.reading.delta("risk_taking") < 0
    assert restored.rewards.remaining == timer and restored.rewards.ranks == {"reach": 1}
    assert restored.rewards.active == "flow" and not restored.practice
    restored.step(1., InputFrame())
    deal_damage(restored, restored.player, 100, "bolt", "enemy")
    restored.step(.01, InputFrame())
    game.run(1)
    assert game.menu.page == "retry"
    another = desktop()
    select(another, "Play as Pip")
    select(another, "Continue journey")
    another.run(1)
    assert another.menu.page == "retry"
    select(another, "Retry")
    assert another.world.player.alive and another.world.reading.deaths == 1
    assert another.world.reading.delta("fortitude") < 0


def test_same_seed_opposite_combat_choices_change_map_and_counters(desktop):
    plans = []
    for player, ranged, expected in (("Melee", False, "throw"), ("Ranged", True, "close")):
        game = desktop(2)
        create_player(game, player)
        select(game, "Play")
        select(game, "Balanced")
        play_map(game.world, ranged)
        assert game.run_state.following in TRIAL_LAYOUTS[expected]
        assert game.advance()
        guard = next(e for e in game.world.enemies if e.ward)
        health = guard.health
        wrong, answer = ("slash", "shuriken") if expected == "throw" else ("shuriken", "slash")
        for _ in range(4):
            deal_damage(game.world, guard, 30, wrong)
        assert guard.health == health and game.world.reading.delta("adaptability") == -5
        deal_damage(game.world, guard, 30, answer, owner="echo")
        assert guard.health == health
        deal_damage(game.world, guard, 30, answer)
        assert not guard.ward and guard.health == health - 30
        assert game.world.reading.delta("adaptability") == -5
        plans.append(game.run_state.level_ids)
    assert plans[0] != plans[1]


@pytest.mark.parametrize("layout", LEVEL_IDS)
@pytest.mark.parametrize("biome", BIOME_IDS)
def test_signed_evidence_available_on_every_layout_and_biome(layout, biome):
    world = Sandbox(room=Room(load_level(layout, biome)))
    guard = next(e for e in world.enemies if e.shooting)
    reading = world.reading
    for initial, following, recover in (("shuriken", "shuriken", False), ("shuriken", "slash", True)):
        reading.reset_attempt()
        reading.approach(initial, 250, world.time)
        deal_damage(world, guard, 1, initial, distance=250, action_id=world.history.next_action())
        world.player.invulnerability = 0
        deal_damage(world, world.player, 1, "bolt", "enemy")
        reading.approach(following, 70, world.time)
        if recover:
            deal_damage(world, guard, 1, following, distance=70, action_id=world.history.next_action())
        else:
            world.player.invulnerability = 0
            deal_damage(world, world.player, 1, "bolt", "enemy")
        expected = 0 if recover else -5
        assert reading.delta("adaptability") == expected
        assert reading.delta("fortitude") == (-6 if recover else -9)
    assert reading.delta("risk_taking") == -5
    # Repeated contact with one opponent supplies only one voluntary range choice.
    deal_damage(world, guard, 1, "slash", distance=70)
    assert reading.delta("risk_taking") == -5
    fresh = Sandbox(room=Room(load_level(layout, biome)))
    deal_damage(fresh, next(e for e in fresh.enemies if e.shooting), 1, "slash", distance=70)
    assert fresh.reading.delta("risk_taking") == 5


def test_profile_collision_and_concurrent_writers(tmp_path):
    path = tmp_path / "players"
    first, second = PlayerSlots(path), PlayerSlots(path)
    try:
        key = first.create(" Sol ")
        with pytest.raises(ValueError):
            second.create("SOL")
        assert first.names() == [(key, "Sol")]
        revision, _, _ = first.read(key)
        second.write(key, revision, {"map": 2})
        with pytest.raises(SaveConflict):
            first.write(key, revision, {"map": 1})
        assert first.read(key)[1] == {"map": 2}
    finally:
        first.close()
        second.close()


def test_score_bounds_neutral_samples_and_exhausted_routes():
    journey = Journey()
    for layout in LEVEL_IDS:
        room = journey.enter(layout)
        assert room.next_trial() == ""
        for _ in range(100):
            room.vote("risk_taking", -1, "distant")
            room.vote("fortitude", 1, "recovered")
    assert journey.scores() == {"fortitude": 100, "adaptability": 50, "risk_taking": 0}
    run = Run(18, first="training_01", rng=random.Random(8))
    run.reserve_finale()
    for index in range(17):
        run.index = index
        visited = run.level_ids[:index + 1]
        run.plan_next("close")
        assert run.level_ids[:index + 1] == visited
        assert set(run.level_ids) == set(LEVEL_IDS)
    assert run.following == "final_01"


def test_in_flight_hit_cannot_demonstrate_recovery_and_two_deaths_ease_patrol(desktop):
    game = desktop(2)
    create_player(game, "Ash")
    select(game, "Play")
    select(game, "Demanding")
    world = game.world
    guard = next(e for e in world.enemies if e.shooting)
    old = world.history.next_action()
    world.reading.approach("shuriken", 300, world.time)
    deal_damage(world, world.player, 1, "bolt", "enemy")
    deal_damage(world, guard, 1, "shuriken", action_id=old, distance=300)
    assert world.reading.delta("fortitude") == -2
    deal_damage(world, guard, 1, "slash", action_id=world.history.next_action())
    assert world.reading.delta("fortitude") == 3
    assert world.reading.delta("adaptability") == 5
    for _ in range(2):
        world.player.invulnerability = 0
        deal_damage(world, world.player, 100, "bolt", "enemy")
        world.step(.01, InputFrame())
        world.retry_checkpoint()
    play_map(world, ranged=True)
    assert world.reading.next_trial() == "regroup"
    assert game.advance()
    assert game.world.difficulty == "demanding"
    assert all(not e.fan and not e.ward for e in game.world.enemies)


def test_periodic_save_and_cancelled_replacement_keep_current_room(desktop, monkeypatch):
    from types import SimpleNamespace

    game = desktop()
    create_player(game, "Leaf")
    select(game, "Play")
    select(game, "Balanced")
    world = game.world
    world.step(.1, InputFrame(movement=Vector2(1, 0)))
    game.save_timer = 4.99
    game.clock = SimpleNamespace(tick=lambda fps: 17, get_fps=lambda: 60.)
    monkeypatch.setattr(pygame.event, "get", lambda: [])
    game.run(1)
    saved = game.slots.read(game.player_id)[1]
    assert Vector2(saved["position"]) == world.player.position != world.room.spawn
    for code in (pygame.K_F2, pygame.K_DOWN, pygame.K_RETURN):
        monkeypatch.setattr(pygame.event, "get", lambda: [pygame.event.Event(pygame.KEYDOWN, key=code)])
        game.run(1)
    assert game.menu.page == "replace_layout"
    select(game, "Keep journey")
    assert game.world is world and not game.menu_open


@pytest.mark.parametrize("pace,health", [("gentle", 5), ("balanced", 4), ("demanding", 3)])
def test_roster_movement_armor_and_health(pace, health):
    world = Sandbox(room=Room(load_level("temple_01")), difficulty=pace)
    assert world.player.health == world.player.max_health == health
    ninja, tank, runner = world.enemies[:3]
    assert [e.role for e in (ninja, tank, runner)] == ["ninja", "tank", "skirmisher"]
    assert tank.health > ninja.health > runner.health
    deal_damage(world, tank, 20, "shuriken")
    assert tank.health == 114
    deal_damage(world, tank, 20, "slash")
    assert tank.health == 94
    world.player.position = runner.home + Vector2(0, 65)
    world.step(.05, InputFrame())
    if pace == "gentle":
        assert runner.position == runner.home
    else:
        assert runner.position.distance_to(world.player.position) > 65


def test_dodging_aimed_shots_and_using_stars_select_real_biomes(desktop):
    from shroud.combat import Projectile, resolve_enemy_projectile
    for expected in ("wind", "snow"):
        game = desktop(2)
        game.load("training_01", biome_override=None)
        world = game.world
        play_map(world, ranged=True)
        assert world.reading.next_biome() == "wind"
        if expected == "snow":
            # Replay two central bolts crossing the previously targeted body.
            for _ in range(2 + world.reading.aimed_bolts):
                aim = world.player.position + Vector2(0, 80)
                bolt = Projectile(aim - Vector2(80, 0), Vector2(500, 0), 1, "enemy", 500, "bolt")
                bolt.aimed_at = aim
                world.reading.aimed_bolts += 1
                bolt.advance(.25)
                resolve_enemy_projectile(world, bolt)
                observed = world.reading.dodges
                resolve_enemy_projectile(world, bolt)
                assert world.reading.dodges == observed
            assert world.reading.next_biome() == "wind"  # Strong weapon habit wins a tie with dodging.
            for _ in range(world.reading.throws):
                world.reading.approach("slash", 50, world.time)
        assert game.advance()
        assert game.world.room.biome == expected


@pytest.mark.parametrize("developer", [False, True])
def test_profile_visible_only_in_developer_launch(desktop, monkeypatch, developer):
    from shroud import interface as ui
    desktop()
    game = Game("training_01", developer=developer)
    labels = []
    monkeypatch.setattr(ui, "text", lambda surface, message, *args, **kwargs: labels.append(str(message)))
    game.renderer._hud(game.screen, game.world)
    assert any("Fortitude" in line for line in labels) == developer
    for page in ("complete", "finished", "last_result"):
        labels.clear()
        game.menu.page = page
        game.menu.result = game.menu.last_result = game.journey.result()
        game.menu.draw(game.screen, game.world)
        assert any("Fortitude" in line for line in labels) == developer
        if page != "complete":
            assert any("Final score" in line for line in labels)


@pytest.mark.parametrize("excluded_branch,guards", [(1, (0, 1, 2)), (0, (3, 4, 6))])
def test_mountain_exit_on_either_route(excluded_branch, guards):
    room = Room(load_level("snow_04", "snow"))
    world = Sandbox(room=room)
    fork = room.data["choices"][0]
    exclusion = pygame.FRect(*(v * S.TILE_SIZE for v in fork["branches"][excluded_branch]))
    for count, index in enumerate(guards):
        enemy = world.enemies[index]
        path = path_to(reachable(room, world.player.position, exclusion), enemy.position)
        assert path and room.guard_progress(world.enemies) == (count, 3)
        world.player.position = path[-1]
        deal_damage(world, enemy, 999, "slash")
    path = path_to(reachable(room, world.player.position, exclusion), Vector2(room.exit_rect.center))
    assert path and room.guard_progress(world.enemies) == (3, 3)
    assert all(not room.marks_guard(enemy.group) for enemy in world.enemies)
    world.player.position = path[-1]
    world.step(S.SIMULATION_STEP, InputFrame())
    assert world.complete


def test_director_uses_each_biome_and_skips_current_terrain():
    from shroud.journey import RoomReading
    for terrain, counters in (("grounds", {"deaths": 2}), ("snow", {"dodges": 2, "aimed_bolts": 3}),
                              ("wind", {"throws": 3, "attacks": 3}), ("bamboo", {"melee": 3, "attacks": 3}),
                              ("marsh", {"melee": 2, "throws": 2, "attacks": 4})):
        reading = RoomReading("training_01", **counters)
        assert reading.next_biome() == terrain
        reading.biome = terrain
        assert reading.next_biome() != terrain


def test_skirmisher_fires_during_retreat_and_switch_scores_once():
    from shroud.enemy import EnemyState
    world = Sandbox(room=Room(load_level("temple_01")))
    enemy = world.enemies[2]
    player = enemy.position + Vector2(60, 0)
    enemy.state, enemy.timer = EnemyState.ATTACK, 0
    enemy.locked_target = player.copy()
    enemy.reposition(world.room, player, .05)
    assert enemy.moving and enemy.tick(.05, player, True) is not None
    deal_damage(world, enemy, 1, "slash", distance=60)
    for _ in range(2):
        deal_damage(world, enemy, 1, "shuriken", distance=200)
    assert world.reading.delta("adaptability") == 5


def test_restart_keeps_opening_biome_and_rng(desktop):
    game = desktop(biome=None)
    create_player(game, "Vale")
    select(game, "Play")
    select(game, "Balanced")
    opening = game.world.room.biome
    rng = game.run_rng.getstate()
    game.restart_level()
    assert game.world.room.biome == opening
    assert game.run_rng.getstate() == rng


@pytest.mark.parametrize("route", [(0, 1, 2), (3, 4, 6)])
def test_mountain_ward_can_be_answered_on_either_route(route):
    reading = Journey().enter("snow_04", "throw")
    world = Sandbox(room=Room(load_level("snow_04")), reading=reading)
    for index in route:
        guard = world.enemies[index]
        deal_damage(world, guard, 999, "slash")
        assert guard.health == guard.max_health
    assert world.room.guard_progress(world.enemies) == (0, 3)
    deal_damage(world, world.enemies[route[0]], 26, "shuriken")
    assert all(not guard.ward for guard in world.enemies)
    for index in route:
        deal_damage(world, world.enemies[index], 999, "slash")
    assert world.room.gates_cleared


@pytest.mark.parametrize("tile,delta", [((12, 7), -5), ((12, 16), 5)])
def test_guarded_fork_counts_once_across_retries(tile, delta):
    world = Sandbox(room=Room(load_level("temple_01", "grounds")))
    for _ in range(2):
        world.observe_environment()
        assert world.route_state == "offered"
        world.player.position = Vector2(tile) * S.TILE_SIZE
        world.observe_environment()
        assert world.route_state == "taken"
        assert world.reading.delta("risk_taking") == delta
        world.retry_checkpoint()


@pytest.mark.parametrize("power,points", [("rapid_throw", -2), ("sharpening", 2)])
def test_balanced_chest_measures_a_range_choice_once(desktop, power, points):
    from shroud.rewards import Choice
    game = desktop()
    game.load("training_01")
    for attempt in range(2):
        world = game.world
        chest = next(c for c in world.caches if c.key == "first-technique")
        offers = chest.offer(world.rewards, world.events)
        assert set(offers) == {"rapid_throw", "sharpening"}
        choice = Choice(chest)
        choice.select(offers.index(power))
        assert choice.confirm(world.rewards, world.events)
        assert world.reading.delta("risk_taking") == points
        game.restart_level()


@pytest.mark.parametrize("seconds,net", [(3, 3), (6, 0), (9, -7)])
def test_recovery_speed_changes_fortitude_after_resume(seconds, net):
    journey = Journey()
    reading = journey.enter("training_01")
    reading.injured(10, False, 1)
    restored = Journey.restore(journey.snapshot()).rooms[0]
    restored.expire_recovery(10 + seconds)
    restored.contact("slash", 30, 10 + seconds, 2, target_id=1)
    assert restored.delta("fortitude") == net


@pytest.mark.parametrize("branch,expected", [(0, "bamboo"), (1, "marsh")])
def test_first_walked_branch_guides_mixed_play(branch, expected):
    world = Sandbox(room=Room(load_level("snow_04", "snow")))
    rect = pygame.FRect(world.room.data["choices"][0]["branches"][branch])
    world.player.position = Vector2(rect.center) * S.TILE_SIZE
    world.step(S.SIMULATION_STEP, InputFrame())
    assert world.reading.branch == branch
    assert world.reading.biome_decision()[0] == expected
    world.reading.approach("shuriken", 250, 1)
    world.reading.approach("shuriken", 250, 2)
    world.reading.approach("shuriken", 250, 3)
    assert world.reading.biome_decision()[0] == "wind"


@pytest.mark.parametrize("melee,throws,expected", [(2, 1, 3), (1, 2, -3), (2, 2, 0), (2, 0, 0)])
def test_wind_switch_scores_the_voluntary_response_once(melee, throws, expected):
    journey = Journey()
    prior = journey.enter("training_01")
    prior.attacks = prior.throws = 3
    room = journey.enter("temple_02")
    room.biome = "wind"
    room.melee, room.throws, room.attacks = melee, throws, melee + throws
    for _ in range(2):
        room.assess_range_switch(prior)
    assert room.delta("adaptability") == expected


def test_three_named_runs_export_from_finish(desktop, tmp_path, monkeypatch):
    import json
    monkeypatch.chdir(tmp_path)
    for n in range(3):
        game = desktop(length=1)
        if n == 0:
            create_player(game, "Test Player")
        else:
            select(game, "Play as Test Player")
        select(game, "Play")
        select(game, "Balanced")
        play_map(game.world, ranged=True)
        game.run(1)
        select(game, "My profile")
    select(game, "Export playtest data")
    report = next(tmp_path.glob("shroud-playtest-*.json")).read_text()
    assert "Test Player" not in report
    rows = json.loads(report)["runs"]
    assert len(rows) == 3
    assert all(r["rooms"][0]["cleared"] and r["difficulty"] == "balanced" for r in rows)
    assert rows[-1]["result"]["traits"] == game.menu.traits


def test_profile_uses_only_three_latest_completed_scores(tmp_path):
    slots = PlayerSlots(tmp_path / "players.db")
    try:
        player = slots.create("River")
        revision = 0
        for value in (90, 55, 55, 55):
            result = {"traits": dict.fromkeys(("fortitude", "adaptability", "risk_taking"), value)}
            revision = slots.write(player, revision, None, result, report={"result": result})
        assert [row["fortitude"] for row in slots.recent_traits(player)] == [55, 55, 55]
    finally:
        slots.close()
