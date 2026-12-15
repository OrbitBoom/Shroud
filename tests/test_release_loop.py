import csv
import json
from types import SimpleNamespace
from uuid import uuid4

import pygame
import pytest
from pygame import Vector2

from shroud import playtest
from shroud import game as game_module
from shroud.campaign import load_level
from shroud.combat import Projectile, deal_damage, resolve_enemy_projectile
from shroud.enemy import EnemyState
from shroud.game import Game, Sandbox
from shroud.interface import outfit_frame
from shroud.journey import Journey, PILLARS, RoomReading
from shroud.level import Room
from shroud.player import Command, InputFrame
from shroud.save_slots import PlayerSlots, SaveConflict
from shroud.touch import STICK, TouchControls
from tools.prepare_playtest import examples, observations


@pytest.mark.parametrize("direction", [-1, 1])
@pytest.mark.parametrize("length", [1, 4, 18])
def test_evidence_moves_equally_in_both_directions_with_support(direction, length):
    journey = Journey()
    room = journey.enter("temple_01", planned_rooms=length)
    assert set(journey.scores().values()) == {50}
    for key in PILLARS:
        room.vote(key, direction, "one choice")
    assert set(journey.scores().values()) == {50 + 8 * direction}
    for key in PILLARS:
        for _ in range(19):
            room.vote(key, direction, "same room")
        assert journey.scores()[key] == 50 + 25 * direction
    other = journey.enter("misty_01", planned_rooms=length)
    for key in PILLARS:
        assert journey.room_changes(key)[-1] == 0
        for _ in range(3):
            other.vote(key, -direction, "opposite choice")
        assert journey.scores()[key] == 50
        assert journey.room_changes(key) == [25 * direction, -25 * direction]
    assert Journey.restore(journey.snapshot()).result() == journey.result()


def test_dodge_counter_and_repeated_hits_require_the_warned_guard():
    world = Sandbox(room=Room(load_level("temple_01")), progress=(1, 4))
    r = world.reading
    r.rules = 13
    r.open_pressure(0, 1, (0, 0))
    p = world.player.position
    aim = p - Vector2(0, 60)
    bolt = Projectile(aim + Vector2(20, 0), Vector2(400, 0), 1, "enemy", 750, "bolt", 6, source_id=1)
    bolt.previous, bolt.aimed_at = aim - Vector2(45, 0), aim
    resolve_enemy_projectile(world, bolt)
    assert r.dodges == 1 and r.dodged_guard
    r.approach("shuriken", 180, .5, 2)
    assert not r.evidence("fortitude")[1]
    r.approach("shuriken", 180, .8, 1)
    assert r.pressure_counts["counter"] == 1
    for t in (10, 20):
        r.open_pressure(t, 1, (0, 0))
        r.approach("slash", 50, t + .1, 1)
        r.injured(t + .3, False, 8, guard=2)
        r.injured(t + .4, False, 8, guard=1)
        r.finish_pressure(t + 9)
    assert r.pressure_counts["overcommit"] == 1 and r.evidence("fortitude") == (0, 10)


def test_correct_first_weapon_adapts_only_when_prior_context_changed():
    journey = Journey()
    first = journey.enter("temple_01")
    first.approach("shuriken", 240, 1, 1)
    first.approach("shuriken", 240, 2, 1)
    second = journey.enter("temple_02", "close")
    second.enemy_response(4, True, "tank")
    second.enemy_response(4, True, "tank")
    assert journey.scores()["adaptability"] == 58
    same = RoomReading("test", previous_range="melee")
    same.enemy_response(1, True, "tank")
    assert same.evidence("adaptability") == (0, 0)
    same.enemy_response(1, False, "tank")
    same.enemy_response(1, False, "tank")
    assert same.evidence("adaptability") == (-5, 5)
    same.enemy_response(1, True, "tank")
    assert same.evidence("adaptability") == (-5, 5)
    assert Journey([same]).scores()["adaptability"] == 42
    same.enemy_response(2, False, "tank")
    same.enemy_response(2, True, "tank")
    assert Journey([same]).scores()["adaptability"] == 50


