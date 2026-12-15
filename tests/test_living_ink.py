import hashlib
from pathlib import Path
import json
import pygame

from shroud import ink
from shroud.atlas import Atlas, stage_status
from test_journeys import open_player, desktop, create_player, select


def test_art_is_local_and_atlas_pins_use_one_world():
    manifest = json.loads((ink.ROOT / "manifest.json").read_text())
    for row in manifest["assets"].values():
        for name, digest in row["files"].items():
            assert hashlib.sha256((ink.ROOT / name).read_bytes()).hexdigest() == digest
    atlas = Atlas()
    atlas.locate(1, True)
    assert atlas.offset == 0

    def point(t, x):
        return pygame.event.Event(t, pos=(x, 300), button=1)

    atlas.gesture(point(pygame.MOUSEBUTTONDOWN, 600))
    atlas.gesture(point(pygame.MOUSEMOTION, -900))
    assert atlas.offset == atlas.limit
    assert atlas.gesture(point(pygame.MOUSEBUTTONUP, 70)) is None
    atlas.locate(6, True)
    assert 0 < atlas.pos(ink.REGIONS[-1])[0] < 1280


def test_legacy_medal_and_stage_practice_leave_checkpoint_untouched(desktop):
    game = desktop()
    create_player(game, "Atlas")
    select(game, "Start journey")
    original = game.slots.read(game.player_id)
    game.slots.db.execute(
        "INSERT INTO chapter_medals VALUES(?,?,?)", (game.player_id, 1, 2)
    )
    game.slots.db.commit()
    game = desktop()
    open_player(game, "Atlas")
    select(game, "Lantern trail")
    assert stage_status(game.menu, 1, 2) == "Cleared"
    select(game, "Stage 2")
    select(game, "Practice stage")
    assert game.world.reading.layout == "temple_01" and game.stage_visit
    assert not game.slot_active and game.world.study_id is None
    game.save_progress()
    assert game.slots.read(game.player_id) == original


def test_relic_grants_purchase_duplicate_and_recovery(tmp_path):
    from shroud import relics
    from shroud.save_slots import PlayerSlots

    path = tmp_path / "pilgrim.sqlite3"
    store = PlayerSlots(path)
    p = store.create("Traveler")
    report = {
        "chapter": 1,
        "rooms": [{}],
        "rules": 16,
        "result": {"injuries": 2, "deaths": 0},
    }
    rev = store.write(p, 0, None, report=report, award=("first", 3, 4))
    assert store.wardrobe(p)[0] == 7
    assert store.equip(p, "Reedshade")
    assert store.wardrobe(p)[0] == 1
    store.write(p, rev, None, report=report, award=("first", 3, 4))
    assert {r["kind"] for r in relics.shelf(store.db, p)} == {"Wanderer", "Shrine"}
    receipt = relics.open_grant(store.db, p, "chapter-1")
    assert receipt["rebate"] == 2 and store.wardrobe(p)[0] == 3
    store.close()
    store = PlayerSlots(path)
    assert relics.open_grant(store.db, p, "chapter-1") == receipt
    assert store.wardrobe(p)[0] == 3
    assert not store.equip(p, "Moonstone")
    assert store.wardrobe(p)[0] == 3
    store.close()


def test_spirit_cache_only_for_distinct_eligible_journeys(tmp_path):
    from shroud import relics
    from shroud.save_slots import PlayerSlots

    store = PlayerSlots(tmp_path / "play.db")
    p = store.create("Local")
    for i, (run, length, dev) in enumerate(
        [
            ("a", 2, False),
            ("a", 2, False),
            ("b", 1, False),
            ("c", 3, True),
            ("d", 3, False),
            ("e", 2, False),
        ]
    ):
        store.write(
            p,
            i,
            None,
            report=dict(run_id=run, chapter=0, rooms=[{}] * length, developer=dev),
        )
    assert [r["token"] for r in relics.shelf(store.db, p)] == ["free-3"]
    store.close()


def test_full_cache_ui_and_equipping(desktop):
    from shroud import relics

    g = desktop()
    create_player(g, "Reed")
    with g.slots.db:
        relics.grant(g.slots.db, g.player_id, "chapter-1", "Wanderer")
    select(g, "Relic caches")
    select(g, "Wanderer Cache")
    select(g, "Break seal")
    assert g.menu.page == "receipt" and g.menu.receipt["item"] == "Reedshade"
    select(g, "Equip reward")
    assert g.menu.gear["Outfit"] == g.world.outfit == "Reedshade"
    assert g.menu.grants[0]["seen"] == 1


