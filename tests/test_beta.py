"""Beta regressions through gameplay, durable progress, opt-in study and distribution."""
import json
import random
from datetime import date
from pathlib import Path

import pytest
from pygame import Vector2

from shroud import guardians, mastery, relics
from shroud.campaign import CHAPTERS, LEVEL_IDS, load_level
from shroud.combat import deal_damage
from shroud.enemy import EnemyState
from shroud.game import Sandbox
from shroud.journey import RoomReading
from shroud.level import Room
from shroud.player import InputFrame
from shroud.save_slots import PlayerSlots
from test_journeys import create_player, desktop, select, play_map


def arena(chapter, phase=1):
    layout=CHAPTERS[chapter-1][1][-1]
    w=Sandbox(room=Room(load_level(layout)),progress=(3,3),difficulty="demanding",
              reading=RoomReading(layout,chapter=chapter))
    for guard in w.enemies[:-1]:
        guard.health=0
        guard.state=EnemyState.DEAD
    w.room.refresh_gates(w.enemies)
    e=w.warden
    e.health=e.max_health//phase
    w.player.position=e.position+Vector2(0,165)
    e.timer=0
    w.step(1/120,InputFrame())
    assert e.state==EnemyState.ATTACK and e.phase==phase and e.marks
    return w,e


def ticks(world,seconds):
    for _ in range(round(seconds*120)):
        world.step(1/120,InputFrame())


@pytest.mark.parametrize("chapter", [1,2,3,6])
@pytest.mark.parametrize("phase", [1,2])
def test_announced_attack_lands_and_recovery_resets(chapter,phase):
    w,e=arena(chapter,phase)
    hp=w.player.health
    target=e.locked_target.copy()
    assert w.reading.boss_cycles==1 and not w.projectiles
    assert any(m.contains(target) for m in e.marks)
    ticks(w,e.warning_duration-.05)
    assert w.player.health==hp
    ticks(w,.46)
    assert w.player.health<hp and w.reading.boss_hits>0 and not w.projectiles
    w.retry_checkpoint()
    assert not w.warden.marks and w.warden.beat==0


def test_guardian_cross_is_locked_and_recovery_rewards_a_personal_strike():
    w,e=arena(1,2)
    main,*cross=e.marks
    target=e.locked_target.copy()
    safe=target + Vector2(75,85)
    assert not any(m.contains(safe) for m in e.marks)
    w.player.position=safe
    hp=w.player.health
    ticks(w,main.at+.85)
    assert e.state==EnemyState.COOLDOWN and w.player.health==hp and not e.marks
    before=e.health
    deal_damage(w,e,20,"slash",owner="echo")
    assert e.health==before-31 and not mastery.achieved(w.reading)
    deal_damage(w,e,20,"slash")
    assert mastery.achieved(w.reading)


def test_duelist_interrupt_and_visible_travel_are_distinct_replies():
    w,e=arena(2)
    start=e.position.copy()
    ticks(w,.3)
    deal_damage(w,e,10,"slash",owner="echo")
    assert e.state==EnemyState.ATTACK
    deal_damage(w,e,10,"slash")
    assert e.state==EnemyState.COOLDOWN and mastery.achieved(w.reading)
    ticks(w,.4)
    assert e.position==start and w.player.health==w.player.max_health
    e.timer=0
    w.step(1/120,InputFrame())
    w.player.position += Vector2(90,0)
    ticks(w,e.warning_duration+.4)
    assert e.position.distance_to(start)>100 and w.player.health==w.player.max_health


def test_keeper_locks_buds_and_can_lose_only_its_centre():
    w,e=arena(3,2)
    target=w.player.position.copy()
    assert len(e.marks)==4
    deal_damage(w,e,1,"shuriken");deal_damage(w,e,1,"shuriken")
    assert len(e.marks)==3 and not any(m.contains(target) for m in e.marks)
    assert mastery.achieved(w.reading)
    ticks(w,e.warning_duration+2)
    assert w.player.health==w.player.max_health