@pytest.mark.parametrize("rules, expected", [(11, 58), (12, 42)])
def test_late_counter_after_resume_preserves_the_journeys_rules(rules, expected):
    for challenge in ("tank", "ward"):
        room = RoomReading("temple_01", rules=rules)
        if challenge == "tank":
            room.enemy_response(7, False, challenge)
            room.enemy_response(7, False, challenge)
        else:
            room.ward_contact(False, 1)
            room.ward_contact(False, 2)
        journey = Journey.restore(Journey([room]).snapshot())
        for _ in range(2):
            if challenge == "tank":
                journey.rooms[0].enemy_response(7, True, challenge)
            else:
                journey.rooms[0].ward_contact(True, 3)
        assert journey.scores()["adaptability"] == expected


def test_locked_ranged_attack_counts_as_exposure():
    world = Sandbox(room=Room(load_level("temple_01", "grounds")))
    guard = world.enemies[0]
    p = world.room.spawn
    guard.position = p + Vector2(160, 0)
    world.enemies = [guard]
    world.player.facing = Vector2(1, 0)
    world.step(.01, InputFrame(commands=[Command("throw", Vector2(1, 0))]))
    assert world.reading.evidence("risk_taking") == (0, 0)
    guard.state = EnemyState.ATTACK
    world.reading.open_pressure(world.time, guard.entity_id, guard.position)
    world.observe_attack("throw", world.player.projectile)
    world.observe_attack("throw", world.player.projectile)
    assert world.reading.evidence("risk_taking") == (5, 5)


def test_waiting_for_a_real_dodge_can_lower_risk_with_the_same_weapon():
    world = Sandbox(room=Room(load_level("temple_01", "grounds")))
    guard = world.enemies[0]
    guard.position = world.player.position + Vector2(160, 0)
    world.enemies = [guard]
    world.step(.01, InputFrame(commands=[Command("throw", Vector2(1, 0))]))
    guard.state = EnemyState.COOLDOWN
    world.reading.open_pressure(world.time, guard.entity_id, guard.position)
    world.reading.dodged_guard = True
    world.observe_attack("throw", world.player.projectile)
    assert world.reading.evidence("risk_taking") == (-5, 5)
    assert world.reading.evidence("fortitude") == (5, 5)


def test_warden_unlocks_shrine_and_earlier_ranks_survive_retry():
    world = Sandbox(room=Room(load_level("final_01")), progress=(3, 3))
    boss = world.warden
    assert boss and not world.room.gates_cleared
    deal_damage(world, boss, 999, "slash")
    assert boss.health == boss.max_health
    for guard in world.enemies:
        if guard is not boss:
            guard.health = 0
    world.room.refresh_gates(world.enemies)
    world.player.position = Vector2(world.room.exit_rect.center)
    world.step(.01, InputFrame())
    assert not world.complete
    boss.health = boss.max_health // 2
    boss.timer = 0
    boss.tick(.01, world.player.position, True)
    assert boss.shot_angles() == (-14, 0, 14)
    deal_damage(world, boss, 999, "slash")
    world.step(.01, InputFrame())
    assert world.complete
    world.entry_ranks["reach"] = 1
    world.rewards.ranks.update(reach=2, parry=1)
    world.retry_checkpoint()
    assert world.rewards.ranks == {"reach": 1}


@pytest.fixture
def slots(tmp_path):
    storage = PlayerSlots(tmp_path / "players.sqlite3")
    yield storage
    storage.close()