def test_rules16_guardians_present_telegraph_fire_and_reset(tmp_path):
    from shroud import bosses
    from shroud.campaign import CHAPTERS, load_level
    from shroud.enemy import EnemyState
    from shroud.game import Sandbox
    from shroud.journey import RoomReading
    from shroud.level import Room

    for region in ink.REGIONS:
        n = region["chapter"]
        layout = CHAPTERS[n - 1][1][-1]
        w = Sandbox(
            room=Room(load_level(layout)),
            progress=(3, 3),
            reading=RoomReading(layout, chapter=n, rules=16),
        )
        e = w.warden
        assert e.boss == region["boss"]
        target = e.position + pygame.Vector2(100, 0)
        for phase in (1, 2):
            e.health = e.max_health // phase
            e.state, e.timer = EnemyState.IDLE, 0.0
            assert (
                e.tick(0.01, target, True) is None and e.phase == phase and e.timer >= 1
            )
            announced = bosses.volleys(e.boss, phase, e.beat)
            e.tick(e.timer + 0.01, target, True)
            emitted = []
            for _ in range(90):
                emitted.extend(bosses.advance(e, 1 / 120, True))
            assert len(emitted) == sum(len(angles) for _, angles in announced)
        w.retry_checkpoint()
        assert w.warden.health == w.warden.max_health and not w.warden.pending
    assert len({str(bosses.volleys(k, 2, 1)) for k in bosses.PATTERNS}) == 4


def test_old_chapter_save_keeps_original_encounter():
    from shroud.campaign import load_level
    from shroud.game import Sandbox
    from shroud.journey import RoomReading
    from shroud.level import Room

    old = Sandbox(
        room=Room(load_level("temple_02")),
        progress=(3, 3),
        reading=RoomReading("temple_02", chapter=1, rules=15),
    )
    assert old.warden is None


def test_six_chapter_campaign_plays_through_all_guardians(desktop):
    from shroud.campaign import CHAPTERS
    from test_journeys import open_player, play_map

    g = desktop()
    create_player(g, "Journey")
    g.menu.trail_pace = "Gentle"
    for n, (_, layouts) in enumerate(CHAPTERS, 1):
        select(g, "Lantern trail")
        assert g.menu.trail_selection == n
        select(g, "Start chapter")
        for stage, layout in enumerate(layouts, 1):
            assert g.world.reading.layout == layout
            play_map(g.world, ranged=False)
            g.run(1)
            if stage < 3:
                select(g, "Continue")
        assert g.menu.page == "finished" and n in g.menu.medals
        assert len(g.menu.stage_marks) == 3 * n
    assert len(g.menu.medals) == 6 and len({r["token"] for r in g.menu.grants}) >= 6


def test_failed_cache_update_rolls_back_item_and_retry(tmp_path):
    import sqlite3
    import pytest
    from shroud import relics
    from shroud.save_slots import PlayerSlots

    store = PlayerSlots(tmp_path / "receipt.db")
    p = store.create("A")
    with store.db:
        relics.grant(store.db, p, "chapter-1", "Wanderer")
    store.db.execute(
        "CREATE TRIGGER stop_reward BEFORE UPDATE ON relic_grants BEGIN SELECT RAISE(ABORT,'disk failure'); END"
    )
    with pytest.raises(sqlite3.IntegrityError):
        relics.open_grant(store.db, p, "chapter-1")
    assert (
        "Reedshade" not in relics.equipment(store, p)[0]
        and relics.shelf(store.db, p)[0]["item"] is None
    )
    store.db.execute("DROP TRIGGER stop_reward")
    assert relics.open_grant(store.db, p, "chapter-1")["rebate"] == 0
    store.close()


def test_old_consent_is_never_reused_and_deletion_cannot_reuse_a_profile(tmp_path):
    import sqlite3
    import pytest
    from shroud.save_slots import PlayerSlots, SaveConflict

    path = tmp_path / "old.sqlite3"
    db = sqlite3.connect(path)
    db.executescript("""CREATE TABLE participants(player INTEGER PRIMARY KEY,token TEXT NOT NULL);
        INSERT INTO participants VALUES(1,'old-research-token');""")
    db.close()
    s = PlayerSlots(path)
    p = s.create("First")
    assert not s.participant(p) and s.deletion_ids(p) == ["old-research-token"]
    s.share(p, True)
    assert s.pilot_counts(p) == (0, 0, 0) and s.participant(p)
    s.delete_profile(p, 0)
    other = s.create("Next")
    assert other != p and s.deletion_ids(p) == [] and s.study_status(p) == (0, 0, 0)
    with pytest.raises(SaveConflict):
        s.write(p, 0, {"wrong": "owner"})
    s.close()


