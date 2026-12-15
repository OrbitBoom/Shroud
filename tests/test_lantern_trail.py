import json
from uuid import uuid4

from pygame import Vector2
import pytest

from shroud.campaign import CHAPTERS, LEVEL_IDS, guided_pace, load_level
from shroud.combat import deal_damage, make_shuriken
from shroud.enemy import EnemyState
from shroud.game import Sandbox
from shroud.journey import JOURNEY_RULES, RoomReading
from shroud.level import Room
from shroud.player import InputFrame
from shroud.save_slots import PlayerSlots, SaveConflict
from test_journeys import open_player, create_player, desktop, play_map, select
from tools.prepare_playtest import examples, observations


def test_chapter_unlocks_from_play_and_survives_return(desktop, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    game = desktop()
    create_player(game, "Lantern")
    select(game, "Lantern trail")
    select(game, "Next")
    assert "Start chapter" not in game.menu.options()
    select(game, "Previous")
    select(game, "Start chapter")
    assert game.world.reading.guided and game.run_state.level_ids == CHAPTERS[0][1]
    for i in range(3):
        play_map(game.world, ranged=False)
        game.run(1)
        if i < 2:
            select(game, "Continue")
    assert game.menu.page == "finished" and game.menu.result["chapter"] == 1
    assert game.slots.wardrobe(game.player_id)[:2] == (8, 3)
    reopened = desktop()
    open_player(reopened, "Lantern")
    select(reopened, "Lantern trail")
    assert reopened.menu.trail_selection == 2
    select(reopened, "Start chapter")
    assert reopened.run_state.level_ids == CHAPTERS[1][1]
    p = reopened.player_id
    files = [reopened.slots.export_runs(p) for _ in range(2)]
    a, b = (json.loads(file.read_text()) for file in files)
    assert a["participant"] == b["participant"]
    assert "pressure_origin" not in a["runs"][0]["rooms"][0]
    assert len(list(examples([*observations(files[0]), *observations(files[1])], JOURNEY_RULES))) == 2


def test_all_chapters_have_three_distinct_landmarks():
    route = [key for name, keys in CHAPTERS for key in keys]
    assert len(route) == len(set(route)) == 18 and set(route) == set(LEVEL_IDS)
    assert all(len(keys) == 3 for _, keys in CHAPTERS)
    world = Sandbox(room=Room(load_level(route[-1], "grounds")), progress=(3, 3))
    assert world.warden and not world.exit_open


@pytest.mark.parametrize(("injuries","deaths","drops","pace","expected"), [
    (0,0,0,"balanced","demanding"), (1,0,0,"balanced","balanced"),
    (3,0,0,"balanced","gentle"), (2,1,1,"balanced","balanced"), (7,2,0,"gentle","gentle")])
def test_guidance_uses_completed_fights(injuries, deaths, drops, pace, expected):
    reading = RoomReading("temple_01", pace=pace, attacks=3, injuries=injuries, deaths=deaths,
                          pace_drops=drops, pressure_counts={"offered": 1}, cleared=True)
    assert guided_pace([reading, reading]) == expected
    quiet = RoomReading("training_01", pace="balanced", cleared=True, attacks=12)
    assert guided_pace([quiet, quiet]) == "balanced"


def test_guided_retry_restores_pace_without_rewriting_entry(desktop):
    game = desktop()
    create_player(game, "Moth")
    select(game, "Lantern trail")
    select(game, "Start chapter")
    world = game.world
    world.history.status = "death"
    world.retry_checkpoint()
    game.menu.difficulty = world.difficulty
    assert world.difficulty == "gentle" and world.reading.entry_pace == "balanced"
    assert game.save_progress()
    new = desktop()
    open_player(new, "Moth")
    select(new, "Continue journey")
    assert new.world.reading.entry_pace == "balanced"
    assert new.world.difficulty == new.world.reading.pace == "gentle"
    assert new.world.reading.pace_drops == 1 and new.world.reading.guided


def test_better_medal_never_pays_twice_or_on_conflict(tmp_path):
    slots = PlayerSlots(tmp_path / "test.sqlite3")
    try:
        p = slots.create("Ember")
        def write(rev, injuries, deaths):
            report = dict(chapter=1, rooms=[{}], result=dict(injuries=injuries, deaths=deaths))
            return slots.write(p, rev, None, report=report)
        revision = write(0, 4, 1)
        assert slots.wardrobe(p)[0] == 3 and slots.medals(p) == {1: 1}
        with pytest.raises(SaveConflict):
            write(0, 0, 0)
        assert slots.medals(p) == {1: 1}
        write(revision, 0, 0)
        assert slots.wardrobe(p)[0] == 3 and slots.medals(p) == {1: 3}
    finally:
        slots.close()


@pytest.mark.parametrize("return_early", [True, False])
def test_return_into_a_live_shot_can_reduce_fortitude_without_injury(return_early):
    world = Sandbox(room=Room(load_level("training_01", "grounds")), progress=(1, 3), difficulty="balanced")
    guard = next(e for e in world.enemies if e.shooting)
    world.enemies = [guard]
    origin = Vector2(next(p for p in world.room.props if p.asset == "crate").colliders()[0].center)
    guard.position = origin + (-188, 150)
    world.player.position = origin + (10, 150)
    guard.timer = 0
    dt = 1/120
    world.step(dt, InputFrame())
    for direction, ticks in [((0,1), 27), ((0,-1) if return_early else (0,0), 27), ((0,0), 14)]:
        for _ in range(ticks):
            world.step(dt, InputFrame(movement=Vector2(direction)))
    assert world.reading.injuries == 0
    assert world.reading.evidence("fortitude") == ((-5,5) if return_early else (0,0))


@pytest.mark.parametrize(("state","sign"), [(EnemyState.ATTACK,-1), (EnemyState.COOLDOWN,1)])
def test_deflector_times_the_next_volley_at_launch_and_contact(state, sign):
    world = Sandbox(room=Room(load_level("temple_01", "grounds")), progress=(1, 3))
    guard = next(e for e in world.enemies if e.shooting)
    world.enemies = [guard]
    guard.configure("deflector")
    guard.state = EnemyState.ATTACK
    world.player.position = guard.position - Vector2(65, 0)
    world.player.facing = Vector2(1, 0)
    def throw(volley):
        star = make_shuriken(world.player.position, world.player.facing)
        world.observe_attack("throw", star)
        deal_damage(world, guard, 10, "shuriken", volley=volley, deflector_at_launch=star.deflector_at_launch)
    throw(1)
    throw(1)
    assert world.reading.evidence("fortitude") == (0, 0)
    guard.state = state
    throw(2)
    throw(3)
    assert world.reading.evidence("fortitude") == (5*sign, 5)


def test_guided_tap_uses_only_a_visible_target_in_reach(monkeypatch):
    world = Sandbox(room=Room(load_level("temple_01","grounds")), progress=(1,3))
    guard = world.enemies[0]
    world.enemies = [guard]
    world.player.position = guard.position - Vector2(140, 0)
    world.player.facing = Vector2(1, 0)
    assert world.tap_aim("slash") is None
    assert world.tap_aim("throw") == Vector2(1,0)
    world.player.facing *= -1
    assert world.tap_aim("throw") is None
    world.player.facing *= -1
    monkeypatch.setattr(world.room,"projectile_contact",lambda *args: 1)
    assert world.tap_aim("throw") is None and world.reading.assisted_taps == 1


def test_ml_pairs_only_foreknowledge_and_rejects_cross_collection_duplicates():
    def event(n, stage):
        return dict(participant="p",run_id="r",rules=15,room_no=n,stage=stage,entry_pace="balanced",pace="gentle",
                    biome="wind",layout="temple_01",trial="close",metrics={"injuries":n-1})
    clear, next_room = event(1,"clear"), event(2,"death")
    row, = examples([clear,next_room],15)
    assert row["next_pace"] == "balanced" and row["injuries"] == 0 and row["next_room_injury"] == 1
    with pytest.raises(ValueError,match="two participant IDs"):
        list(examples([clear,dict(clear,participant=uuid4().hex)],15))


def test_study_report_distinguishes_missing_evidence_and_incomplete_followup():
    from datetime import date
    from tools.study_report import summarize

    def event(person, day, stage):
        return dict(participant=person, run_id=person, room_no=1, room_count=1, stage=stage, chapter=1, rules=15,
                    played_on=f"2026-01-{day:02d}", metrics=dict(risk_taking_weight=5,risk_taking_net=-5,
                    adaptability_weight=10,adaptability_net=0,fortitude_weight=0,fortitude_net=0))
    first, clear = event("one",1,"enter"), event("one",1,"clear")
    again = dict(event("one",8,"enter"),run_id="return")
    recent = event("two",8,"enter")
    report = summarize([first,clear,clear,again,recent],15,date(2026,1,8))
    assert report["rooms"] == report["chapters"][1] == (1,3)
    assert report["returns"] == {1:(0,1), 7:(1,1)}
    assert report["signals"]["fortitude"] == {"unobserved":1}
    assert report["signals"]["risk_taking"] == {"negative":1}
    assert report["signals"]["adaptability"] == {"mixed":1}


def test_mobile_bundle_excludes_private_keys_and_non_https_settings(tmp_path):
    from tools.build_mobile import study_origin
    config = tmp_path / "study.json"
    for url, key, extra in [("https://study.example","sb_secret_fake",{}),
                            ("http://study.example","sb_publishable_fake",{}),
                            ("https://study.example","sb_publishable_fake",{"owner_key":"unused"})]:
        config.write_text(json.dumps(dict(url=url,publishable_key=key,**extra)))
        with pytest.raises(ValueError):
            study_origin(config)
    config.write_text(json.dumps(dict(url="",publishable_key="")))
    assert study_origin(config) == ""
    config.write_text(json.dumps(dict(url="https://study.example/",publishable_key="sb_publishable_fake")))
    assert study_origin(config) == "https://study.example"