def test_room_reward_purchases_and_opt_in_are_transactional(slots):
    p = slots.create("Guest name")
    w = Sandbox(room=Room(load_level("temple_01")), progress=(1, 2))
    w.reading.biome = w.room.biome
    rid = uuid4().hex
    event = playtest.room_event(w, rid, "clear")
    award = (rid, 1, 3)
    rev = slots.write(p, 0, {}, award=award, study=(None, event))
    assert slots.pending_event() is None
    slots.share(p, True)
    token = slots.participant(p)
    with pytest.raises(SaveConflict):
        slots.write(p, 0, {}, award=(rid, 2, 1), study=(token, event))
    rev = slots.write(p, rev, {}, award=award, study=(token, event))
    row = slots.pending_event()
    sent = json.loads(row["payload"])
    assert sent["participant"] == token and "Guest name" not in row["payload"]
    assert slots.wardrobe(p)[:2] == (3, 1)
    assert slots.equip(p, "Ember") and slots.equip(p, "Ember") and not slots.equip(p, "Moon")
    assert slots.wardrobe(p) == (1, 1, {"Ink", "Ember"}, "Ember")
    slots.acknowledge(row["id"])
    slots.write(p, rev, {}, award=award, study=(token, event))
    assert slots.study_status(p) == (0, 1, 0)
    slots.share(p, False)
    slots.share(p, True)
    assert slots.participant(p) != token and slots.study_status(p) == (0, 0, 0)


def test_cloud_csv_and_censored_results(tmp_path):
    rid, person = uuid4().hex, uuid4().hex
    world = Sandbox(room=Room(load_level("temple_01")), progress=(1, 3))
    first = dict(playtest.room_event(world, rid, "clear"), participant=person)
    world.run_position = 2
    second = dict(playtest.room_event(world, rid, "enter"), participant=person)
    assert list(examples([first, second], first["rules"])) == []
    death = dict(second, stage="death", metrics=dict(second["metrics"], injuries=3, deaths=1))
    final = dict(second, stage="clear", metrics=dict(death["metrics"], injuries=4))
    file = tmp_path / "export.csv"
    with file.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["event"])
        writer.writeheader()
        for event in (first, second, death, final):
            writer.writerow({"event": json.dumps(event)})
    rows = list(examples(observations(file), first["rules"]))
    assert len(rows) == 1 and rows[0]["next_room_injury"] == 1
    assert rows[0]["injuries"] == 0 and rows[0]["participant"] == person
    assert not list(examples(observations(file), 10))


def test_multi_touch_drag_aim_and_menu_taps():
    touch = TouchControls()
    desktop = SimpleNamespace(window=SimpleNamespace(get_size=lambda: (1280, 800)), point=lambda pos: pos)
    def finger(kind, n, x, y):
        return pygame.event.Event(kind, finger_id=n, x=x/1280, y=y/800)
    events = [finger(pygame.FINGERDOWN, 1, STICK.x, STICK.y), finger(pygame.FINGERMOTION, 1, STICK.x+70, STICK.y),
              finger(pygame.FINGERDOWN, 2, 1039, 645), finger(pygame.FINGERUP, 2, 1039, 580)]
    assert not touch.events(events, desktop, True, False, False)
    frame = InputFrame()
    touch.apply(frame, (640, 400))
    assert frame.movement == (1, 0) and [c.action for c in frame.commands] == ["hold_throw", "release_throw"]
    assert frame.commands[1].aim == (0, -1)
    touch.reset()
    assert not touch.fingers and not touch.movement
    click, = touch.events([events[0]], desktop, False, False, False)
    assert click.type == pygame.MOUSEBUTTONDOWN and click.pos == tuple(STICK)
    frame = pygame.Surface((2, 2), pygame.SRCALPHA)
    frame.set_at((0, 0), (130, 140, 155, 120))
    assert outfit_frame(frame, "Ember").get_at((0, 0)) != frame.get_at((0, 0))
    assert outfit_frame(frame, "Ember").get_at((1, 1)).a == 0