def test_warden_echo_needs_another_move_and_opens_guard():
    w,e=arena(6,2)
    assert len(e.marks)==3 and e.marks[0].inner>0
    w.player.position=e.position+Vector2(0,265)
    ticks(w,e.warning_duration+.24)
    w.player.position=e.position+Vector2(0,165)
    ticks(w,.94)
    w.player.position=e.position+Vector2(0,265)
    ticks(w,1.02)
    assert w.reading.boss_hits==0 and mastery.achieved(w.reading) and e.state==EnemyState.COOLDOWN


def test_wall_clips_lane_before_player():
    room=Room()
    mark=guardians.lane(room,Vector2(350,340),Vector2(1,0),500,30,1,.2)
    assert mark.contains(Vector2(390,340)) and not mark.contains(Vector2(530,340))


def test_actual_practice_clear_adds_one_mark_without_wallet_or_checkpoint(desktop):
    g=desktop()
    create_player(g,"Practice")
    select(g,"Start journey")
    pid=g.player_id
    with g.slots.db:
        g.slots.db.execute("INSERT INTO chapter_medals VALUES(?,?,?)",(pid,1,1))
    import pygame
    g.menu_input([pygame.event.Event(pygame.KEYDOWN,key=pygame.K_ESCAPE)])
    select(g,"Save and return home")
    orig=g.slots.read(pid); wallet=g.slots.wardrobe(pid)
    select(g,"Lantern trail");select(g,"Stage 1");select(g,"Practice stage")
    g.world.player.position=g.world.caches[0].position.copy()
    g.open_cache()
    g.choice.select(0);g.choice.confirm(g.world.rewards,g.world.events);g.choice=None
    play_map(g.world,False);g.run(1)
    assert g.menu.page=="stage_done" and g.slots.marks(pid)=={"training_01"}
    assert g.slots.wardrobe(pid)==wallet and g.slots.read(pid)==orig
    assert len(mastery.GOALS)==18 and set(mastery.GOALS)==set(LEVEL_IDS)


def test_checkpoint_recovers_previous_room_state_without_duplicate_finish(desktop):
    g=desktop()
    create_player(g,"Ash")
    select(g,"Start journey")
    pid=g.player_id
    g.world.player.position.x+=5;g.save_progress()
    expected=g.slots.read(pid)[1]["position"]
    g.world.player.position.x+=5;g.save_progress()
    with g.slots.db:
        g.slots.db.execute("UPDATE players SET checkpoint=? WHERE id=?",("{",pid))
    g.select_profile(pid);assert "previous save" in g.menu.message
    g.resume_profile();assert list(g.world.player.position)==expected
    g.save_progress()
    report={"run_id":"one","chapter":0,"rooms":[{},{}]}
    rev=g.revision
    for _ in range(2):
        rev=g.slots.write(pid,rev,None,report=report,award=("one",2,2))
    assert len(g.slots.reports(pid,10))==1 and g.slots.wardrobe(pid)[0]==2
    assert not g.slots.db.execute("SELECT 1 FROM previous_save WHERE player=?",(pid,)).fetchone()


def test_legacy_checkpoint_reopens_with_projectiles(desktop):
    g=desktop()
    create_player(g,"Rain");select(g,"Start journey")
    _,saved,_=g.slots.read(g.player_id)
    saved["rooms"][0]["rules"]=16
    for key in ("feats","used_keys","used_mouse","boss_cycles","boss_hits"):
        saved["rooms"][0].pop(key)
    g.slots.write(g.player_id,g.revision,saved)
    g.select_profile(g.player_id);g.resume_profile()
    for _ in range(2):
        g.world.complete=True;assert g.advance()
    assert g.world.reading.rules==16 and g.world.warden.boss=="guardian"
    w,e=g.world,g.world.warden
    for guard in w.enemies[:-1]:
        guard.health=0;guard.state=EnemyState.DEAD
    w.room.refresh_gates(w.enemies);w.player.position=e.position+Vector2(0,160)
    e.timer=0;ticks(w,.05);ticks(w,e.warning_duration)
    assert w.projectiles and not e.marks


