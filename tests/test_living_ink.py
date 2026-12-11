import hashlib
from pathlib import Path
import json
import pygame

from shroud import ink
from shroud.atlas import Atlas, stage_status
from test_journeys import desktop, create_player, select


def test_art_is_local_and_atlas_pins_use_one_world():
    manifest=json.loads((ink.ROOT/"manifest.json").read_text())
    for row in manifest["assets"].values():
        for name,digest in row["files"].items():
            assert hashlib.sha256((ink.ROOT/name).read_bytes()).hexdigest()==digest
    atlas=Atlas()
    atlas.locate(1,True)
    assert atlas.offset==0
    def point(t,x):
        return pygame.event.Event(t,pos=(x,300),button=1)
    atlas.gesture(point(pygame.MOUSEBUTTONDOWN,600))
    atlas.gesture(point(pygame.MOUSEMOTION,-900))
    assert atlas.offset==atlas.limit
    assert atlas.gesture(point(pygame.MOUSEBUTTONUP,70)) is None
    atlas.locate(6,True)
    assert 0<atlas.pos(ink.REGIONS[-1])[0]<1280


def test_legacy_medal_and_stage_practice_leave_checkpoint_untouched(desktop):
    game=desktop()
    create_player(game,"Atlas")
    select(game,"Start journey")
    original=game.slots.read(game.player_id)
    game.slots.db.execute("INSERT INTO chapter_medals VALUES(?,?,?)",(game.player_id,1,2))
    game.slots.db.commit()
    game=desktop()
    select(game,"Play as Atlas")
    select(game,"Lantern trail")
    assert stage_status(game.menu,1,2)=="Cleared"
    select(game,"Stage 2")
    select(game,"Practice stage")
    assert game.world.reading.layout=="temple_01" and game.stage_visit
    assert not game.slot_active and game.world.study_id is None
    game.save_progress()
    assert game.slots.read(game.player_id)==original


def test_relic_grants_purchase_duplicate_and_recovery(tmp_path):
    from shroud import relics
    from shroud.save_slots import PlayerSlots
    path=tmp_path/"pilgrim.sqlite3"
    store=PlayerSlots(path)
    p=store.create("Traveler")
    report={"chapter":1,"rooms":[{}],"rules":16,"result":{"injuries":2,"deaths":0}}
    rev=store.write(p,0,None,report=report,award=("first",3,4))
    assert store.wardrobe(p)[0]==7
    assert store.equip(p,"Reedshade")
    assert store.wardrobe(p)[0]==1
    store.write(p,rev,None,report=report,award=("first",3,4))
    assert {r["kind"] for r in relics.shelf(store.db,p)}=={"Wanderer","Shrine"}
    receipt=relics.open_grant(store.db,p,"chapter-1")
    assert receipt["rebate"]==2 and store.wardrobe(p)[0]==3
    store.close()
    store=PlayerSlots(path)
    assert relics.open_grant(store.db,p,"chapter-1")==receipt
    assert store.wardrobe(p)[0]==3
    assert not store.equip(p,"Moonstone")
    assert store.wardrobe(p)[0]==3
    store.close()


def test_spirit_cache_only_for_distinct_eligible_journeys(tmp_path):
    from shroud import relics
    from shroud.save_slots import PlayerSlots
    store=PlayerSlots(tmp_path/"play.db")
    p=store.create("Local")
    for i,(run,length,dev) in enumerate([("a",2,False),("a",2,False),("b",1,False),
                                        ("c",3,True),("d",3,False),("e",2,False)]):
        store.write(p,i,None,report=dict(run_id=run,chapter=0,rooms=[{}]*length,developer=dev))
    assert [r["token"] for r in relics.shelf(store.db,p)]==["free-3"]
    store.close()


def test_full_cache_ui_and_equipping(desktop):
    from shroud import relics
    g=desktop()
    create_player(g,"Reed")
    with g.slots.db:
        relics.grant(g.slots.db,g.player_id,"chapter-1","Wanderer")
    select(g,"Relic caches")
    select(g,"Wanderer Cache")
    select(g,"Break seal")
    assert g.menu.page=="receipt" and g.menu.receipt["item"]=="Reedshade"
    select(g,"Equip reward")
    assert g.menu.gear["Outfit"]==g.world.outfit=="Reedshade"
    assert g.menu.grants[0]["seen"]==1
