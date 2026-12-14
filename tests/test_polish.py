"""Player-facing rules 18 and the private phone preview package."""
import json
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import pygame
import pytest
from pygame import Vector2

from shroud import journal, relic_menu
from shroud.enemy import EnemyState
from shroud.interface import Menu
from shroud.campaign import load_level
from shroud.game import Sandbox
from shroud.journey import Journey, RoomReading
from shroud.level import Room
from shroud.player import Command, InputFrame
from shroud.rewards import nearby_cache
from tools.package_link import bundle_site


def test_home_arrows_follow_the_artwork_and_receipts_follow_the_wallet():
    menu = Menu()
    menu.player_name = "Ninja"
    menu.handle([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP)])
    assert menu.options()[menu.focus].startswith("Pace")
    menu.handle([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN),
                 pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT)])
    assert menu.options()[menu.focus] == "My profile"
    menu.grants = [dict(token="chapter-1", seen=False, kind="Wanderer")]
    assert "Reedshade" in relic_menu.waiting_summary(menu)
    menu.grants[0]["seen"] = True
    assert not relic_menu.waiting_summary(menu)


@pytest.mark.parametrize("version, expected", [(17, (0, 0)), (18, (-5, 5))])
def test_real_warning_sequences_keep_identical_damage_separate_from_decisions(version, expected):
    world = Sandbox(reading=RoomReading("arena", rules=version))
    world.enemies = [world.enemies[0]]
    guard = world.enemies[0]
    guard.timer = .05
    guard.position = Vector2(515, 435)
    aiming = False
    for _ in range(800):
        first = guard.state == EnemyState.ATTACK and not aiming
        aiming = guard.state == EnemyState.ATTACK
        commands = [Command("throw", Vector2(1, 0))] if first else []
        world.step(1/120, InputFrame(commands=commands))
        if world.reading.injuries == 2:
            break
    assert world.reading.injuries == 2 and guard.health == 38
    assert world.reading.evidence("fortitude") == expected


def patrol(rules=18, pace="balanced"):
    return Sandbox(room=Room(load_level("training_01")), difficulty=pace,
                   reading=RoomReading("training_01", rules=rules))


def exposure(reading, when, *, attack=True, overlap=False):
    reading.open_pressure(when, 12)
    reading.warned_attack = attack
    reading.withdrawing = 0 if attack else .55
    reading.overlapping = overlap
    reading.injured(when + .6, False, 1, guard=12)
    reading.finish_pressure(when + 12)


@pytest.mark.parametrize("attack,reason", [(True, "overcommit"), (False, "withdrawal")])
def test_repeated_decision_changes_evidence_and_journal(attack, reason):
    room = RoomReading("training_01")
    exposure(room, 1, attack=attack)
    assert room.evidence("fortitude") == (0, 0)
    run = Journey.restore(json.loads(json.dumps(Journey([room]).snapshot())))
    room = run.rooms[0]
    exposure(room, 15, attack=attack)
    assert room.pressure_counts[reason] == 1
    assert run.scores()["fortitude"] == 42
    assert not room.last_exposure
    room.open_pressure(30, 12)
    room.answer_pressure("guard")
    assert run.scores()["fortitude"] == 50
    store = SimpleNamespace(reports=lambda *args: [])
    details = journal.describe(store, 1, run.snapshot())["evidence"]["fortitude"]
    assert (details["positive"], details["negative"]) == (5, 5)


def test_damage_alone_overlap_retry_and_old_rules_are_neutral():
    for version in (17, 18):
        room = RoomReading("training_01", rules=version)
        for now in (1, 15):
            room.open_pressure(now, 12)
            room.injured(now+.5, False, 1, guard=12)
            room.finish_pressure(now+12)
        exposure(room, 30)
        exposure(room, 45, overlap=True)
        if version == 18:
            room.reset_attempt()
        exposure(room, 60)
        assert room.evidence("fortitude") == (0, 0)
        room.open_pressure(75, 12)
        room.answer_pressure("cover")
        exposure(room, 90)
        assert room.evidence("fortitude") == (5, 5)


def test_demanding_patrol_reengages_sooner_without_shorter_warning():
    old, new = patrol(17,"demanding"), patrol(18,"demanding")
    a,b = (next(e for e in world.enemies if e.shooting) for world in (old,new))
    for enemy in (a,b):
        enemy.tick(.01, enemy.position, False)
    assert b.timer < a.timer and b.difficulty[1] < a.difficulty[1]
    assert a.warning_duration == b.warning_duration and b.adaptive_move
    assert b.fan and not a.fan
    assert nearby_cache(new).key == "first-technique"
    assert nearby_cache(old) is None


def test_safe_travel_and_buffered_slash_do_not_shorten_cooldowns():
    world = patrol()
    for _ in range(36):
        world.step(1/120, InputFrame(movement=Vector2(1, 0)))
    player = world.player
    assert player.travel_scale == 1.25
    world.step(1/120, InputFrame(commands=[Command("slash")]))
    assert player.travel_scale == 1
    for _ in range(31):
        world.step(1/120, InputFrame())
    player.queue(Command("hold_slash"))
    player.queue(Command("release_slash"))
    assert player.buffered and player.cooldowns["slash"] > 0
    for _ in range(8):
        world.step(1/120, InputFrame())
    assert player.action_serial == 1
    for _ in range(3):
        world.step(1/120, InputFrame())
    assert player.action_serial == 2


@pytest.mark.parametrize("configured", [False, True])
def test_link_embeds_only_an_ordinary_build(tmp_path, configured):
    site = tmp_path / "web.zip"
    archive = BytesIO()
    with ZipFile(archive, "w") as game:
        game.writestr("data/playtest-service.json", json.dumps(
            {"url":"https://pilot.invalid" if configured else "", "publishable_key":""}))
    with ZipFile(site, "w") as web:
        web.writestr("game.zip", archive.getvalue())
        web.writestr("index.html", "Shroud")
    if configured:
        with pytest.raises(ValueError, match="ordinary"):
            bundle_site(site, tmp_path)
        assert not (tmp_path / "site").exists()
    else:
        bundle_site(site, tmp_path)
        assert json.loads((tmp_path / "site.json").read_text()) == ["game.zip", "index.html"]
        assert (tmp_path / "site/index.html").read_text() == "Shroud"