def test_cache_prefers_new_items_until_pool_empty(tmp_path):
    s=PlayerSlots(tmp_path/"wallet.db");p=s.create("Ivy")
    try:
        receipts=[]
        for i in range(5):
            with s.db: relics.grant(s.db,p,str(i),"Wanderer")
            receipts.append(relics.open_grant(s.db,p,str(i),rng=random.Random(7)))
        assert len({row["item"] for row in receipts[:4]})==4
        assert [row["rebate"] for row in receipts]==[0,0,0,0,2]
    finally:s.close()


def test_retired_study_and_destination_cannot_inherit_consent(tmp_path):
    store=PlayerSlots(tmp_path/"pilot.db");p=store.create("Adult")
    store.bind_study("https://a.invalid");store.share(p,True)
    token=store.participant(p)
    store.write(p,0,None,study=(token,dict(run_id="r",stage="enter",attempt=0,room_no=1)))
    store.bind_study("https://b.invalid")
    assert store.pending_event() is None and not store.participant(p) and store.deletion_ids(p)==[token]
    store.close()


def test_synthetic_report_tracks_censoring_and_recovery():
    from tools.study_report import summarize
    from tools.synthetic_pilot import samples
    rows=list(samples())
    report=summarize(list(reversed(rows))+rows,18,date(2026,12,8))
    assert report["rooms"]==(3,5) and report["returns"]=={1:(1,3),7:(1,2)}
    assert report["missing"]==dict(no_entry=1,no_outcome=1,death_without_clear=1)
    assert sum(t["recovered"] for t in report["cohorts"].values())==1


def test_signed_workflow_uses_one_device_without_upload(tmp_path):
    from tools.ios_device import commands
    steps=commands("ABCDEFGHIJ","PHONE","io.test.shroud",tmp_path)
    assert "id=PHONE" in steps[0] and "CODE_SIGN_STYLE=Automatic" in steps[0]
    assert "Release" in steps[0] and "Release-iphoneos" in steps[1][-1]
    assert steps[1][4:6]==["app","--device"] and steps[2][-1]=="io.test.shroud"
    with pytest.raises(ValueError):commands("", "PHONE","io.test.shroud",tmp_path)

def test_room_corruption_during_restore_recovers_same_run(desktop):
    import pygame
    g=desktop()
    create_player(g,"Rain");select(g,"Start journey")
    pid=g.player_id
    g.world.player.position.x+=7
    g.menu_input([pygame.event.Event(pygame.KEYDOWN,key=pygame.K_ESCAPE)])
    select(g,"Save and return home")
    saved=g.slots.read(pid)[1]
    saved["enemies"].append([3,None,[0,0]])
    with g.slots.db:
        g.slots.db.execute("UPDATE players SET checkpoint=? WHERE id=?",(json.dumps(saved),pid))
    g.select_profile(pid)
    select(g,"Continue journey")
    assert not g.menu_open and g.slot_active and g.reward_notice=="Recovered the previous checkpoint."


def test_developer_clear_does_not_earn_seals(desktop):
    g=desktop()
    create_player(g,"Test");select(g,"Start journey")
    g.menu.developer=True;g.world.complete=True
    assert g.save_progress() and g.slots.wardrobe(g.player_id)[0]==0


def test_upstream_windows_checksum_rejects_changed_archives(tmp_path):
    from tools.package_windows import verify_payload
    path=tmp_path/"sample";path.write_bytes(b"empty test fixture")
    with pytest.raises(ValueError): verify_payload(path,path)