def test_menu_to_room_upload_resume_and_withdrawal(slots, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setattr(game_module, "service_config", lambda: ("https://example.invalid/study", "test"))
    pygame.display.init()
    pygame.font.init()
    try:
        p = slots.create("Local")
        game = Game(title=True, slots=slots, run_length=3, seed=8)
        def select(label):
            game.menu.focus = game.menu.options().index(label)
            game.menu_input([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)])
        select("Open profile")
        game.menu.name_input = "local"
        select("Continue")
        select("Settings")
        select("Music   75%")
        assert slots.preference(0, "music", 0) == 100
        select("Playtest sharing")
        select("Share future rooms")
        assert slots.participant(p) is None
        select("I am 18 or older and consent")
        select("Back")
        select("Back")
        select("Play")
        select("Balanced")
        assert game.world.room.biome == "grounds" and slots.study_status(p) == (1, 0, 0)
        rid = game.journey.run_id
        assert json.loads(slots.pending_event()["payload"])["stage"] == "enter"
        game.resume_profile()
        assert game.journey.run_id == rid
        for guard in game.world.enemies:
            deal_damage(game.world, guard, 1000, "slash")
        game.world.player.position = Vector2(game.world.room.exit_rect.center)
        game.world.step(.01, InputFrame())
        assert game.world.complete and slots.study_status(p) == (2, 0, 0)
        game.save_progress()
        assert slots.wardrobe(p)[:2] == (1, 1)
        assert game.advance() and slots.study_status(p) == (3, 0, 0)
        game.menu_open, game.menu.page = True, "pause"
        select("Settings")
        select("Playtest sharing")
        select("Stop sharing")
        assert slots.study_status(p) == (0, 0, 0) and game.world.study_id is None
    finally:
        pygame.quit()


def test_delivery_retries_and_rejects_without_blocking_future_events(slots, monkeypatch):
    p = slots.create("Private")
    slots.share(p, True)
    token = slots.participant(p)
    rev = 0
    for n in (1, 2):
        event = dict(run_id="run", room_no=n, stage="clear", attempt=0)
        rev = slots.write(p, rev, {}, study=(token, event))
    class InlineThread:
        def __init__(self, target, args, daemon):
            self.target, self.args = target, args
        def start(self):
            self.target(*self.args)
    now = [0]
    codes = iter([503, 400, 200])
    def request(req, timeout):
        status = next(codes)
        assert timeout == 5 and req.get_header("Apikey") == "public"
        if status != 200:
            raise playtest.HTTPError(req.full_url, status, "test response", {}, None)
        from contextlib import nullcontext
        return nullcontext(SimpleNamespace(status=200))
    monkeypatch.setattr(playtest, "Thread", InlineThread)
    monkeypatch.setattr(playtest, "urlopen", request)
    monkeypatch.setattr(playtest, "monotonic", lambda: now[0])
    sender = playtest.Delivery(("https://example.invalid", "public"))
    sender.pump(slots)
    sender.pump(slots)
    assert slots.study_status(p) == (2, 0, 0)
    now[0] = 61
    for _ in range(3):
        sender.pump(slots)
    assert slots.study_status(p) == (0, 1, 1)