def test_hidden_and_mixed_journal(desktop):
    from shroud import journal

    g = desktop()
    create_player(g, "Observer")
    select(g, "My profile")
    assert "No evidence yet" in journal.lines(g.menu, True)[0]
    mixed = [
        dict(rules=16, evidence_weight={"fortitude": 5}, votes={"fortitude": s})
        for s in (1, -1)
    ]
    observed = journal.describe(g.slots, g.player_id, mixed)
    assert observed["evidence"]["fortitude"]["status"] == "Mixed across rooms"
    within = journal.describe(
        g.slots,
        g.player_id,
        [dict(rules=16, evidence_weight={"fortitude": 10}, votes={"fortitude": 0})],
    )
    assert within["evidence"]["fortitude"]["status"] == "Mixed within a room"
    select(g, "Back")
    select(g, "Settings")
    select(g, "Privacy and saves")
    select(g, "Hide insights")
    select(g, "Back")
    select(g, "Back")
    select(g, "My profile")
    assert "Evidence and history" not in g.menu.options()
    assert g.slots.preference(g.player_id, "insights", True) is False


def test_mirrored_adjusted_touch_shares_hit_regions():
    from shroud.touch import TouchControls, STICK
    from shroud.access import DEFAULTS

    t = TouchControls()
    t.configure(dict(DEFAULTS, mirror=True, size=112, reach="Inset", opacity=65))
    assert t.stick.x == 1280 - STICK.x - 38 and t.buttons["slash"][0] < 320
    assert t.buttons["slash"][2] > 49 and t.opacity == 65


def test_transient_save_error_can_retry_without_leaving_the_journey(
    desktop, monkeypatch
):
    import sqlite3

    g = desktop()
    create_player(g, "Retrying")
    select(g, "Start journey")
    g.menu.page, g.menu_open = "pause", True
    original = g.slots.write

    def fail_once(*args, **kwargs):
        monkeypatch.setattr(g.slots, "write", original)
        raise sqlite3.OperationalError("device full")

    monkeypatch.setattr(g.slots, "write", fail_once)
    assert not g.save_progress()
    assert g.menu.options() == ["Retry save", "Discard changes and switch"]
    select(g, "Retry save")
    assert "Resume" in g.menu.options()
    assert g.slots.read(g.player_id)[1]["run_id"] == g.journey.run_id


def test_outcomes_keep_unfinished_rooms_unknown_and_use_aim_at_entry():
    from tools.prepare_playtest import examples

    def event(number, stage, **extra):
        return dict(
            participant="p",
            run_id="journey",
            room_no=number,
            stage=stage,
            rules=16,
            pace="balanced",
            layout="temple_01",
            biome="grounds",
            trial="none",
            **extra,
        )

    first = event(1, "clear", metrics={"injuries": 0})
    entry = event(2, "enter", aim="guided", boss="guardian", metrics={})
    assert list(examples([first, entry], 16)) == []
    finish = event(
        2, "clear", aim="manual", boss="guardian", metrics={"injuries": 1, "deaths": 0}
    )
    (row,) = examples([first, entry, finish], 16)
    assert (row["next_aim"], row["next_room_injury"], row["next_room_death"]) == (
        "guided",
        1,
        0,
    )
    (row,) = examples([first, dict(finish, stage="death")], 16)
    assert row["next_aim"] is None and row["next_room_death"] == 1


def test_package_inputs_keep_unrelated_files_and_credentials_out(tmp_path):
    import pytest
    from tools.bundle_files import runtime_files

    for name in (
        "assets/living-ink/atlas.jpg",
        "data/levels/demo.json",
        "shroud/game.py",
        "assets/research.sqlite3",
        "assets/pilot.json",
        "assets/signing.p8",
        "assets/.work/backup.png",
        "local/save.db",
        "data/playtest-service.json",
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture")
    cfg = tmp_path / "data/playtest-service.json"
    cfg.write_text('{"url":"","publishable_key":""}')
    assert {str(p) for p in runtime_files(tmp_path)} == {
        "data/playtest-service.json",
        "assets/living-ink/atlas.jpg",
        "data/levels/demo.json",
        "shroud/game.py",
    }
    cfg.write_text(
        '{"url":"https://private.example","publishable_key":"not-a-publishable-key"}'
    )
    with pytest.raises(ValueError):
        list(runtime_files(tmp_path))


def test_score_and_cues_are_playable_pcm_and_texture_can_be_rebuilt(
    tmp_path, monkeypatch
):
    import array, wave
    from tools import compose_audio as composer

    root = composer.ROOT
    for path in root.glob("*.wav"):
        with wave.open(str(path), "rb") as track:
            samples = array.array("h", track.readframes(track.getnframes()))
            assert samples and max(samples) > 100 and min(samples) < -100
    monkeypatch.setattr(composer, "ROOT", tmp_path)
    for name, voice in composer.TEXTURES.items():
        composer.texture(name, voice)
        assert (tmp_path / (name + ".wav")).read_bytes() == (
            root / (name + ".wav")
        ).read_bytes()