def test_media_inventory_covers_all_shipped_art_and_audio():
    from tools.asset_inventory import inventory
    root=Path(__file__).resolve().parents[1]
    data=json.loads((root/"assets/provenance.json").read_text())
    assert data==inventory(root)
    audio=[row for p,row in data["files"].items() if p.endswith(".wav")]
    assert all(0 < row["rms"] < row["peak"] < 1 for row in audio)

def test_private_pilot_cannot_replace_public_site(monkeypatch, tmp_path):
    from tools import build_mobile as builder
    from zipfile import ZipFile
    cfg=tmp_path/"pilot.json"
    cfg.write_text(json.dumps(dict(url="https://pilot.invalid",publishable_key="sb_publishable_TEST")))
    with pytest.raises(ValueError):builder.build(builder.ROOT/"build/mobile",tmp_path,pilot_config=cfg)
    def stub(cache,name,digest):
        path=cache/name
        if name=="pyodide-lock.json":
            path.write_text(json.dumps({"packages":{k:{"file_name":k+".whl","sha256":"fixture"} for k in ("sqlite3","pygame-ce")}}))
        else:path.write_bytes(b"synthetic build input")
        return path
    monkeypatch.setattr(builder,"runtime_file",stub)
    dest=tmp_path/"study"
    builder.build(dest,tmp_path/"cache",pilot_config=cfg)
    with ZipFile(dest/"game.zip") as archive:
        assert json.loads(archive.read("data/playtest-service.json"))==json.loads(cfg.read_text())
    assert "https://pilot.invalid" in (dest/"index.html").read_text()
    assert json.loads((builder.ROOT/"data/playtest-service.json").read_text())==dict(url="",publishable_key="")


def test_guardian_full_range_star_has_an_answer():
    from shroud import settings as S
    w,e=arena(1,1)
    assert e.activation_range>S.SHURIKEN_RANGE*1.5
    e.position=Vector2(0,0); e.aim=Vector2(1,0);e.locked_target=Vector2(735,0)
    class Courtyard:
        def projectile_contact(self,*args):return None
    class ClearGround:
        room=Courtyard()
    mark=guardians.plan(ClearGround(),e)[0]
    assert mark.contains(e.locked_target)

def test_named_device_never_falls_back_to_a_different_phone():
    from tools.ios_device import identify
    phone=dict(hardwareProperties=dict(udid="EXAMPLE",reality="physical",deviceType="iPhone"),
               deviceProperties=dict(name="Fixture phone"),connectionProperties=dict(tunnelState="connected"))
    assert identify([phone],"fixture PHONE")==("EXAMPLE","connected")
    for devices,name in [([phone],"Another phone"),([phone,phone],"Fixture phone"),([],"Fixture phone")]:
        with pytest.raises(ValueError):identify(devices,name)

def test_bad_finished_record_preserves_access_to_valid_history(tmp_path,monkeypatch):
    from shroud import journal
    monkeypatch.chdir(tmp_path)
    s=PlayerSlots(tmp_path/"fixture.sqlite3")
    try:
        pid=s.create("History")
        good=dict(run_id="r",rules=17,result={"traits":{"fortitude":55}},rooms=[{"layout":"training_01","rules":17}])
        s.write(pid,0,None,report=good)
        with s.db:
            for raw in ("{",json.dumps({"rooms":[{"actions_used":[]}]})):
                s.db.execute("INSERT INTO finished_runs(player_id,report) VALUES(?,?)",(pid,raw))
            s.db.execute("UPDATE players SET last_result='[]' WHERE id=?",(pid,))
        assert s.reports(pid,1)==[good] and s.recent_traits(pid)==[{"fortitude":55}]
        assert s.read(pid)[2] is None and journal.describe(s,pid)["rooms"]==1
        exported=json.loads(s.export_runs(pid).read_text())
        assert exported["omitted_reports"]==2 and len(exported["runs"])==1
        assert s.db.execute("SELECT count(*) FROM finished_runs WHERE player_id=?",(pid,)).fetchone()[0]==3
    finally:s.close()