def test_study_invitation_defaults_to_local_and_keys_are_public_only(slots, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SHROUD_STUDY_URL", "https://project.example")
    monkeypatch.setenv("SHROUD_STUDY_KEY", "sb_secret_example")
    assert playtest.service_config() is None
    monkeypatch.setenv("SHROUD_STUDY_KEY", "sb_publishable_example")
    assert playtest.service_config() == ("https://project.example/rest/v1/rpc/submit_shroud_room", "sb_publishable_example")
    pygame.display.init()
    pygame.font.init()
    try:
        game = Game(title=True, slots=slots, seed=3)
        game.menu.page, game.menu.name_input, game.menu.focus = "name", "Local player", 0
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
        game.menu_input([enter])
        assert game.menu.page == "study_invite" and game.menu.options()[game.menu.focus] == "Play locally"
        game.menu_input([enter])
        assert game.menu.page == "title" and slots.participant(game.player_id) is None
        assert slots.pending_event() is None
    finally:
        pygame.quit()


@pytest.mark.parametrize("second_burst,expected", [(False, 58), (True, 42)])
def test_shuriken_volley_on_armour(second_burst, expected):
    world = Sandbox(room=Room(load_level("temple_01")))
    tank = world.enemies[1]
    tank.configure("tank")
    world.enemies = [tank]
    world.player.position = tank.position - Vector2(130, 0)

    def play(ticks, action=None):
        for _ in range(ticks):
            direction = (tank.position - world.player.position).normalize()
            commands = [Command(action, direction)] if action else []
            world.step(1 / 120, InputFrame(commands=commands))

    play(95, "throw")
    play(145)
    assert world.reading.actions_used["throw"] >= 2
    if second_burst:
        play(10, "throw")
        play(60)
    world.player.position = tank.position - Vector2(45, 0)
    play(25, "slash")
    assert world.reading.enemy_responses[str(tank.entity_id)] == "answered"
    assert Journey([world.reading]).scores()["adaptability"] == expected


@pytest.mark.parametrize("layout", game_module.LEVEL_IDS)
@pytest.mark.parametrize("exposed", [True, False])
def test_each_signed_route_scores_once_even_if_player_doubles_back(layout, exposed):
    world = Sandbox(room=Room(load_level(layout)))
    fork, = world.room.data["choices"]
    first = fork["exposed_branch"] if exposed else 1 - fork["exposed_branch"]
    for index in (first, 1 - first):
        world.player.position = Vector2(pygame.FRect(fork["branches"][index]).center) * game_module.S.TILE_SIZE
        world.observe_branch()
    assert world.reading.branch == first
    assert fork["route_board"][first][1] == ("Alert patrol" if exposed else "Quiet approach")
    assert world.reading.evidence("risk_taking") == (5 if exposed else -5, 5)


def test_rules14_fortitude_counts_pairs_across_guards_and_respects_recovery_and_retry():
    room = RoomReading("temple_01", rules=14)
    room.injured(1, False, 0, guard=1)
    room.injured(8, False, 0, guard=2)
    assert room.evidence("fortitude") == (0, 0)
    room.injured(14, False, 0, guard=1)
    assert Journey([room]).scores()["fortitude"] == 42
    room.injured(15, False, 0, guard=1)
    room.open_pressure(16, 2)
    room.answer_pressure("cover")
    room.injured(17, False, 0, guard=2)
    room.reset_attempt()
    room.injured(18, False, 0, guard=1)
    assert room.pressure_counts["unanswered_hits"] == 1
    assert room.evidence("fortitude") == (0, 10)


@pytest.mark.parametrize("trial,biome,injuries,pick,other,adapt", [
    ("throw", "wind", 0, "rapid_throw", "sharpening", 5),
    ("throw", "grounds", 0, "sharpening", "rapid_throw", -5),
    ("", "wind", 0, "reach", "rapid_throw", 5),
    ("close", "grounds", 0, "rapid_throw", "reach", -5),
    ("close", "grounds", 0, "long_throw", "rapid_throw", 0),
    ("", "grounds", 0, "sharpening", "rapid_throw", 0),
    ("", "grounds", 2, "smoke_veil", "frenzy", 5),
    ("regroup", "grounds", 0, "frenzy", "haste", -5),
])
def test_upgrade_votes_depend_on_offer_and_room_and_survive_resume(trial, biome, injuries, pick, other, adapt):
    room = RoomReading("test", trial=trial, biome=biome, injuries=injuries)
    event = dict(cache="A", offers=[pick, other], reward=pick)
    room.power_choice(event)
    restored = Journey.restore(Journey([room]).snapshot()).rooms[0]
    restored.reset_attempt()
    restored.power_choice(event)
    assert restored.evidence("adaptability") == (adapt, abs(adapt))
    from shroud.rewards import COMMIT_POWERS
    both = (pick in COMMIT_POWERS) != (other in COMMIT_POWERS)
    assert restored.evidence("risk_taking")[1] == (5 if both else 0)


def test_every_current_upgrade_has_a_signed_risk_vote():
    from shroud.rewards import REWARDS
    positive = {"quick_charge", "sharpening", "parry", "lingering_echo", "frenzy", "flow"}
    negative = {"reach", "rapid_throw", "long_throw", "footwork", "smoke_veil", "haste"}
    assert positive | negative == set(REWARDS)
    for pick in REWARDS:
        room = RoomReading("test")
        other = "reach" if pick in positive else "sharpening"
        room.power_choice(dict(cache="A", offers=[pick, other], reward=pick))
        assert room.evidence("risk_taking") == (5 if pick in positive else -5, 5)


@pytest.mark.parametrize("state,distance,biome,expected", [
    (EnemyState.IDLE, 80, "grounds", (5, 5)),
    (EnemyState.IDLE, 165, "grounds", (0, 0)),
    (EnemyState.IDLE, 80, "wind", (0, 0)),
    (EnemyState.ATTACK, 165, "grounds", (5, 5)),
])
def test_voluntary_exposure_can_count_on_a_second_guard(state, distance, biome, expected):
    world = Sandbox(room=Room(load_level("temple_01", biome)))
    guard = world.enemies[0]
    world.enemies = [guard]
    guard.position = world.player.position + Vector2(distance, 0)
    guard.state = state
    world.reading.open_pressure(world.time, 99, world.player.position)
    world.step(.01, InputFrame(commands=[Command("throw", Vector2(1, 0))]))
    world.observe_attack("throw", world.player.projectile)
    assert world.reading.evidence("risk_taking") == expected


def test_new_burst_chest_offers_both_risk_styles_on_a_first_journey():
    from shroud.rewards import COMMIT_POWERS
    world = Sandbox(room=Room(load_level("temple_02")), progress=(2, 4))
    cache = world.caches[0]
    offers = set(cache.offer(world.rewards, world.events))
    assert cache.category == "burst" and offers & COMMIT_POWERS and offers - COMMIT_POWERS


def test_dodging_another_guards_bolt_breaks_the_unanswered_hit_pair():
    world = Sandbox(room=Room(load_level("temple_01")))
    r = world.reading
    r.injured(0, False, 0, guard=1)
    aim = world.player.position - Vector2(0, 60)
    bolt = Projectile(aim + Vector2(20, 0), Vector2(400, 0), 1, "enemy", 750, "bolt", 6, source_id=2)
    bolt.previous, bolt.aimed_at = aim - Vector2(45, 0), aim
    resolve_enemy_projectile(world, bolt)
    r.injured(1, False, 0, guard=3)
    assert r.dodges == 1 and r.evidence("fortitude") == (0, 0)


@pytest.mark.parametrize("alert,expected_factor", [(True, .8), (False, 1.2)])
def test_committing_to_a_route_changes_the_live_patrol_interval(alert, expected_factor):
    world = Sandbox(room=Room(load_level("temple_01", "grounds")))
    fork, = world.room.data["choices"]
    branch = fork["exposed_branch"] if alert else 1 - fork["exposed_branch"]
    world.player.position = Vector2(pygame.FRect(fork["branches"][branch]).center) * game_module.S.TILE_SIZE
    world.observe_branch()
    world.player.position = world.room.spawn.copy()
    guard = world.enemies[0]
    guard.position = world.player.position + Vector2(80, 0)
    guard.state, guard.timer = EnemyState.ATTACK, 0
    world.step(.01, InputFrame())
    assert guard.state == EnemyState.COOLDOWN
    assert guard.timer == pytest.approx(game_module.S.ENEMY_COOLDOWN * guard.difficulty[1] * expected_factor)
